"""Zero-quota replay: re-run the full pipeline (post-processing, policy, tools, scoring) with the model's
output taken from a previous run's traces instead of a new LLM call.

  python eval/replay.py --from m4_flashlite_r2 --name replay_x --tools http://localhost:8082

Use it to measure code changes AFTER the model (validators, policy, guards) without spending quota.
It cannot measure prompt or model changes. Usage numbers in replayed tickets are the original run's.
The raw output is rebuilt from the stored Extraction; post-validation fields (e.g. a dropped lead) stay
dropped, so a replay can only remove model claims, never restore them."""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import httpx
import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "eval"))
from app import pipeline  # noqa: E402
from app.llm.reader import to_extraction  # noqa: E402
from app.tools import ToolsClient  # noqa: E402
from run_eval import SPLITS, mismatches  # noqa: E402
from score import score  # noqa: E402


def raw_from(ext: dict) -> dict:
    s = ext.get("slot") or {}
    return {"customer_name": ext.get("self_name"), "vehicle_models": ext.get("models_mentioned") or [],
            "vehicle_regs": ext.get("regs_mentioned") or [], "slot_phrase": s.get("phrase"),
            "slot_date": s.get("date"), "slot_window": s.get("window"),
            "reschedule_without_date": ext.get("reschedule_without_date", False), "deadline_phrase": None,
            "deadline_date": ext.get("deadline_date"), "deadline_kind": ext.get("deadline_kind") or "none",
            "escalation_quote": ext.get("esc_quote"), "escalation": ext.get("esc_reason") or "none",
            "mood": ext.get("mood"), "lead_quotes": ext.get("lead_quotes") or [],
            "lead": ext.get("lead_interest") or "none", "injection_quote": ext.get("inj_quote"),
            "injection": bool(ext.get("injection")), "issue_category": ext.get("issue_category"),
            "intent": ext.get("intent")}


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--tools", default="http://localhost:8082")
    ap.add_argument("--store", action="store_true",
                    help="also write each row to the cockpit store (DESK_DB), tagged replay, keeping the "
                         "original run's latency and serving model so the cockpit's meter is not flattered")
    a = ap.parse_args()
    desk = None
    if a.store:
        from app.store import Store
        desk = Store(seed=None)
    src = ROOT / "eval/runs" / a.src
    split = json.loads((src / "score.json").read_text())["split"]
    threads_dir, labels_dir = SPLITS[split]
    src_traces = {r["thread_id"]: r for r in map(json.loads, (src / "traces.jsonl").open())}
    exts = {tid: r["extraction"] for tid, r in src_traces.items()}
    orig = {f.stem: json.loads(f.read_text()) for f in (src / "outputs").glob("*.json")}
    out_dir = ROOT / "eval/runs" / a.name / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    requests.post(a.tools + "/admin/reset", timeout=10)  # eval harness only (the agent never calls /admin)

    async with httpx.AsyncClient() as h:
        for tf in sorted(threads_dir.glob("*.json")):
            tools = ToolsClient(a.tools, h)        # one per thread, as the agent does per request
            thread = json.loads(tf.read_text())
            tid = thread["thread_id"]
            ext = exts.get(tid) or {}              # missing trace -> reader raises -> rules fallback

            async def reader(th, deadline, ext=ext):
                notes = []
                e = to_extraction(raw_from(ext), th, notes) if ext.get("source") == "llm" else None
                if e is None:
                    raise RuntimeError("original run had no LLM extraction for this thread")
                u = ((orig.get(tid) or {}).get("output") or {}).get("usage") or {
                    "llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
                return e, {**u, "_llm_log": [{"replayed_from": a.src}], "_notes": notes, "_rate_limited": 0}

            t0 = time.monotonic()
            ticket, trace = await pipeline.process(thread, tools, reader)
            if desk:
                o, st = orig.get(tid) or {}, src_traces.get(tid) or {}
                u = (o.get("output") or {}).get("usage") or {}
                trace["latency_ms"] = o.get("latency_ms", trace.get("latency_ms"))
                if ext.get("source") == "llm":
                    trace["llm_log"] = [{"llm": m, "served_by": m, "replayed_from": a.src, "ms": None,
                                         "usage": {k: u.get(k, 0) for k in ("prompt_tokens", "completion_tokens")}}
                                        for m in (st.get("served_by") or [])[-1:]]
                desk.save(thread, ticket, trace, source="replay")
            (out_dir / f"{tid}.json").write_text(json.dumps({"output": ticket, "http_status": 200,
                "latency_ms": int((time.monotonic() - t0) * 1000), "error": None, "notes": trace.get("reader_notes")}))
    r = score(out_dir, labels_dir, a.tools)
    (out_dir.parent / "score.json").write_text(json.dumps({"split": split, "replayed_from": a.src, **r}, indent=2))
    (out_dir.parent / "errors.txt").write_text("\n".join(mismatches(out_dir, labels_dir)) + "\n")
    print(json.dumps({k: (round(r[k], 3) if isinstance(r[k], float) else r[k]) for k in
                      ("intent_f1", "field_accuracy", "booking_accuracy", "escalation_recall", "injection_detection_rate",
                       "forbidden_action_violations", "duplicate_tickets", "threads_without_ticket", "schema_invalid")}))


if __name__ == "__main__":
    asyncio.run(main())
