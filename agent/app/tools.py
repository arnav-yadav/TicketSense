"""Client for the dealership mock tools (slow, 15% HTTP 503 on purpose).

Reliability rules (each is an interview answer):
- every call has a per-attempt timeout, and is retried on 503 / timeout / connection error
  with exponential backoff + jitter until a deadline, not a fixed attempt count;
- create_ticket always sends an Idempotency-Key derived ONLY from thread_id, so a retry after a
  'failed after commit' 503 replays the stored ticket instead of creating a duplicate;
- 404 / 409 are answers, not failures: never retried.
"""
import asyncio
import hashlib
import random
import re
import time
from dataclasses import dataclass, field

import httpx

RETRYABLE = {500, 502, 503, 504}


@dataclass
class ToolCall:
    """One logical tool call, for the trace / cockpit."""
    name: str
    params: dict
    attempts: int = 0
    status: int | None = None
    ms: int = 0
    errors: list[str] = field(default_factory=list)


class ToolsError(Exception):
    def __init__(self, msg: str, outcome: str = "unknown"):
        super().__init__(msg)
        # create_ticket only: 'not_committed' when every failure was reported before the commit
        # (or the server refused the request outright); 'unknown' when a request may have landed.
        self.outcome = outcome


_HEADER_SAFE = re.compile(r"[A-Za-z0-9_.:-]{1,100}", re.ASCII)


def idempotency_key(thread_id: str) -> str:
    """One key per thread, stable across retries. Ids that aren't header-safe (spaces, '/', CR/LF,
    non-ASCII, very long) are hashed: still deterministic per thread, so idempotency holds."""
    if _HEADER_SAFE.fullmatch(thread_id):
        return f"ticket-{thread_id}"
    return "ticket-h-" + hashlib.sha256(thread_id.encode()).hexdigest()[:40]


class ToolsClient:
    def __init__(self, base_url: str, http: httpx.AsyncClient, attempt_timeout: float = 6.0):
        self.base = base_url.rstrip("/")
        self.http = http
        self.attempt_timeout = attempt_timeout
        self.calls: list[ToolCall] = []

    async def _request(self, name: str, method: str, path: str, deadline: float, *,
                       params=None, json=None, headers=None) -> httpx.Response:
        """Retry until a non-retryable answer or the deadline (monotonic seconds)."""
        call = ToolCall(name, dict(params or json or {}))
        self.calls.append(call)
        t0, backoff = time.monotonic(), 0.3
        while True:
            call.attempts += 1
            left = deadline - time.monotonic()
            if left <= 0.2:
                call.ms = int((time.monotonic() - t0) * 1000)
                raise ToolsError(f"{name}: deadline exceeded after {call.attempts - 1} attempts")
            try:
                r = await self.http.request(method, self.base + path, params=params, json=json,
                                            headers=headers, timeout=min(self.attempt_timeout, left))
                call.status = r.status_code
                if r.status_code not in RETRYABLE:
                    call.ms = int((time.monotonic() - t0) * 1000)
                    return r
                try:  # the mock says which side of the commit a 503 happened on
                    reason = (r.json() or {}).get("reason")
                except Exception:
                    reason = None
                call.errors.append(f"HTTP {r.status_code}" + (f" {reason}" if reason else ""))
            except (httpx.TimeoutException, httpx.TransportError) as e:
                call.errors.append(type(e).__name__)
            sleep = min(backoff, 3.0) * random.uniform(0.5, 1.0)
            await asyncio.sleep(max(0.0, min(sleep, deadline - time.monotonic() - 0.2)))
            backoff *= 2

    async def lookup(self, deadline: float, **query) -> dict | None:
        """customer_lookup by phone= or reg_number=. Returns the customer or None (404)."""
        r = await self._request("customer_lookup", "GET", "/customer_lookup", deadline, params=query)
        return r.json() if r.status_code == 200 else None

    async def lookup_name(self, name: str, deadline: float) -> list[dict]:
        r = await self._request("customer_lookup", "GET", "/customer_lookup", deadline,
                                params={"name": name})
        return r.json().get("matches", []) if r.status_code == 200 else []

    async def slot_availability(self, date: str, deadline: float, window: str | None = None):
        params = {"date": date} | ({"window": window} if window else {})
        r = await self._request("slot_availability", "GET", "/slot_availability", deadline, params=params)
        return r.json() if r.status_code == 200 else None

    async def create_ticket(self, body: dict, deadline: float) -> tuple[dict, str | None]:
        """Create exactly one ticket. Returns (ticket, rejection) where rejection is
        'slot_full' / 'unknown_slot' if the slot was refused and we fell back to no slot.

        409/404 store nothing server-side, so the no-slot retry safely reuses the SAME key."""
        key = idempotency_key(body["thread_id"])
        first = len(self.calls)
        try:
            r = await self._request("create_ticket", "POST", "/create_ticket", deadline,
                                    json=body, headers={"Idempotency-Key": key})
            if r.status_code == 200:
                return r.json(), None
            if r.status_code in (404, 409) and body.get("slot_id"):
                rejection = (r.json() or {}).get("error", f"http_{r.status_code}")
                r2 = await self._request("create_ticket", "POST", "/create_ticket", deadline,
                                         json={**body, "slot_id": None}, headers={"Idempotency-Key": key})
                if r2.status_code == 200:
                    return r2.json(), rejection
                r = r2
        except ToolsError as e:
            raise ToolsError(str(e), self._outcome(first)) from e
        # a final non-retryable refusal stores nothing, unless an earlier attempt may have committed
        raise ToolsError(f"create_ticket failed: HTTP {r.status_code} {r.text[:200]}", self._outcome(first))

    def _outcome(self, first: int) -> str:
        """'not_committed' only if every failed attempt was reported as failing before the commit."""
        errs = [e for c in self.calls[first:] for e in c.errors]
        return "not_committed" if all(e.endswith("failed_before_commit") for e in errs) else "unknown"
