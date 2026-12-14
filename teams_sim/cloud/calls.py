"""
Teams calls in the simulator (Step 12). Stands in for Teams' call servers and the "audio door" that will carry a real
call's audio to Max later: one call per meeting, everyone's voice on their own lane, Max on one WebSocket.
Contract: docs/plans/step-12-contract.md (§3 messages and the 16-byte frame header, §5 this side).

  GET  /api/calls/meeting/{event}?as=   the call page's lobby: the meeting, its chat, who is invited, the running call
                                        (if any), whether it can be joined now; {event} = a calendar copy id or the
                                        meeting id
  GET  /api/calls/voice                 the local voice server's health ({"ok", "model"}; ok false = not running)
  POST /api/calls/join {event_id, as}   join (403 not invited, 409 ended / cancelled / earlier than [calls]
                                        join_early_min, 400 not a Teams meeting); a second join = the same call
  POST /api/calls/{id}/leave {as}       leave; when the last real person has left, the call ends (after a short
                                        grace, so reloading the page does not end it)
  POST /api/calls/{id}/say {as, text}   a simulated person says a line: the voice server speaks it in their own
                                        voice, streamed in real time on their lane (to Max and to the call pages)
  WS   /api/calls/{id}/live?as=         the call page: its mic in (binary, raw PCM16 16 kHz, 20 ms frames), out:
                                        JSON (below) + voices to play (binary, the same 16-byte header + PCM16)

To the page (JSON): state (everything, first) · person {index, id, name, here} · max {state: connecting | in |
absent, reason} · recording {on} · face {state, move} · heard {line} · say {id, text, ms, utc} (12b: the line Max
starts saying; his voice follows as frames on lane 0) · clear {id} (12b: stop Max's voice now, someone talked over
him) · replaced (another tab of the same person took over the mic; then closed) · ended. The state has the last
lines Max said too: said [{id, text, ms, utc, cut}] (cut = he was talked over), and Max's last face (13a: "asleep" =
paused, so a reloaded page still shows it; forgotten when Max leaves the call).

Max's socket: ws://<Max>/calls/media with the header X-Max-Call-Key (CALL_SOCKET_KEY). If Max is not running or
refuses, the call goes on without him (the page says "Max is not in this call"). Everything runs on the server's
one event loop: the shared SQLite connection is only used inside request handlers, never by another thread.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import struct
import uuid
import wave
from datetime import datetime, timedelta
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from teams_sim.cloud import bot_connector, clock, store

log = logging.getLogger("teams_sim.calls")

HEADER = struct.Struct("<BBHIQ")      # version, kind (1 = audio), speaker, seq, ms since the call started
VERSION, AUDIO = 1, 1
RATE = 16_000
FRAME_BYTES = 640                     # 20 ms of 16 kHz PCM16
FRAME_S = 0.02
MAX_SAID = 1000                       # characters of a spoken line shown on the page (Max keeps his lines short)
MAX_MIC_MESSAGE = FRAME_BYTES * 10    # a page sends 20 ms frames; anything much bigger is not a mic
RESYNC_MS = 200                       # a lane quiet for longer than this starts again at the call clock
MAX_VOICE = "af_heart"
VOICES = {"prince": "bm_george", "rachitaa": "bf_emma", "praga": "am_fenrir", "karthi": "am_michael"}
OTHER_VOICES = ["af_sky", "am_puck", "bf_isabella", "bm_fable", "af_bella", "am_eric", "bf_lily", "bm_lewis"]


def frame(speaker: int, seq: int, ms: int, pcm: bytes) -> bytes:
    return HEADER.pack(VERSION, AUDIO, speaker, seq & 0xFFFFFFFF, ms) + pcm


def parse_frame(data: bytes) -> tuple[int, int, int, bytes]:
    """(speaker, seq, ms, pcm) of one audio frame."""
    _, _, speaker, seq, ms = HEADER.unpack_from(data)
    return speaker, seq, ms, data[HEADER.size:]


def voice_of(pid: str) -> str:
    """Each person their own fixed Kokoro voice (never Max's)."""
    if pid in VOICES:
        return VOICES[pid]
    return OTHER_VOICES[sum(map(ord, pid)) % len(OTHER_VOICES)]


def pcm_of_wav(data: bytes) -> bytes:
    """The PCM16 of a 16 kHz mono WAV (the voice server's answer); ValueError for anything else."""
    with wave.open(io.BytesIO(data)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
            raise ValueError("not 16 kHz mono PCM16")
        return w.readframes(w.getnframes())


def utc_now() -> str:
    return clock.now().isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Join(BaseModel):
    event_id: str
    as_: str = Field(alias="as")


class Leave(BaseModel):
    as_: str = Field(alias="as")


class Say(BaseModel):
    as_: str = Field(alias="as")
    text: str = Field(min_length=1, max_length=1000)


class Tab:
    """One open call page (one person). Sends never overlap; a page that stops taking them in time is closed."""

    def __init__(self, pid: str, ws: WebSocket, send_timeout: float = 2):   # mechanics: a stuck page, not a limit
        self.pid, self.ws, self.send_timeout = pid, ws, send_timeout
        self.lock = asyncio.Lock()
        self.closed = False

    async def send(self, data: dict | bytes) -> bool:
        if self.closed:
            return False
        async with self.lock:
            try:
                coro = self.ws.send_bytes(data) if isinstance(data, bytes) else self.ws.send_json(data)
                await asyncio.wait_for(coro, timeout=self.send_timeout)
                return True
            except Exception:
                await self.close(1011)
                return False

    async def close(self, code: int = 1000) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            await asyncio.wait_for(self.ws.close(code=code), timeout=1)
        except Exception:
            pass


class Person:
    def __init__(self, pid: str, index: int, name: str):
        self.pid, self.index, self.name = pid, index, name
        self.here = False
        self.real = False          # joined through Join (a call page), not only made to speak


class Call:
    def __init__(self, calls: Calls, ev: dict):
        self.calls = calls
        self.id = str(uuid.uuid4())
        self.event_id, self.subject = ev["id"], ev["subject"]
        self.chat_id = f"19:{ev['chat_id']}@thread.v2"     # as Graph and Max know it
        self.join_url = ev["join_url"]
        self.started_utc = utc_now()
        self.t0 = asyncio.get_running_loop().time()
        self.people: dict[str, Person] = {}
        self.tabs: dict[str, Tab] = {}
        self.next_ms: dict[int, int] = {}                     # per lane: where its audio clock is
        self.seq: dict[int, int] = {}
        self.voice_locks: dict[str, asyncio.Lock] = {}
        self.max_ws = None
        self.max_ready = False                                # hello (and the people so far) sent
        self.max_lock = asyncio.Lock()
        self.max_state, self.max_reason = "connecting", None
        self.recording = False
        self.face: dict | None = None
        self.heard: list[dict] = []
        self.said: list[dict] = []                            # lines Max said (12b), for the developer view
        self.ended = False
        self.end_timer: asyncio.Task | None = None

    # ------------------------------------------------------------ people
    def person(self, pid: str, name: str) -> Person:
        if pid not in self.people:                             # a stable lane for the whole call (Max is 0)
            self.people[pid] = Person(pid, len(self.people) + 1, name)
        return self.people[pid]

    def person_json(self, p: Person) -> dict:
        return {"type": "person", "index": p.index, "id": p.pid, "name": p.name, "here": p.here}

    def participant(self, p: Person) -> str:
        return json.dumps({"type": "participant", "index": p.index, "user_id": bot_connector.guid("user", p.pid),
                           "name": p.name, "joined": p.here})

    async def arrive(self, pid: str, name: str, real: bool) -> Person:
        p = self.person(pid, name)
        if real:
            p.real = True
            if self.end_timer:
                self.end_timer.cancel()
                self.end_timer = None
        if not p.here:
            p.here = True
            await self.to_max(self.participant(p))
            await self.to_tabs(self.person_json(p))
        return p

    async def depart(self, pid: str) -> None:
        p = self.people.get(pid)
        if p is None or not p.here or self.ended:
            return
        p.here, p.real = False, False
        await self.to_max(self.participant(p))
        await self.to_tabs(self.person_json(p))
        if not any(x.here and x.real for x in self.people.values()):
            if self.end_timer:
                self.end_timer.cancel()
            self.end_timer = self.calls.spawn(self.end_later())

    async def end_later(self) -> None:
        grace = self.calls.end_grace_s
        await asyncio.sleep(grace if grace is not None else self.calls.settings().end_after_last_leaves_s)
        if not any(x.here and x.real for x in self.people.values()):
            self.end_timer = None
            await self.end()

    # ------------------------------------------------------------ the page
    def snapshot(self, pid: str) -> dict:
        me = self.people.get(pid)
        return {"type": "state", "call_id": self.id, "event_id": self.event_id, "subject": self.subject,
                "started_utc": self.started_utc, "me_index": me.index if me else None,
                "people": [self.person_json(p) for p in self.people.values()],
                "max": {"state": self.max_state, "reason": self.max_reason}, "recording": self.recording,
                "face": self.face, "heard": self.heard[-100:], "said": self.said[-100:]}

    async def to_tabs(self, data: dict | bytes) -> None:
        tabs = list(self.tabs.values())
        if tabs:
            await asyncio.gather(*(t.send(data) for t in tabs))

    async def add_tab(self, tab: Tab) -> None:
        old = self.tabs.get(tab.pid)
        self.tabs[tab.pid] = tab
        if old is not None:                                    # one live mic per person: the newest page wins
            await old.send({"type": "replaced"})
            await old.close(4409)
        await tab.send(self.snapshot(tab.pid))

    async def tab_gone(self, tab: Tab) -> None:
        if self.tabs.get(tab.pid) is tab:
            del self.tabs[tab.pid]
            await self.depart(tab.pid)

    def call_ms(self) -> int:
        """ms since the call started, on the call's audio clock."""
        return int((asyncio.get_running_loop().time() - self.t0) * 1000)

    def stamp(self, lane: int, nbytes: int) -> int:
        """ms on the call's audio clock for the next piece of this lane: continuous while the lane keeps sending,
        back at the call clock after a gap."""
        now = self.call_ms()
        expected = self.next_ms.get(lane)
        ms = now if expected is None or now - expected > RESYNC_MS else expected
        self.next_ms[lane] = ms + nbytes // 32
        return ms

    async def audio_in(self, lane: int, pcm: bytes) -> bytes:
        """One piece of someone's voice -> a frame (their lane, seq, ms) -> Max. Returns the frame."""
        seq = self.seq.get(lane, 0)
        self.seq[lane] = seq + 1
        data = frame(lane, seq, self.stamp(lane, len(pcm)), pcm)
        await self.to_max(data)
        return data

    async def mic(self, pid: str, data: bytes) -> None:
        p = self.people.get(pid)
        if p is None or not p.here or len(data) % 2 or len(data) > MAX_MIC_MESSAGE or self.ended:
            return
        for i in range(0, len(data), FRAME_BYTES):
            await self.audio_in(p.index, data[i:i + FRAME_BYTES])

    async def stream(self, p: Person, pcm: bytes) -> None:
        """A simulated person's line, paced at real time on the server (20 ms a frame), to Max and the pages."""
        lock = self.voice_locks.setdefault(p.pid, asyncio.Lock())
        async with lock:                                       # one line after another for the same person
            loop = asyncio.get_running_loop()
            start = loop.time()
            for i, off in enumerate(range(0, len(pcm), FRAME_BYTES)):
                if self.ended or not p.here:
                    return
                await self.to_tabs(await self.audio_in(p.index, pcm[off:off + FRAME_BYTES]))
                delay = start + (i + 1) * FRAME_S - loop.time()
                if delay > 0:
                    await asyncio.sleep(delay)

    # ------------------------------------------------------------ Max
    async def to_max(self, data: str | bytes) -> bool:
        if not self.max_ready or self.max_ws is None:
            return False
        async with self.max_lock:
            ws = self.max_ws
            if ws is None:
                return False
            try:
                await asyncio.wait_for(ws.send(data), timeout=5)    # mechanics: a stuck socket = Max gone
                return True
            except Exception:
                log.warning("call %s: sending to Max failed; Max is out of the call", self.id)
                await self.drop_max("Max stopped answering")
                return False

    async def set_max(self, state: str, reason: str | None = None) -> None:
        if (self.max_state, self.max_reason) == (state, reason):
            return
        self.max_state, self.max_reason = state, reason
        await self.to_tabs({"type": "max", "state": state, "reason": reason})

    async def drop_max(self, reason: str) -> None:
        ws, self.max_ws, self.max_ready = self.max_ws, None, False
        if ws is not None:
            try:
                await asyncio.wait_for(ws.close(), timeout=2)
            except Exception:
                pass
        if not self.ended:
            self.recording = False
            self.face = None                                   # a paused (asleep) Max who left is not paused here
            await self.set_max("absent", reason)

    async def run_max(self) -> None:
        """Ask Max into the call (like Teams calling the bot) and pass on what he sends."""
        url, key = self.calls.max_url, self.calls.call_key
        if not url or not key:
            await self.set_max("absent", "Max is not connected" if not url else "no call key (CALL_SOCKET_KEY)")
            return
        from websockets.asyncio.client import connect

        try:
            ws = await asyncio.wait_for(connect(url, additional_headers={"X-Max-Call-Key": key}, proxy=None,
                                                compression=None, open_timeout=5), timeout=8)   # mechanics: Max is on this PC
        except Exception as e:
            refused = type(e).__name__ == "InvalidStatus"         # Max answered, but would not take the call
            log.info("call %s: Max %s (%s)", self.id, "refused" if refused else "is not reachable", type(e).__name__)
            await self.set_max("absent", "Max refused to join" if refused else "Max is not reachable")
            return
        if self.ended:
            await ws.close()
            return
        self.max_ws = ws
        if not await self.greet(ws):
            return
        try:
            async for msg in ws:
                if isinstance(msg, bytes):
                    await self.from_max_audio(msg)
                else:
                    try:
                        m = json.loads(msg)
                    except ValueError:
                        continue
                    if isinstance(m, dict):
                        await self.from_max(m)
        except Exception as e:
            if type(e).__name__ not in ("ConnectionClosed", "ConnectionClosedOK", "ConnectionClosedError"):
                log.warning("call %s: Max's socket failed: %s", self.id, type(e).__name__)
        if self.max_ws is ws:
            await self.drop_max("Max left the call" if self.max_state == "in" else "Max did not join")

    async def greet(self, ws) -> bool:
        """hello, then everyone here. People who join or leave meanwhile are sent too (their own messages are held
        back until Max is ready), so Max ends up knowing exactly who is here. Any failure: Max is not in the call."""
        async with self.max_lock:
            try:
                await ws.send(json.dumps({"type": "hello", "call_id": self.id, "chat_id": self.chat_id,
                                          "join_url": self.join_url, "started_utc": self.started_utc}))
                told: dict[str, bool] = {}                     # person -> what Max was told (here or not)
                while True:
                    todo = [p for p in list(self.people.values()) if told.get(p.pid, False) != p.here]
                    if not todo:
                        break
                    for p in todo:
                        told[p.pid] = p.here
                        await ws.send(self.participant(p))
                self.max_ready = True                          # no await since the last check: nobody is missed
                return True
            except Exception as e:
                log.warning("call %s: greeting Max failed (%s); Max is not in the call", self.id, type(e).__name__)
                await self.drop_max("Max could not join (greeting failed)")
                return False

    async def from_max(self, m: dict) -> None:
        kind = m.get("type")
        if kind == "join":
            await self.set_max("in")
        elif kind == "recording":
            on = bool(m.get("on"))
            self.recording = on
            await self.to_max(json.dumps({"type": "recording_status", "on": on}))   # Teams shows it, then says so
            await self.to_tabs({"type": "recording", "on": on})
        elif kind == "face":
            self.face = {"state": m.get("state"), "move": m.get("move")}
            await self.to_tabs({"type": "face", "state": m.get("state"), "move": m.get("move")})
        elif kind == "heard" and isinstance(m.get("line"), dict):
            self.heard.append(m["line"])
            del self.heard[:-self.calls.lines_kept()]
            await self.to_tabs({"type": "heard", "line": m["line"]})
        elif kind == "say" and isinstance(m.get("text"), str) and m["text"].strip():
            line = {"id": m.get("id"), "text": m["text"].strip()[:MAX_SAID], "ms": self.call_ms(), "utc": utc_now(),
                    "cut": False}
            self.said.append(line)
            del self.said[:-self.calls.lines_kept()]
            await self.to_tabs({"type": "say", **{k: line[k] for k in ("id", "text", "ms", "utc")}})
        elif kind == "clear":                                  # barge-in: the pages drop Max's queued voice
            for line in self.said:
                if line["id"] == m.get("id") and m.get("id") is not None:
                    line["cut"] = True
            await self.to_tabs({"type": "clear", "id": m.get("id")})
        elif kind == "leave":
            await self.drop_max(str(m.get("reason") or "Max left the call"))
        # ping: nothing to do

    async def from_max_audio(self, data: bytes) -> None:
        """Max's own voice (12b): played on the pages (lane 0); never sent back to Max."""
        if len(data) > HEADER.size and data[0] == VERSION and data[1] == AUDIO:
            await self.to_tabs(data)

    # ------------------------------------------------------------ the end
    async def end(self) -> None:
        if self.ended:
            return
        self.ended = True
        self.calls.forget(self)
        if self.end_timer:
            self.end_timer.cancel()
        if self.max_ready and self.max_ws is not None:
            await self.to_max(json.dumps({"type": "ended"}))
        ws, self.max_ws, self.max_ready = self.max_ws, None, False
        if ws is not None:
            try:
                await asyncio.wait_for(ws.close(), timeout=2)
            except Exception:
                pass
        tabs = list(self.tabs.values())
        self.tabs.clear()
        for t in tabs:
            await t.send({"type": "ended"})
            await t.close()


class Calls:
    """Every running call of the simulator: one per meeting."""

    def __init__(self, conn, *, max_base: str | None, call_key: str, voice_url: str,
                 end_grace_s: float | None = None):
        self.conn = conn
        self.max_url = ("ws" + max_base[4:] if max_base.startswith("http") else max_base) + "/calls/media" \
            if max_base else None
        self.call_key, self.voice_url = call_key, voice_url.rstrip("/")
        self.end_grace_s = end_grace_s          # None: [calls] end_after_last_leaves_s (tests set 0)
        self.by_id: dict[str, Call] = {}
        self.by_event: dict[str, Call] = {}
        self.tasks: set[asyncio.Task] = set()

    def spawn(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    def forget(self, call: Call) -> None:
        self.by_id.pop(call.id, None)
        if self.by_event.get(call.event_id) is call:
            del self.by_event[call.event_id]

    async def end_all(self) -> None:
        for call in list(self.by_id.values()):
            await call.end()
        for task in list(self.tasks):                          # voices still streaming, timers, Max's readers
            task.cancel()

    @staticmethod
    def settings():
        return clock._settings().calls

    def lines_kept(self) -> int:
        return self.settings().transcript_lines_kept

    # ------------------------------------------------------------ checks
    def need_person(self, pid: str) -> dict:
        try:
            p = store.person(self.conn, pid)
        except store.NotFound:
            raise HTTPException(404, f"no person {pid!r}")
        if p["is_bot"] or not p["playable"]:
            raise HTTPException(403, f"{p['name']} can't be played")
        return p

    def meeting(self, eid: str) -> dict:
        """A meeting by a calendar copy id (what the Calendar screen has) or by its own id."""
        try:
            return store.event_copy(self.conn, eid, include_deleted=True)[0]
        except store.NotFound:
            pass
        try:
            return store.event(self.conn, eid)
        except store.NotFound:
            raise HTTPException(404, f"no meeting {eid!r}")

    def need_invited(self, ev: dict, pid: str) -> dict:
        p = self.need_person(pid)
        if not any(x["person"] == pid for x in ev["people"]):
            raise HTTPException(403, f"{p['name']} is not invited to this meeting")
        return p

    def why_not(self, ev: dict) -> tuple[int, str] | None:
        """Why this meeting's call can't be joined now (status, reason), or None."""
        if not ev["online"] or not ev["chat_id"]:
            return 400, "This is not a Teams meeting."
        if ev["cancelled"]:
            return 409, "This meeting was cancelled."
        now = clock.now()
        start, end = (datetime.fromisoformat(ev[k].replace("Z", "+00:00")) for k in ("start_at", "end_at"))
        if now >= end:
            return 409, "This meeting has ended."
        early = self.settings().join_early_min
        if now < start - timedelta(minutes=early):
            return 409, f"You can join {early:g} minutes before the meeting starts."
        return None

    def invited_people(self, ev: dict) -> list[dict]:
        out = []
        for x in ev["people"]:
            if x["person"]:
                out.append({"id": x["person"], "name": x["name"], "voice": voice_of(x["person"])})
        return out

    # ------------------------------------------------------------ actions
    async def join(self, eid: str, pid: str) -> Call:
        ev = self.meeting(eid)
        p = self.need_invited(ev, pid)
        call = self.by_event.get(ev["id"])
        if call is None:
            problem = self.why_not(ev)
            if problem:
                raise HTTPException(*problem)
            call = Call(self, ev)
            self.by_id[call.id], self.by_event[ev["id"]] = call, call
            await call.arrive(pid, p["name"], real=True)
            self.spawn(call.run_max())
        else:
            await call.arrive(pid, p["name"], real=True)       # a second join (double click, a reload): the same call
        return call

    async def synth(self, text: str, voice: str) -> bytes:
        """The voice server speaks one line: PCM16 16 kHz. 503 with a clear message when it is off."""
        try:
            async with httpx.AsyncClient(timeout=60, trust_env=False) as client:   # mechanics: a long line on a slow PC
                r = await client.post(f"{self.voice_url}/speak", json={"text": text, "voice": voice})
        except httpx.HTTPError:
            raise HTTPException(503, "The voice server is not running (python run.py start starts it).")
        if r.status_code == 503:
            raise HTTPException(503, "The voice server has no model files (python run.py models).")
        if r.status_code != 200:
            raise HTTPException(502, f"The voice server could not say this ({r.status_code}).")
        try:
            return pcm_of_wav(r.content)
        except (ValueError, EOFError, wave.Error):
            raise HTTPException(502, "The voice server sent audio in the wrong format.")

    def need_call(self, call_id: str) -> Call:
        call = self.by_id.get(call_id)
        if call is None:
            raise HTTPException(404, "no such call (it may have ended)")
        return call

    # ------------------------------------------------------------ routes
    def router(self) -> APIRouter:
        r = APIRouter()

        @r.get("/api/calls/voice")
        async def voice_health():
            try:
                async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
                    got = (await client.get(f"{self.voice_url}/health")).json()
                return {"ok": bool(got.get("ok")), "model": bool(got.get("model"))}
            except (httpx.HTTPError, ValueError, AttributeError):
                return {"ok": False, "model": False}

        @r.get("/api/calls/meeting/{eid}")
        async def lobby(eid: str, as_: str = Query(alias="as")):
            ev = self.meeting(eid)
            self.need_invited(ev, as_)
            call = self.by_event.get(ev["id"])
            problem = None if call else self.why_not(ev)
            s = self.settings()
            return {"event_id": ev["id"], "subject": ev["subject"], "start": ev["start_at"], "end": ev["end_at"],
                    "chat_id": ev["chat_id"],                  # the meeting chat (the call page's Chat pane)
                    "people": self.invited_people(ev), "call_id": call.id if call else None,
                    "can_join": problem is None, "why": problem[1] if problem else None,
                    "mute_mic_while_playing": s.mute_mic_while_playing, "mute_after_ms": s.mute_after_ms,
                    "max_voice": MAX_VOICE}

        @r.post("/api/calls/join")
        async def join(body: Join):
            call = await self.join(body.event_id, body.as_)
            return {"call_id": call.id, "event_id": call.event_id, "subject": call.subject,
                    "started_utc": call.started_utc, "max": call.max_state}

        @r.post("/api/calls/{call_id}/leave")
        async def leave(call_id: str, body: Leave):
            call = self.need_call(call_id)
            self.need_person(body.as_)
            tab = call.tabs.pop(body.as_, None)
            if tab is not None:
                await tab.close()
            await call.depart(body.as_)
            return {"ok": True}

        @r.post("/api/calls/{call_id}/say")
        async def say(call_id: str, body: Say):
            call = self.need_call(call_id)
            ev = self.meeting(call.event_id)
            p = self.need_invited(ev, body.as_)
            text = body.text.strip()
            if not text:
                raise HTTPException(400, "say something")
            pcm = await self.synth(text, voice_of(body.as_))
            if call.ended:
                raise HTTPException(404, "the call has ended")
            person = await call.arrive(body.as_, p["name"], real=False)
            self.spawn(call.stream(person, pcm))
            return {"ok": True, "index": person.index, "ms": len(pcm) // 32}

        @r.websocket("/api/calls/{call_id}/live")
        async def live(ws: WebSocket, call_id: str, as_: str = Query(alias="as")):
            origin = ws.headers.get("origin")
            if origin and urlparse(origin).netloc.lower() != ws.headers.get("host", "").lower():
                await ws.close(code=4403)                      # another site's page: never
                return
            call = self.by_id.get(call_id)
            if call is None:
                await ws.close(code=4404)
                return
            p = call.people.get(as_)
            if p is None or not p.here or not p.real:          # join first (POST /api/calls/join)
                await ws.close(code=4403)
                return
            await ws.accept()
            tab = Tab(as_, ws)
            await call.add_tab(tab)
            try:
                while True:
                    msg = await ws.receive()
                    if msg["type"] == "websocket.disconnect":
                        break
                    data = msg.get("bytes")
                    if data is not None and call.tabs.get(as_) is tab:
                        await call.mic(as_, data)
            except (WebSocketDisconnect, RuntimeError):
                pass
            finally:
                tab.closed = True
                await call.tab_gone(tab)

        return r
