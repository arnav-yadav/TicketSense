"""Process-wide pacing and a daily-quota circuit breaker (one uvicorn worker => truly global).

- pace(): keeps requests per model under LLM_RPM (from config: provider headers report daily
  counts, not per-minute ones, so we cannot learn RPM from them).
- open(): after a per-DAY 429 the model is skipped until its reset; then ONE probe request is
  let through instead of trusting a computed clock (resets may be rolling)."""
import asyncio
import os
import time


class Breaker:
    def __init__(self, rpm: float | None = None, default_open_s: float = 3600.0):
        self.min_interval = 60.0 / float(rpm or os.getenv("LLM_RPM", "12"))
        self.default_open_s = default_open_s
        self._last: dict[str, float] = {}
        self._open_until: dict[str, float] = {}
        self._lock = asyncio.Lock()

    def is_open(self, name: str) -> bool:
        until = self._open_until.get(name)
        if until is None:
            return False
        if time.monotonic() >= until:          # half-open: allow one probe, re-open on failure
            self._open_until.pop(name, None)
            return False
        return True

    def open(self, name: str, retry_after: float | None = None):
        self._open_until[name] = time.monotonic() + (retry_after if retry_after and retry_after > 60 else self.default_open_s)

    async def pace(self, name: str, deadline: float):
        async with self._lock:
            wait = self._last.get(name, 0) + self.min_interval - time.monotonic()
            if wait > 0 and time.monotonic() + wait < deadline - 35:
                await asyncio.sleep(wait)
            self._last[name] = time.monotonic()

    def status(self) -> dict:
        now = time.monotonic()
        return {k: round(v - now) for k, v in self._open_until.items() if v > now}
