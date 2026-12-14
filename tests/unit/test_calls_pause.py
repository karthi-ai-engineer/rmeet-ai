"""Step 13a: pause / resume (the notice card, "Max, pause."), and "One moment." when an answer is slow. Fakes only
(the agent, the voice server, the call socket, the card sender); audio time only."""

from __future__ import annotations

import asyncio
import json

import pytest

from max.agent.service import Answers
from max.calls import Calls, called
from datetime import datetime, timezone

from max.clock import Clock, iso
from max.llm import LLM
from max.store import calls as cstore
from max.store import cards as cs
from max.store import knowledge as kn
from tests.unit.test_calls_fakes import KEY, CallLimits, FakeHear, FakeSocket, LoudDetector, hello, meeting_db, play
from tests.unit.test_calls_service import BUDGET, FOURTH, OTHER, QUESTION
from tests.unit.test_calls_speak import (LINE, FakeAsk, FakeVoice, NameCheck, after, max_frames, play_from, states,
                                         until)

CHAT = "19:meeting-launch"


class FakeCardOut:
    """Stands in for the Teams sender of the meeting chat: posted and updated cards, and the chat's members (Step 13b:
    the note card's speaker; `fail_from` = the post number from which posting fails)."""

    def __init__(self, members=("prince", "karthi", "rachitaa", "mei")):
        self.posted, self.updated = [], []
        self.members_list = [{"mri": f"29:aad-{n}", "aad": f"aad-{n}", "name": n.title()} for n in members]
        self.fail_from: int | None = None
        self.members_error: Exception | None = None

    def __call__(self, chat_id):
        return self

    async def post(self, activity):
        if self.fail_from is not None and len(self.posted) + 1 >= self.fail_from:
            raise RuntimeError("Teams said no")
        self.posted.append(activity.attachments[0].content)
        return f"msg-{len(self.posted)}"

    async def members(self):
        if self.members_error is not None:
            raise self.members_error
        return list(self.members_list)

    async def update(self, message_id, activity):
        self.updated.append((message_id, activity.attachments[0].content))

    def last(self):
        return self.updated[-1][1] if self.updated else self.posted[-1]


def texts(card):
    return " ".join(b.get("text", "") for b in card["body"])


def buttons(card):
    return [a["verb"] for a in card.get("actions") or []]


def meeting_conn():
    """The meeting (Prince, Karthi, Rachitaa invited) and its chat (Mei is in the chat too)."""
    conn = meeting_db()
    people = [{"aad": f"aad-{n}", "name": n.title(), "kind": "required"} for n in ("prince", "karthi", "rachitaa")]
    conn.execute("UPDATE meetings SET people = ?", (json.dumps(people),))
    kn.upsert_place(conn, key=f"chat:{CHAT}", kind="chat", graph_id=CHAT, name="Launch sync",
                    members=["aad-prince", "aad-karthi", "aad-rachitaa", "aad-mei"], chat_type="meeting")
    return conn


def make(meter, *, ask=None, voice=None, hear=None, check=None, conn=None, cards=True, clock=None, is_guest=None,
         **settings):
    posted = []

    async def chat_out(chat_id, text):
        posted.append(text)

    out = FakeCardOut() if cards else None
    calls = Calls(hear or FakeHear({QUESTION: "Max, when is the launch?"}), LLM(check or NameCheck(), meter, ["main"]),
                  conn or meeting_conn(), chat_out, clock or Clock(), CallLimits(**{"one_moment_s": 0, **settings}),
                  key=KEY, detector=LoudDetector(), ask=ask, voice=voice, card_out=out, is_guest=is_guest)
    calls.heard_face_s = 0
    calls.pace_s = 0
    calls.now = lambda: 0.0
    calls.posted, calls.cards = posted, out
    return calls


def join(ws, index, name):
    """Someone comes into the call (introduced just before they talk: with the real-time clock frozen in these tests,
    a person introduced early who never talks would hold every later line back until the call ends)."""
    ws.text(type="participant", index=index, user_id=f"aad-{name.lower()}", name=name, joined=True)


def heard(ws):
    return [m["line"]["text"] for m in ws.of("heard")]


def says(ws):
    return [m["text"] for m in ws.of("say")]


async def started(calls, ws):
    """Run the call in the background until Max's card is posted."""
    task = asyncio.create_task(calls.handle(ws))
    await until(lambda: calls.call_in(CHAT) is not None and (calls.cards is None or calls.cards.posted))
    return task, calls.call_in(CHAT)


async def ended(ws, task):
    ws.text(type="ended")
    await asyncio.wait_for(task, 5)


# ---------------------------------------------------------------- pause / resume

def test_pause_drops_audio_and_half_sentences_and_stops_voice(meter):
    hear = FakeHear({QUESTION: "Max, when is the launch?", BUDGET: "The budget is fine.", OTHER: "Secret plans."})
    ask, voice = FakeAsk(), FakeVoice(ms=10000)                      # Max talks 10 s
    calls = make(meter, ask=ask, voice=voice, hear=hear, barge_in_ms=5000)   # (Prince never stops him himself)
    calls.pace_s = 0.005

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi"})
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: ws.of("say") and ws.of("heard"))         # Max is speaking ...
        d = call.door_ms
        join(ws, 1, "Prince")
        join(ws, 2, "Rachitaa")
        play_from(ws, 1, d + 20, [(d + 20, d + 1000, BUDGET)], d + 1000)    # ... and Prince starts a sentence
        await until(lambda: 1 in call.lanes and call.lanes[1].voiced_ms >= 500)
        assert calls.pause(CHAT, "aad-karthi", "Karthi") == "Paused by Karthi."
        play_from(ws, 1, d + 1000, [(d + 1000, d + 2000, BUDGET)], d + 3000, seq=49)   # he goes on while paused
        play_from(ws, 2, d + 1000, [(d + 1000, d + 2500, OTHER)], d + 4000)            # Rachitaa while paused
        await until(lambda: call.door_ms >= d + 3900)
        await until(lambda: calls.posted)
        await ended(ws, task)
        return ws, call

    ws, call = asyncio.run(scenario())
    assert heard(ws) == ["Max, when is the launch?"]                 # nothing from around the pause
    assert [c["amp"] for c in hear.calls] == [QUESTION]              # the half sentence was never even sent
    assert ws.of("clear") == [{"type": "clear", "id": 1}]            # Max stopped talking at once
    clear_at = ws.sent.index(ws.of("clear")[0])
    assert not [m for m in ws.sent[clear_at:] if isinstance(m, bytes)] and len(max_frames(ws)) < 500
    assert after(ws, "asleep") == ["listening"] and ws.of("face")[-1]["move"] == "bye"   # asleep, then bye
    assert calls.posted == ["Paused by Karthi."]
    assert [l["text"] for l in cstore.lines(calls.meetings, call.row_id)] == ["Max, when is the launch?"]
    assert call.spoke_end_ms is None                                 # a pause opens no follow-up window


def test_pause_during_answer_posts_chat_but_says_nothing(meter):
    gate = asyncio.Event()
    ask, voice = FakeAsk(gate=gate), FakeVoice()
    calls = make(meter, ask=ask, voice=voice)

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: ask.calls)                               # Max is thinking
        calls.pause(CHAT, "aad-prince", "Prince")
        gate.set()
        await until(lambda: not call.asking.locked())               # the answer finished (in the chat)
        await ended(ws, task)
        return ws

    ws = asyncio.run(scenario())
    assert len(ask.calls) == 1 and ask.running == 0                  # the chat answer still went out
    assert voice.calls == [] and says(ws) == [] and max_frames(ws) == []
    assert after(ws, "asleep") == ["listening"]                      # no "speaking" / "listening" until the end


@pytest.mark.parametrize("text,pauses", [
    ("Max, pause.", True), ("Max, stop listening", True), ("Max pause please", True), ("Pause, Max.", True),
    ("OK Max, stop listening.", True), ("OK Max, stop listening please", True), ("Hey Max, please pause now", True),
    ("Max, pause the slides", False), ("Let's pause here.", False),
    ("Did Max pause?", False), ("pause", False), ("Max", False), ("Max, can you please pause now", False),
])
def test_said_pause_rule(text, pauses):
    assert called.said_pause(text, ["max", "macs"], ["pause", "stop listening"], 4) is pauses


def test_said_pause_pauses_and_pause_in_other_talk_does_not(meter):
    hear = FakeHear({QUESTION: "Max, pause the slides.", BUDGET: "Let's pause here.", OTHER: "Max, pause.",
                     FOURTH: "The secret number is nine."})
    check = NameCheck()
    calls = make(meter, hear=hear, check=check)

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi", 1: "Prince"})
        task, call = await started(calls, ws)
        play(ws, {4: [(0, 1500, QUESTION)], 1: [(2500, 4000, BUDGET)]}, 5000)
        await until(lambda: len(ws.of("heard")) == 2)
        play_from(ws, 4, 5000, [(5000, 6000, OTHER)], 7000)
        join(ws, 2, "Rachitaa")
        play_from(ws, 2, 5000, [(7500, 9000, FOURTH)], 11000)
        await until(lambda: call.paused and call.door_ms >= 10900)
        await until(lambda: calls.posted and calls.cards.updated)
        await ended(ws, task)
        return ws, call

    ws, call = asyncio.run(scenario())
    lines = [m["line"] for m in ws.of("heard")]
    assert [(l["text"], l["for_max"]) for l in lines] == [("Max, pause the slides.", "called"),
                                                          ("Let's pause here.", None), ("Max, pause.", None)]
    assert not any("Max, pause." == p.splitlines()[-1].split(": ", 1)[-1] for p in check.prompts)   # no AI for it
    assert calls.posted == ["Paused by Karthi (said in the call)."]
    card = calls.cards.updated[0][1]
    assert "Paused by Karthi (said in the call) at " in texts(card) and buttons(card) == ["resume"]
    row = cstore.get(calls.meetings, call.row_id)
    assert row["paused"] and row["pauses"][0]["from_ms"] == lines[-1]["end_ms"]     # from the END of that line
    assert row["pauses"][0]["by"] == "aad-karthi" and row["pauses"][0]["to_utc"]    # closed when the call ended


def test_pause_and_resume_clicks_are_idempotent(meter):
    calls = make(meter)

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        task, call = await started(calls, ws)
        card = cs.get(calls.meetings, call.notice_card)
        assert buttons(calls.cards.posted[0]) == ["pause"]
        assert "I keep the text for 30 days, never the audio." in texts(calls.cards.posted[0])
        a, b = await asyncio.gather(calls.card_action(card, "pause", "aad-prince", "Prince"),
                                    calls.card_action(card, "pause", "aad-karthi", "Karthi"))   # two at once
        assert a[0] == b[0] == "card" and buttons(a[1]) == buttons(b[1]) == ["resume"]
        again = await calls.card_action(card, "pause", "aad-prince", "Prince")                  # double click
        assert buttons(again[1]) == ["resume"] and "Paused by Prince at " in texts(again[1])
        for _ in range(2):
            kind, view = await calls.card_action(card, "resume", "aad-karthi", "Karthi")
            assert kind == "card" and buttons(view) == ["pause"]
        await until(lambda: len(calls.posted) == 2 and len(calls.cards.updated) == 2)
        await ended(ws, task)
        return ws

    ws = asyncio.run(scenario())
    assert calls.posted == ["Paused by Prince.", "Listening again (Karthi resumed)."]
    assert len(calls.cards.posted) == 1                              # the card changes in place
    assert [buttons(c) for _, c in calls.cards.updated] == [["resume"], ["pause"], []]
    assert texts(calls.cards.updated[-1][1]) == "The call ended."
    faces = [(m["state"], m["move"]) for m in ws.of("face")]
    assert faces.count(("asleep", None)) == 1 and faces.count(("listening", "stretch")) == 1


def test_only_meeting_people_can_pause_and_only_company_people_resume(meter):
    calls = make(meter)
    answers = Answers.__new__(Answers)                               # only its card routing is used here
    answers.conn, answers.calls = calls.meetings, calls

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi"})
        ws.text(type="participant", index=5, user_id="guest:1", name="Visitor", joined=True)
        task, call = await started(calls, ws)
        await until(lambda: 5 in call.people)
        cid = call.notice_card
        click = lambda verb, user, name: answers.card_action(cid, verb, user, name, None, conversation=CHAT)  # noqa
        out = [await click("pause", "aad-stranger", "Stranger"),     # not invited, not in the chat or the call
               await click("pause", "guest:1", "Visitor"),            # a guest in the call may pause
               await click("resume", "guest:1", "Visitor"),           # ... but not resume
               await click("resume", "aad-mei", "Mei"),               # in the meeting chat (not invited, not here)
               await answers.card_action(cid, "pause", "aad-mei", "Mei", None, conversation="19:other-chat")]
        await until(lambda: len(calls.posted) == 2)
        await ended(ws, task)
        return out

    out = asyncio.run(scenario())
    assert out[0] == ("message", "Only people in this meeting can do that.")
    assert out[1][0] == "card" and buttons(out[1][1]) == ["resume"]
    assert out[2] == ("message", "Only people from the company in this meeting can resume me.")
    assert out[3][0] == "card" and buttons(out[3][1]) == ["pause"]
    assert out[4] == ("message", "This card is no longer active.")  # a click from another conversation
    assert calls.posted == ["Paused by Visitor.", "Listening again (Mei resumed)."]


def test_click_after_the_call_ended_shows_it_ended(meter):
    calls = make(meter)

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        task, call = await started(calls, ws)
        card_id = call.notice_card
        await ended(ws, task)
        return await calls.card_action(cs.get(calls.meetings, card_id), "pause", "aad-karthi", "Karthi")

    kind, view = asyncio.run(scenario())
    assert kind == "card" and texts(view) == "The call ended." and buttons(view) == [] and calls.posted == []


def test_rejoin_after_restart_starts_paused(meter):
    conn = meeting_conn()
    hear = FakeHear({QUESTION: "Max, when is the launch?"})
    now = iso(Clock().now())

    async def first():
        calls = make(meter, conn=conn)
        ws = FakeSocket()
        hello(ws, started=now)
        task, call = await started(calls, ws)
        calls.pause(CHAT, "aad-prince", "Prince")
        ws.gone()                                                    # Max restarts (the socket drops)
        await asyncio.wait_for(task, 5)

    async def second(started_utc):
        calls = make(meter, conn=conn, hear=hear)                    # a new Max after the restart
        ws = FakeSocket()
        hello(ws, started=started_utc, people={4: "Karthi"})
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)                   # said while still paused: not heard
        task, call = await started(calls, ws)
        await until(lambda: call.door_ms >= 2980)
        paused_card = calls.cards.posted[0]
        if call.paused:
            await calls.card_action(cs.get(conn, call.notice_card), "resume", "aad-karthi", "Karthi")
        play_from(ws, 4, 4000, [(4000, 5500, QUESTION)], 7000)
        await until(lambda: ws.of("heard"))
        await ended(ws, task)
        return ws, paused_card, call

    asyncio.run(first())
    ws, card, call = asyncio.run(second(now))
    assert buttons(card) == ["resume"] and "Paused by Prince at " in texts(card)
    s = [(m["state"], m["move"]) for m in ws.of("face")]
    assert s[:2] == [("listening", "hello"), ("asleep", None)] and ("listening", "stretch") in s
    assert [l["start_ms"] for l in (m["line"] for m in ws.of("heard"))] == [4000]       # only after Resume
    row = cstore.get(conn, call.row_id)
    assert row["pauses"][0]["by_name"] == "Prince" and row["pauses"][0]["to_utc"] and not row["paused"]
    # a call of the same meeting on another day starts listening
    conn.execute("UPDATE calls SET paused = 1, ended_utc = '2020-01-01T00:00:00Z'")
    ws, card, call = asyncio.run(second(now))
    assert buttons(card) == ["pause"] and "asleep" not in states(ws)


# ---------------------------------------------------------------- code review fixes (Step 13a)

def test_resume_asks_teams_who_is_a_guest(meter):
    """Real Teams: a guest has a normal account id; Teams says who is a guest. Teams can't say -> no Resume yet."""
    answer = {"aad-mei": True, "aad-karthi": False}

    async def is_guest(chat_id, user_id):
        assert chat_id == CHAT
        if user_id not in answer:
            raise RuntimeError("Teams is down")
        return answer[user_id]

    calls = make(meter, is_guest=is_guest)

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        task, call = await started(calls, ws)
        card = cs.get(calls.meetings, call.notice_card)
        out = [await calls.card_action(card, "pause", "aad-mei", "Mei"),         # a guest may pause
               await calls.card_action(card, "resume", "aad-mei", "Mei"),
               await calls.card_action(card, "resume", "aad-prince", "Prince"),  # Teams can't say
               await calls.card_action(card, "resume", "aad-karthi", "Karthi")]
        await ended(ws, task)
        return out

    out = asyncio.run(scenario())
    assert buttons(out[0][1]) == ["resume"]
    assert out[1] == ("message", "Only people from the company in this meeting can resume me.")
    assert out[2] == ("message", "I can't check that right now, try again.")
    assert out[3][0] == "card" and buttons(out[3][1]) == ["pause"]


def test_pause_and_quick_resume_during_answer_says_nothing(meter):
    gate = asyncio.Event()
    ask, voice = FakeAsk(gate=gate), FakeVoice()
    calls = make(meter, ask=ask, voice=voice)

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: ask.calls)
        calls.pause(CHAT, "aad-prince", "Prince")
        calls.resume(CHAT, "aad-karthi", "Karthi")                   # resumed before the answer came
        gate.set()
        await until(lambda: not call.asking.locked())
        await ended(ws, task)
        return ws

    ws = asyncio.run(scenario())
    assert len(ask.calls) == 1 and voice.calls == [] and says(ws) == []      # the chat answer only


def test_question_said_after_a_spoken_pause_is_not_answered(meter):
    """ "Max, pause." takes longer to hear than the question said right after it: that question is never asked."""
    gate = asyncio.Event()
    ask = FakeAsk(gate=gate)
    hear = FakeHear({QUESTION: "Max, when is the launch?", OTHER: "Max, pause.", BUDGET: "Max, and the budget?"},
                    delays={OTHER: 0.3})
    calls = make(meter, ask=ask, hear=hear)

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi", 1: "Prince"})
        play(ws, {4: [(0, 1500, QUESTION), (2500, 3500, OTHER)], 1: [(4000, 5500, BUDGET)]}, 7000)
        task, call = await started(calls, ws)
        await until(lambda: len(call.answers) == 2)                  # the budget question waits for the first
        await until(lambda: call.paused)
        gate.set()
        await until(lambda: not call.answers)
        await ended(ws, task)
        return ws

    ws = asyncio.run(scenario())
    assert [c[0].text for c in ask.calls] == ["Max, when is the launch?"]       # the second one: no AI, no chat
    assert heard(ws) == ["Max, when is the launch?", "Max, pause."]


def test_lines_said_before_a_pause_are_kept(meter):
    """Only what started from the pause on is thrown away: a finished line still waiting for its turn (or still
    being heard) when the button is pressed, or when "Max, pause." is said after it, stays."""
    hear = FakeHear({BUDGET: "The budget is fine.", QUESTION: "We agree.", OTHER: "Max, pause.",
                     FOURTH: "Said while paused."}, delays={QUESTION: 0.3})
    calls = make(meter, hear=hear)

    async def clicked():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi", 1: "Prince"})                 # Prince is silent: Karthi's line waits
        play(ws, {4: [(0, 1500, BUDGET)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: hear.calls and call.transcript.pending and call.door_ms >= 2980)
        await asyncio.sleep(0.01)
        calls.pause(CHAT, "aad-prince", "Prince")
        play_from(ws, 4, 3000, [(3000, 4500, FOURTH)], 6000)
        await ended(ws, task)
        return ws

    assert heard(asyncio.run(clicked())) == ["The budget is fine."]

    async def said():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi", 1: "Prince"})
        play(ws, {1: [(0, 1500, QUESTION)], 4: [(1000, 2500, OTHER)]}, 4000)   # Prince's line is heard slowly
        task, call = await started(calls, ws)
        await until(lambda: call.paused)
        play_from(ws, 1, 4000, [(4000, 5500, FOURTH)], 7000)
        await until(lambda: call.door_ms >= 6980)
        await ended(ws, task)                                        # (the end waits for Prince's slow line)
        return ws

    calls = make(meter, hear=hear)                                    # (a new meeting: that call ended paused)
    assert heard(asyncio.run(said())) == ["We agree.", "Max, pause."]


def test_rejoin_after_a_restart_past_midnight_starts_paused(meter):
    """The last call ended paused at 23:50 team time; Max restarts and rejoins at 00:10: still paused. Ended paused
    yesterday afternoon: a new call listens."""
    class At(Clock):
        def now(self):
            return datetime(2026, 12, 7, 15, 10, tzinfo=timezone.utc)          # 00:10 on 8 Dec in Tokyo

    conn = meeting_conn()
    cstore.open_call(conn, id="c-before", meeting_key="ical-launch", chat_id=CHAT, subject="Launch sync",
                     started_utc="2026-12-07T14:00:00Z", invited=[], paused=True,
                     pauses=[{"from_ms": 5000, "from_utc": "2026-12-07T14:40:00Z", "to_ms": None, "to_utc": None,
                              "by": "aad-prince", "by_name": "Prince"}])
    cstore.close_call(conn, "c-before", "2026-12-07T14:50:00Z")                # closed at start-up (23:50 Tokyo)

    async def rejoin():
        calls = make(meter, conn=conn, clock=At())
        ws = FakeSocket()
        hello(ws, started="2026-12-07T15:10:00Z", people={4: "Karthi"})
        task, call = await started(calls, ws)
        paused = call.paused
        await ended(ws, task)
        return paused, calls.cards.posted[0]

    paused, card = asyncio.run(rejoin())
    assert paused and "Paused by Prince at 23:40" in texts(card)
    conn.execute("UPDATE calls SET paused = 1, ended_utc = '2026-12-07T06:00:00Z'")   # 15:00 yesterday (Tokyo)
    assert asyncio.run(rejoin())[0] is False


# ---------------------------------------------------------------- "One moment."

class TwoVoices(FakeVoice):
    """ "One moment." and the answer with their own lengths."""

    def __init__(self, filler_ms=500, answer_ms=200):
        super().__init__()
        self.lengths = {"One moment.": filler_ms}
        self.answer_ms = answer_ms

    async def speak(self, text):
        self.calls.append(text)
        return b"\x10\x00" * (16 * self.lengths.get(text, self.answer_ms))


def test_one_moment_only_when_slow_and_only_once(meter):
    async def scenario(slow_s, one_moment_s):
        gate = asyncio.Event()
        ask, voice = FakeAsk(gate=gate), TwoVoices()
        calls = make(meter, ask=ask, voice=voice, one_moment_s=one_moment_s)
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: ask.calls)
        await asyncio.sleep(slow_s)
        gate.set()
        await until(lambda: "listening" in after(ws, "thinking"))
        await ended(ws, task)
        call.calls = calls
        return ws, voice, call

    ws, voice, call = asyncio.run(scenario(0.3, 0.05))              # slow: 6 x one_moment_s, still once
    assert voice.calls == ["One moment.", LINE]                      # rendered once when Max joined
    assert says(ws) == ["One moment.", LINE] and [m["id"] for m in ws.of("say")] == [1, 2]
    frames = max_frames(ws)
    assert len(frames) == 25 + 10 and {f.speaker for f in frames} == {0}
    s = states(ws)
    i = s.index("heard")
    assert s[i:i + 4] == ["heard", "thinking", "speaking", "listening"]   # the filler doesn't change his face
    assert [l["text"] for l in cstore.lines(call.calls.meetings, call.row_id)] == ["Max, when is the launch?"]
    ws, voice, _ = asyncio.run(scenario(0, 1.0))                    # fast: no filler
    assert says(ws) == [LINE]


def test_barge_in_on_filler_keeps_the_answer(meter):
    gate = asyncio.Event()
    ask, voice = FakeAsk(gate=gate), TwoVoices(filler_ms=10000, answer_ms=400)
    hear = FakeHear({QUESTION: "Max, when is the launch?", OTHER: "Sure, take your time."})
    calls = make(meter, ask=ask, voice=voice, hear=hear, one_moment_s=0.01)
    calls.pace_s = 0.005

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: ws.of("say"))                            # "One moment." is playing
        d = call.door_ms
        play_from(ws, 1, d + 20, [(d + 20, d + 800, OTHER)], d + 2000)   # Prince talks over it
        await until(lambda: ws.of("clear"))
        await until(lambda: call.door_ms >= d + 1980 and not call.lanes[1].talking)    # he finished talking
        gate.set()
        await until(lambda: len(ws.of("say")) == 2 and "listening" in after(ws, "speaking"))
        await ended(ws, task)
        return ws, call

    ws, call = asyncio.run(scenario())
    fid, aid = [m["id"] for m in ws.of("say")]
    assert says(ws) == ["One moment.", LINE] and ws.of("clear") == [{"type": "clear", "id": fid}]
    clear_at, say_at = ws.sent.index(ws.of("clear")[0]), ws.sent.index(ws.of("say")[1])
    answer = [m for m in ws.sent[say_at:] if isinstance(m, bytes)]
    assert len(answer) == 20                                         # the whole answer was said
    assert not [m for m in ws.sent[clear_at:say_at] if isinstance(m, bytes)]   # the filler stopped at once
    assert "Sure, take your time." in heard(ws)


def test_one_moment_does_not_open_followup_window(meter):
    gate = asyncio.Event()
    ask, voice = FakeAsk(gate=gate, line=None), TwoVoices(filler_ms=200)       # no spoken answer after the filler
    hear = FakeHear({QUESTION: "Max, when is the launch?", BUDGET: "and who owns it?"})
    check = NameCheck()
    calls = make(meter, ask=ask, voice=voice, hear=hear, check=check, one_moment_s=0.01)

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi"})
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: ws.of("say") and call.filler is None)   # the filler played to the end
        gate.set()
        await until(lambda: not call.asking.locked())
        d = call.door_ms
        play_from(ws, 2, d + 20, [(d + 500, d + 2000, BUDGET)], d + 4000)     # 1-3 s later, no "Max"
        await ended(ws, task)                                                 # (the end hears all of it)
        return ws, call

    ws, call = asyncio.run(scenario())
    assert says(ws) == ["One moment."] and call.spoke_end_ms is None
    assert [m["line"]["for_max"] for m in ws.of("heard")] == ["called", None]
    assert len(check.prompts) == 1                                   # the second line never reached the AI


def test_no_one_moment_for_queued_or_paused(meter):
    gates = [asyncio.Event(), asyncio.Event()]

    class TwoGates(FakeAsk):
        async def __call__(self, inc, voice):
            self.calls.append((inc, voice))
            await gates[len(self.calls) - 1].wait()
            return LINE

    ask, voice = TwoGates(), TwoVoices(filler_ms=100)
    hear = FakeHear({QUESTION: "Max, when is the launch?", BUDGET: "Max, and the budget?"})
    calls = make(meter, ask=ask, voice=voice, hear=hear, one_moment_s=0.05)

    async def queued():
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)], 2: [(3000, 4500, BUDGET)]}, 7000)
        task, call = await started(calls, ws)
        await until(lambda: len(call.answers) == 2 and ws.of("say"))     # the first one's filler
        gates[0].set()
        await until(lambda: len(ask.calls) == 2)
        await asyncio.sleep(0.3)                                          # the second waits long too
        gates[1].set()
        await until(lambda: len(ws.of("say")) == 3 and states(ws)[-1] == "listening")
        await ended(ws, task)
        return ws

    ws = asyncio.run(queued())
    assert says(ws) == ["One moment.", LINE, LINE]                    # the queued question got none

    gate = asyncio.Event()
    ask, voice = FakeAsk(gate=gate), TwoVoices()
    calls = make(meter, ask=ask, voice=voice, one_moment_s=0.4)

    async def paused():
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: ask.calls)
        calls.pause(CHAT, "aad-karthi", "Karthi")                       # before the filler's time
        await asyncio.sleep(0.6)
        gate.set()
        await until(lambda: not call.asking.locked())
        await ended(ws, task)
        return ws

    ws = asyncio.run(paused())
    assert says(ws) == [] and max_frames(ws) == []
