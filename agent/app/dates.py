"""Deterministic date/window rules (Hinglish, Hindi, English).

Used two ways: (1) the calendar block given to the LLM, (2) a cross-check that corrects the LLM
only when the rule is certain: e.g. the customer's phrase names a weekday and the LLM's date
falls on a different weekday. Everything is relative to the date of the MESSAGE that contains
the phrase ("kal" sent on 11 Jan = 12 Jan), never to today's real date."""
import re
from datetime import date, datetime, timedelta

_I = re.IGNORECASE

WEEKDAYS = [  # index = date.weekday()
    r"monday|mon\b|somvar|somwar|सोमवार",
    r"tuesday|tue\b|tues\b|mangalvar|mangalwar|मंगलवार",
    r"wednesday|wed\b|budhvar|budhwar|बुधवार",
    r"thursday|thu\b|thurs\b|guruvar|guruwar|veervar|गुरुवार|वीरवार",
    r"friday|fri\b|shukravar|shukrawar|शुक्रवार",
    r"saturday|sat\b|shanivar|shaniwar|शनिवार",
    r"sunday|sun\b|ravivar|raviwar|itvaar|itwar|रविवार|इतवार",
]
_WEEKDAY_RE = [re.compile(rf"(?<![\wऀ-ॿ])(?:{p})", _I) for p in WEEKDAYS]

PART_OF_DAY = [  # day-part words beat clock hours ("subah 7 baje" = morning)
    ("morning", r"subah|subha|सुबह|morning|\bmorn\b|savere|सवेरे"),
    ("afternoon", r"dopahar|dopehar|दोपहर|afternoon|\bnoon\b|lunch ke baad"),
    ("evening", r"shaam|sham\b|शाम|evening|\braat\b|रात|\bnight\b"),
]
HINDI_HOURS = {"ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
               "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
               "dhai": 2, "dedh": 1}
_CLOCK = re.compile(r"(?<!\d)(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|baje|bje|o'?clock)?", _I)
_HINDI_CLOCK = re.compile(r"(?:saadhe\s+|sade\s+)?\b(" + "|".join(HINDI_HOURS) + r")\s+(baje|bje)", _I)


def window_of_hour(h: int, explicit_ampm: str | None = None) -> str:
    if explicit_ampm:
        if explicit_ampm.lower().startswith("p") and h < 12:
            h += 12
    elif 1 <= h <= 7:  # a bare 1-7 means pm in service-desk talk ("around 2", "5 baje")
        h += 12
    return "morning" if h < 12 else "afternoon" if h < 17 else "evening"


def window_from_text(phrase: str) -> str | None:
    """Resolve a time-of-day phrase to a slot window; None if the phrase has no time."""
    if not phrase:
        return None
    for window, rx in PART_OF_DAY:
        if re.search(rx, phrase, _I):
            return window
    m = _HINDI_CLOCK.search(phrase)
    if m:
        return window_of_hour(HINDI_HOURS[m.group(1).lower()])
    for m in _CLOCK.finditer(phrase):
        h, suffix = int(m.group(1)), m.group(3)
        if suffix or re.search(r"\b(by|around|at|se pehle|tak)\s*$", phrase[:m.start()], _I):
            if 0 < h <= 23:
                return window_of_hour(h, suffix if suffix and suffix.lower()[0] in "ap" else None)
    return None


def named_weekday(phrase: str) -> int | None:
    hits = [i for i, rx in enumerate(_WEEKDAY_RE) if rx.search(phrase or "")]
    return hits[-1] if hits else None  # "Tuesday nahi, Thursday" -> last named


def next_weekday(after: date, wd: int, skip_this_week: bool = False) -> date:
    days = (wd - after.weekday()) % 7 or 7
    d = after + timedelta(days=days)
    return d + timedelta(days=7) if skip_this_week else d


def relative_day(phrase: str, msg_date: date) -> date | None:
    p = phrase or ""
    if re.search(r"\bparso|परसों|day after tomorrow", p, _I):
        return msg_date + timedelta(days=2)
    if re.search(r"\bkal\b|कल|tomorrow|\btmrw\b|\btmr\b|\bkl\b", p, _I):
        return msg_date + timedelta(days=1)
    if re.search(r"\baaj\b|आज|today|tonight", p, _I):
        return msg_date
    return None


def day_of_month(phrase: str, msg_date: date) -> date | None:
    m = re.search(r"(?<!\d)(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:tareekh|tarikh|तारीख|ko\b|jan|january|feb|february)?",
                  phrase or "", _I)
    if not m or not re.search(r"tareekh|tarikh|तारीख|\d\s*(st|nd|rd|th)\b|\d+\s*ko\b|jan|feb|\bthe\s+\d", phrase, _I):
        return None
    day = int(m.group(1))
    month = 2 if re.search(r"\bfeb", phrase, _I) else None
    try:
        if month:
            return date(msg_date.year, month, day)
        d = date(msg_date.year, msg_date.month, day)
        if d < msg_date:  # "5 tareekh" on the 20th -> next month
            d = date(msg_date.year + (msg_date.month == 12), msg_date.month % 12 + 1, day)
        return d
    except ValueError:
        return None


HINDI_DAYS = {"gyarah": 11, "barah": 12, "baarah": 12, "terah": 13, "chaudah": 14, "pandrah": 15, "pandreh": 15,
              "solah": 16, "satrah": 17, "athrah": 18, "atharah": 18, "unnees": 19, "unnis": 19, "bees": 20,
              "ikkees": 21, "ikkis": 21, "bais": 22, "baais": 22, "teis": 23, "tees": 30, "chaubees": 24,
              "chaubis": 24, "pachchees": 25, "pachees": 25, "chhabbees": 26, "chabbis": 26, "sattaees": 27,
              "sattais": 27, "atthaees": 28, "atthais": 28, "untees": 29, "untis": 29, "iktees": 31, "ikattis": 31}
# A day number next to a date marker ("18 ko", "26 shaam", "19 तारीख", "10 फरवरी", "ikkees ko").
_DAY_NEAR_MARK = re.compile(
    r"(?<![\d,.:])(\d{1,2}|" + "|".join(HINDI_DAYS) + r")(?![\d:]|[,.]\d)\s*(?:st|nd|rd|th)?\s*"
    r"(tareekh|tarikh|तारीख|ko\b|को|wal[aie]\b|jan|feb|जनवरी|फरवरी|subah|shaam|sham\b|dopahar|raat|"
    r"morning|afternoon|evening|सुबह|शाम|दोपहर)", _I)


def dates_named(text: str, msg_date: date) -> set[date]:
    """Every date this text could name by our rules (generous: all weekdays, this and next week,
    every clause's day of month, every day number beside a date marker). Used to ground a
    model-reported slot date in a trusted (non-forwarded) message."""
    out = {relative_day(text, msg_date)}
    out |= {day_of_month(c, msg_date) for c in re.split(r"[,.;!?\n।]|\baur\b|\band\b", text or "")}
    for n, mark in _DAY_NEAR_MARK.findall(text or ""):
        day = HINDI_DAYS.get(n.lower()) or int(n)
        out.add(day_of_month(f"{day} {'feb' if mark.lower() in ('feb', 'फरवरी') else 'tareekh'}", msg_date))
    for wd, rx in enumerate(_WEEKDAY_RE):
        if rx.search(text or ""):
            out |= {next_weekday(msg_date, wd), next_weekday(msg_date, wd, True)}
    return {d for d in out if d}


def check_date(phrase: str, llm_date: date | None, msg_date: date, context: str = "") -> tuple[date | None, str]:
    """Return (date, note). Overrides the LLM only on a certain contradiction.
    context: the whole message the phrase came from; a contrast ("is Friday nahi") may sit outside the phrase."""
    rel = relative_day(phrase, msg_date)
    if rel and not named_weekday(phrase):
        return rel, ("rule: relative day" if rel != llm_date else "ok")
    dom = day_of_month(phrase, msg_date)
    if dom is None and re.search(r"(?<!\d)(\d{1,2})(st|nd|rd|th)\b", phrase or "", _I):
        dom = day_of_month(phrase, msg_date)
    if dom is not None:  # an explicit day of month ("Saturday the 23rd") is the strongest signal
        nums = re.findall(r"(?<![\d:])(\d{1,2})(?!\s*(?:baje|bje|am|pm|:|\d))", phrase or "", _I)  # days, not clock times
        named = [d for x in nums if 1 <= int(x) <= 31 and (d := day_of_month(f"{x} tareekh", msg_date))]
        if len(set(named)) > 1:  # "19 se 26", "20 nahi, 22": not certain which; keep the model's if it is one of them
            return (llm_date, "ok") if llm_date in named else (named[-1], "rule: day of month (last named)")
        return dom, ("ok" if llm_date == dom else "rule: day of month")
    wd = named_weekday(phrase)
    if wd is not None:
        # The rule is certain about which occurrence: the coming one ("next Monday" too),
        # or the one after when contrasted ("is Friday nahi... next Fri").
        skip = bool(re.search(r"\b(next|agle|agla|agli)\b", phrase, _I)) and bool(
            re.search(r"\b(is|this)\s+\w+\s+nahi|\bnot this\b", f"{phrase} {context}", _I))
        expected = next_weekday(msg_date, wd, skip)
        if msg_date.weekday() == wd and re.search(r"\b(aaj|today|this|is)\b", phrase, _I) and not skip:
            expected = msg_date
        return expected, ("ok" if llm_date == expected else "rule: weekday")
    return llm_date, "ok" if llm_date else "no date"


def calendar_block(now: datetime, days: int = 28) -> str:
    """Compact calendar the LLM uses to resolve dates (ISO date, weekday, closed/no-slot marks)."""
    start = now.date()
    lines = []
    for i in range(-3, days):
        d = start + timedelta(days=i)
        tag = " (today)" if i == 0 else " (tomorrow)" if i == 1 else ""
        if d.weekday() == 6:
            tag += " CLOSED-Sunday"
        elif not (date(2027, 1, 12) <= d <= date(2027, 2, 6)):
            tag += " no-slots"
        lines.append(f"{d.isoformat()} {d:%a}{tag}")
    return "\n".join(lines)
