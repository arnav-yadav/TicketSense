"""Cockpit store: every processed thread (thread, ticket, trace) in one SQLite table.

Best-effort by design: /process files the ticket with the mock tools first, and a store failure
is logged and ignored, so it can never cost a ticket. Rows carry a source tag:
  live    processed by this server
  replay  seeded from a committed eval run (agent/data/seed.jsonl) so a fresh deploy's cockpit
          is not empty; seeding runs only when the table is empty, and the cockpit labels these rows.
"""
import json
import logging
import os
import sqlite3
import threading
import time
from pathlib import Path

log = logging.getLogger("store")
DATA = Path(__file__).resolve().parents[1] / "data"
MAX_ROWS = 5000          # oldest rows are pruned past this
NOTE_MAX = 500           # handover note, characters


class Store:
    def __init__(self, path: str | None = None, seed: Path | None = DATA / "seed.jsonl"):
        path = path or os.getenv("DESK_DB") or str(DATA / "desk.db")
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock, self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS runs(
                trace_id TEXT PRIMARY KEY, thread_id TEXT, ts REAL, source TEXT,
                thread TEXT, ticket TEXT, trace TEXT, handover TEXT)""")
            self.db.execute("CREATE INDEX IF NOT EXISTS runs_ts ON runs(ts)")
            cols = {c[1] for c in self.db.execute("PRAGMA table_info(runs)")}
            if "done" not in cols:  # added with the advisor's "done" button; older DBs gain it here
                self.db.execute("ALTER TABLE runs ADD COLUMN done REAL")
        if seed and seed.exists() and self.count() == 0:
            self._seed(seed)

    def _seed(self, seed: Path) -> None:
        rows = [json.loads(line) for line in seed.read_text().splitlines() if line.strip()]
        for r in rows:
            self.save(r["thread"], r["ticket"], r["trace"], source="replay")
        log.info("seeded %d replay rows from %s", len(rows), seed)

    def count(self) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]

    def save(self, thread: dict, ticket: dict, trace: dict, source: str = "live") -> None:
        try:
            with self.lock, self.db:
                self.db.execute(
                    "INSERT OR REPLACE INTO runs(trace_id, thread_id, ts, source, thread, ticket, trace) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (trace["trace_id"], str(trace.get("thread_id")), trace.get("ts") or time.time(), source,
                     json.dumps(thread, ensure_ascii=False), json.dumps(ticket, ensure_ascii=False),
                     json.dumps(trace, ensure_ascii=False, default=str)))
                self.db.execute("DELETE FROM runs WHERE trace_id IN (SELECT trace_id FROM runs "
                                "ORDER BY ts DESC LIMIT -1 OFFSET ?)", (MAX_ROWS,))
        except Exception:  # never let the cockpit's store cost a ticket
            log.exception("store.save failed for %s", trace.get("trace_id"))

    def _rows(self, sql: str, args: tuple) -> list[dict]:
        with self.lock:
            cur = self.db.execute(sql, args)
            cols = [c[0] for c in cur.description]
            out = []
            for row in cur.fetchall():
                r = dict(zip(cols, row))
                for k in ("thread", "ticket", "trace", "handover"):
                    if k in r and r[k] is not None:
                        r[k] = json.loads(r[k])
                out.append(r)
            return out

    def traces(self, limit: int, thread_id: str | None = None) -> list[dict]:
        """Newest first; the trace dicts the eval harness reads (unchanged shape)."""
        where, args = ("WHERE thread_id = ?", (thread_id,)) if thread_id else ("", ())
        return [r["trace"] for r in self._rows(
            f"SELECT trace FROM runs {where} ORDER BY ts DESC LIMIT ?", (*args, limit))]

    def get(self, trace_id: str) -> dict | None:
        rows = self._rows("SELECT * FROM runs WHERE trace_id = ?", (trace_id,))
        return rows[0] if rows else None

    def recent(self, limit: int) -> list[dict]:
        return self._rows("SELECT * FROM runs ORDER BY ts DESC LIMIT ?", (limit,))

    def set_handover(self, trace_id: str, on: bool, note: str = "") -> dict | None:
        """One-click handover to a human advisor (cockpit state only; never calls the tools API)."""
        h = {"at": time.time(), "note": note[:NOTE_MAX]} if on else None
        with self.lock, self.db:
            cur = self.db.execute("UPDATE runs SET handover = ? WHERE trace_id = ?",
                                  (json.dumps(h) if h else None, trace_id))
        return {"trace_id": trace_id, "handover": h} if cur.rowcount else None

    def set_done(self, trace_id: str, on: bool) -> dict | None:
        """The advisor finished with this customer (cockpit state only, like the handover)."""
        at = time.time() if on else None
        with self.lock, self.db:
            cur = self.db.execute("UPDATE runs SET done = ? WHERE trace_id = ?", (at, trace_id))
        return {"trace_id": trace_id, "done": at} if cur.rowcount else None
