"""
The team's meetings as Max read them from the calendars, the meeting briefs ("done once") and the series opt-outs
(Step 9e). All their SQL lives here. Times are UTC text ("2026-12-03T01:00:00Z", sorts as text).

  upsert(conn, row)                    one meeting (a row from max/meetings/calendar.py: row_from_event)
  starting(conn, after, until)         meetings that start in (after, until], not gone
  between(conn, start, end)            meetings overlapping [start, end), not gone (the digest)
  for_call(conn, chat_id, join_url)    the meeting a Teams call belongs to (Step 12)
  claim_brief(conn, key, ...)          True only once per key: the brief for this meeting time is Max's to send
  start(conn, key, ...) / finish(...)   Step 9d: the log of meetings Max booked, moved or cancelled for a person
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

FIELDS = ("ical_uid", "owner", "copy_id", "subject", "body", "organizer", "people", "start_at", "end_at", "online",
          "join_url", "chat_id", "cancelled", "sensitivity", "show_as", "all_day", "series", "modified", "raw",
          "deleted")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d["people"] = json.loads(d["people"] or "[]")
    d["raw"] = json.loads(d["raw"] or "{}")
    return d


# ---------------------------------------------------------------- meetings

def upsert(conn, row: dict) -> None:
    values = {k: row.get(k) for k in FIELDS}
    values["people"] = json.dumps(values["people"] or [], ensure_ascii=False)
    values["raw"] = json.dumps(values["raw"] or {}, ensure_ascii=False)
    for k in ("online", "cancelled", "all_day", "deleted"):
        values[k] = int(bool(values[k]))
    cols = ", ".join(("key", *FIELDS, "updated_at"))
    marks = ", ".join("?" * (len(FIELDS) + 2))
    sets = ", ".join(f"{k} = excluded.{k}" for k in (*FIELDS, "updated_at"))
    conn.execute(f"INSERT INTO meetings ({cols}) VALUES ({marks}) ON CONFLICT (key) DO UPDATE SET {sets}",
                 (row["key"], *values.values(), _now()))


def get(conn, key: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM meetings WHERE key = ?", (key,)).fetchone())


def by_copy(conn, owner: str, copy_id: str) -> dict | None:
    """The meeting Max keeps from this person's copy (a change note names only the copy)."""
    return _row(conn.execute("SELECT * FROM meetings WHERE owner = ? AND copy_id = ?", (owner, copy_id)).fetchone())


def by_ical(conn, ical_uid: str) -> list[dict]:
    return [_row(r) for r in conn.execute("SELECT * FROM meetings WHERE ical_uid = ?", (ical_uid,))]


def for_call(conn, chat_id: str, join_url: str, now: str | None = None) -> dict | None:
    """The meeting a Teams call belongs to (Step 12): by its meeting chat, else by its join link; not gone or
    cancelled. A series shares one chat and link: the occurrence nearest to `now` (UTC text) wins."""
    now = now or _now()
    for column, value in (("chat_id", chat_id), ("join_url", join_url)):
        if not value:
            continue
        r = conn.execute(f"SELECT * FROM meetings WHERE {column} = ? AND deleted = 0 AND cancelled = 0 "
                         "ORDER BY abs(julianday(start_at) - julianday(?)), key LIMIT 1", (value, now)).fetchone()
        if r is not None:
            return _row(r)
    return None


def set_gone(conn, key: str, *, cancelled: bool = False) -> None:
    """Deleted from the owner's calendar (the organizer cancelled it: real Graph deletes the organizer's copy)."""
    conn.execute("UPDATE meetings SET deleted = 1, cancelled = MAX(cancelled, ?), updated_at = ? WHERE key = ?",
                 (int(cancelled), _now(), key))


def set_cancelled(conn, ical_uid: str) -> None:
    """An attendee's copy says the meeting was cancelled: never briefed, never listed."""
    conn.execute("UPDATE meetings SET cancelled = 1, updated_at = ? WHERE ical_uid = ?", (_now(), ical_uid))


def set_chat(conn, key: str, chat_id: str) -> None:
    """The meeting chat as the event read just now names it (the brief goes where its audience was checked)."""
    conn.execute("UPDATE meetings SET chat_id = ?, updated_at = ? WHERE key = ?", (chat_id, _now(), key))


def starting(conn, after: str, until: str) -> list[dict]:
    """Meetings that start after `after` and at or before `until`, not gone, earliest first."""
    return [_row(r) for r in conn.execute(
        "SELECT * FROM meetings WHERE deleted = 0 AND start_at > ? AND start_at <= ? ORDER BY start_at, key",
        (after, until))]


def between(conn, start: str, end: str) -> list[dict]:
    """Meetings overlapping [start, end), not gone, earliest first."""
    return [_row(r) for r in conn.execute(
        "SELECT * FROM meetings WHERE deleted = 0 AND start_at < ? AND end_at > ? ORDER BY start_at, key",
        (end, start))]


def keys_of_owner_between(conn, owner: str, start: str, end: str) -> set[str]:
    return {r[0] for r in conn.execute("SELECT key FROM meetings WHERE owner = ? AND deleted = 0 AND start_at < ? "
                                       "AND end_at > ?", (owner, end, start))}


def previous(conn, m: dict, since: str) -> dict | None:
    """The meeting before this one: the previous occurrence of its series, else the latest earlier meeting with the
    same title since `since`."""
    if m["series"]:
        r = conn.execute("SELECT * FROM meetings WHERE series = ? AND start_at < ? AND key != ? "
                         "ORDER BY start_at DESC LIMIT 1", (m["series"], m["start_at"], m["key"])).fetchone()
        if r is not None:
            return _row(r)
    r = conn.execute("SELECT * FROM meetings WHERE lower(subject) = lower(?) AND subject != '' AND start_at < ? "
                     "AND start_at >= ? AND key != ? ORDER BY start_at DESC LIMIT 1",
                     (m["subject"], m["start_at"], since, m["key"])).fetchone()
    return _row(r)


def purge(conn, before: str) -> int:
    """Meetings that ended before `before` (outside the read window) and their brief records."""
    n = conn.execute("DELETE FROM meetings WHERE end_at < ?", (before,)).rowcount
    conn.execute("DELETE FROM cards WHERE kind = 'brief' AND id IN (SELECT card_id FROM briefs WHERE end_at < ? "
                 "AND state != 'posting')", (before,))
    return n + conn.execute("DELETE FROM briefs WHERE end_at < ? AND state != 'posting'", (before,)).rowcount


# ---------------------------------------------------------------- briefs

def brief(conn, key: str) -> dict | None:
    r = conn.execute("SELECT * FROM briefs WHERE key = ?", (key,)).fetchone()
    return dict(r) if r else None


def brief_of_card(conn, card_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM briefs WHERE card_id = ?", (card_id,)).fetchone()
    return dict(r) if r else None


def claim_brief(conn, key: str, *, meeting: str, chat_id: str, start_at: str, end_at: str, at: str) -> bool:
    """True only for the first claim of this key (two ticks or two copies of Max never brief twice)."""
    cur = conn.execute("INSERT OR IGNORE INTO briefs (key, meeting, chat_id, start_at, end_at, state, at) "
                       "VALUES (?, ?, ?, ?, ?, 'posting', ?)", (key, meeting, chat_id, start_at, end_at, at))
    return cur.rowcount == 1


BRIEF_FIELDS = ("state", "reason", "card_id", "message_id", "label", "edited_at")


def set_brief(conn, key: str, **changes) -> None:
    sets = {k: v for k, v in changes.items() if k in BRIEF_FIELDS}
    if sets:
        conn.execute(f"UPDATE briefs SET {', '.join(f'{k} = ?' for k in sets)} WHERE key = ?", (*sets.values(), key))


def drop_brief(conn, key: str) -> None:
    """A brief that could not be sent: the next tick may try again."""
    conn.execute("DELETE FROM briefs WHERE key = ? AND state = 'posting'", (key,))


def live_briefs(conn) -> list[dict]:
    """Posted briefs whose card still counts down (until "Ended")."""
    return [dict(r) for r in conn.execute("SELECT * FROM briefs WHERE state = 'posted' ORDER BY start_at")]


# ---------------------------------------------------------------- "No briefs for this series"

def opt_out(conn, series: str, by: str, by_name: str, at: str) -> bool:
    cur = conn.execute("INSERT OR IGNORE INTO brief_optouts (series, by, by_name, at) VALUES (?, ?, ?, ?)",
                       (series, by, by_name, at))
    return cur.rowcount == 1


def opted_out(conn) -> set[str]:
    return {r[0] for r in conn.execute("SELECT series FROM brief_optouts")}


# ---------------------------------------------------------------- Step 9d: meetings Max booked, moved or cancelled
# Each action has a done-once key; the row is written BEFORE Outlook is called ("doing"), so after a restart Max
# knows a call may have gone out. Used as: start(conn, key, run_id=..., card_id=..., asker=..., kind="book", ...),
# then finish(conn, key, "done", event_id="...") or "failed" with a note.

def start(conn, key: str, *, run_id: str | None, card_id: str, asker: str, kind: str, event_id: str = "",
          start_at: str | None = None, end_at: str | None = None) -> None:
    """The intent, before Outlook is called. The same key again (a retry) keeps the first row."""
    conn.execute("""INSERT INTO meeting_actions (key, run_id, card_id, asker, kind, event_id, start_at, end_at, state,
                    created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'doing', ?, ?) ON CONFLICT (key) DO NOTHING""",
                 (key, run_id, card_id, asker, kind, event_id, start_at, end_at, _now(), _now()))


def finish(conn, key: str, state: str, *, event_id: str = "", note: str = "") -> None:
    conn.execute("UPDATE meeting_actions SET state = ?, event_id = CASE WHEN ? = '' THEN event_id ELSE ? END, "
                 "note = ?, updated_at = ? WHERE key = ?", (state, event_id, event_id, note[:300], _now(), key))


def action(conn, key: str) -> dict | None:
    """One booking / move / cancel by its done-once key."""
    r = conn.execute("SELECT * FROM meeting_actions WHERE key = ?", (key,)).fetchone()
    return dict(r) if r else None


def of_card(conn, card_id: str) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM meeting_actions WHERE card_id = ? ORDER BY created_at",
                                          (card_id,))]
