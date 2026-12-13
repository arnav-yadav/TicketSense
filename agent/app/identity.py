"""Who is the customer, and which car? Deterministic: the tools are the source of truth.

Order (grilling Q3): a reg written in the thread decides first (a vehicle is stronger evidence
than a phone: 'wife ka number', friend's phone), then the phone of the earliest customer
message, then the other phones. Lookups run concurrently. A name never identifies on its own.
"""
import asyncio
import re
from datetime import date, timedelta

from .tools import ToolsClient

CANON = {  # canonical DB model -> aliases as customers write them (latin + Devanagari)
    "Honda City": ["city", "सिटी"],
    "Hyundai Creta": ["creta", "क्रेटा"],
    "Hyundai Venue": ["venue", "वेन्यू"],
    "Hyundai Verna": ["verna", "वर्ना"],
    "Hyundai i20": ["i20", "i 20", "आई20", "आई 20"],
    "Kia Seltos": ["seltos", "सेल्टोस"],
    "Kia Sonet": ["sonet", "सोनेट"],
    "MG Hector": ["hector", "हेक्टर"],
    "Mahindra Scorpio-N": ["scorpio", "scorpio-n", "scorpio n", "स्कॉर्पियो", "स्कार्पियो"],
    "Mahindra XUV700": ["xuv700", "xuv 700", "xuv", "एक्सयूवी"],
    "Maruti Baleno": ["baleno", "बलेनो"],
    "Maruti Brezza": ["brezza", "ब्रेज़ा", "ब्रेजा"],
    "Maruti Dzire": ["dzire", "desire", "डिजायर", "डिज़ायर"],
    "Maruti Swift": ["swift", "स्विफ्ट"],
    "Tata Nexon": ["nexon", "नेक्सन", "नेक्सॉन"],
    "Tata Punch": ["punch", "पंच"],
    "Toyota Glanza": ["glanza", "ग्लैंज़ा", "ग्लैंजा", "ग्लांजा"],
    "Toyota Innova Crysta": ["innova", "crysta", "इनोवा"],
}
_WORD = r"[\wऀ-ॿ]"  # treat Devanagari (incl. combining marks) as word characters
_ALIAS_RE = {m: re.compile(rf"(?<!{_WORD})(?:{'|'.join(map(re.escape, a))})(?!{_WORD})", re.I)
             for m, a in CANON.items()}
# "Baleno nahi, Punch hi" / "Sonet abhi theek hai" -> that car is NOT the one in focus
_NEGATED_AFTER = re.compile(r"^\W{0,3}(nahi|nahin|नहीं|not|abhi theek|theek hai|ठीक है|wali nahi)", re.I)

REG_RE = re.compile(r"(?<![A-Z0-9])([A-Z]{2})[\s\-.]*(\d{2})[\s\-.]*([A-Z]{1,3})[\s\-.]*(\d{4})(?![0-9])")


_PLATE = re.compile(r"[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{1,4}|\d{2}BH\d{4}[A-Z]{1,2}")  # state series and BH series


def is_plate(r) -> bool:
    """Model output is untrusted: only plate-shaped regs reach tool lookups and the ticket."""
    return isinstance(r, str) and len(r) <= 20 and bool(_PLATE.fullmatch(norm_reg(r) or ""))


def norm_reg(s: str | None) -> str | None:
    return None if not s else re.sub(r"[\s\-.]", "", s).upper()


def regs_in_text(texts: list[str]) -> list[str]:
    out = []
    for t in texts:
        for m in REG_RE.finditer(t.upper()):
            r = "".join(m.groups())
            if r not in out:
                out.append(r)
    return out


def models_in_text(texts: list[str]) -> list[str]:
    """Canonical models mentioned in focus (negated mentions dropped), in order of last mention."""
    hits = []
    for t in texts:
        for model, rx in _ALIAS_RE.items():
            for m in rx.finditer(t):
                if not _NEGATED_AFTER.search(t[m.end():m.end() + 25]):
                    hits.append((model, len(hits)))
    order = {}
    for model, i in hits:
        order[model] = i
    return [m for m, _ in sorted(order.items(), key=lambda kv: kv[1])]


def canonical_model(name: str | None) -> str | None:
    if not name:
        return None
    for model, rx in _ALIAS_RE.items():
        if model.lower() == name.lower() or rx.search(name):
            return model
    return None


def customer_phones(thread: dict) -> list[str]:
    """Distinct phones, customer messages first (earliest first), then dealer-addressed ones."""
    out = []
    msgs = thread["messages"]
    for m in [m for m in msgs if m["sender"] == "customer"] + [m for m in msgs if m["sender"] == "dealer"]:
        if m["phone"] not in out:
            out.append(m["phone"])
    return out


async def resolve_customer(tools: ToolsClient, thread: dict, deadline: float,
                           extra_regs: list[str] = ()) -> tuple[dict | None, str]:
    texts = [m["text"] for m in thread["messages"] if m["type"] != "forwarded"]
    regs = regs_in_text(texts)
    regs += [r for r in (norm_reg(x) for x in extra_regs) if r and r not in regs]
    phones = customer_phones(thread)

    async def safe(coro):
        try:
            return await coro
        except Exception:
            return None

    results = await asyncio.gather(*[safe(tools.lookup(deadline, reg_number=r)) for r in regs],
                                   *[safe(tools.lookup(deadline, phone=p)) for p in phones])
    by_reg, by_phone = results[:len(regs)], results[len(regs):]
    for r, c in zip(regs, by_reg):
        if c:
            return c, f"reg {r}"
    for p, c in zip(phones, by_phone):
        if c:
            return c, f"phone {p}"
    return None, "not found"


def choose_vehicle(customer: dict | None, thread: dict, intent: str, now: date,
                   llm_models: list[str] = (), llm_regs: list[str] = ()) -> tuple[dict | None, str]:
    """Pick the vehicle in focus (grilling Q4). Returns ({model, reg_number} | None, reason)."""
    texts = [m["text"] for m in thread["messages"] if m["type"] != "forwarded"]
    if customer is None:  # new customer: vehicle from the text itself
        regs = regs_in_text(texts) or [norm_reg(r) for r in llm_regs if r]
        models = [canonical_model(m) for m in llm_models] or models_in_text(texts)
        models = [m for m in models if m]
        if regs or models:
            return {"model": models[-1] if models else None, "reg_number": regs[0] if regs else None}, "from text"
        return None, "unknown customer"
    cars = customer["vehicles"]
    if len(cars) == 1:
        return cars[0], "only car"
    regs = set(regs_in_text(texts)) | {norm_reg(r) for r in llm_regs if r}
    for c in cars:
        if norm_reg(c["reg_number"]) in regs:
            return c, "reg mentioned"
    rule_named = models_in_text(texts)  # negation-aware ("Baleno nahi, Punch hi" -> Punch)
    cust_named = models_in_text([m["text"] for m in thread["messages"]
                                 if m["sender"] == "customer" and m["type"] != "forwarded"])
    named = [canonical_model(m) for m in llm_models] if llm_models else rule_named
    named += [m for m in cust_named if m not in named]   # a car the customer named counts even if the reader missed it
    owned = [c for c in cars if c["model"] in named]
    if len(owned) > 1:  # several owned cars mentioned: keep the ones not negated in the text
        kept = [c for c in owned if c["model"] in rule_named]
        owned = kept or owned
    if len(owned) > 1:  # the customer's own words decide; cars only the dealer named ("i20 ya Verna?") do not
        by_cust = [c for c in owned if c["model"] in cust_named]
        if len(by_cust) == 1:
            return by_cust[0], "model named by the customer"
        if not by_cust:
            owned = []
    if owned:
        if len(owned) > 1 and llm_models:   # the reader lists the car in focus first
            owned.sort(key=lambda c: named.index(c["model"]))
            return owned[0], "model mentioned (reader order)"
        if len(owned) > 1:
            owned.sort(key=lambda c: rule_named.index(c["model"]))
            return owned[-1], "model mentioned (last)"
        return owned[0], "model mentioned"
    if intent in ("status_query", "complaint"):
        with_job = [c for c in cars if c.get("open_job")]
        if len(with_job) == 1:
            return with_job[0], "only car with open job"
    if intent == "insurance_renewal":
        soon = [c for c in cars if c.get("insurance_expiry")
                and date.fromisoformat(c["insurance_expiry"]) <= now + timedelta(days=30)]
        if len(soon) == 1:
            return soon[0], "only policy expiring"
    return None, "two cars, ambiguous"
