"""
The simulated Teams data: people, departments (teams), channels, chats, messages. One SQLite file
(data/teams_sim.db). Plain SQL, no ORM. This plays the part of Microsoft's cloud: Max never reads it directly,
only through the fake Bot Framework service (bot_connector.py), the same way it would talk to real Teams.

  conn = connect(path)                         opens; creates and fills with the start set if new
  post(conn, author, kind, where, text, ...)   kind "channel" or "chat"; thread_id = reply in a channel thread
  channel_threads(conn, channel) / chat_messages(conn, chat)
  teams_for(conn, person) / chats_for(conn, person) / can_see(conn, person, kind, where)
  edit / delete / reset
  vote(conn, person, message, reaction, text) / my_votes(conn, person)   👍/👎 on a bot answer (Teams feedback loop)

Message ids are numbers that grow, like Teams ids (milliseconds since 1970).
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 6  # simulator data can always be rebuilt: a new version simply starts from the start set

SCHEMA = [
    """CREATE TABLE people (id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL, is_bot INTEGER NOT NULL DEFAULT 0,
        playable INTEGER NOT NULL DEFAULT 0, pos INTEGER NOT NULL DEFAULT 0,
        dept TEXT NOT NULL DEFAULT '')""",  # dept = the department (Graph's user.department)  # playable = Karthi can play them
    "CREATE TABLE teams (id TEXT PRIMARY KEY, name TEXT NOT NULL, pos INTEGER NOT NULL)",
    # owner = the team's owner role in Teams (may manage it; may also stop Max's work for others)
    """CREATE TABLE team_members (team_id TEXT NOT NULL, person_id TEXT NOT NULL, owner INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (team_id, person_id))""",
    """CREATE TABLE channels (id TEXT PRIMARY KEY, team_id TEXT NOT NULL, name TEXT NOT NULL,
        private INTEGER NOT NULL DEFAULT 0, pos INTEGER NOT NULL)""",
    "CREATE TABLE channel_members (channel_id TEXT NOT NULL, person_id TEXT NOT NULL, PRIMARY KEY (channel_id, person_id))",
    "CREATE TABLE chats (id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT)",  # kind: max, group, oneToOne
    "CREATE TABLE chat_members (chat_id TEXT NOT NULL, person_id TEXT NOT NULL, PRIMARY KEY (chat_id, person_id))",
    """CREATE TABLE messages (
        id          TEXT PRIMARY KEY,           -- Teams-like: milliseconds, always growing
        where_kind  TEXT NOT NULL,              -- channel | chat
        where_id    TEXT NOT NULL,
        thread_id   TEXT,                       -- channel replies: the root post's id
        author      TEXT NOT NULL,
        text        TEXT NOT NULL,
        mentions    TEXT NOT NULL DEFAULT '[]', -- person ids
        attachments TEXT NOT NULL DEFAULT '[]', -- cards etc., exactly as sent
        quote       TEXT,                       -- {"id", "author", "text"} of a quoted message
        created_at  TEXT NOT NULL,              -- UTC, ISO 8601
        edited_at   TEXT,
        deleted     INTEGER NOT NULL DEFAULT 0,
        ai_label    INTEGER NOT NULL DEFAULT 0, -- the bot marked it "AI generated" (Teams shows the label)
        feedback    INTEGER NOT NULL DEFAULT 0, -- the bot asked for 👍/👎: 1 Teams' form, 2 its own form
        citations   TEXT NOT NULL DEFAULT '[]', -- the bot's citations: [{n, title, abstract, url, keywords}]
        pending     INTEGER NOT NULL DEFAULT 0  -- a bot answer still streaming: not shown in lists until final
    )""",
    "CREATE INDEX messages_by_place ON messages (where_kind, where_id, created_at)",
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",  # e.g. which world version is loaded
    "CREATE TABLE files (id TEXT PRIMARY KEY, place TEXT NOT NULL, name TEXT NOT NULL)",  # a channel's Files tab
    """CREATE TABLE file_versions (file_id TEXT NOT NULL, v INTEGER NOT NULL, path TEXT NOT NULL, by TEXT NOT NULL,
        at TEXT NOT NULL, size INTEGER NOT NULL, PRIMARY KEY (file_id, v))""",
    # what each person last sent through Teams' 👍/👎 on a bot answer (Teams shows their choice again)
    """CREATE TABLE feedback_votes (message_id TEXT NOT NULL, person_id TEXT NOT NULL, reaction TEXT NOT NULL,
        text TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (message_id, person_id))""",
]
TABLES = ["people", "teams", "team_members", "channels", "channel_members", "chats", "chat_members", "messages",
          "files", "file_versions", "feedback_votes", "meta"]


class NotAllowed(Exception):
    """The person can't do this (can't see the place, empty message, bad thread)."""


class NotFound(Exception):
    pass


# ---------------------------------------------------------------- open, create, reset

def connect(path: str | Path) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)  # autocommit; we use explicit BEGIN
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION or _world_changed(conn):
        _rebuild(conn)
    return conn


def _world_changed(conn) -> bool:
    """The world (fact sheet, messages, its code) changed since this database was filled: start from the new one."""
    from teams_sim.cloud import world

    row = conn.execute("SELECT value FROM meta WHERE key = 'world_version'").fetchone()
    return row is None or row[0] != world.version()


def set_meta(conn, key: str, value: str) -> None:
    conn.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))


def _rebuild(conn: sqlite3.Connection) -> None:
    conn.execute("BEGIN IMMEDIATE")
    try:
        for t in TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {t}")
        for statement in SCHEMA:
            conn.execute(statement)
        _fill(conn)
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def drop_unfinished(conn: sqlite3.Connection) -> int:
    """Answers that were still streaming when the program stopped never finish: remove them (done at start)."""
    return conn.execute("DELETE FROM messages WHERE pending = 1").rowcount


def reset(conn: sqlite3.Connection) -> None:
    """Back to the start set (the simulator's Reset button)."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        for t in TABLES:
            conn.execute(f"DELETE FROM {t}")
        _fill(conn)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def _fill(conn: sqlite3.Connection) -> None:
    """The start state: Thirdwave's world (world/), with dates sliding so its history ends today."""
    from teams_sim.cloud import world  # the loader uses this module's functions below

    world.fill(conn)


# ---------------------------------------------------------------- filling (used by the world loader, inside a transaction)

def add_person(conn, pid: str, name: str, role: str, *, playable: bool, is_bot: bool = False, pos: int = 0,
               dept: str = "") -> None:
    conn.execute("INSERT INTO people (id, name, role, is_bot, playable, pos, dept) VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (pid, name, role, int(is_bot), int(playable), pos, dept))


def everyone(conn) -> list[dict]:
    """Every person in the company directory (not the bot)."""
    return [dict(r) for r in conn.execute("SELECT * FROM people WHERE is_bot = 0 ORDER BY pos")]


def add_team(conn, tid: str, name: str, pos: int, members: list[str], owners: list[str] = ()) -> None:
    conn.execute("INSERT INTO teams VALUES (?, ?, ?)", (tid, name, pos))
    for p in members:
        conn.execute("INSERT INTO team_members VALUES (?, ?, ?)", (tid, p, int(p in owners)))


def add_channel(conn, cid: str, tid: str, name: str, pos: int, private_for: list[str] | None) -> None:
    conn.execute("INSERT INTO channels VALUES (?, ?, ?, ?, ?)", (cid, tid, name, int(bool(private_for)), pos))
    for p in private_for or []:
        conn.execute("INSERT INTO channel_members VALUES (?, ?)", (cid, p))


def add_history(conn, *, kind: str, where: str, author: str, text: str, created_at: str, thread_id: str | None,
                edited_at: str | None = None, deleted: bool = False) -> str:
    """A past message with its own time (the world's history). Returns its Teams-like id."""
    mid = _ms(created_at)
    while conn.execute("SELECT 1 FROM messages WHERE id = ?", (str(mid),)).fetchone():
        mid += 1
    conn.execute(
        """INSERT INTO messages (id, where_kind, where_id, thread_id, author, text, created_at, edited_at, deleted)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (str(mid), kind, where, thread_id, author, text, created_at, edited_at, int(deleted)))
    return str(mid)


def add_file_version(conn, fid: str, place: str, name: str, v: int, path: str, by: str, at: str, size: int) -> None:
    conn.execute("INSERT OR IGNORE INTO files VALUES (?, ?, ?)", (fid, place, name))
    conn.execute("INSERT INTO file_versions VALUES (?, ?, ?, ?, ?, ?)", (fid, v, path, by, at, size))


def add_chat(conn, cid, kind, title, members):
    conn.execute("INSERT INTO chats VALUES (?, ?, ?)", (cid, kind, title))
    for p in members:
        conn.execute("INSERT INTO chat_members VALUES (?, ?)", (cid, p))


# ---------------------------------------------------------------- people and places

def people(conn) -> list[dict]:
    """The people you can play (Prince, Praga, Rachitaa, Karthi), in the team's order."""
    return [dict(r) for r in conn.execute("SELECT * FROM people WHERE playable = 1 ORDER BY pos")]


def directory(conn) -> dict[str, str]:
    """Everyone's display name (playable, background, Max)."""
    return {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM people")}


def person(conn, pid: str) -> dict:
    row = conn.execute("SELECT * FROM people WHERE id = ?", (pid,)).fetchone()
    if not row:
        raise NotFound(f"no person {pid!r}")
    return dict(row)


def teams_for(conn, pid: str) -> list[dict]:
    """The departments this person is in, each with the channels they can see."""
    out = []
    for t in conn.execute(
        "SELECT t.* FROM teams t JOIN team_members m ON m.team_id = t.id WHERE m.person_id = ? ORDER BY t.pos", (pid,)
    ):
        chans = [
            dict(c) for c in conn.execute("SELECT * FROM channels WHERE team_id = ? ORDER BY pos", (t["id"],))
            if _channel_visible(conn, pid, c)
        ]
        rows = conn.execute("SELECT person_id, owner FROM team_members WHERE team_id = ?", (t["id"],)).fetchall()
        out.append({**dict(t), "channels": chans, "members": [r[0] for r in rows],
                    "owners": [r[0] for r in rows if r[1]]})
    return out


def team(conn, tid: str) -> dict:
    row = conn.execute("SELECT * FROM teams WHERE id = ?", (tid,)).fetchone()
    if not row:
        raise NotFound(f"no team {tid!r}")
    return dict(row)


def general_channel(conn, tid: str) -> str:
    """A team's first channel (General): where Teams says who joined or left the team."""
    row = conn.execute("SELECT id FROM channels WHERE team_id = ? ORDER BY pos LIMIT 1", (tid,)).fetchone()
    if not row:
        raise NotFound(f"team {tid!r} has no channels")
    return row[0]


def set_team_member(conn, tid: str, pid: str, member: bool) -> bool:
    """Someone leaves or joins a department (a team owner's change in Teams). Returns whether anything changed.
    The Reset button brings the world's members back."""
    team(conn, tid)
    if person(conn, pid)["is_bot"]:
        raise NotAllowed("Max is installed once by IT, not added or removed here")
    if member:
        cur = conn.execute("INSERT OR IGNORE INTO team_members VALUES (?, ?, 0)", (tid, pid))
    else:
        cur = conn.execute("DELETE FROM team_members WHERE team_id = ? AND person_id = ?", (tid, pid))
        conn.execute("DELETE FROM channel_members WHERE person_id = ? AND channel_id IN "
                     "(SELECT id FROM channels WHERE team_id = ?)", (pid, tid))
    return cur.rowcount > 0


def channel(conn, cid: str) -> dict:
    row = conn.execute("SELECT * FROM channels WHERE id = ?", (cid,)).fetchone()
    if not row:
        raise NotFound(f"no channel {cid!r}")
    return dict(row)


def chat(conn, cid: str) -> dict:
    row = conn.execute("SELECT * FROM chats WHERE id = ?", (cid,)).fetchone()
    if not row:
        raise NotFound(f"no chat {cid!r}")
    members = [r[0] for r in conn.execute("SELECT person_id FROM chat_members WHERE chat_id = ?", (cid,))]
    return {**dict(row), "members": members}


def chats_for(conn, pid: str) -> list[dict]:
    ids = [r[0] for r in conn.execute("SELECT chat_id FROM chat_members WHERE person_id = ?", (pid,))]
    return [chat(conn, c) for c in ids]


# ---------------------------------------------------------------- files (a channel's Files tab)

def channel_files(conn, cid: str) -> list[dict]:
    """Files in a channel, newest change first; each with its current version and all versions."""
    out = []
    for f in conn.execute("SELECT * FROM files WHERE place = ?", (cid,)):
        versions = [dict(v) for v in conn.execute(
            "SELECT v, by, at, size FROM file_versions WHERE file_id = ? ORDER BY v", (f["id"],))]
        cur = versions[-1]
        out.append({"id": f["id"], "name": f["name"], "place": cid, "version": cur["v"], "by": cur["by"],
                    "at": cur["at"], "size": cur["size"], "versions": versions})
    return sorted(out, key=lambda f: f["at"], reverse=True)


def file_version(conn, fid: str, v: int | None = None) -> dict:
    if v is None:
        row = conn.execute("SELECT * FROM file_versions WHERE file_id = ? ORDER BY v DESC LIMIT 1", (fid,)).fetchone()
    else:
        row = conn.execute("SELECT * FROM file_versions WHERE file_id = ? AND v = ?", (fid, v)).fetchone()
    if not row:
        raise NotFound(f"no file {fid!r} version {v}")
    if not Path(row["path"]).exists():
        raise NotFound(f"the content of {fid!r} is gone (its made files were removed): press Reset world")
    name = conn.execute("SELECT name FROM files WHERE id = ?", (fid,)).fetchone()["name"]
    return {**dict(row), "name": name, "path": Path(row["path"])}


def all_files(conn) -> list[dict]:
    """Every file (id, place = its channel, name), for turning links back into files."""
    return [dict(r) for r in conn.execute("SELECT id, place, name FROM files ORDER BY id")]


def file_exists(conn, fid: str) -> bool:
    return conn.execute("SELECT 1 FROM files WHERE id = ?", (fid,)).fetchone() is not None


def can_see_file(conn, pid: str, fid: str) -> bool:
    row = conn.execute("SELECT place FROM files WHERE id = ?", (fid,)).fetchone()
    return bool(row) and can_see(conn, pid, "channel", row["place"])


def owners_of(conn, kind: str, where: str) -> list[str]:
    """The team owners of a channel's team (chats have none)."""
    if kind != "channel":
        return []
    tid = channel(conn, where)["team_id"]
    return [r[0] for r in conn.execute("SELECT person_id FROM team_members WHERE team_id = ? AND owner = 1", (tid,))]


def max_chat_for(conn, pid: str) -> dict:
    return chat(conn, f"max-{pid}")


def members_of(conn, kind: str, where: str) -> list[str]:
    """Everyone who can see this place (bot included)."""
    if kind == "chat":
        return chat(conn, where)["members"]
    c = channel(conn, where)
    team = [r[0] for r in conn.execute("SELECT person_id FROM team_members WHERE team_id = ?", (c["team_id"],))]
    return [p for p in team if _channel_visible(conn, p, c)]


def _channel_visible(conn, pid: str, c) -> bool:
    if not conn.execute("SELECT 1 FROM team_members WHERE team_id = ? AND person_id = ?", (c["team_id"], pid)).fetchone():
        return False
    if not c["private"]:
        return True
    return bool(conn.execute("SELECT 1 FROM channel_members WHERE channel_id = ? AND person_id = ?", (c["id"], pid)).fetchone())


def find_mentions(conn, text: str, kind: str, where: str) -> list[str]:
    """People (and Max) tagged as @Name in the text, if they are in this place."""
    found = []
    for pid in members_of(conn, kind, where):
        name = person(conn, pid)["name"]
        if re.search(rf"(?<!\w)@{re.escape(name)}(?!\w)", text, flags=re.IGNORECASE):
            found.append(pid)
    return found


def can_see(conn, pid: str, kind: str, where: str) -> bool:
    try:
        if kind == "channel":
            return _channel_visible(conn, pid, channel(conn, where))
        if kind == "chat":
            return pid in chat(conn, where)["members"]
    except NotFound:
        return False
    return False


# ---------------------------------------------------------------- messages

def post(conn, author: str, kind: str, where: str, text: str, *, thread_id: str | None = None,
         quote_id: str | None = None, mentions: list[str] | None = None, attachments: list[dict] | None = None,
         ai_label: bool = False, feedback: int = 0, citations: list[dict] | None = None,
         pending: bool = False) -> dict:
    """A new message. In a channel: a new post, or a reply when thread_id is the root post's id.
    pending=True: a bot answer that is still streaming (finish() makes it visible)."""
    if not can_see(conn, author, kind, where):
        raise NotAllowed(f"{author} can't post in {kind} {where}")
    if not pending and not text.strip() and not attachments:
        raise NotAllowed("empty message")
    if thread_id is not None:
        root = _row(conn, thread_id)
        if kind != "channel" or root["where_kind"] != "channel" or root["where_id"] != where or root["thread_id"]                 or root["deleted"]:
            raise NotAllowed("replies go to a root post (not deleted) in the same channel")
    quote = _quote(conn, quote_id, kind, where)
    conn.execute("BEGIN IMMEDIATE")
    try:
        mid = str(max(int(time.time() * 1000), _last_id(conn) + 1))
        conn.execute(
            """INSERT INTO messages (id, where_kind, where_id, thread_id, author, text, mentions, attachments, quote,
                                     created_at, ai_label, feedback, citations, pending)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (mid, kind, where, thread_id, author, text, json.dumps(mentions or []), json.dumps(attachments or []),
             json.dumps(quote) if quote else None, _now(), int(ai_label), int(feedback),
             json.dumps(citations or [], ensure_ascii=False), int(pending)),
        )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return get_message(conn, mid)


def _quote(conn, quote_id: str | None, kind: str, where: str) -> dict | None:
    if quote_id is None:
        return None
    q = _row(conn, quote_id)
    if (q["where_kind"], q["where_id"]) != (kind, where) or q["deleted"] or q["pending"]:
        raise NotAllowed("can only quote a (not deleted) message from the same place")
    return {"id": q["id"], "author": q["author"], "text": q["text"]}


def finish(conn, mid: str, text: str, *, attachments: list[dict] | None = None, quote_id: str | None = None,
           mentions: list[str] | None = None, ai_label: bool = False, feedback: int = 0,
           citations: list[dict] | None = None) -> dict:
    """The final version of a streamed answer: now it is a normal message (its time = when it was finished)."""
    row = _row(conn, mid)
    if not row["pending"]:
        raise NotAllowed("this message is not streaming")
    if not text.strip() and not attachments:
        raise NotAllowed("empty message")
    quote = _quote(conn, quote_id, row["where_kind"], row["where_id"])
    conn.execute(
        """UPDATE messages SET text = ?, attachments = ?, quote = ?, mentions = ?, ai_label = ?, feedback = ?,
                               citations = ?, pending = 0, created_at = ? WHERE id = ?""",
        (text, json.dumps(attachments or []), json.dumps(quote) if quote else None, json.dumps(mentions or []),
         int(ai_label), int(feedback), json.dumps(citations or [], ensure_ascii=False), _now(), mid))
    return get_message(conn, mid)


def edit(conn, mid: str, text: str, attachments: list[dict] | None = None,
         citations: list[dict] | None = None, *, ai_label: bool | None = None, feedback: int | None = None) -> dict:
    """attachments / citations / ai_label / feedback None = keep them; a value = the new one (an edit replaces the
    activity: a Working card that becomes the answer gets the answer's 👍/👎 and AI label, found 1 Dec 2026)."""
    row = _row(conn, mid)
    if row["deleted"]:
        raise NotFound(f"message {mid} was deleted")
    if not text.strip() and not attachments:
        raise NotAllowed("empty message")
    conn.execute("UPDATE messages SET text = ?, edited_at = ? WHERE id = ?", (text, _now(), mid))
    if attachments is not None:
        conn.execute("UPDATE messages SET attachments = ? WHERE id = ?", (json.dumps(attachments), mid))
    if citations is not None:
        conn.execute("UPDATE messages SET citations = ? WHERE id = ?", (json.dumps(citations, ensure_ascii=False), mid))
    if ai_label is not None:
        conn.execute("UPDATE messages SET ai_label = ? WHERE id = ?", (int(ai_label), mid))
    if feedback is not None:
        conn.execute("UPDATE messages SET feedback = ? WHERE id = ?", (int(feedback), mid))
    return get_message(conn, mid)


def delete(conn, mid: str) -> dict:
    _row(conn, mid)
    conn.execute("UPDATE messages SET deleted = 1, edited_at = ? WHERE id = ?", (_now(), mid))
    return get_message(conn, mid)


# ---------------------------------------------------------------- 👍/👎 (Teams feedback loop)

REACTIONS = ("like", "dislike")


def vote(conn, pid: str, mid: str, reaction: str, text: str) -> dict:
    """Remember what this person sent on this answer (a new vote replaces the old one, like pressing again)."""
    if reaction not in REACTIONS:
        raise NotAllowed(f"reaction must be one of {REACTIONS}")
    conn.execute("INSERT OR REPLACE INTO feedback_votes VALUES (?, ?, ?, ?, ?)", (mid, pid, reaction, text, _now()))
    return {"message_id": mid, "reaction": reaction}


def my_votes(conn, pid: str) -> dict[str, str]:
    """{message id: "like" | "dislike"} for this person."""
    return {r[0]: r[1] for r in conn.execute("SELECT message_id, reaction FROM feedback_votes WHERE person_id = ?", (pid,))}


def get_message(conn, mid: str) -> dict:
    return _to_dict(_row(conn, mid))


def channel_threads(conn, cid: str) -> list[dict]:
    """Root posts (oldest first), each with its replies (oldest first). Deleted messages are left out."""
    rows = [_to_dict(r) for r in conn.execute(
        "SELECT * FROM messages WHERE where_kind = 'channel' AND where_id = ? AND deleted = 0 AND pending = 0 "
        "ORDER BY created_at, id", (cid,))]
    roots = [{**m, "replies": []} for m in rows if not m["thread_id"]]
    by_id = {m["id"]: m for m in roots}
    for m in rows:
        if m["thread_id"] in by_id:
            by_id[m["thread_id"]]["replies"].append(m)
    return roots


def history(conn, kind: str, where: str, *, thread_id: str | None = None, roots_only: bool = False,
            mid: str | None = None) -> list[dict]:
    """Every message of a place as Microsoft keeps it (oldest first): deleted ones included and marked,
    answers still streaming left out. This is what Graph shows an app. thread_id: only that thread's replies;
    roots_only: only thread starts; mid: only that message (filtered in SQL: reading a whole channel for each thread
    made Max's catch-up take ~15 s, Step 8)."""
    sql, args = "SELECT * FROM messages WHERE where_kind = ? AND where_id = ? AND pending = 0", [kind, where]
    if thread_id is not None:
        sql, args = sql + " AND thread_id = ?", args + [thread_id]
    if roots_only:
        sql += " AND (thread_id IS NULL OR thread_id = '')"
    if mid is not None:
        sql, args = sql + " AND id = ?", args + [mid]
    return [_to_dict(r) for r in conn.execute(sql + " ORDER BY created_at, id", args)]


def chat_messages(conn, cid: str) -> list[dict]:
    return [_to_dict(r) for r in conn.execute(
        "SELECT * FROM messages WHERE where_kind = 'chat' AND where_id = ? AND deleted = 0 AND pending = 0 "
        "ORDER BY created_at, id", (cid,))]


def _row(conn, mid: str):
    row = conn.execute("SELECT * FROM messages WHERE id = ?", (mid,)).fetchone()
    if not row:
        raise NotFound(f"no message {mid!r}")
    return row


def _to_dict(row) -> dict:
    d = dict(row)
    d["mentions"] = json.loads(d["mentions"])
    d["attachments"] = json.loads(d["attachments"])
    d["quote"] = json.loads(d["quote"]) if d["quote"] else None
    d["citations"] = json.loads(d["citations"])
    return d


def _last_id(conn) -> int:
    return conn.execute("SELECT COALESCE(MAX(CAST(id AS INTEGER)), 0) FROM messages").fetchone()[0]


def _now() -> str:
    """The simulated time (time travel included: teams_sim/cloud/clock.py)."""
    from teams_sim.cloud import clock
    return _iso(int(clock.now().timestamp() * 1000))


def _iso(ms: int) -> str:
    """One time format everywhere (sorts correctly as text): 2026-11-27T05:32:00.000Z"""
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _ms(iso: str) -> int:
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)
