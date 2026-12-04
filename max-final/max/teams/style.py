"""
Emoji off (Step 10, the setup page's [style] emoji = false): everything Max sends loses its emoji at the sending edge,
answers and card texts alike. Teams' own 👍/👎 feedback buttons are not Max's text and stay.

  if not limits.get().style.emoji: no_emoji(activity)

What stays: text symbols (© ® ™ ‼ ⁉ ℹ, unless written as emoji with U+FE0F), arrows (→), ticks (✓ ✗), bullets,
numbers, quotes, and code (`inline` and ``` blocks are never touched). A space next to a removed emoji goes only where
two would be left ("Done ✅ now" → "Done now", "✅ Done" → "Done"); other spaces are never changed.
"""

from __future__ import annotations

import re

_PICTURE = "[\U0001F000-\U0001FAFF☀-✒✔✕✖✘-➿⬀-⯿⌚⌛⏩-⏺Ⓜ〰〽㊗㊙]"   # emoji by default
_TEXT_AS_EMOJI = "[©®‼⁉™ℹ]️"                                     # text symbols, only when shown as emoji
_KEYCAP = "[0-9#*]️?⃣"                                         # 1️⃣
_JOINERS = "[︎️‍\U0001F3FB-\U0001F3FF\U000E0020-\U000E007F]*"   # variation, joiner, skin tone, tags
EMOJI = re.compile(f"(?:(?:{_KEYCAP}|{_TEXT_AS_EMOJI}|{_PICTURE}){_JOINERS})+")
CODE = re.compile(r"```.*?(?:```|$)|`[^`\n]*`", re.S)       # code blocks and inline code: never changed
CARD_TEXT = {"text", "title", "placeholder", "label", "altText", "fallbackText", "value", "speak"}


def strip_emoji(text: str) -> str:
    if not text:
        return text
    out, pos = "", 0
    code = [(m.start(), m.end()) for m in CODE.finditer(text)] + [(len(text), len(text))]
    for code_start, code_end in code:
        for m in EMOJI.finditer(text, pos, code_start):
            out += text[pos:m.start()]
            pos = m.end()
            before = out[-1] if out else "\n"
            after = text[pos] if pos < len(text) else "\n"
            if before in " \t\n" and after in " \t":
                pos += 1                                  # "Done ✅ now" / "✅ Done": one space, not two
            elif before in " \t" and (after == "\n" or after in ".,;:!?)"):
                out = out[:-1]                            # "Done ✅." → "Done."
        out += text[pos:code_end]                         # the rest, then the code as it is
        pos = code_end
    return out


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
