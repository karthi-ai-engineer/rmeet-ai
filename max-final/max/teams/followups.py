"""
Follow-ups without @Max (08-personality.md Part 2, A-5; agreed 26 Nov 2026). Max gets every message of the channels
and chats he is in, and answers only when it is for him:

  always   his 1:1 chat · an @mention of Max · a quote-reply to one of Max's messages
  maybe    the same person's next message in the same thread / chat within [messages] follow_up_window_min after Max
           answered them: a small, cheap AI check "is this for Max?" (yes = answer; no or unsure = quiet)
  never    once someone else writes there, someone else is @mentioned, or "thanks" / "that's all" / "not you, Max"

Being quiet by mistake costs one "@Max"; speaking by mistake is annoying. So when unsure, Max stays quiet.

  follow = FollowUps(llm, limits)
  follow.opened(conversation, person, answer_text)                         # after Max answered someone
  if await follow.decide(conversation=..., kind=..., sender=..., ...): answer
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Callable

log = logging.getLogger("max.teams")

CLOSERS = re.compile(r"^\W*(thanks?( a lot| so much)?|thank you( so much| max)?|thx|ty|cheers|got it|great,? thanks|"
                     r"ok(ay)?,?( thanks?| thank you)?|perfect(,? thanks?)?|that'?s all( for now)?|all good)\W*$", re.I)
NOT_YOU = re.compile(r"\bnot (you|for you),? max\b|\bmax,? (this is )?not for you\b", re.I)

CHECK_PROMPT = """You decide whether a message in a team chat is meant for Max, an AI teammate.
Max just answered {person}. Then {person} wrote the new message below, with no @Max. People often go on talking to
each other after Max answered; only answer "yes" if the message clearly asks Max something more or replies to Max's
answer (a follow-up question, "and in October?", "can you check X too?"). Messages to colleagues, small talk, reactions
and statements are "no". A question to "someone", "anyone", "everyone", "you all" or to a colleague by name is for
people: "no". If you can't tell, answer "unsure".

Max's answer (short):
{answer}

The new message from {person}:
{text}

Answer with one word: yes, no or unsure."""


@dataclass
class Window:
    person: str            # AAD id of the person Max answered
    name: str
    until: float           # clock time it closes
    answer: str            # Max's answer (for the check)


class FollowUps:
    def __init__(self, llm, limits, *, clock: Callable[[], float] = time.monotonic):
        self.llm, self.limits, self.clock = llm, limits, clock
        self.windows: dict[str, Window] = {}

    def opened(self, conversation: str, person: str, name: str, answer: str) -> None:
        """Max answered `person` in `conversation`: their next message there may be for him (for a few minutes)."""
        minutes = self.limits.get().messages.follow_up_window_min
        if minutes <= 0 or conversation.startswith("test:"):
            return
        self.windows[conversation] = Window(person, name, self.clock() + minutes * 60, answer[:1500])

    def close(self, conversation: str) -> None:
        self.windows.pop(conversation, None)

    async def decide(self, *, conversation: str, kind: str, sender: str, text: str, mentioned: bool,
                     mentions_others: bool, quotes_max: bool) -> tuple[bool, str]:
        """(answer?, why). kind: personal | channel | groupChat."""
        if kind == "personal":
            return True, "1:1 chat"
        if mentioned:
            return True, "@Max"
        if CLOSERS.match(text.strip()) or NOT_YOU.search(text):   # "Thanks!" as a quote-reply too: no new answer
            self.close(conversation)
            return False, "closing words"
        if quotes_max:
            return True, "quote-reply to Max"
        w = self.windows.get(conversation)
        if w is None:
            return False, "not for Max"
        if self.clock() > w.until:
            self.close(conversation)
            return False, "window closed (time)"
        if sender != w.person:                       # someone else joined the talk: Max steps back
            self.close(conversation)
            return False, "someone else wrote"
        if mentions_others:
            self.close(conversation)
            return False, "@mentions someone else"
        if CLOSERS.match(text.strip()) or NOT_YOU.search(text):
            self.close(conversation)
            return False, "closing words"
        if self.llm is None:
            return False, "no AI model for the check"
        try:
            reply = await self.llm.ask(CHECK_PROMPT.format(person=w.name or "the person", answer=w.answer, text=text),
                                       kind="followup_check", max_output_tokens=20)
            word = reply.text.strip().lower()
        except Exception as e:                       # can't check: stay quiet (the person can still @Max)
            log.warning("follow-up check failed: %s", e)
            return False, "check failed"
        if word.startswith("yes"):
            w.until = self.clock() + self.limits.get().messages.follow_up_window_min * 60
            return True, "follow-up (AI check: yes)"
        return False, f"AI check: {word[:10] or 'empty'}"
