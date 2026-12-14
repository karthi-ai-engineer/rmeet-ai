"""
The decisions log, plans and tasks (Step 8; 03-requirements A-3, P-1..P-3). All their SQL lives here. Max's database
is the one source of truth for plans (no Planner, no spreadsheet sync).

Privacy: a decision belongs to the place it was said in, a plan to the place it was made in. Readers pass the places
the audience may see (`places`), so nothing from a private place reaches anyone else.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _in(places) -> tuple[str, list]:
    places = sorted(places)
    return ",".join("?" * len(places)) or "NULL", places


# ---------------------------------------------------------------- decisions

def add_decision(conn, *, place_key: str, thread_root: str | None, topic: str, what: str, quote: str,
                 message_id: str, decided_by: str, decided_by_name: str, decided_at: str, logged_by: str,
                 logged_by_name: str, replaces: int | None = None, source: str = "chat", call_id: str | None = None,
                 line_n: int | None = None, call_subject: str | None = None) -> int:
    """A new active decision; `replaces` (an active one) becomes "replaced", linked both ways, both kept.
    source="call" (Step 13b): noted in a call; message_id = "call:<calls.id>:<line n>", call_id / line_n /
    call_subject = where it was said (kept after the transcript is deleted)."""
    cur = conn.execute(
        """INSERT INTO decisions (place_key, thread_root, topic, what, quote, message_id, decided_by, decided_by_name,
           decided_at, logged_by, logged_by_name, state, replaces, created_at, source, call_id, line_n, call_subject)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, ?, ?)""",
        (place_key, thread_root, topic, what, quote, message_id, decided_by, decided_by_name, decided_at, logged_by,
         logged_by_name, replaces, _now(), source, call_id, line_n, call_subject))
    new_id = cur.lastrowid
    if replaces:
        conn.execute("UPDATE decisions SET state = 'replaced', replaced_by = ? WHERE id = ?", (new_id, replaces))
    return new_id


def from_call(d: dict) -> bool:
    """Step 13b: noted in a call ("Max, note that ..."): there is no Teams message to link to or read again."""
    return d.get("source") == "call"


def said_in_call(d: dict, tz, today: date | None = None) -> str:
    """Where a call decision was said, in team time: "said in the call Launch sync, 10:42"; the day too when it was
    not today (or today is unknown)."""
    at = datetime.fromisoformat(d["decided_at"].replace("Z", "+00:00")).astimezone(tz)
    when = f"{at:%H:%M}" if today is not None and at.date() == today else f"{at:%a %d %b %Y}, {at:%H:%M}"
    subject = (d.get("call_subject") or "").strip()
    return f"said in the call {subject}, {when}" if subject else f"said in a call, {when}"


def decision(conn, decision_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM decisions WHERE id = ?", (decision_id,)).fetchone()
    return dict(r) if r else None


def _after_cutoff(rows: list[dict], cutoffs: dict[str, str] | None, field: str) -> list[dict]:
    """Step 11 (late joiners): leave out what was said in a place before its cut-off (someone in the audience was
    added without the history: max.store.knowledge.history_cutoffs). No cut-offs: everything, as before."""
    if not cutoffs:
        return rows
    from max.store.knowledge import before_cutoff

    return [r for r in rows if not before_cutoff(r[field], cutoffs.get(r["place_key"]))]


def decisions(conn, places, *, state: str | None = None, cutoffs: dict[str, str] | None = None) -> list[dict]:
    """Decisions said in these places, newest first. Removed ones never (Step 10: kept for audit only); ones said
    before a place's cut-off (Step 11: a late joiner in the audience) neither."""
    marks, args = _in(places)
    sql = f"SELECT * FROM decisions WHERE place_key IN ({marks}) AND state != 'removed'"
    if state:
        sql, args = sql + " AND state = ?", args + [state]
    rows = [dict(r) for r in conn.execute(sql + " ORDER BY decided_at DESC, id DESC", args)]
    return _after_cutoff(rows, cutoffs, "decided_at")


def logged(conn, place_key: str, message_id: str, what: str) -> dict | None:
    """The same decision from the same message, already in the log (a removed one doesn't count: it may be logged
    again)."""
    r = conn.execute("SELECT * FROM decisions WHERE place_key = ? AND message_id = ? AND lower(what) = lower(?) "
                     "AND state != 'removed'", (place_key, message_id, what)).fetchone()
    return dict(r) if r else None


def of_message(conn, place_key: str, message_id: str) -> list[dict]:
    """The decisions said in one message (not removed), oldest first."""
    return [dict(r) for r in conn.execute("SELECT * FROM decisions WHERE place_key = ? AND message_id = ? AND "
                                          "state != 'removed' ORDER BY id", (place_key, message_id))]


def decisions_of_calls(conn, call_ids) -> list[dict]:
    """Step 14: the decisions (not removed) said in these call rows (13b notes and saved summaries), oldest first."""
    ids = list(call_ids)
    if not ids:
        return []
    marks = ", ".join("?" for _ in ids)
    return [dict(r) for r in conn.execute(f"SELECT * FROM decisions WHERE source = 'call' AND call_id IN ({marks}) "
                                          "AND state != 'removed' ORDER BY id", ids)]


def clear_call_quote(conn, call_id: str, line_n: int) -> int:
    """Step 14 "Forget a part": the decisions said in that call line keep their wording, lose the quoted words."""
    return conn.execute("UPDATE decisions SET quote = '' WHERE source = 'call' AND call_id = ? AND line_n = ?",
                        (call_id, line_n)).rowcount


def mark_removed(conn, decision_id: int, *, by: str, by_name: str, why: str) -> bool:
    """state = removed (kept for audit). False if it already was (the second of two clicks)."""
    return conn.execute("UPDATE decisions SET state = 'removed', removed_by = ?, removed_by_name = ?, removed_at = ?, "
                        "removed_why = ? WHERE id = ? AND state != 'removed'",
                        (by, by_name, _now(), why, decision_id)).rowcount == 1


def relink(conn, *, older: int | None, newer: int | None) -> None:
    """A removed decision in the middle of a chain: the newer one now replaces the older one."""
    if newer:
        conn.execute("UPDATE decisions SET replaces = ? WHERE id = ?", (older, newer))
    if older:
        conn.execute("UPDATE decisions SET replaced_by = ? WHERE id = ?", (newer, older))


def make_active(conn, decision_id: int) -> None:
    conn.execute("UPDATE decisions SET state = 'active', replaced_by = NULL WHERE id = ?", (decision_id,))


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[^\W_]+", (text or "").lower()) if len(w) > 2}


def same_topic(conn, places, topic: str, what: str = "") -> list[dict]:
    """Active decisions that look like the same topic (shared words in topic or text): shown before saving, so a
    reversal is linked by code, not by memory."""
    want = words(topic) | words(what)
    out = []
    for d in decisions(conn, places, state="active"):
        if words(d["topic"]) & words(topic) or len(words(d["topic"] + " " + d["what"]) & want) >= 2:
            out.append(d)
    return out


# ---------------------------------------------------------------- plans and tasks

def new_plan(conn, *, title: str, place_key: str, conversation: str, owner: str, owner_name: str,
             service_url: str = "", bot_id: str = "") -> int:
    now = _now()
    return conn.execute(
        """INSERT INTO plans (title, place_key, conversation, owner, owner_name, service_url, bot_id, created_at,
           updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (title, place_key, conversation, owner, owner_name, service_url, bot_id, now, now)).lastrowid


def plan(conn, plan_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
    return dict(r) if r else None


def plans_in(conn, places, *, cutoffs: dict[str, str] | None = None) -> list[dict]:
    """Plans made in these places, oldest first; ones made before a place's cut-off (Step 11: a late joiner in the
    audience) left out."""
    marks, args = _in(places)
    rows = [dict(r) for r in conn.execute(f"SELECT * FROM plans WHERE place_key IN ({marks}) ORDER BY created_at",
                                          args)]
    return _after_cutoff(rows, cutoffs, "created_at")


def set_card(conn, plan_id: int, card_id: str, conversation: str | None = None) -> None:
    if conversation:
        conn.execute("UPDATE plans SET card_id = ?, conversation = ? WHERE id = ?", (card_id, conversation, plan_id))
    else:
        conn.execute("UPDATE plans SET card_id = ? WHERE id = ?", (card_id, plan_id))


def changed(conn, plan_id: int, what: str) -> None:
    """Something in the plan changed: a new version and the card's "what changed" line."""
    conn.execute("UPDATE plans SET version = version + 1, last_change = ?, updated_at = ? WHERE id = ?",
                 (what[:200], _now(), plan_id))


def add_task(conn, *, plan_id: int, title: str, owner: str, owner_name: str, due: str | None, confirmed: bool,
             confirm_by: str | None, offered: bool, source_message: str = "", source_quote: str = "") -> int:
    now = _now()
    return conn.execute(
        """INSERT INTO tasks (plan_id, title, owner, owner_name, due, status, confirmed, confirm_by, offered,
           source_message, source_quote, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?, ?)""",
        (plan_id, title, owner, owner_name, due, int(confirmed), confirm_by, int(offered), source_message,
         source_quote[:300], now, now)).lastrowid


def task(conn, task_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(r) if r else None


def tasks_of(conn, plan_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM tasks WHERE plan_id = ? ORDER BY id", (plan_id,))]


FIELDS = ("title", "owner", "owner_name", "due", "status", "note", "confirmed", "confirm_by")


def update_task(conn, task_id: int, **changes) -> dict | None:
    """Change a task (only the known fields); its rev grows, so an older card view can't change it again."""
    sets = {k: v for k, v in changes.items() if k in FIELDS}
    if not sets:
        return task(conn, task_id)
    now = _now()
    if "status" in sets:          # Step 11: when it was done (the digest's "done this week"), not its last change
        before = task(conn, task_id)
        if sets["status"] == "done" and (before or {}).get("status") != "done":
            sets["done_at"] = now
        elif sets["status"] != "done":
            sets["done_at"] = None
    cols = ", ".join(f"{k} = ?" for k in sets)
    conn.execute(f"UPDATE tasks SET {cols}, rev = rev + 1, updated_at = ? WHERE id = ?",
                 (*sets.values(), now, task_id))
    return task(conn, task_id)


def confirm(conn, task_id: int) -> None:
    """Silence = OK: the task counts as accepted by its owner. Its rev does NOT grow: nothing a person can see or
    click changed, so a chase or My tasks card shown before stays valid (Step 11: a chase sent in the same tick as
    this confirmation made the owner's first Done do nothing)."""
    conn.execute("UPDATE tasks SET confirmed = 1, confirm_by = NULL, updated_at = ? WHERE id = ?", (_now(), task_id))


def unconfirmed_due(conn, now: str | None = None) -> list[dict]:
    """Tasks whose owner didn't answer by their confirm time (silence = OK)."""
    return [dict(r) for r in conn.execute(
        "SELECT * FROM tasks WHERE confirmed = 0 AND confirm_by IS NOT NULL AND confirm_by <= ?", (now or _now(),))]


def is_late(t: dict, today: date) -> bool:
    return t["status"] != "done" and bool(t["due"]) and t["due"] < today.isoformat()


# ---------------------------------------------------------------- chases and "Stop these" (Step 8 round 2)

def open_tasks_with_dates(conn) -> list[dict]:
    """Every open task with a due date, with its plan's title, owner and Teams address (for the chase sweep)."""
    return [dict(r) for r in conn.execute(
        """SELECT t.*, p.title AS plan_title, p.owner AS plan_owner, p.owner_name AS plan_owner_name,
                  p.service_url AS plan_service_url, p.bot_id AS plan_bot_id, p.place_key AS plan_place_key
           FROM tasks t JOIN plans p ON p.id = t.plan_id
           WHERE t.status = 'open' AND t.due IS NOT NULL AND t.due != '' ORDER BY t.due, t.id""")]


def chase_rows(conn, task_id: int, due: str) -> dict[str, dict]:
    """This task's chase rows for this due date, by stage."""
    return {r["stage"]: dict(r) for r in conn.execute("SELECT * FROM chases WHERE task_id = ? AND due = ?",
                                                      (task_id, due))}


def set_chase(conn, *, task_id: int, stage: str, due: str, person: str, state: str, day: str, at: str,
              message_id: str = "") -> None:
    conn.execute("""INSERT INTO chases (task_id, stage, due, person, state, day, at, message_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (task_id, stage, due) DO UPDATE SET person = excluded.person, state = excluded.state,
                    day = excluded.day, at = excluded.at, message_id = excluded.message_id""",
                 (task_id, stage, due, person, state, day, at, message_id))


def chased_today(conn, task_id: int, day: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM chases WHERE task_id = ? AND day = ? AND state = 'sent'",
                        (task_id, day)).fetchone()[0]


def stopped(conn, person: str, kind: str) -> bool:
    return conn.execute("SELECT 1 FROM stopped_messages WHERE person = ? AND kind = ?",
                        (person, kind)).fetchone() is not None


def set_stopped(conn, person: str, kind: str, stop: bool) -> None:
    if stop:
        conn.execute("INSERT OR REPLACE INTO stopped_messages (person, kind, at) VALUES (?, ?, ?)",
                     (person, kind, _now()))
    else:
        conn.execute("DELETE FROM stopped_messages WHERE person = ? AND kind = ?", (person, kind))


def tasks_in(conn, places) -> list[dict]:
    """Every task of the plans made in these places, with its plan's title, place and card (for the digest)."""
    marks, args = _in(places)
    return [dict(r) for r in conn.execute(
        f"""SELECT t.*, p.title AS plan_title, p.place_key, p.card_id AS plan_card_id, p.conversation AS plan_conversation
            FROM tasks t JOIN plans p ON p.id = t.plan_id WHERE p.place_key IN ({marks}) ORDER BY t.due, t.id""",
        args)]


def purge_chases(conn, before: str) -> int:
    """Chase records older than `before` whose task is finished or gone (an open task's records stay: they stop it
    being chased again)."""
    return conn.execute("""DELETE FROM chases WHERE at < ? AND task_id NOT IN
                           (SELECT id FROM tasks WHERE status IN ('open', 'blocked'))""", (before,)).rowcount


# ---------------------------------------------------------------- clicks on cards that stay open

def claim_click(conn, card_id: str, click: str, by: str) -> bool:
    """One item click happens once (a plan card stays open for weeks; the whole-card claim is for approvals)."""
    cur = conn.execute("INSERT OR IGNORE INTO card_clicks (card_id, click, by, at) VALUES (?, ?, ?, ?)",
                       (card_id, click, by, _now()))
    return cur.rowcount == 1
