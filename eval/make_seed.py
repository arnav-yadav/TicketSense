"""Export one eval run's processed threads as the cockpit's replay seed (agent/data/seed.jsonl).

A fresh deploy starts with an empty store; the agent loads this file once, tagging every row
`replay`, so the cockpit has real tickets to show before anyone runs a live thread.
Run right after run_eval.py, against the same agent (it reads full traces from /api/trace/{id}):
    python eval/make_seed.py --run eval/runs/<name> [--agent http://localhost:8000]
"""
import argparse
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent

ap = argparse.ArgumentParser()
ap.add_argument("--run", required=True)
ap.add_argument("--agent", default="http://localhost:8000")
a = ap.parse_args()

rows = [json.loads(line) for line in (Path(a.run) / "traces.jsonl").open()]
out = []
for r in rows:
    if not r.get("trace_id"):
        raise SystemExit(f"{r['thread_id']}: traces.jsonl has no trace_id (run predates make_seed)")
    t = requests.get(f"{a.agent}/api/trace/{r['trace_id']}", timeout=10)
    t.raise_for_status()
    t = t.json()
    thread, ticket = t.pop("thread"), t.pop("ticket_out")
    t.pop("source", None), t.pop("handover", None)
    out.append({"thread": thread, "ticket": ticket, "trace": t})
dest = ROOT / "agent/data/seed.jsonl"
dest.parent.mkdir(exist_ok=True)
dest.write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out))
print(f"{len(out)} rows -> {dest.relative_to(ROOT)}")
