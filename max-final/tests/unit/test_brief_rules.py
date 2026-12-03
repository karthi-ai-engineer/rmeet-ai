"""Step 9b: which meetings get a brief and when, the agenda check, the countdown and the block caps (no AI)."""

from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone

import pytest

from limits import LimitsStore
from max.meetings import brief_rules as br

LIM = LimitsStore(user_file=None).get()
DOMAINS = ["thirdwave.example"]
MAX = "max@thirdwave.example"
START = datetime(2026, 12, 3, 1, 0, tzinfo=timezone.utc)          # 10:00 Tokyo


def lim(**briefs):
    return LIM.model_copy(update={"briefs": LIM.briefs.model_copy(update=briefs)})


def who(address, response="accepted", kind="required", name=None):
    return {"type": kind, "status": {"response": response, "time": "2026-12-01T00:00:00Z"},
            "emailAddress": {"name": name or address.split("@")[0].title(), "address": address}}


JOIN = ("https://teams.microsoft.com/l/meetup-join/19%3ameeting_NTg0NmQ3NTctZDVkZC00YzRh%40thread.v2/0"
        "?context=%7b%22Tid%22%3a%22t%22%7d")

EVENT = {
    "id": "AAMkAGI1", "iCalUId": "040000008200E", "subject": "New model check-in",
    "body": {"contentType": "html", "content": "<p>Launch date</p>"}, "bodyPreview": "Launch date",
    "start": {"dateTime": "2026-12-03T01:00:00.0000000", "timeZone": "UTC"},
    "end": {"dateTime": "2026-12-03T02:00:00.0000000", "timeZone": "UTC"},
    "organizer": {"emailAddress": {"name": "Prince", "address": "prince@thirdwave.example"}},
    "attendees": [who("praga@thirdwave.example"), who("rachitaa@thirdwave.example", "none"),
                  who(MAX, "accepted")],
    "isOnlineMeeting": True, "onlineMeetingProvider": "teamsForBusiness", "onlineMeeting": {"joinUrl": JOIN},
    "isCancelled": False, "isAllDay": False, "showAs": "busy", "sensitivity": "normal",
    "type": "occurrence", "seriesMasterId": "AAMkSERIES",
}


def event(**changes):
    e = copy.deepcopy(EVENT)
    e.update(changes)
    return e


def brief(e=None, now=START - timedelta(minutes=15), settings=LIM, opted_out=(), **kw):
    return br.should_brief(e or EVENT, now, settings, DOMAINS, opted_out, bot_addresses=[MAX], **kw)


# ---------------------------------------------------------------- should_brief

def test_a_normal_teams_meeting_gets_a_brief_15_minutes_before():
    assert brief() == (True, "ok")


@pytest.mark.parametrize("changes, reason", [
    ({"isCancelled": True}, "cancelled"),
    ({"isOnlineMeeting": False, "onlineMeeting": None}, "not_teams"),
    ({"onlineMeetingProvider": "skypeForBusiness"}, "not_teams"),
    ({"onlineMeeting": {"joinUrl": "https://zoom.example/j/1"}}, "not_teams"),
    ({"sensitivity": "private"}, "private"),
    ({"isAllDay": True}, "all_day"),
    ({"showAs": "free"}, "free"),
])
def test_skip_rules(changes, reason):
    assert brief(event(**changes)) == (False, reason)


def test_briefs_turned_off():
    assert brief(settings=lim(on=False)) == (False, "off")


def test_the_organizer_opted_out_of_this_series():
    assert brief(opted_out={"AAMkSERIES"}) == (False, "opted_out")
    assert brief(opted_out={"other"}) == (True, "ok")


def test_anyone_outside_the_company_means_no_brief_even_if_declined_or_uppercase():
    for a in ("daniel@brightcore.example", "x@thirdwave.example.evil.com", "y@thirdwave-example.com"):
        e = event(attendees=EVENT["attendees"] + [who(a, "declined")])
        assert brief(e) == (False, "outside"), a
    e = event(attendees=[who("PRAGA@ThirdWave.Example"), who(MAX)])
    assert brief(e) == (True, "ok")


def test_at_least_two_people_coming_besides_max():
    declined = event(attendees=[who("praga@thirdwave.example", "declined"), who(MAX)])
    assert brief(declined) == (False, "too_few")
    alone = event(attendees=[who("prince@thirdwave.example", "organizer"), who(MAX)])
    assert brief(alone) == (False, "too_few")
    room = event(attendees=[who("room1@thirdwave.example", kind="resource"), who(MAX)])
    assert brief(room) == (False, "too_few")


def test_timing():
    assert brief(now=START - timedelta(minutes=16)) == (False, "too_early")
    assert brief(now=START - timedelta(minutes=15)) == (True, "ok")
    assert brief(now=START - timedelta(minutes=5)) == (True, "ok")         # made late: 5 min still left
    assert brief(now=START - timedelta(minutes=4, seconds=59)) == (False, "too_late")
    assert brief(now=START) == (False, "started")
    assert brief(now=START - timedelta(minutes=7), settings=lim(min_lead_min=10)) == (False, "too_late")


def test_start_in_another_zone_name():
    e = event(start={"dateTime": "2026-12-03T10:00:00.0000000", "timeZone": "Tokyo Standard Time"})
    assert brief(e) == (True, "ok")


def test_every_reason_has_words():
    assert set(br.REASONS) >= {"ok", "off", "cancelled", "not_teams", "private", "all_day", "free", "opted_out",
                               "outside", "too_few", "too_early", "too_late", "started"}


def test_series_and_meeting_chat():
    assert br.series_of(EVENT) == "AAMkSERIES"
    assert br.series_of(event(type="seriesMaster", seriesMasterId=None)) == "AAMkAGI1"
    assert br.series_of(event(type="singleInstance", seriesMasterId=None)) is None
    assert br.meeting_chat_id(JOIN) == "19:meeting_NTg0NmQ3NTctZDVkZC00YzRh@thread.v2"
    assert br.meeting_chat_id("https://zoom.example/j/1") is None


# ---------------------------------------------------------------- agenda check

ORIGINAL = """Agenda for Thursday 3 Dec:
1. Launch date: moved to 9 Jan, confirm with Praga
2. Price list v2 (+5%) from Rachitaa
3. GPU supplier: Brightcore delivery in week 3
Notes: bring the NW-26-0418 order."""


def test_a_faithful_short_agenda_passes():
    short = ["Launch date moved to 9 Jan: confirm with Praga", "Price list v2 (+5%) from Rachitaa",
             "Discuss GPU supplier and Brightcore delivery in week 3"]
    assert br.agenda_ok(ORIGINAL, short) == []
    assert br.agenda_ok(ORIGINAL, ["- Review the NW-26-0418 order", "• Thursday: launch date"]) == []


def test_more_than_three_lines():
    problems = br.agenda_ok(ORIGINAL, ["Launch date", "Price list", "GPU supplier", "Notes"])
    assert any("3 lines" in p for p in problems)
    assert br.agenda_ok(ORIGINAL, ["Launch date", "Price list"], max_lines=1)


@pytest.mark.parametrize("line, word", [
    ("Launch date moved to 10 Jan", "10"),                 # a new number
    ("Price list v2 (+7%) from Rachitaa", "7"),
    ("Launch date: confirm by Friday", "Friday"),          # a new date word
    ("Launch date moved to 9 February", "February"),
    ("Price list from Daniel", "Daniel"),                   # a new name
    ("Daniel to confirm the launch date", "Daniel"),        # ... also at the start of a line
    ("Ask ACME about the GPU supplier", "ACME"),
    ("Launch date, two weeks later", "two"),                # a number word
    ("Bring order NW-26-0419", "419"),
])
def test_a_new_number_date_or_name_is_caught(line, word):
    problems = br.agenda_ok(ORIGINAL, [line])
    assert problems and any(word in p for p in problems), problems


# ---------------------------------------------------------------- countdown and caps

def test_countdown_label():
    end = START + timedelta(hours=1)
    assert br.countdown_label(START, end, START - timedelta(minutes=15)) == "Starts in 15 min"
    assert br.countdown_label(START, end, START - timedelta(minutes=14, seconds=30)) == "Starts in 15 min"
    assert br.countdown_label(START, end, START - timedelta(seconds=20)) == "Starts in 1 min"
    assert br.countdown_label(START, end, START) == "Started · Join now"
    assert br.countdown_label(START, end, end - timedelta(seconds=1)) == "Started · Join now"
    assert br.countdown_label(START, end, end) == "Ended"


def test_caps_and_nothing_to_say():
    blocks = br.cap_blocks(list(range(7)), ["d1", "d2", "d3", "d4"], ["f1"], LIM)
    assert blocks["tasks"] == [0, 1, 2, 3, 4] and blocks["decisions"] == ["d1", "d2", "d3"]
    assert blocks["files"] == ["f1"]
    assert blocks["more"] == {"tasks": 2, "decisions": 1, "files": 0}
    small = br.cap_blocks([1, 2], [], [], lim(max_tasks=1))
    assert small["tasks"] == [1] and small["more"]["tasks"] == 1
    assert br.nothing_to_say([], [], [], [])
    assert br.nothing_to_say(["  "], [], [], [])
    assert not br.nothing_to_say(["Launch date"], [], [], [])
    assert not br.nothing_to_say([], [], [], ["f1"])
