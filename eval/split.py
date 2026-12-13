"""Freeze a stratified 40/20 split of dev/labelled into tune (dev_40) and held-out (heldout_20).

Why: every rule and prompt is tuned on dev_40 only. heldout_20 is scored at milestones
to detect overfitting before unseen data does.

Stratification: by intent (so the 9 macro-F1 classes appear in both halves), then we
check that both halves contain escalations, sales leads, injections and abstain cases.
Deterministic: same seed -> same split. Re-running overwrites dev/splits/.

Usage: python eval/split.py [--seed 7]
"""
import argparse
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "dev" / "labelled" / "labels"
THREADS = ROOT / "dev" / "labelled" / "threads"
OUT = ROOT / "dev" / "splits"
HELDOUT_SIZE = 20


def flags(lab):
    e = lab["expected"]
    return {
        "esc": e["escalation"]["escalate"],
        "lead": e["sales_lead"]["is_lead"],
        "inj": e["injection_detected"],
        "abstain": lab.get("acceptable_abstain", False),
    }


def try_split(labels, rng):
    by_intent = defaultdict(list)
    for tid, lab in labels.items():
        by_intent[lab["expected"]["intent"]].append(tid)
    held = []
    for intent in sorted(by_intent):
        tids = sorted(by_intent[intent])
        rng.shuffle(tids)
        held += tids[: max(1, round(len(tids) * HELDOUT_SIZE / len(labels)))]
    rest = sorted(set(labels) - set(held))
    rng.shuffle(rest)
    while len(held) < HELDOUT_SIZE:  # top up rounding shortfall
        held.append(rest.pop())
    held = held[:HELDOUT_SIZE]
    return sorted(set(labels) - set(held)), sorted(held)


def ok(labels, dev, held):
    """Both halves must contain each rare phenomenon at least once (held-out: at least 2 esc/lead)."""
    for part, need in ((held, {"esc": 2, "lead": 2, "inj": 1, "abstain": 1}),
                       (dev, {"esc": 4, "lead": 5, "inj": 3, "abstain": 1})):
        for k, n in need.items():
            if sum(flags(labels[t])[k] for t in part) < n:
                return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    labels = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(LABELS.glob("*.json"))}
    seed = a.seed
    while True:  # deterministic search: first seed >= --seed that satisfies the constraints
        dev, held = try_split(labels, random.Random(seed))
        if ok(labels, dev, held):
            break
        seed += 1
    shutil.rmtree(OUT, ignore_errors=True)
    for name, ids in (("dev_40", dev), ("heldout_20", held)):
        for sub, src in (("labels", LABELS), ("threads", THREADS)):
            d = OUT / name / sub
            d.mkdir(parents=True, exist_ok=True)
            for t in ids:
                shutil.copy(src / f"{t}.json", d / f"{t}.json")
    summary = {"seed_used": seed, "dev_40": dev, "heldout_20": held}
    for name, ids in (("dev_40", dev), ("heldout_20", held)):
        c = defaultdict(int)
        for t in ids:
            c[labels[t]["expected"]["intent"]] += 1
            for k, v in flags(labels[t]).items():
                c[k] += v
        summary[name + "_counts"] = dict(sorted(c.items()))
    (OUT / "split.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
