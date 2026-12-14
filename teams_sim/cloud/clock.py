"""
The simulator's clock: the real time plus a "time travel" offset (simulator only), so a reminder for 9:00 tomorrow
can be checked now. The offset lives in a small file that Max reads too (max/clock.py, simulator mode only), so the
simulated Microsoft cloud and Max always agree what time it is.

  now()                      aware UTC time, offset included
  jump("hour" | "tomorrow_9" | "monday_9" | "back")   move forward (or back to the real time); returns the offset
  jump(at="2026-11-30T00:44:00Z")                      move forward to an exact moment (e.g. 16 min before a meeting)
  working_hours()                                      everyone's working hours (the [time] settings)
  brief_lead_min()                                     how long before a meeting Max posts its brief ([briefs])
"""

from __future__ import annotations

import json
import os
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
_cache: dict = {"stamp": None, "offset": 0.0, "limits": None}


def _settings():
    """Max's settings (the same limits files Max reads; re-read when they change)."""
    if _cache["limits"] is None:
        from limits import LimitsStore
        _cache["limits"] = LimitsStore()
    return _cache["limits"].get()


def _time_settings():
    return _settings().time


def brief_lead_min() -> float:
    """How long before a meeting Max posts its brief ([briefs] lead_min): "Jump to N min before" uses it + 1."""
    return _settings().briefs.lead_min


def team_time() -> tuple[ZoneInfo, time]:
    """The team's time zone and the start of working hours, from Max's [time] settings (the same limits files)."""
    t = _time_settings()
    return ZoneInfo(t.team_timezone), time(*(int(x) for x in t.work_start.split(":")))


def working_hours() -> dict:
    """Everyone's working hours in the simulated Outlook (Graph getSchedule's workingHours), from the same [time]
    settings: {"tz": ZoneInfo, "start": time, "end": time, "days": ["Mon", ...]}."""
    t = _time_settings()
    hm = lambda s: time(*(int(x) for x in s.split(":")))  # noqa: E731
    return {"tz": ZoneInfo(t.team_timezone), "start": hm(t.work_start), "end": hm(t.work_end),
            "days": t.work_days.split(",")}


def path() -> Path:
    return Path(os.environ.get("SIM_CLOCK_FILE") or ROOT / "data" / "sim_clock.json")


def offset_s() -> float:
    try:
        st = path().stat()
    except OSError:
        return 0.0
    stamp = (st.st_mtime_ns, st.st_size)
    if stamp != _cache["stamp"]:
        try:
            _cache["offset"] = float(json.loads(path().read_text(encoding="utf-8")).get("offset_s", 0))
            _cache["stamp"] = stamp
        except (OSError, ValueError, AttributeError):
            pass
    return _cache["offset"]


def now() -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=offset_s())


def set_offset(seconds: float) -> float:
    p = path()
    if not seconds and not p.exists():
        return 0.0                         # never travelled: nothing to write
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"offset_s": round(seconds, 3)}), encoding="utf-8")
    os.replace(tmp, p)
    return offset_s()


def jump(to: str | None = None, at: str | datetime | None = None) -> float:
    """Move the simulated time: +1 hour, to tomorrow or the next Monday at the start of working hours (team time,
    both from the [time] settings), back to now, or to an exact moment `at` (ISO; no zone = UTC). Time only moves
    forward (Back to now is the one way back): ValueError for a moment already past."""
    real = datetime.now(timezone.utc)
    current = real + timedelta(seconds=offset_s())
    if at is not None:
        target = at if isinstance(at, datetime) else datetime.fromisoformat(str(at).replace("Z", "+00:00"))
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        if target < current - timedelta(seconds=1):
            raise ValueError("that moment has already passed (use Back to now to return)")
        return set_offset((target - real).total_seconds())
    if to == "back":
        return set_offset(0)
    if to == "hour":
        target = current + timedelta(hours=1)
    elif to in ("tomorrow_9", "monday_9"):
        tz, start = team_time()
        day = current.astimezone(tz).date() + timedelta(days=1)
        while to == "monday_9" and day.weekday() != 0:
            day += timedelta(days=1)
        target = datetime.combine(day, start, tzinfo=tz)
    else:
        raise ValueError(f"unknown jump {to!r}")
    return set_offset((target - real).total_seconds())
