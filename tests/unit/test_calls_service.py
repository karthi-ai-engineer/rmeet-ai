"""Step 12a: the call socket and the call service (Calls.handle): who may connect, join + recording notice, hearing
lanes merged into one transcript, "was Max called?" shown on Max's face, clean ending, and no audio ever on disk."""

from __future__ import annotations

import asyncio
import io
import builtins
import logging

import pytest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from limits import LimitsStore
from max.calls import Calls
from max.calls.socket import QUEUE_FRAMES, SpeakerQueue, frame_bytes, parse_frame
from max.clock import Clock
from max.llm import LLM, Result
from max.store import meetings as ms
from tests.unit.test_calls_fakes import (KEY, FakeHear, FakeSocket, LoudDetector, hello, meeting_db, play, tone)

QUESTION, BUDGET, OTHER, FOURTH = 3000, 6000, 9000, 12000      # each test speaker's loudness = their words


class CheckBackend:
    """The chat model for "was Max called?": one reply for every check, remembers the prompts."""

    def __init__(self, reply="CALLED"):
        self.reply, self.prompts = reply, []

    async def generate(self, model, prompt, system, max_output_tokens, timeout_s):
        self.prompts.append(prompt)
        return Result(self.reply, {"in": 80, "out": 1})


def make_calls(meter, hear=None, check_reply="CALLED", posted=None, **kw):
    check = CheckBackend(check_reply)
    posted = posted if posted is not None else []

    async def chat_out(chat_id, text):
        posted.append((chat_id, text))

    calls = Calls(hear or FakeHear({QUESTION: "Max, when is the launch?"}), LLM(check, meter, ["main"]),
                  meeting_db(), chat_out, Clock(), LimitsStore(), key=KEY, detector=LoudDetector(), **kw)
    calls.heard_face_s = 0
    calls.now = lambda: 0.0          # real time frozen: a lane never counts as "stopped sending" in a fast test
    return calls, check, posted


def run(calls, ws):
    asyncio.run(asyncio.wait_for(calls.handle(ws), 10))


# ---------------------------------------------------------------- frames

def test_frame_header_round_trip_and_junk():
    pcm = tone(20, 3000)
    f = parse_frame(frame_bytes(3, 7, 123456789012, pcm))
    assert (f.speaker, f.seq, f.ms, f.pcm) == (3, 7, 123456789012, pcm)
    assert parse_frame(b"\x01\x01") is None                              # too short
    assert parse_frame(b"\x02" + frame_bytes(3, 7, 0, pcm)[1:]) is None  # unknown version
    assert parse_frame(frame_bytes(3, 7, 0, pcm)[:-1]) is None           # odd number of bytes


def test_speaker_queue_keeps_two_seconds_and_drops_the_oldest(caplog):
    q = SpeakerQueue(speaker=2)
    for i in range(QUEUE_FRAMES + 30):
        q.push(i)
    assert q.qsize() == QUEUE_FRAMES and q.get_nowait() == 30 and q.dropped == 30
    assert "dropped" in caplog.text


# ---------------------------------------------------------------- who may connect

def guard_app(calls):
    app = FastAPI()

    @app.websocket("/calls/media")
    async def media(websocket: WebSocket):
        await calls.handle(websocket)

    return app


@pytest.mark.parametrize("client,base,headers", [
    (("10.0.0.5", 4000), "ws://127.0.0.1:3978", {"X-Max-Call-Key": KEY}),             # another PC
    (("127.0.0.1", 4000), "ws://evil.example:3978", {"X-Max-Call-Key": KEY}),         # another name (rebinding)
    (("127.0.0.1", 4000), "ws://127.0.0.1:3978", {"X-Max-Call-Key": KEY, "X-Forwarded-For": "1.2.3.4"}),
    (("127.0.0.1", 4000), "ws://127.0.0.1:3978", {"X-Max-Call-Key": KEY, "Forwarded": "for=1.2.3.4"}),
    (("127.0.0.1", 4000), "ws://127.0.0.1:3978", {"X-Max-Call-Key": "wrong"}),
    (("127.0.0.1", 4000), "ws://127.0.0.1:3978", {}),
])
def test_call_socket_refuses_other_hosts_and_wrong_key(meter, client, base, headers):
    calls, _, _ = make_calls(meter)
    with TestClient(guard_app(calls), client=client) as tc:
        with tc.websocket_connect(f"{base}/calls/media", headers=headers) as ws:
            with pytest.raises(WebSocketDisconnect) as e:
                ws.receive_text()
    assert e.value.code == 4403


def test_call_socket_from_this_pc_with_the_key_is_let_in(meter):
    calls, _, _ = make_calls(meter)
    with TestClient(guard_app(calls), client=("127.0.0.1", 4000)) as tc:
        with tc.websocket_connect("ws://localhost:3978/calls/media", headers={"X-Max-Call-Key": KEY}) as ws:
            ws.send_json({"type": "hello", "call_id": "c", "chat_id": "19:meeting-launch", "join_url": "",
                          "started_utc": "2026-12-07T01:00:00Z"})
            assert ws.receive_json() == {"type": "join"}
            assert ws.receive_json() == {"type": "recording", "on": True}
            ws.send_json({"type": "ended"})


def test_no_key_configured_refuses_everyone(meter, monkeypatch):
    monkeypatch.delenv("CALL_SOCKET_KEY", raising=False)
    calls, _, _ = make_calls(meter)
    calls.key = ""
    ws = FakeSocket(key="")
    run(calls, ws)
    assert ws.closed == 4403 and ws.sent == []


# ---------------------------------------------------------------- joining

def test_join_sends_join_recording_face_and_one_chat_notice(meter):
    calls, _, posted = make_calls(meter)
    ws = FakeSocket()
    hello(ws)
    ws.text(type="ended")
    run(calls, ws)
    kinds = [m["type"] for m in ws.sent]
    assert kinds[:3] == ["join", "recording", "face"] and ws.sent[1] == {"type": "recording", "on": True}
    assert ws.sent[2] == {"type": "face", "state": "listening", "move": "hello"}
    assert ws.sent[-1] == {"type": "face", "state": "listening", "move": "bye"} and ws.closed is not None
    assert posted == [("19:meeting-launch", "👋 I'm listening in this call. Say \"Max\" to ask me something. "
                                            "I keep the text for 30 days, never the audio.")]   # (no card sender)
    assert calls.running == {}


def test_unknown_meeting_is_refused(meter):
    calls, _, posted = make_calls(meter)
    ws = FakeSocket()
    hello(ws, chat_id="19:no-such-meeting", join_url="https://teams.example/l/meetup-join/other")
    run(calls, ws)
    assert [m["type"] for m in ws.sent] == ["leave"] and ws.closed is not None and posted == []


def test_meeting_is_found_by_join_link_when_the_chat_is_unknown(meter):
    conn = meeting_db()
    assert ms.for_call(conn, "", "https://teams.example/l/meetup-join/launch")["key"] == "k-launch"
    assert ms.for_call(conn, "19:meeting-launch", "")["key"] == "k-launch"
    assert ms.for_call(conn, "", "") is None and ms.for_call(conn, "19:x", "https://x") is None


def test_second_hello_for_same_meeting_is_refused(meter):
    calls, _, posted = make_calls(meter)

    async def scenario():
        first = FakeSocket()
        hello(first)
        task = asyncio.create_task(calls.handle(first))
        while not first.of("join"):
            await asyncio.sleep(0.001)
        second = FakeSocket()
        hello(second)                                    # double click on Join, a reconnect, a second door
        await asyncio.wait_for(calls.handle(second), 5)
        first.text(type="ended")
        await asyncio.wait_for(task, 5)
        return first, second

    first, second = asyncio.run(scenario())
    assert [m["type"] for m in second.sent] == ["leave"] and second.closed is not None
    assert first.of("join") and len(posted) == 1


# ---------------------------------------------------------------- hearing

def test_no_audio_used_before_recording_notice_is_on(meter):
    hear = FakeHear({QUESTION: "Max, when is the launch?"})
    calls, _, _ = make_calls(meter, hear=hear)
    ws = FakeSocket()
    hello(ws, recording=False)
    play(ws, {4: [(0, 2000, QUESTION)]}, 4000)               # spoken before Teams shows "recording"
    ws.text(type="recording_status", on=True)
    ws.text(type="recording_status", on=False)
    play(ws, {4: [(0, 2000, QUESTION)]}, 4000)               # and after it was switched off again
    ws.text(type="ended")
    run(calls, ws)
    assert hear.calls == [] and ws.of("heard") == []


def test_a_question_is_heard_checked_and_shown(meter):
    hear = FakeHear({QUESTION: "Max, when is the launch?"})
    calls, check, _ = make_calls(meter, hear=hear)
    ws = FakeSocket()
    hello(ws)
    play(ws, {4: [(500, 2500, QUESTION)]}, 5000)
    ws.text(type="ended")
    run(calls, ws)
    [msg] = ws.of("heard")
    line = msg["line"]
    assert line["text"] == "Max, when is the launch?" and line["name"] == "Karthi" and line["speaker"] == 4
    assert line["for_max"] == "called" and line["utc"] == "2026-12-07T01:00:00Z" and line["end_ms"] == 2500
    assert hear.calls[0]["hints"][-1] == "Max" and "Karthi" in hear.calls[0]["hints"]
    faces = ws.of("face")
    assert {"type": "face", "state": "heard", "move": "perk"} in faces
    i = faces.index({"type": "face", "state": "heard", "move": "perk"})
    assert faces[i + 1]["state"] == "listening"                    # back to listening (12a: no answer yet)
    assert check.prompts[0].endswith("\nKarthi: Max, when is the launch?")


def test_common_word_max_not_called(meter):
    hear = FakeHear({BUDGET: "The max budget is forty thousand.", OTHER: "We should finish the maximum today."})
    calls, check, _ = make_calls(meter, hear=hear, check_reply="NOT_FOR_MAX")
    ws = FakeSocket()
    hello(ws)
    play(ws, {1: [(0, 1500, BUDGET)], 2: [(4000, 5500, OTHER)]}, 8000)
    ws.text(type="ended")
    run(calls, ws)
    lines = [m["line"] for m in ws.of("heard")]
    assert [l["for_max"] for l in lines] == [None, None]
    assert len(check.prompts) == 1                               # "maximum" never even reached the AI check
    assert not [f for f in ws.of("face") if f["state"] == "heard"]


def test_followup_within_window_reaches_ai_check_and_after_window_does_not(meter):
    hear = FakeHear({OTHER: "and the date for that?", FOURTH: "and who owns it?"})
    calls, check, _ = make_calls(meter, hear=hear, check_reply="FOLLOW_UP")
    ws = FakeSocket()
    hello(ws)
    ws.do(lambda: setattr(next(iter(calls.running.values())), "spoke_end_ms", 1000))   # Max finished speaking
    play(ws, {2: [(3000, 4500, OTHER)], 3: [(30000, 31500, FOURTH)]}, 34000)            # 2 s after / 29 s after
    ws.text(type="ended")
    run(calls, ws)
    lines = [m["line"] for m in ws.of("heard")]
    assert [(l["text"], l["for_max"]) for l in lines] == [("and the date for that?", "follow_up"),
                                                          ("and who owns it?", None)]
    assert len(check.prompts) == 1


def test_lanes_merge_by_start_time_even_when_transcripts_finish_out_of_order(meter):
    texts = {QUESTION: "one", BUDGET: "two", OTHER: "three", FOURTH: "four"}
    hear = FakeHear(texts, delays={QUESTION: 0.08, BUDGET: 0.05, OTHER: 0.02, FOURTH: 0.0})  # first is slowest
    calls, _, _ = make_calls(meter, hear=hear, check_reply="NOT_FOR_MAX")
    ws = FakeSocket()
    hello(ws)
    play(ws, {1: [(0, 1000, QUESTION)], 2: [(300, 1300, BUDGET)], 3: [(600, 1600, OTHER)],
              4: [(900, 1900, FOURTH)]}, 4000)
    ws.text(type="ended")
    run(calls, ws)
    lines = [m["line"] for m in ws.of("heard")]
    assert [(l["n"], l["text"], l["name"]) for l in lines] == [
        (1, "one", "Prince"), (2, "two", "Rachitaa"), (3, "three", "Praga"), (4, "four", "Karthi")]
    assert [l["start_ms"] for l in lines] == sorted(l["start_ms"] for l in lines)


def test_order_does_not_depend_on_which_lane_runs_first(meter):
    """The worst scheduling: the door delivers lane 3's whole stream first, then lane 2's, 4's and 1's. Lines still
    come out by start time (the audio clock), whatever ran first."""
    from tests.unit.test_calls_fakes import frames

    texts = {QUESTION: "one", BUDGET: "two", OTHER: "three", FOURTH: "four"}
    calls, _, _ = make_calls(meter, hear=FakeHear(texts), check_reply="NOT_FOR_MAX")
    ws = FakeSocket()
    hello(ws)
    speech = {1: (0, 1000, QUESTION), 2: (300, 1300, BUDGET), 3: (600, 1600, OTHER), 4: (900, 1900, FOURTH)}
    for spk in (3, 2, 4, 1):
        for i, (ms, pcm) in enumerate(frames([speech[spk]], 4000)):
            ws.audio(spk, i, ms, pcm)
    ws.text(type="ended")
    run(calls, ws)
    assert [(m["line"]["n"], m["line"]["text"]) for m in ws.of("heard")] == [(1, "one"), (2, "two"), (3, "three"),
                                                                             (4, "four")]


def test_overlapping_speakers_both_lines_kept(meter):
    hear = FakeHear({QUESTION: "I think we should ship on Friday", BUDGET: "no wait"})
    calls, _, _ = make_calls(meter, hear=hear, check_reply="NOT_FOR_MAX")
    ws = FakeSocket()
    hello(ws)
    play(ws, {1: [(0, 4000, QUESTION)], 2: [(1000, 2000, BUDGET)]}, 7000)   # talking over each other
    ws.text(type="ended")
    run(calls, ws)
    lines = [m["line"] for m in ws.of("heard")]                  # as sent, NOT sorted afterwards
    assert [(l["n"], l["name"], l["text"]) for l in lines] == [(1, "Prince", "I think we should ship on Friday"),
                                                               (2, "Rachitaa", "no wait")]
    assert lines[0]["end_ms"] > lines[1]["end_ms"]          # the long one started first and ended last


def test_max_called_inside_someone_elses_long_sentence_is_noticed_at_once(meter):
    from tests.unit.test_calls_fakes import frames

    hear = FakeHear({QUESTION: "so the plan for the launch is this", BUDGET: "Max, when is the launch?"})
    calls, check, _ = make_calls(meter, hear=hear, check_reply="CALLED")
    ws = FakeSocket()
    hello(ws)
    prince = frames([(0, 25000, QUESTION)], 28000)                 # Prince talks 25 s
    rachitaa = frames([(5000, 7000, BUDGET)], 28000)               # Rachitaa calls Max inside it
    at_10s = {}
    for i, ((ms, a), (_, b)) in enumerate(zip(prince, rachitaa)):
        ws.audio(1, i, ms, a)
        ws.audio(2, i, ms, b)
        if ms == 10000:                                            # 2 s after Rachitaa's sentence ended
            ws.do(lambda: at_10s.update(faces=list(ws.of("face")), prompts=list(check.prompts),
                                        heard=list(ws.of("heard"))))
    ws.text(type="ended")
    run(calls, ws)
    assert {"type": "face", "state": "heard", "move": "perk"} in at_10s["faces"]   # noticed at once
    assert len(at_10s["prompts"]) == 1 and at_10s["prompts"][0].endswith("\nRachitaa: Max, when is the launch?")
    assert at_10s["heard"] == []                                   # the transcript still waits for Prince
    lines = [m["line"] for m in ws.of("heard")]                    # and keeps strict start order
    assert [(l["name"], l["for_max"]) for l in lines] == [("Prince", None), ("Rachitaa", "called")]
    assert len(check.prompts) == 1


def test_a_skipped_clip_never_holds_back_later_lines(meter):
    hear = FakeHear({BUDGET: "later line"})
    calls, _, _ = make_calls(meter, hear=hear, check_reply="NOT_FOR_MAX")
    ws = FakeSocket()
    hello(ws)
    play(ws, {1: [(0, 150, QUESTION)], 2: [(100, 1500, BUDGET)]}, 4000)   # a cough starts first, then a sentence
    ws.text(type="ended")
    run(calls, ws)
    assert [m["line"]["text"] for m in ws.of("heard")] == ["later line"] and len(hear.calls) == 1


def test_short_or_quiet_clips_are_never_sent_from_a_call(meter):
    hear = FakeHear({QUESTION: "x"})
    calls, _, _ = make_calls(meter, hear=hear)
    ws = FakeSocket()
    hello(ws)
    play(ws, {1: [(500, 700, QUESTION)], 2: [(500, 3000, 100)]}, 5000)    # a click; a far-away mumble
    ws.text(type="ended")
    run(calls, ws)
    assert hear.calls == []


def test_a_stream_that_stops_mid_sentence_is_still_heard_at_the_end(meter):
    hear = FakeHear({QUESTION: "Max, are you there?"})
    calls, _, _ = make_calls(meter, hear=hear)
    ws = FakeSocket()
    hello(ws)
    play(ws, {4: [(0, 1500, QUESTION)]}, 1500)               # the door stops sending (no silence frames)
    ws.gone()                                                # and the socket drops
    run(calls, ws)
    assert len(hear.calls) == 1 and calls.running == {}


def test_hearing_failure_never_stops_the_lane(meter):
    class Broken(FakeHear):
        async def hear(self, pcm16, hints):
            self.calls.append(1)
            if len(self.calls) == 1:
                raise RuntimeError("boom")
            return await super().hear(pcm16, hints)

    hear = Broken({QUESTION: "second sentence"})
    calls, _, _ = make_calls(meter, hear=hear, check_reply="NOT_FOR_MAX")
    ws = FakeSocket()
    hello(ws)
    play(ws, {1: [(0, 1000, QUESTION), (3000, 4000, QUESTION)]}, 6000)
    ws.text(type="ended")
    run(calls, ws)
    assert [m["line"]["text"] for m in ws.of("heard")] == ["second sentence"]


def test_max_never_hears_himself_and_junk_is_ignored(meter):
    hear = FakeHear({QUESTION: "x"})
    calls, _, _ = make_calls(meter, hear=hear)
    ws = FakeSocket()
    hello(ws)
    play(ws, {0: [(0, 2000, QUESTION)]}, 4000)                # speaker 0 = Max's own voice
    ws.inbox.put_nowait({"type": "websocket.receive", "bytes": b"\x01\x01junk"})
    ws.inbox.put_nowait({"type": "websocket.receive", "text": "{not json"})
    ws.text(type="ping")
    ws.text(type="something_new", x=1)
    ws.text(type="ended")
    run(calls, ws)
    assert hear.calls == [] and ws.of("heard") == []


def test_no_voice_detector_joins_but_hears_nothing(meter, caplog):
    hear = FakeHear({QUESTION: "x"})
    calls, _, posted = make_calls(meter, hear=hear)
    calls.detector = None                                   # the model file is missing
    ws = FakeSocket()
    hello(ws)
    play(ws, {1: [(0, 2000, QUESTION)]}, 4000)
    ws.text(type="ended")
    with caplog.at_level(logging.WARNING):
        run(calls, ws)
    assert ws.of("join") and hear.calls == [] and "hear nothing" in caplog.text


def test_finish_always_closes_even_if_the_detector_fails(meter):
    class Broken:
        def probability(self, pcm16):
            raise RuntimeError("onnx broke")

    calls, _, _ = make_calls(meter)
    calls.detector = type("D", (), {"voice": lambda self: Broken()})()
    ws = FakeSocket()
    hello(ws)

    def burst():                                      # frames still queued when the call ends
        call = next(iter(calls.running.values()))
        for i in range(50):
            calls._audio(call, frame_bytes(1, i, i * 20, tone(20, QUESTION)))

    ws.do(burst)
    ws.text(type="ended")
    run(calls, ws)
    assert ws.closed is not None and calls.running == {}
    assert ws.sent[-1] == {"type": "face", "state": "listening", "move": "bye"}


def test_quick_rejoin_after_end_is_not_refused(meter):
    gate = {}

    class Slow(FakeHear):                                      # the first call is still hearing its last sentence
        async def hear(self, pcm16, hints):
            await gate["open"].wait()
            return await super().hear(pcm16, hints)

    hear = Slow({QUESTION: "last words"})
    calls, _, _ = make_calls(meter, hear=hear, check_reply="NOT_FOR_MAX")

    async def scenario():
        gate["open"] = asyncio.Event()
        first = FakeSocket()
        hello(first)
        play(first, {1: [(0, 1000, QUESTION)]}, 1000)
        first.text(type="ended")
        task = asyncio.create_task(calls.handle(first))
        while not first.of("join") or calls.running:
            await asyncio.sleep(0.005)
        assert not task.done()                            # still hearing the last sentence
        second = FakeSocket()
        hello(second)
        second.text(type="ended")
        await asyncio.wait_for(calls.handle(second), 5)
        gate["open"].set()
        await asyncio.wait_for(task, 5)
        return first, second

    first, second = asyncio.run(scenario())
    assert second.of("join") and not second.of("leave")
    assert [m["line"]["text"] for m in first.of("heard")] == ["last words"] and calls.running == {}


# ---------------------------------------------------------------- privacy

def test_audio_never_written_to_disk(meter, monkeypatch, caplog):
    written = []
    real_open = builtins.open

    def watching_open(file, mode="r", *args, **kw):
        if any(c in str(mode) for c in "wax+"):
            written.append(str(file))
        return real_open(file, mode, *args, **kw)

    monkeypatch.setattr(builtins, "open", watching_open)
    monkeypatch.setattr(io, "open", watching_open)
    hear = FakeHear({QUESTION: "Max, when is the launch?"})
    calls, _, _ = make_calls(meter, hear=hear)
    ws = FakeSocket()
    hello(ws)
    play(ws, {4: [(0, 2000, QUESTION)]}, 4000)
    ws.text(type="ended")
    with caplog.at_level(logging.DEBUG):
        run(calls, ws)
    assert ws.of("heard")
    assert all(p.endswith(".jsonl") and "usage-" in p for p in written), written      # only the usage meter
    pcm = tone(20, QUESTION)
    for p in set(written):
        assert pcm[100:140] not in open(p, "rb").read()
    assert all(len(r.getMessage()) < 400 and "\\x" not in r.getMessage() for r in caplog.records)
