"""
Max's memory tables (Step 7). All their SQL lives here: thread memory (one rolling summary per thread / chat where
Max is active, 06-memory.md Part 2), facts about people and their sources, deletion markers, the "learn facts about
me" switch, lessons, people who left, each person's 1:1 chat with Max, and small state.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in ("items", "seen", "removed"):
        d[k] = json.loads(d[k]) if d[k] else []
    return d


def thread(conn, key: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM thread_memory WHERE key = ?", (key,)).fetchone())


def activate(conn, key: str, place_key: str) -> bool:
    """Max is active here from now on (he answered someone). True if it is new."""
    cur = conn.execute("INSERT OR IGNORE INTO thread_memory (key, place_key, active_since) VALUES (?, ?, ?)",
                       (key, place_key, _now()))
    return cur.rowcount == 1


def active(conn) -> list[dict]:
    return [_row(r) for r in conn.execute("SELECT * FROM thread_memory ORDER BY active_since")]


def threads_of_place(conn, place_key: str) -> list[dict]:
    return [_row(r) for r in conn.execute("SELECT * FROM thread_memory WHERE place_key = ?", (place_key,))]


def item_number(item_id: str) -> int:
    return int(item_id[1:]) if item_id[1:].isdigit() else 0


def save(conn, key: str, *, items: list[dict], seen: list[str], updates: int, drift: int | None = None) -> None:
    """Saves the summary. next_item only grows: an item id is never given twice (cards name items by id)."""
    top = max([item_number(i["id"]) for i in items] or [0]) + 1
    sql = "UPDATE thread_memory SET items = ?, seen = ?, updates = ?, updated_at = ?, next_item = MAX(next_item, ?)"
    args: list = [json.dumps(items, ensure_ascii=False), json.dumps(sorted(set(seen))), updates, _now(), top]
    if drift is not None:
        sql += ", drift = ?"
        args.append(drift)
    conn.execute(sql + " WHERE key = ?", (*args, key))


def remove_item(conn, key: str, item_id: str) -> dict | None:
    """People remove a line: it goes, and its messages are never used for this summary again."""
    t = thread(conn, key)
    if t is None:
        return None
    gone = next((i for i in t["items"] if i["id"] == item_id), None)
    if gone is None:
        return None
    items = [i for i in t["items"] if i["id"] != item_id]
    removed = sorted(set(t["removed"]) | set(gone.get("sources") or []))
    conn.execute("UPDATE thread_memory SET items = ?, removed = ?, updated_at = ? WHERE key = ?",
                 (json.dumps(items, ensure_ascii=False), json.dumps(removed), _now(), key))
    return gone


def forget_place(conn, place_key: str) -> None:
    conn.execute("DELETE FROM thread_memory WHERE place_key = ?", (place_key,))


# ---------------------------------------------------------------- facts about people (Step 7b)

def fact_key(person: str, kind: str, subject: str) -> str:
    """person|kind|subject, normalised: what a deletion marker remembers (never the value itself)."""
    norm = " ".join("".join(c for c in subject.lower() if c.isalnum() or c.isspace()).split())
    return f"{person}|{kind}|{norm}"


def add_fact(conn, *, person: str, person_name: str, kind: str, subject: str, value: str, confidence: str,
             one_off: bool, valid_from: str) -> int:
    cur = conn.execute(
        """INSERT INTO facts (person, person_name, kind, subject, value, fact_key, confidence, one_off, status,
                              valid_from, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)""",
        (person, person_name, kind, subject, value, fact_key(person, kind, subject), confidence, int(one_off),
         valid_from, _now()))
    return cur.lastrowid


def add_source(conn, fact_id: int, *, message_key: str, place_key: str, quote: str, said_by: str,
               said_by_name: str, said_at: str, value: str = "", subject: str = "") -> bool:
    """value and subject: the fact as worded from THIS source (a place only sees wording from a source it may see)."""
    cur = conn.execute("INSERT OR IGNORE INTO fact_sources (fact_id, message_key, place_key, quote, said_by, "
                       "said_by_name, said_at, value, subject) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (fact_id, message_key, place_key, quote, said_by, said_by_name, said_at, value, subject))
    return cur.rowcount == 1


def fact(conn, fact_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM facts WHERE id = ?", (fact_id,)).fetchone()
    return dict(r) if r else None


def facts(conn, person: str | None = None, status: str | None = "active") -> list[dict]:
    sql, args = "SELECT * FROM facts WHERE 1 = 1", []
    if person:
        sql, args = sql + " AND person = ?", args + [person]
    if status:
        sql, args = sql + " AND status = ?", args + [status]
    return [dict(r) for r in conn.execute(sql + " ORDER BY valid_from, id", args)]


def replaced_by(conn, fact_id: int) -> list[dict]:
    """The facts this one replaced, and the ones those replaced (a correction's chain)."""
    out, todo = [], [fact_id]
    while todo:
        rows = [dict(r) for r in conn.execute("SELECT * FROM facts WHERE closed_by = ?", (todo.pop(),))]
        out += rows
        todo += [r["id"] for r in rows]
    return out


def sources(conn, fact_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM fact_sources WHERE fact_id = ? ORDER BY said_at", (fact_id,))]


def close_fact(conn, fact_id: int, *, until: str, by: int | None = None) -> None:
    conn.execute("UPDATE facts SET status = 'closed', valid_until = ?, retired_at = ?, closed_by = ? "
                 "WHERE id = ? AND status = 'active'", (until, _now(), by, fact_id))


def delete_fact(conn, fact_id: int) -> None:
    """Gone for good: the fact, its value, its subject, its key and its quotes. A marker (key only) is set by the
    caller if needed (the subject can say as much as the value)."""
    conn.execute("DELETE FROM fact_sources WHERE fact_id = ?", (fact_id,))
    conn.execute("UPDATE facts SET status = 'deleted', value = '', subject = '', person_name = '', fact_key = '', "
                 "retired_at = ? WHERE id = ?", (_now(), fact_id))


def refresh_wording(conn, fact_id: int) -> None:
    """After a source went: the fact's stored subject and value come from the newest source left, so no wording of
    a forgotten or deleted message stays behind."""
    left = [s for s in sources(conn, fact_id) if s.get("subject") or s.get("value")]
    f = fact(conn, fact_id)
    if f is None or not left:
        return
    newest = left[-1]
    subject = newest.get("subject") or f["subject"]
    value = newest.get("value") or f["value"]
    conn.execute("UPDATE facts SET subject = ?, value = ?, fact_key = ? WHERE id = ?",
                 (subject, value, fact_key(f["person"], f["kind"], subject), fact_id))


def drop_source(conn, message_key: str) -> list[int]:
    """A message is gone (deleted, forgotten): its quotes leave every fact, and the facts are worded from what is
    left. Returns the facts left with no source."""
    ids = [r[0] for r in conn.execute("SELECT fact_id FROM fact_sources WHERE message_key = ?", (message_key,))]
    conn.execute("DELETE FROM fact_sources WHERE message_key = ?", (message_key,))
    empty = [i for i in ids if not conn.execute("SELECT 1 FROM fact_sources WHERE fact_id = ?", (i,)).fetchone()]
    for i in set(ids) - set(empty):
        refresh_wording(conn, i)
    return empty


def message_keys_with_facts(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT message_key FROM fact_sources WHERE message_key LIKE '%#%'")]


# ---------------------------------------------------------------- deletion markers ("never learn this again")

def mark(conn, kind: str, value: str, person: str = "") -> None:
    conn.execute("INSERT OR REPLACE INTO forget_markers VALUES (?, ?, ?, ?)", (kind, value, person, _now()))


def marked(conn, kind: str, value: str) -> dict | None:
    r = conn.execute("SELECT * FROM forget_markers WHERE kind = ? AND value = ?", (kind, value)).fetchone()
    return dict(r) if r else None


def unmark(conn, kind: str, value: str) -> None:
    conn.execute("DELETE FROM forget_markers WHERE kind = ? AND value = ?", (kind, value))


def forgotten_messages(conn) -> set[str]:
    return {r[0] for r in conn.execute("SELECT value FROM forget_markers WHERE kind = 'message'")}


def fact_markers(conn, person: str) -> list[str]:
    """The deleted-fact keys of one person (person|kind|subject)."""
    return [r[0] for r in conn.execute("SELECT value FROM forget_markers WHERE kind = 'fact' AND value LIKE ?",
                                       (person.replace("%", "") + "|%",))]


# ---------------------------------------------------------------- "learn facts about me" (on by default)

def learns_about(conn, person: str) -> bool:
    r = conn.execute("SELECT learn FROM memory_switch WHERE person = ?", (person,)).fetchone()
    return True if r is None else bool(r["learn"])


def set_learning(conn, person: str, on: bool) -> None:
    conn.execute("INSERT OR REPLACE INTO memory_switch VALUES (?, ?, ?)", (person, int(on), _now()))


# ---------------------------------------------------------------- lessons

def add_lesson(conn, *, scope: str, text: str, example: str, reason: str, proposed_by: str, proposed_by_name: str,
               run_id: str | None, message_id: str | None, state: str = "proposed", task_type: str = "answer") -> int:
    cur = conn.execute(
        """INSERT INTO lessons (scope, task_type, text, example, reason, state, proposed_by, proposed_by_name, run_id,
                                message_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (scope, task_type, text, example, reason, state, proposed_by, proposed_by_name, run_id, message_id, _now()))
    return cur.lastrowid


def lesson(conn, lesson_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    return dict(r) if r else None


def lessons(conn, scope: str | None = None, state: str | None = "active") -> list[dict]:
    sql, args = "SELECT * FROM lessons WHERE 1 = 1", []
    if scope:
        sql, args = sql + " AND scope = ?", args + [scope]
    if state:
        sql, args = sql + " AND state = ?", args + [state]
    return [dict(r) for r in conn.execute(sql + " ORDER BY id", args)]


def lesson_of_answer(conn, run_id: str, person: str) -> dict | None:
    """The lesson this person already proposed from this answer (one 👎 makes one proposal, however often sent)."""
    r = conn.execute("SELECT * FROM lessons WHERE run_id = ? AND proposed_by = ? ORDER BY id LIMIT 1",
                     (run_id, person)).fetchone()
    return dict(r) if r else None


def decide_lesson(conn, lesson_id: int, *, state: str, by: str, text: str | None = None) -> bool:
    """First decision wins (a proposed lesson only)."""
    cur = conn.execute("UPDATE lessons SET state = ?, decided_by = ?, decided_at = ?, text = COALESCE(?, text) "
                       "WHERE id = ? AND state = 'proposed'", (state, by, _now(), text, lesson_id))
    return cur.rowcount == 1


def remove_lessons(conn, scope: str) -> None:
    conn.execute("UPDATE lessons SET state = 'removed' WHERE scope = ? AND state IN ('proposed', 'active')", (scope,))


def count_outcome(conn, lesson_ids: list[int], good: bool) -> None:
    col = "good" if good else "bad"
    for i in lesson_ids:
        conn.execute(f"UPDATE lessons SET {col} = {col} + 1 WHERE id = ?", (i,))


def scrub_lessons(conn, *, run_id: str | None = None, message_id: str | None = None) -> int:
    """A forgotten question (run_id) or answer (message_id): its lessons lose the example / the person's reason."""
    n = 0
    if run_id:
        n += conn.execute("UPDATE lessons SET example = '' WHERE run_id = ?", (run_id,)).rowcount
    if message_id:
        n += conn.execute("UPDATE lessons SET reason = '' WHERE message_id = ?", (message_id,)).rowcount
    return n


# ---------------------------------------------------------------- people who left

def left(conn, person: str, name: str = "") -> None:
    """Teams said this person left. Someone who was already forgotten, came back and left again starts a new timer;
    a timer that is running keeps its start."""
    conn.execute("INSERT INTO people_left (person, name, left_at) VALUES (?, ?, ?) ON CONFLICT (person) DO UPDATE "
                 "SET left_at = excluded.left_at, purged_at = NULL, name = COALESCE(NULLIF(excluded.name, ''), name) "
                 "WHERE people_left.purged_at IS NOT NULL", (person, name, _now()))


def rejoined(conn, person: str) -> None:
    """Back in a place Max knows: the timer is cancelled (and a past purge no longer blocks a new one)."""
    conn.execute("DELETE FROM people_left WHERE person = ?", (person,))


def people_left(conn) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM people_left ORDER BY left_at")]


def purged(conn, person: str) -> None:
    conn.execute("UPDATE people_left SET purged_at = ? WHERE person = ?", (_now(), person))


def people_with_memory(conn) -> set[str]:
    """Everyone Max keeps something personal about: facts, a 1:1 chat, lessons they gave (the nightly roster check)."""
    rows = conn.execute("SELECT person FROM facts UNION SELECT person FROM personal_chats "
                        "UNION SELECT proposed_by FROM lessons")
    return {r[0] for r in rows if r[0]}


def forget_person(conn, person: str) -> None:
    """A person who left: their switch and the link to their 1:1 chat go (their facts are handled by the caller)."""
    conn.execute("DELETE FROM memory_switch WHERE person = ?", (person,))
    conn.execute("DELETE FROM personal_chats WHERE person = ?", (person,))


# ---------------------------------------------------------------- each person's 1:1 chat with Max (private cards)

def remember_personal_chat(conn, person: str, conversation: str, service_url: str = "", bot_id: str = "") -> None:
    conn.execute("INSERT OR REPLACE INTO personal_chats VALUES (?, ?, ?, ?, ?)",
                 (person, conversation, service_url, bot_id, _now()))


def personal_chat(conn, person: str) -> dict | None:
    r = conn.execute("SELECT * FROM personal_chats WHERE person = ?", (person,)).fetchone()
    return dict(r) if r else None


def personal_chat_by_conversation(conn, conversation: str) -> dict | None:
    r = conn.execute("SELECT * FROM personal_chats WHERE conversation = ?", (conversation,)).fetchone()
    return dict(r) if r else None


# ---------------------------------------------------------------- small state

def state(conn, key: str, default: str = "") -> str:
    r = conn.execute("SELECT value FROM memory_state WHERE key = ?", (key,)).fetchone()
    return r["value"] if r else default


def set_state(conn, key: str, value: str) -> None:
    conn.execute("INSERT OR REPLACE INTO memory_state VALUES (?, ?)", (key, value))


def add_spend(conn, key: str, usd: float) -> float:
    """Adds to a spend counter (e.g. summaries:<day>) and returns the new total."""
    total = float(state(conn, key, "0") or 0) + usd
    set_state(conn, key, f"{total:.6f}")
    return total
