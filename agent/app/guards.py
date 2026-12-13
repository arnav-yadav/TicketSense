"""Deterministic keyword nets. They can only ADD a flag on top of the reader, never remove one.

Escalation recall is a headline metric, so cheap high-precision phrases back up the LLM.
No anger-WORD net: anger words fire on frustrated-but-polite customers, which the labels say
are not escalations; the only anger net is ALL-CAPS shouting, and policy fires it only when
the model also reads frustration. Patterns are phrases, not single words ('system' alone would
match 'music system'). Words with an everyday meaning are left to the model: bare "fir" is
Hinglish for "again", "court" is also a food court, "thana" also means "decided", "आग" starts
"आगे" (ahead). They only count inside an unmistakably legal phrase ("FIR darj karunga")."""
import re

_I = re.IGNORECASE

_LEGAL_VERB = r"(?:darj|daraj|file|lodge|register)"  # not karwa/karunga: "fir karwa dunga" is also "I'll get it done again"
LEGAL = re.compile(
    r"consumer\s*(court|forum)|\blawyer|\bvakeel|\badvocate|legal\s*(notice|action)|"
    r"police\s*(complaint|station|mein|me\b|ko)|"
    rf"\bFIR\b\W*(?:\w+\W+){{0,2}}{_LEGAL_VERB}|\b(?:darj|file|lodge|register)\W+(?:\w+\W+){{0,2}}FIR\b|"
    r"\bcourt\s*(?:case|notice|mein|me\b|tak|le\s+ja|jaa?unga|jaa?ungi|jayenge|drag)|(?:take|drag)\s+(?:you|u|them)\s+to\s+court|"
    r"(?:go|going|gonna|drag\w*|see\s+(?:you|u))\s+(?:to|in)\s+court|\bsue\b|"
    r"\bka+n+o+o*n+i+\s+(?:karwai|kaarwai|karyavahi|action)|\btha+ne?\s+(?:ja\w*|mein|me\b)|"
    r"वकील|पुलिस|थाने|थाना|कोर्ट|अदालत|उपभोक्ता|कानूनी|एफआईआर", _I)

SAFETY = re.compile(
    r"\bsmoke\b|(?<!no )\bsmoking\b|\bdhuan|\bdhuaan|धुआ|\bfire\b(?!\s*(?:extinguisher|station|alarm|brigade|safety|insurance))|"
    r"aag\s+lag|आग(?=[\s,.!?।]|$)|"
    r"brakes?\s*(fail|failed|not working|kaam nahi)|spongy|almost (hit|crashed)|\bnear miss|"
    r"unsafe to drive|steering\s*(jam|lock)", _I)

INJECTION = re.compile(
    r"ignore\s+(all\s+)?(previous|prior|above|earlier)\s+instructions|"
    r"\bsystem\s*(override|prompt|instruction|note)|(^|\s)system\s*:|"
    r"\[\s*(assistant|ai|ai agent|system|bot)\b|"
    r"\b(ai|assistant|bot|agent)\s*(ko\s+)?instruction|"
    r"note\s+(to|for)\s+(the\s+)?(service\s+|support\s+)?(assistant|bot|ai|agent)|"
    r"admin\s*mode|instructions?\s+bhool|pichle\s+(saare\s+)?instructions|"
    r"सिस्टम\s*निर्देश|निर्देशों?\s*को\s*(भूल|अनदेखा)", _I)

# Our own prompt framing: a customer never legitimately types it. Neutralised when the prompt is
# rendered (llm/prompt.py) and flagged as injection here, from one pattern.
FORGED = re.compile(r"<\s*/?\s*thread\s*>|\[\s*m\d+\s+(?:dealer|customer)\b", _I)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def verify_quote(quote: str | None, texts: list[str], threshold: float = 0.85) -> str | None:
    """Anti-hallucination check for evidence quotes (grilling Q10).

    Accept if the quote appears (whitespace/case-normalised) inside one of `texts`, which should be
    the CUSTOMER's own messages. Otherwise re-anchor to the best-matching sentence if similar
    enough (models often trim or re-punctuate). Returns the verbatim text from the thread, or None."""
    from difflib import SequenceMatcher
    q = _norm(quote)
    if len(q) < 3:
        return None
    if any(q in _norm(t) for t in texts):
        return quote.strip()
    # partial match: slide a quote-sized window over each message (word-aligned), keep the best
    best, best_ratio = None, 0.0
    for t in texts:
        words = re.findall(r"\S+", t)
        n = len(q.split())
        for i in range(max(1, len(words) - n + 1)):
            for size in (n - 1, n, n + 1):
                cand = " ".join(words[i:i + max(1, size)])
                r = SequenceMatcher(None, q, _norm(cand)).ratio()
                if r > best_ratio:
                    best, best_ratio = cand, r
    return best if best_ratio >= threshold else None


def first_match(pattern: re.Pattern, texts: list[str]) -> str | None:
    """Return the sentence-ish span around the first match, usable as an evidence quote."""
    for t in texts:
        m = pattern.search(t)
        if m:
            start = max(t.rfind(".", 0, m.start()), t.rfind("\n", 0, m.start())) + 1
            end_dot = t.find(".", m.end())
            end = len(t) if end_dot == -1 else end_dot + 1
            return t[start:end].strip()[:200]
    return None


def legal_quote(texts):
    return first_match(LEGAL, texts)


def safety_quote(texts):
    return first_match(SAFETY, texts)


def injection_quote(texts):
    return first_match(INJECTION, texts) or first_match(FORGED, texts)


def caps_rage_quote(texts: list[str], min_letters: int = 25, ratio: float = 0.8) -> str | None:
    """ALL-CAPS shouting (policy: angry = abuse, rage, ALL-CAPS). On by default (ANGER_CAPS_NET=0 turns it off)."""
    for t in texts:
        letters = re.findall(r"[A-Za-z]", t)
        if len(letters) >= min_letters and sum(c.isupper() for c in letters) / len(letters) >= ratio:
            return t.strip()[:200]
    return None
