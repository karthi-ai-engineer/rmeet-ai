"""Step 9 review fixes (round 1) for the slot finder: clear errors for impossible ranges, far dates, moving a
meeting without it blocking itself, the notice at the click, a 0-minute typed time, and the "tentative" label."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from max.meetings import slots as sl
from max.meetings.slots import Slot, WorkHours
from tests.unit.test_slots import EARLY_THU, FRI, LIM, THU, TOKYO, WEEKDAYS, busy, lim, local, person, t, week


# ---------------------------------------------------------------- 5. resolve_range never crashes

def test_no_day_with_room_is_a_plain_value_error_not_an_index_error():
    long_morning = lim(default_minutes=240)          # a 4 h meeting never fits in a morning (09:00-12:00)
    for r in ("today", "tomorrow", "2026-12-09", None, "next_week", "this_week"):
        with pytest.raises(ValueError, match="room"):
            sl.resolve_range(r, "morning", t(THU, "08:00"), long_morning)


def test_far_dates_are_refused_by_the_setting():
    now = t(THU, "08:00")
    assert sl.resolve_range("2027-01-29", None, now, LIM).days == (date(2027, 1, 29),)     # 57 days ahead
    with pytest.raises(ValueError, match="60 days"):
        sl.resolve_range("2027-02-05", None, now, LIM)
    with pytest.raises(ValueError, match="10 days"):
        sl.resolve_range("2026-12-15", None, now, lim(max_days_ahead=10))
    with pytest.raises(ValueError, match="days"):
        sl.resolve_range("9999-12-31", None, now, LIM)                                     # no OverflowError
    with pytest.raises(ValueError):
        sl.resolve_range("9999-12-31", None, now, lim(max_days_ahead=10_000_000))


def test_range_help_lists_exactly_what_is_accepted():
    for word in ("today", "tomorrow", "this_week", "next_week", "YYYY-MM-DD"):
        assert word in sl.RANGE_HELP
    assert "from" not in sl.RANGE_HELP and "to:" not in sl.RANGE_HELP
    with pytest.raises(ValueError, match="this_week"):
        sl.resolve_range("from:2026-12-07 to:2026-12-09", None, t(THU, "08:00"), LIM)


# ---------------------------------------------------------------- 6. moving a meeting: it doesn't block itself

def test_moving_ignores_the_meeting_being_moved_for_everyone():
    old = (t(THU, "10:00"), t(THU, "11:00"))
    a = person("a", busy(THU, "10:00", "11:00"), busy(THU, "14:00", "15:00"))
    b = person("b", busy(THU, "10:00", "11:00", "tentative"))
    found = sl.find_slots([a, b], 60, week(THU), EARLY_THU, lim(options=1, min_notice_min=0), ignore=old)
    assert found.kind == "free" and local(found.slots[0]) == "Thu 09:00-10:00"
    # a new time overlapping the old one (10:30) is fine too
    assert sl.problems_at(t(THU, "10:30"), 60, [a, b], EARLY_THU, LIM, ignore=old) == []
    assert any("a is busy" in p for p in sl.problems_at(t(THU, "10:30"), 60, [a, b], EARLY_THU, LIM))
    # ... and other meetings still count
    assert any("a is busy" in p for p in sl.problems_at(t(THU, "14:00"), 30, [a, b], EARLY_THU, LIM, ignore=old))
    slot = Slot(t(THU, "10:30"), t(THU, "11:30"))
    assert sl.still_free(slot, [a, b], ignore=old) and not sl.still_free(slot, [a, b])


# ---------------------------------------------------------------- 7. the notice at the click

def test_a_slot_that_is_now_too_soon_is_not_free():
    slot = Slot(t(THU, "10:00"), t(THU, "10:30"))
    people = [person("a")]
    assert sl.still_free(slot, people)                                       # old behaviour without now
    late = t(THU, "09:00")                                                   # 1 h before; notice is 2 h
    assert not sl.still_free(slot, people, now=late, settings=LIM)
    why = sl.now_busy(slot, people, now=late, settings=LIM)
    assert len(why) == 1 and "too soon" in why[0].lower() and "120 min" in why[0]
    assert sl.too_soon(slot.start, late, LIM) and sl.too_soon(slot.start, t(THU, "07:00"), LIM) == ""
    assert sl.still_free(slot, people, now=t(THU, "07:00"), settings=LIM)
    busy_too = [person("a", busy(THU, "10:00", "11:00"))]
    assert sl.now_busy(slot, busy_too, now=late, settings=LIM)[0] == "a"     # people first, then the reason


# ---------------------------------------------------------------- 8. a typed time needs a length

@pytest.mark.parametrize("minutes", [0, -30])
def test_a_typed_time_of_no_length_is_a_problem(minutes):
    problems = sl.problems_at(t(THU, "10:00"), minutes, [person("a")], EARLY_THU, LIM)
    assert any("1 minute" in p for p in problems)


# ---------------------------------------------------------------- 9. the kind says "tentative" when it is

def test_kind_is_tentative_when_a_picked_slot_has_tentative_people():
    a = person("a", busy(THU, "09:00", "18:00", "tentative"))
    found = sl.find_slots([a], 60, week(THU), EARLY_THU, lim(options=1, widen_days=0, tentative_is_busy=False))
    assert found.slots[0].tentative == ("a",) and found.kind == "tentative"
