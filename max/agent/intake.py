"""
INTAKE (04-agent-design.md node 1): a message to Max -> the situation of the run. Pure code, no AI.

Who asked, where, WHO WILL SEE THE ANSWER (the audience: it decides what Max may use, R-8), the task type and its
budget, the time in the team's zone, and the conversation so far (for follow-ups like "and in October?").

  incoming = Incoming(id=..., text=..., conversation_id=..., conversation_type="channel", asker_id=aad, ...)
  situation = await intake(incoming, knowledge, limits)
  situation = await intake(incoming, knowledge, limits, voice=VoiceRun(transcript, call_people))   # asked in a call

Step 12b, a voice run (a question asked out loud in the meeting's Teams call): the audience is the chat's members AND
everyone in the call; anyone in the call who isn't a chat member means no chat history, no thread summary and no
people facts (the late-joiner rule, Step 11). The call's recent lines go to the prompt as their own block (memory only:
never in Incoming, which is saved with the run). Its budget comes from [calls].
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime

from max.knowledge.pieces import plain_text
from max.memory.threads import thread_key
from max.store import knowledge as kn

log = logging.getLogger("max.agent")


@dataclass
class Incoming:
    """The parts of a Teams message Max needs (taken from the Bot Framework activity by max/app.py)."""
    id: str
    text: str
    conversation_id: str
    conversation_type: str            # personal | channel | groupChat
    asker_id: str                     # AAD object id
    asker_name: str
    team_id: str | None = None        # channels: the team's group id
    channel_id: str | None = None     # channels: 19:...@thread.tacv2
    thread_root: str | None = None    # channels: the thread's first message id
    history: list[str] | None = None  # the conversation so far, when the caller already has it (answer tests)
    asker_mri: str = ""               # the asker's Teams id (29:...): who sees a card's buttons
    quoted_id: str | None = None      # a quote-reply: the quoted message's id ("forget this")


@dataclass
class VoiceRun:
    """A question asked out loud in a Teams call (Step 12b). Kept in memory only."""
    transcript: list[str]             # the call's recent lines before the question, oldest first: "Name: text"
    call_people: frozenset[str]       # AAD ids (or guest:<n>) of everyone in the call now


@dataclass
class Budget:
    steps: int
    seconds: float
    cost_usd: float


@dataclass
class Situation:
    incoming: Incoming
    task_type: str
    budget: Budget
    place_key: str | None             # Max's knowledge place for this conversation (None: not read yet)
    place_name: str
    audience: frozenset[str]          # AAD ids of everyone who will see the answer
    audience_names: list[str]
    now: datetime                     # in the team's time zone
    history: list[str] = field(default_factory=list)   # earlier messages, oldest first, "Name (time): text"
    summary: str = ""                 # what Max remembers from earlier in this conversation (thread memory)
    people: str = ""                  # work facts about the people here, each with its source id (Step 7b)
    speakers: list[str] = field(default_factory=list)   # AAD ids of who wrote in this thread / chat lately
    transcript: list[str] = field(default_factory=list)  # Step 12b: what was just said in the call (voice runs)
    late_joiner: bool = False         # Step 12b: someone in the call isn't in the chat: no history, summary or facts

    @property
    def root(self) -> str | None:
        """A channel thread's first message (chats have none: the whole chat is one conversation)."""
        return self.incoming.thread_root if self.incoming.conversation_type == "channel" else None

    @property
    def memory_key(self) -> str | None:
        """The thread memory of this conversation: a channel thread (place + root) or a whole chat (place)."""
        return thread_key(self.place_key, self.root) if self.place_key else None

    @property
    def shared(self) -> bool:
        return self.incoming.conversation_type != "personal"


def task_budget(limits, task_type: str) -> Budget:
    a = limits.get().agent
    if task_type == "long":       # Step 8: a task with a checklist, after Continue (or at once in an answer test)
        return Budget(a.long_steps, a.long_seconds, a.long_cost_usd)
    return Budget(a.answer_steps, a.answer_seconds, a.answer_cost_usd)  # Step 5: every question is an "answer"


def voice_budget(limits) -> Budget:
    """Step 12b: a question asked in a call (people are waiting: no Continue)."""
    c = limits.get().calls
    return Budget(c.voice_steps, c.voice_seconds, c.voice_cost_usd)


def place_key_for(conn, inc: Incoming) -> str | None:
    """The knowledge place of a conversation."""
    if inc.conversation_type == "channel" and inc.team_id and inc.channel_id:
        return f"channel:{inc.team_id}/{inc.channel_id}"
    if inc.conversation_type == "groupChat":
        return f"chat:{inc.conversation_id}"           # a group chat's bot id is its Graph chat id
    if inc.conversation_type == "personal":
        # The bot sees "a:<id>"; Graph names the same 1:1 chat "19:...@unq.gbl.spaces". It is the chat whose only
        # person is the asker. (Real tenant: Graph's installedApps/{id}/chat gives it directly.)
        for p in kn.places(conn):
            if p["kind"] == "chat" and p["graph_id"].endswith("@unq.gbl.spaces") and p["members"] == [inc.asker_id]:
                return p["key"]
    return None


async def members_now(knowledge, inc: Incoming, place_key: str | None) -> list[str]:
    """The members of the conversation NOW, asked from Teams (a 1:1 chat: the asker). [] = unknown."""
    if inc.conversation_type == "personal":
        return [inc.asker_id]
    if place_key is None:
        return []
    try:
        return list(await knowledge.live_members(place_key))
    except Exception as e:
        log.warning("live members of %s unavailable (%s): nothing is shared in this answer", place_key, e)
        return []


async def audience_of(knowledge, inc: Incoming, place_key: str | None) -> list[str]:
    """Who will see the answer. A 1:1 chat: the asker. Elsewhere: the members of the conversation NOW, asked from
    Teams. An empty audience means nothing may be shared: a shared conversation Max hasn't read yet, or Teams can't
    say who is in it right now (Max's own copy may miss someone who just joined)."""
    members = await members_now(knowledge, inc, place_key)
    return sorted(set(members) | {inc.asker_id}) if members else []


def _when(m: dict) -> datetime:
    return datetime.fromisoformat(m["createdDateTime"].replace("Z", "+00:00"))


def recent_messages(conn, inc: Incoming, place_key: str | None, limit: int, tz, gap_min: float,
                    audience=None) -> list[dict]:
    """The earlier messages of this conversation, oldest first, without the question itself: a channel thread's
    post and replies; in a chat, only the current conversation (a quiet gap of `gap_min` minutes ends one, as for
    pieces), so an old, unrelated question doesn't steer a new one. Never from before someone in the audience (none
    known: the place's members) was added without the chat's history (Step 11)."""
    if not place_key or limit <= 0 or place_key in kn.off_places(conn):   # an off place: Max uses none of it
        return []
    msgs = kn.messages_in(conn, place_key, since=kn.history_cutoff(conn, place_key, audience or None))
    if inc.conversation_type == "channel":
        root = inc.thread_root
        msgs = [m for m in msgs if root and (m["id"] == root or m.get("replyToId") == root)]
    msgs = [m for m in msgs if m["id"] != inc.id and plain_text(m.get("body"))]
    if inc.conversation_type != "channel" and msgs:
        start, later = len(msgs), datetime.now(tz)
        for i in range(len(msgs) - 1, -1, -1):
            if (later - _when(msgs[i])).total_seconds() >= gap_min * 60:
                break
            start, later = i, _when(msgs[i])
        msgs = msgs[start:]
    return msgs[-limit:]


def history_lines(msgs: list[dict], tz) -> list[str]:
    out = []
    for m in msgs:
        who = m.get("from") or {}
        name = (who.get("user") or who.get("application") or {}).get("displayName", "someone")
        out.append(f"{name} ({_when(m).astimezone(tz):%a %d %b %H:%M}): {plain_text(m.get('body'))[:1500]}")
    return out


def history_of(conn, inc: Incoming, place_key: str | None, limit: int, tz, gap_min: float) -> list[str]:
    return history_lines(recent_messages(conn, inc, place_key, limit, tz, gap_min), tz)


def names_of(knowledge, ids: list[str], asker_id: str, asker_name: str) -> list[str]:
    """Names for the audience (Teams gave them with the members), the asker first."""
    known = {**getattr(knowledge, "names", {}), asker_id: asker_name}
    return [known.get(i) or "someone" for i in sorted(ids, key=lambda i: i != asker_id)]


async def intake(inc: Incoming, knowledge, limits, *, task_type: str = "answer", now: datetime | None = None,
                 voice: VoiceRun | None = None) -> Situation:
    """now: Max's clock (in the simulator it follows time travel, like reminders and briefs); real time if not given.
    voice: a question asked out loud in a call (Step 12b)."""
    conn = knowledge.conn
    key = place_key_for(conn, inc)
    place = kn.place(conn, key) if key else None
    members = await members_now(knowledge, inc, key)
    audience = sorted(set(members) | {inc.asker_id}) if members else []
    late_joiner = False
    if voice is not None and audience:          # an unknown audience (empty: nothing shared) is never widened
        # the asker too: someone in the call who isn't in the chat may be the one asking
        outsiders = (set(voice.call_people) | {inc.asker_id}) - set(members)
        late_joiner = bool(outsiders)
        audience = sorted(set(audience) | outsiders)
    recent = [] if late_joiner else recent_messages(conn, inc, key, limits.get().agent.conversation_messages,
                                                    knowledge.tz, limits.get().knowledge.chat_gap_min,
                                                    audience=audience)
    speakers = list(dict.fromkeys(((m.get("from") or {}).get("user") or {}).get("id") for m in reversed(recent)))
    history = [] if late_joiner else inc.history if inc.history is not None else history_lines(recent, knowledge.tz)
    return Situation(
        incoming=inc, task_type=task_type,
        budget=voice_budget(limits) if voice is not None else task_budget(limits, task_type), place_key=key,
        place_name=place["name"] if place else ("your 1:1 chat with Max" if inc.conversation_type == "personal" else "this chat"),
        audience=frozenset(audience), audience_names=names_of(knowledge, audience, inc.asker_id, inc.asker_name),
        now=now.astimezone(knowledge.tz) if now is not None else datetime.now(knowledge.tz),
        history=history, speakers=[s for s in speakers if s and s in audience],
        transcript=list(voice.transcript) if voice is not None else [], late_joiner=late_joiner)


def allowed_places(knowledge, situation: Situation) -> set[str]:
    """The places this answer may use: those every person in the audience may see."""
    return kn.places_for_audience(knowledge.conn, situation.audience)

