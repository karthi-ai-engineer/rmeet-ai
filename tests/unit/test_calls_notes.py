"""Step 13b, track A: "Max, note that ..." said in the call -> a decision card in the meeting chat that only the speaker
confirms (in code, no AI), and "Max, what did I miss?" said aloud (Max only points to the chat). Fakes only (the
agent, the voice server, the call socket, the card sender); audio time only."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import pytest

from ai_usage import Blocked
from max.calls import called, notes
from max.clock import Clock
from max.store import cards as cs
from max.store import memory as mem
from tests.unit.test_calls_fakes import FakeHear, FakeSocket, hello, play
from tests.unit.test_calls_pause import CHAT, buttons, ended, heard, join, make, meeting_conn, says, started
from tests.unit.test_calls_service import BUDGET, OTHER, QUESTION
from tests.unit.test_calls_speak import LINE, FakeAsk, FakeVoice, NameCheck, play_from, until

NOTE = "Max, note that we go with the blue banner."
NOTED = "Noted. It's in the chat to confirm."
PLACE = f"chat:{CHAT}"


def words(card) -> str:
    """Every text on a card (also inside containers)."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "TextBlock":
                out.append(x.get("text", ""))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(card.get("body"))
    return " ".join(out)


def note_cards(calls):
    return cs.of_kind(calls.meetings, "call_note")


def decisions(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM decisions ORDER BY id")]


def talk(calls, streams, until_ms, done, people=None, extra=None, then=None, **hello_kw):
    """One call: people say their lines; wait until done(ws, call); then(ws, call) (async) runs before the end."""
    async def scenario():
        ws = FakeSocket()
        hello(ws, people=people or {4: "Karthi"}, **hello_kw)
        for msg in extra or []:
            ws.text(**msg)
        play(ws, streams, until_ms)
        task, call = await started(calls, ws)
        await until(lambda: done(ws, call))
        result = await then(ws, call) if then else None
        await ended(ws, task)
        return ws, call, result
    return asyncio.run(scenario())


def noted_card(meter, **settings):
    """A call where Karthi said NOTE; the call ended. Returns (calls, the note card, the call)."""
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}), **settings)
    ws, call, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    [card] = note_cards(calls)
    return calls, card, call


def act(calls, card, verb, user="aad-karthi", name="Karthi", inputs=None):
    return asyncio.run(calls.card_action(cs.get(calls.meetings, card["id"]), verb, user, name, None, inputs=inputs))


# ---------------------------------------------------------------- hearing a note

def test_note_that_makes_card_with_exact_line(meter):
    calls, card, call = noted_card(meter)
    d = card["data"]
    assert d["quote"] == NOTE and d["what"] == "we go with the blue banner."
    assert (d["speaker_id"], d["speaker_name"], d["call_id"], d["line_n"], d["chat_id"], d["subject"]) == \
        ("aad-karthi", "Karthi", call.row_id, 1, CHAT, "Launch sync")
    assert d["utc"].startswith("2026-12-07T01:00:0") and d["at_text"] == "10:00"          # team time (Tokyo)
    assert card["allowed"] == ["aad-karthi"] and card["allowed_mri"] == ["29:aad-karthi"] and card["run_id"] is None
    assert card["conversation"] == CHAT and card["message_id"] == "msg-2" and card["state"] == "open"
    made, ends = datetime.fromisoformat(card["created_at"]), datetime.fromisoformat(card["expires_at"])
    assert timedelta(minutes=119) < ends - made <= timedelta(minutes=120)                  # note_expire_min
    posted = calls.cards.posted[1]
    assert posted["refresh"]["userIds"] == ["29:aad-karthi"] and buttons(posted) == []
    assert NOTE in words(posted) and "Waiting for Karthi to confirm." in words(posted)
    assert "— Karthi, 10:00 in the call" in words(posted)
    assert buttons(calls.card_view(card, personal=True)) == ["confirm", "edit", "dismiss"]


def test_note_that_uses_no_ai_and_no_agent(meter):
    check, ask = NameCheck(), FakeAsk()
    calls = make(meter, ask=ask, voice=FakeVoice(), check=check, hear=FakeHear({QUESTION: NOTE}))
    ws, call, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    assert check.prompts == [] and ask.calls == [] and says(ws) == [NOTED]
    assert [(m["line"]["text"], m["line"]["for_max"]) for m in ws.of("heard")] == [(NOTE, None)]   # still in the text


def test_note_without_text_asks_for_it(meter):
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: "Max, note that."}))
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    assert says(ws) == ["Say it with the decision."] and note_cards(calls) == []


@pytest.mark.parametrize("text,what", [
    ("Max, note that we ship Monday.", "we ship Monday."),
    ("max note that we ship", "we ship"),
    ("OK Max, please note that: the budget is 5000.", "the budget is 5000."),
    ("Hey Macs, note that we go blue", "we go blue"),
    ("Max, note that.", ""),
    ("Max, note that", ""),
    ("Did you note that, Max?", None),
    ("Max, notice that the doors open", None),
    ("Max, don't note that", None),
    ("So Max, note that we ship", None),
    ("I told Max, note that we ship", None),
    ("Note that, Max, we ship", None),
    ("The max note that we have", None),
    ("Max, can you note that we ship", None),
])
def test_note_lookalikes_make_no_card(text, what):
    assert called.said_note(text, ["max", "macs"], ["note that"]) == what


def test_note_lookalike_in_a_call_goes_the_normal_way(meter):
    check = NameCheck()
    calls = make(meter, voice=FakeVoice(), check=check, hear=FakeHear({QUESTION: "Did you note that, Max?"}))
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: ws.of("heard"))
    assert note_cards(calls) == [] and len(check.prompts) == 1


def test_split_name_then_note_line_makes_no_card(meter):
    """D1 was cut in the plan review: "Max." then "Note that ..." as two lines is not a note (say it in one)."""
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: "Max.", BUDGET: "Note that we go with blue."}))
    ws, _, _ = talk(calls, {4: [(0, 1000, QUESTION), (2500, 4000, BUDGET)]}, 6000,
                    lambda ws, call: len(ws.of("heard")) == 2)
    assert note_cards(calls) == [] and NOTED not in says(ws)


def test_note_with_question_only_card(meter):
    ask, check = FakeAsk(), NameCheck()
    calls = make(meter, ask=ask, check=check, voice=FakeVoice(),
                 hear=FakeHear({QUESTION: "Max, note that we go with blue, right?"}))
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    assert [c["data"]["what"] for c in note_cards(calls)] == ["we go with blue, right?"]
    assert ask.calls == [] and check.prompts == [] and says(ws) == [NOTED]


def test_long_note_is_cut_on_card(meter):
    long = "Max, note that " + "we go with the blue banner and the big font " * 4
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: long}), note_max_chars=40)
    talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    [card] = note_cards(calls)
    for k in ("quote", "what"):
        assert len(card["data"][k]) <= 40 and card["data"][k].endswith("…")
    assert card["data"]["quote"].startswith("Max, note that we go")


def test_note_inside_pause_makes_no_card(meter):
    hear = FakeHear({QUESTION: NOTE})
    calls = make(meter, voice=FakeVoice(), hear=hear)

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi"})
        task, call = await started(calls, ws)
        calls.pause(CHAT, "aad-prince", "Prince")
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        await until(lambda: call.door_ms >= 2980)
        await ended(ws, task)
        return ws

    ws = asyncio.run(scenario())
    assert hear.calls == [] and note_cards(calls) == [] and says(ws) == []


def test_pause_wins_over_note(meter):
    """ "Max, pause." takes longer to hear than the note said right after it: the note is thrown away, no card."""
    hear = FakeHear({OTHER: "Max, pause.", QUESTION: "Max, note that we go with blue."}, delays={OTHER: 0.3})
    calls = make(meter, voice=FakeVoice(), hear=hear)
    ws, call, _ = talk(calls, {4: [(0, 1000, OTHER)], 1: [(1500, 3000, QUESTION)]}, 5000,
                       lambda ws, call: call.paused and len(hear.calls) == 2 and not call.transcript.pending,
                       people={4: "Karthi", 1: "Prince"})
    assert heard(ws) == ["Max, pause."] and note_cards(calls) == [] and says(ws) == []
    assert call.commands == {}                                       # the dropped note left nothing behind


def test_max_own_line_never_notes(meter):
    hear = FakeHear({QUESTION: NOTE, BUDGET: "The budget is fine."})
    calls = make(meter, voice=FakeVoice(), hear=hear)

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi"})
        play(ws, {0: [(0, 1500, QUESTION)]}, 3000)                  # Max's own voice (speaker 0)
        play_from(ws, 4, 3000, [(3000, 4500, BUDGET)], 6000)
        task, call = await started(calls, ws)
        await until(lambda: ws.of("heard"))
        await ended(ws, task)
        return ws

    ws = asyncio.run(scenario())
    assert heard(ws) == ["The budget is fine."] and note_cards(calls) == []


def test_guest_note_is_refused_politely(meter):
    guest = {"type": "participant", "index": 5, "user_id": "guest:1", "name": "Visitor", "joined": True}
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}))
    ws, _, _ = talk(calls, {5: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws), people={5: "Visitor"},
                    extra=[guest])                                   # (the door names index 5 a guest)
    assert says(ws) == ["Sorry, I can only take notes for people from the team."] and note_cards(calls) == []

    async def is_guest(chat_id, user_id):                            # real Teams: a guest with a normal account id
        return user_id == "aad-karthi"

    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}), is_guest=is_guest)
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    assert says(ws) == ["Sorry, I can only take notes for people from the team."] and note_cards(calls) == []


def test_note_by_non_chat_member_refused(meter):
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}))
    ws, call, _ = talk(calls, {3: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws), people={3: "Praga"})
    assert says(ws) == ["I can only note this for people in the meeting chat."] and note_cards(calls) == []
    assert call.notes_made == 0                                      # a refusal uses none of the call's notes


def test_same_note_twice_one_card(meter):
    """Two laptops in one room (or an echo): the same words again within note_repeat_s make no second card."""
    hear = FakeHear({QUESTION: NOTE, BUDGET: "Max, note that we go with the blue banner"})
    calls = make(meter, voice=FakeVoice(), hear=hear)
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)], 1: [(3000, 4500, BUDGET)]}, 6000,
                    lambda ws, call: len(says(ws)) == 2, people={4: "Karthi", 1: "Prince"})
    assert len(note_cards(calls)) == 1 and sorted(says(ws)) == sorted([NOTED, "It's already in the chat."])


def test_same_note_words_count_numbers():
    assert notes.same_words("We go with the blue banner.") == notes.same_words("we go with the BLUE banner")
    assert notes.same_words("The budget is 5000.") != notes.same_words("The budget is 6000.")


def test_two_notes_at_once_two_cards(meter):
    hear = FakeHear({QUESTION: NOTE, BUDGET: "Max, note that the launch is on Monday."})
    calls = make(meter, voice=FakeVoice(), hear=hear)
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)], 1: [(500, 2000, BUDGET)]}, 4000,
                    lambda ws, call: len(says(ws)) == 2, people={4: "Karthi", 1: "Prince"})
    got = sorted((c["data"]["what"], c["allowed"][0]) for c in note_cards(calls))
    assert got == [("the launch is on Monday.", "aad-prince"), ("we go with the blue banner.", "aad-karthi")]
    assert says(ws) == [NOTED, NOTED] and len(calls.cards.posted) == 3


def test_note_during_answer_card_at_once(meter):
    gate = asyncio.Event()
    ask = FakeAsk(gate=gate)
    hear = FakeHear({QUESTION: "Max, when is the launch?", BUDGET: NOTE})
    calls = make(meter, ask=ask, voice=FakeVoice(), hear=hear)

    async def then(ws, call):
        assert ask.running == 1 and says(ws) == []                   # the card is there while Max still thinks
        gate.set()
        await until(lambda: len(says(ws)) == 2)

    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)], 1: [(2500, 4000, BUDGET)]}, 6000,
                    lambda ws, call: ask.calls and len(calls.cards.posted) == 2, then=then,
                    people={4: "Karthi", 1: "Prince"})
    assert says(ws) == [LINE, NOTED]                                 # "Noted." waits for the answer


def test_noted_does_not_open_followup(meter):
    check = NameCheck()
    hear = FakeHear({QUESTION: NOTE, BUDGET: "and who owns it?"})
    calls = make(meter, voice=FakeVoice(), hear=hear, check=check)

    async def then(ws, call):
        d = call.door_ms
        play_from(ws, 4, d + 20, [(d + 500, d + 2000, BUDGET)], d + 4000)     # 1-2 s after "Noted.", no "Max"
        await until(lambda: len(ws.of("heard")) == 2)

    ws, call, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000,
                       lambda ws, call: says(ws) and call.filler is None, then=then)
    assert says(ws) == [NOTED] and call.spoke_end_ms is None and check.prompts == []


def test_note_works_when_budget_spent(meter, monkeypatch):
    def spent(*a, **kw):
        raise Blocked("the calls budget for today is used up")

    monkeypatch.setattr(meter, "check", spent)
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}))
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    assert says(ws) == [NOTED] and len(note_cards(calls)) == 1


def test_note_in_off_place_refused(meter):
    conn = meeting_conn()
    conn.execute("INSERT INTO place_settings (place_key, reading_on, changed_at) VALUES (?, 0, ?)",
                 (PLACE, "2026-12-07T00:00:00Z"))
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}), conn=conn)
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    assert says(ws) == ["I'm not reading this chat, so I can't note decisions here."] and note_cards(calls) == []


def test_note_words_from_settings(meter):
    check = NameCheck()
    hear = FakeHear({QUESTION: "Max, remember that we ship Monday.", BUDGET: "Max, note that we ship Tuesday."})
    calls = make(meter, voice=FakeVoice(), hear=hear, check=check, note_words=["remember that"])
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION), (3000, 4500, BUDGET)]}, 6000,
                    lambda ws, call: says(ws) and len(ws.of("heard")) == 2)
    assert [c["data"]["what"] for c in note_cards(calls)] == ["we ship Monday."]
    assert len(check.prompts) == 1                                   # "note that" is not a note word now


def test_notes_per_call_cap(meter):
    hear = FakeHear({QUESTION: NOTE, BUDGET: "Max, note that the launch is on Monday."})
    calls = make(meter, voice=FakeVoice(), hear=hear, notes_per_call=1)
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION), (3000, 4500, BUDGET)]}, 6000,
                    lambda ws, call: len(says(ws)) == 2)
    assert len(note_cards(calls)) == 1
    assert sorted(says(ws)) == sorted([NOTED, "I can't take more notes in this call; type it in the chat."])
    calls = make(meter, voice=FakeVoice(), hear=hear, notes_per_call=0)       # 0 = no limit
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION), (3000, 4500, BUDGET)]}, 6000,
                    lambda ws, call: len(says(ws)) == 2)
    assert len(note_cards(calls)) == 2 and says(ws) == [NOTED, NOTED]


class SlowNoted(FakeVoice):
    """The voice server is slow to render "Noted." (until the gate opens)."""

    def __init__(self, gate):
        super().__init__()
        self.gate, self.rendering = gate, False

    async def speak(self, text):
        if text == NOTED:
            self.rendering = True
            await self.gate.wait()
        return await super().speak(text)


def test_noted_render_does_not_hold_the_answer_lock(meter):
    gate = asyncio.Event()
    ask = FakeAsk()
    hear = FakeHear({QUESTION: NOTE, BUDGET: "Max, when is the launch?"})
    calls = make(meter, ask=ask, voice=SlowNoted(gate), hear=hear)

    async def then(ws, call):
        assert not call.asking.locked()                              # "Noted." is being rendered, not holding it
        d = call.door_ms
        join(ws, 1, "Prince")
        play_from(ws, 1, d + 20, [(d + 200, d + 1700, BUDGET)], d + 3500)
        await until(lambda: ask.calls and len(says(ws)) == 1)        # the question was answered meanwhile
        gate.set()
        await until(lambda: len(says(ws)) == 2)

    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000,
                    lambda ws, call: calls.voice.rendering, then=then)
    assert says(ws) == [LINE, NOTED]


def test_confirm_failure_keeps_card_open_and_logs_nothing(meter, monkeypatch):
    calls, card, _ = noted_card(meter)

    def broken(*a, **kw):
        raise RuntimeError("disk full")

    monkeypatch.setattr(notes.plans, "add_decision", broken)
    assert act(calls, card, "confirm") == ("message", "Sorry, that didn't work. Please try again.")
    row = cs.get(calls.meetings, card["id"])
    assert row["state"] == "open" and "decision_id" not in row["data"] and decisions(calls.meetings) == []
    monkeypatch.undo()
    kind, view = act(calls, card, "confirm")                         # trying again works
    assert kind == "card" and "Logged by Karthi" in words(view) and len(decisions(calls.meetings)) == 1


def test_note_card_post_fails_cleanly(meter):
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}))
    calls.cards.fail_from = 2                                        # the notice goes out, the note card doesn't
    ws, call, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    assert says(ws) == ["I couldn't put it in the chat; please type it there."]
    assert note_cards(calls) == [] and call.notes_made == 0          # no card row left behind


def test_said_catch_up_points_to_chat(meter):
    check, ask = NameCheck(), FakeAsk()
    calls = make(meter, ask=ask, check=check, voice=FakeVoice(), hear=FakeHear({QUESTION: "Max, what did I miss?"}))
    ws, _, _ = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws))
    assert says(ws) == ["Type it in the chat and I'll send it to you privately."]
    assert check.prompts == [] and ask.calls == [] and note_cards(calls) == []


@pytest.mark.parametrize("text,wanted", [
    ("Max, what did I miss?", True), ("What did I miss, Max?", True), ("Hey Max, catch me up please", True),
    ("Max, what have I missed?", True), ("What did I miss?", False), ("Max, what did I miss about the budget?", False),
    ("Max, what did Prince miss?", False),
])
def test_said_catch_up_rule(text, wanted):
    words_ = ["what did i miss", "what have i missed", "catch me up"]
    assert called.said_catch_up(text, ["max", "macs"], words_) is wanted


# ---------------------------------------------------------------- clicks on the note card

def test_only_speaker_can_click_note_card(meter):
    calls, card, _ = noted_card(meter)
    for verb in ("confirm", "edit", "dismiss", "save"):
        assert act(calls, card, verb, "aad-prince", "Prince") == ("message", "Only Karthi can confirm this.")
    kind, view = act(calls, card, "refresh", "aad-prince", "Prince")
    assert kind == "card" and buttons(view) == [] and "Waiting for Karthi to confirm." in words(view)
    kind, view = act(calls, card, "refresh")
    assert buttons(view) == ["confirm", "edit", "dismiss"]
    assert decisions(calls.meetings) == [] and cs.get(calls.meetings, card["id"])["state"] == "open"


def test_note_card_first_click_wins(meter):
    calls, card, _ = noted_card(meter)

    async def both():
        c = cs.get(calls.meetings, card["id"])
        return await asyncio.gather(calls.card_action(c, "confirm", "aad-karthi", "Karthi", None),
                                    calls.card_action(c, "confirm", "aad-karthi", "Karthi", None))

    a, b = asyncio.run(both())
    assert a[0] == b[0] == "card" and "Logged by Karthi" in words(a[1]) and "Logged by Karthi" in words(b[1])
    assert len(decisions(calls.meetings)) == 1


def test_confirm_after_call_ended(meter):
    """No running call (it ended, or Max restarted): notes.py works from the database alone."""
    calls, card, call = noted_card(meter)
    out = calls.cards
    kind, view = asyncio.run(notes.note_action(calls.meetings, cs.get(calls.meetings, card["id"]), "confirm",
                                               "aad-karthi", "Karthi", {}, calls.limits, Clock(), out=out))
    assert kind == "card" and "Logged by Karthi, " in words(view) and buttons(view) == []
    [d] = decisions(calls.meetings)
    assert (d["source"], d["place_key"], d["message_id"], d["call_id"], d["line_n"], d["call_subject"]) == \
        ("call", PLACE, f"call:{call.row_id}:1", call.row_id, 1, "Launch sync")
    assert (d["quote"], d["what"], d["decided_by"], d["decided_by_name"], d["logged_by"], d["thread_root"]) == \
        (NOTE, "we go with the blue banner.", "aad-karthi", "Karthi", "aad-karthi", None)
    assert d["decided_at"] == card["data"]["utc"] and d["state"] == "active"
    assert out.updated[-1][0] == "msg-2" and "Logged by Karthi" in words(out.updated[-1][1])   # everyone sees it
    assert cs.get(calls.meetings, card["id"])["data"]["decision_id"] == d["id"]


def test_two_confirms_across_restart_one_decision(meter):
    calls, card, _ = noted_card(meter)
    act(calls, card, "confirm")
    cs.reopen(calls.meetings, card["id"])                            # e.g. a restart before the click was kept
    again = make(meter, conn=calls.meetings)                         # a new Max after the restart
    kind, view = act(again, card, "confirm")
    assert kind == "card" and "Logged by Karthi" in words(view)
    assert len(decisions(calls.meetings)) == 1


def test_draft_note_expires(meter):
    calls, card, _ = noted_card(meter)
    calls.meetings.execute("UPDATE cards SET expires_at = '2020-01-01T00:00:00+00:00' WHERE id = ?", (card["id"],))
    assert "Expired, nothing was logged." in words(calls.card_view(cs.get(calls.meetings, card["id"])))
    assert [c["id"] for c in cs.due(calls.meetings)] == [card["id"]]
    assert act(calls, card, "confirm") == ("message", "This expired.")      # before the expiry job ran
    assert cs.get(calls.meetings, card["id"])["state"] == "expired" and decisions(calls.meetings) == []
    activity = calls.expire_card(cs.get(calls.meetings, card["id"]))        # for Answers.expire_cards
    assert "Expired, nothing was logged." in words(activity.attachments[0].content)
    notice = cs.of_kind(calls.meetings, "call_notice")[0]
    assert calls.expire_card(notice) is None


def test_edit_note_logs_edited_what_keeps_quote(meter):
    calls, card, _ = noted_card(meter)
    kind, view = act(calls, card, "edit")
    field = next(b for b in view["body"] if b.get("type") == "Input.Text")
    assert field["id"] == "text" and field["value"] == "we go with the blue banner."
    assert buttons(view) == ["save", "cancel"] and cs.get(calls.meetings, card["id"])["state"] == "open"
    assert buttons(act(calls, card, "cancel")[1]) == ["confirm", "edit", "dismiss"]
    kind, view = act(calls, card, "save", inputs={"text": "  We go with the   green banner. "})
    assert kind == "card" and "We go with the green banner." in words(view)
    [d] = decisions(calls.meetings)
    assert d["what"] == "We go with the green banner." and d["quote"] == NOTE


def test_empty_edit_refused(meter):
    calls, card, _ = noted_card(meter)
    assert act(calls, card, "save", inputs={"text": "   "}) == ("message", "Write the decision, or Dismiss.")
    assert cs.get(calls.meetings, card["id"])["state"] == "open" and decisions(calls.meetings) == []


def test_edit_by_non_speaker_or_expired_refused(meter):
    calls, card, _ = noted_card(meter)
    assert act(calls, card, "edit", "aad-prince", "Prince") == ("message", "Only Karthi can confirm this.")
    calls.meetings.execute("UPDATE cards SET expires_at = '2020-01-01T00:00:00+00:00' WHERE id = ?", (card["id"],))
    assert act(calls, card, "edit") == ("message", "This expired.")
    assert act(calls, card, "save", inputs={"text": "x"})[0] == "card"    # expired now: just the expired view
    assert decisions(calls.meetings) == []


def test_dismiss_logs_nothing(meter):
    calls, card, _ = noted_card(meter)
    kind, view = act(calls, card, "dismiss")
    assert kind == "card" and "Dismissed by Karthi. Nothing was logged." in words(view) and buttons(view) == []
    kind, view = act(calls, card, "confirm")                         # too late: it stays dismissed
    assert "Dismissed by Karthi" in words(view) and decisions(calls.meetings) == []


def test_leaver_cannot_confirm(meter):
    calls, card, _ = noted_card(meter)
    mem.left(calls.meetings, "aad-karthi", "Karthi")
    kind, text = act(calls, card, "confirm")
    assert kind == "message" and "no longer" in text and decisions(calls.meetings) == []


def test_note_card_works_while_paused(meter):
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}))

    async def then(ws, call):
        calls.pause(CHAT, "aad-prince", "Prince")
        card = note_cards(calls)[0]
        return await calls.card_action(card, "confirm", "aad-karthi", "Karthi", None)

    ws, call, (kind, view) = talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws), then=then)
    assert kind == "card" and "Logged by Karthi" in words(view) and len(decisions(calls.meetings)) == 1


def test_note_across_midnight_team_day(meter):
    """Said at 23:59 team time, confirmed after midnight: the decision keeps the line's own time (UTC) and the card
    shows when it was said in team time."""
    calls = make(meter, voice=FakeVoice(), hear=FakeHear({QUESTION: NOTE}))
    talk(calls, {4: [(0, 1500, QUESTION)]}, 3000, lambda ws, call: says(ws), started="2026-12-07T14:59:00Z")
    [card] = note_cards(calls)
    assert card["data"]["at_text"] == "23:59" and "— Karthi, 23:59 in the call" in words(calls.card_view(card))
    act(calls, card, "confirm")
    [d] = decisions(calls.meetings)
    assert d["decided_at"] == card["data"]["utc"] and d["decided_at"].startswith("2026-12-07T14:59")


def test_note_card_views_without_the_calls_service(meter):
    """Answers routes call_note cards to notes.py when there is no Calls service (calls turned off)."""
    calls, card, _ = noted_card(meter)
    card = cs.get(calls.meetings, card["id"])
    assert buttons(notes.note_view(card, personal=True)) == ["confirm", "edit", "dismiss"]
    assert buttons(notes.note_view(card, personal=True, editing=True)) == ["save", "cancel"]
    kind, view = asyncio.run(notes.note_action(calls.meetings, card, "refresh", "aad-karthi", "Karthi", {},
                                               calls.limits, Clock()))
    assert kind == "card" and buttons(view) == ["confirm", "edit", "dismiss"]


def test_notice_card_actions_unchanged(meter):
    """13a callers pass `out` positionally and no inputs; the notice has no personal view."""
    calls = make(meter)

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        task, call = await started(calls, ws)
        card = cs.get(calls.meetings, call.notice_card)
        got = await calls.card_action(card, "pause", "aad-prince", "Prince", None)
        await ended(ws, task)
        return got, calls.card_view(card, personal=True)

    (kind, view), notice = asyncio.run(scenario())
    assert kind == "card" and buttons(view) == ["resume"] and buttons(notice) == ["pause"]
