"""Step 9 review fixes, round 2 (meetings), offline and free over the real simulated Outlook: a time button books only
the time it showed; meetings with outside people are never moved or cancelled; what goes to invitees passes the
privacy check and a read email never starts a meeting change; an unclear booking is never shown as "Not booked";
a restart never leaves a card on "Checking…"; far dates are plain words, never a crash; personal / confidential
events stay hidden in shared places; a meeting that is over is never cancelled; the calendar's numbers are settings."""

from datetime import date, datetime, timedelta, timezone

import pytest

from limits import LimitsStore
from max.agent import meeting_tools as mt
from max.agent.service import Answers
from max.graph.client import GraphError, path
from max.llm import LLM
from max.meetings import booking
from max.store import cards as cs
from max.store import meetings as ms
from max.store import runs as rs
from tests.unit.test_agent import (ID, Brain, Out, card_text, last_tool, personal, say, tool_call,  # noqa: F401
                                   world)
from tests.unit.test_limits import write
from tests.unit.test_meeting_cards import at, book_card, calendar_of, click, confirm, graph
from tests.unit.test_meeting_tools import NOW, TZ, _find_then, ask, make, pending_card, tool_text
from tests.unit.test_plans import in_place

ADDR = "{}@thirdwave.example".format


def pick_buttons(view):
    return [a for b in view.get("body", []) if b.get("type") == "ActionSet" for a in b["actions"]]


def add_event(world, who, subject, start, minutes=30, people=(), **extra):
    """A meeting `who` organizes, straight in the simulated Outlook (start: UTC text without Z)."""
    s = datetime.fromisoformat(start)
    e = s + timedelta(minutes=minutes)
    body = {"subject": subject, "start": {"dateTime": s.isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": e.isoformat(), "timeZone": "UTC"},
            "attendees": [{"emailAddress": {"address": a, "name": a.split("@")[0]}, "type": "required"}
                          for a in people], **extra}
    return graph(world, world["k"].graph.post(path("users", ID(who), "events"), body))


# ---------------------------------------------------------------- 1. a time button books only the time it showed

def test_each_time_button_carries_the_start_it_shows(world, tmp_path, meter):
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Praga"], "Buttons", range="next_week")
    view = answers.meeting_view(card, personal=True)
    assert [b["data"]["start"] for b in pick_buttons(view)] == [s["start"] for s in card["data"]["slots"]]


def test_an_old_card_or_a_double_click_never_books_a_time_not_seen(world, tmp_path, meter):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Rachitaa"], "Old card", range="next_week")
    slots = card["data"]["slots"]
    # slot 0's button, but carrying another start (an old card after new times): refused, card as it was
    kind, shown = click(world, answers, card, "pick", "prince", out, {"slot": 0, "start": slots[1]["start"]})
    assert kind == "card" and "isn't on this card any more" in str(shown)
    now = cs.get(k.conn, card["id"])
    assert now["state"] == "open" and now["data"] == card["data"]                   # nothing stored, nothing claimed
    kind, shown = click(world, answers, card, "pick", "prince", out, {"slot": 0})   # an old button without a start
    assert kind == "card" and "isn't on this card any more" in str(shown)
    assert cs.get(k.conn, card["id"])["state"] == "open"
    for s in slots:
        assert not [e for e in calendar_of(world, "prince", at(s["start"]), at(s["end"])) if e["subject"] == "Old card"]
    kind, shown = click(world, answers, card, "pick", "prince", out, {"slot": 1, "start": slots[1]["start"]})
    assert "✅ Meeting booked" in card_text(shown)


# ---------------------------------------------------------------- 2. outside people: change it in Outlook

def test_a_meeting_with_someone_outside_is_never_moved_or_cancelled(world, tmp_path, meter):
    add_event(world, "prince", "Brightcore GPU call", "2026-12-08T05:00:00",
              people=[ADDR("praga"), "daniel.okafor@brightcore.example"])
    for name, args in (("cancel_meeting", {"reason": "not needed"}), ("move_meeting", {"range": "date:2026-12-09"})):
        answers, brain = make(world, tmp_path, meter, [
            tool_call("get_calendar", range="date:2026-12-08"), _find_then(name, "Brightcore GPU call", **args)])
        rid, _ = ask(world, answers, personal(world["k"], "prince", f"{name.split('_')[0]} the Brightcore GPU call"))
        assert "people from outside the company; change it in Outlook" in tool_text(brain)
        assert pending_card(world, rid, "meeting_" + name.split("_")[0]) is None


def test_an_outsider_is_checked_again_at_the_click(world, tmp_path, meter, monkeypatch):
    k = world["k"]
    add_event(world, "prince", "Inside now", "2026-12-08T06:00:00", people=[ADDR("sven")])
    answers, brain = make(world, tmp_path, meter, [
        tool_call("get_calendar", range="date:2026-12-08"),
        _find_then("cancel_meeting", "Inside now", reason="Done by mail"), confirm])
    rid, out = ask(world, answers, personal(k, "prince", "cancel the inside now meeting"))
    card = pending_card(world, rid, "meeting_cancel")
    real = list(world["loop"].run_until_complete(k.directory()))

    async def directory():                                     # Sven left the company meanwhile
        return [p for p in real if (p.get("mail") or "").lower() != ADDR("sven")]
    monkeypatch.setattr(k, "directory", directory)
    kind, shown = click(world, answers, card, "approve", "prince", out)
    assert "Not cancelled" in card_text(shown) and "people from outside the company" in str(shown)
    assert not any(e["isCancelled"] for e in calendar_of(world, "prince", at("2026-12-08T06:00:00Z"),
                                                         at("2026-12-08T06:30:00Z")) if e["subject"] == "Inside now")


# ---------------------------------------------------------------- 3. privacy of the invite + the read-mail gate

def test_asks_for_meeting():
    for yes in ("set up 30 min with Praga next week", "@Max please move my 3 pm to Friday", "Max, cancel Friday's weekly",
                "can you book a call with Rachitaa", "read Lisa's mail and schedule a meeting with her",
                "I'd like you to reschedule the budget review", "meet Rachitaa on Tuesday at 2 pm",
                "find a time with Kenji tomorrow"):
        assert mt.asks_for_meeting(yes), yes
    for no in ("what did Lisa send me?", "did Daniel ask to move the meeting?", "what did Lena write about the "
               "meeting being cancelled?", "any mail about scheduling?", "summarise my inbox"):
        assert not mt.asks_for_meeting(no), no


def test_a_read_email_can_never_start_a_meeting_change(world, tmp_path, meter):
    k = world["k"]
    answers, brain = make(world, tmp_path, meter, [
        tool_call("read_my_mail", person="Lisa"),
        tool_call("propose_meeting", people=["Rachitaa"], title="Price list", range="next_week"),
        say("Lisa sent a corrected invoice.\nSTATUS: answered")])
    rid, _ = ask(world, answers, personal(k, "praga", "what did Lisa send me?"))
    assert pending_card(world, rid) is None and "didn't ask you to set up, move or cancel" in last_tool(brain.turns[-1])
    assert rs.get(k.conn, rid)["state"] == "done"


def test_an_invite_never_carries_what_an_invitee_may_not_see(world, tmp_path, meter):
    """Lena's private H1 spend email to Prince: never in the title or agenda of a meeting with Praga."""
    k = world["k"]
    answers, brain = make(world, tmp_path, meter, [
        tool_call("read_my_mail", person="Lena"),
        lambda turns: tool_call("propose_meeting", people=["Praga"], title="H1 spend", range="next_week",
                                agenda=["Product Planning has spent 48,200,000 yen"]),
        say("I can't put that in the invite.\nSTATUS: answered")])
    rid, _ = ask(world, answers, personal(k, "prince", "set up a meeting with Praga about the H1 spend from Lena's mail"))
    told = last_tool(brain.turns[-1])
    assert pending_card(world, rid) is None and "not everyone invited may see" in told and "48200000" in told


def test_a_cancel_reason_never_carries_what_an_invitee_may_not_see(world, tmp_path, meter):
    k = world["k"]
    add_event(world, "prince", "Spend sync NW-77", "2026-12-09T05:00:00", people=[ADDR("praga")])

    def cancel(reason):
        def step(turns):
            text = next(t.text for t in turns if t.role == "tool" and "Spend sync NW-77" in t.text)
            line = next(x for x in text.splitlines() if "Spend sync NW-77" in x)
            return tool_call("cancel_meeting", meeting=line[1:line.index("]")], reason=reason)
        return step
    answers, brain = make(world, tmp_path, meter, [
        tool_call("read_my_mail", person="Lena"), tool_call("get_calendar", range="date:2026-12-09"),
        cancel("We already spent 48,200,000 yen"), cancel("NW-77 is settled")])
    rid, _ = ask(world, answers, personal(k, "prince", "cancel the spend sync, Lena's mail says it's done"))
    assert "not everyone invited may see" in [t.text for t in brain.turns[3] if t.role == "tool"][-1]
    card = pending_card(world, rid, "meeting_cancel")                  # its own title's code is fine
    assert card is not None and card["data"]["reason"] == "NW-77 is settled"


# ---------------------------------------------------------------- 4. no clear answer from Outlook

def _flaky_create(monkeypatch, really: bool, error: Exception):
    real = booking.create

    async def create(graph_, asker, body):
        if really:
            await real(graph_, asker, body)
        raise error
    monkeypatch.setattr(booking, "create", create)


def test_a_booking_without_an_answer_that_did_happen_is_found(world, tmp_path, meter, monkeypatch):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Aiko"], "Lost answer", range="next_week")
    _flaky_create(monkeypatch, True, GraphError(0, "network: ReadTimeout"))
    s = card["data"]["slots"][0]
    kind, shown = click(world, answers, card, "pick", "prince", out, {"slot": 0, "start": s["start"]})
    assert "✅ Meeting booked" in card_text(shown)
    assert [a["state"] for a in ms.of_card(k.conn, card["id"])] == ["done"]
    assert len([e for e in calendar_of(world, "prince", at(s["start"]), at(s["end"]))
                if e["subject"] == "Lost answer"]) == 1


@pytest.mark.parametrize("error", [GraphError(503, "busy"), GraphError(0, "network: ConnectError"),
                                   RuntimeError("socket closed")])
def test_a_booking_without_an_answer_is_unclear_never_not_booked(world, tmp_path, meter, monkeypatch, error):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Lena"], f"Unclear {error}",
                                               range="next_week")
    _flaky_create(monkeypatch, False, error)
    s = card["data"]["slots"][0]
    kind, shown = click(world, answers, card, "pick", "prince", out, {"slot": 0, "start": s["start"]})
    text = str(shown)
    assert "Not booked" not in card_text(shown) and "not sure it was booked: please check your calendar" in text
    assert [a["state"] for a in ms.of_card(k.conn, card["id"])] == ["unclear"]
    assert "not sure it was booked" in rs.get(k.conn, rid)["answer"]                # the run is told, not "failed"


def test_a_refused_booking_is_still_not_booked(world, tmp_path, meter, monkeypatch):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Kenji"], "Refused", range="next_week")
    _flaky_create(monkeypatch, False, GraphError(400, "bad request"))
    s = card["data"]["slots"][0]
    kind, shown = click(world, answers, card, "pick", "prince", out, {"slot": 0, "start": s["start"]})
    assert "Not booked" in card_text(shown) and [a["state"] for a in ms.of_card(k.conn, card["id"])] == ["failed"]


# ---------------------------------------------------------------- 5. a restart never leaves "Checking…"

class Tell(Out):
    def __init__(self):
        super().__init__()
        self.told, self.updates = [], []

    async def post(self, activity):
        self.told.append(activity.text)
        return "m1"

    async def update(self, message_id, activity):
        self.updates.append((message_id, activity))


def _card_updates(tell, card):
    return [str(a) for mid, a in tell.updates if mid == card["message_id"]]


@pytest.mark.parametrize("doing", [True, False])
def test_after_a_restart_the_card_shows_the_final_state(world, tmp_path, meter, doing):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Sven"], f"Restart {doing}",
                                               range="next_week")
    assert card["message_id"]
    cs.claim(k.conn, card["id"], by=ID("prince"), by_name="Prince", verb="pick")     # clicked, then Max stopped
    if doing:
        ms.start(k.conn, f"max-r-{card['id']}", run_id=rid, card_id=card["id"], asker=ID("prince"), kind="book")
    assert "Checking the calendars again" in card_text(answers.view(cs.get(k.conn, card["id"])))
    tell = Tell()
    world["loop"].run_until_complete(answers.recover(lambda run: tell))
    after = cs.get(k.conn, card["id"])
    shown = card_text(answers.view(after))
    assert "Checking the calendars again" not in shown
    updated = _card_updates(tell, card)
    assert updated and "Checking the calendars again" not in updated[-1]
    if doing:
        assert after["data"]["unclear"] and "not sure it was booked" in shown
        assert [a["state"] for a in ms.of_card(k.conn, card["id"])] == ["unclear"]
    else:
        assert after["data"]["failed"] and "Not booked" in shown


# ---------------------------------------------------------------- 6. far dates: plain words, never a crash

def test_far_dates_are_plain_words(world, tmp_path, meter):
    k = world["k"]
    for date_ in ("date:9999-12-31", "date:0001-01-01"):
        answers, brain = make(world, tmp_path, meter, [tool_call("get_calendar", range=date_)])
        ask(world, answers, personal(k, "prince", "what's on then?"))
        assert "too far from today" in tool_text(brain)
    answers, brain = make(world, tmp_path, meter, [
        tool_call("propose_meeting", people=["Praga"], title="Far", range="date:9999-12-31", at="10:00")])
    rid, _ = ask(world, answers, personal(k, "prince", "meet Praga on 31 Dec 9999 at 10"))
    assert "too far from today: at most 60 days" in tool_text(brain) and pending_card(world, rid) is None
    with pytest.raises(ValueError, match="too far"):
        mt.calendar_span("date:9999-12-31", NOW, TZ)


def test_other_time_far_away_or_in_the_past_is_refused_at_the_click(world, tmp_path, meter):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Praga"], "Far other", range="next_week")
    for day, words in (("9999-12-31", "too far from today"), ("0001-01-01", "in the past"),
                       ("2027-06-01", "too far from today")):
        kind, text = click(world, answers, card, "other", "prince", out, {"other_day": day, "other_time": "23:30"})
        assert kind == "message" and words in text, (day, text)
        assert cs.get(k.conn, card["id"])["state"] == "open"


# ---------------------------------------------------------------- 7. personal / confidential stay hidden

@pytest.mark.parametrize("sensitivity", ["normal", "personal", "confidential"])
def test_personal_and_confidential_events_are_hidden_in_a_shared_place(world, tmp_path, meter, sensitivity):
    from max.store import knowledge as kn
    k = world["k"]
    p = next(x for x in kn.places(k.conn) if x["name"] == "Product Planning > General")
    mail = {u["id"]: (u.get("mail") or "").lower() for u in world["loop"].run_until_complete(k.directory())}
    everyone = [mail[m] for m in p["members"] if mail.get(m) and m != ID("karthi")]
    add_event(world, "karthi", f"Health check {sensitivity}", "2026-12-10T01:00:00", people=everyone,
              sensitivity=sensitivity)
    answers, brain = make(world, tmp_path, meter, [tool_call("get_calendar", range="date:2026-12-10")])
    ask(world, answers, in_place(k, "karthi", "Product Planning > General", "@Max what do I have on the 10th?"))
    text = tool_text(brain)
    if sensitivity == "normal":                     # everyone here is invited: a normal meeting shows its title
        assert "Health check normal" in text
    else:
        assert f"Health check {sensitivity}" not in text and "a private event" in text


# ---------------------------------------------------------------- 8. a meeting that is over

def test_a_meeting_over_by_the_click_is_not_cancelled(world, tmp_path, meter):
    k = world["k"]
    add_event(world, "prince", "Soon over", "2026-12-01T06:00:00", people=[ADDR("praga")])
    answers, brain = make(world, tmp_path, meter, [
        tool_call("get_calendar", range="date:2026-12-01"),
        _find_then("cancel_meeting", "Soon over", reason="No longer needed"), confirm])
    rid, out = ask(world, answers, personal(k, "prince", "cancel soon over"))
    card = pending_card(world, rid, "meeting_cancel")
    answers._now = lambda: datetime(2026, 12, 1, 7, 0, tzinfo=timezone.utc)          # the card was clicked late
    kind, shown = click(world, answers, card, "approve", "prince", out)
    assert "Not cancelled" in card_text(shown) and "already over" in str(shown)
    assert not any(e["isCancelled"] for e in calendar_of(world, "prince", at("2026-12-01T06:00:00Z"),
                                                         at("2026-12-01T06:30:00Z")) if e["subject"] == "Soon over")


# ---------------------------------------------------------------- 9. the calendar's numbers are settings

def test_calendar_days_and_max_are_settings(tmp_path):
    m = LimitsStore(user_file=None).get().meetings
    assert (m.calendar_days, m.calendar_max) == (7, 40)
    for bad in ("calendar_days = 0", "calendar_max = 0", "calendar_max = 100000"):
        user = tmp_path / "limits.toml"
        write(user, f"[meetings]\n{bad}\n")
        store = LimitsStore(user_file=user)
        assert store.get().meetings.calendar_max == 40 and store.problem and bad.split()[0] in store.problem
    a, b, words = mt.calendar_span(None, NOW, timezone.utc, days=3)
    assert words == "the next 3 days" and (b - a) == timedelta(days=3)


def test_get_calendar_lists_at_most_calendar_max(world, tmp_path, meter):
    (tmp_path / "limits.toml").write_text("[agent]\nworking_card_after_s = 300\nrerank = false\nfact_check = false\n"
                                          "[meetings]\ncalendar_max = 1\n", encoding="utf-8")
    brain = Brain([tool_call("get_calendar", range="next_week")])
    answers = Answers(world["k"], LLM(brain, meter, ["main"]), LimitsStore(user_file=tmp_path / "limits.toml"))
    answers._now = lambda: NOW
    ask(world, answers, personal(world["k"], "prince", "what's on next week?"))
    text = tool_text(brain)
    assert len([x for x in text.splitlines() if x.startswith("[S")]) == 1 and "(more meetings" in text


def test_dates_stay_inside_the_limit():
    today = date(2026, 11, 27)
    assert mt.day_problem(date(2026, 12, 1), today, 60) == ""
    assert "in the past" in mt.day_problem(date(2026, 11, 1), today, 60)
    assert mt.day_problem(date(2026, 11, 1), today, 60, past_ok=True) == ""
    assert "too far" in mt.day_problem(date(9999, 12, 31), today, 60)
    assert "too far" in mt.day_problem(date(1, 1, 1), today, 60, past_ok=True)
