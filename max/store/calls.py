"""
A call's transcript, kept for [calls] transcript_days (Step 13a). Text only, never the audio. All its SQL lives here.
Times are UTC text ("2026-12-07T01:00:00Z", sorts as text); `*_ms` are the call's own audio clock.

  open_call(conn, id=..., meeting_key=..., chat_id=..., subject=..., started_utc=..., invited=[...], paused=False)
  set_present(conn, call_id, present)          who was in the call and when they joined / left
  add_line(conn, call_id, line)                a released transcript line (max/calls/transcript.py Line)
  set_paused(conn, call_id, paused, ...)       a pause span starts / ends (the marker "paused 10:42-10:49")
  close_call(conn, call_id, ended_utc)         the call ended (an open pause span ends then too)
  open_rows(conn)                              calls not ended (start-up reads them before close_open_calls; Step 14)
  close_open_calls(conn, now_utc)              start-up: calls left open by a crash or restart are closed
  latest_for_meeting(conn, meeting_key)        the newest call of a meeting (a rejoin after a restart starts paused)
  rows_for_chat(conn, chat_id, live_only)      the calls of a meeting chat (13b "what did I miss?")
  rows_for_meeting(conn, meeting_key, day, tz) a meeting's calls (rejoins), only one team-time day if given
  purge(conn, before_utc)                      calls that ended before, with their lines (the nightly cleanup)
  forget_person(conn, user_id)                 a leaver's lines (and their name in the calls' lists)
  forget_chat(conn, chat_id)                   a deleted meeting chat: its calls and lines
  forget_line(conn, call_id, n)                one line ("Forget a part" on the summary card, Step 14)
Readers (13b's "what did I miss?", Step 14's notes) only through Max, for people invited or in the call.
"""

from __future__ import annotations

import json


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d["invited"] = json.loads(d["invited"] or "[]")
    d["present"] = json.loads(d["present"] or "{}")
    d["pauses"] = json.loads(d["pauses"] or "[]")
    d["paused"] = bool(d["paused"])
    return d


def open_call(conn, *, id: str, meeting_key: str, chat_id: str, subject: str, started_utc: str,
              invited: list[str], paused: bool = False, pauses: list[dict] | None = None) -> None:
    conn.execute("INSERT INTO calls (id, meeting_key, chat_id, subject, started_utc, invited, paused, pauses) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (id, meeting_key, chat_id, subject, started_utc, json.dumps(sorted(set(invited))), int(paused),
                  json.dumps(pauses or [], ensure_ascii=False)))


def get(conn, call_id: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone())


def set_present(conn, call_id: str, present: dict) -> None:
    conn.execute("UPDATE calls SET present = ? WHERE id = ?", (json.dumps(present, ensure_ascii=False), call_id))


def add_line(conn, call_id: str, line) -> None:
    conn.execute("INSERT OR REPLACE INTO call_lines (call_id, n, speaker, user_id, name, start_ms, end_ms, utc, "
                 "text, for_max) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                 (call_id, line.n, line.speaker, line.user_id or "", line.name or "", line.start_ms, line.end_ms,
                  line.utc, line.text, line.for_max))


def lines(conn, call_id: str) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM call_lines WHERE call_id = ? ORDER BY n", (call_id,))]


def set_paused(conn, call_id: str, paused: bool, *, ms: int, utc: str, by: str = "", by_name: str = "") -> None:
    """Paused: a new span starts (from_ms / from_utc, who). Resumed: the open span ends (to_ms / to_utc)."""
    row = get(conn, call_id)
    if row is None:
        return
    spans = row["pauses"]
    if paused:
        spans.append({"from_ms": ms, "from_utc": utc, "to_ms": None, "to_utc": None, "by": by,
                      "by_name": by_name})
    elif spans and spans[-1].get("to_utc") is None:
        spans[-1].update(to_ms=ms, to_utc=utc)
    conn.execute("UPDATE calls SET paused = ?, pauses = ? WHERE id = ?",
                 (int(paused), json.dumps(spans, ensure_ascii=False), call_id))


def _end_spans(spans: list[dict], utc: str) -> list[dict]:
    for s in spans:
        if s.get("to_utc") is None:
            s["to_utc"] = utc
    return spans


def close_call(conn, call_id: str, ended_utc: str) -> None:
    """The call ended. `paused` stays as it was (a rejoin the same day starts paused)."""
    row = get(conn, call_id)
    if row is None:
        return
    conn.execute("UPDATE calls SET ended_utc = ?, pauses = ? WHERE id = ? AND ended_utc IS NULL",
                 (ended_utc, json.dumps(_end_spans(row["pauses"], ended_utc), ensure_ascii=False), call_id))


def open_rows(conn) -> list[dict]:
    """The calls not ended yet, oldest first (at start-up: cut by a crash or restart, read before they are closed)."""
    return [_row(r) for r in conn.execute("SELECT * FROM calls WHERE ended_utc IS NULL ORDER BY started_utc, rowid")]


def close_open_calls(conn, now_utc: str) -> int:
    """At start-up: a call still open was cut by a crash or restart (Max is in no call yet)."""
    n = 0
    for r in conn.execute("SELECT id FROM calls WHERE ended_utc IS NULL").fetchall():
        close_call(conn, r["id"], now_utc)
        n += 1
    return n


def latest_for_meeting(conn, meeting_key: str) -> dict | None:
    return _row(conn.execute("SELECT * FROM calls WHERE meeting_key = ? ORDER BY started_utc DESC, rowid DESC "
                             "LIMIT 1", (meeting_key,)).fetchone())


def rows_for_chat(conn, chat_id: str, live_only: bool = True) -> list[dict]:
    """The calls of a meeting chat, oldest first. live_only: only the ones still running (not ended)."""
    if not chat_id:
        return []
    sql = "SELECT * FROM calls WHERE chat_id = ?" + (" AND ended_utc IS NULL" if live_only else "")
    return [_row(r) for r in conn.execute(sql + " ORDER BY started_utc, rowid", (chat_id,))]


def rows_for_meeting(conn, meeting_key: str, *, day=None, tz=None) -> list[dict]:
    """The calls of a meeting (Max rejoined = several rows), oldest first. With `day` (a date) and `tz` (the team's
    zone): only the calls started that team-time day (a recurring meeting re-uses its key every week)."""
    rows = [_row(r) for r in conn.execute("SELECT * FROM calls WHERE meeting_key = ? ORDER BY started_utc, rowid",
                                          (meeting_key,))]
    if day is None or tz is None:
        return rows
    from max.clock import parse
    return [r for r in rows if parse(r["started_utc"]).astimezone(tz).date() == day]


def _delete(conn, ids: list[str]) -> int:
    for cid in ids:
        conn.execute("DELETE FROM call_lines WHERE call_id = ?", (cid,))
        conn.execute("DELETE FROM calls WHERE id = ?", (cid,))
    return len(ids)


def purge(conn, before_utc: str) -> int:
    """Calls that ended before `before_utc`, with their lines. Returns how many calls went."""
    return _delete(conn, [r["id"] for r in conn.execute(
        "SELECT id FROM calls WHERE ended_utc IS NOT NULL AND ended_utc < ?", (before_utc,))])


def forget_chat(conn, chat_id: str) -> int:
    """A meeting chat was deleted: its calls and their lines go. Returns how many calls went."""
    if not chat_id:
        return 0
    return _delete(conn, [r["id"] for r in conn.execute("SELECT id FROM calls WHERE chat_id = ?", (chat_id,))])


def forget_line(conn, call_id: str, n: int) -> dict | None:
    """One line goes. Returns it as it was, or None if it was already gone."""
    r = conn.execute("SELECT * FROM call_lines WHERE call_id = ? AND n = ?", (call_id, n)).fetchone()
    if r is None:
        return None
    conn.execute("DELETE FROM call_lines WHERE call_id = ? AND n = ?", (call_id, n))
    return dict(r)


def forget_person(conn, user_id: str) -> int:
    """A person who left the company: their lines go, and their id and name leave the calls' lists (invited, present,
    who paused). Returns the lines."""
    if not user_id:
        return 0
    n = conn.execute("DELETE FROM call_lines WHERE user_id = ?", (user_id,)).rowcount
    like = f"%{json.dumps(user_id)}%"
    for row in [_row(r) for r in conn.execute("SELECT * FROM calls WHERE invited LIKE ? OR present LIKE ? OR "
                                              "pauses LIKE ?", (like, like, like))]:
        present = {k: v for k, v in row["present"].items() if k != user_id}
        invited = [p for p in row["invited"] if p != user_id]
        pauses = [{**p, "by": "", "by_name": ""} if p.get("by") == user_id else p for p in row["pauses"]]
        conn.execute("UPDATE calls SET invited = ?, present = ?, pauses = ? WHERE id = ?",
                     (json.dumps(invited), json.dumps(present, ensure_ascii=False),
                      json.dumps(pauses, ensure_ascii=False), row["id"]))
    return n


def people(conn) -> set[str]:
    """Everyone with lines kept (the nightly roster check: who left the company). Guests and unknown speakers have
    no company account to leave."""
    return {r[0] for r in conn.execute("SELECT DISTINCT user_id FROM call_lines")
            if r[0] and not r[0].startswith(("guest:", "unknown:"))}
