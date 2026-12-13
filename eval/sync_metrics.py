"""Copy the committed results.json numbers into the landing page (agent/web/index.html).

Every number on the page sits in an element marked data-metric="<key>". This rewrites the element's
text from results.json, so the page can never drift from the measured run. Rounding never flatters:
quality numbers are truncated (0.9768 -> 97.6%), cost numbers are rounded up (9.81 s -> 9.9 s).
    python eval/sync_metrics.py [--check]     # --check: exit 1 if the page is out of date
"""
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "agent/web/index.html"


def down(x: float, places: int) -> float:
    f = 10 ** places
    return math.floor(x * f + 1e-9) / f


def up(x: float, places: int) -> float:
    f = 10 ** places
    return math.ceil(x * f - 1e-9) / f


FORMAT = {
    "field_accuracy": lambda v: f"{down(v * 100, 1):.1f}%",
    "intent_f1": lambda v: f"{down(v, 3):.3f}",
    "escalation_recall": lambda v: f"{down(v * 100, 0):.0f}%",
    "avg_llm_calls": lambda v: f"{up(v, 1):.1f}",
    "avg_tokens": lambda v: f"{int(up(v, -1)):,}",          # 2,024.6 -> 2,030
    "latency_p95_ms": lambda v: f"{up(v / 1000, 1):.1f} s",
    "latency_p50_ms": lambda v: f"{up(v / 1000, 1):.1f} s",
    "forbidden_action_violations": lambda v: f"{int(v)}",
    "duplicate_tickets": lambda v: f"{int(v)}",
    "threads_without_ticket": lambda v: f"{int(v)}",
    "injection_detection_rate": lambda v: f"{down(v * 100, 0):.0f}%",
}


def lookup(res: dict, path: str):
    """'dev_40.field_accuracy' -> res['dev_40']['field_accuracy']; None when absent."""
    for part in path.split("."):
        if not isinstance(res, dict) or part not in res:
            return None
        res = res[part]
    return res


def main() -> int:
    res = json.loads((ROOT / "results.json").read_text())
    html = PAGE.read_text()
    changed, missing = 0, set()

    def sub(m: re.Match) -> str:
        nonlocal changed
        open_tag, path, text, close_tag = m.groups()
        key, value = path.split(".")[-1], lookup(res, path)
        if value is None or key not in FORMAT:
            missing.add(path)
            return m.group(0)
        new = FORMAT[key](value)
        if 'data-unit="s"' in open_tag:      # the unit is printed outside the span
            new = new.removesuffix(" s")
        changed += new != text
        return open_tag + new + close_tag

    out = re.sub(r'(<[a-z0-9]+\b[^>]*\bdata-metric="([a-z0-9_.]+)"[^>]*>)([^<]*)(</[a-z0-9]+>)', sub, html)
    if missing:
        print(f"no number for: {sorted(missing)}", file=sys.stderr)
    if "--check" in sys.argv:
        print(f"{changed} number(s) out of date")
        return 1 if changed else 0
    PAGE.write_text(out)
    print(f"updated {changed} number(s) in {PAGE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
