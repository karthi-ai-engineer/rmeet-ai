"""
Thread memory (06-memory.md Part 2; Step 7a): a short, rolling summary of each thread / chat where Max is active, so a
long conversation keeps its decisions and open points. Max then sees: this summary + the last ~20 messages + search.

How it stays right (research: docs/research/memory-build-2026.md, section 2):
- fixed sections: Topic · Decisions · Open questions · Action items · Key facts; every line has its source message ids;
- the AI only PROPOSES small edits (add / update / close); CODE merges them and rejects unknown items or sources;
  it never rewrites the whole summary (full rewrites lose most of the content);
- only people's messages count (never Max's own), and only work (the AI is told to skip personal talk);
- a deleted or forgotten message takes its lines with it, without any AI call (a line with several sources goes
  whole: it may carry the gone message's words; its other messages are read again); lines people removed never come
  back; an item id is never given twice;
- update / close need a new message; numbers in a line must be in its messages; personal words are refused;
- progress is saved after every batch; a failed AI call is retried after [memory] summary_retry_after_min (also
  when an answer asks for an update); all summaries together stop at [memory] summary_max_usd_per_day;
- one update or rebuild reads at most [memory] summary_rebuild_messages (the newest; older items stay as they are);
- every `summary_rebuild_every` updates it is rebuilt fresh from the messages; items the rebuild drops although their
  sources are still there are counted (`drift`, a quality signal for tests and tuning).

  mem = ThreadMemory(knowledge, llm, limits)
  mem.activate(key, place_key)                  # Max answered here: keep a summary from now on
  await mem.update(key)                         # summarise new messages (the background loop calls this)
  mem.render(key)                               # the text for the model ("" when there is nothing)
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import datetime, timezone

from max.agent.compact import text_tokens
from max.knowledge.pieces import plain_text
from max.knowledge.search import STOPWORDS
from max.memory.facts import cost_of, parse_time, personal
from max.store import knowledge as kn
from max.store import memory as mem

log = logging.getLogger("max.memory")

SECTIONS = {"topic": "Topic", "decisions": "Decisions", "open_questions": "Open questions",
            "action_items": "Action items", "key_facts": "Key facts"}
ITEM_NAMES = {"topic": "Topic", "decisions": "Decision", "open_questions": "Open question",
              "action_items": "Action item", "key_facts": "Key fact"}      # one item of each section
PREFIX = {"topic": "t", "decisions": "d", "open_questions": "q", "action_items": "a", "key_facts": "k"}
BATCH = 60                  # messages per AI call (a long history is summarised in steps)
CHECK_EVERY_S = 120         # how often the background loop looks for threads with enough new messages
MESSAGE_CHARS = 600         # each message as the AI sees it

PROMPT = """You keep a short memory of a team conversation for Max, an AI teammate. Below: the memory so far (items
with ids) and NEW messages (with ids). Propose small edits only:
- add: a new item in one section, with the ids of the messages it comes from;
- update: change an existing item (by its id) when the new messages change it (a new date, a changed decision);
- close: an open question that was answered, or an action item that was done (by its id);
- an action item done or a question answered in these same new messages: add it with "closed": true, and add what
  was answered or agreed as a decision or key fact (e.g. "Can they get their logo on it?" ... "On the logo question:
  yes, Production confirmed" -> the question closed, and the decision "Logo on the front panel: yes").
- a decision that was changed (in the memory or in these new messages): keep ONE decision saying where it ended and
  what it replaced (e.g. "Client visit: they see it in our office instead of an on-site demo"). When the old decision
  is in the memory, UPDATE that item (its id, with the new message ids); never add a new item that repeats or
  replaces an item of the memory. Never leave a decision out because it changed.
Before you answer, check every open question (in the memory and in the new messages): if a later message answers
it, close it.
Sections: topic (one line: what this conversation is about), decisions (what was agreed or changed: a plan, a date or
a price that people settled on, e.g. "launch moved to Mon 18 Jan"; also rules like "we always ship
on Thursdays"), open_questions, action_items (who does what, by when), key_facts (what people will look up later:
quotes, prices, lead times, figures and dates, with who or what they belong to, e.g. "Supplier A quoted 4% less but
delivers 3 weeks later"). Keep the important numbers: when they change, update the item.
Rules: WORK ONLY. Skip small talk and anything personal (family, health, private plans, feelings): never put it in the
memory, not even as a fact. Use only what the messages say: never add a date, number or name they don't contain;
every item must name the message ids it comes from. Keep
items short (one line). If nothing important is new, return no edits.

Memory so far:
{memory}

New messages:
{messages}

Reply with ONLY JSON: {{"edits": [{{"op": "add", "section": "decisions", "text": "...", "sources": ["m123"]}},
{{"op": "add", "section": "action_items", "text": "...", "sources": ["m124", "m125"], "closed": true}},
{{"op": "update", "id": "d2", "text": "...", "sources": ["m130"]}}, {{"op": "close", "id": "q1", "sources": ["m131"]}}]}}"""


def thread_key(place_key: str, root: str | None) -> str:
    """The thread memory of a conversation: a channel thread (place + root) or a whole chat (place)."""
    return f"{place_key}#{root}" if root else place_key


def split_key(conn, key: str) -> tuple[str, str | None]:
    """(place key, thread root or None). Uses the stored row's place key, so a '#' inside a place key is safe."""
    t = mem.thread(conn, key)
    place_key = t["place_key"] if t else key.rsplit("#", 1)[0] if "#" in key else key
    rest = key[len(place_key):]
    return place_key, (rest[1:] if rest.startswith("#") and len(rest) > 1 else None)


def _is_person(m: dict) -> bool:
    return bool(((m.get("from") or {}).get("user") or {}).get("id"))


class SpendCap(Exception):
    """[memory] summary_max_usd_per_day is reached: summaries wait for tomorrow."""


class ThreadMemory:
    def __init__(self, knowledge, llm, limits):
        self.knowledge, self.llm, self.limits = knowledge, llm, limits
        self.conn = knowledge.conn
        self._busy: set[str] = set()
        self._failed: dict[str, float] = {}         # key -> when its last AI call failed (retried after a while)

    # ---------------------------------------------------------------- which messages

    def messages(self, key: str) -> list[dict]:
        """People's messages of this thread / chat, oldest first, as Max has them now (deleted ones are gone)."""
        place_key, root = split_key(self.conn, key)
        if place_key in kn.off_places(self.conn):              # turned off on the setup page: nothing to summarise
            return []
        msgs = kn.messages_in(self.conn, place_key)
        if root:
            msgs = [m for m in msgs if m["id"] == root or m.get("replyToId") == root]
        forgotten = mem.forgotten_messages(self.conn)              # "forget this" (Step 7b): its lines go too
        return [m for m in msgs if _is_person(m) and plain_text(m.get("body"))
                and f"{place_key}#{m['id']}" not in forgotten]

    def activate(self, place_key: str | None, root: str | None) -> str | None:
        if not place_key or place_key in kn.off_places(self.conn):   # an off place gets no memory (Step 10)
            return None
        key = thread_key(place_key, root)
        mem.activate(self.conn, key, place_key)
        return key

    # ---------------------------------------------------------------- updating

    async def update(self, key: str, *, force: bool = False, llm=None) -> dict:
        """Summarise the new messages of one thread when there are enough of them (or force). One at a time per key.
        llm: another client for this update (the memory test pays from the test budget)."""
        llm = llm or self.llm
        if key in self._busy or llm is None:
            return {"skipped": "busy" if key in self._busy else "no AI model"}
        lim = self.limits.get().memory
        failed = self._failed.get(key)
        if failed is not None and time.monotonic() - failed < lim.summary_retry_after_min * 60:
            return {"skipped": "failed recently"}      # never a paid retry every few minutes
        self._busy.add(key)
        try:
            t = mem.thread(self.conn, key)
            if t is None:
                return {"skipped": "not active"}
            msgs = self.messages(key)
            items, lost = self._alive(t["items"], msgs, lost=True)
            seen = set(t["seen"]) - lost               # a line went whole: its other messages are read again
            new = [m for m in msgs if m["id"] not in seen and m["id"] not in t["removed"]]
            if not new or (len(new) < lim.summary_every_messages and not force):
                if items != t["items"] or seen != set(t["seen"]):
                    mem.save(self.conn, key, items=items, seen=list(seen), updates=t["updates"])
                return {"new": len(new), "updated": False}
            window = lim.summary_rebuild_messages
            if t["updates"] + 1 >= lim.summary_rebuild_every:
                rebuilt = await self._build(msgs[-window:], items, t["removed"], t.get("next_item", 1), llm)
                drift = self._drift(items, rebuilt, msgs)
                mem.save(self.conn, key, items=self._cap(rebuilt), seen=[m["id"] for m in msgs], updates=0, drift=drift)
                log.info("thread memory %s rebuilt (%d items, drift %d)", key, len(rebuilt), drift)
                self._failed.pop(key, None)
                return {"new": len(new), "updated": True, "rebuilt": True, "drift": drift}
            if len(new) > window:                      # a long history: only the newest part is summarised
                seen |= {m["id"] for m in new[:-window]}
                new = new[-window:]
            for start in range(0, len(new), BATCH):
                part = new[start:start + BATCH]
                items = await self._step(items, part, set(t["removed"]), t.get("next_item", 1), llm)
                seen |= {m["id"] for m in part}
                last = start + BATCH >= len(new)       # saved after every batch: a later failure keeps this part
                mem.save(self.conn, key, items=self._cap(items), seen=list(seen),
                         updates=t["updates"] + (1 if last else 0))
            self._failed.pop(key, None)
            return {"new": len(new), "updated": True}
        except SpendCap:
            return {"skipped": "summary_max_usd_per_day reached: it goes on tomorrow"}
        except Exception:
            self._failed[key] = time.monotonic()
            raise
        finally:
            self._busy.discard(key)

    async def _build(self, msgs: list[dict], items: list[dict], removed: list[str], start_id: int, llm) -> list[dict]:
        """A fresh summary of these messages, step by step (the rebuild). Items whose messages are all older stay as
        they are; the rest is written again. Its ids continue after the old ones."""
        ids = {m["id"] for m in msgs}
        kept = [i for i in items if not set(i.get("sources") or []) & ids]
        usable = [m for m in msgs if m["id"] not in removed]
        for start in range(0, len(usable), BATCH):
            kept = await self._step(kept, usable[start:start + BATCH], set(removed), start_id, llm)
        return kept

    async def _step(self, items: list[dict], batch: list[dict], removed: set[str], start_id: int, llm) -> list[dict]:
        """One AI call: proposed edits for this batch, merged by code."""
        if not batch:
            return items
        cap = self.limits.get().memory.summary_max_usd_per_day
        day = f"summaries:{datetime.now(timezone.utc):%Y-%m-%d}"
        if cap and float(mem.state(self.conn, day, "0") or 0) >= cap:
            raise SpendCap()
        tz = self.knowledge.tz
        lines = []
        for m in batch:
            who = ((m.get("from") or {}).get("user") or {}).get("displayName", "someone")
            lines.append(f"[m{m['id']}] {who} ({parse_time(m['createdDateTime']).astimezone(tz):%a %d %b %H:%M}): "
                         f"{plain_text(m.get('body'))[:MESSAGE_CHARS]}")
        memory = "\n".join(f"[{i['id']}] ({SECTIONS[i['section']]}) {i['text']}" for i in items
                           if i.get("state") != "closed") or "(empty)"
        try:
            reply = await llm.ask(PROMPT.format(memory=memory, messages="\n".join(lines)), kind="thread_memory",
                                  max_output_tokens=1200)
        except Exception as e:   # this batch stays for the next update
            log.warning("thread memory update failed: %s", e)
            raise
        mem.add_spend(self.conn, day, cost_of(reply))
        m = re.search(r"\{.*\}", reply.text, re.S)
        try:
            edits = json.loads(m.group(0)).get("edits", []) if m else []
        except (ValueError, AttributeError):
            log.warning("thread memory: the AI's reply couldn't be read; this batch is read without edits")
            edits = []                              # an unreadable reply is no edits: never paid again and again
        return merge(items, edits, batch_ids={x["id"] for x in batch}, removed=removed,
                     when={x["id"]: x["createdDateTime"] for x in batch}, start=start_id,
                     texts={x["id"]: plain_text(x.get("body")) for x in batch})

    # ---------------------------------------------------------------- code rules

    @staticmethod
    def _alive(items: list[dict], msgs: list[dict], lost: bool = False):
        """A deleted or forgotten message takes its lines with it (no AI call). A line with several sources goes WHOLE
        when one of them is gone ("launch 18 Jan; budget 2M" would keep a forgotten budget). With
        lost=True also returns the surviving messages of the lines that went (to be read again)."""
        alive = {m["id"] for m in msgs}
        out, again = [], set()
        for i in items:
            sources = i.get("sources") or []
            if sources and all(s in alive for s in sources):
                out.append(i)
            else:
                again |= {s for s in sources if s in alive}
        return (out, again) if lost else out

    def items(self, key: str | None) -> list[dict]:
        """The items as they stand now (a deleted or forgotten message already took its lines): every view uses it.
        While someone added without the chat's history is in it, lines with a message from before they joined are
        left out (Step 11; they come back when that person leaves). The summary itself keeps them."""
        t = mem.thread(self.conn, key) if key else None
        if not t:
            return []
        cut = kn.history_cutoff(self.conn, split_key(self.conn, key)[0])   # everyone in the place sees the summary
        return self._alive(t["items"], [m for m in self.messages(key) if not kn.before_cutoff(m["createdDateTime"], cut)])

    def _cap(self, items: list[dict]) -> list[dict]:
        """At most summary_max_tokens: closed items are archived first (kept out of the text), then the oldest key facts."""
        limit = self.limits.get().memory.summary_max_tokens
        shown = [i for i in items if i.get("state") != "closed"]
        while shown and sum(text_tokens(i["text"]) + 6 for i in shown) > limit:
            facts = [i for i in shown if i["section"] == "key_facts"]
            drop = (facts or shown)[0]
            shown.remove(drop)
            items = [i if i["id"] != drop["id"] else {**i, "state": "closed"} for i in items]
        return items

    @staticmethod
    def _drift(before: list[dict], rebuilt: list[dict], msgs: list[dict]) -> int:
        """Open items the incremental summary had that the rebuild lost, although their messages are still there."""
        alive = {m["id"] for m in msgs}
        again = {s for i in rebuilt for s in i.get("sources") or []}
        return sum(1 for i in before if i.get("state") != "closed" and set(i.get("sources") or []) & alive
                   and not set(i.get("sources") or []) & again)

    # ---------------------------------------------------------------- reading it

    def render(self, key: str | None) -> str:
        """The open items, by section, with the date of their newest source (for the model)."""
        items = self.items(key)
        if not items:
            return ""
        lines = []
        for section, title in SECTIONS.items():
            rows = [i for i in items if i["section"] == section and i.get("state") != "closed"]
            if rows:
                lines.append(f"{title}:")
                lines += [f"- {i['text']} ({i.get('at', '')})" for i in rows]
        return "\n".join(lines)

    async def keep_up(self) -> None:
        """Background: active threads with enough new messages get their summary updated. Nothing stops the loop
        (a busy database, one thread failing)."""
        while True:
            try:
                off = kn.off_places(self.conn)
                threads = [t for t in mem.active(self.conn) if t.get("place_key") not in off]
            except Exception:
                log.exception("thread memory: the list of active threads couldn't be read")
                threads = []
            for t in threads:
                try:
                    await self.update(t["key"])
                except Exception:
                    log.exception("thread memory %s", t["key"])
            await asyncio.sleep(CHECK_EVERY_S)


NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(text)}


def _free_number(n: str) -> bool:
    """Day numbers and years may come from the messages' dates ("next Monday" -> "Mon 18 Jan"); others must be said."""
    return n.isdigit() and (int(n) <= 31 or 2000 <= int(n) <= 2100)


RESTATE_SHARE = 0.75       # a new line with this share of an existing line's words (at least RESTATE_WORDS) repeats it
RESTATE_WORDS = 3


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if (len(w) > 2 or w.isdigit()) and w not in STOPWORDS}


def restates(new: str, old: str) -> bool:
    """The new line repeats an existing one (most of the old line's words are in it): "Client visit: in our office
    instead of the on-site demo" repeats "Client visit: on-site demo"."""
    old_words = _words(old)
    return len(old_words) >= RESTATE_WORDS and len(old_words & _words(new)) >= RESTATE_SHARE * len(old_words)


def merge(items: list[dict], edits: list, *, batch_ids: set[str], removed: set[str], when: dict[str, str],
          texts: dict[str, str] | None = None, start: int = 1) -> list[dict]:
    """The AI's proposed edits, checked and applied by code. Unknown sections, items or sources are dropped; update and
    close need a message of this batch; with texts, a number must be in the line's messages (or its old text); personal
    lines are refused. New ids start at `start` at least (an id is never given twice). A new line that repeats an
    existing one of its section also keeps that line's sources (Step 11 review: a decision restated from a newer
    message must not escape a late joiner's cut-off, nor outlive its forgotten message)."""
    items = [dict(i) for i in items]
    by_id = {i["id"]: i for i in items}
    known_sources = batch_ids | {s for i in items for s in i.get("sources") or []}

    def grounded(text: str, src: list[str], old: str = "") -> bool:
        if texts is None:
            return True
        said = _numbers(old + " " + " ".join(texts.get(s, "") for s in src))
        return all(n in said or _free_number(n) for n in _numbers(text))

    def sources_of(e) -> list[str]:
        out = []
        for s in e.get("sources") or []:
            sid = str(s).strip().lstrip("m")
            if sid in known_sources and sid not in removed:
                out.append(sid)
        return list(dict.fromkeys(out))

    def date_of(sources: list[str]) -> str:
        dates = [when[s] for s in sources if s in when]
        return f"{parse_time(max(dates)):%d %b}" if dates else ""

    for e in edits if isinstance(edits, list) else []:
        if not isinstance(e, dict):
            continue
        op, text = e.get("op"), " ".join(str(e.get("text") or "").split())[:300]
        src = sources_of(e)
        if not src or not any(s in batch_ids for s in src):        # every edit needs a NEW message
            continue
        if op in ("add", "update") and personal(text):            # work only, also in summaries
            continue
        if op == "add" and e.get("section") in SECTIONS and text and grounded(text, src):
            section = e["section"]
            if section == "topic":                                 # one topic line: an add replaces it
                for i in items:
                    if i["section"] == "topic":
                        i["state"] = "closed"
            n = max(start, 1 + max([int(i["id"][1:]) for i in items if i["id"][1:].isdigit()] or [0]))
            done = e.get("closed") is True and section in ("open_questions", "action_items")   # done in this batch
            older = [s for i in items if section != "topic" and i["section"] == section and restates(text, i["text"])
                     for s in i.get("sources") or []]
            item = {"id": f"{PREFIX[section]}{n}", "section": section, "text": text,
                    "sources": list(dict.fromkeys(older + src)),
                    "state": "closed" if done else "open", "at": date_of(src)}
            items.append(item)
            by_id[item["id"]] = item
        elif op == "update" and e.get("id") in by_id and text and grounded(text, src, by_id[e["id"]]["text"]):
            i = by_id[e["id"]]
            i.update(text=text, sources=list(dict.fromkeys((i.get("sources") or []) + src)), at=date_of(src) or i.get("at", ""))
        elif op == "close" and e.get("id") in by_id:
            i = by_id[e["id"]]
            i.update(state="closed", sources=list(dict.fromkeys((i.get("sources") or []) + src)))
    return items
