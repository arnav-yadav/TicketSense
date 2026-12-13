"""The tools client and pipeline against the REAL mock server (mock-tools/app.py), in process.

The hand-written fakes elsewhere can drift from the real semantics; these cannot. The mock runs with
no delay and no random failures; failures are forced per attempt with its x-test-force-fail header.
Only this test harness touches the mock's state and /admin API; the agent never does (test_rules)."""
import asyncio
import importlib.util
import itertools
import time
from pathlib import Path

import httpx
import pytest

from app import pipeline
from app.extraction import Extraction, SlotAsk
from app.ticket import schema_errors
from app.tools import ToolsClient, ToolsError

_spec = importlib.util.spec_from_file_location(
    "mock_tools_app", Path(__file__).resolve().parent.parent / "mock-tools" / "app.py")
mock = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mock)

PHONE = "+917232425978"          # C0001, one car
SLOT = "S0115M"                  # Fri 15 Jan, morning


@pytest.fixture(autouse=True)
def fresh_mock():
    mock.cfg.failure_rate, mock.cfg.min_delay_ms, mock.cfg.max_delay_ms = 0.0, 0.0, 0.0
    mock.load_state()
    yield
    mock.load_state()


class Forcing(httpx.AsyncBaseTransport):
    """ASGI transport to the mock that forces failures on chosen create_ticket attempts."""

    def __init__(self, plan=(), raise_timeout=False):
        self.inner = httpx.ASGITransport(app=mock.app)
        self.plan = iter(plan)           # e.g. ["after"] -> first create_ticket fails after commit
        self.raise_timeout = raise_timeout

    async def handle_async_request(self, request):
        if request.url.path == "/create_ticket":
            if self.raise_timeout:
                raise httpx.ReadTimeout("forced", request=request)
            mode = next(self.plan, None)
            if mode:
                request.headers["x-test-force-fail"] = mode
        return await self.inner.handle_async_request(request)


def client(transport) -> tuple[httpx.AsyncClient, ToolsClient]:
    h = httpx.AsyncClient(transport=transport)
    return h, ToolsClient("http://mock", h)


def body(tid="T1", slot=SLOT):
    return {"thread_id": tid, "customer_id": "C0001", "intent": "service_booking", "slot_id": slot,
            "escalate": False, "summary": "test"}


async def admin_count() -> int:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=mock.app)) as h:
        return (await h.get("http://mock/admin/tickets")).json()["count"]


async def test_failed_after_commit_then_success_makes_one_ticket_and_books_once():
    before = mock.SLOTS[SLOT]["booked"]
    h, tools = client(Forcing(["after"]))
    async with h:
        resp, rej = await tools.create_ticket(body(), time.monotonic() + 10)
    assert await admin_count() == 1
    assert mock.SLOTS[SLOT]["booked"] == before + 1
    assert resp["ticket_id"] == mock.TICKETS[0]["ticket_id"] and rej is None
    assert "HTTP 503 failed_after_commit" in tools.calls[0].errors


async def test_failed_before_commit_twice_then_success_makes_one_ticket():
    h, tools = client(Forcing(["before", "before"]))
    async with h:
        await tools.create_ticket(body(), time.monotonic() + 10)
    assert await admin_count() == 1
    assert tools.calls[0].errors == ["HTTP 503 failed_before_commit"] * 2


async def test_always_failing_before_commit_is_reported_not_committed():
    h, tools = client(Forcing(itertools.repeat("before")))
    async with h:
        with pytest.raises(ToolsError) as ei:
            await tools.create_ticket(body(), time.monotonic() + 1.5)
    assert ei.value.outcome == "not_committed" and await admin_count() == 0


# --- the whole pipeline against the real mock ------------------------------------------------

def thread(tid="D900", text="Seltos service Friday 15 Jan morning please"):
    return {"thread_id": tid, "now": "2027-01-12T10:00:00+05:30", "messages": [
        {"id": "m1", "channel": "whatsapp", "sender": "customer", "phone": PHONE,
         "ts": "2027-01-12T09:00:00+05:30", "type": "text", "text": text}]}


def booking_reader(slot_date="2027-01-15", window="morning", delay=0.0, calls=None):
    async def reader(th, dl):
        if calls is not None:
            calls.append(th["thread_id"])
        await asyncio.sleep(delay)
        return (Extraction(intent="service_booking", issue_category="periodic_service", source="llm",
                           slot=SlotAsk(phrase="Friday 15 Jan morning", date=slot_date, window=window)),
                {"llm_calls": 1, "prompt_tokens": 10, "completion_tokens": 5})
    return reader


async def run(th, transport, reader):
    async with httpx.AsyncClient(transport=transport) as h:
        return await pipeline.process(th, ToolsClient("http://mock", h), reader)


async def test_full_slot_gets_one_slotless_ticket_and_awaits_the_customer():
    s = mock.SLOTS[SLOT]
    s["booked"] = s["capacity"]
    ticket, trace = await run(thread(), Forcing(), booking_reader())
    assert schema_errors(ticket) == []
    assert ticket["booking"]["status"] == "awaiting_customer" and ticket["booking"]["slot_id"] is None
    assert await admin_count() == 1 and mock.TICKETS[0]["slot_id"] is None
    assert trace["ticket"]["slot_rejected"] == "slot_full"


async def test_last_place_race_books_exactly_one_of_two_threads():
    s = mock.SLOTS[SLOT]
    s["capacity"] = s["booked"] + 1
    (t1, _), (t2, _) = await asyncio.gather(run(thread("D901"), Forcing(), booking_reader()),
                                            run(thread("D902"), Forcing(), booking_reader()))
    statuses = sorted(t["booking"]["status"] for t in (t1, t2))
    assert statuses == ["awaiting_customer", "booked"]
    assert await admin_count() == 2 and s["booked"] == s["capacity"]
    assert all(t["booking"]["ticket_id"] for t in (t1, t2))     # both filed, no ticket error


async def test_five_parallel_runs_of_one_thread_make_one_ticket():
    results = await asyncio.gather(*[run(thread("D903"), Forcing(), booking_reader()) for _ in range(5)])
    assert await admin_count() == 1
    assert len({t["booking"]["ticket_id"] for t, _ in results}) == 1


async def test_ticket_never_confirmed_goes_to_a_human_and_is_not_booked(monkeypatch):
    monkeypatch.setattr(pipeline, "TICKET_DEADLINE", 2.0)
    ticket, trace = await run(thread("D904"), Forcing(itertools.repeat("before")), booking_reader())
    assert schema_errors(ticket) == []
    assert ticket["needs_human"] is True and ticket["booking"]["status"] != "booked"
    assert trace["ticket"] == {"outcome": "not_committed"} and await admin_count() == 0


async def test_a_timeout_on_every_attempt_is_an_unknown_outcome(monkeypatch):
    monkeypatch.setattr(pipeline, "TICKET_DEADLINE", 2.0)
    ticket, trace = await run(thread("D905"), Forcing(raise_timeout=True), booking_reader())
    assert schema_errors(ticket) == []
    assert ticket["needs_human"] is True and ticket["booking"]["status"] != "booked"
    assert trace["ticket"] == {"outcome": "unknown"}


# --- single-flight on /process -----------------------------------------------------------------

async def _post_many(payloads, reader, monkeypatch):
    from types import SimpleNamespace
    from app import main
    from app.store import Store
    monkeypatch.setenv("MOCK_TOOLS_URL", "http://mock")
    tools_http = httpx.AsyncClient(transport=Forcing())
    main.app.state.http, main.app.state.reader = tools_http, reader
    main.app.state.store = Store(":memory:", seed=None)
    async with tools_http, httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://agent") as c:
        rs = await asyncio.gather(*[c.post("/process", json=p) for p in payloads])
    assert not main._INFLIGHT                                   # nothing left behind
    return rs


async def test_concurrent_identical_posts_share_one_run(monkeypatch):
    calls = []
    rs = await _post_many([thread("D910")] * 5, booking_reader(delay=0.3, calls=calls), monkeypatch)
    assert [r.status_code for r in rs] == [200] * 5
    assert len(calls) == 1                                      # one reader run, so one LLM call
    assert len({r.text for r in rs}) == 1 and await admin_count() == 1


async def test_same_thread_id_with_different_payloads_is_not_merged(monkeypatch):
    calls = []
    a, b = thread("D911"), thread("D911", text="Seltos service Friday 15 Jan morning, AC bhi check karna")
    rs = await _post_many([a, b], booking_reader(delay=0.3, calls=calls), monkeypatch)
    assert len(calls) == 2 and all(r.status_code == 200 for r in rs)
    assert await admin_count() == 1                             # still one ticket: same idempotency key
