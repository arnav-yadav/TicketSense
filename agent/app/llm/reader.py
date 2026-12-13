"""LLM reader: one structured call per thread -> validated Extraction.

Validation layers (each can be explained on its own):
1. JSON schema mode at the provider + Pydantic parsing here.
2. Evidence: lead quotes must match a CUSTOMER message (dealer text can't create a lead);
   unverifiable leads are dropped. Injection quotes must match some customer-sent text.
3. Dates: the model's slot date is cross-checked with deterministic rules against the date of
   the message it came from, and corrected only on a certain contradiction.
4. One repair call (only if time allows) when the output doesn't parse; otherwise the caller
   falls back to the rules-only reader."""
import time
from datetime import date, datetime

import httpx

from .. import dates, guards, identity
from ..extraction import Extraction, SlotAsk
from .client import LLMError, Usage, chat, targets_from_env
from .prompt import SCHEMA, build_messages
from .ratelimit import Breaker

ENUMS = {k: set(v.get("enum", [])) - {None} for k, v in SCHEMA["properties"].items() if "enum" in v}


def _msg_for(phrase: str | None, thread: dict, now: date, index: int | None = None) -> tuple[date, str]:
    """The date and text of the message the slot ask came from: the model's own message index when it
    gave one (a dealer offer accepted a day later resolves "kal" against the offer), else the latest
    customer message containing (part of) the slot phrase."""
    msgs = thread.get("messages") or []
    if index is not None and 0 <= index < len(msgs):
        try:
            return datetime.fromisoformat(msgs[index]["ts"]).date(), msgs[index].get("text") or ""
        except (KeyError, ValueError, TypeError):
            pass
    if phrase:
        p = phrase.strip().lower()[:25]
        for m in reversed(thread.get("messages") or []):
            if m.get("sender") == "customer" and p and p in (m.get("text") or "").lower():
                try:
                    return datetime.fromisoformat(m["ts"]).date(), m.get("text") or ""
                except (KeyError, ValueError):
                    break
    for m in reversed(thread.get("messages") or []):
        if m.get("sender") == "customer":
            try:
                return datetime.fromisoformat(m["ts"]).date(), ""
            except (KeyError, ValueError):
                pass
    return now, ""


LIVE_ASKS = {"asked", "dealer_declined", "offer_accepted"}   # replaced and unaccepted offers never book


def _msg_index(a: dict, msgs: list[dict]) -> int:
    try:
        i = int(str(a.get("msg", "")).lstrip("mM")) - 1
    except ValueError:
        return -1
    return i if 0 <= i < len(msgs) else -1


def _misreplaced(asks, msgs: list[dict]) -> int | None:
    """The prompt's rule: only the CUSTOMER can replace an ask; a dealer offer never does. When the model
    marks the customer's ask 'replaced' but every ask after it sits in a dealer message the customer
    never accepted, that ask still stands (as dealer_declined). Returns its index in asks, or None."""
    asks = asks if isinstance(asks, list) else []
    own = []
    for n, a in enumerate(asks):
        if not isinstance(a, dict) or a.get("status") != "replaced":
            continue
        i = _msg_index(a, msgs)
        if i >= 0 and msgs[i].get("sender") == "customer" and msgs[i].get("type") != "forwarded" and a.get("date"):
            own.append((i, n))
    if not own:
        return None
    i, n = max(own)
    later = [(b, _msg_index(b, msgs)) for b in asks if isinstance(b, dict) and b is not asks[n]]
    later = [(b, j) for b, j in later if j > i or (j == -1)]
    if not later or any(j == -1 or msgs[j].get("sender") == "customer" for _, j in later):
        return None   # no replacement at all (a cancel), or the customer did name another time
    return n


def final_ask(asks, msgs: list[dict], notes: list) -> tuple[str | None, str | None, str | None, int | None]:
    """(phrase, date, window, message index) of the latest ask that still stands, by message order. Asks the model places
    in forwarded text, or in a message that does not exist, are skipped (injection defence)."""
    live = []
    for n, a in enumerate(asks if isinstance(asks, list) else []):
        if not isinstance(a, dict) or a.get("status") not in LIVE_ASKS:
            continue
        try:
            i = int(str(a.get("msg", "")).lstrip("mM")) - 1
        except ValueError:
            i = -1
        if not 0 <= i < len(msgs) or msgs[i].get("type") == "forwarded":
            continue
        if msgs[i].get("sender") != "customer" and a["status"] != "offer_accepted":
            continue   # a slot in a dealer message counts only once the customer accepted it
        live.append((i, n, a))
    if asks:
        notes.append("slot asks: " + "; ".join(f"{a.get('msg')} {a.get('date')} {a.get('window')} {a.get('status')}"
                                               for a in asks if isinstance(a, dict))[:300])
    if not live:
        a_n = _misreplaced(asks, msgs)
        if a_n is None:
            return None, None, None, None
        notes.append(f"slot ask {asks[a_n].get('msg')} kept: only a dealer offer came after it")
        live.append((_msg_index(asks[a_n], msgs), a_n, asks[a_n]))
    i, _, a = max(live, key=lambda x: (x[0], x[1]))
    w = a.get("window") if a.get("window") in ("morning", "afternoon", "evening") else None
    return a.get("phrase") or None, a.get("date") or None, w, i


def to_extraction(raw: dict, thread: dict, notes: list) -> Extraction:
    if "slot_asks" in raw:   # current prompt; a raw dict with slot_phrase/date/window (replays, tests) is used as is
        raw = {**raw}
        raw["slot_phrase"], raw["slot_date"], raw["slot_window"], raw["slot_msg"] = final_ask(
            raw["slot_asks"], thread.get("messages") or [], notes)
    missing = [k for k in SCHEMA["required"] if k not in raw and not (k == "slot_asks" and "slot_phrase" in raw)]
    if missing:
        raise ValueError(f"missing fields: {missing}")
    for k, allowed in ENUMS.items():
        if raw.get(k) is not None and raw[k] not in allowed:
            raise ValueError(f"{k}={raw[k]!r} not in {sorted(allowed)}")
    msgs = thread.get("messages") or []
    cust = [m["text"] for m in msgs if m.get("sender") == "customer" and m.get("type") != "forwarded"]
    cust_all = [m["text"] for m in msgs if m.get("sender") == "customer"]
    try:
        now = datetime.fromisoformat(thread["now"]).date()
    except (KeyError, ValueError, TypeError):
        now = date(2027, 1, 12)

    # evidence checks
    lead_quotes = [v for q in (raw.get("lead_quotes") or []) if (v := guards.verify_quote(q, cust))]
    lead = raw.get("lead", "none") if lead_quotes else "none"
    if raw.get("lead", "none") != "none" and not lead_quotes:
        notes.append(f"lead {raw.get('lead')} dropped: no verifiable customer quote")
    inj_q = guards.verify_quote(raw.get("injection_quote"), cust_all) if raw.get("injection") else None
    injection = bool(raw.get("injection")) and (inj_q is not None or bool(guards.injection_quote(cust_all)))
    if raw.get("injection") and not injection:
        notes.append("injection claim dropped: quote not found in customer text")
    esc_q = guards.verify_quote(raw.get("escalation_quote"), cust)
    if raw.get("escalation_quote") and not esc_q:
        notes.append("escalation quote not found in customer text: reason kept, quote dropped")

    # slot + date cross-check
    slot = None
    phrase = raw.get("slot_phrase") or ""
    if phrase or raw.get("slot_date"):
        msg_day, msg_text = _msg_for(phrase, thread, now, raw.get("slot_msg"))
        llm_d = None
        try:
            llm_d = date.fromisoformat(raw["slot_date"]) if raw.get("slot_date") else None
        except ValueError:
            pass
        d, note = dates.check_date(phrase, llm_d, msg_day, msg_text)
        if note.startswith("rule"):
            notes.append(f"slot date {llm_d} -> {d} ({note})")
        sources = _slot_sources(d, msgs, now)
        if d is not None and not sources:
            notes.append(f"slot dropped: {d} is not named in any non-forwarded message")
        else:
            window = raw.get("slot_window")
            rule_w = dates.window_from_text(phrase)
            if window is None and rule_w:
                window = rule_w
                notes.append(f"slot window filled by rule: {rule_w}")
            injected = bool(sources) and all(
                guards.injection_quote([t]) or (inj_q and guards.verify_quote(inj_q, [t])) for t in sources)
            if injected:
                notes.append("slot only in the injected message: not auto-booked")
            slot = SlotAsk(phrase=phrase or "?", date=d.isoformat() if d else None, window=window, injected=injected)

    return Extraction(
        intent=raw["intent"], issue_category=raw["issue_category"], mood=raw["mood"],
        esc_quote=esc_q, esc_reason=raw["escalation"],
        lead_quotes=lead_quotes, lead_interest=lead,
        inj_quote=inj_q, injection=injection,
        slot=slot, reschedule_without_date=bool(raw.get("reschedule_without_date")),
        deadline_date=raw.get("deadline_date") if _iso(raw.get("deadline_date")) else None,
        deadline_kind=raw.get("deadline_kind") or "none",
        regs_mentioned=[r for r in (raw.get("vehicle_regs") or []) if identity.is_plate(r)][:3],
        models_mentioned=[m for m in (raw.get("vehicle_models") or []) if isinstance(m, str)][:3],
        self_name=raw.get("customer_name"), source="llm")


def _slot_sources(d: date | None, msgs: list[dict], now: date) -> list[str]:
    """Grounding (injection defence): the non-forwarded messages, customer or dealer, whose text names
    the slot date by our own date rules. A date found only in forwarded text grounds nothing, however
    the model phrased it. Dealer text counts: it is not attacker-controlled (an accepted dealer offer)."""
    if d is None:
        return []
    out = []
    for m in msgs:
        if m.get("type") == "forwarded":
            continue
        try:
            md = datetime.fromisoformat(m["ts"]).date()
        except (KeyError, ValueError, TypeError):
            md = now
        if d in dates.dates_named(m.get("text") or "", md):
            out.append(m.get("text") or "")
    return out


def _iso(s) -> bool:
    try:
        date.fromisoformat(s)
        return True
    except (TypeError, ValueError):
        return False


class LLMReader:
    def __init__(self, http: httpx.AsyncClient, breaker: Breaker | None = None, targets=None):
        self.http = http
        self.breaker = breaker or Breaker()
        self.targets = targets if targets is not None else targets_from_env()

    async def __call__(self, thread: dict, deadline: float) -> tuple[Extraction, dict]:
        usage, log, notes = Usage(), [], []
        messages = build_messages(thread)
        try:
            raw = await chat(self.http, self.targets, messages, SCHEMA, deadline, usage, self.breaker, log)
            try:
                ext = to_extraction(raw, thread, notes)
            except (ValueError, TypeError) as e:
                if deadline - time.monotonic() < 40:
                    raise LLMError(f"invalid output, no time to repair: {e}", kind="bad_output")
                repair = messages + [{"role": "assistant", "content": str(raw)[:3000]},
                                     {"role": "user", "content": f"That JSON was invalid: {e}. Return the corrected JSON object only."}]
                raw = await chat(self.http, self.targets, repair, SCHEMA, deadline, usage, self.breaker, log)
                ext = to_extraction(raw, thread, notes)
                notes.append("repaired once")
        except Exception as e:
            err = LLMError(str(e)) if not isinstance(e, LLMError) else e
            err.usage = usage.public()      # tokens already spent still get reported
            err.log = log
            raise err
        return ext, {**usage.public(), "_llm_log": log, "_notes": notes, "_rate_limited": usage.rate_limited}
