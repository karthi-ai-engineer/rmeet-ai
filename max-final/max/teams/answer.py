"""
An answer as a Teams message (08-personality.md Part 2, 09-cards.md): the text with numbered markers [1] [2], Teams'
own citations (title, where, a short quote, a link to the exact spot), the "AI generated" label and Teams' 👍/👎.

  activity = answer_activity(text, citations)       # a Teams SDK MessageActivityInput
"""

from __future__ import annotations

from dataclasses import dataclass, field

from microsoft_teams.api import Attachment, MessageActivityInput, TypingActivityInput
from microsoft_teams.api.models.entity.citation_entity import CitationAppearance

from max.teams.cards import CARD

# Teams' limits for citations (Bot Framework citation entity, checked 30 Nov 2026)
MAX_CITATIONS = 20
NAME_CHARS = 80
ABSTRACT_CHARS = 160
KEYWORD_CHARS = 28
KEYWORDS = 3


@dataclass
class Citation:
    position: int
    title: str
    quote: str
    url: str
    keywords: list[str] = field(default_factory=list)


def _cut(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def answer_activity(text: str, citations: list[Citation], *, feedback: bool = True) -> MessageActivityInput:
    msg = MessageActivityInput(text=text).add_ai_generated()
    for c in citations[:MAX_CITATIONS]:
        msg.add_citation(c.position, CitationAppearance(
            name=_cut(c.title, NAME_CHARS), abstract=_cut(c.quote, ABSTRACT_CHARS) or _cut(c.title, ABSTRACT_CHARS),
            url=c.url or None, keywords=[_cut(k, KEYWORD_CHARS) for k in c.keywords if k][:KEYWORDS] or None))
    if feedback:
        msg.add_feedback("custom")      # Max's own form: a 👎 can become a lesson (message/fetchTask, Step 7b)
    return msg


def plain_activity(text: str) -> MessageActivityInput:
    """A short notice from Max (queue note, error): no citations, no 👍/👎."""
    return MessageActivityInput(text=text)


def typing_activity() -> TypingActivityInput:
    return TypingActivityInput()


def card_activity(card: dict, text: str = "") -> MessageActivityInput:
    """A message that is (mostly) a card: Max's run cards (Working + Stop, Continue?, approvals)."""
    msg = MessageActivityInput(text=text) if text else MessageActivityInput()
    return msg.add_attachments(Attachment(content_type=CARD, content=card))
