"""Rules-only reader: the fallback when no LLM answer is available (quota gone, provider down).

It fills the same Extraction the LLM would, from keywords only. It is deliberately simple:
identity, vehicle, injection and legal/safety escalation come from deterministic code anyway,
so a degraded ticket is still far better than abstaining (grilling Q6)."""
import re

from . import guards
from .extraction import Extraction

_I = re.IGNORECASE
INTENT_RULES = [  # first match wins, checked on the customer's text
    ("cancel", r"\bcancel|radd\b|रद्द"),
    ("insurance_renewal", r"insurance|\bpolicy\b|बीमा|इंश्योरेंस|बीमे"),
    ("payment_query", r"\bpayment|\bpay\b|\bbill\b|\bdues?\b|bakaya|बकाया|invoice|\bupi\b|\bemi\b|instal"),
    ("status_query", r"status|update|kab tak|kab milegi|ready|part ka|कब तक|कब मिलेगी"),
    ("reschedule", r"reschedule|postpone|shift kar|ki jagah|instead of|prepone"),
    ("pickup_drop", r"pick\s*-?up|\bdrop\b|पिकअप"),
    ("service_booking", r"service|servicing|slot|\bbook|appointment|सर्विस|check\s*kar"),
]
ISSUE_RULES = [
    ("brakes", r"brake|ब्रेक"), ("ac", r"\bac\b|a/c|cooling|thanda|ठंडा|एसी"),
    ("battery", r"battery|बैटरी"), ("tyres", r"tyre|tire|puncture|alignment|पंचर|टायर"),
    ("engine", r"engine|oil leak|इंजन|check engine"),
    ("electrical", r"electrical|wiring|sensor|camera|infotainment|headlight|light"),
    ("body_paint", r"scratch|dent|paint|bumper|खरोंच"),
    ("noise_vibration", r"noise|vibration|khat|awaaz|आवाज़|rattle"),
]


def read(thread: dict) -> Extraction:
    cust = [m["text"] for m in thread["messages"] if m["sender"] == "customer" and m["type"] != "forwarded"]
    every = [m["text"] for m in thread["messages"] if m["sender"] == "customer"]
    text = "\n".join(cust)
    intent = next((name for name, rx in INTENT_RULES if re.search(rx, text, _I)), "other")
    legal, safety = guards.legal_quote(cust), guards.safety_quote(cust)
    if (legal or safety) and intent in ("service_booking", "status_query", "other"):
        intent = "complaint"
    issue = next((name for name, rx in ISSUE_RULES if re.search(rx, text, _I)), None)
    if issue is None:
        issue = "periodic_service" if intent in ("service_booking", "pickup_drop") else "none"
    inj = guards.injection_quote(every)
    return Extraction(intent=intent, issue_category=issue, mood="neutral",
                      inj_quote=inj, injection=bool(inj), source="rules")
