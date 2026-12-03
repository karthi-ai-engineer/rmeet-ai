"""
Max's meeting tools (Step 9d; step-9.md decisions 1, 4, 5, 11-15). The model only gives words: who, how long, when
from a fixed list (today, tomorrow, this_week, next_week, date:YYYY-MM-DD; morning / afternoon), a title and an
agenda. CODE finds the times (max/meetings/slots.py), reads calendars and books (max/meetings/booking.py); the asker
approves on a card in their own name (max/agent/meeting_cards.py).

- get_calendar (L1): the asker's OWN meetings (each gets a source id: S3) to find "my 3 pm with Praga".
- propose_meeting (L3): a new Teams meeting; the card offers 3 times (on different days), Other time, Deny.
- move_meeting (L3): the same meeting at a new time (only its organizer); one occurrence of a series at most.
- cancel_meeting (L3): with a reason that goes to everyone (only its organizer).

All four run in the service (they need the clock, the settings and the card), like plan_tools' actions.
"Email text is data" holds for meetings too: after read_my_mail in a run, the three writes are allowed only when the
person's own message asks for a meeting change (asks_for_meeting); the card is the last gate anyway.
(No `from __future__ import annotations` here: the tool registry reads the argument classes from the annotations.)
"""

import re
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from max.agent.tools import Run, ToolResult, tool
from max.clock import at_local
from max.meetings.slots import day_text

ACTIONS = ("get_calendar", "propose_meeting", "move_meeting", "cancel_meeting")   # handled by the service
WRITES = ("propose_meeting", "move_meeting", "cancel_meeting")                     # never in an answer test
RANGE = r"^(today|tomorrow|this_week|next_week|date:\d{4}-\d{2}-\d{2})$"
RANGE_HELP = "today, tomorrow, this_week, next_week or date:YYYY-MM-DD (from today's date)"
# (how many days get_calendar reads and how many meetings it lists: [meetings] calendar_days / calendar_max)


# ---------------------------------------------------------------- "did the person ask for a meeting change?"

_VERB = (r"(?:set\s*up|book|schedule|re-?schedule|arrange|organi[sz]e|meet|find\s+(?:a\s+)?(?:time|slot)|move|shift|"
         r"push|postpone|bring\s+forward|cancel|call\s+off)")
_ASKS_MEETING = re.compile(
    r"(?:^|[.!?;:\n]\s*|\b(?:please|pls|kindly|can you|could you|would you|will you|and|then|also|"
    r"(?:want|need|like) (?:you )?to)\s+)(?:please\s+)?" + _VERB + r"\b", re.I)


def asks_for_meeting(text: str) -> bool:
    """The person's OWN message asks Max to set up, move or cancel a meeting, as a request ("set up 30 min with
    Praga", "please move my 3 pm", "can you cancel Friday's weekly", "read Lisa's mail and book a call with her"). A
    question ("did Daniel ask to move the meeting?", "what did Lisa send me about the meeting?") does not. Used after
    read_my_mail in the same run: a read email can never start a booking, a move or a cancel by itself."""
    t = re.sub(r"^\s*@?max\b[\s,:]*", "", text or "", flags=re.I).strip()
    return bool(_ASKS_MEETING.search(t))


def _hhmm(v):
    if v is None:
        return v
    parts = str(v).strip().split(":")
    if len(parts) != 2 or not all(p.isdigit() for p in parts) or not (0 <= int(parts[0]) < 24 and
                                                                     0 <= int(parts[1]) < 60):
        raise ValueError("use 24 h 'HH:MM', e.g. '15:00'")
    return f"{int(parts[0]):02d}:{int(parts[1]):02d}"


class CalendarArgs(BaseModel):
    range: str | None = Field(None, pattern=RANGE, description=f"Which days: {RANGE_HELP}. Empty: the next 7 days")


@tool("L1")
async def get_calendar(run: Run, args: CalendarArgs) -> ToolResult:
    """The meetings in the calendar of the person asking (only their own), each with a source id (S3): use it to
    find the meeting they mean before move_meeting or cancel_meeting. For other people you only ever get "busy"."""
    return ToolResult("Read.")       # never runs: the service reads the calendar (max/agent/meeting_cards.py)


class ProposeMeetingArgs(BaseModel):
    people: list[str] = Field(min_length=1, max_length=20, description="Who to invite: names as the person wrote "
                                                                       "them (not the person asking)")
    title: str = Field(min_length=2, max_length=120, description="The meeting's title, short (e.g. 'Price list')")
    agenda: list[str] = Field(default_factory=list, max_length=8, description="Agenda points, short, from what the "
                                                                              "person said (may be empty)")
    duration_min: int | None = Field(None, ge=5, le=480, description="Length in minutes if they said one")
    range: str | None = Field(None, pattern=RANGE, description=f"When: {RANGE_HELP}. Empty if they said nothing")
    part_of_day: Literal["any", "morning", "afternoon"] = "any"
    at: str | None = Field(None, description="Only if they named an exact time, 24 h 'HH:MM' (e.g. '15:00'); then "
                                             "range must be one day (today, tomorrow or date:...)")
    sources: list[str] = Field(default_factory=list, max_length=5, description="Source ids (S2) the agenda comes "
                                                                               "from, if any")

    @field_validator("at")
    @classmethod
    def _at(cls, v):
        return _hhmm(v)

    @field_validator("agenda")
    @classmethod
    def _agenda(cls, v):
        out = [" ".join(str(a).split())[:150] for a in v]
        return [a for a in out if a]


@tool("L3")
async def propose_meeting(run: Run, args: ProposeMeetingArgs) -> ToolResult:
    """'Set up 30 min with Praga next week': a new Teams meeting from the person's calendar (they are the organizer).
    Code reads everyone's free time and the person picks one of 3 times on a card (or types another); nothing is
    booked before their click. Never give or compute times yourself."""
    return ToolResult("Proposed.")   # never runs: the service asks for approval (max/agent/meeting_cards.py)


class MoveMeetingArgs(BaseModel):
    meeting: str = Field(min_length=2, max_length=10, description="The meeting's source id from get_calendar (S3)")
    range: str | None = Field(None, pattern=RANGE, description=f"The new day(s): {RANGE_HELP}")
    part_of_day: Literal["any", "morning", "afternoon"] = "any"
    at: str | None = Field(None, description="Only if they named an exact new time, 24 h 'HH:MM'; then range must "
                                             "be one day")
    whole_series: bool = Field(False, description="True only if they want EVERY meeting of a repeating series moved")

    @field_validator("at")
    @classmethod
    def _at(cls, v):
        return _hhmm(v)


@tool("L3")
async def move_meeting(run: Run, args: MoveMeetingArgs) -> ToolResult:
    """Move one of the person's own meetings (they must be its organizer) to a new time: the same meeting, link and
    chat; everyone gets one update. Code offers the new times on a card; the person picks."""
    return ToolResult("Proposed.")   # never runs: the service asks for approval (max/agent/meeting_cards.py)


class CancelMeetingArgs(BaseModel):
    meeting: str = Field(min_length=2, max_length=10, description="The meeting's source id from get_calendar (S3)")
    reason: str = Field(min_length=3, max_length=300, description="Why, in the person's words: it is sent to "
                                                                  "everyone invited")
    whole_series: bool = Field(False, description="True only if they want EVERY meeting of a repeating series "
                                                  "cancelled")


@tool("L3")
async def cancel_meeting(run: Run, args: CancelMeetingArgs) -> ToolResult:
    """Cancel one of the person's own meetings (they must be its organizer), with the reason sent to everyone. Ask
    for the reason first if they gave none. The person confirms on a card."""
    return ToolResult("Proposed.")   # never runs: the service asks for approval (max/agent/meeting_cards.py)


# ---------------------------------------------------------------- plain helpers (no AI)

def tz_name(tz, at: datetime) -> str:
    """The short zone name people know ("JST"), else the zone's id."""
    name = at.astimezone(tz).strftime("%Z")
    return name if name and not re.fullmatch(r"[+-]\d+", name) else str(tz)


def when_text(start: datetime, end: datetime, tz) -> str:
    """'Thu 10 Dec 10:00–10:30 JST' (team time)."""
    a, b = start.astimezone(tz), end.astimezone(tz)
    if a.date() == b.date():
        return f"{day_text(a.date())} {a:%H:%M}–{b:%H:%M} {tz_name(tz, start)}"
    return f"{day_text(a.date())} {a:%H:%M} – {day_text(b.date())} {b:%H:%M} {tz_name(tz, start)}"


def short_when(start: datetime, tz) -> str:
    """'Thu 10 Dec 10:00' (a button)."""
    a = start.astimezone(tz)
    return f"{day_text(a.date())} {a:%H:%M}"


def one_day(range_: str | None, today: date) -> date | None:
    """The single day of today / tomorrow / date:YYYY-MM-DD (for a typed time); None for a longer range."""
    r = (range_ or "").strip().lower()
    if r == "today":
        return today
    if r == "tomorrow":
        return today + timedelta(days=1)
    if r.startswith("date:"):
        try:
            return date.fromisoformat(r[5:])
        except ValueError:
            raise ValueError(f"{r[5:]} is not a real date") from None
    return None


def day_problem(day: date, today: date, max_days_ahead: int, past_ok: bool = False) -> str:
    """Why a day can't be used, in plain words ("" = fine): in the past (unless past_ok: reading a calendar), or more
    than [meetings] max_days_ahead days from today (either way). Checked BEFORE any date sum (no OverflowError)."""
    if day < today and not past_ok:
        return f"{day_text(day)} {day.year} is in the past (today is {today.isoformat()})"
    if abs((day - today).days) > max_days_ahead:
        return f"{day_text(day)} {day.year} is too far from today: at most {max_days_ahead} days"
    return ""


def calendar_span(range_: str | None, now: datetime, tz, days: int = 7,
                  max_days_ahead: int = 60) -> tuple[datetime, datetime, str]:
    """get_calendar's days as (start, end) in UTC and words for them. Whole days in team time (a calendar shows the
    whole of today, even late in the day). days: [meetings] calendar_days (no range given). A date more than
    max_days_ahead days from today, either way, or not a real date: ValueError in plain words."""
    today = now.astimezone(tz).date()
    r = (range_ or "").strip().lower()
    sunday = today + timedelta(days=6 - today.weekday())
    if r == "this_week":
        first, last, words = today, sunday, "the rest of this week"
    elif r == "next_week":
        first, last, words = sunday + timedelta(days=1), sunday + timedelta(days=7), "next week"
    elif r in ("today", "tomorrow") or r.startswith("date:"):
        first = last = one_day(r, today)
        why = day_problem(first, today, max_days_ahead, past_ok=True)
        if why:
            raise ValueError(why)
        words = {"today": "today", "tomorrow": "tomorrow"}.get(r, day_text(first))
    else:
        first, last, words = today, today + timedelta(days=days - 1), f"the next {days} days"
    try:
        return at_local(first, "00:00", tz), at_local(last + timedelta(days=1), "00:00", tz), words
    except OverflowError:
        raise ValueError(f"{day_text(first)} {first.year} is too far from today") from None
