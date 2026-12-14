"""One OpenAI-compatible chat client for every allowed free provider (they differ only by base URL
and a few capabilities), plus a fallback chain and honest usage accounting.

Usage rule (grilling Q11): count every completed generation, including repairs and fallbacks.
completion_tokens = total_tokens - prompt_tokens when the provider reports total, so hidden
thinking/reasoning tokens are counted too (Gemma reports them only in total_tokens)."""
import asyncio
import hashlib
import json
import os
import random
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

ATTEMPT_TIMEOUT = float(os.getenv("LLM_ATTEMPT_TIMEOUT", "25"))  # hard cap per request; normal calls take 1-10 s

BASE_URLS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "ollama": "http://localhost:11434/v1",
}


def capabilities(provider: str, model: str) -> dict:
    """What each model supports, from the providers' docs (checked 9 Dec 2026) and live probes."""
    m = model.lower()
    caps = {"json_schema": False, "reasoning_effort": None}
    if provider == "gemini" and m.startswith("gemini"):
        caps["json_schema"] = True
        caps["reasoning_effort"] = "minimal" if "lite" in m else "low"  # 3.8-flash rejects MINIMAL (400, probed)
    elif provider == "groq" and ("gpt-oss" in m or "qwen3.8" in m):
        caps["json_schema"] = True
        caps["reasoning_effort"] = "none" if "qwen" in m else "low"
    return caps


@dataclass
class Target:
    provider: str
    model: str
    api_key: str
    slot: str = ""   # "#2" for a second key on the same model, so each key has its own quota breaker

    @property
    def name(self):
        return f"{self.provider}:{self.model}{self.slot}"


def targets_from_env() -> list[Target]:
    """Primary, then same-provider fallback model, then an optional third target: another provider, or a
    second key."""
    p, m, k = os.getenv("LLM_PROVIDER", ""), os.getenv("LLM_MODEL", ""), os.getenv("LLM_API_KEY", "")
    if not k and p != "ollama":   # no key: run rules-only instead of failing every request
        p = ""
    out = [Target(p, m, k)] if p and m else []
    if p and os.getenv("LLM_FALLBACK_MODEL"):
        out.append(Target(p, os.getenv("LLM_FALLBACK_MODEL"), k))
    p2, m2, k2 = (os.getenv("LLM_FALLBACK2_PROVIDER"), os.getenv("LLM_FALLBACK2_MODEL"),
                  os.getenv("LLM_FALLBACK2_API_KEY"))
    if p2 and m2 and k2:
        twin = any((t.provider, t.model) == (p2, m2) for t in out)
        out.append(Target(p2, m2, k2, "#2" if twin else ""))
    return out


_NO_SCHEMA: set[str] = set()   # targets that refused json_schema once: use json_object from then on


def _scrub(text: str, *keys: str) -> str:
    """Remove any configured API key (and any key passed in) from text bound for the trace:
    a provider may echo the request in its error body."""
    for k in {*keys, *(t.api_key for t in targets_from_env())}:
        if k and len(k) >= 8:
            text = text.replace(k, "***")
    return text


class LLMError(Exception):
    def __init__(self, msg, *, kind="error", retry_after=None, usage=None):
        super().__init__(msg)
        self.kind = kind              # 'rate_minute' | 'rate_day' | 'not_found' | 'bad_output' | 'timeout' | 'error'
        self.retry_after = retry_after
        self.usage = usage or {}


@dataclass
class Usage:
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    rate_limited: int = 0             # 429s: logged, not counted as calls (no tokens consumed)
    models: list = field(default_factory=list)

    def add(self, u: dict | None, model: str):
        u = u or {}
        pt = int(u.get("prompt_tokens") or 0)
        total = int(u.get("total_tokens") or 0)
        ct = max(int(u.get("completion_tokens") or 0), total - pt if total else 0)
        self.llm_calls += 1
        self.prompt_tokens += pt
        self.completion_tokens += ct
        self.models.append(model)

    def public(self) -> dict:
        return {"llm_calls": self.llm_calls, "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens}


_THOUGHT = re.compile(r"<thought>.*?</thought>|<think>.*?</think>", re.S | re.I)


def parse_json_content(text: str) -> dict:
    """Strip thinking tags / code fences, then parse the first JSON object."""
    t = _THOUGHT.sub("", text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t.strip(), flags=re.I)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start != -1 and end > start:
            return json.loads(t[start:end + 1])
        raise


def _retry_after(r: httpx.Response) -> float | None:
    h = r.headers.get("retry-after")
    if h:
        try:
            return float(h)
        except ValueError:
            pass
    m = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', r.text) or re.search(r"try again in ([\d.]+)s", r.text)
    return float(m.group(1)) if m else None


def _rate_kind(r: httpx.Response) -> str:
    body = r.text.lower()
    return "rate_day" if ("per day" in body or "perday" in body or "tokens per day" in body
                          or "requests per day" in body or "(tpd)" in body or "(rpd)" in body) else "rate_minute"


async def chat_once(http: httpx.AsyncClient, t: Target, messages: list[dict], schema: dict | None,
                    deadline: float, temperature: float = 0.0, max_tokens: int = 900) -> tuple[dict, dict]:
    """One generation request. Returns (parsed_json, raw_usage). Raises LLMError."""
    caps = capabilities(t.provider, t.model)
    body = {"model": t.model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if schema and caps["json_schema"] and t.name not in _NO_SCHEMA:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "extraction", "strict": True, "schema": schema}}
    else:
        body["response_format"] = {"type": "json_object"}
    if caps["reasoning_effort"]:
        body["reasoning_effort"] = caps["reasoning_effort"]
    left = deadline - time.monotonic()
    if left < 3:
        raise LLMError("no time left for an LLM call", kind="error")
    cap = min(left - 1, ATTEMPT_TIMEOUT)
    try:
        # httpx timeouts are per phase (connect/write/read), so a hard total cap needs wait_for
        r = await asyncio.wait_for(http.post(f"{BASE_URLS[t.provider]}/chat/completions", json=body, timeout=cap,
                                             headers={"Authorization": f"Bearer {t.api_key}"}), cap)
    except (asyncio.TimeoutError, httpx.TimeoutException) as e:
        raise LLMError(f"{t.name} timed out after {cap:.0f}s ({type(e).__name__})", kind="timeout")
    except httpx.TransportError as e:
        raise LLMError(_scrub(f"{t.name} transport: {type(e).__name__}", t.api_key), kind="error")
    if r.status_code == 429:
        raise LLMError(f"{t.name} 429", kind=_rate_kind(r), retry_after=_retry_after(r))
    if r.status_code == 404:
        raise LLMError(f"{t.name} model not found", kind="not_found")
    if (r.status_code == 400 and body["response_format"]["type"] == "json_schema"
            and re.search(r"json_schema|response_format", r.text, re.I)):
        # The provider refused strict schema mode: remember that, and resend once now as json_object.
        _NO_SCHEMA.add(t.name)
        return await chat_once(http, t, messages, schema, deadline, temperature, max_tokens)
    if r.status_code >= 400:
        # Groq returns failed_generation on json_validate_failed: free recovery, no repair call
        try:
            fg = r.json().get("error", {}).get("failed_generation")
            if fg:
                return parse_json_content(fg), {}
        except Exception:
            pass
        raise LLMError(_scrub(f"{t.name} HTTP {r.status_code}: {r.text[:200]}", t.api_key), kind="error")
    data = r.json()
    usage = data.get("usage") or {}
    content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    try:
        return parse_json_content(content), {**usage, "_model": data.get("model", t.model)}
    except (json.JSONDecodeError, ValueError):
        raise LLMError(f"{t.name} returned non-JSON", kind="bad_output", usage=usage)


def _cache_file(t: Target, messages: list[dict], schema: dict | None) -> Path | None:
    d = os.getenv("LLM_CACHE_DIR")
    if not d:
        return None
    key = hashlib.sha256(json.dumps([t.provider, t.model, messages, schema], sort_keys=True).encode()).hexdigest()
    return Path(d) / f"{key}.json"


def _cache_get(t, messages, schema) -> dict | None:
    f = _cache_file(t, messages, schema)
    try:
        return json.loads(f.read_text()) if f and f.exists() else None
    except (OSError, ValueError):
        return None


def _cache_put(t, messages, schema, out, raw):
    if f := _cache_file(t, messages, schema):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"out": out, "raw": raw}))


async def chat(http: httpx.AsyncClient, targets: list[Target], messages: list[dict], schema: dict | None,
               deadline: float, usage: Usage, breaker=None, trace: list | None = None) -> dict:
    """Try each target in order. Per target: wait out a per-minute 429 if it fits the budget
    (max 2 waits); skip on per-day quota (and open the breaker), model-not-found or repeated errors."""
    last = None
    trace = [] if trace is None else trace   # NB: `trace or []` would drop appends to an empty list
    for t in targets:
        if hit := _cache_get(t, messages, schema):
            usage.add(hit["raw"], hit["raw"].get("_model", t.model))
            trace.append({"llm": t.name, "cached": True, "served_by": hit["raw"].get("_model"),
                          "usage": {k: hit["raw"].get(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens")}})
            return hit["out"]
        if breaker and breaker.is_open(t.name):
            trace.append({"llm": t.name, "skipped": "daily quota breaker open"})
            continue
        timeouts = 0
        for attempt in range(3):
            if breaker:
                await breaker.pace(t.name, deadline)
            t0 = time.monotonic()
            try:
                out, raw = await chat_once(http, t, messages, schema, deadline)
                _cache_put(t, messages, schema, out, raw)
                usage.add(raw, raw.get("_model", t.model) if raw else t.model)
                trace.append({"llm": t.name, "ms": int((time.monotonic() - t0) * 1000),
                                      "usage": {k: raw.get(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
                                      "served_by": raw.get("_model")})
                return out
            except LLMError as e:
                last = e
                trace.append({"llm": t.name, "error": _scrub(str(e), t.api_key)[:200], "kind": e.kind})
                if e.kind == "bad_output":
                    usage.add(e.usage, t.model)  # tokens were spent: count it
                    break                         # unparseable reply: move on to the next target (no repair call)
                if e.kind in ("rate_minute", "rate_day"):
                    usage.rate_limited += 1
                if e.kind == "rate_day":
                    if breaker:
                        breaker.open(t.name, e.retry_after)
                    break
                if e.kind == "not_found":
                    break
                if e.kind == "timeout":
                    usage.add({}, t.model)  # the provider may have generated: count the call (tokens unknown)
                    timeouts += 1
                    # A hung model: move to the next target. With no next target (a single-key setup), try
                    # once more if a full attempt still fits, rather than falling to rules-only.
                    if t is targets[-1] and timeouts == 1 and deadline - time.monotonic() > ATTEMPT_TIMEOUT + 5:
                        continue
                    break
                wait = e.retry_after if e.retry_after is not None else (1.0 * 2 ** attempt) * random.uniform(0.6, 1.0)
                if e.kind == "rate_minute" and (attempt >= 2 or time.monotonic() + wait > deadline - 35):
                    break  # can't afford to wait: next target
                if time.monotonic() + wait > deadline - 35:
                    break
                await asyncio.sleep(wait)
    raise last or LLMError("no LLM targets configured")
