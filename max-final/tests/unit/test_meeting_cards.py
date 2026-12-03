"""Meetings, the cards (Step 9d), offline and free, over the real simulated Outlook: only the asker clicks; the time is
checked again at the click (taken: the same card shows who is now busy and new times); Book creates ONE Teams
meeting in everyone's calendar, marked as Max's; Move changes the same meeting; Cancel sends the reason; Deny and
expiry do nothing. The run goes on after the click and Max confirms with the time code gave him."""

from datetime import datetime, timedelta

from max.agent import meeting_tools as mt
from max.graph.client import path
from max.meetings import booking
from max.store import cards as cs
from max.store import meetings as ms
from max.store import runs as rs
from tests.unit.test_agent import ID, Out, buttons, card_text, last_tool, personal, say, tool_call, world  # noqa: F401
from tests.unit.test_meeting_tools import TZ, _find_then, all_buttons, ask, make, pending_card

ADDR = "{}@thirdwave.example".format


def click(world, answers, card, verb, who, out, inputs=None):
    async def go():
        got = await answers.card_action(card["id"], verb, ID(who), who.capitalize(), out, inputs or {})
        await answers.wait()
        return got
    return world["loop"].run_until_complete(go())


def seen(card, n):
    """What the n-th time button sends: its number and the exact start it shows (review round 2)."""
    return {"slot": n, "start": card["data"]["slots"][n]["start"]}


def graph(world, coro):
    return world["loop"].run_until_complete(coro)


def calendar_of(world, who, start, end):
    return graph(world, booking.calendar(world["k"].graph, ID(who), start, end))


def at(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def confirm(turns):
    """The model repeats what it was told (the answer checks need the time to come from a tool)."""
    return say(last_tool(turns).split(" Tell ")[0] + "\nSTATUS: answered")


def book_card(world, tmp_path, meter, people, title, **args):
    answers, brain = make(world, tmp_path, meter, [
        tool_call("propose_meeting", people=people, title=title, **args), confirm])
    rid, out = ask(world, answers, personal(world["k"], "prince", f"set up a meeting about {title}"))
    return answers, brain, rid, out, pending_card(world, rid)


def test_book_one_teams_meeting_in_everyones_calendar(world, tmp_path, meter):
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Praga", "Rachitaa"], "Price list",
                                               duration_min=30, range="next_week", agenda=["New prices"])
    slot = card["data"]["slots"][1]
    kind, shown = click(world, answers, card, "pick", "prince", out, seen(card, 1))
    assert kind == "card" and "✅ Meeting booked" in card_text(shown)
    when = mt.when_text(at(slot["start"]), at(slot["end"]), TZ)
    assert when in str(shown) and "invites sent from Prince's calendar" in card_text(shown)
    assert [a for a in shown["actions"] if a["type"] == "Action.OpenUrl"][0]["title"] == "Join meeting"
    for who in ("prince", "praga", "rachitaa"):
        evs = [e for e in calendar_of(world, who, at(slot["start"]), at(slot["end"])) if e["subject"] == "Price list"]
        assert len(evs) == 1 and evs[0]["categories"] == ["Max"] and evs[0]["isOnlineMeeting"]
        assert evs[0]["onlineMeeting"]["joinUrl"].startswith("https://teams.microsoft.com/l/meetup-join/")
    mine = [e for e in calendar_of(world, "prince", at(slot["start"]), at(slot["end"])) if e["subject"] == "Price list"]
    assert mine[0]["isOrganizer"] and "New prices" in mine[0]["body"]["content"]
    action = ms.of_card(world["k"].conn, card["id"])
    assert [(a["kind"], a["state"], a["event_id"]) for a in action] == [("book", "done", mine[0]["id"])]
    run = rs.get(world["k"].conn, rid)
    assert run["state"] == "done" and when in run["answer"]                 # Max confirms with code's time
    # a second click changes nothing: one meeting
    kind, again = click(world, answers, card, "pick", "prince", out, {"slot": 0})
    assert "✅ Meeting booked" in card_text(again)
    assert len([e for e in calendar_of(world, "praga", at(slot["start"]) - timedelta(days=7),
                                       at(slot["end"]) + timedelta(days=7)) if e["subject"] == "Price list"]) == 1


def test_only_the_asker_can_book(world, tmp_path, meter):
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Praga"], "Only Prince", range="next_week")
    kind, text = click(world, answers, card, "pick", "praga", out, {"slot": 0})
    assert kind == "message" and text.startswith("Only Prince can book this meeting")
    assert cs.get(world["k"].conn, card["id"])["state"] == "open"
    kind, view = click(world, answers, card, "refresh", "praga", out)
    assert all_buttons(view) == []                                              # status only for Praga
    kind, view = click(world, answers, card, "refresh", "prince", out)
    assert "Deny" in buttons(view)


def test_a_time_taken_meanwhile_shows_who_and_new_times(world, tmp_path, meter):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Kenji"], "Production slots",
                                               range="next_week")
    first = card["data"]["slots"][0]
    # Kenji books something himself at that time
    graph(world, k.graph.post(path("users", ID("kenji"), "events"), {
        "subject": "Line check", "start": {"dateTime": first["start"][:-1], "timeZone": "UTC"},
        "end": {"dateTime": first["end"][:-1], "timeZone": "UTC"}}))
    kind, shown = click(world, answers, card, "pick", "prince", out, seen(card, 0))
    now = cs.get(k.conn, card["id"])
    assert now["state"] == "open" and "That time was just taken: Kenji Mori is now busy" in now["data"]["notice"]
    assert first["start"] not in [s["start"] for s in now["data"]["slots"]] and now["data"]["slots"]
    assert "Line check" not in str(shown) and "Deny" in buttons(shown)         # never his meeting's title
    assert not [e for e in calendar_of(world, "prince", at(first["start"]), at(first["end"]))
                if e["subject"] == "Production slots"]                       # nothing booked
    assert rs.get(k.conn, rid)["state"] == "waiting_approval"


def test_other_time_is_checked_by_code(world, tmp_path, meter):
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Praga"], "Other time", range="next_week")
    kind, text = click(world, answers, card, "other", "prince", out, {"other_day": "", "other_time": ""})
    assert kind == "message" and text == "Pick a day and a time first."
    # Mon 30 Nov 14:30: Praga's focus time (no title shown, only that she is busy)
    kind, shown = click(world, answers, card, "other", "prince", out, {"other_day": "2026-11-30", "other_time": "14:30"})
    d = cs.get(world["k"].conn, card["id"])["data"]
    assert "Mon 30 Nov 14:30 doesn't work: Praga is busy then" in d["notice"] and "Focus" not in str(shown)
    kind, shown = click(world, answers, card, "other", "prince", out, {"other_day": "2026-12-04", "other_time": "16:30"})
    assert "✅ Meeting booked" in card_text(shown) and "Fri 4 Dec 16:30–17:00 JST" in str(shown)


def test_deny_books_nothing(world, tmp_path, meter):
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Sven"], "Denied one", range="next_week")
    kind, shown = click(world, answers, card, "deny", "prince", out)
    assert "Not booked" in card_text(shown) and "Nothing was booked." in card_text(shown)
    s = card["data"]["slots"][0]
    assert not [e for e in calendar_of(world, "sven", at(s["start"]) - timedelta(days=5),
                                       at(s["end"]) + timedelta(days=5)) if e["subject"] == "Denied one"]
    assert "said no" in last_tool(brain.turns[-1])


def test_an_unanswered_card_expires_and_nothing_is_booked(world, tmp_path, meter):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Lena"], "Expiring", range="next_week")
    k.conn.execute("UPDATE cards SET expires_at = '2000-01-01T00:00:00+00:00' WHERE id = ?", (card["id"],))
    n = world["loop"].run_until_complete(answers.expire_cards(lambda run: out))
    assert n == 1 and rs.get(k.conn, rid)["state"] == "expired"
    assert card_text(answers.view(cs.get(k.conn, card["id"]))) == "Expired. Nothing was booked."


def test_move_changes_the_same_meeting_and_its_own_time_doesnt_block(world, tmp_path, meter):
    k = world["k"]
    answers, brain = make(world, tmp_path, meter, [
        tool_call("get_calendar", range="date:2026-12-02"),
        _find_then("move_meeting", "Budget review", range="date:2026-12-02", at="11:15"), confirm])
    rid, out = ask(world, answers, personal(k, "prince", "move my budget review 15 minutes later"))
    card = pending_card(world, rid, "meeting_move")
    d = card["data"]
    assert d["found"] == "typed" and d["old_start"] == "2026-12-02T02:00:00Z"       # overlaps itself: still fine
    shown = answers.meeting_view(card, personal=True)
    assert "Move this meeting?" in card_text(shown) and "Move to Wed 2 Dec 11:15" in all_buttons(shown)
    before = [e for e in calendar_of(world, "karthi", at("2026-12-02T00:00:00Z"), at("2026-12-02T09:00:00Z"))
              if e["subject"] == "Budget review"][0]
    kind, shown = click(world, answers, card, "pick", "prince", out, seen(card, 0))
    assert "✅ Meeting moved" in card_text(shown) and "Wed 2 Dec 11:15–11:45 JST" in str(shown)
    after = [e for e in calendar_of(world, "karthi", at("2026-12-02T00:00:00Z"), at("2026-12-02T09:00:00Z"))
             if e["subject"] == "Budget review"]
    assert len(after) == 1 and after[0]["id"] == before["id"]                  # the same meeting, not a new one
    assert booking.start_end(after[0])[0] == at("2026-12-02T02:15:00Z")
    assert after[0]["onlineMeeting"] == before["onlineMeeting"]               # the same Teams link
    assert "Wed 2 Dec 11:15–11:45 JST" in rs.get(k.conn, rid)["answer"]


def test_move_stops_when_the_meeting_changed_meanwhile(world, tmp_path, meter):
    k = world["k"]
    answers, brain = make(world, tmp_path, meter, [
        tool_call("get_calendar", range="date:2026-12-01"),
        _find_then("move_meeting", "1:1 Prince / Praga", range="date:2026-12-03", at="17:00"), confirm])
    rid, out = ask(world, answers, personal(k, "prince", "move my 1:1 with Praga to Thursday 5 pm"))
    card = pending_card(world, rid, "meeting_move")
    graph(world, booking.move(k.graph, ID("prince"), card["data"]["event_id"], at("2026-12-01T03:30:00Z"),
                              at("2026-12-01T04:00:00Z")))                     # Prince moved it in Outlook himself
    kind, shown = click(world, answers, card, "pick", "prince", out, seen(card, 0))
    assert "Not moved" in card_text(shown) and "its time changed meanwhile" in str(shown)


def test_cancel_sends_the_reason_and_cancels_for_everyone(world, tmp_path, meter):
    k = world["k"]
    answers, brain = make(world, tmp_path, meter, [
        tool_call("get_calendar", range="date:2026-12-04"),
        _find_then("cancel_meeting", "Pricing weekly", reason="Prices are settled this week"), confirm])
    rid, out = ask(world, answers, personal(k, "prince", "cancel Friday's pricing weekly, prices are settled"))
    card = pending_card(world, rid, "meeting_cancel")
    shown = answers.meeting_view(card, personal=True)
    assert "Cancel this meeting?" in card_text(shown) and buttons(shown) == ["Cancel meeting", "Keep it"]
    assert "Prices are settled this week" in str(shown)
    kind, text = click(world, answers, card, "approve", "rachitaa", out)
    assert kind == "message" and "Only Prince can cancel" in text
    kind, shown = click(world, answers, card, "approve", "prince", out)
    assert "✅ Meeting cancelled" in card_text(shown)
    theirs = [e for e in calendar_of(world, "rachitaa", at("2026-12-04T00:00:00Z"), at("2026-12-04T09:00:00Z"))
              if e["subject"] == "Pricing weekly"]
    assert theirs and all(e["isCancelled"] for e in theirs)
    mail = graph(world, k.graph.get(path("users", ID("rachitaa"), "mailFolders", "inbox", "messages") + "?$top=50"))
    assert any(m["subject"] == "Canceled: Pricing weekly" and "Prices are settled this week" in m["body"]["content"]
               for m in mail["value"])
    assert "Pricing weekly" in rs.get(k.conn, rid)["answer"]


def test_after_a_restart_the_asker_hears_what_happened(world, tmp_path, meter):
    k = world["k"]
    answers, brain, rid, out, card = book_card(world, tmp_path, meter, ["Aiko"], "Restart", range="next_week")
    cs.claim(k.conn, card["id"], by=ID("prince"), by_name="Prince", verb="pick")     # clicked, then Max stopped
    ms.start(k.conn, "max-x", run_id=rid, card_id=card["id"], asker=ID("prince"), kind="book")
    told = []

    class Tell(Out):
        async def post(self, activity):
            told.append(activity.text)
            return "m1"
    n = world["loop"].run_until_complete(answers.recover(lambda run: Tell()))
    assert n == 1 and "please check your calendar" in told[0] and rs.get(k.conn, rid)["state"] == "failed"
