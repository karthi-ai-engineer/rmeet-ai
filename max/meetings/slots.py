"""
Finding a free time for a meeting (Step 9; decision 11). Plain code, no AI: the AI only fills who, how long and
when (from a fixed list); this code reads everyone's free/busy and picks the times.

  people = parse_schedule(graph_json)                     the Graph getSchedule answer -> one Schedule per person
  window = resolve_range("this_week", "morning", now, lim)  which team-time days (and part of the day) to look at
                                                            (RANGE_HELP: exactly the words it accepts)
  found  = find_slots(people, 30, window, now, lim)       up to [meetings] options times, best first per day
  still_free(slot, people, now=, settings=) / now_busy(…)  the check again at the click (decision 13)
  problems_at(start, 30, people, now, lim)                what breaks at a time the person typed ("Other time")
  ignore=(old_start, old_end)                             (find_slots, problems_at, still_free, now_busy) moving a
                                                          meeting: its own busy blocks don't count, for everyone

Rules (docs/research/step-9-scheduling.md §1, §4):
- hard: start on the step (:00 / :30 team time), at least min_notice_min from now, inside the window's hours, not
  across lunch (when protected), inside EVERY person's working hours (their own zone; none known: [time]), nobody
  busy or out of office. Tentative counts as busy unless the setting says otherwise; if nothing fits, a second pass
  allows it and the slot says who is tentative.
- ranking: fewest tentative, soonest day, fewest back-to-back (a meeting ending at the start or starting at the end),
  earliest. The best slot of each day first, so people get a real choice; then the next best.
- nothing at all: widen once by widen_days work days; still nothing: the "least bad" times with WHO is busy.
Other people's meeting titles are never read into these objects: only times and "busy".
Times are UTC in and out; days and clock times are worked out in the team's zone with max.clock.at_local.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from max.clock import at_local, utc
from max.meetings.times import graph_time, zone

PARTS = ("any", "morning", "afternoon")
RANGE_HELP = "use today, tomorrow, this_week, next_week, a date YYYY-MM-DD, or none (the next work days)"
BLOCKING = {"busy": "busy", "tentative": "tentative", "oof": "oof", "unknown": "busy"}   # free, workingElsewhere: free
WORST = {"tentative": 1, "busy": 2, "oof": 3}         # two blocks overlap a slot: the worse one counts
GRAPH_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


@dataclass(frozen=True)
class Busy:
    """One busy block of a person: UTC times and a status ("busy" | "tentative" | "oof"). No title, ever."""
    start: datetime
    end: datetime
    status: str = "busy"


@dataclass(frozen=True)
class WorkHours:
    """A person's working hours: days (Mon = 0), "HH:MM" start and end, in their own time zone."""
    days: frozenset
    start: str
    end: str
    tz: ZoneInfo


@dataclass(frozen=True)
class Schedule:
    """One person's free/busy. hours None = the team's [time]; problem = the calendar couldn't be read."""
    person: str
    busy: tuple = ()
    hours: WorkHours | None = None
    problem: str | None = None


@dataclass(frozen=True)
class Window:
    """Where to look: team-time work days in order, and "any" | "morning" | "afternoon". note = what to tell the
    person when the request was moved ("This week is full; looking at next week.")."""
    days: tuple
    part_of_day: str = "any"
    note: str = ""


@dataclass(frozen=True)
class Slot:
    """A time to offer (UTC). tentative / back_to_back / busy / away: the people concerned (busy and away only on
    "least bad" slots; away = out of office)."""
    start: datetime
    end: datetime
    tentative: tuple = ()
    back_to_back: tuple = ()
    busy: tuple = ()
    away: tuple = ()


@dataclass(frozen=True)
class Found:
    """kind: "free" (nobody busy), "tentative" (only with tentative people), "least_bad" (someone is busy: say who,
    never book without the asker choosing it) or "none". widened: the window was made longer once (window = the one
    searched). unknown: people whose calendar couldn't be read (their working hours = [time])."""
    slots: tuple
    kind: str
    widened: bool
    window: Window
    unknown: tuple = field(default=())


# ---------------------------------------------------------------- reading getSchedule

def _hhmm(graph_time_of_day: str) -> str:
    return graph_time_of_day[:5]                    # "08:00:00.0000000" -> "08:00"


def _hours(w: dict | None) -> WorkHours | None:
    if not w:
        return None
    tz = zone((w.get("timeZone") or {}).get("name"))
    days = frozenset(GRAPH_DAYS.index(d.lower()) for d in w.get("daysOfWeek") or [] if d.lower() in GRAPH_DAYS)
    if tz is None or not days or not w.get("startTime") or not w.get("endTime"):
        return None                                 # unknown or custom zone: fall back to the team's [time]
    return WorkHours(days, _hhmm(w["startTime"]), _hhmm(w["endTime"]), tz)


def parse_schedule(graph_json: dict | list) -> list[Schedule]:
    """The Graph `POST /users/{id}/calendar/getSchedule` answer ({"value": [scheduleInformation...]}) as Schedules.
    Uses scheduleItems (status free / tentative / busy / oof / workingElsewhere) and workingHours; subjects and
    locations are dropped here. A person Graph couldn't read comes back with `problem` set."""
    items = graph_json.get("value", []) if isinstance(graph_json, dict) else graph_json
    out = []
    for s in items:
        person = (s.get("scheduleId") or "").strip().lower()
        if s.get("error"):
            err = s["error"]
            out.append(Schedule(person, problem=err.get("message") or err.get("responseCode") or "can't be read"))
            continue
        busy = []
        for i in s.get("scheduleItems") or []:
            status = (i.get("status") or "busy").lower()           # free, workingelsewhere: not in the way
            if status in BLOCKING:
                busy.append(Busy(graph_time(i["start"]), graph_time(i["end"]), BLOCKING[status]))
        busy.sort(key=lambda b: (b.start, b.end))
        out.append(Schedule(person, tuple(busy), _hours(s.get("workingHours"))))
    return out


# ---------------------------------------------------------------- the window

def _team(settings) -> ZoneInfo:
    return ZoneInfo(settings.time.team_timezone)


def day_text(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"                 # "Mon 7 Dec"


def _part_hours(day: date, part: str, settings) -> tuple[str, str]:
    """The team-time hours of one day for "any" | "morning" | "afternoon"."""
    start, end = settings.time.work_start, settings.time.work_end
    lunch = settings.meetings.lunch or "12:00-12:00"
    if part == "morning":
        return start, min(end, lunch[:5])
    if part == "afternoon":
        return max(start, lunch[6:]), end
    return start, end


def _has_time(day: date, part: str, now: datetime, settings) -> bool:
    """A work day with room for a default-length meeting after now + notice (inside the part of the day)."""
    if day.weekday() not in settings.time.days:
        return False
    tz = _team(settings)
    a, b = _part_hours(day, part, settings)
    earliest = max(at_local(day, a, tz), utc(now) + timedelta(minutes=settings.meetings.min_notice_min))
    return at_local(day, b, tz) - earliest >= timedelta(minutes=settings.meetings.default_minutes)


def _work_days_from(day: date, n: int, settings, part: str, now: datetime) -> tuple:
    """The next `n` work days with time left, starting at `day`."""
    out = []
    for _ in range(n * 7 + 14):
        if len(out) == n:
            break
        if _has_time(day, part, now, settings):
            out.append(day)
        day += timedelta(days=1)
    return tuple(out)


def resolve_range(range: str | None, part_of_day: str | None, now: datetime, settings) -> Window:
    """The AI's `range` and `part_of_day` (morning, afternoon, any; none = any) as team-time work days. `range`:
    today, tomorrow, this_week, next_week, a date YYYY-MM-DD (also written date:YYYY-MM-DD), or none / any / empty
    (the next [meetings] default_days work days). Nothing else: no "from … to …" ranges. A day without time left,
    or not a work day, moves on to the next work day and the note says so. Raises ValueError, in plain words, for
    anything else: an unknown word, a past date, a date more than [meetings] max_days_ahead days ahead, or no work
    day in reach with room for a meeting."""
    part = (part_of_day or "any").strip().lower()
    if part not in PARTS:
        raise ValueError(f"part of day {part_of_day!r}: use morning, afternoon or any")
    today = utc(now).astimezone(_team(settings)).date()
    r = (range or "").strip().lower()
    r = r[5:] if r.startswith("date:") else r

    def days_with_time(first: date, last: date) -> tuple:     # (`range` is the parameter here, not the builtin)
        out, d = [], first
        while d <= last:
            if _has_time(d, part, now, settings):
                out.append(d)
            d += timedelta(days=1)
        return tuple(out)

    def found(days: tuple, note: str = "") -> Window:
        if not days:
            when = "" if part == "any" else f" in the {part}"
            raise ValueError(f"No work day in reach has room for a {settings.meetings.default_minutes}-min meeting"
                             f"{when}; try another day or part of the day")
        return Window(days, part, note)

    sunday = today + timedelta(days=6 - today.weekday())
    if r in ("", "none", "any"):
        return found(_work_days_from(today, settings.meetings.default_days, settings, part, now))
    if r == "next_week":
        return found(days_with_time(sunday + timedelta(days=1), sunday + timedelta(days=7)))
    if r == "this_week":
        days = days_with_time(today, sunday)
        if days:
            return Window(days, part)
        return found(days_with_time(sunday + timedelta(days=1), sunday + timedelta(days=7)),
                     "This week is full; looking at next week.")
    if r in ("today", "tomorrow"):
        day, name = (today, "Today") if r == "today" else (today + timedelta(days=1), "Tomorrow")
    else:
        try:
            day = date.fromisoformat(r)
        except ValueError:
            raise ValueError(f"unknown range {range!r}: {RANGE_HELP}") from None
        if day < today:
            raise ValueError(f"{day_text(day)} is in the past")
        ahead = settings.meetings.max_days_ahead
        if (day - today).days > ahead or day > date.max - timedelta(days=400):
            raise ValueError(f"{day_text(day)} {day.year} is too far ahead: at most {ahead} days from today")
        name = day_text(day)
    if _has_time(day, part, now, settings):
        return Window((day,), part)
    instead = found(_work_days_from(day + timedelta(days=1), 1, settings, part, now)).days
    if day.weekday() not in settings.time.days:
        why = f"{name} ({day_text(day)}) is not a work day" if name in ("Today", "Tomorrow") else \
              f"{name} is not a work day"
    else:
        why = f"No time left {'today' if day == today else 'on ' + day_text(day)}"
    return Window(instead, part, f"{why}; looking at {day_text(instead[0])}.")


def _widen(window: Window, n: int, now: datetime, settings) -> Window:
    start = window.days[-1] + timedelta(days=1) if window.days else utc(now).astimezone(_team(settings)).date()
    return Window(window.days + _work_days_from(start, n, settings, window.part_of_day, now),
                  window.part_of_day, window.note)


# ---------------------------------------------------------------- one time, everyone

def _inside_hours(start: datetime, end: datetime, hours: WorkHours | None, settings) -> bool:
    if hours is None:
        hours = WorkHours(frozenset(settings.time.days), settings.time.work_start, settings.time.work_end,
                          _team(settings))
    day = start.astimezone(hours.tz).date()
    if day.weekday() not in hours.days:
        return False
    a = at_local(day, hours.start, hours.tz)
    b = at_local(day if hours.end > hours.start else day + timedelta(days=1), hours.end, hours.tz)
    return a <= start and end <= b


@dataclass
class _Look:
    outside: list = field(default_factory=list)      # outside their working hours
    busy: list = field(default_factory=list)
    away: list = field(default_factory=list)          # out of office
    tentative: list = field(default_factory=list)
    back_to_back: list = field(default_factory=list)


def _look(start: datetime, end: datetime, people: list[Schedule], settings) -> _Look:
    look = _Look()
    for p in people:
        if not _inside_hours(start, end, p.hours, settings):
            look.outside.append(p.person)
        if p.problem:
            continue
        status, touching = None, False
        for b in p.busy:
            if b.start < end and b.end > start:
                if status is None or WORST[b.status] > WORST[status]:
                    status = b.status
            elif b.end == start or b.start == end:
                touching = True
        if status == "oof":
            look.away.append(p.person)
        elif status == "busy":
            look.busy.append(p.person)
        elif status == "tentative":
            look.tentative.append(p.person)
        if touching and status is None:
            look.back_to_back.append(p.person)
    return look


def _crosses_lunch(start: datetime, end: datetime, settings) -> bool:
    lunch = settings.meetings.lunch
    if not (lunch and settings.meetings.lunch_protected):
        return False
    tz = _team(settings)
    day = start.astimezone(tz).date()
    return start < at_local(day, lunch[6:], tz) and end > at_local(day, lunch[:5], tz)


def _candidates(window: Window, minutes: int, now: datetime, settings):
    """Every start on the step inside the window's hours, after now + notice, not across lunch."""
    tz, step = _team(settings), settings.meetings.slot_step_min
    earliest = utc(now) + timedelta(minutes=settings.meetings.min_notice_min)
    for day in window.days:
        a, b = _part_hours(day, window.part_of_day, settings)
        day_start, day_end = at_local(day, a, tz), at_local(day, b, tz)
        m = math.ceil((int(a[:2]) * 60 + int(a[3:])) / step) * step
        while m < 24 * 60:
            start = at_local(day, f"{m // 60:02d}:{m % 60:02d}", tz)
            end = start + timedelta(minutes=minutes)
            m += step
            if end > day_end:
                break
            if start >= day_start and start >= earliest and not _crosses_lunch(start, end, settings):
                yield start, end


# ---------------------------------------------------------------- finding

def _pick(slots: list[Slot], n: int, key, tz) -> list[Slot]:
    """The best slot of each day (in key order) up to n, then the next best; returned soonest first."""
    ranked = sorted(slots, key=key)
    picked, days = [], set()
    for s in ranked:
        d = s.start.astimezone(tz).date()
        if d not in days and len(picked) < n:
            picked.append(s)
            days.add(d)
    for s in ranked:
        if len(picked) >= n:
            break
        if s not in picked:
            picked.append(s)
    return sorted(picked, key=lambda s: s.start)


def _search(people, minutes, window, now, settings, allow_tentative: bool) -> list[Slot]:
    out = []
    for start, end in _candidates(window, minutes, now, settings):
        look = _look(start, end, people, settings)
        if look.outside or look.busy or look.away or (look.tentative and not allow_tentative):
            continue
        out.append(Slot(start, end, tuple(look.tentative), tuple(look.back_to_back)))
    return out


def _rank(tz):
    """Fewest tentative, soonest day, fewest back-to-back, earliest."""
    def key(s: Slot):
        return len(s.tentative), s.start.astimezone(tz).date(), len(s.back_to_back), s.start
    return key


def _bad(s: Slot) -> int:
    return len(s.busy) + len(s.away)


def _least_bad(people, minutes, window, now, settings) -> list[Slot]:
    """Times inside everyone's working hours with the fewest people busy (on different days when possible)."""
    out = []
    for start, end in _candidates(window, minutes, now, settings):
        look = _look(start, end, people, settings)
        if not look.outside:
            out.append(Slot(start, end, tuple(look.tentative), tuple(look.back_to_back), tuple(look.busy),
                            tuple(look.away)))
    if not out:
        return []
    tz, rank = _team(settings), _rank(_team(settings))

    def key(s: Slot):
        return (_bad(s),) + rank(s)

    fewest = min(_bad(s) for s in out)
    picked = _pick([s for s in out if _bad(s) == fewest], settings.meetings.options, key, tz)
    rest = [s for s in sorted(out, key=key) if s not in picked]
    return sorted(picked + rest[:settings.meetings.options - len(picked)], key=lambda s: s.start)


def _without(people: list[Schedule], ignore) -> list[Schedule]:
    """Moving a meeting: drop every busy block at exactly its old time (start, end), for everyone, so the meeting
    never blocks itself (also when the new time overlaps the old one). ignore None = nothing dropped."""
    if not ignore:
        return list(people)
    a, b = utc(ignore[0]), utc(ignore[1])
    return [Schedule(p.person, tuple(x for x in p.busy if not (x.start == a and x.end == b)), p.hours, p.problem)
            for p in people]


def find_slots(people_schedules: list[Schedule], duration_min: int | None, window: Window, now: datetime,
               settings, ignore: tuple | None = None) -> Found:
    """Up to [meetings] options times when everyone can meet (people include the asker). duration_min None = the
    default length. ignore = (start, end) of the meeting being moved (see _without). Raises ValueError for more
    than max_people people or a length that isn't positive. kind "tentative" whenever an offered time has someone
    tentative (also when the setting counts tentative as free)."""
    m = settings.meetings
    minutes = m.default_minutes if duration_min is None else int(duration_min)
    if minutes <= 0:
        raise ValueError("a meeting needs a length of at least 1 minute")
    if len(people_schedules) > m.max_people:
        raise ValueError(f"at most {m.max_people} people in one meeting (asked: {len(people_schedules)} people)")
    people_schedules = _without(people_schedules, ignore)
    tz = _team(settings)
    key = _rank(tz)
    unknown = tuple(p.person for p in people_schedules if p.problem)

    windows = [(window, False)]
    if m.widen_days > 0:
        windows.append((_widen(window, m.widen_days, now, settings), True))
    for w, widened in windows:
        for allow in ([not m.tentative_is_busy] + ([True] if m.tentative_is_busy else [])):
            slots = _search(people_schedules, minutes, w, now, settings, allow)
            if slots:
                picked = tuple(_pick(slots, m.options, key, tz))
                kind = "tentative" if any(s.tentative for s in picked) else "free"
                return Found(picked, kind, widened, w, unknown)
    w, widened = windows[-1]
    slots = _least_bad(people_schedules, minutes, w, now, settings)
    return Found(tuple(slots), "least_bad" if slots else "none", widened, w, unknown)


# ---------------------------------------------------------------- checking one time

def too_soon(start: datetime, now: datetime, settings) -> str:
    """Why a start time is now too soon, in plain words ("" = it isn't): before now + [meetings] min_notice_min."""
    notice = settings.meetings.min_notice_min
    if utc(start) < utc(now) + timedelta(minutes=notice):
        return f"That time is too soon now: the earliest is {notice} min from now"
    return ""


def now_busy(slot: Slot, people_schedules: list[Schedule], tentative_is_busy: bool = True,
             now: datetime | None = None, settings=None, ignore: tuple | None = None) -> list[str]:
    """Who is in the way of `slot` now (fresh free/busy, at the click). People already shown as busy, away or
    tentative on the slot don't count again. With `now` and `settings`: a slot now too soon adds one plain sentence
    after the people (too_soon). ignore: see find_slots. [] = still free."""
    look = _Look()
    for p in _without(people_schedules, ignore):
        if p.problem:
            continue
        statuses = {b.status for b in p.busy if b.start < slot.end and b.end > slot.start}
        known = p.person in slot.busy or p.person in slot.away
        if statuses & {"busy", "oof"} and not known:
            look.busy.append(p.person)
        elif "tentative" in statuses and tentative_is_busy and not known and p.person not in slot.tentative:
            look.busy.append(p.person)
    if now is not None and settings is not None:
        why = too_soon(slot.start, now, settings)
        if why:
            look.busy.append(why)
    return look.busy


def still_free(slot: Slot, people_schedules: list[Schedule], tentative_is_busy: bool = True,
               now: datetime | None = None, settings=None, ignore: tuple | None = None) -> bool:
    """True if nobody new is busy at `slot` (the check again right before booking) and, with `now` and
    `settings`, it still starts at least [meetings] min_notice_min from now."""
    return not now_busy(slot, people_schedules, tentative_is_busy, now, settings, ignore)


def problems_at(start: datetime, duration_min: int, people_schedules: list[Schedule], now: datetime,
                settings, ignore: tuple | None = None) -> list[str]:
    """What breaks at a time the person typed ("Thursday 4 pm"), in plain words. [] = it fits. Not checked: the
    step (a typed 16:10 is fine). ignore: see find_slots."""
    if duration_min is None or duration_min < 1:
        return ["A meeting needs a length of at least 1 minute"]
    people_schedules = _without(people_schedules, ignore)
    tz = _team(settings)
    start = utc(start)
    end = start + timedelta(minutes=duration_min)
    day = start.astimezone(tz).date()
    out = []
    if start < utc(now) + timedelta(minutes=settings.meetings.min_notice_min):
        out.append(f"That's too soon: the earliest is {settings.meetings.min_notice_min} min from now")
    if day.weekday() not in settings.time.days:
        out.append(f"{day_text(day)} is not a work day")
    if _crosses_lunch(start, end, settings):
        out.append(f"It goes into lunch ({settings.meetings.lunch})")
    look = _look(start, end, people_schedules, settings)
    out += [f"It's outside {p}'s working hours" for p in look.outside]
    out += [f"{p} is busy then" for p in look.busy]
    out += [f"{p} is out of office then" for p in look.away]
    if settings.meetings.tentative_is_busy:
        out += [f"{p} has a tentative meeting then" for p in look.tentative]
    return out
