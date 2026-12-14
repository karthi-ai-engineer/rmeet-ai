"""
A hearing lane: one per speaker in a call. 20 ms frames in, finished sentences ("clips") out.

  lane = Lane(speaker, voice, settings, started=..., dropped=...)   settings(): the live [calls] limits
  clip = lane.push(ms, pcm)                 a Clip when a sentence just ended, else None
  clip = lane.tick(ms)                      time passed without audio (the stream stopped mid-sentence)
  clip = lane.flush()                       the call ended

Rules ([calls] settings, read live): a sentence starts when the detector says "voice" (voice_start) and goes on while
it stays above voice_end; quiet_end_s of quiet ends it; a sentence longer than max_sentence_s is cut (the next part
starts at once, nothing lost). A clip with less than min_speech_s of voice or quieter than min_loudness_dbfs is never
sent to be heard (a click, a cough, room noise). pre_roll_ms of audio from just before the voice starts is kept
(the detector notices a word a little late).
started(start_ms) is called the moment a sentence (or the next part of a cut one) begins, so the transcript can keep
its place in start order while it is still being spoken; dropped(start_ms) when it then fails the gates.
Timing uses only the frames' `ms` (the call's own audio clock), never the wall clock. Audio stays in memory.
"""

from __future__ import annotations

import logging
import math
from collections import deque
from dataclasses import dataclass
from typing import Callable

import numpy as np

from .vad import Voice

log = logging.getLogger("max.calls")

BYTES_PER_MS = 32          # 16 kHz x 2 bytes (PCM16 mono): the audio format, not a setting


@dataclass
class Clip:
    speaker: int
    start_ms: int
    end_ms: int
    pcm: bytes = b""


def dbfs(pcm16: bytes) -> float:
    """Loudness (RMS) in dB below full scale; -120 for silence."""
    x = np.frombuffer(pcm16[: len(pcm16) - len(pcm16) % 2], dtype="<i2").astype(np.float64)
    if not len(x):
        return -120.0
    rms = math.sqrt(float(np.mean(x * x)))
    return max(-120.0, 20 * math.log10(rms / 32768.0)) if rms > 0 else -120.0


class Lane:
    def __init__(self, speaker: int, voice: Voice, settings: Callable,
                 started: Callable[[int], None] | None = None, dropped: Callable[[int], None] | None = None):
        self.speaker, self.voice, self.settings = speaker, voice, settings
        self.started, self.dropped = started or (lambda ms: None), dropped or (lambda ms: None)
        self.before: deque[tuple[int, bytes]] = deque()     # recent quiet frames (pre-roll)
        self.frames: list[tuple[int, bytes]] = []           # the sentence so far
        self.talking = False
        self.start_ms = self.voice_end_ms = self.voiced_ms = 0
        self.voiced_total = 0                               # all voiced ms so far (barge-in counts new voice)
        self.skipped = 0                                    # clips never sent (too short or too quiet)

    def push(self, ms: int, pcm: bytes) -> Clip | None:
        s = self.settings()
        dur = len(pcm) // BYTES_PER_MS
        p = self.voice.probability(pcm)
        if not self.talking:
            if p < s.voice_start:
                self.before.append((ms, pcm))
                while self.before and ms + dur - self.before[0][0] > s.pre_roll_ms:
                    self.before.popleft()
                return None
            self.talking = True
            self.frames = list(self.before)
            self.before.clear()
            self.start_ms = self.frames[0][0] if self.frames else ms
            self.voiced_ms = 0
            self.started(self.start_ms)
        elif not self.frames:                       # the first frame after a cut
            self.start_ms = ms
            self.started(self.start_ms)
        self.frames.append((ms, pcm))
        if p >= s.voice_end:
            self.voiced_ms += dur
            self.voiced_total += dur
            self.voice_end_ms = ms + dur
        end = ms + dur
        if end - self.voice_end_ms >= s.quiet_end_s * 1000:
            return self._close(self.voice_end_ms, done=True)
        if end - self.start_ms >= s.max_sentence_s * 1000:
            return self._close(end, done=False)
        return None

    def tick(self, ms: int) -> Clip | None:
        """No audio for a while (the door stopped sending this speaker): end the sentence on time."""
        if self.talking and ms - self.voice_end_ms >= self.settings().quiet_end_s * 1000:
            return self._close(self.voice_end_ms, done=True)
        return None

    def flush(self) -> Clip | None:
        return self._close(self.voice_end_ms, done=True) if self.talking else None

    def _close(self, until_ms: int, done: bool) -> Clip | None:
        """The sentence up to `until_ms` as a clip (None if it fails the gates). done=False: cut at the cap, the
        speaker goes on talking (the next frame starts the next part)."""
        s = self.settings()
        pcm = b"".join(f for t, f in self.frames if t < until_ms)
        clip = Clip(self.speaker, self.start_ms, until_ms, pcm)
        voiced = self.voiced_ms
        self.frames, self.voiced_ms = [], 0
        self.talking = not done
        if not done:
            self.voice_end_ms = until_ms        # the quiet time counts from the cut
        if voiced < s.min_speech_s * 1000 or dbfs(pcm) < s.min_loudness_dbfs:
            self.skipped += 1
            self.dropped(clip.start_ms)
            log.debug("speaker %d: clip of %d ms not sent (voice %d ms)", self.speaker, until_ms - clip.start_ms,
                      voiced)
            return None
        return clip
