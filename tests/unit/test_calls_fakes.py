"""Shared fakes for the call tests (Step 12a; helpers only, no tests here): audio, a loudness-based voice detector,
a fake hearing model, a fake call socket. No network, no model files, audio time only (tests are instant)."""

from __future__ import annotations

import asyncio
import json
import math
import struct
from functools import lru_cache
from types import SimpleNamespace

KEY = "test-call-key-0123456789"
RATE = 16000
FRAME_MS = 20


@lru_cache(maxsize=64)
def tone(ms: int, amplitude: int) -> bytes:
    """`ms` of a 200 Hz tone (or silence with amplitude 0), PCM16 mono 16 kHz."""
    n = RATE * ms // 1000
    return struct.pack(f"<{n}h", *(int(amplitude * math.sin(2 * math.pi * 200 * i / RATE)) for i in range(n)))


def frames(speech: list[tuple[int, int, int]], until_ms: int) -> list[tuple[int, bytes]]:
    """20 ms frames from 0 to until_ms: (ms, pcm). speech = [(start_ms, end_ms, amplitude)]; silence elsewhere."""
    out = []
    for ms in range(0, until_ms, FRAME_MS):
        amp = next((a for s, e, a in speech if s <= ms < e), 0)
        out.append((ms, tone(FRAME_MS, amp)))
    return out


def peak(pcm: bytes) -> int:
    n = len(pcm) // 2
    return max((abs(v) for v in struct.unpack(f"<{n}h", pcm[: n * 2])), default=0)


class LoudVoice:
    """Fake voice detector for one speaker: 'speech' when the frame has any sound above a small floor."""

    def __init__(self, floor: int = 50):
        self.floor, self.windows = floor, 0

    def probability(self, pcm16: bytes) -> float:
        self.windows += 1
        return 1.0 if peak(pcm16) > self.floor else 0.0


class LoudDetector:
    def __init__(self, floor: int = 50):
        self.floor = floor

    def voice(self) -> LoudVoice:
        return LoudVoice(self.floor)


class FakeHear:
    """Stands in for LLM.hear(): the words come from the clip's loudness (each test speaker has its own), with an
    optional delay per speaker so transcripts can finish out of order."""

    def __init__(self, texts: dict[int, str], delays: dict[int, float] | None = None):
        self.texts, self.delays = texts, delays or {}
        self.calls: list[dict] = []

    async def hear(self, pcm16: bytes, hints: list[str]):
        amp = peak(pcm16)
        self.calls.append({"amp": amp, "hints": list(hints), "bytes": len(pcm16)})
        key = min(self.texts, key=lambda a: abs(a - amp))
        await asyncio.sleep(self.delays.get(key, 0))
        return SimpleNamespace(text=self.texts[key])


class FakeSocket:
    """The audio door's side of the call socket, scripted: queue messages, then let Calls.handle() run."""

    def __init__(self, host: str = "127.0.0.1", headers: dict | None = None, key: str | None = KEY):
        self.client = SimpleNamespace(host=host, port=50000)
        self.headers = {"host": "127.0.0.1:3978", **({"x-max-call-key": key} if key else {}), **(headers or {})}
        self.inbox: asyncio.Queue = asyncio.Queue()
        self.sent: list = []
        self.accepted = False
        self.closed: int | None = None

    # what Calls.handle() uses (Starlette's WebSocket)
    async def accept(self):
        self.accepted = True

    async def close(self, code: int = 1000, reason: str | None = None):
        if self.closed is None:
            self.closed = code

    async def receive(self) -> dict:
        await asyncio.sleep(0)                        # like a real socket: other tasks run between messages
        while True:
            item = await self.inbox.get()
            if callable(item):
                item()
                continue
            return item

    async def send_text(self, text: str):
        if self.closed is not None:
            raise RuntimeError("closed")
        self.sent.append(json.loads(text))

    async def send_bytes(self, data: bytes):
        if self.closed is not None:
            raise RuntimeError("closed")
        self.sent.append(data)

    # the script
    def text(self, **msg):
        self.inbox.put_nowait({"type": "websocket.receive", "text": json.dumps(msg)})

    def audio(self, speaker: int, seq: int, ms: int, pcm: bytes):
        from max.calls.socket import frame_bytes

        self.inbox.put_nowait({"type": "websocket.receive", "bytes": frame_bytes(speaker, seq, ms, pcm)})

    def do(self, fn):
        self.inbox.put_nowait(fn)

    def gone(self):
        self.inbox.put_nowait({"type": "websocket.disconnect", "code": 1006})

    def of(self, kind: str) -> list[dict]:
        return [m for m in self.sent if isinstance(m, dict) and m.get("type") == kind]


def hello(ws: FakeSocket, chat_id: str = "19:meeting-launch", started: str = "2026-12-07T01:00:00Z",
          people: dict[int, str] | None = None, recording: bool = True,
          join_url: str = "https://teams.example/l/meetup-join/launch"):
    ws.text(type="hello", call_id="call-1", chat_id=chat_id, join_url=join_url, started_utc=started)
    for index, name in (people or {1: "Prince", 2: "Rachitaa", 3: "Praga", 4: "Karthi"}).items():
        ws.text(type="participant", index=index, user_id=f"aad-{name.lower()}", name=name, joined=True)
    if recording:
        ws.text(type="recording_status", on=True)


def play(ws: FakeSocket, streams: dict[int, list[tuple[int, int, int]]], until_ms: int):
    """Interleave every speaker's 20 ms frames by time, like the door sends them."""
    per = {spk: frames(speech, until_ms) for spk, speech in streams.items()}
    seq = {spk: 0 for spk in streams}
    for i in range(until_ms // FRAME_MS):
        for spk, fr in per.items():
            ms, pcm = fr[i]
            ws.audio(spk, seq[spk], ms, pcm)
            seq[spk] += 1


def meeting_db(tmp_path=None):
    """An in-memory Max database (usable from another thread) with one meeting and its chat."""
    import sqlite3

    from max.store import db
    from max.store import meetings as ms

    conn = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    db.migrate(conn)
    row = {k: None for k in ms.FIELDS}
    row.update(key="k-launch", ical_uid="ical-launch", owner="aad-prince", copy_id="c1", subject="Launch sync",
               body="", organizer="aad-prince", people=[], start_at="2026-12-07T01:00:00Z",
               end_at="2026-12-07T01:30:00Z", online=True, chat_id="19:meeting-launch",
               join_url="https://teams.example/l/meetup-join/launch", cancelled=False, sensitivity="normal",
               show_as="busy", all_day=False, series="", modified="", raw={}, deleted=False)
    ms.upsert(conn, row)
    return conn


class CallLimits:
    """The usual limits with some [calls] (or [time]) settings changed for one test (Step 13a)."""

    def __init__(self, time: dict | None = None, **calls):
        from limits import LimitsStore

        self.store, self.calls, self.time = LimitsStore(), calls, time or {}

    def get(self):
        lim = self.store.get()
        return lim.model_copy(update={"calls": lim.calls.model_copy(update=self.calls),
                                      "time": lim.time.model_copy(update=self.time)})
