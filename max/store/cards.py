"""
Cards with buttons (09-cards.md Part 1): who may press them, first click wins, expiry. All their SQL lives here.

  card = new(conn, run_id=..., kind="working", conversation=..., allowed=[aad], allowed_mri=["29:..."], data={...})
  if claim(conn, card_id, by=aad, by_name="Prince", verb="stop"): ...   # True only for the first click
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in ("allowed", "allowed_mri", "data"):
        d[k] = json.loads(d[k]) if d[k] else ([] if k != "data" else {})
    return d


def new(conn, *, run_id: str | None, kind: str, conversation: str, allowed: list[str], allowed_mri: list[str],
        data: dict, expires_h: float | None = None) -> dict:
    cid = uuid.uuid4().hex
    expires = (_now() + timedelta(hours=expires_h)).isoformat(timespec="seconds") if expires_h else None
    conn.execute(
        """INSERT INTO cards (id, run_id, kind, state, conversation, allowed, allowed_mri, data, expires_at, created_at)
           VALUES (?, ?, ?, 'open', ?, ?, ?, ?, ?, ?)""",
        (cid, run_id, kind, conversation, json.dumps(sorted(set(allowed))), json.dumps(sorted(set(allowed_mri))),
         json.dumps(data, ensure_ascii=False), expires, _now().isoformat(timespec="seconds")))
    return get(conn, cid)


def get(conn, card_id: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone())


def for_run(conn, run_id: str, kind: str | None = None) -> list[dict]:
    sql, args = "SELECT * FROM cards WHERE run_id = ?", [run_id]
    if kind:
        sql, args = sql + " AND kind = ?", args + [kind]
    return [_row(r) for r in conn.execute(sql + " ORDER BY created_at", args)]


def of_kind(conn, kind: str, state: str | None = None) -> list[dict]:
    sql, args = "SELECT * FROM cards WHERE kind = ?", [kind]
    if state:
        sql, args = sql + " AND state = ?", args + [state]
    return [_row(r) for r in conn.execute(sql + " ORDER BY created_at", args)]


def open_of_kind(conn, kind: str) -> list[dict]:
    return of_kind(conn, kind, "open")


def latest_in_message(conn, message_id: str) -> dict | None:
    """The newest card in one message (a Working card becomes the Continue or approval card there)."""
    r = conn.execute("SELECT * FROM cards WHERE message_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                     (message_id,)).fetchone()
    return _row(r)


def set_message(conn, card_id: str, message_id: str) -> None:
    conn.execute("UPDATE cards SET message_id = ? WHERE id = ?", (message_id, card_id))


def set_data(conn, card_id: str, data: dict) -> None:
    conn.execute("UPDATE cards SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), card_id))


def set_allowed(conn, card_id: str, allowed: list[str], allowed_mri: list[str]) -> None:
    """Who may press a card that stays open (a plan card whose tasks got a new owner)."""
    conn.execute("UPDATE cards SET allowed = ?, allowed_mri = ? WHERE id = ?",
                 (json.dumps(sorted(set(allowed))), json.dumps(sorted(set(allowed_mri))), card_id))


def claim(conn, card_id: str, *, by: str, by_name: str, verb: str) -> bool:
    """The first click wins: True only for the click that closes an open card (09-cards.md: "done once")."""
    cur = conn.execute(
        """UPDATE cards SET state = 'done', done_by = ?, done_name = ?, done_verb = ?, done_at = ?
           WHERE id = ? AND state = 'open'""", (by, by_name, verb, _now().isoformat(timespec="seconds"), card_id))
    return cur.rowcount == 1


def reopen(conn, card_id: str) -> None:
    """Undo a click whose action could not be done (the card's buttons work again)."""
    conn.execute("UPDATE cards SET state = 'open', done_by = NULL, done_name = NULL, done_verb = NULL, done_at = NULL "
                 "WHERE id = ? AND state = 'done'", (card_id,))


def close(conn, card_id: str, *, verb: str, by: str = "", by_name: str = "") -> None:
    """Close a card by Max himself (the answer came, the run ended)."""
    conn.execute("""UPDATE cards SET state = 'done', done_by = ?, done_name = ?, done_verb = ?, done_at = ?
                    WHERE id = ? AND state = 'open'""", (by, by_name, verb, _now().isoformat(timespec="seconds"), card_id))


def due(conn, now: datetime | None = None) -> list[dict]:
    """Open cards past their expiry."""
    at = (now or _now()).isoformat(timespec="seconds")
    return [_row(r) for r in conn.execute(
        "SELECT * FROM cards WHERE state = 'open' AND expires_at IS NOT NULL AND expires_at <= ?", (at,))]


def expire(conn, card_id: str) -> bool:
    cur = conn.execute("UPDATE cards SET state = 'expired', done_at = ? WHERE id = ? AND state = 'open'",
                       (_now().isoformat(timespec="seconds"), card_id))
    return cur.rowcount == 1


def delete(conn, card_id: str) -> None:
    """A card whose message never went out (a failed send): no row left behind."""
    conn.execute("DELETE FROM cards WHERE id = ?", (card_id,))


def unsent_for_job(conn, job_id: int, key: str) -> dict | None:
    """A reminder card made for this run of a job whose send failed: reused when the send is tried again."""
    return _row(conn.execute(
        "SELECT * FROM cards WHERE kind = 'reminder' AND message_id IS NULL AND json_extract(data, '$.job') = ? "
        "AND json_extract(data, '$.key') = ? ORDER BY created_at DESC LIMIT 1", (job_id, key)).fetchone())


def purge_job_cards(conn, before: str) -> int:
    """Cards Max made for jobs (reminders, chases; no run of their own) older than `before`."""
    return conn.execute("DELETE FROM cards WHERE run_id IS NULL AND kind IN ('reminder', 'chase') AND created_at < ?",
                        (before,)).rowcount
