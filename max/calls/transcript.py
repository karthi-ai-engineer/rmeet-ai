"""
One call's transcript: every speaker's sentences merged into one list by start time. In memory only (Step 12; Step 13
stores it with deletion), and only the last [calls] transcript_lines_kept lines. Never the audio.

  t = Transcript(started_utc, keep=300)
  key = t.expect(speaker, start_ms)        a sentence went to be heard
  lines = t.done(key, text, name=..., end_ms=...)   its words (None = no speech) -> the lines now ready, in order

Hearing takes a different time per sentence, so results can come back out of order. A line is released only when
every sentence that started before it is back AND every lane has processed the audio past its start
(caught_up(start_ms), from the call: no earlier sentence can still turn up). So lines (and their numbers) come out
in start order by the audio clock alone, whichever lane's task happened to run first.
heard_before(key, k) gives the lines heard so far that started earlier (released or still held back), for "was Max
called?", which runs as soon as a line is heard and never waits for the order.
Times: `ms` on the call's audio clock; `utc` = the call's start (from the audio door) + ms.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

from max.clock import iso


@dataclass
class Line:
    n: int
    speaker: int
    user_id: str
    name: str
    start_ms: int
    end_ms: int
    utc: str
    text: str
    for_max: str | None = None        # "called" | "follow_up" | None

    def message(self) -> dict:
        """The line as sent to the call page (contract: the "heard" message)."""
        return {"n": self.n, "speaker": self.speaker, "name": self.name, "start_ms": self.start_ms,
                "end_ms": self.end_ms, "utc": self.utc, "text": self.text, "for_max": self.for_max}


_WAITING = object()


class Transcript:
    def __init__(self, started: datetime, keep: int, caught_up: Callable[[int], bool] | None = None):
        self.started, self.keep = started, keep
        self.caught_up = caught_up or (lambda start_ms: True)
        self.lines: list[Line] = []               # sorted by (start_ms, speaker)
        self.pending: dict[tuple[int, int], object] = {}
        self.count = 0

    def expect(self, speaker: int, start_ms: int) -> tuple[int, int]:
        key = (start_ms, speaker)
        self.pending[key] = _WAITING
        return key

    def done(self, key: tuple[int, int], text: str | None, *, user_id: str = "", name: str = "",
             end_ms: int = 0, for_max: str | None = None) -> list[Line]:
        self.pending[key] = (text, user_id, name, end_ms, for_max)
        return self.release()

    def release(self, force: bool = False) -> list[Line]:
        """The lines now ready, in start order. force (the call ended): everything heard goes out, sentences
        still being heard are given up."""
        released = []
        while self.pending:
            first = min(self.pending)
            result = self.pending[first]
            if result is _WAITING or not self.caught_up(first[0]):
                if not force:
                    break
                if result is _WAITING:
                    del self.pending[first]
                    continue
            del self.pending[first]
            text, user_id, name, end_ms, for_max = result
            if text:
                released.append(self._add(first, text, user_id, name, end_ms, for_max))
        return released

    def drop_held(self, from_ms: int) -> None:
        """Step 13a, Max paused at from_ms: lines heard but still held back (waiting for the order) that started
        there or later are thrown away. Sentences still being heard are dropped by the caller when they come back."""
        for key, result in self.pending.items():
            if key[0] >= from_ms and result is not _WAITING:
                self.pending[key] = (None, "", "", 0, None)

    def heard_before(self, key: tuple[int, int], k: int) -> list[tuple[str, str]]:
        """The last k lines heard so far that started before `key`, as (name, text), oldest first. Sentences
        still being heard are not in it yet."""
        if k <= 0:
            return []
        known = [((l.start_ms, l.speaker), l.name, l.text) for l in self.lines if (l.start_ms, l.speaker) < key]
        known += [(kk, r[2], r[0]) for kk, r in self.pending.items() if r is not _WAITING and kk < key and r[0]]
        return [(name, text) for _, name, text in sorted(known)[-k:]]

    def _add(self, key: tuple[int, int], text: str, user_id: str, name: str, end_ms: int,
             for_max: str | None) -> Line:
        start_ms, speaker = key
        self.count += 1
        line = Line(self.count, speaker, user_id, name, start_ms, end_ms,
                    iso(self.started + timedelta(milliseconds=start_ms)), text, for_max)
        bisect.insort(self.lines, line, key=lambda l: (l.start_ms, l.speaker))
        del self.lines[: max(0, len(self.lines) - self.keep)]
        return line
