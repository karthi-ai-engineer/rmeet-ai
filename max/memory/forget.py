"""
Forgetting (06-memory.md Part 5; Step 7b). Max forgets in his own memory only; Teams messages follow the company's
Teams retention.

| Trigger | What Max does |
|---|---|
| A message deleted in Teams, or "forget this" | gone from search (pieces + meaning vectors), thread summaries (in code, at once: a line goes whole and its other messages are read again) and facts (worded again from what is left); "forget this" also wipes Max's other copies (the stored versions, runs and their steps, cards, lessons, 👍/👎 words), also escaped or cut short; a marker stays so it is never learned again |
| A person deletes a fact / "delete everything about me" | gone + markers (the key only, never the value; and the messages it came from); a corrected fact goes with the one it replaced; Max's copies of its words are wiped |
| Age | run cards (runs, their steps and cards) after run_cards_days (not while a lesson card still waits); one-off facts after one_off_facts_days |
| A person left every team / chat Max knows them from (their own 1:1 chat with Max doesn't count) | after forget_left_after_days: their personal memory (preferences, facts from 1:1 chats, their 1:1 summary and lessons) deleted; their work facts closed (their work itself stays with the team); their lines in kept call transcripts deleted (Step 13a); cancelled if they come back; a new timer if they leave again |
| Age: call transcripts (Step 13a) | a call's text (max/store/calls.py) deleted [calls] transcript_days after the call ended; the audio is never kept; its notice and "note that" cards go with it (Step 13b); a note card that never reached the chat goes after [calls] note_expire_min |
| A meeting chat deleted or forgotten (Step 13a) | the transcripts of its calls go, and its "note that" cards (forget_meeting_chat); confirmed call decisions stay, like typed ones |
| A leaver (Step 13b) | their "note that" cards go; decisions they confirmed stay (like chat decisions) |
| "Forget a part" on a summary card (Step 14) | one call line goes, and its words in decisions, tasks and note cards (forget_call_line); the decisions stay |
| Age / a forgotten meeting chat (Step 14) | the summaries' rows go with the transcripts; the posted summary cards stay |

Who may make Max forget a message: its author, or anyone in the conversation for Max's OWN messages (not another bot's).
Deletions are audited (the run trail or the log).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from max.clock import iso
from max.knowledge.pieces import plain_text
from max.store import calls as call_store
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import latest_raw
from max.store import memory as mem
from max.store import plans
from max.store import runs as rs
from max.store import summaries

log = logging.getLogger("max.memory")

FORGOTTEN = rs.FORGOTTEN


def item_key_of(conn, place_key: str, message_id: str) -> str | None:
    """The search item (thread or chat) a message belongs to."""
    p = kn.place(conn, place_key)
    if p is None:
        return None
    if p["kind"] == "chat":
        return f"chat:{place_key}"
    raw = latest_raw(conn, "message", f"{place_key}#{message_id}")
    root = ((raw or {}).get("payload") or {}).get("replyToId") or message_id
    return f"thread:{place_key}#{root}"


def may_forget(conn, place_key: str, message_id: str, person: str) -> str | None:
    """None if this person may make Max forget this message, else why not: their own message, or one of MAX's own
    messages (his app, or one he kept the id of) in a conversation they are in."""
    raw = latest_raw(conn, "message", f"{place_key}#{message_id}")
    place = kn.place(conn, place_key)
    if raw is None or place is None:
        return "I don't have that message."
    who = raw["payload"].get("from") or {}
    if (who.get("user") or {}).get("id") == person:
        return None
    maxs = kn.is_max(raw["payload"], place_key, kn.own_apps(conn), set()) or \
        (bool(who.get("application")) and rs.posted_by_max(conn, place_key, message_id))
    if person in place["members"] and maxs:
        return None
    return "You can forget your own messages and mine only."


async def forget_message(knowledge, place_key: str, message_id: str, *, by: str = "") -> dict:
    """"Forget this" for one message: every copy goes and a marker stays."""
    conn = knowledge.conn
    key = f"{place_key}#{message_id}"
    raw = latest_raw(conn, "message", key)
    text = plain_text(((raw or {}).get("payload") or {}).get("body")) if raw else ""
    mem.mark(conn, "message", key, person=by)
    emptied = mem.drop_source(conn, key)                        # facts lose its quote; a fact with no source goes
    for fid in emptied:
        mem.delete_fact(conn, fid)
    lines = prune_threads(conn, place_key, message_id)          # summary lines that came from it
    item = item_key_of(conn, place_key, message_id)
    if item is not None:                                       # search: the thread / chat is rebuilt without it
        await knowledge.refresh_index(only={item})
    copies = scrub_copies(conn, place_key, message_id, text, lines)
    from max.plans.decisions import remove_with_message      # Step 10: a decision said in it leaves the log too
    decisions = remove_with_message(conn, place_key, message_id, "forgotten", by=by,
                                    by_name=getattr(knowledge, "names", {}).get(by, "") if by else "Teams")
    log.info("forgot message %s (by %s): %d fact(s) gone, %d summary line(s) gone, %d other copies wiped, "
             "%d decision(s) removed", key, by or "Teams", len(emptied), len(lines), copies, len(decisions))
    return {"message": key, "facts_removed": len(emptied), "summary_lines": len(lines), "search_item": item,
            "copies_wiped": copies, "decisions_removed": len(decisions)}


def prune_threads(conn, place_key: str, message_id: str) -> list[str]:
    """The summary lines a message helped write go at once, in code (no AI call, also when no model is set): a line
    goes whole, and its other messages are read again at the next update. Lines people removed earlier that came from
    it leave the cards too. Returns the texts of the lines that went."""
    gone: list[str] = []
    for t in mem.threads_of_place(conn, place_key):
        keep, again = [], set()
        for i in t["items"]:
            sources = i.get("sources") or []
            if message_id in sources:
                gone.append(i["text"])
                again |= set(sources) - {message_id}
            else:
                keep.append(i)
        if len(keep) != len(t["items"]):
            mem.save(conn, t["key"], items=keep, seen=list(set(t["seen"]) - again - {message_id}), updates=t["updates"])
    for card in cs.of_kind(conn, "thread_memory"):
        removed = card["data"].get("removed") or []
        left = [r for r in removed if not (isinstance(r, dict) and message_id in (r.get("sources") or []))]
        gone += [r["text"] for r in removed if r not in left]
        if len(left) != len(removed):
            cs.set_data(conn, card["id"], {**card["data"], "removed": left})
    return gone


def scrub_copies(conn, place_key: str, message_id: str, text: str, lines: list[str] | None = None) -> int:
    """Max's other copies of a forgotten message: its stored versions (also older edits) lose their text; a question
    to Max or an answer by Max loses its words in the run, its lessons and feedback; the words (and the summary lines
    that came from it) are wiped wherever runs, their steps, cards, lessons or feedback keep them."""
    n = kn.wipe_message_text(conn, f"{place_key}#{message_id}")
    for rid in rs.forget_question(conn, place_key, message_id):        # it was a question to Max
        n += 1 + mem.scrub_lessons(conn, run_id=rid)
    for _ in rs.forget_answer(conn, place_key, message_id):            # it was Max's answer
        n += 1 + mem.scrub_lessons(conn, message_id=message_id)
    return n + rs.scrub(conn, [text] + list(lines or []))


def housekeeping(conn, limits, *, now: datetime | None = None) -> dict:
    """The nightly forgetting rules by age and by people who left."""
    now = now or datetime.now(timezone.utc)
    lim = limits.get().memory
    report = {"runs": 0, "one_off_facts": 0, "people_purged": 0, "call_transcripts": 0}
    # run cards: the runs, their steps (audit) and their cards; 👍/👎 and lessons stay (they are the team's). A run
    # whose lesson card still waits for the team lead stays
    old = rs.old_runs(conn, (now - timedelta(days=lim.run_cards_days)).isoformat(timespec="seconds"))
    rs.delete_runs(conn, old)
    report["runs"] = len(old)
    # one-off facts (commitments with a date)
    cut = (now - timedelta(days=lim.one_off_facts_days)).isoformat(timespec="seconds")
    for f in mem.facts(conn, status=None):
        if f["one_off"] and f["status"] != "deleted" and f["valid_from"] < cut:
            mem.delete_fact(conn, f["id"])
            report["one_off_facts"] += 1
    # quotes from messages deleted in Teams leave their facts (they already stopped counting at once)
    for key in mem.message_keys_with_facts(conn):
        raw = latest_raw(conn, "message", key)
        if raw is None or raw["deleted"]:
            for fid in mem.drop_source(conn, key):
                mem.delete_fact(conn, fid)
    report["people_purged"] = purge_people_who_left(conn, limits, now=now)
    # call transcripts (Step 13a): a call's text goes transcript_days after it ended (a call still running stays)
    cut = iso(now - timedelta(days=limits.get().calls.transcript_days))
    report["call_transcripts"] = call_store.purge(conn, cut)
    # the summaries' rows (Step 14) go at the same age; the posted summary cards stay (their toggles disappear)
    report["call_summaries"] = summaries.purge(conn, cut)
    # the calls' cards go with them, also ones left open by a crash: notice cards (who paused) and note cards (the
    # heard line of "Max, note that ..."; a confirmed decision stays in the log, it keeps its own copy)
    for kind in ("call_notice", "call_note"):
        for card in cs.of_kind(conn, kind):
            call = call_store.get(conn, card["data"].get("call") or card["data"].get("call_id") or "")
            if (call is None or call["ended_utc"]) and card["created_at"] < cut.replace("Z", "+00:00"):
                cs.delete(conn, card["id"])
    # a note card that never reached the chat (Max stopped between saving and posting it): nobody can click it
    unsent = iso(now - timedelta(minutes=limits.get().calls.note_expire_min)).replace("Z", "+00:00")
    for card in cs.of_kind(conn, "call_note"):
        if not card["message_id"] and card["created_at"] < unsent:
            cs.delete(conn, card["id"])
    log.info("memory housekeeping: %s", report)
    return report


def _personal(p: dict, person: str | None = None) -> bool:
    """A person's own 1:1 chat with Max (nobody else in it)."""
    return p["kind"] == "chat" and len(p["members"]) <= 1 and (person is None or set(p["members"]) <= {person})


def roster_check(conn, *, known: set[str] | None = None) -> dict:
    """Who left every place Max knows them from (and who came back). Uses Max's copy of the members, which the
    member-removed events and the catch-ups keep fresh. Their own 1:1 chat with Max doesn't count: it stays after they
    leave the company's teams."""
    members = {m for p in kn.places(conn) if not _personal(p) for m in p["members"]}
    rows = {x["person"]: x for x in mem.people_left(conn)}
    people = known if known is not None else people_to_watch(conn)
    went, back = 0, 0
    for person in people:
        if person not in members and person not in rows:
            mem.left(conn, person)
            went += 1
    for person in rows:
        if person in members:                                  # back: the timer is cancelled (purged or not)
            mem.rejoined(conn, person)
            back += 1
    return {"left": went, "rejoined": back}


def people_to_watch(conn) -> set[str]:
    """Whom the nightly roster check watches: the people Max keeps memory about. People who only speak in calls are
    not added: someone who is in no place Max reads would be marked "left" at once, and watching only those who are in
    a place now would never see them leave. Their call lines go with the purge after they leave if Max also keeps
    memory about them; otherwise after [calls] transcript_days like everyone's."""
    return mem.people_with_memory(conn)


def forget_call_line(conn, call_id: str, n: int) -> dict | None:
    """Step 14 "Forget a part": one call line goes everywhere it was copied (the line, the quote of decisions said in
    it, the source quote of tasks from it, an open 13b note card quoting it). The decisions themselves stay.
    Returns the removed line, or None if it was already gone."""
    line = call_store.forget_line(conn, call_id, n)
    if line is None:
        return None
    decisions = plans.clear_call_quote(conn, call_id, n)
    tasks = conn.execute("UPDATE tasks SET source_quote = '' WHERE source_message = ?",
                         (f"call:{call_id}:{n}",)).rowcount
    notes = 0
    for card in cs.of_kind(conn, "call_note"):          # a 13b note card quoting it: the quote goes; an open one is
        d = card["data"]                                # dismissed (nothing left to confirm)
        if d.get("call_id") != call_id or str(d.get("line_n")) != str(n):
            continue
        cs.set_data(conn, card["id"], {**d, "quote": ""})
        if card["state"] == "open":
            cs.close(conn, card["id"], verb="dismiss", by_name="Max")
        notes += 1
    log.info("call %s line %s forgotten: %d decision quote(s), %d task quote(s), %d note card(s)", call_id, n,
             decisions, tasks, notes)
    return line


def forget_meeting_chat(conn, chat_id: str) -> int:
    """A meeting chat was deleted or forgotten: the transcripts of its calls go (Step 13a), and its "note that" cards
    (Step 13b: they hold heard lines). Its confirmed decisions stay, like the chat's typed ones. Returns how many calls
    went."""
    if chat_id:
        for card in cs.of_kind(conn, "call_note"):
            if chat_id in (card["data"].get("chat_id"), card["conversation"]):
                cs.delete(conn, card["id"])
    n = call_store.forget_chat(conn, chat_id)
    if chat_id:
        summaries.forget_chat(conn, chat_id)          # its summaries' rows (Step 14); the posted cards stay
    if n:
        log.info("meeting chat %s deleted: %d call transcript(s) forgotten", chat_id, n)
    return n


def purge_people_who_left(conn, limits, *, now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    days = limits.get().memory.forget_left_after_days
    places = {p["key"]: p for p in kn.places(conn)}
    n = 0
    for row in mem.people_left(conn):
        if row["purged_at"] is not None:
            continue
        if now - datetime.fromisoformat(row["left_at"]) < timedelta(days=days):
            continue
        person = row["person"]
        for f in mem.facts(conn, person, status=None):
            if f["status"] == "deleted":
                continue
            homes = [places.get(s["place_key"]) or {} for s in mem.sources(conn, f["id"])]
            private = all(h.get("kind") == "chat" and len(h.get("members", [])) <= 2 for h in homes)
            if f["kind"] == "preference" or private:
                mem.delete_fact(conn, f["id"])                 # personal memory goes
            elif f["status"] == "active":
                mem.close_fact(conn, f["id"], until=row["left_at"])   # their work facts are no longer current
        for p in places.values():                              # their 1:1 chat with Max: its summary and lessons
            if _personal(p, person) and p["members"]:
                mem.forget_place(conn, p["key"])
                mem.remove_lessons(conn, f"place:{p['key']}")
        mem.forget_person(conn, person)
        call_store.forget_person(conn, person)                 # their lines in kept call transcripts (Step 13a)
        for card in cs.of_kind(conn, "call_notice"):           # ... and "Paused by <them>" on a call's card
            if card["data"].get("by") == person:
                cs.set_data(conn, card["id"], {**card["data"], "by": "", "by_name": ""})
        for card in cs.of_kind(conn, "call_note"):             # ... and their "note that" cards (Step 13b); a
            if card["data"].get("speaker_id") == person:       # decision they confirmed stays, like a chat one
                cs.delete(conn, card["id"])
        mem.purged(conn, person)
        n += 1
    return n


async def members_changed(knowledge, people: set[str]) -> dict:
    """Teams said people were removed or added somewhere: refresh Max's copy of the places they were (or are) in,
    then see who left everything (the timer starts) or came back (it is cancelled). Group chats are always read again:
    someone just added is not in Max's copy yet (and may have come without the chat's history, Step 11)."""
    conn = knowledge.conn
    for p in kn.places(conn):
        if set(p["members"]) & people or p["kind"] == "channel" or p.get("chat_type") in ("group", "meeting"):
            try:
                await knowledge.live_members(p["key"])
            except Exception as e:
                log.warning("members of %s unavailable: %s", p["name"], e)
    return roster_check(conn, known=people)
