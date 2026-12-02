"""
The knowledge working layer (Step 4): places + who may see them, file versions, extractions, pieces, the keyword
index (FTS5) and meaning vectors. Rebuildable from the raw layer at any time. All its SQL lives here.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone

import numpy as np


def plain_numbers(text: str) -> str:
    """Numbers written one way for keyword search: '16,900' -> '16900' (spreadsheets store 16900)."""
    return re.sub(r"(?<=\d)[, ](?=\d{3}(?!\d))", "", text)  # comma or thin space, never a plain space


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


# ---------------------------------------------------------------- places and who may see them

def upsert_place(conn, *, key: str, kind: str, graph_id: str, name: str, members: list[str],
                 team_id: str | None = None, private: bool = False) -> None:
    conn.execute(
        """INSERT INTO places (key, kind, team_id, graph_id, name, private, members, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(key) DO UPDATE SET name = excluded.name, private = excluded.private,
             members = excluded.members, updated_at = excluded.updated_at""",
        (key, kind, team_id, graph_id, name, int(private), json.dumps(sorted(members)), _now()))


def places(conn) -> list[dict]:
    return [{**dict(r), "members": json.loads(r["members"])} for r in conn.execute("SELECT * FROM places ORDER BY name")]


def visible_places(conn, user_id: str) -> set[str]:
    """The places this person may see (privacy filter: it runs before any search)."""
    return {p["key"] for p in places(conn) if user_id in p["members"]}


def places_for_audience(conn, audience: set[str] | frozenset[str]) -> set[str]:
    """The places EVERY person in the audience may see: an answer everyone in a conversation reads may only use
    these (R-8). An empty audience sees nothing."""
    if not audience:
        return set()
    return {p["key"] for p in places(conn) if set(audience) <= set(p["members"])}


def place(conn, key: str) -> dict | None:
    r = conn.execute("SELECT * FROM places WHERE key = ?", (key,)).fetchone()
    return {**dict(r), "members": json.loads(r["members"])} if r else None


def set_members(conn, key: str, members: list[str]) -> None:
    conn.execute("UPDATE places SET members = ?, updated_at = ? WHERE key = ?", (json.dumps(sorted(members)), _now(), key))


def messages_in(conn, place_key: str) -> list[dict]:
    """The newest version of every message Max has of one place, oldest first, deleted ones left out.
    Each: the Graph message (payload) as stored."""
    prefix = place_key + "#"
    rows = conn.execute(
        """SELECT r.payload FROM raw_items r
           JOIN (SELECT item_id, MAX(seq) AS seq FROM raw_items WHERE kind = 'message' AND substr(item_id, 1, ?) = ?
                 GROUP BY item_id) m ON m.seq = r.seq
           WHERE r.deleted = 0""", (len(prefix), prefix)).fetchall()
    msgs = [json.loads(r["payload"]) for r in rows]
    return sorted((m for m in msgs if m.get("createdDateTime")), key=lambda m: m["createdDateTime"])


def wipe_message_text(conn, item_id: str) -> int:
    """"Forget this": every stored version of one message (older edits too) loses its text and attachments."""
    n = 0
    for seq, payload in conn.execute("SELECT seq, payload FROM raw_items WHERE kind = 'message' AND item_id = ?",
                                     (item_id,)).fetchall():
        p = json.loads(payload)
        if p.get("body") or p.get("attachments"):
            p["body"], p["attachments"] = {"contentType": "text", "content": ""}, []
            conn.execute("UPDATE raw_items SET payload = ? WHERE seq = ?", (json.dumps(p, ensure_ascii=False), seq))
            n += 1
    return n


# ---------------------------------------------------------------- Max's own messages (never a source for himself)

def own_apps(conn) -> set[str]:
    """Max's own app ids, as Teams showed them (the bot id he is addressed by is 28:<app id>)."""
    r = conn.execute("SELECT value FROM memory_state WHERE key = 'own_apps'").fetchone()
    return set(json.loads(r["value"])) if r else set()


def add_own_app(conn, app_id: str) -> bool:
    """Remember one of Max's own app ids. True if it was new."""
    known = own_apps(conn)
    if not app_id or app_id in known:
        return False
    conn.execute("INSERT OR REPLACE INTO memory_state VALUES ('own_apps', ?)", (json.dumps(sorted(known | {app_id})),))
    return True


def is_max(msg: dict, place_key: str, apps: set[str], posted: set[tuple[str, str]]) -> bool:
    """A message by Max himself: sent by an app that is Max's own, or one Max kept the id of when he posted it.
    Other bots and apps (Workflows, Jira, ...) are not Max: their posts are the team's knowledge."""
    app = (msg.get("from") or {}).get("application") or {}
    if not app or (msg.get("from") or {}).get("user"):
        return False
    return app.get("id") in apps or (place_key, msg.get("id")) in posted


# ---------------------------------------------------------------- files

def save_file_version(conn, *, item_id: str, version: str, place_key: str, name: str, modified: str, by_name: str,
                      size: int, path: str, current: bool) -> None:
    conn.execute(
        """INSERT INTO file_versions (item_id, version, place_key, name, modified, by_name, size, path, current)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(item_id, version) DO UPDATE SET place_key = excluded.place_key, name = excluded.name,
             modified = excluded.modified, by_name = excluded.by_name, size = excluded.size, path = excluded.path""",
        (item_id, version, place_key, name, modified, by_name, size, path, 0))
    if current:
        conn.execute("UPDATE file_versions SET current = (version = ?) WHERE item_id = ?", (version, item_id))


def forget_file(conn, item_id: str) -> None:
    """The file is gone from Teams (or older than the window): no version is current any more."""
    conn.execute("UPDATE file_versions SET current = 0 WHERE item_id = ?", (item_id,))


def file_versions(conn, item_id: str) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM file_versions WHERE item_id = ? ORDER BY CAST(version AS REAL)",
                                          (item_id,))]


def current_file(conn, item_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM file_versions WHERE item_id = ? AND current = 1", (item_id,)).fetchone()
    return dict(r) if r else None


def current_files(conn) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM file_versions WHERE current = 1 ORDER BY name")]


def drop_extraction(conn, item_id: str, version: str) -> None:
    conn.execute("DELETE FROM extractions WHERE item_id = ? AND version = ?", (item_id, version))


def get_extraction(conn, item_id: str, version: str) -> dict | None:
    r = conn.execute("SELECT * FROM extractions WHERE item_id = ? AND version = ?", (item_id, version)).fetchone()
    return {**dict(r), "sections": json.loads(r["sections"])} if r else None


def put_extraction(conn, *, item_id: str, version: str, method: str, quality: str, note: str, sections: list[dict]) -> None:
    conn.execute("INSERT OR REPLACE INTO extractions VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (item_id, version, method, quality, note, json.dumps(sections, ensure_ascii=False), _now()))


# ---------------------------------------------------------------- pieces

def replace_pieces(conn, item_key: str, pieces: list[dict]) -> list[int]:
    """All pieces of one item, swapped in one step (an edit never leaves old text searchable)."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        old_vectors = {(r[0], r[1]): (r[2], r[3]) for r in conn.execute(
            """SELECT p.title, p.text, v.model, v.vector FROM pieces p JOIN piece_vectors v ON v.piece_id = p.id
               WHERE p.item_key = ?""", (item_key,))}
        conn.execute("DELETE FROM pieces WHERE item_key = ?", (item_key,))
        ids = []
        for p in pieces:
            cur = conn.execute(
                """INSERT INTO pieces (item_key, place_key, source, title, location, text, search_text, author,
                                      modified, tokens) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (item_key, p["place_key"], p["source"], p["title"], json.dumps(p["location"], ensure_ascii=False),
                 p["text"], plain_numbers(p["text"]), p.get("author", ""), p["modified"], p["tokens"]))
            ids.append(cur.lastrowid)
            if (p["title"], p["text"]) in old_vectors:  # same words: its meaning vector is still right (no AI cost)
                model, vec = old_vectors[(p["title"], p["text"])]
                conn.execute("INSERT INTO piece_vectors VALUES (?, ?, ?)", (cur.lastrowid, model, vec))
        conn.execute("COMMIT")
        return ids
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def item_keys(conn, source: str | None = None) -> set[str]:
    sql, args = "SELECT DISTINCT item_key FROM pieces", ()
    if source:
        sql, args = sql + " WHERE source = ?", (source,)
    return {r[0] for r in conn.execute(sql, args)}


def get_pieces(conn, ids: list[int]) -> list[dict]:
    if not ids:
        return []
    rows = conn.execute(f"SELECT * FROM pieces WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()
    by_id = {r["id"]: {**dict(r), "location": json.loads(r["location"])} for r in rows}
    return [by_id[i] for i in ids if i in by_id]


def keyword_search(conn, fts_query: str, place_keys: set[str], limit: int) -> list[tuple[int, float]]:
    """(piece id, score) best first. bm25 is negative in SQLite (lower = better); the title counts double."""
    if not place_keys or not fts_query:
        return []
    marks = ",".join("?" * len(place_keys))
    try:
        rows = conn.execute(
            f"""SELECT p.id, bm25(pieces_fts, 2.0, 1.0) AS score FROM pieces_fts
                JOIN pieces p ON p.id = pieces_fts.rowid
                WHERE pieces_fts MATCH ? AND p.place_key IN ({marks}) ORDER BY score LIMIT ?""",
            (fts_query, *sorted(place_keys), limit)).fetchall()
    except sqlite3.OperationalError:  # a query FTS5 can't parse: no keyword hits (meaning search still works)
        return []
    return [(r["id"], -r["score"]) for r in rows]


# ---------------------------------------------------------------- meaning vectors

def set_vectors(conn, model: str, items: list[tuple[int, list[float]]]) -> None:
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.executemany("INSERT OR REPLACE INTO piece_vectors VALUES (?, ?, ?)",
                         [(pid, model, np.asarray(v, dtype=np.float32).tobytes()) for pid, v in items])
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def pieces_without_vectors(conn, model: str) -> list[dict]:
    rows = conn.execute("""SELECT p.id, p.title, p.text FROM pieces p
                           LEFT JOIN piece_vectors v ON v.piece_id = p.id AND v.model = ?
                           WHERE v.piece_id IS NULL ORDER BY p.id""", (model,)).fetchall()
    return [dict(r) for r in rows]


def vectors(conn, model: str, place_keys: set[str]) -> tuple[list[int], np.ndarray]:
    """Piece ids and their vectors (one row each), only for the given places."""
    if not place_keys:
        return [], np.zeros((0, 0), dtype=np.float32)
    marks = ",".join("?" * len(place_keys))
    rows = conn.execute(f"""SELECT v.piece_id, v.vector FROM piece_vectors v JOIN pieces p ON p.id = v.piece_id
                            WHERE v.model = ? AND p.place_key IN ({marks})""", (model, *sorted(place_keys))).fetchall()
    if not rows:
        return [], np.zeros((0, 0), dtype=np.float32)
    return [r[0] for r in rows], np.vstack([np.frombuffer(r[1], dtype=np.float32) for r in rows])


def stats(conn) -> dict:
    one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {"places": one("SELECT COUNT(*) FROM places"), "pieces": one("SELECT COUNT(*) FROM pieces"),
            "messages": one("""SELECT COUNT(*) FROM raw_items r JOIN (SELECT item_id, MAX(seq) AS seq FROM raw_items
                               WHERE kind = 'message' GROUP BY item_id) m ON m.seq = r.seq WHERE r.deleted = 0"""),
            "vectors": one("SELECT COUNT(*) FROM piece_vectors"),
            "files": one("SELECT COUNT(*) FROM file_versions WHERE current = 1"),
            "extractions_failed": one("SELECT COUNT(*) FROM extractions WHERE quality = 'failed'")}
