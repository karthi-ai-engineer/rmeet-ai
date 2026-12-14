"""
The summaries after meetings (Step 14). One row per meeting per team day (`part` 1); a rejoin after that part was
already made adds part 2, 3 ... covering only the new lines (`from_utc`). All its SQL lives here. Times are UTC text.

  opened(conn, meeting_key=, team_day=)            a call of the meeting started: the waiting part stops counting down
  closed(conn, row=, team_day=, due_utc=, ...)     a call row ended: it joins the waiting part (or a new part); due set
  claim_due(conn, now_utc)                         waiting parts whose time came -> making (each claimed once)
  claim(conn, id, from_states, by_name)            Make one anyway / Try again: short|failed -> making (once)
  set_state(conn, id, state, **fields)             after making: posted | short | nothing | failed | waiting (retry)
  get(conn, id) / of_card(conn, card_id) / for_meeting(conn, meeting_key, team_day)
  purge(conn, before_utc)                          parts made before (the nightly cleanup, with the transcript)
  forget_chat(conn, chat_id)                       a forgotten meeting chat's parts

States: waiting -> making -> posted | short | nothing | failed; short | failed -> making (by a click).
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

STATES = ("waiting", "making", "posted", "short", "nothing", "failed")
DONE = ("posted", "short", "nothing", "failed")
FIELDS = ("due_utc", "attempts", "card_id", "short_card_id", "plan_id", "made_by_name", "error", "subject",
          "organizer", "organizer_name")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d["rows"] = json.loads(d["rows"] or "[]")
    return d


class _tx:
    """BEGIN IMMEDIATE ... COMMIT, unless the caller already holds a transaction (then it is theirs)."""

    def __init__(self, conn):
        self.conn, self.own = conn, not conn.in_transaction

    def __enter__(self):
        if self.own:
            self.conn.execute("BEGIN IMMEDIATE")
        return self.conn

    def __exit__(self, kind, *_):
        if self.own:
            self.conn.execute("ROLLBACK" if kind else "COMMIT")
        return False


def get(conn, id: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM call_summaries WHERE id = ?", (id,)).fetchone())


def of_card(conn, card_id: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM call_summaries WHERE card_id = ? OR short_card_id = ?",
                             (card_id, card_id)).fetchone())


def for_meeting(conn, meeting_key: str, team_day: str) -> list[dict]:
    return [_row(r) for r in conn.execute("SELECT * FROM call_summaries WHERE meeting_key = ? AND team_day = ? "
                                          "ORDER BY part", (meeting_key, team_day))]


def opened(conn, *, meeting_key: str, team_day: str) -> None:
    conn.execute("UPDATE call_summaries SET due_utc = NULL, updated_utc = ? WHERE meeting_key = ? AND team_day = ? "
                 "AND state = 'waiting'", (_now(), meeting_key, team_day))


def closed(conn, *, row: dict, team_day: str, due_utc: str, organizer: str = "", organizer_name: str = "") -> str:
    """The call row `row` (a calls row: id, meeting_key, chat_id, subject, started_utc) ended. It joins the meeting's
    waiting part of that day, or starts one (part 1, or the next part from the row's start when the last part is
    already made or being made). Returns the part's id."""
    now = _now()
    with _tx(conn):
        parts = [_row(r) for r in conn.execute("SELECT * FROM call_summaries WHERE meeting_key = ? AND team_day = ? "
                                               "ORDER BY part", (row["meeting_key"], team_day))]
        waiting = next((p for p in parts if p["state"] == "waiting"), None)
        if waiting is not None:
            rows = waiting["rows"] + ([row["id"]] if row["id"] not in waiting["rows"] else [])
            conn.execute("UPDATE call_summaries SET rows = ?, due_utc = ?, subject = ?, updated_utc = ? WHERE id = ?",
                         (json.dumps(rows), due_utc, row.get("subject") or waiting["subject"], now, waiting["id"]))
            if organizer and not waiting["organizer"]:
                conn.execute("UPDATE call_summaries SET organizer = ?, organizer_name = ? WHERE id = ?",
                             (organizer, organizer_name, waiting["id"]))
            return waiting["id"]
        part = (parts[-1]["part"] + 1) if parts else 1
        sid = f"sum-{uuid.uuid4().hex[:12]}"
        conn.execute(
            "INSERT INTO call_summaries (id, meeting_key, team_day, part, chat_id, subject, organizer, organizer_name, "
            "rows, from_utc, state, due_utc, created_utc, updated_utc) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
            "'waiting', ?, ?, ?)",
            (sid, row["meeting_key"], team_day, part, row.get("chat_id") or "", row.get("subject") or "", organizer,
             organizer_name, json.dumps([row["id"]]), row["started_utc"] if part > 1 else None, due_utc, now, now))
        return sid


def claim_due(conn, now_utc: str) -> list[dict]:
    """Waiting parts whose time came, now `making` (a second caller gets nothing for them)."""
    with _tx(conn):
        due = [_row(r) for r in conn.execute("SELECT * FROM call_summaries WHERE state = 'waiting' AND due_utc IS NOT "
                                             "NULL AND due_utc <= ? ORDER BY due_utc", (now_utc,))]
        for p in due:
            conn.execute("UPDATE call_summaries SET state = 'making', updated_utc = ? WHERE id = ?", (_now(), p["id"]))
            p["state"] = "making"
    return due


def claim(conn, id: str, from_states: tuple[str, ...], by_name: str = "") -> bool:
    """One click wins: the part moves from one of `from_states` to `making`. False = not in those states (any more)."""
    marks = ", ".join("?" for _ in from_states)
    cur = conn.execute(f"UPDATE call_summaries SET state = 'making', made_by_name = ?, updated_utc = ? "
                       f"WHERE id = ? AND state IN ({marks})", (by_name, _now(), id, *from_states))
    return cur.rowcount == 1


def set_state(conn, id: str, state: str, **fields) -> dict | None:
    if state not in STATES:
        raise ValueError(f"unknown summary state {state!r}")
    sets = {k: v for k, v in fields.items() if k in FIELDS}
    cols = "".join(f", {k} = ?" for k in sets)
    conn.execute(f"UPDATE call_summaries SET state = ?{cols}, updated_utc = ? WHERE id = ?",
                 (state, *sets.values(), _now(), id))
    return get(conn, id)


def purge(conn, before_utc: str) -> int:
    return conn.execute("DELETE FROM call_summaries WHERE created_utc < ? AND state != 'making'",
                        (before_utc,)).rowcount


def forget_chat(conn, chat_id: str) -> int:
    return conn.execute("DELETE FROM call_summaries WHERE chat_id = ?", (chat_id,)).rowcount
