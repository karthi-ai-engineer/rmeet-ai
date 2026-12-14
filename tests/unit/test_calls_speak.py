"""Step 12b: Max answers a called line and speaks (Calls with ask + voice). Fakes only: the agent (ask), the voice
server (speak), the call socket. Audio time only: Max's frames are paced with no real waiting (pace_s = 0), except
the barge-in test, which needs Max to still be talking when someone starts."""

from __future__ import annotations

import asyncio
import io
import wave

import httpx
import pytest

from max.agent.intake import VoiceRun
from max.calls import Calls
from max.calls.socket import parse_frame
from max.clock import Clock
from max.llm import LLM, Result
from max.llm.voice import Voice, VoiceError
from tests.unit.test_calls_fakes import (KEY, CallLimits, FakeHear, FakeSocket, LoudDetector, frames, hello,
                                         meeting_db, play)
from tests.unit.test_calls_service import QUESTION, BUDGET, OTHER, CheckBackend

LINE = "The launch is on Monday. The details are in the chat."


class NameCheck(CheckBackend):
    """ "Was Max called?": CALLED only when the last line says "Max"."""

    async def generate(self, model, prompt, system, max_output_tokens, timeout_s):
        self.prompts.append(prompt)
        last = prompt.splitlines()[-1]
        return Result("CALLED" if "Max" in last else "NOT_FOR_MAX", {"in": 80, "out": 1})


class FakeAsk:
    """Stands in for answers.answer_by_voice: records each question, returns the spoken line (or raises)."""

    def __init__(self, line=LINE, gate: asyncio.Event | None = None, error: Exception | None = None):
        self.line, self.gate, self.error = line, gate, error
        self.calls: list[tuple] = []
        self.running = self.most = 0

    async def __call__(self, inc, voice):
        self.calls.append((inc, voice))
        self.running += 1
        self.most = max(self.most, self.running)
        try:
            if self.gate is not None:
                await self.gate.wait()
            if self.error is not None:
                raise self.error
            return self.line
        finally:
            self.running -= 1


class FakeVoice:
    """Stands in for max.llm.voice.Voice: `ms` of a quiet tone per line, or an error."""

    def __init__(self, ms=200, error: Exception | None = None):
        self.ms, self.error, self.calls = ms, error, []

    async def speak(self, text):
        self.calls.append(text)
        if self.error is not None:
            raise self.error
        return b"\x10\x00" * (16 * self.ms)


def make(meter, ask=None, voice=None, hear=None, check_reply="CALLED", check=None, limits=None, **kw):
    """limits: the 12b tests run without "One moment." (one_moment_s = 0: off, nothing rendered at join), so they
    keep checking exactly what Max says; the Step 13a tests (test_calls_pause.py) turn it on."""
    posted = []

    async def chat_out(chat_id, text):
        posted.append((chat_id, text))

    calls = Calls(hear or FakeHear({QUESTION: "Max, when is the launch?"}),
                  LLM(check or CheckBackend(check_reply), meter, ["main"]),
                  meeting_db(), chat_out, Clock(), limits or CallLimits(one_moment_s=0), key=KEY,
                  detector=LoudDetector(), ask=ask, voice=voice, **kw)
    calls.posted = posted
    calls.heard_face_s = 0
    calls.pace_s = 0
    calls.now = lambda: 0.0
    return calls


def run(calls, ws):
    asyncio.run(asyncio.wait_for(calls.handle(ws), 10))


def talk(calls, ws, done):
    """Let the call run until done(ws), then the door says the call ended (a real call goes on meanwhile)."""
    async def scenario():
        task = asyncio.create_task(calls.handle(ws))
        await until(lambda: done(ws))
        ws.text(type="ended")
        await asyncio.wait_for(task, 5)
    asyncio.run(scenario())


def after(ws, state):
    """The face states after the first `state` (the hello face is "listening" too)."""
    s = states(ws)
    return s[s.index(state) + 1:] if state in s else []


def max_frames(ws):
    return [parse_frame(m) for m in ws.sent if isinstance(m, bytes)]


def states(ws):
    return [m["state"] for m in ws.of("face")]


def play_from(ws, speaker, start_ms, speech, until_ms, seq=0):
    """One speaker's 20 ms frames from start_ms (audio clock) on."""
    for i, (ms, pcm) in enumerate(frames([(s - start_ms, e - start_ms, a) for s, e, a in speech], until_ms - start_ms)):
        ws.audio(speaker, seq + i, start_ms + ms, pcm)


async def until(cond, timeout=15.0):          # a ceiling only: a busy PC (full suite in parallel) is slow
    async def wait():
        while not cond():
            await asyncio.sleep(0.002)
    await asyncio.wait_for(wait(), timeout)


# ---------------------------------------------------------------- answering and speaking

def test_called_line_starts_voice_answer_and_max_speaks_on_speaker_0(meter):
    ask, voice = FakeAsk(), FakeVoice(ms=210)
    calls = make(meter, ask=ask, voice=voice, hear=FakeHear({BUDGET: "The budget is fine.",
                                                            QUESTION: "Max, when is the launch?"}))
    ws = FakeSocket()
    hello(ws)
    play(ws, {1: [(0, 1500, BUDGET)], 4: [(3000, 5000, QUESTION)]}, 8000)
    talk(calls, ws, lambda ws: "listening" in after(ws, "speaking"))
    [(inc, vr)] = ask.calls
    assert inc.text == "Max, when is the launch?" and inc.conversation_id == "19:meeting-launch"
    assert inc.conversation_type == "groupChat" and inc.asker_id == "aad-karthi" and inc.asker_name == "Karthi"
    assert inc.id == "call:call-1:4:" + str(ws.of("heard")[-1]["line"]["start_ms"])
    assert isinstance(vr, VoiceRun) and vr.transcript == ["Prince: The budget is fine."]
    assert vr.call_people == frozenset({"aad-prince", "aad-rachitaa", "aad-praga", "aad-karthi"})
    assert voice.calls == [LINE]
    assert ws.of("say") == [{"type": "say", "id": 1, "text": LINE}]
    fr = max_frames(ws)
    assert len(fr) == 11 and {f.speaker for f in fr} == {0} and [f.seq for f in fr] == list(range(11))
    assert all(len(f.pcm) == 640 for f in fr[:-1]) and len(fr[-1].pcm) == 320
    assert [f.ms - fr[0].ms for f in fr] == [20 * i for i in range(11)] and fr[0].ms >= 6000   # the door's clock
    s = states(ws)
    i = s.index("heard")
    assert s[i:i + 4] == ["heard", "thinking", "speaking", "listening"]
    say_at = ws.sent.index(ws.of("say")[0])
    assert all(ws.sent.index(m) > say_at for m in ws.sent if isinstance(m, bytes))     # "say" comes first


def test_ask_none_keeps_12a_behaviour(meter):
    voice = FakeVoice()
    calls = make(meter, ask=None, voice=voice)
    ws = FakeSocket()
    hello(ws)
    play(ws, {4: [(500, 2500, QUESTION)]}, 5000)
    talk(calls, ws, lambda ws: "listening" in after(ws, "heard"))
    assert ws.of("heard")[0]["line"]["for_max"] == "called"
    s = states(ws)
    assert s[s.index("heard") + 1] == "listening" and "thinking" not in s and "speaking" not in s
    assert voice.calls == [] and ws.of("say") == [] and max_frames(ws) == []


def test_second_call_waits_one_at_a_time(meter):
    gate = asyncio.Event()
    ask = FakeAsk(gate=None)
    calls = make(meter, ask=ask, voice=FakeVoice(), hear=FakeHear({QUESTION: "Max, when is the launch?",
                                                                   BUDGET: "Max, and the budget?"}))

    async def scenario():
        ask.gate = gate
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)], 2: [(3000, 4500, BUDGET)]}, 7000)
        task = asyncio.create_task(calls.handle(ws))
        await until(lambda: calls.running and len(next(iter(calls.running.values())).answers) == 2)
        assert len(ask.calls) == 1                     # the second waits for the first
        assert states(ws).count("heard") == 1          # ... and never covers his "thinking" face
        gate.set()
        await until(lambda: len(ask.calls) == 2 and states(ws)[-1] == "listening" and len(ws.of("say")) == 2)
        ws.text(type="ended")
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(scenario())
    assert ask.most == 1 and [c[0].text for c in ask.calls] == ["Max, when is the launch?", "Max, and the budget?"]
    assert [m["id"] for m in ws.of("say")] == [1, 2]


def test_waited_too_long_gets_chat_only(meter):
    gate = asyncio.Event()
    ask, voice = FakeAsk(), FakeVoice()
    calls = make(meter, ask=ask, voice=voice, hear=FakeHear({QUESTION: "Max, when is the launch?",
                                                            BUDGET: "Max, and the budget?"}))
    clock = {"now": 0.0}
    calls.now = lambda: clock["now"]

    async def scenario():
        ask.gate = gate
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)], 2: [(3000, 4500, BUDGET)]}, 7000)
        task = asyncio.create_task(calls.handle(ws))
        await until(lambda: calls.running and len(next(iter(calls.running.values())).answers) == 2)
        clock["now"] = 25.0                            # the first answer took 25 s (voice_wait_s = 20)
        ask.gate = None
        gate.set()
        await until(lambda: len(ask.calls) == 2 and states(ws)[-1] == "listening")
        ws.text(type="ended")
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(scenario())
    assert len(ask.calls) == 2                          # both answered in the chat
    assert voice.calls == [LINE] and len(ws.of("say")) == 1     # only the first is spoken


def test_barge_in_stops_max_and_sends_clear(meter):
    ask, voice = FakeAsk(), FakeVoice(ms=10000)                 # a long line: 500 frames
    calls = make(meter, ask=ask, voice=voice, check=NameCheck(),
                 hear=FakeHear({QUESTION: "Max, when is the launch?", OTHER: "No wait, that is not right."}))
    calls.pace_s = 0.005

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task = asyncio.create_task(calls.handle(ws))
        await until(lambda: ws.of("say") and calls.running)
        call = next(iter(calls.running.values()))
        play_from(ws, 2, call.door_ms + 20, [(call.door_ms + 20, call.door_ms + 1000, OTHER)], call.door_ms + 1500)
        await until(lambda: ws.of("clear"))
        await until(lambda: states(ws)[-1] == "listening")
        ws.text(type="ended")
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(scenario())
    assert ws.of("clear") == [{"type": "clear", "id": 1}]
    assert len(max_frames(ws)) < 500                            # stopped at once
    clear_at = ws.sent.index(ws.of("clear")[0])
    assert not [m for m in ws.sent[clear_at:] if isinstance(m, bytes)]
    s = states(ws)
    assert s[s.index("speaking") + 1] == "listening"
    assert len(ask.calls) == 1                                  # the chat answer stays


def test_followup_window_counts_from_end_of_speech(meter):
    ask, voice = FakeAsk(), FakeVoice(ms=30000)                 # Max talks 30 s (sent at once: pace_s = 0)
    hear = FakeHear({QUESTION: "Max, when is the launch?", OTHER: "and who owns it?"})
    calls = make(meter, ask=ask, voice=voice, hear=hear, check_reply="FOLLOW_UP")

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task = asyncio.create_task(calls.handle(ws))
        await until(lambda: calls.running and next(iter(calls.running.values())).spoke_end_ms is not None)
        call = next(iter(calls.running.values()))
        start = max_frames(ws)[0].ms
        assert call.spoke_end_ms == start + 30000               # when he finished, not when he started
        at = call.spoke_end_ms + 5000                           # 5 s after the end, 35 s after the start
        play_from(ws, 2, 3000, [(at, at + 1500, OTHER)], at + 3000)
        ws.text(type="ended")
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(scenario())
    lines = [m["line"] for m in ws.of("heard")]
    assert [(l["text"], l["for_max"]) for l in lines] == [("Max, when is the launch?", "follow_up"),
                                                          ("and who owns it?", "follow_up")]


@pytest.mark.parametrize("ask,voice", [
    (FakeAsk(error=RuntimeError("agent broke")), FakeVoice()),
    (FakeAsk(line=None), FakeVoice()),                           # no chat answer posted
    (FakeAsk(), FakeVoice(error=VoiceError("time-out"))),
])
def test_any_failure_returns_face_to_listening_and_says_nothing(meter, ask, voice):
    ask.calls, voice.calls = [], []
    calls = make(meter, ask=ask, voice=voice)
    ws = FakeSocket()
    hello(ws)
    play(ws, {4: [(500, 2500, QUESTION)]}, 5000)
    talk(calls, ws, lambda ws: "listening" in after(ws, "thinking"))
    assert len(ask.calls) == 1 and ws.of("say") == [] and max_frames(ws) == []
    assert after(ws, "thinking")[0] == "listening"


def test_no_voice_server_means_chat_only_answers(meter):
    ask = FakeAsk()
    calls = make(meter, ask=ask, voice=None)
    ws = FakeSocket()
    hello(ws)
    play(ws, {4: [(500, 2500, QUESTION)]}, 5000)
    talk(calls, ws, lambda ws: "listening" in after(ws, "thinking"))
    assert len(ask.calls) == 1 and ws.of("say") == [] and max_frames(ws) == []
    assert after(ws, "thinking")[0] == "listening"


def test_guest_never_asks(meter):
    ask, voice = FakeAsk(), FakeVoice()
    calls = make(meter, ask=ask, voice=voice)
    ws = FakeSocket()
    ws.text(type="hello", call_id="call-1", chat_id="19:meeting-launch", join_url="", started_utc="2026-12-07T01:00:00Z")
    ws.text(type="participant", index=4, user_id="guest:1", name="Visitor", joined=True)
    ws.text(type="recording_status", on=True)
    play(ws, {4: [(500, 2500, QUESTION)]}, 5000)
    talk(calls, ws, lambda ws: "listening" in after(ws, "heard"))
    assert ws.of("heard")[0]["line"]["for_max"] == "called"
    assert ask.calls == [] and voice.calls == [] and ws.of("say") == []
    s = states(ws)
    assert s[s.index("heard") + 1] == "listening" and "thinking" not in s


# ---------------------------------------------------------------- the voice client

def wav(rate=16000, channels=1, ms=100):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x01\x00" * (rate * ms // 1000) * channels)
    return buf.getvalue()


def test_voice_speak_returns_pcm_without_the_wav_header():
    seen = {}

    def handler(request):
        seen["url"], seen["json"] = str(request.url), request.read()
        return httpx.Response(200, content=wav(), headers={"content-type": "audio/wav"})

    v = Voice("http://127.0.0.1:8400", "af_heart", 5, transport=httpx.MockTransport(handler))
    pcm = asyncio.run(v.speak("Hello there."))
    assert pcm == b"\x01\x00" * 1600 and seen["url"] == "http://127.0.0.1:8400/speak"
    assert b'"voice":"af_heart"' in seen["json"].replace(b" ", b"") and b"Hello there." in seen["json"]


@pytest.mark.parametrize("response", [
    httpx.Response(503, json={"error": "no model"}),
    httpx.Response(200, content=b"not a wav"),
    httpx.Response(200, content=wav(rate=24000)),               # the wrong format is never played
    httpx.Response(200, content=wav(channels=2)),
])
def test_voice_errors_raise_voice_error(response):
    v = Voice("http://127.0.0.1:8400", "af_heart", 5, transport=httpx.MockTransport(lambda r: response))
    with pytest.raises(VoiceError):
        asyncio.run(v.speak("Hi"))


def test_voice_server_down_raises_voice_error():
    def down(request):
        raise httpx.ConnectError("refused")

    v = Voice("http://127.0.0.1:8400", "af_heart", 5, transport=httpx.MockTransport(down))
    with pytest.raises(VoiceError):
        asyncio.run(v.speak("Hi"))


# ---------------------------------------------------------------- review fixes (12b)

def test_sentence_ending_as_max_starts_does_not_stop_him(meter):
    """Prince was still talking when Max began (his sentence's quiet tail comes after): only NEW voice stops Max."""
    gate = asyncio.Event()
    ask, voice = FakeAsk(gate=gate), FakeVoice(ms=2000)
    calls = make(meter, ask=ask, voice=voice, check=NameCheck(),
                 hear=FakeHear({QUESTION: "Max, when is the launch?", OTHER: "We agree on that."}))
    calls.pace_s = 0.002

    async def scenario():
        ws = FakeSocket()
        hello(ws)
        play(ws, {4: [(0, 1500, QUESTION)], 2: [(3000, 4000, OTHER)]}, 4000)   # Prince talks up to the end
        task = asyncio.create_task(calls.handle(ws))
        await until(lambda: calls.running and next(iter(calls.running.values())).heard_to.get(2, 0) >= 4000
                    and ask.calls)
        call = next(iter(calls.running.values()))
        assert call.lanes[2].talking and call.lanes[2].voiced_ms >= 300     # still "talking" when Max starts
        gate.set()
        await until(lambda: ws.of("say"))
        play_from(ws, 2, 4000, [], 4400)                                     # his quiet tail
        await until(lambda: "listening" in after(ws, "speaking"))
        ws.text(type="ended")
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(scenario())
    assert ws.of("clear") == [] and len(max_frames(ws)) == 100               # Max said all of it


def test_answer_too_old_after_waiting_in_the_chat_is_not_spoken(meter):
    """The run also waited for the chat (a long typed @Max task first): too old by the time it comes -> chat only."""
    clock = {"now": 0.0}

    class Slow(FakeAsk):
        async def __call__(self, inc, voice):
            clock["now"] = 60.0                         # voice_wait_s 20 + voice_seconds 30 < 60
            return await super().__call__(inc, voice)

    ask, voice = Slow(), FakeVoice()
    calls = make(meter, ask=ask, voice=voice)
    calls.now = lambda: clock["now"]
    ws = FakeSocket()
    hello(ws)
    play(ws, {4: [(500, 2500, QUESTION)]}, 5000)
    talk(calls, ws, lambda ws: "listening" in after(ws, "thinking"))
    assert len(ask.calls) == 1 and voice.calls == [] and ws.of("say") == []


def test_people_without_id_count_as_unknown(meter):
    """Someone in the call without an id, and a speaker the door never introduced: unknown:<index> in call_people
    (never chat members, so the run uses no chat history for them)."""
    ask = FakeAsk()
    calls = make(meter, ask=ask, voice=None, hear=FakeHear({QUESTION: "Max, when is the launch?", BUDGET: "hm ok"}))
    ws = FakeSocket()
    hello(ws, people={4: "Karthi"})
    ws.text(type="participant", index=3, user_id="", name="Phone caller", joined=True)
    play(ws, {5: [(0, 1000, BUDGET)], 4: [(1500, 3000, QUESTION)]}, 6000)     # speaker 5 was never introduced
    talk(calls, ws, lambda ws: "listening" in after(ws, "thinking"))
    [(inc, vr)] = ask.calls
    assert vr.call_people == frozenset({"aad-karthi", "unknown:3", "unknown:5"})


def test_empty_call_id_still_gives_unique_question_ids(meter):
    ask = FakeAsk()
    calls = make(meter, ask=ask, voice=None)
    ids = []
    for _ in range(2):
        ws = FakeSocket()
        ws.text(type="hello", call_id="", chat_id="19:meeting-launch", join_url="", started_utc="2026-12-07T01:00:00Z")
        ws.text(type="participant", index=4, user_id="aad-karthi", name="Karthi", joined=True)
        ws.text(type="recording_status", on=True)
        play(ws, {4: [(500, 2500, QUESTION)]}, 5000)
        talk(calls, ws, lambda ws: "listening" in after(ws, "thinking"))
        ids.append(ask.calls[-1][0].id)
    assert ids[0] != ids[1] and all(i.startswith("call:call-") for i in ids)


def test_guest_line_never_resets_the_face_while_max_answers(meter):
    gate = asyncio.Event()
    ask = FakeAsk(gate=gate)
    calls = make(meter, ask=ask, voice=None, hear=FakeHear({QUESTION: "Max, when is the launch?",
                                                            BUDGET: "Max, me too?"}))

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi"})
        ws.text(type="participant", index=2, user_id="guest:1", name="Visitor", joined=True)
        play(ws, {4: [(0, 1500, QUESTION)], 2: [(3000, 4500, BUDGET)]}, 7000)
        task = asyncio.create_task(calls.handle(ws))
        await until(lambda: calls.running and len(next(iter(calls.running.values())).answers) == 2)
        await until(lambda: len(next(iter(calls.running.values())).answers) == 1)   # the guest's line is done
        assert states(ws)[-1] == "thinking"                                         # still thinking for Karthi
        gate.set()
        await until(lambda: "listening" in after(ws, "thinking"))
        ws.text(type="ended")
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(scenario())
    assert len(ask.calls) == 1
