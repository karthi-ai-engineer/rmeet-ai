"""
Cutting messages and files into pieces (07-rag.md Part 5 + Decision 1): structure first, about 300-800 tokens, a
clear label on top, and on every piece where it is and who may see it (its place).

  thread  post + replies = 1 piece; a long thread: replies in groups, the post repeated on top
  chat    split into conversations by quiet gaps ([knowledge] chat_gap_min, default 45 minutes)
  file    the reader's sections (sheet rows, slide, page, heading); a long section split, its heading kept

Deleted messages are never in a piece; edited ones only with their newest text. Max's OWN messages (flagged by the
index, which knows Max's app ids) are never in a piece: his words are never a source for himself, or an old wrong
claim of his comes back as the evidence for the same answer. Other bots' and apps' posts (Workflows, Jira, ...) are
the team's knowledge and stay.
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

MAX_TOKENS = 800       # a piece above this is split
TARGET_TOKENS = 600    # size of the parts when splitting
MAX_OWN = "_max_own"   # set by the index on Max's own messages


def tokens(text: str) -> int:
    return max(1, len(text) // 4)  # about 4 characters per token (English)


def plain_text(body: dict | None) -> str:
    """A Graph message body (HTML) as plain text: mentions as @Name, line breaks kept."""
    content = (body or {}).get("content") or ""
    content = re.sub(r"<at[^>]*>(.*?)</at>", r"@\1", content, flags=re.S)
    content = re.sub(r"<br\s*/?>|</p>\s*<p>", "\n", content)
    return html.unescape(re.sub(r"<[^>]+>", "", content)).strip()


def _author(msg: dict) -> str:
    who = msg.get("from") or {}
    return (who.get("user") or who.get("application") or {}).get("displayName", "someone")


def _local(iso: str, tz: ZoneInfo) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(tz)


def quoted(attachment: dict) -> dict | None:
    """A quote-reply's reference to the quoted message ({messageId, messagePreview, messageSender}), or None.
    Graph sends its content as JSON text; the simulator as an object."""
    if attachment.get("contentType") != "messageReference":
        return None
    content = attachment.get("content") or {}
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except ValueError:
            content = {}
    return content if isinstance(content, dict) else {}


def _line(msg: dict, tz: ZoneInfo) -> str:
    t = _local(msg["createdDateTime"], tz)
    ref = next((r for r in map(quoted, msg.get("attachments") or []) if r is not None), None)
    preview = str((ref or {}).get("messagePreview") or "")[:80]
    prefix = f'(replying to "{preview}") ' if preview else ("(replying) " if ref is not None else "")
    edited = " (edited)" if msg.get("lastEditedDateTime") else ""
    return f"{_author(msg)} ({t:%Y-%m-%d %H:%M}){edited}: {prefix}{plain_text(msg.get('body'))}"


def _alive(msg: dict) -> bool:
    """A message that is still there and not Max's own (his words never count as evidence)."""
    return not msg.get("deletedDateTime") and not msg.get(MAX_OWN) and bool(plain_text(msg.get("body")))


def _groups(lines: list[tuple[str, dict]], budget: int) -> list[list[tuple[str, dict]]]:
    groups, cur, size = [], [], 0
    for line, msg in lines:
        if cur and size + tokens(line) > budget:
            groups.append(cur)
            cur, size = [], 0
        cur.append((line, msg))
        size += tokens(line)
    return groups + ([cur] if cur else [])


def thread_pieces(place: dict, root: dict, replies: list[dict], tz: ZoneInfo) -> list[dict]:
    """One channel thread (a post and its replies)."""
    alive = [r for r in sorted(replies, key=lambda m: m["createdDateTime"]) if _alive(r)]
    root_alive = _alive(root)
    if not root_alive and not alive:
        return []
    started = _local(root["createdDateTime"], tz)
    title = f"{place['name']}: thread started by {_author(root)} on {started:%Y-%m-%d}"
    gone = "is Max's own message (not a source)" if root.get(MAX_OWN) and not root.get("deletedDateTime") else "was deleted"
    head = _line(root, tz) if root_alive else f"(The first post of this thread {gone}.) ({started:%Y-%m-%d %H:%M})"
    reply_lines = [(_line(r, tz), r) for r in alive]
    all_msgs = ([root] if root_alive else []) + alive
    modified = max(m.get("lastModifiedDateTime") or m["createdDateTime"] for m in all_msgs)
    text = "\n".join([head] + [line for line, _ in reply_lines])
    if tokens(text) <= MAX_TOKENS:
        groups = [reply_lines]
    else:  # long thread: the post on top of every part, the replies in groups
        groups = _groups(reply_lines, max(TARGET_TOKENS - tokens(head), 100))
    out = []
    for n, group in enumerate(groups, start=1):
        part = f" (part {n} of {len(groups)})" if len(groups) > 1 else ""
        ids = [root["id"]] + [m["id"] for _, m in group]
        body = "\n".join([head] + [line for line, _ in group])
        out.append({"place_key": place["key"], "source": "thread", "title": title + part, "text": body,
                    "location": {"kind": "thread", "place": place["key"], "root": root["id"], "messages": ids},
                    "author": _author(root), "modified": modified, "tokens": tokens(body)})
    return out


def chat_pieces(place: dict, messages: list[dict], tz: ZoneInfo, gap_min: float) -> list[dict]:
    """A chat, split into conversations wherever it was quiet for `gap_min` minutes or more."""
    alive = sorted((m for m in messages if _alive(m) and m.get("createdDateTime")), key=lambda m: m["createdDateTime"])
    convs: list[list[dict]] = []
    for m in alive:
        if convs:
            last = _local(convs[-1][-1]["createdDateTime"], tz)
            if (_local(m["createdDateTime"], tz) - last).total_seconds() < gap_min * 60:
                convs[-1].append(m)
                continue
        convs.append([m])
    out = []
    for conv in convs:
        lines = [(_line(m, tz), m) for m in conv]
        for group in _groups(lines, TARGET_TOKENS) if tokens("\n".join(x for x, _ in lines)) > MAX_TOKENS else [lines]:
            first, last = _local(group[0][1]["createdDateTime"], tz), _local(group[-1][1]["createdDateTime"], tz)
            body = "\n".join(x for x, _ in group)
            who = sorted({_author(m) for _, m in group})
            out.append({"place_key": place["key"], "source": "chat",
                        "title": f"{place['name']}: chat on {first:%Y-%m-%d %H:%M}-{last:%H:%M}",
                        "text": body, "author": ", ".join(who), "tokens": tokens(body),
                        "modified": max(m.get("lastModifiedDateTime") or m["createdDateTime"] for _, m in group),
                        "location": {"kind": "chat", "place": place["key"], "messages": [m["id"] for _, m in group]}})
    return out


def _split_long(text: str, budget: int) -> list[str]:
    """A long text in parts at paragraph (then line) borders."""
    if tokens(text) <= MAX_TOKENS:
        return [text]
    units = [u for u in re.split(r"\n\s*\n", text) if u.strip()]
    if len(units) == 1:
        units = text.splitlines()
    parts, cur = [], ""
    for u in units:
        if cur and tokens(cur) + tokens(u) > budget:
            parts.append(cur)
            cur = ""
        cur = f"{cur}\n\n{u}" if cur else u
    return parts + ([cur] if cur else [])


def file_pieces(place: dict, f: dict, sections: list[dict]) -> list[dict]:
    """A file version's sections (from the reader) as pieces."""
    out = []
    for s in sections:
        head_line = s["title"].split(" > ")[0]
        parts = _split_long(s["text"], TARGET_TOKENS)
        for n, part in enumerate(parts, start=1):
            if n > 1 and not part.startswith(head_line):
                part = f"{head_line} (continued)\n{part}"  # the heading stays with every part
            label = f"{f['name']} > {s['title']}" + (f" (part {n} of {len(parts)})" if len(parts) > 1 else "")
            out.append({"place_key": place["key"], "source": "file", "title": label, "text": part,
                        "location": {"kind": "file", "place": place["key"], "item_id": f["item_id"],
                                     "version": f["version"], "name": f["name"], **s["where"]},
                        "author": f["by_name"], "modified": f["modified"], "tokens": tokens(part)})
    return out
