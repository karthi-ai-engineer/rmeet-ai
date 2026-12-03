"""
The log of meetings Max booked, moved or cancelled for a person (Step 9d). Each action has a done-once key; the row is
written BEFORE Outlook is called ("doing"), so after a restart Max knows a call may have gone out. All its SQL is here.

  start(conn, key, run_id=..., card_id=..., asker=..., kind="book", start_at=..., end_at=...)
  finish(conn, key, "done", event_id="...")      or "failed" with a note
"""

from __future__ import annotations

from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def start(conn, key: str, *, run_id: str | None, card_id: str, asker: str, kind: str, event_id: str = "",
          start_at: str | None = None, end_at: str | None = None) -> None:
    """The intent, before Outlook is called. The same key again (a retry) keeps the first row."""
    conn.execute("""INSERT INTO meeting_actions (key, run_id, card_id, asker, kind, event_id, start_at, end_at, state,
                    created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'doing', ?, ?) ON CONFLICT (key) DO NOTHING""",
                 (key, run_id, card_id, asker, kind, event_id, start_at, end_at, _now(), _now()))


def finish(conn, key: str, state: str, *, event_id: str = "", note: str = "") -> None:
    conn.execute("UPDATE meeting_actions SET state = ?, event_id = CASE WHEN ? = '' THEN event_id ELSE ? END, "
                 "note = ?, updated_at = ? WHERE key = ?", (state, event_id, event_id, note[:300], _now(), key))


def get(conn, key: str) -> dict | None:
    r = conn.execute("SELECT * FROM meeting_actions WHERE key = ?", (key,)).fetchone()
    return dict(r) if r else None


def of_card(conn, card_id: str) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM meeting_actions WHERE card_id = ? ORDER BY created_at",
                                          (card_id,))]
