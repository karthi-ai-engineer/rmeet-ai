"""
The call socket between the audio door (the simulator now; the real C# door later) and Max:
ws://127.0.0.1:3978/calls/media. Messages: docs/plans/step-12-contract.md section 3.

  refused(websocket, key)          why this connection may not talk to Max (None = OK)
  parse_frame(data) / frame_bytes(...)   binary audio frames: 16-byte header + PCM16 mono 16 kHz
  SpeakerQueue(speaker)            frames waiting for one speaker's lane: at most 2 s, the oldest dropped (and logged)
  Outbox(websocket)                the ONE sender: everything Max sends goes through it, in order

Who may connect (checked inside the handler: the HTTP guard does not cover sockets): only this PC (the peer address
and the Host name), no proxy or tunnel (Forwarded / X-Forwarded-* headers), and the X-Max-Call-Key header must
match CALL_SOCKET_KEY. Otherwise the socket is closed with 4403.
"""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import struct
from dataclasses import dataclass

log = logging.getLogger("max.calls")

LOCAL_HOSTS = {"127.0.0.1", "::1"}
LOCAL_NAMES = {"127.0.0.1", "localhost", "::1"}
REFUSED = 4403
HEADER = struct.Struct("<BBHIQ")       # version, kind, speaker, seq, ms
VERSION, AUDIO = 1, 1
QUEUE_FRAMES = 100                     # 2 s of 20 ms frames per speaker


def refused(websocket, key: str | None) -> str | None:
    """The reason this connection is refused, or None. Never names the key."""
    host = websocket.client.host if websocket.client else ""
    headers = {k.lower(): v for k, v in websocket.headers.items()}
    named = (headers.get("host") or "").rsplit(":", 1)[0].strip("[]").lower()
    if host not in LOCAL_HOSTS or named not in LOCAL_NAMES:
        return "not from this PC"
    if any(k == "forwarded" or k.startswith("x-forwarded-") for k in headers):
        return "came through a proxy"
    given = headers.get("x-max-call-key") or ""
    if not key:
        return "no call key set (CALL_SOCKET_KEY)"
    if not hmac.compare_digest(given.encode(), key.encode()):
        return "wrong call key"
    return None


@dataclass
class Frame:
    speaker: int
    seq: int
    ms: int
    pcm: bytes


def parse_frame(data: bytes) -> Frame | None:
    """An audio frame, or None for anything else (wrong version or kind, too short, odd length)."""
    if len(data) < HEADER.size or (len(data) - HEADER.size) % 2:
        return None
    version, kind, speaker, seq, ms = HEADER.unpack_from(data)
    if version != VERSION or kind != AUDIO:
        return None
    return Frame(speaker, seq, ms, bytes(data[HEADER.size:]))


def frame_bytes(speaker: int, seq: int, ms: int, pcm: bytes) -> bytes:
    return HEADER.pack(VERSION, AUDIO, speaker, seq, ms) + pcm


class SpeakerQueue(asyncio.Queue):
    """Frames for one speaker's lane. If the lane falls behind by more than 2 s, the oldest frames are dropped (a
    late sentence is worth less than keeping up) and that is logged."""

    def __init__(self, speaker: int, frames: int = QUEUE_FRAMES):
        super().__init__(maxsize=frames)
        self.speaker, self.dropped = speaker, 0

    def push(self, frame) -> None:
        """Add a frame without waiting (the reader never waits)."""
        if self.full():
            self.get_nowait()
            self.dropped += 1
            if self.dropped == 1 or self.dropped % 100 == 0:
                log.warning("speaker %d: hearing fell behind, %d audio frames dropped", self.speaker, self.dropped)
        self.put_nowait(frame)


class Outbox:
    """The one sender. send() never waits; a closed socket just ends sending (nothing is retried)."""

    def __init__(self, websocket):
        self.websocket = websocket
        self.queue: asyncio.Queue = asyncio.Queue()
        self.open = True
        self.task: asyncio.Task | None = None

    def start(self) -> None:
        self.task = asyncio.create_task(self._run())

    def send(self, message: dict | bytes) -> None:
        if self.open:
            self.queue.put_nowait(message)

    async def _run(self) -> None:
        while True:
            message = await self.queue.get()
            if message is None:
                return
            try:
                if isinstance(message, bytes):
                    await self.websocket.send_bytes(message)
                else:
                    await self.websocket.send_text(json.dumps(message, ensure_ascii=False))
            except Exception:                      # the door went away
                self.open = False
                return

    async def close(self, timeout_s: float = 2.0) -> None:
        """Send what is queued, then stop."""
        if self.task is None:
            return
        self.queue.put_nowait(None)
        try:
            await asyncio.wait_for(asyncio.shield(self.task), timeout_s)
        except (asyncio.TimeoutError, TimeoutError):
            self.task.cancel()
        self.open = False
