"""Meetings, the tools (Step 9d), offline and free: a scripted model over the real simulated world and its Outlook.
The model only gives words (who, how long, when from a fixed list); code reads the calendars, finds the times and
checks people, the organizer and series. Other people's meeting titles never reach the model or the card."""

import json
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from max.agent import meeting_tools as mt
from max.agent import tools
from max.agent.service import Answers
from max.llm import LLM
from max.meetings import booking
from max.store import cards as cs
from tests.unit.test_agent import (ID, Brain, Out, buttons, card_of, card_text, last_tool, limits_with, personal,  # noqa: F401
                                   say, tool_call, world)
from tests.unit.test_plans import in_place

TZ = ZoneInfo("Asia/Tokyo")
NOW = datetime(2026, 11, 27, 0, 0, tzinfo=timezone.utc)       # Fri 27 Nov 09:00 team time (the test world's day)
NEXT_MON = date(2026, 11, 30)


def make(world, tmp_path, meter, steps, now=NOW):
    brain = Brain(steps)
    answers = Answers(world["k"], LLM(brain, meter, ["main"]), limits_with(tmp_path, rerank=False, fact_check=False))
    answers._now = lambda: now                     # Max's clock (time travel in the simulator)
    return answers, brain


def ask(world, answers, inc, out=None, test=False):
    out = out or Out()

    async def go():
        rid = await answers.take(inc, out, test=test)
        await answers.wait()
        return rid
    return world["loop"].run_until_complete(go()), out


def pending_card(world, rid, kind="meeting_book"):
    found = cs.for_run(world["k"].conn, rid, kind)
    return found[-1] if found else None


def all_buttons(card):
    """Every button: the times (an ActionSet in the body) and the card's own actions."""
    sets = [a["title"] for b in (card or {}).get("body", []) if b.get("type") == "ActionSet" for a in b["actions"]]
    return sets + buttons(card)


def tool_text(brain, n=-1):
    return [t.text for t in brain.turns[n] if t.role == "tool"][-1]


# ---------------------------------------------------------------- pure parts

def test_the_tools_and_their_levels():
    lv = {t.name: t.level for t in tools.for_task("answer")}
    assert lv["get_calendar"] == "L1"
    assert lv["propose_meeting"] == lv["move_meeting"] == lv["cancel_meeting"] == "L3"
    assert set(mt.ACTIONS) <= set(lv) and set(mt.WRITES) < set(mt.ACTIONS)


def test_times_in_words_and_the_fixed_ranges():
    s = datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc)
    assert mt.when_text(s, s + timedelta(minutes=30), TZ) == "Thu 10 Dec 10:00–10:30 JST"
    assert mt.short_when(s, TZ) == "Thu 10 Dec 10:00"
    today = date(2026, 11, 27)
    assert mt.one_day("tomorrow", today) == date(2026, 11, 28) and mt.one_day("date:2026-12-03", today) == \
        date(2026, 12, 3) and mt.one_day("next_week", today) is None
    a, b, words = mt.calendar_span("next_week", NOW, TZ)
    assert (a.astimezone(TZ).date(), b.astimezone(TZ).date(), words) == (NEXT_MON, date(2026, 12, 7), "next week")
    a, b, _ = mt.calendar_span("today", datetime(2026, 11, 27, 14, 0, tzinfo=timezone.utc), TZ)   # 23:00: whole day
    assert a.astimezone(TZ).hour == 0 and (b - a) == timedelta(days=1)
    with pytest.raises(ValueError):
        mt.ProposeMeetingArgs(people=["Praga"], title="x y", range="soon")
    with pytest.raises(ValueError):
        mt.ProposeMeetingArgs(people=["Praga"], title="x y", at="3pm")


def test_the_booking_body_is_a_teams_meeting_done_once_and_marked():
    s = datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc)
    body = booking.new_meeting(title="Price list", agenda=["New <prices>"], people=[
        {"name": "Praga", "address": "praga@thirdwave.example"}], start=s, end=s + timedelta(minutes=30),
        key="max-k1", asker_name="Prince")
    assert body["isOnlineMeeting"] and body["onlineMeetingProvider"] == "teamsForBusiness"
    assert body["transactionId"] == "max-k1" and body["categories"] == ["Max"]
    assert body["start"] == {"dateTime": "2026-12-10T01:00:00", "timeZone": "UTC"}
    assert body["attendees"] == [{"emailAddress": {"address": "praga@thirdwave.example", "name": "Praga"},
                                  "type": "required"}]
    assert "<li>New &lt;prices&gt;</li>" in body["body"]["content"]           # escaped, the agenda as a list


def test_answer_tests_never_get_the_booking_tools(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [say("Hi.\nSTATUS: answered")])
    ask(world, answers, personal(world["k"], "prince", "hi"), test=True)
    assert "get_calendar" in brain.offered[0] and not set(mt.WRITES) & set(brain.offered[0])
    answers, brain = make(world, tmp_path, meter, [say("Hi.\nSTATUS: answered")])
    inc = personal(world["k"], "prince", "hi", mid="meetings-test-1")
    ask(world, answers, inc, test=True)
    assert set(mt.WRITES) <= set(brain.offered[0])                      # the meeting test (cards never clicked)


# ---------------------------------------------------------------- get_calendar

def test_my_calendar_with_ids_organizer_and_series(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [tool_call("get_calendar", range="next_week")])
    ask(world, answers, personal(world["k"], "prince", "what's on next week?"))
    text = tool_text(brain)
    check_in = next(line for line in text.splitlines() if "New model check-in" in line)
    assert check_in.startswith("[S") and "Mon 30 Nov 10:00–11:00 JST" in check_in and "you organize" in check_in
    assert "one of a repeating series" in check_in and "Teams meeting" in check_in
    assert "organizer Rachitaa" in next(line for line in text.splitlines() if "Northwind quote review" in line)
    assert "Launch post review" not in text                               # cancelled: not listed
    assert "Focus: price list" not in text and "Board preparation" in text    # only his own calendar


def test_in_a_shared_place_details_only_when_everyone_is_invited(world, tmp_path, meter):
    k = world["k"]
    answers, brain = make(world, tmp_path, meter, [tool_call("get_calendar", range="date:2026-12-02")])
    ask(world, answers, in_place(k, "karthi", "Product Planning > General", "@Max what do I have on Wednesday?"))
    text = tool_text(brain)
    assert "Doctor" not in text and "Budget review" not in text           # private / not everyone here is invited
    assert "a private event (its details only in your 1:1 chat with me)" in text
    answers, brain = make(world, tmp_path, meter, [tool_call("get_calendar", range="date:2026-12-02")])
    ask(world, answers, personal(k, "karthi", "what do I have on Wednesday?"))
    assert "Doctor's appointment" in tool_text(brain) and "Budget review" in tool_text(brain)   # his own, 1:1


# ---------------------------------------------------------------- propose_meeting: who

def test_someone_outside_the_company_gets_no_card(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [
        tool_call("propose_meeting", people=["Praga", "Daniel Okafor"], title="GPU quote", range="next_week")])
    rid, out = ask(world, answers, personal(world["k"], "prince", "set up a call with Praga and Daniel"))
    assert "Daniel Okafor is not in the company directory" in tool_text(brain)
    assert "only invite people inside the company" in tool_text(brain)
    assert pending_card(world, rid) is None
    answers, brain = make(world, tmp_path, meter, [
        tool_call("propose_meeting", people=["daniel.okafor@brightcore.example"], title="GPU quote")])
    rid, _ = ask(world, answers, personal(world["k"], "prince", "meet daniel.okafor@brightcore.example"))
    assert "outside the company" in tool_text(brain) and pending_card(world, rid) is None


def test_a_name_that_fits_two_people_asks_first(world, tmp_path, meter, monkeypatch):
    k = world["k"]
    real = list(world["loop"].run_until_complete(k.directory()))

    async def directory():
        return real + [{"id": "x-mei2", "displayName": "Mei Ling", "mail": "mei.ling@thirdwave.example"}]
    monkeypatch.setattr(k, "directory", directory)
    answers, brain = make(world, tmp_path, meter, [tool_call("propose_meeting", people=["Mei"], title="Prices")])
    rid, _ = ask(world, answers, personal(k, "prince", "set up 30 min with Mei"))
    assert "fits more than one person" in tool_text(brain) and "Ask Prince which one" in tool_text(brain)
    assert pending_card(world, rid) is None


# ---------------------------------------------------------------- propose_meeting: the times are code's

def test_three_free_times_on_different_days_and_no_other_titles(world, tmp_path, meter):
    k = world["k"]
    answers, brain = make(world, tmp_path, meter, [
        tool_call("propose_meeting", people=["Praga", "Rachitaa"], duration_min=30, range="next_week",
                  title="Price list", agenda=["New prices", "Who sends it"])])
    rid, out = ask(world, answers, personal(k, "prince", "@Max set up 30 min with Praga and Rachitaa next week"))
    card = pending_card(world, rid)
    d = card["data"]
    assert card["allowed"] == [ID("prince")] and d["duration"] == 30 and d["found"] == "free"
    assert [p["name"] for p in d["people"]] == ["Praga", "Rachitaa"] and d["agenda"] == ["New prices", "Who sends it"]
    starts = [datetime.fromisoformat(s["start"].replace("Z", "+00:00")).astimezone(TZ) for s in d["slots"]]
    assert len(starts) == 3 and len({s.date() for s in starts}) == 3              # 3 days
    assert all(NEXT_MON <= s.date() <= date(2026, 12, 4) and s.minute in (0, 30) for s in starts)
    # free for everyone, checked again here with a fresh getSchedule
    from max.meetings import slots as sl
    for s in d["slots"]:
        people = world["loop"].run_until_complete(booking.schedules(
            k.graph, ID("prince"), ["prince@thirdwave.example", "praga@thirdwave.example",
                                    "rachitaa@thirdwave.example"], datetime.fromisoformat(s["start"][:-1] + "+00:00"),
            datetime.fromisoformat(s["end"][:-1] + "+00:00")))
        slot = sl.Slot(datetime.fromisoformat(s["start"][:-1] + "+00:00"), datetime.fromisoformat(s["end"][:-1] + "+00:00"))
        assert sl.still_free(slot, people)
    base = card_of(out.posted[-1])
    shown = json.dumps(base, ensure_ascii=False)
    assert "Book this meeting?" in card_text(base) and all_buttons(base) == []    # everyone: status only
    assert "Focus" not in shown and "Board preparation" not in shown and "Customer visit" not in shown
    assert "Prince, Praga, Rachitaa" in shown and "JST" in shown and "New prices" in shown
    mine = answers.meeting_view(card, personal=True)
    titles = all_buttons(mine)
    assert titles[:3] == [mt.short_when(s, TZ) for s in starts] and titles[3:] == ["Other time", "Deny"]
    assert all(len(t) <= 16 for t in titles[:3])   # 3 side by side fit the card (browser check 3 Dec: "Book Wed 9 Dec 0…")
    assert len(mine["actions"]) <= 4                     # Teams shows at most 4 card actions: the rest would hide


def test_a_typed_time_that_fits_is_the_one_offered(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [
        tool_call("propose_meeting", people=["Rachitaa"], title="Quotes", range="date:2026-12-01", at="14:00")])
    rid, _ = ask(world, answers, personal(world["k"], "prince", "meet Rachitaa on Tuesday at 2 pm"))
    d = pending_card(world, rid)["data"]
    assert d["found"] == "typed" and [s["start"] for s in d["slots"]] == ["2026-12-01T05:00:00Z"]


def test_a_typed_time_that_doesnt_fit_says_why_and_offers_others(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [
        tool_call("propose_meeting", people=["Praga"], title="GPUs", range="date:2026-11-30", at="14:30")])
    rid, _ = ask(world, answers, personal(world["k"], "prince", "meet Praga Monday 14:30"))
    d = pending_card(world, rid)["data"]
    assert any("Mon 30 Nov 14:30 doesn't work: Praga is busy then" in n for n in d["notes"])   # a name, no title
    assert d["slots"] and "2026-11-30T05:30:00Z" not in [s["start"] for s in d["slots"]]


def test_a_typed_time_needs_one_day(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [
        tool_call("propose_meeting", people=["Praga"], title="GPUs", range="next_week", at="14:30")])
    rid, _ = ask(world, answers, personal(world["k"], "prince", "meet Praga next week at 14:30"))
    assert "With at, give the day" in tool_text(brain) and pending_card(world, rid) is None


# ---------------------------------------------------------------- move / cancel: only the organizer, no series

def _find_then(name, words, **args):
    """get_calendar, then the tool on the meeting whose line has `words`."""
    def step(turns):
        line = next(x for x in last_tool(turns).splitlines() if words in x)
        return tool_call(name, meeting=line[1:line.index("]")], **args)
    return step


def test_someone_elses_meeting_cant_be_moved_or_cancelled(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [
        tool_call("get_calendar", range="date:2026-12-01"),
        _find_then("cancel_meeting", "Northwind quote review", reason="not needed")])
    rid, _ = ask(world, answers, personal(world["k"], "prince", "cancel the Northwind quote review"))
    assert "Only the organizer, Rachitaa, can cancel it" in tool_text(brain)
    assert pending_card(world, rid, "meeting_cancel") is None


def test_a_whole_series_goes_to_outlook(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [
        tool_call("get_calendar", range="next_week"),
        _find_then("move_meeting", "New model check-in", range="next_week", whole_series=True)])
    rid, _ = ask(world, answers, personal(world["k"], "prince", "move all check-ins to Thursdays"))
    assert "change the whole series in Outlook" in tool_text(brain)
    assert pending_card(world, rid, "meeting_move") is None


def test_only_ids_from_get_calendar(world, tmp_path, meter):
    answers, brain = make(world, tmp_path, meter, [tool_call("cancel_meeting", meeting="S7", reason="ill")])
    ask(world, answers, personal(world["k"], "prince", "cancel my 3 pm"))
    assert "Use the meeting's id from get_calendar" in tool_text(brain)
