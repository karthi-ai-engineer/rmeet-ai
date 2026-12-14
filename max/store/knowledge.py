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
                 team_id: str | None = None, private: bool = False, chat_type: str = "") -> None:
    conn.execute(
        """INSERT INTO places (key, kind, team_id, graph_id, name, private, members, updated_at, chat_type)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(key) DO UPDATE SET name = excluded.name, private = excluded.private,
             members = excluded.members, updated_at = excluded.updated_at, chat_type = excluded.chat_type""",
        (key, kind, team_id, graph_id, name, int(private), json.dumps(sorted(members)), _now(), chat_type))


def _place_row(r) -> dict:
    return {**dict(r), "members": json.loads(r["members"]), "member_since": json.loads(r["member_since"] or "{}")}


def places(conn) -> list[dict]:
    return [_place_row(r) for r in conn.execute("SELECT * FROM places ORDER BY name")]


def off_places(conn) -> set[str]:
    """Places the team lead turned off on the setup page (Step 10): never read, never used anywhere."""
    return {r[0] for r in conn.execute("SELECT place_key FROM place_settings WHERE reading_on = 0")}


def visible_places(conn, user_id: str) -> set[str]:
    """The places this person may see (privacy filter: it runs before any search). A place turned off: none."""
    off = off_places(conn)
    return {p["key"] for p in places(conn) if user_id in p["members"] and p["key"] not in off}


def places_for_audience(conn, audience: set[str] | frozenset[str]) -> set[str]:
    """The places EVERY person in the audience may see: an answer everyone in a conversation reads may only use
    these (R-8). An empty audience sees nothing. A place turned off on the setup page: never."""
    if not audience:
        return set()
    off = off_places(conn)
    return {p["key"] for p in places(conn) if set(audience) <= set(p["members"]) and p["key"] not in off}


def place(conn, key: str) -> dict | None:
    r = conn.execute("SELECT * FROM places WHERE key = ?", (key,)).fetchone()
    return _place_row(r) if r else None


def set_members(conn, key: str, members: list[str]) -> None:
    conn.execute("UPDATE places SET members = ?, updated_at = ? WHERE key = ?", (json.dumps(sorted(members)), _now(), key))


# ---------------------------------------------------------------- people added later without the history (Step 11)
# Teams: a person added to a group chat may get none of the chat's history (Graph's visibleHistoryStartDateTime on
# the chat member). While such a person is in an answer's audience, nothing from before that moment is used there:
# not the messages, not search pieces made from them, not summary lines, not facts learned only from them.

def history_starts(members: list[dict]) -> dict[str, str]:
    """From Graph's conversation members: AAD id -> the moment from which they see the messages, only for members
    who don't see all of it (Graph's "all history" is 0001-01-01T00:00:00Z)."""
    out = {}
    for m in members:
        start = str(m.get("visibleHistoryStartDateTime") or "")
        if m.get("userId") and start and not start.startswith("0001-"):
            out[m["userId"]] = _iso_z(start) or "9999"      # unreadable: nothing before "now" is safe to show
    return out


def set_member_since(conn, key: str, since: dict[str, str]) -> None:
    conn.execute("UPDATE places SET member_since = ? WHERE key = ?", (json.dumps(since, sort_keys=True), key))


def history_cutoffs(conn, place_keys, audience=None) -> dict[str, str]:
    """Place key -> the moment from which EVERYONE in the audience sees its messages (the latest history start of
    anyone there who was added without the history). Only places that have one: everywhere else nothing changes.
    audience None: all of each place's own members (its thread memory is shown to everyone in it)."""
    keys = set(place_keys)
    out = {}
    for r in conn.execute("SELECT key, members, member_since FROM places WHERE member_since NOT IN ('{}', '')"):
        if r["key"] not in keys:
            continue
        since = json.loads(r["member_since"])
        who = json.loads(r["members"]) if audience is None else audience
        starts = [since[a] for a in who if a in since]
        if starts:
            out[r["key"]] = max(starts)
    return out


def history_cutoff(conn, place_key: str | None, audience=None) -> str | None:
    """history_cutoffs for one place (None: everyone there sees all of its history)."""
    return history_cutoffs(conn, {place_key}, audience).get(place_key) if place_key else None


def before_cutoff(iso: str | None, cutoff: str | None) -> bool:
    """Something created at `iso` is from before the cut-off (an unreadable time counts as before: the safe side)."""
    return cutoff is not None and (_iso_z(iso or "") or "") < cutoff


def hidden_for(conn, place_key: str | None, created_iso: str | None, recipients) -> bool:
    """Something from this place, made at `created_iso`, may not go to these recipients (a post, an email): one of
    them was added to the place without the history after it was made. An unknown time counts as before (safe side)."""
    return before_cutoff(created_iso, history_cutoff(conn, place_key, set(recipients)))


def pieces_before(conn, cutoffs: dict[str, str]) -> set[int]:
    """Search pieces with anything from before their place's cut-off. A chat conversation that started before
    someone joined goes whole (the safe side: its later lines may answer the earlier ones)."""
    out: set[int] = set()
    for key, cut in cutoffs.items():
        created = {m["id"]: m["createdDateTime"] for m in messages_in(conn, key)}
        for r in conn.execute("SELECT id, location, modified FROM pieces WHERE place_key = ?", (key,)):
            ids = json.loads(r["location"]).get("messages") or []
            times = [created.get(i) for i in ids] if ids else [r["modified"]]
            if any(before_cutoff(t, cut) for t in times):
                out.add(r["id"])
    return out


def messages_in(conn, place_key: str, since: str | None = None) -> list[dict]:
    """The newest version of every message Max has of one place, oldest first, deleted ones left out.
    Each: the Graph message (payload) as stored. since: only messages created from then on (history_cutoff)."""
    prefix = place_key + "#"
    rows = conn.execute(
        """SELECT r.payload FROM raw_items r
           JOIN (SELECT item_id, MAX(seq) AS seq FROM raw_items WHERE kind = 'message' AND substr(item_id, 1, ?) = ?
                 GROUP BY item_id) m ON m.seq = r.seq
           WHERE r.deleted = 0""", (len(prefix), prefix)).fetchall()
    msgs = [json.loads(r["payload"]) for r in rows]
    return sorted((m for m in msgs if m.get("createdDateTime") and not before_cutoff(m["createdDateTime"], since)),
                  key=lambda m: m["createdDateTime"])


def forget_messages(conn, place_key: str, *, before: str | None = None, source: str = "setup") -> int:
    """Max forgets what he read in a place (turned off on the setup page), or only its messages from before `before`
    (a shorter history; a channel thread counts by its newest message, as when reading): each gets a 'deleted' version
    in raw (never a real deletion: its decision stays). Returns how many."""
    prefix = place_key + "#"
    rows = conn.execute(
        """SELECT r.item_id, r.payload FROM raw_items r
           JOIN (SELECT item_id, MAX(seq) AS seq FROM raw_items WHERE kind = 'message' AND substr(item_id, 1, ?) = ?
                 GROUP BY item_id) m ON m.seq = r.seq WHERE r.deleted = 0""", (len(prefix), prefix)).fetchall()
    msgs = [(r["item_id"], json.loads(r["payload"])) for r in rows]
    if before is not None:
        def when(p):
            return p.get("lastModifiedDateTime") or p.get("createdDateTime") or ""
        newest: dict[str, str] = {}
        chat = place_key.startswith("chat:")
        for _, p in msgs:
            group = p.get("id") if chat else (p.get("replyToId") or p.get("id"))
            newest[group] = max(newest.get(group, ""), when(p))
        keep_after = _iso_z(before)
        msgs = [(i, p) for i, p in msgs
                if _iso_z(newest[p.get("id") if chat else (p.get("replyToId") or p.get("id"))]) < keep_after]
    stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    from max.store.db import put_raw
    for item_id, p in msgs:
        put_raw(conn, "message", item_id, {**p, "deletedDateTime": stamp, "body": {"contentType": "html", "content": ""},
                                           "attachments": []}, source=source, deleted=True)
    return len(msgs)


def _iso_z(text: str) -> str:
    """A Graph time as a comparable UTC string."""
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
    except (ValueError, AttributeError):
        return ""


def files_of_place(conn, place_key: str) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM file_versions WHERE place_key = ?", (place_key,))]


def forget_file_versions(conn, item_id: str) -> list[str]:
    """A file of a place turned off: its versions and readings go (Max reads it again if the place comes back).
    Returns the saved files' paths (the caller deletes them)."""
    paths = [r[0] for r in conn.execute("SELECT path FROM file_versions WHERE item_id = ?", (item_id,))]
    conn.execute("DELETE FROM extractions WHERE item_id = ?", (item_id,))
    conn.execute("DELETE FROM file_versions WHERE item_id = ?", (item_id,))
    return paths


def drop_pieces_of_place(conn, place_key: str) -> int:
    """Every search piece of a place goes at once (with their meaning vectors)."""
    items = {r[0] for r in conn.execute("SELECT DISTINCT item_key FROM pieces WHERE place_key = ?", (place_key,))}
    for item in items:
        replace_pieces(conn, item, [])
    return len(items)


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


def keyword_search(conn, fts_query: str, place_keys: set[str], limit: int,
                   hide: set[int] = frozenset()) -> list[tuple[int, float]]:
    """(piece id, score) best first. bm25 is negative in SQLite (lower = better); the title counts double.
    hide: pieces never returned (from before someone in the audience joined)."""
    if not place_keys or not fts_query:
        return []
    marks = ",".join("?" * len(place_keys))
    hidden = f" AND p.id NOT IN ({','.join('?' * len(hide))})" if hide else ""
    try:
        rows = conn.execute(
            f"""SELECT p.id, bm25(pieces_fts, 2.0, 1.0) AS score FROM pieces_fts
                JOIN pieces p ON p.id = pieces_fts.rowid
                WHERE pieces_fts MATCH ? AND p.place_key IN ({marks}){hidden} ORDER BY score LIMIT ?""",
            (fts_query, *sorted(place_keys), *sorted(hide), limit)).fetchall()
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


def vectors(conn, model: str, place_keys: set[str], hide: set[int] = frozenset()) -> tuple[list[int], np.ndarray]:
    """Piece ids and their vectors (one row each), only for the given places, without the `hide` pieces."""
    if not place_keys:
        return [], np.zeros((0, 0), dtype=np.float32)
    marks = ",".join("?" * len(place_keys))
    rows = conn.execute(f"""SELECT v.piece_id, v.vector FROM piece_vectors v JOIN pieces p ON p.id = v.piece_id
                            WHERE v.model = ? AND p.place_key IN ({marks})""", (model, *sorted(place_keys))).fetchall()
    rows = [r for r in rows if r[0] not in hide]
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
