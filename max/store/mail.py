"""
The log of emails Max sent in someone's name (Step 9c; decision 8). All its SQL lives here. It holds no email text,
only what the limits and the "done once" rule need: who, to whom, the subject, a hash of the body, the state.

  if begin(conn, key, ...):          # True only the first time: a double click or a retry can't send twice
      ... POST sendMail once ...
      finish(conn, key, "sent")
  sent_today(conn, day, asker)       # what counts towards the per-person / per-company limits

States: sending (marked BEFORE the call) -> sent | failed (Outlook said no: nothing went out) | unclear (no clear
answer: it may have gone out; never retried by itself).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

COUNTS = ("sending", "sent", "unclear")      # may have gone out: they count towards the daily limits


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def body_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def begin(conn, key: str, *, run_id: str | None, card_id: str | None, asker: str, asker_name: str, to: list[str],
          cc: list[str], subject: str, body: str, reply_to: str | None, day: str) -> bool:
    """Mark an email "sending" before it is handed to Outlook. False: this key was already used (sent once)."""
    cur = conn.execute(
        """INSERT OR IGNORE INTO sent_mail (key, run_id, card_id, asker, asker_name, to_addrs, cc_addrs, subject,
           body_hash, reply_to, state, error, day, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'sending', '', ?, ?)""",
        (key, run_id, card_id, asker, asker_name, json.dumps(sorted(to)), json.dumps(sorted(cc)), subject,
         body_hash(body), reply_to, day, _now()))
    return cur.rowcount == 1


def finish(conn, key: str, state: str, error: str = "") -> None:
    if state not in ("sent", "failed", "unclear"):
        raise ValueError(f"unknown state {state!r}")
    conn.execute("UPDATE sent_mail SET state = ?, error = ?, at = ? WHERE key = ?", (state, error[:300], _now(), key))


def get(conn, key: str) -> dict | None:
    r = conn.execute("SELECT * FROM sent_mail WHERE key = ?", (key,)).fetchone()
    if r is None:
        return None
    d = dict(r)
    d["to_addrs"], d["cc_addrs"] = json.loads(d["to_addrs"]), json.loads(d["cc_addrs"])
    return d


def sent_today(conn, day: str, asker: str | None = None) -> int:
    """Emails that may have gone out on this team-time day (YYYY-MM-DD): by one person, or by everyone (None)."""
    sql = f"SELECT COUNT(*) FROM sent_mail WHERE day = ? AND state IN ({','.join('?' * len(COUNTS))})"
    args: list = [day, *COUNTS]
    if asker is not None:
        sql, args = sql + " AND asker = ?", args + [asker]
    return conn.execute(sql, args).fetchone()[0]
