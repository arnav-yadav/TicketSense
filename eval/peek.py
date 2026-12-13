"""Debug helper: show the LLM extraction + reader notes for given dev threads (dev_40 only)."""
import asyncio, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "agent"))
import httpx
from app.llm.reader import LLMReader

async def main(ids):
    async with httpx.AsyncClient() as h:
        r = LLMReader(h)
        for tid in ids:
            p = Path(f"dev/splits/dev_40/threads/{tid}.json")
            if not p.exists():
                print(tid, "not in dev_40 (refusing to peek at held-out)"); continue
            th = json.loads(p.read_text())
            print(f"=== {tid} now={th['now'][:16]}")
            for m in th["messages"]:
                print(f"   [{m['ts'][5:16]} {m['sender'][:4]} {m['type'][:5]}] {m['text'][:220]}")
            ext, u = await r(th, time.monotonic() + 60)
            d = ext.model_dump(exclude={"source", "regs_mentioned", "self_name"})
            print("   ->", json.dumps({k: v for k, v in d.items() if v not in (None, [], False, 'none')}, ensure_ascii=False)[:600], u["_notes"])

asyncio.run(main(sys.argv[1:]))
