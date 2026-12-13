"""95% bootstrap confidence intervals (threads resampled with replacement) for a scored run.

  python eval/bootstrap.py m4_flashlite_r1 [m4_gemma31b_r1 ...]

Per-thread scoring reuses score.py's field_matches and copies its rules (needs_human = 0.3 per
field, or 1.0 if acceptable_abstain; invalid = 0). The point estimates are asserted to equal
score.json before any interval is printed, so the CI is about the same metric score.py computes."""
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run_eval import SPLITS  # noqa: E402
from score import FIELDS, field_matches  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def per_thread(run: str):
    s = json.loads((ROOT / "eval/runs" / run / "score.json").read_text())
    labels_dir = SPLITS[s["split"]][1]
    rows = []
    for lf in sorted(labels_dir.glob("*.json")):
        lab = json.loads(lf.read_text())
        exp, tid = lab["expected"], lab["thread_id"]
        rec = json.loads((ROOT / "eval/runs" / run / "outputs" / f"{tid}.json").read_text())
        out = rec.get("output") if rec.get("http_status") == 200 else None
        if out is None:
            fs, pred = 0.0, None
        else:
            fm = field_matches(out, exp)
            fs = (sum(1.0 if lab.get("acceptable_abstain") else 0.3 for _ in FIELDS) if out["needs_human"]
                  else sum(fm.values())) / len(FIELDS)
            pred = out["intent"]
        rows.append({"field": fs, "gold": exp["intent"], "pred": pred,
                     "ge": exp["escalation"]["escalate"], "pe": bool(out and out["escalation"]["escalate"])})
    return s, rows


def metrics(rows):
    field = sum(r["field"] for r in rows) / len(rows)
    tp, fp, fn = defaultdict(int), defaultdict(int), defaultdict(int)
    for r in rows:
        if r["pred"] == r["gold"]:
            tp[r["gold"]] += 1
        else:
            fn[r["gold"]] += 1
            if r["pred"] is not None:
                fp[r["pred"]] += 1
    classes = sorted({r["gold"] for r in rows})
    f1 = sum(2 * tp[c] / (2 * tp[c] + fp[c] + fn[c]) for c in classes) / len(classes)
    pos = [r for r in rows if r["ge"]]
    rec = sum(r["pe"] for r in pos) / len(pos) if pos else float("nan")
    return {"field_accuracy": field, "intent_f1": f1, "escalation_recall": rec}


def ci(rows, b=2000, seed=7):
    rng = random.Random(seed)
    draws = defaultdict(list)
    for _ in range(b):
        sample = [rows[rng.randrange(len(rows))] for _ in rows]
        for k, v in metrics(sample).items():
            if v == v:                      # skip NaN: a resample with no escalation threads at all
                draws[k].append(v)
    return {k: (sorted(v)[int(.025 * len(v))], sorted(v)[int(.975 * len(v)) - 1]) for k, v in draws.items()}


if __name__ == "__main__":
    for run in sys.argv[1:]:
        s, rows = per_thread(run)
        point = metrics(rows)
        for k in ("field_accuracy", "intent_f1", "escalation_recall"):
            assert abs(point[k] - s[k]) < 1e-9, (run, k, point[k], s[k])
        lo_hi = ci(rows)
        print(f"{run:22s} n={len(rows)}  " + "  ".join(
            f"{k} {point[k]:.3f} [{lo_hi[k][0]:.3f}, {lo_hi[k][1]:.3f}]" for k in point))
