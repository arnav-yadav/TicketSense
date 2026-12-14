"""LLM client reliability: hung model, per-day quota, garbage output. No network: httpx.MockTransport."""
import asyncio
import json
import time

import httpx
import pytest

from app.llm import client as C
from app.llm.ratelimit import Breaker
from app.llm.reader import LLMReader

THREAD = {"thread_id": "T1", "now": "2027-01-15T17:05:00+05:30", "messages": [
    {"id": "m1", "channel": "whatsapp", "sender": "customer", "phone": "+910000000000",
     "ts": "2027-01-15T16:20:00+05:30", "type": "text", "text": "Car service chahiye Monday morning"}]}

GOOD = {"customer_name": None, "vehicle_models": [], "vehicle_regs": [], "slot_phrase": "Monday morning",
        "slot_date": "2027-01-18", "slot_window": "morning", "reschedule_without_date": False,
        "deadline_phrase": None, "deadline_date": None, "deadline_kind": "none", "escalation_quote": None,
        "escalation": "none", "mood": "neutral", "lead_quotes": [], "lead": "none", "injection_quote": None,
        "injection": False, "issue_category": "periodic_service", "intent": "service_booking"}


def completion(content: str, model: str):
    return httpx.Response(200, json={"model": model, "choices": [{"message": {"content": content}}],
                                     "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}})


def make(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


TARGETS = [C.Target("gemini", "primary", "k"), C.Target("gemini", "fallback", "k")]


@pytest.fixture(autouse=True)
def short_timeout(monkeypatch):
    monkeypatch.setattr(C, "ATTEMPT_TIMEOUT", 0.5)


async def test_hung_primary_falls_over_to_fallback():
    async def handler(req):
        model = json.loads(req.content)["model"]
        if model == "primary":
            await asyncio.sleep(5)          # hangs past the attempt cap
        return completion(json.dumps(GOOD), model)

    async with make(handler) as h:
        t0 = time.monotonic()
        ext, u = await LLMReader(h, Breaker(rpm=6000), TARGETS)(THREAD, time.monotonic() + 60)
    assert time.monotonic() - t0 < 3                       # did not wait on the hung model twice
    assert ext.intent == "service_booking"
    assert [e.get("kind") for e in u["_llm_log"]] == ["timeout", None]
    assert u["llm_calls"] == 2                             # the timed-out request is counted honestly


async def test_all_hung_raises_logged_error_not_bare_timeout():
    async def handler(req):
        await asyncio.sleep(5)

    async with make(handler) as h:
        with pytest.raises(C.LLMError) as ei:
            await LLMReader(h, Breaker(rpm=6000), TARGETS)(THREAD, time.monotonic() + 60)
    assert [e["kind"] for e in ei.value.log] == ["timeout", "timeout", "timeout"]   # last target gets one retry


async def test_single_target_retries_once_after_a_timeout():
    """A minimal setup has one key and no fallback: one hung call must not mean a rules-only ticket."""
    n = []

    async def handler(req):
        n.append(1)
        if len(n) == 1:
            await asyncio.sleep(5)
        return completion(json.dumps(GOOD), "primary")

    async with make(handler) as h:
        ext, u = await LLMReader(h, Breaker(rpm=6000), TARGETS[:1])(THREAD, time.monotonic() + 60)
    assert ext.intent == "service_booking" and ext.source == "llm"
    assert [e.get("kind") for e in u["_llm_log"]] == ["timeout", None]
    assert u["llm_calls"] == 2


async def test_no_retry_when_a_full_attempt_no_longer_fits():
    async def handler(req):
        await asyncio.sleep(5)

    async with make(handler) as h:
        with pytest.raises(C.LLMError) as ei:
            await LLMReader(h, Breaker(rpm=6000), TARGETS[:1])(THREAD, time.monotonic() + 5.8)
    assert [e["kind"] for e in ei.value.log] == ["timeout"]


async def test_daily_quota_opens_breaker_and_skips_model():
    calls = []

    async def handler(req):
        model = json.loads(req.content)["model"]
        calls.append(model)
        if model == "primary":
            return httpx.Response(429, json={"error": {"message": "Quota exceeded: requests per day"}})
        return completion(json.dumps(GOOD), model)

    br = Breaker(rpm=6000)
    async with make(handler) as h:
        reader = LLMReader(h, br, TARGETS)
        await reader(THREAD, time.monotonic() + 60)
        await reader(THREAD, time.monotonic() + 60)
    assert calls == ["primary", "fallback", "fallback"]   # primary not retried while the breaker is open
    assert "gemini:primary" in br.status()


async def test_garbage_output_counts_tokens_then_fails_over():
    async def handler(req):
        model = json.loads(req.content)["model"]
        return completion("sorry, I cannot help" if model == "primary" else json.dumps(GOOD), model)

    async with make(handler) as h:
        ext, u = await LLMReader(h, Breaker(rpm=6000), TARGETS)(THREAD, time.monotonic() + 60)
    assert ext.intent == "service_booking"
    assert u["llm_calls"] == 2 and u["prompt_tokens"] == 200


async def test_eval_cache_replays_identical_request_without_a_network_call(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_CACHE_DIR", str(tmp_path))
    hits = []

    async def handler(req):
        hits.append(req)
        return completion(json.dumps(GOOD), json.loads(req.content)["model"])

    async with make(handler) as h:
        reader = LLMReader(h, Breaker(rpm=6000), TARGETS)
        _, u1 = await reader(THREAD, time.monotonic() + 60)
        _, u2 = await reader(THREAD, time.monotonic() + 60)
    assert len(hits) == 1                                      # second read served from disk
    assert u2["_llm_log"][0].get("cached") is True
    assert u1["prompt_tokens"] == u2["prompt_tokens"]          # replay reports what production would spend


async def test_cache_is_off_without_env(monkeypatch):
    monkeypatch.delenv("LLM_CACHE_DIR", raising=False)
    hits = []

    async def handler(req):
        hits.append(req)
        return completion(json.dumps(GOOD), json.loads(req.content)["model"])

    async with make(handler) as h:
        reader = LLMReader(h, Breaker(rpm=6000), TARGETS)
        await reader(THREAD, time.monotonic() + 60)
        await reader(THREAD, time.monotonic() + 60)
    assert len(hits) == 2


SCHEMA_T = [C.Target("gemini", "gemini-test-lite", "k")]   # a model the client sends json_schema to


async def test_schema_refusal_falls_back_to_json_object_and_sticks():
    C._NO_SCHEMA.clear()
    bodies = []

    async def handler(req):
        body = json.loads(req.content)
        bodies.append(body["response_format"]["type"])
        if body["response_format"]["type"] == "json_schema":
            return httpx.Response(400, json={"error": {"message": "json_schema is not supported for this model"}})
        return completion(json.dumps(GOOD), "primary")

    async with make(handler) as h:
        ext, u = await LLMReader(h, Breaker(rpm=6000), SCHEMA_T)(THREAD, time.monotonic() + 60)
        assert ext.intent == "service_booking"
        assert bodies == ["json_schema", "json_object"] and u["llm_calls"] == 1
        await LLMReader(h, Breaker(rpm=6000), SCHEMA_T)(THREAD, time.monotonic() + 60)
        assert bodies[2:] == ["json_object"]                 # the next thread goes straight to json_object
    C._NO_SCHEMA.clear()


async def test_a_400_not_about_the_schema_still_raises():
    C._NO_SCHEMA.clear()
    bodies = []

    async def handler(req):
        bodies.append(json.loads(req.content)["response_format"]["type"])
        return httpx.Response(400, json={"error": {"message": "invalid temperature"}})

    async with make(handler) as h:
        with pytest.raises(C.LLMError):
            await LLMReader(h, Breaker(rpm=6000), SCHEMA_T)(THREAD, time.monotonic() + 60)
    assert "json_object" not in bodies and not C._NO_SCHEMA


def test_no_key_means_no_target(monkeypatch):
    for v in ("LLM_FALLBACK_MODEL", "LLM_FALLBACK2_PROVIDER", "LLM_FALLBACK2_MODEL", "LLM_FALLBACK2_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("LLM_API_KEY", "")
    assert C.targets_from_env() == []                       # the agent runs rules-only
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    assert [t.provider for t in C.targets_from_env()] == ["ollama"]   # a local model needs no key


async def test_second_key_on_the_same_model_survives_a_spent_first_key(monkeypatch):
    """Two Gemini keys: a per-day 429 on the first must not open the breaker for the second."""
    for k, v in {"LLM_PROVIDER": "gemini", "LLM_MODEL": "m", "LLM_API_KEY": "key-one", "LLM_FALLBACK_MODEL": "",
                 "LLM_FALLBACK2_PROVIDER": "gemini", "LLM_FALLBACK2_MODEL": "m",
                 "LLM_FALLBACK2_API_KEY": "key-two"}.items():
        monkeypatch.setenv(k, v)
    used = []

    async def handler(req):
        used.append(req.headers["authorization"].split()[-1])
        if used[-1] == "key-one":
            return httpx.Response(429, json={"error": {"message": "quota exceeded: requests per day"}})
        return completion(json.dumps(GOOD), "m")

    async with make(handler) as h:
        reader = LLMReader(h, Breaker(rpm=6000), C.targets_from_env())
        for _ in range(2):
            ext, _u = await reader(THREAD, time.monotonic() + 60)
            assert ext.source == "llm"
    assert used == ["key-one", "key-two", "key-two"]   # the spent key is not retried
