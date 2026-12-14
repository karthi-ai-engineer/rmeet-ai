"""
The decisions log (Step 8; A-3): filled only when someone asks Max or tells Max a decision. Code, not the AI, says
who decided and when (from the real message), and a decision keeps the privacy of the place it was said in.

  msg = said_in(conn, place_key, quote, incoming)   # the human message with these words, or None
  close_summary_line(conn, old)                     # a reversal also closes the old line in that thread's summary
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from max.knowledge.pieces import plain_text
from max.memory.threads import thread_key
from max.store import knowledge as kn
from max.store import memory as mem


def norm(text: str) -> str:
    return " ".join(re.sub(r"[\"'“”‘’`]", "", (text or "").lower()).split())


def _author(m: dict) -> dict | None:
    """A person's message (never a bot's, never Max's own)."""
    who = m.get("from") or {}
    return who.get("user") if who.get("user") and not who.get("application") else None


MIN_QUOTE_WORDS = 3          # "okay" or "yes" would match some message anywhere: a quote is a few words at least


def said_in(conn, place_key: str | None, quote: str, incoming=None, only: set[str] | None = None) -> dict | None:
    """The newest human message in this place that holds `quote` (whitespace, case and quote marks ignored):
    {id, root, by, by_name, at, text}. Max's copy of the place first (the real author and time); the new message
    itself last (Max may not have read it back yet). only: just these message ids."""
    q = norm(quote)
    if len(q.split()) < MIN_QUOTE_WORDS:
        return None
    for m in reversed(kn.messages_in(conn, place_key) if place_key else []):
        user = _author(m)
        if only is not None and m["id"] not in only:
            continue
        if user and q in norm(plain_text(m.get("body"))):
            return {"id": m["id"], "root": m.get("replyToId") or (m["id"] if place_key.startswith("channel:") else None),
                    "by": user.get("id", ""), "by_name": user.get("displayName", ""), "at": m["createdDateTime"],
                    "text": plain_text(m.get("body"))}
    if only is None and incoming is not None and q in norm(incoming.text) and incoming.asker_id:
        return {"id": incoming.id, "root": incoming.thread_root if incoming.conversation_type == "channel" else None,
                "by": incoming.asker_id, "by_name": incoming.asker_name,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "text": incoming.text}
    return None


def close_summary_line(conn, old: dict, *, state: str = "closed") -> int:
    """A logged reversal: the replaced decision's line in that thread's summary is closed (fixes summaries that
    kept an old decision). state="open": the line comes back (its decision is active again after a removal).
    Returns how many lines changed."""
    key = thread_key(old["place_key"], old["thread_root"] if old["place_key"].startswith("channel:") else None)
    t = mem.thread(conn, key)
    if t is None:
        return 0
    n, items = 0, []
    for i in t["items"]:
        if i.get("section") == "decisions" and (i.get("state") == "closed") == (state == "open") and \
                (old["message_id"] in (i.get("sources") or []) or norm(old["what"]) in norm(i.get("text", ""))):
            i = {**i, "state": state}
            n += 1
        items.append(i)
    if n:
        mem.save(conn, key, items=items, seen=t["seen"], updates=t["updates"])
    return n


class AlreadyRemoved(Exception):
    pass


def remove(conn, decision_id: int, *, by: str, by_name: str, why: str) -> dict | None:
    """Step 10: a wrong decision leaves the log (kept for audit with who, when and why: asked | message deleted |
    forgotten). In a chain A -> B -> C, removing B links C to A. Removing the active one brings back the one it
    replaced (only if that one was replaced by exactly this one). Its summary line closes; the restored one's line
    opens again. Returns the restored decision or None. Raises AlreadyRemoved for the second of two clicks."""
    from max.store import plans as ps
    d = ps.decision(conn, decision_id)
    if d is None or d["state"] == "removed" or not ps.mark_removed(conn, decision_id, by=by, by_name=by_name, why=why):
        raise AlreadyRemoved(decision_id)
    older = ps.decision(conn, d["replaces"]) if d["replaces"] else None
    restored = None
    if d["state"] == "replaced" and d["replaced_by"]:
        ps.relink(conn, older=older["id"] if older and older["state"] != "removed" else None, newer=d["replaced_by"])
    else:
        close_summary_line(conn, d)
        if older is not None and older["state"] == "replaced" and older["replaced_by"] == d["id"]:
            ps.make_active(conn, older["id"])
            close_summary_line(conn, older, state="open")
            restored = ps.decision(conn, older["id"])
    return restored


def remove_with_message(conn, place_key: str, message_id: str, why: str = "message deleted", *,
                        by: str = "", by_name: str = "Teams") -> list[int]:
    """The message a decision was said in was really deleted in Teams (or forgotten): its decisions are removed.
    Returns their ids. Never for a message that only vanished from Max's window."""
    from max.store import plans as ps
    gone = []
    for d in ps.of_message(conn, place_key, message_id):
        try:
            remove(conn, d["id"], by=by, by_name=by_name, why=why)
            gone.append(d["id"])
        except AlreadyRemoved:
            pass
    return gone
