"""
The setup page's own data (Step 10): each place's reading on/off and history, and the change log (who changed what,
when). All their SQL lives here. Every other setting is in the limits file (limits.py).
"""

from __future__ import annotations

from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- places

def place_setting(conn, place_key: str) -> dict | None:
    r = conn.execute("SELECT * FROM place_settings WHERE place_key = ?", (place_key,)).fetchone()
    return dict(r) if r else None


def place_settings(conn) -> dict[str, dict]:
    return {r["place_key"]: dict(r) for r in conn.execute("SELECT * FROM place_settings")}


def set_place(conn, place_key: str, *, reading_on: bool, history_days: int | None, pending: str, by: str,
              by_name: str) -> None:
    conn.execute(
        """INSERT INTO place_settings (place_key, reading_on, history_days, pending, changed_by, changed_by_name,
                                       changed_at) VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (place_key) DO UPDATE SET reading_on = excluded.reading_on,
             history_days = excluded.history_days, pending = excluded.pending, changed_by = excluded.changed_by,
             changed_by_name = excluded.changed_by_name, changed_at = excluded.changed_at""",
        (place_key, int(reading_on), history_days, pending, by, by_name, _now()))


def pending_places(conn) -> list[dict]:
    """Places whose read-back or forgetting is still to do (also after a restart)."""
    return [dict(r) for r in conn.execute("SELECT * FROM place_settings WHERE pending != '' ORDER BY changed_at")]


def done(conn, place_key: str, pending: str) -> None:
    """The work is done, unless a newer save asked for other work meanwhile."""
    conn.execute("UPDATE place_settings SET pending = '' WHERE place_key = ? AND pending = ?", (place_key, pending))


# ---------------------------------------------------------------- the change log

def log_change(conn, *, by: str, by_name: str, screen: str, field: str, what: str, old, new,
               place_key: str | None = None) -> int:
    return conn.execute(
        """INSERT INTO setup_changes (at, by, by_name, screen, field, what, place_key, old, new)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (_now(), by, by_name, screen, field, what, place_key, str(old), str(new))).lastrowid


def changes(conn, limit: int | None = None) -> list[dict]:
    """Newest first; `limit` newest only (the setup page: [setup] changes_shown), None = all."""
    return [dict(r) for r in conn.execute("SELECT * FROM setup_changes ORDER BY seq DESC LIMIT ?",
                                          (-1 if limit is None else limit,))]


def changes_since(conn, version: int) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM setup_changes WHERE seq > ? ORDER BY seq", (version,))]


def version(conn) -> int:
    """The setup page's version: the newest change log line (0: nothing changed yet)."""
    return conn.execute("SELECT COALESCE(MAX(seq), 0) FROM setup_changes").fetchone()[0]


def reset(conn) -> list[str]:
    """Simulator only (tests, Reset world): every place setting and the change log go. Returns the places that were
    off or had a different history (they are read again)."""
    keys = [r[0] for r in conn.execute("SELECT place_key FROM place_settings")]
    conn.execute("DELETE FROM place_settings")
    conn.execute("DELETE FROM setup_changes")
    return keys
