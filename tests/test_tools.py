"""Tools client against a stateful fake of the mock server's create_ticket semantics:
503 before or after commit, replays that ignore the body, 409/404 that store nothing."""
import json
import time

import httpx

from app.tools import ToolsClient, idempotency_key


class FakeServer:
    def __init__(self, script: list[str], full_slots=()):
        self.script = list(script)        # per request: "ok" | "503_before" | "503_after"
        self.full = set(full_slots)
        self.store: dict[str, dict] = {}  # idempotency key -> committed ticket
        self.requests = []
        self.n = 0

    def handler(self, req: httpx.Request) -> httpx.Response:
        key = req.headers.get("idempotency-key")
        body = json.loads(req.content)
        self.requests.append((key, body))
        step = self.script.pop(0) if self.script else "ok"
        if step == "503_before":
            return httpx.Response(503, json={"error": "unavailable"})
        if key in self.store:                       # replay: body ignored
            return httpx.Response(200, json=self.store[key]) if step != "503_after" else httpx.Response(503)
        if body.get("slot_id") in self.full:
            return httpx.Response(409, json={"error": "slot_full"})   # nothing stored
        self.n += 1
        self.store[key] = {"ticket_id": f"T{self.n:05d}", "slot_id": body.get("slot_id")}
        return httpx.Response(503) if step == "503_after" else httpx.Response(200, json=self.store[key])


async def create(server: FakeServer, body: dict):
    async with httpx.AsyncClient(transport=httpx.MockTransport(server.handler)) as h:
        return await ToolsClient("http://tools.test", h).create_ticket(body, time.monotonic() + 30)


BODY = {"thread_id": "D001", "customer_id": "C1", "intent": "service_booking", "slot_id": "S0118M",
        "escalate": False, "summary": "s"}


async def test_503_before_commit_retries_to_one_ticket():
    s = FakeServer(["503_before", "503_before", "ok"])
    ticket, rejection = await create(s, BODY)
    assert ticket["slot_id"] == "S0118M" and rejection is None and len(s.store) == 1


async def test_503_after_commit_replays_the_committed_ticket():
    s = FakeServer(["503_after", "ok"])
    ticket, _ = await create(s, BODY)
    assert len(s.store) == 1 and ticket == s.store[idempotency_key("D001")]


async def test_replay_that_itself_503s_is_retried():
    s = FakeServer(["503_after", "503_after", "ok"])
    ticket, _ = await create(s, BODY)
    assert ticket["ticket_id"] == "T00001" and s.n == 1


async def test_full_slot_falls_back_to_no_slot_under_the_same_key():
    s = FakeServer([], full_slots={"S0118M"})
    ticket, rejection = await create(s, BODY)
    assert ticket["slot_id"] is None and rejection == "slot_full"
    assert {k for k, _ in s.requests} == {idempotency_key("D001")} and s.n == 1


async def test_every_request_carries_the_thread_key():
    s = FakeServer(["503_before", "ok"])
    await create(s, BODY)
    assert all(k == "ticket-D001" for k, _ in s.requests)
