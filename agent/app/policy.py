"""Policy lives in code, not in the prompt. Pure functions: Extraction + DB facts -> ticket fields.

Every rule here is a general policy from docs/LABELLING_POLICY.md (never a per-thread hack),
so each one can be unit-tested and defended on its own."""
import os
import re
from dataclasses import dataclass
from datetime import date

from . import guards
from .extraction import Extraction

SLOT_FIRST, SLOT_LAST = date(2027, 1, 12), date(2027, 2, 6)
NO_ISSUE_INTENTS = {"cancel", "payment_query", "insurance_renewal", "status_query", "other"}
ESC_PRIORITY = ["legal_threat", "safety_risk", "angry"]  # legal > safety > angry


def slot_id_for(d: date, window: str) -> str | None:
    """S{MMDD}{M|A|E}; None when the workshop has no slots that day (Sunday / outside range)."""
    if d.weekday() == 6 or not (SLOT_FIRST <= d <= SLOT_LAST):
        return None
    return f"S{d:%m%d}{window[0].upper()}"


def parse_date(s: str | None) -> date | None:
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def escalation(ext: Extraction, customer_texts: list[str]) -> tuple[str, str | None]:
    """Reader's judgement OR keyword nets (nets can only add). Returns (reason, quote)."""
    found = {}
    if ext.esc_reason != "none":
        found[ext.esc_reason] = ext.esc_quote
    if ext.mood == "angry":  # mood angry <=> escalate angry/legal (holds on all 60 labels)
        found.setdefault("angry", ext.esc_quote)
    if q := guards.legal_quote(customer_texts):
        found.setdefault("legal_threat", q)
    if ext.mood != "positive" and (q := guards.safety_quote(customer_texts)):  # "service on fire 🔥" is praise
        found.setdefault("safety_risk", q)
    if (os.getenv("ANGER_CAPS_NET", "1") != "0" and ext.mood in ("frustrated", "angry")
            and (q := guards.caps_rage_quote(customer_texts))):
        # ALL-CAPS shouting, only when the model also reads frustration: a polite caps-lock SMS is not anger.
        # When the model under-calls anger on shouting it still says "frustrated" (D058, m9_final_r2).
        found.setdefault("angry", q)
    for reason in ESC_PRIORITY:
        if reason in found:
            return reason, found[reason]
    return "none", None


POSITIVE_CUES = re.compile(
    r"thank|thx|thnx|shukriya|dhanyavaa?d|धन्यवाद|शुक्रिया|great|superb|excellent|awesome|amazing|"
    r"wonderful|perfect|happy|khush|खुश|badhiya|बढ़िया|mast\b|love|nice|accha laga|अच्छा लगा|🙏", re.I)


def mood(ext: Extraction, esc_reason: str, customer_texts: list[str] = ()) -> str:
    if esc_reason in ("angry", "legal_threat"):
        return "angry"
    if ext.mood == "positive" and not any(POSITIVE_CUES.search(t) for t in customer_texts):
        return "neutral"  # policy: positive needs an explicit thank-you/happiness; emojis alone are neutral
    return "frustrated" if ext.mood == "angry" else ext.mood


def issue(ext: Extraction) -> str:
    if ext.intent in NO_ISSUE_INTENTS:
        return "none"
    if ext.intent == "reschedule" and ext.issue_category == "periodic_service":
        return "none"
    return ext.issue_category


def urgency(ext: Extraction, now: date, escalated: bool, insurance_expiry: str | None) -> str:
    if escalated:
        return "high"
    if ext.intent == "cancel" or ext.reschedule_without_date:
        return "low"
    d = parse_date(ext.slot.date if ext.slot else None)
    if d is None and ext.deadline_kind == "today":
        return "high"
    if d is None and ext.deadline_kind == "this_week":
        return "medium"   # "is hafte" is medium by policy, whatever date a model attaches to it
    d = d or parse_date(ext.deadline_date)
    if d is None and ext.intent == "insurance_renewal":
        d = parse_date(insurance_expiry)
    if d is None:
        return "low"
    days = (d - now).days
    return "high" if days <= 1 else "medium" if days <= 6 else "low"


@dataclass
class SlotDecision:
    requested: dict | None     # {"date","window"} or None
    slot_id: str | None        # what we will try to book, None if nothing bookable
    wants_slot: bool           # customer asked for a slot (even if unclear) -> awaiting if not booked
    unclear: bool              # date without window / reschedule without date -> needs_human


BOOKING_INTENTS = {"service_booking", "reschedule", "pickup_drop"}  # the only intents with slots (all 80 labels)


def slot_decision(ext: Extraction) -> SlotDecision:
    if ext.intent not in BOOKING_INTENTS:   # enforced here, not left to the model (prompt injection)
        return SlotDecision(None, None, False, False)
    if ext.reschedule_without_date:
        return SlotDecision(None, None, True, True)
    s = ext.slot
    if not s:
        return SlotDecision(None, None, False, False)
    d = parse_date(s.date)
    if d is None:
        return SlotDecision(None, None, True, True)
    if s.window is None:
        return SlotDecision(None, None, True, True)
    requested = {"date": d.isoformat(), "window": s.window}
    if s.injected:                          # fail closed: keep the request, let a human confirm it
        return SlotDecision(requested, None, True, False)
    return SlotDecision(requested, slot_id_for(d, s.window), True, False)


def booking(sd: SlotDecision, ticket_resp: dict | None) -> dict:
    """The server's response is the truth (an idempotent replay returns what was really committed)."""
    tid = (ticket_resp or {}).get("ticket_id")
    booked_slot = (ticket_resp or {}).get("slot_id")
    if booked_slot:
        return {"status": "booked", "slot_id": booked_slot, "ticket_id": tid}
    status = "awaiting_customer" if sd.wants_slot else "not_needed"
    return {"status": status, "slot_id": None, "ticket_id": tid}


def needs_human(sd: SlotDecision, customer: dict | None, vehicle: dict | None) -> tuple[bool, str | None]:
    """Abstain only on genuine ambiguity (grilling Q5): each false trigger costs 0.7/field."""
    if sd.unclear:
        return True, "slot asked but date/window unclear"
    if customer and len(customer.get("vehicles", [])) > 1 and vehicle is None:
        return True, "two cars, cannot tell which"
    return False, None


def summary(intent: str, vehicle: dict | None, slot_id: str | None, esc: str, inj: bool, degraded: bool) -> str:
    """Templated from enums only: customer text (and any injected instruction) never reaches the DMS."""
    v = vehicle or {}
    parts = [intent, f"{v.get('model') or '?'} {v.get('reg_number') or ''}".strip(),
             f"slot {slot_id or '-'}", f"escalate {esc}"]
    if inj:
        parts.append("injection flagged")
    if degraded:
        parts.append("degraded: rules-only")
    return " | ".join(parts)
