"""
Runs of the agent (04-agent-design.md section 3), their audit trail and the 👍/👎 people gave. All their SQL lives here.
The app layer: it can't be rebuilt from Teams, so it is kept (and backed up with the database).
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

ACTIVE = ("queued", "running")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d["audience"] = json.loads(d["audience"])
    d["sources"] = json.loads(d["sources"]) if d.get("sources") else []
    return d


def new_run(conn, *, conversation: str, asker: str, asker_name: str, message_id: str, question: str,
            task_type: str, thread_root: str | None = None, service_url: str = "", bot_id: str = "") -> dict | None:
    """A new run (queued). None if this question already has a run: Teams may deliver a message twice."""
    rid = uuid.uuid4().hex
    cur = conn.execute(
        """INSERT OR IGNORE INTO runs (id, conversation, asker, asker_name, audience, message_id, thread_root,
                                       service_url, bot_id, question, task_type, state, created_at)
           VALUES (?, ?, ?, ?, '[]', ?, ?, ?, ?, ?, ?, 'queued', ?)""",
        (rid, conversation, asker, asker_name, message_id, thread_root, service_url, bot_id, question, task_type, _now()))
    return get(conn, rid) if cur.rowcount else None


def set_situation(conn, run_id: str, *, place_key: str | None, audience: list[str]) -> None:
    conn.execute("UPDATE runs SET place_key = ?, audience = ? WHERE id = ?", (place_key, json.dumps(sorted(audience)), run_id))


def get(conn, run_id: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())


def by_answer(conn, answer_id: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM runs WHERE answer_id = ?", (answer_id,)).fetchone())


def start(conn, run_id: str) -> None:
    conn.execute("UPDATE runs SET state = 'running', started_at = ? WHERE id = ?", (_now(), run_id))


def finish(conn, run_id: str, *, state: str, status: str | None = None, answer: str | None = None,
           answer_id: str | None = None, sources: list | None = None, steps: int = 0, cost_usd: float = 0.0,
           error: str | None = None) -> None:
    conn.execute(
        """UPDATE runs SET state = ?, status = ?, answer = ?, answer_id = ?, sources = ?, steps = ?, cost_usd = ?,
                           error = ?, ended_at = ? WHERE id = ?""",
        (state, status, answer, answer_id, json.dumps(sources or [], ensure_ascii=False), steps, round(cost_usd, 6),
         error, _now(), run_id))


def set_answer_id(conn, run_id: str, answer_id: str) -> None:
    conn.execute("UPDATE runs SET answer_id = ? WHERE id = ?", (answer_id, run_id))


def unfinished(conn) -> list[dict]:
    """Runs that were queued or running when Max stopped (oldest first)."""
    return [_row(r) for r in conn.execute(
        f"SELECT * FROM runs WHERE state IN ({','.join('?' * len(ACTIVE))}) ORDER BY created_at", ACTIVE)]


def recent(conn, limit: int = 50) -> list[dict]:
    return [_row(r) for r in conn.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,))]


# ---------------------------------------------------------------- audit (every step of a run)

def audit(conn, run_id: str, node: str, *, tool: str | None = None, input: dict | None = None,
          size: int | None = None, ms: int | None = None, note: str = "") -> None:
    conn.execute("INSERT INTO audit (run_id, at, node, tool, input, size, ms, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (run_id, _now(), node, tool, json.dumps(input, ensure_ascii=False, default=str) if input is not None else None,
                  size, ms, note[:1000]))


def trail(conn, run_id: str) -> list[dict]:
    rows = conn.execute("SELECT * FROM audit WHERE run_id = ? ORDER BY seq", (run_id,)).fetchall()
    return [{**dict(r), "input": json.loads(r["input"]) if r["input"] else None} for r in rows]


# ---------------------------------------------------------------- 👍 / 👎

def add_feedback(conn, *, message_id: str, run_id: str | None, user_id: str, reaction: str, text: str = "") -> None:
    conn.execute("INSERT INTO feedback (message_id, run_id, user_id, reaction, text, at) VALUES (?, ?, ?, ?, ?, ?)",
                 (message_id, run_id, user_id, reaction, text[:2000], _now()))


def feedback(conn, message_id: str | None = None) -> list[dict]:
    if message_id:
        rows = conn.execute("SELECT * FROM feedback WHERE message_id = ? ORDER BY seq", (message_id,))
    else:
        rows = conn.execute("SELECT * FROM feedback ORDER BY seq")
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- Step 6: continuing later

def set_incoming(conn, run_id: str, incoming: dict) -> None:
    conn.execute("UPDATE runs SET incoming = ? WHERE id = ?", (json.dumps(incoming, ensure_ascii=False), run_id))


def incoming(conn, run_id: str) -> dict | None:
    r = conn.execute("SELECT incoming FROM runs WHERE id = ?", (run_id,)).fetchone()
    return json.loads(r["incoming"]) if r and r["incoming"] else None


def pause(conn, run_id: str, saved: dict, *, steps: int, cost_usd: float) -> None:
    """The run waits for Continue: its conversation with the model and its sources are kept (survives a restart)."""
    conn.execute("UPDATE runs SET state = 'waiting_continue', paused = ?, steps = ?, cost_usd = ? WHERE id = ?",
                 (json.dumps(saved, ensure_ascii=False), steps, round(cost_usd, 6), run_id))


def paused(conn, run_id: str) -> dict | None:
    r = conn.execute("SELECT paused FROM runs WHERE id = ?", (run_id,)).fetchone()
    return json.loads(r["paused"]) if r and r["paused"] else None


def set_state(conn, run_id: str, state: str, error: str | None = None) -> None:
    ended = ", ended_at = ?" if state in ("done", "failed", "stopped", "expired") else ""
    args = [state, error] + ([_now()] if ended else []) + [run_id]
    conn.execute(f"UPDATE runs SET state = ?, error = COALESCE(?, error){ended} WHERE id = ?", args)


def waiting(conn) -> list[dict]:
    """Runs paused for a person's decision (Continue, approval)."""
    return [_row(r) for r in conn.execute(
        "SELECT * FROM runs WHERE state IN ('waiting_continue', 'waiting_approval') ORDER BY created_at")]
