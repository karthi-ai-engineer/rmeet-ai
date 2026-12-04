"""
Emoji off (Step 10, the setup page's [style] emoji = false): everything Max sends loses its emoji at the sending edge,
answers and card texts alike. Teams' own 👍/👎 feedback buttons are not Max's text and stay.

  if not limits.get().style.emoji: no_emoji(activity)
"""

from __future__ import annotations

import re

# pictographs, symbols and their joiners / variation selectors; arrows (→), ticks (✓ ✗) and bullets stay: they are text
EMOJI = re.compile(
    "(?:[\U0001F000-\U0001FAFF☀-✒✔✕✖✘-➿⬀-⯿⌚⌛⏩-⏺"
    "Ⓜ〰〽㊗㊙©®‼⁉™ℹ]"
    "[️‍\U0001F3FB-\U0001F3FF]*)+[ \t]?")
CARD_TEXT = {"text", "title", "placeholder", "label", "altText", "fallbackText", "value", "speak"}


def strip_emoji(text: str) -> str:
    if not text:
        return text
    out = EMOJI.sub("", text)
    return re.sub(r"(?<=\S)  +(?=\S)", " ", out)


def strip_card(node):
    """A card's JSON without emoji in what people read (ids, verbs and data stay)."""
    if isinstance(node, list):
        return [strip_card(n) for n in node]
    if isinstance(node, dict):
        return {k: (strip_emoji(v) if k in CARD_TEXT and isinstance(v, str) else
                    v if k in ("data", "id", "verb", "url") else strip_card(v)) for k, v in node.items()}
    return node


def no_emoji(activity):
    """The activity as sent with emoji off (changed in place, also returned)."""
    if getattr(activity, "text", None):
        activity.text = strip_emoji(activity.text)
    for a in getattr(activity, "attachments", None) or []:
        if isinstance(getattr(a, "content", None), dict):
            a.content = strip_card(a.content)
    return activity
