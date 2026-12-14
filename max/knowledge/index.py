"""
Building Max's knowledge from what he has read (the raw layer + kept files): pieces, keyword index, meaning vectors.

  report = await refresh(conn, llm=llm, see=see, tz=ZoneInfo("Asia/Tokyo"), gap_min=45)

Only what changed is redone: an item whose pieces come out the same keeps them (and their vectors); a file version
is read once (OCR and AI vision are paid once, kept in `extractions`). Items that are gone (deleted thread, file no
longer current) lose their pieces at once. Safe to run any number of times.
"""

from __future__ import annotations

import logging
import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from max.knowledge.extract import extract
from max.knowledge.pieces import MAX_OWN, chat_pieces, file_pieces, quoted, thread_pieces
from max.store import knowledge as kn
from max.store import latest_all
from max.store import memory as mem
from max.store import runs as rs

log = logging.getLogger("max.knowledge")

EMBED_BATCH = 32
EMBED_CHARS = 6000          # the start of a piece is enough to find it by meaning
SUMMARY_CHARS = 8000        # how much of a file the summary sees
SUMMARY_PROMPT = ("Summarise the file '{name}' in 2-3 sentences for a search index: what kind of document it is "
                  "and what it covers (people, products, customers, suppliers, topics). Use only what is in the text; "
                  "don't repeat numbers.\n\n{text}")


def _hide_quotes(msgs: list[dict]) -> None:
    """A quote-reply carries a preview of the message it quotes. The preview goes when that message is Max's own,
    deleted or forgotten (or an app's message Max doesn't have): it would bring those words back into search."""
    by_id = {m.get("id"): m for m in msgs}
    for m in msgs:
        atts = m.get("attachments") or []
        if not any(a.get("contentType") == "messageReference" for a in atts):
            continue
        kept = []
        for a in atts:
            ref = quoted(a)
            if ref is not None:
                target = by_id.get(str(ref.get("messageId") or a.get("id") or ""))
                sender = ref.get("messageSender") or {}
                unknown_app = target is None and not sender.get("user")
                if unknown_app or (target is not None and (target.get("deletedDateTime") or target.get(MAX_OWN))):
                    a = {**a, "content": {**ref, "messagePreview": ""}}
            kept.append(a)
        m["attachments"] = kept


def _same(conn, item_key: str, pieces: list[dict]) -> bool:
    old = conn.execute("SELECT title, text, place_key FROM pieces WHERE item_key = ? ORDER BY id", (item_key,)).fetchall()
    return [(r["title"], r["text"], r["place_key"]) for r in old] == [(p["title"], p["text"], p["place_key"]) for p in pieces]


def _put(conn, item_key: str, pieces: list[dict], report: dict) -> None:
    if _same(conn, item_key, pieces):
        report["unchanged"] += 1
        return
    kn.replace_pieces(conn, item_key, pieces)
    report["changed"] += 1


def _older_than_file(extraction: dict, path: str) -> bool:
    """A reading made before the file on disk last changed is stale (a re-downloaded file would keep its old
    reading, and Max would answer with last week's dates)."""
    try:
        made = datetime.fromisoformat(extraction["made_at"]).timestamp()
        return os.path.getmtime(path) > made + 1
    except (OSError, ValueError, KeyError, TypeError):
        return False


async def _sections(conn, f: dict, llm, see, file_limits: dict) -> list[dict]:
    """A file version's sections: from the cache, else read now (and summarised once, if an AI model is there).
    A reading that can pass later ('retry': AI vision failed, models missing) is done again next time."""
    cached = kn.get_extraction(conn, f["item_id"], f["version"])
    if cached is not None and cached["quality"] != "retry" and not _older_than_file(cached, f["path"]):
        return cached["sections"]
    sections, info = await extract(Path(f["path"]), f["name"], see, **file_limits)
    if sections and llm is not None:
        try:
            text = "\n\n".join(s["text"] for s in sections)[:SUMMARY_CHARS]
            reply = await llm.ask(SUMMARY_PROMPT.format(name=f["name"], text=text), kind="summary", max_output_tokens=200)
            sections = [{"title": "summary", "where": {"summary": True},
                         "text": f"Summary of {f['name']}: {reply.text.strip()}"}] + sections
        except Exception as e:  # no summary is fine; the sections are what matter
            log.warning("no summary for %s: %s", f["name"], e)
    kn.put_extraction(conn, item_id=f["item_id"], version=f["version"], method=info["method"], quality=info["quality"],
                      note=info["note"], sections=sections)
    return sections


async def version_sections(conn, f: dict, file_limits: dict) -> list[dict]:
    """An older version's sections, read on request (Knowledge.file_version): cached like the current ones, without
    AI (no summary, no vision). A file missing on disk gives none."""
    if not Path(f["path"]).exists():
        return []
    return await _sections(conn, f, None, None, file_limits)


async def refresh(conn, *, llm=None, see=None, embed=None, tz: ZoneInfo, gap_min: float,
                  only: set[str] | None = None, file_limits: dict | None = None) -> dict:
    """llm: writes the file summaries (None = no summaries). see: reads pictures. embed: makes meaning vectors.
    only: rebuild just these items (thread:/chat: keys from change notes); None = everything."""
    report = {"changed": 0, "unchanged": 0, "removed": 0, "embedded": 0}
    places = {p["key"]: p for p in kn.places(conn)}
    wanted: set[str] = set()

    # ---- messages: threads in channels, conversations in chats
    by_place: dict[str, list[dict]] = defaultdict(list)
    forgotten = mem.forgotten_messages(conn)
    apps, posted = kn.own_apps(conn), rs.max_posted(conn)
    for row in latest_all(conn, "message"):
        payload = row["payload"]
        key = row["item_id"].rsplit("#", 1)[0]
        if row["item_id"] in forgotten or row["deleted"]:
            # never in search (again). A forgotten FIRST post stays as a deleted-shaped stub, so its thread is
            # rebuilt without it at once (the replies stay findable)
            payload = {**payload, "deletedDateTime": payload.get("deletedDateTime") or "forgotten",
                       "body": {"contentType": "html", "content": ""}}
        elif kn.is_max(payload, key, apps, posted):
            payload = {**payload, MAX_OWN: True}    # Max's own words are never a source for himself
        by_place[key].append(payload)
    for msgs in by_place.values():
        _hide_quotes(msgs)
    only_places = None if only is None else {k.split(":", 1)[1].split("#")[0] for k in only}
    for key, msgs in by_place.items():
        place = places.get(key)
        if place is None or (only_places is not None and key not in only_places):
            continue
        if place["kind"] == "chat":
            wanted.add(f"chat:{key}")
            _put(conn, f"chat:{key}", chat_pieces(place, msgs, tz, gap_min), report)
            continue
        replies: dict[str, list[dict]] = defaultdict(list)
        for m in msgs:
            if m.get("replyToId"):
                replies[m["replyToId"]].append(m)
        for root in (m for m in msgs if not m.get("replyToId")):
            item = f"thread:{key}#{root['id']}"
            if only is not None and item not in only:
                continue
            wanted.add(item)
            _put(conn, item, thread_pieces(place, root, replies.get(root["id"], []), tz), report)

    if only is not None:  # a few items from change notes: no file or removal pass
        await _embed_safely(conn, embed, report)
        return report

    # ---- files: the version people see now
    for f in kn.current_files(conn):
        place = places.get(f["place_key"])
        if place is None:
            continue
        item = f"file:{f['item_id']}"
        wanted.add(item)
        _put(conn, item, file_pieces(place, f, await _sections(conn, f, llm, see, file_limits or {})), report)

    # ---- what is gone loses its pieces now
    for item in kn.item_keys(conn) - wanted:
        kn.replace_pieces(conn, item, [])
        report["removed"] += 1

    await _embed_safely(conn, embed, report)
    log.info("knowledge refreshed: %s", report)
    return report


async def _embed_safely(conn, embed, report: dict) -> None:
    """Meaning vectors for new pieces. If they can't be made now (AI budget reached, provider down), the pieces are
    still found by keywords and get their vectors at the next refresh: never a failed update."""
    if embed is None or not embed.embed_model:
        return
    try:
        report["embedded"] = await embed_new(conn, embed)
    except Exception as e:
        report["embed_later"] = len(kn.pieces_without_vectors(conn, embed.embed_model))
        log.warning("meaning vectors postponed (%s): %d pieces by keywords until then", e, report["embed_later"])


async def embed_new(conn, llm) -> int:
    """Meaning vectors for pieces that don't have one yet (in batches)."""
    todo = kn.pieces_without_vectors(conn, llm.embed_model)
    for i in range(0, len(todo), EMBED_BATCH):
        batch = todo[i:i + EMBED_BATCH]
        vecs = await llm.embed([(p["title"] + "\n" + p["text"])[:EMBED_CHARS] for p in batch], kind="embed")
        kn.set_vectors(conn, llm.embed_model, [(p["id"], v) for p, v in zip(batch, vecs)])
    return len(todo)
