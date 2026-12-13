"""HTTP surface. Thin: all logic is in pipeline.py.

POST /process never returns non-200 for a thread it can parse: a non-200 or a schema-invalid
body loses the whole thread in scoring, so failures degrade into a conservative ticket instead."""
import asyncio
import hashlib
import json
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from .llm.client import targets_from_env
from .llm.ratelimit import Breaker
from .llm.reader import LLMReader
from .pipeline import process, rules_reader
from .store import Store
from .tools import ToolsClient

MAX_TRACES = 500          # most rows one /api call returns
WEB = Path(__file__).resolve().parents[1] / "web"
DEMO_PER_IP_HOUR = int(os.getenv("DEMO_PER_IP_HOUR", "12"))   # /api/try only; /process is never limited
DEMO_DAILY_CAP = int(os.getenv("DEMO_DAILY_CAP", "200"))      # bounds the free LLM quota the demo can spend
MAX_BODY = 512_000  # bytes; real threads are < 10 KB. Bounds message count and text size too.


def thread_problem(thread) -> str | None:
    """Reject only what the pipeline cannot process. Anything the thread schema allows (any string
    thread_id, any number of messages) must still get a ticket: a 4xx loses the thread in scoring.
    Content stays untrusted data; the id is made header-safe in tools.idempotency_key."""
    if not isinstance(thread, dict):
        return "body must be a JSON object"
    if not isinstance(thread.get("thread_id"), str) or not thread["thread_id"]:
        return "thread_id must be a non-empty string"
    msgs = thread.get("messages")
    if not isinstance(msgs, list) or not msgs:
        return "messages must be a non-empty list"
    if not all(isinstance(m, dict) and isinstance(m.get("text"), str) for m in msgs):
        return "each message must be an object with a text string"
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient(limits=httpx.Limits(max_connections=50))
    app.state.breaker = Breaker()
    targets = targets_from_env()
    app.state.reader = LLMReader(app.state.http, app.state.breaker, targets) if targets else rules_reader
    app.state.store = Store()
    app.state.started = time.time()
    yield
    await app.state.http.aclose()


app = FastAPI(title="Service desk agent", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1024)  # the landing page and cockpit scripts; small API replies stay plain


@app.middleware("http")
async def revalidate_pages(request: Request, call_next):
    """The page, cockpit and their scripts are re-checked on every load (cheap: ETag, 304), so a redeploy
    shows at once instead of after the browser's own guess of how long to cache them."""
    resp = await call_next(request)
    p = request.url.path
    if p == "/" or p.startswith(("/app", "/assets")):
        resp.headers.setdefault("Cache-Control", "no-cache")
    return resp


@app.get("/health")
async def health(request: Request):
    reader = request.app.state.reader
    return {"status": "ok", "reader": "llm" if isinstance(reader, LLMReader) else "rules-only",
            "targets": [t.name for t in getattr(reader, "targets", [])],
            "breaker_open": request.app.state.breaker.status(),
            "llm_cache": bool(os.getenv("LLM_CACHE_DIR"))}  # eval-only replay cache: must be false in production


async def run_thread(request: Request) -> JSONResponse:
    body = await request.body()
    if len(body) > MAX_BODY:
        return JSONResponse({"error": f"body over {MAX_BODY} bytes"}, status_code=413)
    try:
        thread = json.loads(body)
    except ValueError:
        return JSONResponse({"error": "body must be a JSON thread"}, status_code=400)
    if problem := thread_problem(thread):
        return JSONResponse({"error": problem}, status_code=422)
    ticket, trace = await process_once(thread, request.app.state)
    return JSONResponse(ticket, headers={"X-Trace-Id": trace["trace_id"]})


_INFLIGHT: dict[str, asyncio.Task] = {}   # payload hash -> the run in progress (one worker, so process-wide)


async def process_once(thread: dict, state) -> tuple[dict, dict]:
    """Single-flight: identical payloads that arrive while one is being processed (a client retry after
    its own timeout) share that run: one LLM call, one answer. Nothing is cached after it finishes, so
    a later re-POST reprocesses; the idempotency key keeps the ticket side exactly-once either way."""
    key = hashlib.sha256(json.dumps(thread, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    task = _INFLIGHT.get(key)
    if task is None:
        async def work():
            try:
                tools = ToolsClient(os.getenv("MOCK_TOOLS_URL", "http://localhost:8081"), state.http)
                ticket, trace = await process(thread, tools, state.reader)
                state.store.save(thread, ticket, trace)  # best-effort, after the ticket is filed
                return ticket, trace
            finally:
                _INFLIGHT.pop(key, None)
        task = _INFLIGHT[key] = asyncio.ensure_future(work())
    return await asyncio.shield(task)   # a caller that disconnects does not cancel the shared run


@app.post("/process")
async def process_thread(request: Request):
    return await run_thread(request)


# ---- cockpit API (/app) -------------------------------------------------------------------

class DemoLimiter:
    """Per-IP hourly and global daily limits for the public "try a thread" box. The IP comes from
    the first X-Forwarded-For hop (the host's proxy sets it); a client can spoof that hop, which is
    why the global daily cap is the real bound on quota spend."""
    def __init__(self):
        self.ip: dict[str, deque] = defaultdict(deque)
        self.day, self.used = time.strftime("%Y-%m-%d"), 0

    def check(self, ip: str) -> str | None:
        now, today = time.time(), time.strftime("%Y-%m-%d")
        if today != self.day:
            self.day, self.used = today, 0
        q = self.ip[ip]
        while q and now - q[0] > 3600:
            q.popleft()
        if self.used >= DEMO_DAILY_CAP:
            return f"the demo's daily limit ({DEMO_DAILY_CAP} threads) is used up; it resets at midnight"
        if len(q) >= DEMO_PER_IP_HOUR:
            wait = int(3600 - (now - q[0])) // 60 + 1 if q else 60
            return f"{DEMO_PER_IP_HOUR} threads an hour per visitor; try again in {wait} min"
        q.append(now)
        self.used += 1
        return None


LIMITER = DemoLimiter()


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "?")


@app.post("/api/try")
async def try_thread(request: Request):
    """The cockpit's "run a thread" box: /process behind a demo rate limit."""
    if why := LIMITER.check(client_ip(request)):
        return JSONResponse({"error": why}, status_code=429)
    return await run_thread(request)


@app.get("/api/trace/{trace_id}")
async def get_trace(request: Request, trace_id: str):
    row = request.app.state.store.get(trace_id)
    if not row:
        return JSONResponse({"error": "not found"}, status_code=404)
    return {**row["trace"], "thread": row["thread"], "ticket_out": row["ticket"],
            "source": row["source"], "handover": row["handover"], "done": row.get("done")}


@app.get("/api/traces")
async def list_traces(request: Request, thread_id: str | None = None,
                      limit: int = Query(50, ge=1, le=MAX_TRACES)):
    return request.app.state.store.traces(limit, thread_id)


def served_by(trace: dict) -> str:
    for e in reversed(trace.get("llm_log") or []):
        if isinstance(e, dict) and e.get("served_by"):
            return e["served_by"]
    return "rules" if trace.get("degraded") or not trace.get("llm_log") else "?"


def queue_item(r: dict) -> dict:
    t, k, th = r["trace"], r["ticket"], r["thread"]
    msgs = [m for m in th.get("messages", []) if isinstance(m, dict)]
    last = next((m for m in reversed(msgs) if m.get("sender") == "customer"), msgs[-1] if msgs else {})
    slot = k.get("requested_slot") or {}
    return {
        "trace_id": r["trace_id"], "thread_id": r["thread_id"], "ts": r["ts"], "source": r["source"],
        "handover": r["handover"], "done": r.get("done"), "customer": (t.get("customer") or {}).get("name"),
        "last_ts": last.get("ts"), "issue": k.get("issue_category"),
        "slot_date": slot.get("date"), "slot_window": slot.get("window"),
        "slot_rejected": bool((t.get("ticket") or {}).get("slot_rejected")),
        "reg": (k.get("vehicle") or {}).get("reg_number"),
        "channel": last.get("channel"), "snippet": (last.get("text") or "")[:140], "messages": len(msgs),
        "intent": k.get("intent"), "urgency": k.get("urgency"), "mood": k.get("mood"),
        "escalation": (k.get("escalation") or {}).get("reason"), "booking": (k.get("booking") or {}).get("status"),
        "needs_human": k.get("needs_human"), "injection": k.get("injection_detected"),
        "lead": (k.get("sales_lead") or {}).get("interest"), "vehicle": (k.get("vehicle") or {}).get("model"),
        "latency_ms": t.get("latency_ms"), "degraded": t.get("degraded"), "served_by": served_by(t),
        "llm_calls": (k.get("usage") or {}).get("llm_calls"),
        "tokens": sum((k.get("usage") or {}).get(x, 0) for x in ("prompt_tokens", "completion_tokens")),
    }


@app.get("/api/queue")
async def queue(request: Request, limit: int = Query(200, ge=1, le=MAX_TRACES)):
    return [queue_item(r) for r in request.app.state.store.recent(limit)]


def pct(xs: list[float], p: float) -> float | None:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))] if xs else None


@app.get("/api/metrics")
async def metrics(request: Request, window: int = Query(100, ge=1, le=MAX_TRACES)):
    """The cockpit's live meter: the last `window` threads, live ones first (replay rows only
    when nothing live has run yet, and then labelled so)."""
    rows = [queue_item(r) for r in request.app.state.store.recent(MAX_TRACES)]
    live = [r for r in rows if r["source"] == "live"]
    use = (live or rows)[:window]
    lat = [r["latency_ms"] for r in use if r["latency_ms"] is not None]
    n = len(use) or 1
    return {
        "source": "live" if live else "replay", "n": len(use),
        "avg_llm_calls": sum(r["llm_calls"] or 0 for r in use) / n,
        "avg_tokens": sum(r["tokens"] or 0 for r in use) / n,
        "latency_p50_ms": pct(lat, 0.5), "latency_p95_ms": pct(lat, 0.95),
        "degraded": sum(bool(r["degraded"]) for r in use),
        "served_by": {s: sum(r["served_by"] == s for r in use) for s in {r["served_by"] for r in use}},
        "series": [{"ts": r["ts"], "latency_ms": r["latency_ms"], "llm_calls": r["llm_calls"],
                    "tokens": r["tokens"], "degraded": r["degraded"]} for r in reversed(use)],
        "breaker_open": request.app.state.breaker.status(),
        "targets": [t.name for t in getattr(request.app.state.reader, "targets", [])],
        "demo_left_today": max(0, DEMO_DAILY_CAP - LIMITER.used),
    }


MAX_SMALL_BODY, MAX_NOTE = 4096, 500   # the cockpit's own state calls: {"on": bool, "note": short text}


async def small_json(request: Request) -> dict | None:
    """A cockpit state call's JSON body as a dict ({} when empty or not an object); None when oversized."""
    raw = await request.body()
    if len(raw) > MAX_SMALL_BODY:
        return None
    try:
        body = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


@app.post("/api/handover/{trace_id}")
async def handover(request: Request, trace_id: str):
    """One-click handover to a human advisor: cockpit state only (never calls the tools API)."""
    body = await small_json(request)
    if body is None:
        return JSONResponse({"error": f"body over {MAX_SMALL_BODY} bytes"}, status_code=413)
    on = bool(body.get("on", True))
    note = str(body.get("note") or "")[:MAX_NOTE]
    out = request.app.state.store.set_handover(trace_id, on, note)
    return out if out else JSONResponse({"error": "not found"}, status_code=404)


@app.post("/api/done/{trace_id}")
async def done(request: Request, trace_id: str):
    """The advisor's main button ("I called them", "I replied"...): cockpit state only."""
    body = await small_json(request)
    if body is None:
        return JSONResponse({"error": f"body over {MAX_SMALL_BODY} bytes"}, status_code=413)
    on = bool(body.get("on", True))
    out = request.app.state.store.set_done(trace_id, on)
    return out if out else JSONResponse({"error": "not found"}, status_code=404)


@app.get("/api/results")
async def results():
    """The committed results.json (the landing's numbers), or 404 before the final run."""
    p = Path(__file__).resolve().parents[2] / "results.json"
    for f in (p, WEB / "results.json"):
        if f.exists():
            return json.loads(f.read_text())
    return JSONResponse({"error": "no results.json yet"}, status_code=404)


# ---- static pages: / (landing) and /app (cockpit) -----------------------------------------
if (WEB / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


@app.get("/app", include_in_schema=False)
@app.get("/app/", include_in_schema=False)
async def cockpit():
    f = WEB / "app" / "index.html"
    return FileResponse(f) if f.exists() else JSONResponse({"error": "cockpit not built"}, status_code=404)


@app.get("/favicon.svg", include_in_schema=False)
async def favicon():
    f = WEB / "favicon.svg"
    return FileResponse(f) if f.exists() else JSONResponse({"error": "no icon"}, status_code=404)


@app.get("/", include_in_schema=False)
async def landing():
    f = WEB / "index.html"
    return FileResponse(f) if f.exists() else JSONResponse({"service": "desk agent", "process": "POST /process"})


if (WEB / "app").is_dir():  # cockpit's own css/js; registered last so the /app routes above win
    app.mount("/app", StaticFiles(directory=WEB / "app"), name="cockpit")
