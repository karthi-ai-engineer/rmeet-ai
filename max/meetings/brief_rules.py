"""
The meeting brief's rules (Step 9; decisions 16-19). Plain code, no AI.

  should_brief(event, now, lim, company_domains, opted_out_series, bot_addresses=[max])  -> (True, "ok") or
                                                                         (False, reason); REASONS has the words
  agenda_ok(invite_text, short_lines, max_lines=3)    problems with the AI's short agenda ([] = use it)
  countdown_label(start, end, now)                    "Starts in 12 min" / "Started · Join now" / "Ended"
  cap_blocks(tasks, decisions, files, lim)            each block cut to its [briefs] cap, plus "+N more" counts
  nothing_to_say(agenda_lines, tasks, decisions, files)   True = no brief (an empty card is noise)
  series_of(event) / meeting_chat_id(join_url)        the opt-out key; the meeting chat inside a Teams join link

`event` is a Graph event (calendarView / events/{id}): isOnlineMeeting, onlineMeetingProvider, onlineMeeting.joinUrl,
isCancelled, isAllDay, showAs, sensitivity, organizer, attendees[{type, status.response, emailAddress}], start, end,
type, seriesMasterId. Rules: docs/research/step-9-brief-and-sim.md §1.3-1.5.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from urllib.parse import unquote

from max.clock import utc
from max.meetings.times import graph_time

# Outlook sensitivities that make an event private: Max keeps only its busy time, never briefs or lists it, never
# shows its title (the one place this is decided; calendar.py, digest.py and the meeting cards use it)
PRIVATE = frozenset({"private", "personal", "confidential"})

REASONS = {
    "ok": "the brief goes out now",
    "off": "meeting briefs are turned off",
    "cancelled": "the meeting is cancelled",
    "not_teams": "it isn't a Teams meeting (no meeting chat to post in)",
    "private": "it is a private event",
    "all_day": "it is an all-day event",
    "free": "it is shown as free time",
    "opted_out": "the organizer turned briefs off for this series",
    "outside": "someone outside the company is invited",
    "too_few": "fewer than 2 people are coming",
    "too_early": "it's not time yet",
    "too_late": "too little time is left before it starts",
    "started": "it has already started",
}


def meeting_chat_id(join_url: str | None) -> str | None:
    """The meeting chat id ("19:meeting_…@thread.v2") inside a Teams join link, or None."""
    m = re.search(r"19:meeting_[^@/?#]+@thread\.v2", unquote(join_url or ""))
    return m.group(0) if m else None


def series_of(event: dict) -> str | None:
    """The key for "No briefs for this series": the series master's id (None for a one-off meeting)."""
    if event.get("seriesMasterId"):
        return event["seriesMasterId"]
    return event.get("id") if event.get("type") == "seriesMaster" else None


def _address(who: dict | None) -> str:
    return ((who or {}).get("emailAddress") or {}).get("address", "").strip().lower()


def _inside(address: str, company_domains) -> bool:
    return bool(address) and address.isascii() and address.rsplit("@", 1)[-1] in {d.lower() for d in company_domains}


def should_brief(event_json: dict, now: datetime, settings, company_domains, opted_out_series,
                 bot_addresses=()) -> tuple[bool, str]:
    """Does this meeting get its brief now? -> (yes/no, reason key of REASONS). Checked every tick: "too_early"
    means later, every other "no" is final for this version of the meeting. Not checked here (the caller knows):
    nothing to say, no attendee in Max's teams, already briefed (the "done once" key)."""
    e, b = event_json, settings.briefs
    bots = {a.lower() for a in bot_addresses}
    if not b.on:
        return False, "off"
    if e.get("isCancelled"):
        return False, "cancelled"
    online = e.get("onlineMeeting") or {}
    if not (e.get("isOnlineMeeting") and e.get("onlineMeetingProvider") == "teamsForBusiness"
            and meeting_chat_id(online.get("joinUrl"))):
        return False, "not_teams"
    if (e.get("sensitivity") or "normal").lower() in PRIVATE:
        return False, "private"
    if e.get("isAllDay"):
        return False, "all_day"
    # "free" is the organizer's choice; on an attendee's copy it may only mean they haven't answered or declined
    if (e.get("showAs") or "").lower() == "free" and e.get("isOrganizer", True) is not False:
        return False, "free"
    if series_of(e) and series_of(e) in set(opted_out_series or ()):
        return False, "opted_out"

    people = [(_address(e.get("organizer")), "organizer")]
    people += [(_address(a), ((a.get("status") or {}).get("response") or "none").lower())
               for a in e.get("attendees") or [] if (a.get("type") or "required").lower() != "resource"]
    people = [(a, r) for a, r in people if a not in bots]
    if any(not _inside(a, company_domains) for a, _ in people):
        return False, "outside"
    coming = {a for a, r in people if r != "declined"}
    if len(coming) < 2:
        return False, "too_few"

    left = graph_time(e["start"]) - utc(now)
    if left <= timedelta(0):
        return False, "started"
    if left > timedelta(minutes=b.lead_min):
        return False, "too_early"
    if left < timedelta(minutes=b.min_lead_min):
        return False, "too_late"
    return True, "ok"


# ---------------------------------------------------------------- the AI's short agenda

MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december")
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SHORT_DATES = {"jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
               "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun"}
RELATIVE_DAYS = {"today", "tomorrow", "yesterday", "tonight", "weekend"}
NUMBER_WORDS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
                "twenty", "thirty", "forty", "fifty", "hundred", "thousand", "million", "billion", "dozen", "half"}
# Usual first words of an agenda line: allowed even when the invite doesn't use them (they name nothing)
COMMON_STARTS = {
    "a", "an", "the", "and", "or", "to", "for", "of", "on", "in", "with", "about", "at", "by", "from", "next", "new",
    "final", "quick", "short", "open", "other", "any", "all", "our", "team", "discuss", "discussion", "review",
    "agree", "decide", "decision", "decisions", "check", "update", "updates", "plan", "planning", "share", "confirm",
    "go", "status", "questions", "question", "wrap", "recap", "intro", "follow", "look", "demo", "feedback",
    "notes", "actions", "action", "items", "agenda", "topics", "welcome", "summary", "overview", "progress", "risks",
    "issues", "blockers", "steps", "goals", "priorities", "timeline", "results", "prepare", "walk", "talk",
    "present", "approve", "align", "ask", "brainstorm", "retro", "aob", "then", "also", "first", "last",
    "cut", "finalise", "finalize", "sign",
}

_TOKEN = re.compile(r"[^\W_](?:[\w&'’.-]*[^\W_])?")
_BULLET = re.compile(r"^\s*(?:[-–—•*·]|\d{1,2}[.)])\s+")
_TIME = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])")          # 10:00, 9:30


def _date_word(token: str) -> str | None:
    """A month, weekday or "tomorrow" in its short form ("Friday" -> "fri"), else None."""
    low = token.casefold()
    if low in RELATIVE_DAYS:
        return low
    if low in MONTHS or low in WEEKDAYS:
        if low in ("may", "march") and not token[0].isupper():
            return None                              # "may", "march" are also plain words
        return low[:3]
    if low in SHORT_DATES and token[0].isupper():
        return low[:3]
    return None


def _digits(text: str) -> set[str]:
    return {d.lstrip("0") or "0" for d in re.findall(r"\d+", text)}


def _times(text: str) -> set[str]:
    """Clock times in a text, written the same way ("9:30" and "09:30" -> "09:30")."""
    return {f"{int(h):02d}:{m}" for h, m in _TIME.findall(text)}


def _numbers(line: str) -> tuple[set[str], set[str]]:
    """(numbers, clock times) of one line, without its list number or bullet: "2. Price list at 10:00" ->
    (set(), {"10:00"}); the digits of a time are not numbers of their own."""
    line = _BULLET.sub("", line)
    return _digits(_TIME.sub(" ", line)), _times(line)


def _words(text: str) -> list[tuple[str, bool]]:
    """(token, is at the start of a sentence) for each word of one line."""
    text = _BULLET.sub("", text)
    out = []
    for m in _TOKEN.finditer(text):
        before = text[:m.start()].rstrip()
        token = re.sub(r"['’]s$", "", m.group(0))
        out.append((token, not before or before[-1] in ".!?:;"))
    return out


def agenda_ok(original_text: str, short_lines: list[str], max_lines: int = 3) -> list[str]:
    """Problems with the AI's shortened agenda: more than `max_lines` lines, or any number, time, date or name that
    is not in the invite's own text. [] = the short agenda may be used; else use the invite's own first lines.
    Known from the invite: its numbers (not its list numbers "1." / bullets, not the digits inside a time), its
    clock times exactly, month and day names written with a capital ("we may decide" doesn't make "May" known)."""
    problems = []
    lines = [ln for ln in short_lines if ln.strip()]
    if len(lines) > max_lines:
        problems.append(f"More than {max_lines} lines ({len(lines)})")
    original_tokens = [w for line in original_text.splitlines() for w, _ in _words(line)]
    original_words = {w.casefold() for w in original_tokens}
    original_dates = {d for w in original_tokens
                      if (w[0].isupper() or w.casefold() in RELATIVE_DAYS) and (d := _date_word(w))}
    original_digits, original_times = set(), set()
    for line in original_text.splitlines():
        digits, times = _numbers(line)
        original_digits |= digits
        original_times |= times
    for line in lines:
        digits, times = _numbers(line)
        for t in sorted(times - original_times):
            problems.append(f'New time "{t}" in: {line}')
        for d in sorted(digits - original_digits):
            problems.append(f'New number "{d}" in: {line}')
        for token, at_start in _words(line):
            low = token.casefold()
            date_word = _date_word(token)
            if date_word:
                if date_word not in original_dates:
                    problems.append(f'New date "{token}" in: {line}')
                continue
            if low in NUMBER_WORDS and low not in original_words:
                problems.append(f'New number "{token}" in: {line}')
                continue
            looks_like_name = any(c.isupper() for c in token) or (any(c.isdigit() for c in token)
                                                                  and any(c.isalpha() for c in token))
            if not looks_like_name or low in original_words:
                continue
            if at_start and low in COMMON_STARTS:
                continue
            problems.append(f'New name "{token}" in: {line}')
    return problems


# ---------------------------------------------------------------- the card

def countdown_label(start: datetime, end: datetime, now: datetime) -> str:
    """The brief card's live line: "Starts in N min" (rounded up), "Started · Join now", "Ended"."""
    start, end, now = utc(start), utc(end), utc(now)
    if now >= end:
        return "Ended"
    if now >= start:
        return "Started · Join now"
    return f"Starts in {math.ceil((start - now).total_seconds() / 60)} min"


def cap_blocks(tasks: list, decisions: list, files: list, settings) -> dict:
    """Each block cut to its [briefs] cap (already sorted by the caller: late first, newest first...).
    -> {"tasks": [...], "decisions": [...], "files": [...], "more": {"tasks": n, "decisions": n, "files": n}}"""
    b = settings.briefs
    caps = {"tasks": (tasks, b.max_tasks), "decisions": (decisions, b.max_decisions), "files": (files, b.max_files)}
    out = {name: list(items)[:cap] for name, (items, cap) in caps.items()}
    out["more"] = {name: max(0, len(items) - cap) for name, (items, cap) in caps.items()}
    return out


def nothing_to_say(agenda_lines: list[str], tasks: list, decisions: list, files: list) -> bool:
    """True when the brief would be empty: no agenda, no open items, no decisions, no files."""
    return not any(line.strip() for line in agenda_lines or []) and not tasks and not decisions and not files
