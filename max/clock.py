"""
Time for Max's jobs: one Clock (now() in UTC, sleep()) and working-hours maths in the team's time zone.

  clock = Clock()                      the real time
  clock = Clock(offset_file=path)      simulator only: plus the "time travel" offset the simulator writes there
  next_local(at="09:00", now, tz)      the next 09:00 local time, as an aware UTC time (right across a DST change)
  Hours(limits.time)                   working hours and days: inside(), next_start()

Rule: times are stored and compared in UTC; days and clock times are worked out in the local time zone, then
converted. Never add timedelta(days=1) to a local time and subtract (that is 1 hour wrong across a DST change).
"""

from __future__ import annotations

import asyncio
import json
import os
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def utc(t: datetime) -> datetime:
    return t.astimezone(timezone.utc)


def iso(t: datetime) -> str:
    """How times are stored: UTC, seconds, 'Z' (sorts as text)."""
    return utc(t).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def at_local(day: date, hhmm: str | time, tz) -> datetime:
    """`day` at `hhmm` in `tz`, as an aware UTC time. A time that doesn't exist (spring forward) moves forward by the
    gap; a doubled time (autumn) is the first one."""
    t = hhmm if isinstance(hhmm, time) else time(*(int(x) for x in hhmm.split(":")))
    local = datetime.combine(day, t, tzinfo=tz)                       # fold=0: the first of a doubled time
    back = utc(local).astimezone(tz)
    if back.replace(tzinfo=None) != local.replace(tzinfo=None):      # didn't exist: the wall clock jumped over it
        local = datetime.combine(day, t) + (back.replace(tzinfo=None) - local.replace(tzinfo=None))
        return utc(local.replace(tzinfo=tz))
    return utc(local)


def next_local(at: str, now: datetime, tz) -> datetime:
    """The next `at` ("02:00") in `tz` strictly after `now`, as an aware UTC time."""
    today = now.astimezone(tz).date()
    for d in range(0, 3):
        t = at_local(today + timedelta(days=d), at, tz)
        if t > utc(now):
            return t
    raise AssertionError("unreachable")


def seconds_until(at: str, now: datetime, tz=None) -> float:
    """Seconds from `now` to the next `at` local time (right across a DST change)."""
    tz = tz or now.tzinfo or timezone.utc
    return (next_local(at, now, tz) - utc(now)).total_seconds()


class Clock:
    """Max's clock. offset_file (simulator only): {"offset_s": 3600} moves Max's time forward ("time travel"); the
    simulator writes it and uses the same offset, so both sides agree what time it is."""

    def __init__(self, offset_file: Path | str | None = None):
        self.offset_file = Path(offset_file) if offset_file else None
        self._stamp: tuple | None = None
        self._offset = 0.0

    def offset_s(self) -> float:
        if self.offset_file is None:
            return 0.0
        try:
            st = self.offset_file.stat()
            stamp = (st.st_mtime_ns, st.st_size)
        except OSError:
            self._stamp, self._offset = None, 0.0
            return 0.0
        if stamp != self._stamp:
            try:
                self._offset = float(json.loads(self.offset_file.read_text(encoding="utf-8")).get("offset_s", 0))
            except (OSError, ValueError, AttributeError):
                return self._offset                    # being written right now: the last good value
            self._stamp = stamp
        return self._offset

    def now(self) -> datetime:
        return datetime.now(timezone.utc) + timedelta(seconds=self.offset_s())

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)


def sim_clock_file() -> Path:
    """Where the simulator keeps its time-travel offset (shared with Max in simulator mode only)."""
    root = Path(__file__).resolve().parents[1]
    return Path(os.environ.get("SIM_CLOCK_FILE") or root / "data" / "sim_clock.json")


class Hours:
    """Working hours and days ([time] settings), in the team's time zone."""

    def __init__(self, time_limits):
        self.tz = ZoneInfo(time_limits.team_timezone)
        self.start, self.end, self.days = time_limits.work_start, time_limits.work_end, time_limits.days

    def inside(self, now: datetime) -> bool:
        local = now.astimezone(self.tz)
        return local.weekday() in self.days and self.start <= f"{local:%H:%M}" < self.end

    def next_start(self, now: datetime, *, after_today: bool = False) -> datetime:
        """The start of working hours at or after `now` (a work day); after_today: from tomorrow on."""
        day = now.astimezone(self.tz).date() + timedelta(days=1 if after_today else 0)
        for _ in range(15):
            if day.weekday() in self.days:
                t = at_local(day, self.start, self.tz)
                if t >= utc(now):
                    return t
            day += timedelta(days=1)
        raise ValueError("no work days set")

    def send_time(self, now: datetime) -> datetime:
        """When one of Max's own messages may go: now inside working hours, else the next start."""
        return utc(now) if self.inside(now) else self.next_start(now)

    def same_work_day(self, due: datetime, now: datetime) -> bool:
        a, b = due.astimezone(self.tz), now.astimezone(self.tz)
        return a.date() == b.date() and b.weekday() in self.days and f"{b:%H:%M}" < self.end
