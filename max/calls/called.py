"""
"Was Max called?" for one transcript line.

  needs_check(text, start_ms, name_sounds, spoke_end_ms, window_s)   cheap rule in code: worth asking the AI?
  await check(llm, [(name, text), ...], timeout_s)                    the AI's verdict: "called" | "follow_up" | None
  said_pause(text, name_sounds, pause_words, max_words)              Step 13a: "Max, pause." (code only, no AI)
  said_note(text, name_sounds, note_words)                           Step 13b: "Max, note that ..." -> the decision text
  said_catch_up(text, name_sounds, catch_up_words)                   Step 13b: "Max, what did I miss?" said aloud

The rule: the word "max" or a sound-alike from [calls] name_sounds as a whole word ("the maximum" never counts), or
any line starting within followup_window_s after Max last finished speaking. Only then one small AI check sees the
last [calls] check_lines lines and replies one word. Anything else, a failure or a time-out = not called (Max stays
quiet rather than butting in).
"""

from __future__ import annotations

import logging
import re

log = logging.getLogger("max.calls")

CHECK_PROMPT = """Decide whether the LAST line was spoken to Max, the AI teammate listening in this meeting.
People may call him "Max" or a word that sounds like it (the words were heard by a machine, so names can be misspelt).
Reply with exactly one word:
CALLED = the last line asks Max something or tells Max to do something.
FOLLOW_UP = Max just answered someone, and the last line goes on talking to Max without saying his name.
NOT_FOR_MAX = anything else: talk between the people, or "max" as an ordinary word ("the max budget", "max out").

The meeting, oldest line first; decide only about the LAST line:
{lines}"""

VERDICTS = {"CALLED": "called", "FOLLOW_UP": "follow_up", "NOT_FOR_MAX": None}


def says_name(text: str, name_sounds: list[str]) -> bool:
    words = {w.lower() for w in re.findall(r"[^\W\d_]+", text or "")}
    return any(s.lower() in words for s in name_sounds)


# Small words around a spoken pause that change nothing ("Max, pause please", "OK Max, stop listening")
PAUSE_EXTRA_WORDS = {"hey", "hi", "ok", "okay", "please", "now"}


def said_pause(text: str, name_sounds: list[str], pause_words: list[str], max_words: int) -> bool:
    """The whole sentence is Max's name + a [calls] pause_words phrase (+ polite words), at most max_words words
    (polite words not counted):
    "Max, pause." / "Max, stop listening". "Max, pause the slides" or "let's pause, Max said" are not."""
    words = [w.lower() for w in re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text or "")]
    if not words or len([w for w in words if w not in PAUSE_EXTRA_WORDS]) > max_words:   # polite words are free
        return False
    names = {s.lower() for s in name_sounds}
    if not any(w in names for w in words):
        return False
    rest = " ".join(w for w in words if w not in names and w not in PAUSE_EXTRA_WORDS)
    return rest in {" ".join(p.lower().split()) for p in pause_words}


WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")


def said_note(text: str, name_sounds: list[str], note_words: list[str]) -> str | None:
    """Step 13b, "Max, note that <decision>": the sentence STARTS with Max's name (polite words allowed around it),
    then a [calls] note_words phrase. Returns the words after the phrase as said ("" = nothing follows), or None when
    it is not a note ("Did you note that ...", "Max, notice that ...", "Max, don't note that", the name later on).
    Code only, no AI."""
    tokens = [(m.group().lower(), m.end()) for m in WORD.finditer(text or "")]
    names = {s.lower() for s in name_sounds}
    i = 0
    while i < len(tokens) and tokens[i][0] in PAUSE_EXTRA_WORDS:
        i += 1
    if i >= len(tokens) or tokens[i][0] not in names:
        return None
    i += 1
    while i < len(tokens) and tokens[i][0] in PAUSE_EXTRA_WORDS:
        i += 1
    for phrase in note_words:
        want = phrase.lower().split()
        got = [w for w, _ in tokens[i:i + len(want)]]
        if want and got == want:
            end = tokens[i + len(want) - 1][1]
            rest = text[end:].strip().lstrip(",:;-–— ").strip()
            return rest if re.search(r"\w", rest) else ""       # only punctuation ("Max, note that.") = nothing
    return None


def said_catch_up(text: str, name_sounds: list[str], catch_up_words: list[str]) -> bool:
    """Step 13b, "Max, what did I miss?" said aloud: the whole sentence is Max's name + a [calls] catch_up_words
    question (+ polite words), like said_pause. Max then only points to the chat (nothing about the meeting is said)."""
    words = [w.lower() for w in WORD.findall(text or "")]
    names = {s.lower() for s in name_sounds}
    if not any(w in names for w in words):
        return False
    rest = " ".join(w for w in words if w not in names and w not in PAUSE_EXTRA_WORDS)
    return rest in {" ".join(WORD.findall(p.lower())) for p in catch_up_words}


def needs_check(text: str, start_ms: int, name_sounds: list[str], spoke_end_ms: int | None, window_s: float) -> bool:
    if says_name(text, name_sounds):
        return True
    return spoke_end_ms is not None and 0 <= start_ms - spoke_end_ms <= window_s * 1000


def check_prompt(lines: list[tuple[str, str]]) -> str:
    return CHECK_PROMPT.format(lines="\n".join(f"{name}: {' '.join(text.split())}" for name, text in lines))


def read_verdict(reply: str) -> str | None:
    word = (reply or "").strip().strip(".`*'\"").strip().upper().replace("-", "_").replace(" ", "_")
    return VERDICTS.get(word)


async def check(llm, lines: list[tuple[str, str]], timeout_s: float) -> str | None:
    """One AI check (source calls, kind meeting_check, its own time limit). Never raises."""
    if llm is None or not lines:
        return None
    try:
        reply = await llm.ask(check_prompt(lines), kind="meeting_check", timeout_s=timeout_s)
    except Exception as e:                      # LLMError, budget, anything: not called
        log.warning("was-Max-called check failed (%s): treated as not called", type(e).__name__)
        return None
    return read_verdict(reply.text)
