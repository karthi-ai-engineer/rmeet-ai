"""Step 12a: hearing lanes (one per speaker: voice detector -> sentence after 1 s quiet, 30 s cap, gates), the
transcript (lines by start time, UTC times, memory only), "was Max called?" and the real voice detector."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import numpy as np
import pytest

from limits import LimitsStore
from max.calls import called
from max.calls.lane import Lane, dbfs
from max.calls.transcript import Transcript
from max.calls.vad import MODEL_FILE, load_detector
from max.llm import LLM, BackendError, Result
from tests.unit.test_calls_fakes import LoudVoice, frames, tone


@pytest.fixture(autouse=True)
def store():
    global STORE
    STORE = LimitsStore()          # after conftest pointed LIMITS_FILE at this test's own folder
    yield STORE


def settings():
    return STORE.get().calls


def run_lane(speech, until_ms, voice=None):
    lane = Lane(1, voice or LoudVoice(), settings)
    clips = [c for ms, pcm in frames(speech, until_ms) if (c := lane.push(ms, pcm))]
    if (c := lane.flush()):
        clips.append(c)
    return clips


# ---------------------------------------------------------------- lanes

def test_one_sentence_ends_after_one_second_of_quiet():
    clips = run_lane([(1000, 3000, 3000)], 6000)
    assert len(clips) == 1
    c = clips[0]
    assert c.speaker == 1 and 700 <= c.start_ms <= 1000 and c.end_ms == 3000    # a little audio before (pre-roll)
    assert len(c.pcm) == (c.end_ms - c.start_ms) * 32


def test_short_pause_keeps_one_sentence_and_long_pause_splits():
    assert len(run_lane([(0, 1000, 3000), (1600, 2500, 3000)], 5000)) == 1      # 0.6 s pause: same sentence
    assert len(run_lane([(0, 1000, 3000), (2200, 3000, 3000)], 5000)) == 2      # 1.2 s pause: two


def test_short_or_quiet_clips_never_sent_to_transcribe():
    assert run_lane([(1000, 1200, 3000)], 4000) == []                  # 0.2 s: a click, a cough
    assert run_lane([(1000, 3000, 120)], 5000) == []                   # about -49 dBFS: too quiet
    assert run_lane([], 5000) == []                                    # silence
    assert len(run_lane([(1000, 1400, 3000)], 4000)) == 1              # 0.4 s is a real (short) "yes"
    assert dbfs(tone(100, 0)) == -120.0 and -25 < dbfs(tone(100, 3000)) < -22     # sine: peak -20.8, RMS -23.8


def test_thirty_second_sentence_is_cut():
    clips = run_lane([(0, 45000, 3000)], 47000)
    assert len(clips) == 2
    first, second = clips
    assert first.end_ms - first.start_ms == 30000
    assert second.start_ms == first.end_ms and second.end_ms == 45000      # nothing lost between the parts


def test_a_stopped_stream_ends_the_sentence_on_tick():
    lane = Lane(1, LoudVoice(), settings)
    for ms, pcm in frames([(0, 1000, 3000)], 1000):
        assert lane.push(ms, pcm) is None
    assert lane.talking and lane.tick(1500) is None                    # not yet 1 s of quiet
    clip = lane.tick(2000)
    assert clip is not None and clip.end_ms == 1000 and not lane.talking


def test_pre_roll_is_a_setting(tmp_path):
    own = tmp_path / "own.toml"
    own.write_text("[calls]\npre_roll_ms = 0\n", encoding="utf-8")
    store = LimitsStore(own)
    lane = Lane(1, LoudVoice(), lambda: store.get().calls)
    clip = [c for ms, pcm in frames([(1000, 2000, 3000)], 4000) if (c := lane.push(ms, pcm))][0]
    assert clip.start_ms == 1000
    own.write_text("[calls]\npre_roll_ms = 500\n", encoding="utf-8")
    clip = [c for ms, pcm in frames([(1000, 2000, 3000)], 4000) if (c := lane.push(ms, pcm))][0]
    assert clip.start_ms == 500


def test_lane_says_when_a_sentence_starts_and_when_it_is_dropped():
    started, dropped = [], []
    lane = Lane(1, LoudVoice(), settings, started=started.append, dropped=dropped.append)
    clips = [c for ms, pcm in frames([(1000, 1100, 3000), (3000, 4000, 3000), (6000, 41000, 3000)], 43000)
             if (c := lane.push(ms, pcm))]
    assert [c.start_ms for c in clips] == started[1:]           # every part, as soon as it starts
    assert dropped == [started[0]]                              # the 0.1 s click never reaches hearing
    assert len(clips) == 3 and clips[2].start_ms == clips[1].end_ms     # the 35 s one: cut, next part at once


def test_lanes_use_the_audio_clock_only(monkeypatch):
    import time

    monkeypatch.setattr(time, "time", lambda: (_ for _ in ()).throw(AssertionError("wall clock used")))
    monkeypatch.setattr(time, "monotonic", lambda: (_ for _ in ()).throw(AssertionError("wall clock used")))
    assert len(run_lane([(0, 1000, 3000)], 3000)) == 1


def test_live_settings_change_the_quiet_time(tmp_path, monkeypatch):
    own = tmp_path / "own.toml"
    own.write_text("[calls]\nquiet_end_s = 0.5\n", encoding="utf-8")
    store = LimitsStore(own)
    lane = Lane(1, LoudVoice(), lambda: store.get().calls)
    clips = [c for ms, pcm in frames([(0, 1000, 3000), (1700, 2500, 3000)], 4000) if (c := lane.push(ms, pcm))]
    assert len(clips) == 2                                              # 0.7 s pause now splits


# ---------------------------------------------------------------- transcript

STARTED = datetime(2026, 12, 7, 1, 0, tzinfo=timezone.utc)


def test_transcript_times_utc():
    t = Transcript(STARTED, keep=300)
    k = t.expect(1, 61500)
    [line] = t.done(k, "Max, when is the launch?", user_id="aad-karthi", name="Karthi", end_ms=63000)
    assert line.utc == "2026-12-07T01:01:01Z" and line.n == 1
    assert line.message() == {"n": 1, "speaker": 1, "name": "Karthi", "start_ms": 61500, "end_ms": 63000,
                              "utc": "2026-12-07T01:01:01Z", "text": "Max, when is the launch?", "for_max": None}


def test_transcript_releases_lines_in_start_order_and_skips_no_speech():
    t = Transcript(STARTED, keep=300)
    a, b, c = t.expect(1, 1000), t.expect(2, 2000), t.expect(3, 3000)
    assert t.done(c, "third", name="C", end_ms=3500) == []              # waits for the earlier ones
    assert t.done(b, None, name="B", end_ms=2500) == []                 # no speech: no line, still in order
    released = t.done(a, "first", name="A", end_ms=1500)
    assert [(l.n, l.text) for l in released] == [(1, "first"), (2, "third")]
    assert [l.text for l in t.lines] == ["first", "third"]


def test_transcript_keeps_only_the_last_lines_in_memory():
    t = Transcript(STARTED, keep=10)
    for i in range(25):
        t.done(t.expect(1, i * 1000), f"line {i}", name="A", end_ms=i * 1000 + 500)
    assert len(t.lines) == 10 and t.lines[0].text == "line 15"
    assert t.heard_before((21_000, 1), 3) == [("A", "line 18"), ("A", "line 19"), ("A", "line 20")]


def test_transcript_waits_until_every_lane_has_heard_past_the_start():
    """Order by the audio clock only: a line is released when every lane has processed audio past its start."""
    heard_to = {"ms": 0}
    t = Transcript(STARTED, keep=300, caught_up=lambda ms: heard_to["ms"] >= ms)
    k3 = t.expect(3, 600)
    assert t.done(k3, "three", name="C", end_ms=1600) == []       # lane 2 hasn't reached 600 yet
    heard_to["ms"] = 300
    k2 = t.expect(2, 300)                                         # lane 2 finds its earlier sentence
    heard_to["ms"] = 2000
    assert t.release() == []                                      # "two" is still being heard
    assert [l.text for l in t.done(k2, "two", name="B", end_ms=1300)] == ["two", "three"]
    k9 = t.expect(1, 9000)
    t.done(t.expect(4, 5000), "late", name="D", end_ms=5500)      # lanes not there yet: held
    assert [l.text for l in t.release(force=True)] == ["late"]    # the call ended: what is heard goes out
    assert t.pending == {}


def test_heard_before_includes_held_back_lines_but_not_ones_still_being_heard():
    t = Transcript(STARTED, keep=300)
    a, b, c, d = t.expect(1, 0), t.expect(2, 1000), t.expect(3, 2000), t.expect(4, 3000)
    t.done(b, "held back", name="B", end_ms=1500)                  # waits for A (still being heard)
    t.done(c, None, name="C", end_ms=2500)                         # no speech
    assert t.heard_before(d, 5) == [("B", "held back")]
    assert t.heard_before(d, 0) == [] and t.heard_before(a, 5) == []


def test_overlapping_lines_are_kept_sorted_by_start():
    t = Transcript(STARTED, keep=300)
    t.done(t.expect(2, 1000), "short one", name="B", end_ms=2000)        # registered first (ended first)
    t.done(t.expect(1, 0), "long one", name="A", end_ms=5000)
    assert [l.text for l in t.lines] == ["long one", "short one"]


# ---------------------------------------------------------------- was Max called?

SOUNDS = ["max", "macs", "mags", "mack", "maks", "marks"]


@pytest.mark.parametrize("text,check", [
    ("Max, when is the launch?", True), ("hey MAX what's up", True), ("Marks, can you check?", True),
    ("the maximum is ten", False), ("maxed out", False), ("we need to finish today", False),
    ("the max budget is forty", True),   # the AI decides that one (not for Max)
])
def test_name_as_a_whole_word_reaches_the_check(text, check):
    assert called.needs_check(text, 50_000, SOUNDS, spoke_end_ms=None, window_s=20) is check


def test_followup_window_rule():
    assert called.needs_check("and the date?", 30_000, SOUNDS, spoke_end_ms=20_000, window_s=20)
    assert not called.needs_check("and the date?", 45_000, SOUNDS, spoke_end_ms=20_000, window_s=20)
    assert not called.needs_check("and the date?", 30_000, SOUNDS, spoke_end_ms=None, window_s=20)


class RecordingBackend:
    def __init__(self, replies):
        self.replies, self.prompts = list(replies), []

    async def generate(self, model, prompt, system, max_output_tokens, timeout_s):
        self.prompts.append(prompt)
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return Result(r, {"in": 50, "out": 1})


def check_llm(meter, replies):
    backend = RecordingBackend(replies)
    async def no_wait(seconds):
        pass

    return LLM(backend, meter, ["main"], sleep=no_wait).for_source("calls"), backend


def test_check_prompt_and_answers(meter):
    lines = [("Prince", "the max budget is forty"), ("Rachitaa", "ok"), ("Karthi", "Max, when is the launch?")]
    for reply, want in [("CALLED", "called"), (" follow_up.\n", "follow_up"), ("NOT_FOR_MAX", None),
                        ("Yes, he was called", None), ("", None), (BackendError("server", 500), None)]:
        llm, backend = check_llm(meter, [reply, reply])
        assert asyncio.run(called.check(llm, lines, timeout_s=5)) == want
        prompt = backend.prompts[0]
        assert prompt.startswith("Decide whether the LAST line was spoken to Max")
        assert prompt.endswith("\nKarthi: Max, when is the launch?")
        assert "Prince: the max budget is forty\nRachitaa: ok\n" in prompt
    kinds = {(e["source"], e["kind"]) for e in meter.read_events()}
    assert kinds == {("calls", "meeting_check")}


def test_check_without_a_model_is_not_called():
    assert asyncio.run(called.check(None, [("A", "Max?")], timeout_s=5)) is None


# ---------------------------------------------------------------- the real voice detector (Silero, ONNX, no torch)

def test_vad_real_model():
    if not MODEL_FILE.exists():
        pytest.skip(f"voice detector model not here ({MODEL_FILE})")
    det = load_detector()
    voice = det.voice()
    probs = [voice.probability(tone(20, 0)) for _ in range(50)]            # 1 s of silence
    assert all(0.0 <= p < 0.2 for p in probs)
    rng = np.random.default_rng(1)
    noise = (rng.normal(0, 300, 16000)).astype("<i2").tobytes()
    p = voice.probability(noise)
    assert 0.0 <= p <= 1.0 and voice.state.shape == (2, 1, 128) and voice.context.shape == (64,)
    other = det.voice()                                                     # each speaker has its own state
    assert other.state is not voice.state and not other.state.any()


def test_missing_vad_model_means_no_detector(tmp_path, caplog):
    assert load_detector(tmp_path / "nope.onnx") is None
    assert "voice detector" in caplog.text
