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
            task_type: str, thread_root: str | None = None, service_url: str = "", bot_id: str = "",
            voice: bool = False) -> dict | None:
    """A new run (queued). None if this question already has a run: Teams may deliver a message twice.
    voice: asked out loud in a Teams call (Step 12b)."""
    rid = uuid.uuid4().hex
    cur = conn.execute(
        """INSERT OR IGNORE INTO runs (id, conversation, asker, asker_name, audience, message_id, thread_root,
                                       service_url, bot_id, question, task_type, state, created_at, voice)
           VALUES (?, ?, ?, ?, '[]', ?, ?, ?, ?, ?, ?, 'queued', ?, ?)""",
        (rid, conversation, asker, asker_name, message_id, thread_root, service_url, bot_id, question, task_type, _now(),
         int(voice)))
    return get(conn, rid) if cur.rowcount else None


def set_situation(conn, run_id: str, *, place_key: str | None, audience: list[str]) -> None:
    conn.execute("UPDATE runs SET place_key = ?, audience = ? WHERE id = ?", (place_key, json.dumps(sorted(audience)), run_id))


def get(conn, run_id: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())


def _base(conversation: str) -> str:
    """A conversation without its thread part (a channel's threads are one conversation for this)."""
    return (conversation or "").split(";messageid=", 1)[0]


def by_answer(conn, answer_id: str, conversation: str | None = None) -> dict | None:
    """The run that posted this answer. With the conversation: only there (message ids can repeat across
    conversations)."""
    rows = [_row(r) for r in conn.execute("SELECT * FROM runs WHERE answer_id = ? ORDER BY created_at", (answer_id,))]
    if conversation is not None:
        rows = [r for r in rows if _base(r["conversation"]) == _base(conversation)]
    return rows[0] if rows else None


def posted_by_max(conn, place_key: str, message_id: str) -> bool:
    """Max posted this message himself in this place (an answer or a card): he keeps the ids of what he posted."""
    return conn.execute(
        "SELECT 1 FROM runs WHERE answer_id = ? AND place_key = ? UNION "
        "SELECT 1 FROM cards c JOIN runs r ON r.id = c.run_id WHERE c.message_id = ? AND r.place_key = ?",
        (message_id, place_key, message_id, place_key)).fetchone() is not None


def max_posted(conn) -> set[tuple[str, str]]:
    """(place key, message id) of everything Max posted that he kept an id of."""
    rows = conn.execute("SELECT place_key, answer_id FROM runs WHERE answer_id IS NOT NULL AND place_key IS NOT NULL "
                        "UNION SELECT r.place_key, c.message_id FROM cards c JOIN runs r ON r.id = c.run_id "
                        "WHERE c.message_id IS NOT NULL AND r.place_key IS NOT NULL")
    return {(r[0], r[1]) for r in rows}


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


def feedback_given(conn, message_id: str, user_id: str) -> bool:
    """This person already gave 👍/👎 on this answer (a second click is saved, but counted once)."""
    return conn.execute("SELECT 1 FROM feedback WHERE message_id = ? AND user_id = ?",
                        (message_id, user_id)).fetchone() is not None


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


def set_lessons(conn, run_id: str, lesson_ids: list[int]) -> None:
    conn.execute("UPDATE runs SET lessons = ? WHERE id = ?", (json.dumps(lesson_ids), run_id))


def lessons_of(conn, run_id: str) -> list[int]:
    r = conn.execute("SELECT lessons FROM runs WHERE id = ?", (run_id,)).fetchone()
    return json.loads(r["lessons"]) if r and r["lessons"] else []


def set_checklist(conn, run_id: str, checklist: dict | None) -> None:
    """Step 8: the run's checklist + notes (written on each change; survives pause, Continue and restarts)."""
    conn.execute("UPDATE runs SET checklist = ? WHERE id = ?",
                 (json.dumps(checklist, ensure_ascii=False) if checklist else None, run_id))


def checklist(conn, run_id: str) -> dict | None:
    r = conn.execute("SELECT checklist FROM runs WHERE id = ?", (run_id,)).fetchone()
    return json.loads(r["checklist"]) if r and r["checklist"] else None


def set_sorted(conn, message_id: str, user_id: str, sorted_as: str) -> None:
    conn.execute("UPDATE feedback SET sorted = ? WHERE seq = (SELECT MAX(seq) FROM feedback WHERE message_id = ? "
                 "AND user_id = ?)", (sorted_as, message_id, user_id))


# ---------------------------------------------------------------- forgetting (Step 7: "forget this", retention)

FORGOTTEN = "[forgotten]"
SCRUB_PROBE = 20            # a copy is looked for by this many characters of the text (shorter texts are too common)


def forget_question(conn, place_key: str, message_id: str) -> list[str]:
    """A question to Max was forgotten: its runs lose the question and the stored message. Returns the run ids."""
    ids = [r[0] for r in conn.execute("SELECT id FROM runs WHERE place_key = ? AND message_id = ?",
                                      (place_key, message_id))]
    for rid in ids:
        conn.execute("UPDATE runs SET question = ?, incoming = NULL WHERE id = ?", (FORGOTTEN, rid))
    return ids


def forget_answer(conn, place_key: str, message_id: str) -> list[str]:
    """An answer by Max was forgotten: its runs lose the answer and sources, its 👍/👎 lose their words."""
    ids = [r[0] for r in conn.execute("SELECT id FROM runs WHERE answer_id = ? AND place_key = ?",
                                      (message_id, place_key))]
    for rid in ids:
        conn.execute("UPDATE runs SET answer = ?, sources = '[]' WHERE id = ?", (FORGOTTEN, rid))
        conn.execute("UPDATE feedback SET text = '' WHERE run_id = ?", (rid,))
    return ids


def scrub_text(s: str, texts: list[str]) -> str:
    """One stored text with every copy of the forgotten texts replaced: whole, or cut short (a 300-character quote,
    a preview), also when it ends the stored text after a "Name (time): " prefix."""
    for text in texts:
        if len(text) < SCRUB_PROBE:
            continue
        s = s.replace(text, FORGOTTEN)
        probe = text[:SCRUB_PROBE]
        at = s.find(probe)
        while at >= 0:                       # a copy cut short: as much of the text's start as is there goes
            n = SCRUB_PROBE
            while at + n < len(s) and n < len(text) and s[at + n] == text[n]:
                n += 1
            s = s[:at] + FORGOTTEN + s[at + n:]
            at = s.find(probe, at + len(FORGOTTEN))
    return s


def _scrub_json(value, texts: list[str]):
    if isinstance(value, str):
        return scrub_text(value, texts)
    if isinstance(value, list):
        return [_scrub_json(v, texts) for v in value]
    if isinstance(value, dict):
        return {k: _scrub_json(v, texts) for k, v in value.items()}
    return value


# table -> (key column, plain text columns, JSON columns): everywhere Max keeps copies of what people wrote
_COPIES = {"runs": ("id", ("question", "answer"), ("sources", "incoming", "paused", "checklist")),
           "audit": ("seq", (), ("input",)),
           "feedback": ("seq", ("text",), ()),
           "cards": ("id", (), ("data",)),
           "lessons": ("id", ("example", "reason"), ())}


def scrub(conn, texts: list[str]) -> int:
    """Wipes the texts from every copy Max keeps (runs, their steps, cards, 👍/👎 words, lessons). JSON values are
    re-written in code (an escaped quote or line break hides a text from plain SQL). Returns the rows changed."""
    texts = [t for t in dict.fromkeys(texts) if t and len(t) >= SCRUB_PROBE]
    if not texts:
        return 0
    probes = {p for t in texts for p in (t[:SCRUB_PROBE], json.dumps(t[:SCRUB_PROBE], ensure_ascii=False)[1:-1],
                                         json.dumps(t[:SCRUB_PROBE])[1:-1])}
    n = 0
    for table, (key, plain, js) in _COPIES.items():
        cols = plain + js
        where = " OR ".join(f"instr({c}, ?) > 0" for c in cols for _ in probes)
        args = [p for _ in cols for p in probes]
        for row in conn.execute(f"SELECT {key}, {', '.join(cols)} FROM {table} WHERE {where}", args).fetchall():
            changes = {}
            for c in plain:
                if row[c] and (new := scrub_text(row[c], texts)) != row[c]:
                    changes[c] = new
            for c in js:
                if not row[c]:
                    continue
                try:
                    old = json.loads(row[c])
                    new = _scrub_json(old, texts)
                    if new != old:
                        changes[c] = json.dumps(new, ensure_ascii=False)
                except ValueError:
                    if (text := scrub_text(row[c], texts)) != row[c]:
                        changes[c] = text
            if changes:
                conn.execute(f"UPDATE {table} SET {', '.join(f'{c} = ?' for c in changes)} WHERE {key} = ?",
                             (*changes.values(), row[key]))
                n += 1
    return n


def old_runs(conn, before: str) -> list[str]:
    """Finished runs older than this, except those whose lesson card still waits for the team lead."""
    return [r[0] for r in conn.execute(
        "SELECT id FROM runs WHERE created_at < ? AND state NOT IN "
        "('queued', 'running', 'waiting_continue', 'waiting_approval') AND id NOT IN "
        "(SELECT run_id FROM cards WHERE kind = 'lesson' AND state = 'open' AND run_id IS NOT NULL)", (before,))]


def delete_runs(conn, run_ids: list[str]) -> None:
    """Runs go with their steps and cards (👍/👎 and lessons stay: they are the team's)."""
    for rid in run_ids:
        conn.execute("DELETE FROM audit WHERE run_id = ?", (rid,))
        conn.execute("DELETE FROM cards WHERE run_id = ?", (rid,))
        conn.execute("DELETE FROM runs WHERE id = ?", (rid,))
