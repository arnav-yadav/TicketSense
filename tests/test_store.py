"""Cockpit store and API: best-effort persistence, replay seeding, handover, demo limits."""
import json

import httpx
import pytest

from app import main, store
from app.llm.ratelimit import Breaker
from app.pipeline import rules_reader


def row(i: int, **ticket):
    thread = {"thread_id": f"T{i}", "messages": [{"id": "m1", "sender": "customer", "channel": "sms", "text": f"hello {i}"}]}
    tk = {"intent": "other", "usage": {"llm_calls": 1, "prompt_tokens": 100, "completion_tokens": 20}, **ticket}
    trace = {"trace_id": f"tr{i}", "thread_id": f"T{i}", "ts": 1000.0 + i, "latency_ms": 100 * i,
             "customer": {"name": "Asha"}, "llm_log": [{"served_by": "flash-lite"}]}
    return thread, tk, trace


def test_round_trip_newest_first():
    s = store.Store(":memory:", seed=None)
    for i in range(3):
        s.save(*row(i))
    assert [t["trace_id"] for t in s.traces(10)] == ["tr2", "tr1", "tr0"]
    assert s.get("tr1")["thread"]["thread_id"] == "T1" and s.get("tr1")["source"] == "live"
    assert [t["trace_id"] for t in s.traces(10, thread_id="T0")] == ["tr0"]


def test_save_never_raises():
    s = store.Store(":memory:", seed=None)
    s.save({}, {}, {"no": "trace id"})          # KeyError inside: logged, swallowed
    s.save({}, {"x": object()}, {"trace_id": "a"})  # unserialisable ticket: logged, swallowed
    assert s.count() == 0


def test_seed_only_when_empty_and_tagged_replay(tmp_path):
    seed = tmp_path / "seed.jsonl"
    seed.write_text("".join(json.dumps(dict(zip(("thread", "ticket", "trace"), row(i)))) + "\n" for i in range(2)))
    db = str(tmp_path / "d.db")
    s = store.Store(db, seed=seed)
    assert s.count() == 2 and {r["source"] for r in s.recent(5)} == {"replay"}
    s.save(*row(9))
    assert store.Store(db, seed=seed).count() == 3  # reopening does not seed again


def test_prunes_oldest_past_max(monkeypatch):
    monkeypatch.setattr(store, "MAX_ROWS", 3)
    s = store.Store(":memory:", seed=None)
    for i in range(5):
        s.save(*row(i))
    assert [t["trace_id"] for t in s.traces(10)] == ["tr4", "tr3", "tr2"]


def test_handover_on_off_and_unknown():
    s = store.Store(":memory:", seed=None)
    s.save(*row(1))
    assert s.set_handover("tr1", True, "x" * 900)["handover"]["note"] == "x" * store.NOTE_MAX
    assert s.get("tr1")["handover"]["note"]
    assert s.set_handover("tr1", False)["handover"] is None and s.get("tr1")["handover"] is None
    assert s.set_handover("nope", True) is None


def test_done_on_off_and_old_db_gains_the_column(tmp_path):
    import sqlite3
    db = tmp_path / "old.db"
    old = sqlite3.connect(db)
    old.execute("CREATE TABLE runs(trace_id TEXT PRIMARY KEY, thread_id TEXT, ts REAL, source TEXT, "
                "thread TEXT, ticket TEXT, trace TEXT, handover TEXT)")
    old.commit(); old.close()
    s = store.Store(str(db), seed=None)
    s.save(*row(1))
    assert s.get("tr1")["done"] is None
    assert s.set_done("tr1", True)["done"] and s.get("tr1")["done"]
    assert s.set_done("tr1", False)["done"] is None and s.get("tr1")["done"] is None
    assert s.set_done("nope", True) is None


def test_demo_limiter_per_ip_and_daily(monkeypatch):
    monkeypatch.setattr(main, "DEMO_PER_IP_HOUR", 2)
    monkeypatch.setattr(main, "DEMO_DAILY_CAP", 3)
    lim = main.DemoLimiter()
    assert lim.check("a") is None and lim.check("a") is None
    assert "an hour" in lim.check("a")
    assert lim.check("b") is None
    assert "daily limit" in lim.check("c")


@pytest.fixture
async def client():
    main.app.state.store = store.Store(":memory:", seed=None)
    main.app.state.breaker, main.app.state.reader = Breaker(), rules_reader
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://t") as c:
        yield c


async def test_queue_metrics_and_handover_api(client):
    s = main.app.state.store
    for i in range(1, 4):
        s.save(*row(i, escalation={"escalate": True, "reason": "angry"}))
    q = (await client.get("/api/queue")).json()
    assert [x["trace_id"] for x in q] == ["tr3", "tr2", "tr1"]
    assert q[0]["customer"] == "Asha" and q[0]["escalation"] == "angry" and q[0]["tokens"] == 120
    m = (await client.get("/api/metrics")).json()
    assert m["source"] == "live" and m["n"] == 3 and m["avg_llm_calls"] == 1 and m["latency_p95_ms"] == 300
    assert (await client.post("/api/handover/tr2", json={"note": "call back"})).json()["handover"]["note"] == "call back"
    assert (await client.get("/api/trace/tr2")).json()["handover"]["note"] == "call back"
    assert (await client.post("/api/handover/zzz")).status_code == 404
    assert (await client.post("/api/done/tr1", json={"on": True})).json()["done"]
    assert [x["done"] is not None for x in (await client.get("/api/queue")).json()] == [False, False, True]
    assert (await client.post("/api/done/tr1", json={"on": False})).json()["done"] is None
    assert (await client.post("/api/done/zzz")).status_code == 404
    # cockpit state calls are small: a long note is cut, an oversized body is refused, junk is ignored
    assert len((await client.post("/api/handover/tr3", json={"note": "x" * 2000})).json()["handover"]["note"]) == main.MAX_NOTE
    assert (await client.post("/api/done/tr3", content=b"x" * 5000)).status_code == 413
    assert (await client.post("/api/done/tr3", content=b"[1, 2]")).json()["done"]


async def test_try_endpoint_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(main, "LIMITER", main.DemoLimiter())
    monkeypatch.setattr(main, "DEMO_PER_IP_HOUR", 0)
    r = await client.post("/api/try", content=b"{}")
    assert r.status_code == 429 and "an hour" in r.json()["error"]
