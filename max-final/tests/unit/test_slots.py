"""Step 9b: finding a free time in code (no AI). Team time is Tokyo; 3 Dec 2026 is a Thursday."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from limits import LimitsStore
from max.clock import at_local
from max.meetings import slots as sl
from max.meetings.slots import Busy, Schedule, Slot, Window, WorkHours

TOKYO = ZoneInfo("Asia/Tokyo")
BERLIN = ZoneInfo("Europe/Berlin")
LIM = LimitsStore(user_file=None).get()
WEEKDAYS = frozenset(range(5))


def lim(**meetings):
    return LIM.model_copy(update={"meetings": LIM.meetings.model_copy(update=meetings)})


def t(day: str, hhmm: str, tz=TOKYO) -> datetime:
    return at_local(date.fromisoformat(day), hhmm, tz)


def busy(day, a, b, status="busy"):
    return Busy(t(day, a), t(day, b), status)


def person(name, *items, hours=None):
    return Schedule(name, tuple(items), hours)


def local(s: Slot) -> str:
    return f"{s.start.astimezone(TOKYO):%a %H:%M}-{s.end.astimezone(TOKYO):%H:%M}"


def week(*days):
    return Window(tuple(date.fromisoformat(d) for d in days))


THU, FRI, MON, TUE = "2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08"
EARLY_THU = t(THU, "06:00")          # before work: the whole Thursday is open (notice 2 h)


# ---------------------------------------------------------------- resolve_range

def test_today_tomorrow_next_week_and_a_date():
    now = t(THU, "08:00")
    assert sl.resolve_range("today", None, now, LIM).days == (date(2026, 12, 3),)
    assert sl.resolve_range("tomorrow", "any", now, LIM).days == (date(2026, 12, 4),)
    assert sl.resolve_range("next_week", None, now, LIM).days == tuple(date(2026, 12, d) for d in range(7, 12))
    assert sl.resolve_range("2026-12-09", "morning", now, LIM).days == (date(2026, 12, 9),)
    assert sl.resolve_range("date:2026-12-09", None, now, LIM).days == (date(2026, 12, 9),)


def test_no_range_means_the_next_default_days_work_days():
    w = sl.resolve_range(None, None, t(THU, "08:00"), LIM)
    assert w.days == (date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9))


def test_this_week_on_thursday_is_thursday_and_friday():
    assert sl.resolve_range("this_week", None, t(THU, "10:00"), LIM).days == (date(2026, 12, 3), date(2026, 12, 4))


def test_this_week_on_a_friday_afternoon_moves_to_next_week_and_says_so():
    w = sl.resolve_range("this_week", None, t(FRI, "16:30"), LIM)     # notice 2 h: nothing left before 18:00
    assert w.days == tuple(date(2026, 12, d) for d in range(7, 12))
    assert "this week is full" in w.note.lower()


def test_tomorrow_on_a_friday_is_not_a_work_day():
    w = sl.resolve_range("tomorrow", None, t(FRI, "10:00"), LIM)
    assert w.days == (date(2026, 12, 7),) and "not a work day" in w.note and "Mon 7 Dec" in w.note


def test_today_after_hours_moves_to_the_next_work_day():
    w = sl.resolve_range("today", None, t(THU, "17:00"), LIM)
    assert w.days == (date(2026, 12, 4),) and "today" in w.note.lower()


def test_bad_ranges_are_refused_clearly():
    now = t(THU, "08:00")
    with pytest.raises(ValueError, match="past"):
        sl.resolve_range("2026-12-01", None, now, LIM)
    with pytest.raises(ValueError, match="this_week"):
        sl.resolve_range("sometime soon", None, now, LIM)
    with pytest.raises(ValueError, match="morning"):
        sl.resolve_range("today", "evening", now, LIM)


# ---------------------------------------------------------------- find_slots: the hard rules

def test_three_options_on_three_days_soonest_first_aligned_to_the_step():
    found = sl.find_slots([person("a"), person("b")], 30, week(THU, FRI, MON, TUE), EARLY_THU, LIM)
    assert found.kind == "free" and not found.widened
    assert [local(s) for s in found.slots] == ["Thu 09:00-09:30", "Fri 09:00-09:30", "Mon 09:00-09:30"]
    assert all(s.start.tzinfo is not None and s.start.utcoffset() == timedelta(0) for s in found.slots)


def test_min_notice_and_step_alignment():
    now = t(THU, "09:10")                                      # +2 h = 11:10 -> next :00/:30 is 11:30
    found = sl.find_slots([person("a")], 30, week(THU), now, LIM)
    assert local(found.slots[0]) == "Thu 11:30-12:00"


def test_a_slot_crossing_lunch_is_skipped_when_lunch_is_protected():
    a = person("a", busy(THU, "09:00", "11:30"))
    found = sl.find_slots([a], 60, week(THU), EARLY_THU, lim(options=1))
    assert local(found.slots[0]) == "Thu 13:00-14:00"         # 11:30-12:30 crosses lunch
    found = sl.find_slots([a], 60, week(THU), EARLY_THU, lim(options=1, lunch_protected=False))
    assert local(found.slots[0]) == "Thu 12:00-13:00"         # 11:30 is free too, but back-to-back with a


def test_morning_and_afternoon():
    w = sl.resolve_range("2026-12-03", "afternoon", EARLY_THU, LIM)
    found = sl.find_slots([person("a")], 30, w, EARLY_THU, lim(options=2))
    assert [local(s) for s in found.slots] == ["Thu 13:00-13:30", "Thu 13:30-14:00"]
    w = sl.resolve_range("2026-12-03", "morning", EARLY_THU, LIM)
    found = sl.find_slots([person("a", busy(THU, "09:00", "11:00"))], 60, w, EARLY_THU, LIM)
    assert [local(s) for s in found.slots] == ["Thu 11:00-12:00"]   # 11:30-12:30 would leave the morning


def test_nobody_busy_or_out_of_office():
    a = person("a", busy(THU, "09:00", "10:00"))
    b = person("b", busy(THU, "10:00", "11:00", "oof"), busy(THU, "11:00", "11:30", "busy"))
    found = sl.find_slots([a, b], 30, Window((date(2026, 12, 3),), "morning"), EARLY_THU, LIM)
    assert [local(s) for s in found.slots] == ["Thu 11:30-12:00"]


def test_one_day_with_room_for_two_returns_both():
    found = sl.find_slots([person("a")], 30, week(THU), EARLY_THU, LIM)
    assert len(found.slots) == 3 and len({s.start.date() for s in found.slots}) == 1


def test_working_hours_of_another_zone_across_daylight_saving():
    """Berlin works 08:00-17:00 local. Before Europe's clocks go forward (29 Mar 2026) that is 16:00 Tokyo, after
    it 15:00 Tokyo. Tokyo has no daylight saving: only the Berlin side moves."""
    berlin = WorkHours(WEEKDAYS, "08:00", "17:00", BERLIN)
    people = [person("tokyo"), person("berlin", hours=berlin)]
    window = Window((date(2026, 3, 27), date(2026, 3, 30)))          # Fri before, Mon after the change
    found = sl.find_slots(people, 60, window, t("2026-03-27", "06:00"), LIM)
    assert [local(s) for s in found.slots] == ["Fri 16:00-17:00", "Fri 16:30-17:30", "Mon 15:00-16:00"]


def test_a_person_with_a_non_working_day():
    part_time = WorkHours(frozenset({0, 1, 2}), "09:00", "18:00", TOKYO)     # Mon-Wed only
    found = sl.find_slots([person("a"), person("p", hours=part_time)], 30, week(THU, FRI, MON), EARLY_THU, LIM)
    assert {s.start.astimezone(TOKYO).date() for s in found.slots} == {date(2026, 12, 7)}


# ---------------------------------------------------------------- ranking

def test_back_to_back_is_avoided_within_a_day():
    a = person("a", busy(THU, "08:00", "09:00"))     # 09:00 would touch it (before work hours but still a meeting)
    found = sl.find_slots([a], 30, week(THU), EARLY_THU, lim(options=1))
    assert local(found.slots[0]) == "Thu 09:30-10:00" and found.slots[0].back_to_back == ()


def test_back_to_back_is_used_when_the_day_has_nothing_else():
    a = person("a", busy(THU, "09:30", "18:00"))
    found = sl.find_slots([a], 30, week(THU), EARLY_THU, lim(options=1))
    assert local(found.slots[0]) == "Thu 09:00-09:30" and found.slots[0].back_to_back == ("a",)


def test_soonest_day_comes_before_back_to_back():
    a = person("a", busy(THU, "09:30", "18:00"))
    found = sl.find_slots([a], 30, week(THU, FRI), EARLY_THU, lim(options=1))
    assert local(found.slots[0]) == "Thu 09:00-09:30"


# ---------------------------------------------------------------- tentative, widen, least bad

def test_tentative_is_busy_first_then_offered_labelled():
    a = person("a", busy(THU, "09:00", "18:00", "tentative"))
    found = sl.find_slots([a, person("b")], 60, week(THU), EARLY_THU, lim(options=1, widen_days=0))
    assert found.kind == "tentative" and found.slots[0].tentative == ("a",)
    b = person("b", busy(THU, "09:00", "10:00"))
    found = sl.find_slots([person("a", busy(THU, "09:00", "10:00", "tentative")), b], 60, week(THU), EARLY_THU,
                          lim(options=1))
    assert found.kind == "free" and local(found.slots[0]) == "Thu 10:30-11:30"     # 10:00 is back-to-back
    assert found.slots[0].tentative == ()


def test_tentative_may_count_as_free_by_setting_but_free_ranks_first():
    a = person("a", busy(THU, "09:00", "10:00", "tentative"))
    found = sl.find_slots([a], 60, week(THU), EARLY_THU, lim(options=1, tentative_is_busy=False))
    assert found.kind == "free" and local(found.slots[0]) == "Thu 10:30-11:30" and found.slots[0].tentative == ()


def test_all_busy_widens_once_and_says_so():
    a = person("a", busy(THU, "00:00", "23:59"), busy(FRI, "00:00", "23:59"))
    found = sl.find_slots([a], 30, week(THU, FRI), EARLY_THU, lim(widen_days=2))
    assert found.widened and found.kind == "free"
    assert found.window.days[-2:] == (date(2026, 12, 7), date(2026, 12, 8))
    assert {s.start.astimezone(TOKYO).date() for s in found.slots} == {date(2026, 12, 7), date(2026, 12, 8)}


def test_still_nothing_gives_least_bad_with_who_is_busy_never_titles():
    a = person("a", *(busy(d, "00:00", "23:59") for d in (THU, FRI, MON)))
    b = person("b", busy(THU, "00:00", "23:59", "oof"))
    c = person("c")
    found = sl.find_slots([a, b, c], 30, week(THU), EARLY_THU, lim(widen_days=2, options=2))
    assert found.kind == "least_bad" and found.widened
    first = found.slots[0]
    assert first.busy == ("a",) and first.away == ()          # Fri/Mon: only a busy (b is out on Thursday only)
    assert {s.start.astimezone(TOKYO).date() for s in found.slots} == {date(2026, 12, 4), date(2026, 12, 7)}
    assert not hasattr(first, "subject")


def test_nobody_shares_working_hours_gives_none():
    night = WorkHours(WEEKDAYS, "20:00", "23:00", TOKYO)
    found = sl.find_slots([person("a"), person("n", hours=night)], 30, week(THU), EARLY_THU, lim(widen_days=0))
    assert found.kind == "none" and found.slots == ()


def test_unreadable_calendar_is_reported_not_guessed():
    lost = Schedule("lost", problem="mailbox not found")
    found = sl.find_slots([person("a"), lost], 30, week(THU), EARLY_THU, LIM)
    assert found.unknown == ("lost",) and found.slots


def test_too_many_people_or_a_bad_length():
    with pytest.raises(ValueError, match="people"):
        sl.find_slots([person(str(i)) for i in range(16)], 30, week(THU), EARLY_THU, LIM)
    with pytest.raises(ValueError):
        sl.find_slots([person("a")], 0, week(THU), EARLY_THU, LIM)


def test_default_length_comes_from_the_settings():
    found = sl.find_slots([person("a")], None, week(THU), EARLY_THU, lim(default_minutes=45))
    assert found.slots[0].end - found.slots[0].start == timedelta(minutes=45)


# ---------------------------------------------------------------- re-check at the click, a typed time

def test_still_free_at_the_click():
    slot = Slot(t(THU, "10:00"), t(THU, "10:30"))
    people = [person("a"), person("b", busy(THU, "13:00", "14:00"))]
    assert sl.still_free(slot, people) and sl.now_busy(slot, people) == []
    people = [person("a", busy(THU, "10:15", "11:00")), person("b")]
    assert not sl.still_free(slot, people) and sl.now_busy(slot, people) == ["a"]


def test_recheck_counts_a_new_tentative_but_not_a_known_one():
    slot = Slot(t(THU, "10:00"), t(THU, "10:30"), tentative=("a",))
    people = [person("a", busy(THU, "10:00", "10:30", "tentative")), person("b", busy(THU, "10:00", "11:00", "tentative"))]
    assert sl.now_busy(slot, people) == ["b"]
    assert sl.now_busy(slot, people, tentative_is_busy=False) == []


def test_recheck_of_a_least_bad_slot_only_counts_new_conflicts():
    slot = Slot(t(THU, "10:00"), t(THU, "10:30"), busy=("a",))
    assert sl.still_free(slot, [person("a", busy(THU, "09:00", "12:00")), person("b")])


def test_a_typed_time_says_exactly_what_breaks():
    berlin = WorkHours(WEEKDAYS, "08:00", "17:00", BERLIN)
    people = [person("a", busy(THU, "10:00", "11:00")), person("b", hours=berlin)]
    problems = sl.problems_at(t(THU, "10:00"), 30, people, EARLY_THU, LIM)
    assert any("a is busy" in p for p in problems) and any("b's working hours" in p for p in problems)
    assert sl.problems_at(t(THU, "16:00"), 30, people, EARLY_THU, LIM) == []
    assert any("lunch" in p for p in sl.problems_at(t(THU, "11:30"), 60, [person("c")], EARLY_THU, LIM))
    assert any("soon" in p for p in sl.problems_at(t(THU, "07:00"), 30, [person("c")], EARLY_THU, LIM))
    assert any("work day" in p for p in sl.problems_at(t("2026-12-05", "10:00"), 30, [person("c")], EARLY_THU, LIM))


# ---------------------------------------------------------------- parse_schedule (real Graph getSchedule shape)

GRAPH = {
    "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#Collection(microsoft.graph.scheduleInformation)",
    "value": [
        {"scheduleId": "Praga@Thirdwave.example", "availabilityView": "0220",
         "scheduleItems": [
             {"isPrivate": False, "status": "busy", "subject": "Secret pricing talk", "location": "",
              "start": {"dateTime": "2026-12-03T01:00:00.0000000", "timeZone": "UTC"},
              "end": {"dateTime": "2026-12-03T02:00:00.0000000", "timeZone": "UTC"}},
             {"status": "free", "start": {"dateTime": "2026-12-03T03:00:00.0000000", "timeZone": "UTC"},
              "end": {"dateTime": "2026-12-03T04:00:00.0000000", "timeZone": "UTC"}},
             {"status": "workingElsewhere", "start": {"dateTime": "2026-12-03T04:00:00", "timeZone": "UTC"},
              "end": {"dateTime": "2026-12-03T05:00:00", "timeZone": "UTC"}},
             {"status": "tentative", "start": {"dateTime": "2026-12-03T14:00:00", "timeZone": "Tokyo Standard Time"},
              "end": {"dateTime": "2026-12-03T15:00:00", "timeZone": "Tokyo Standard Time"}},
             {"status": "oof", "start": {"dateTime": "2026-12-04T00:00:00", "timeZone": "UTC"},
              "end": {"dateTime": "2026-12-05T00:00:00", "timeZone": "UTC"}},
         ],
         "workingHours": {"daysOfWeek": ["monday", "tuesday", "wednesday", "thursday", "friday"],
                          "startTime": "08:00:00.0000000", "endTime": "17:00:00.0000000",
                          "timeZone": {"name": "W. Europe Standard Time"}}},
        {"scheduleId": "rachitaa@thirdwave.example", "availabilityView": "", "scheduleItems": [],
         "workingHours": {"daysOfWeek": ["monday"], "startTime": "09:00:00.0000000", "endTime": "18:00:00.0000000",
                          "timeZone": {"@odata.type": "#microsoft.graph.customTimeZone", "bias": -540,
                                       "name": "Customized Time Zone"}}},
        {"scheduleId": "ghost@thirdwave.example",
         "error": {"message": "The specified object was not found in the store.", "responseCode": "ErrorMailboxStoreUnavailable"}},
    ],
}


def test_parse_schedule_reads_the_real_graph_shape():
    praga, rachitaa, ghost = sl.parse_schedule(GRAPH)
    assert praga.person == "praga@thirdwave.example"
    assert [(b.status, b.start) for b in praga.busy] == [
        ("busy", datetime(2026, 12, 3, 1, tzinfo=timezone.utc)),
        ("tentative", datetime(2026, 12, 3, 5, tzinfo=timezone.utc)),         # 14:00 Tokyo
        ("oof", datetime(2026, 12, 4, 0, tzinfo=timezone.utc))]
    assert praga.hours == WorkHours(WEEKDAYS, "08:00", "17:00", BERLIN)
    assert "Secret" not in repr(praga)                                       # never titles
    assert rachitaa.hours is None and rachitaa.busy == ()                    # unknown custom zone: use [time]
    assert ghost.problem and ghost.busy == ()


def test_parse_schedule_berlin_hours_feed_the_finder():
    praga, *_ = sl.parse_schedule(GRAPH)
    found = sl.find_slots([praga], 30, week(THU), EARLY_THU, lim(options=1))
    assert local(found.slots[0]) == "Thu 16:00-16:30"                        # 08:00 Berlin = 16:00 Tokyo
