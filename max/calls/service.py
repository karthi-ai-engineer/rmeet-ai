"""
Max in a Teams call (Step 12a: Max hears; 12b: Max answers and speaks). One Calls service for the whole app; one call
at a time per meeting.

  calls = Calls(hear_llm, check_llm, meetings, chat_out, clock, limits, ask=..., voice=...)
  await calls.handle(websocket)          the socket route /calls/media (max/app.py)
  ask: async (Incoming, VoiceRun) -> spoken line | None   (answers.answer_by_voice for the meeting chat; None = 12a)
  voice: max.llm.Voice (None = chat answers only)

What happens in a call:
  hello -> the meeting is looked up (its chat, else its join link) -> Max sends join, recording on, his face
  (listening, wave hello) and posts ONE notice in the meeting chat.
  Audio frames -> one hearing lane per speaker (only after the door says recording is on; Max's own voice, speaker
  0, never) -> each finished sentence is heard (LLM.hear) -> at once "was Max called?" (called.py; a line for Max
  pops his face up: "heard", perk, then back to listening; 12b answers it) -> one transcript by start time -> each
  line goes to the call page as "heard", in start order.
  ended / the socket drops -> the last sentences are still heard, the face waves bye, everything is let go.
Audio is never written anywhere.

Step 12b, a line for Max (with ask): face "heard" then "thinking"; the agent answers in its own task (the transcript
never waits): the full answer goes to the meeting chat, then the spoken line -> the voice server -> "say" + Max's
frames on speaker 0 (20 ms each, paced in real time, `ms` on the door's clock), face "speaking", then "listening".
One question at a time per call; a line that waited longer than [calls] voice_wait_s gets the chat answer only. A
person talking for barge_in_ms while Max speaks stops him at once ("clear"). The follow-up window counts from when
he finished speaking. A guest (guest:<n>) never asks. Anything failing: face "listening", nothing said.

Step 13a:
- The notice is a card (max/teams/call_cards.py, kind call_notice) with Pause; while paused it shows who paused and
  Resume. Anyone in the meeting may Pause (a click, or saying "Max, pause." as the whole sentence: called.said_pause,
  in code, before any AI); only company people in the meeting may Resume. Paused = nothing heard at all: frames are
  dropped, every sentence still being heard or waiting for its turn is thrown away (the pause counter), Max stops
  talking, a running answer still goes to the chat but is not spoken, his face sleeps. A rejoin of the same meeting
  the same day (after a restart) starts paused if the last call ended paused.
- "One moment.": rendered once when Max joins; an answer slower than [calls] one_moment_s gets it once (not for a
  queued question, never while paused). It never opens the follow-up window; talking over it stops only it.
- The transcript is kept: each released line goes to max/store/calls.py (deleted after [calls] transcript_days by
  the nightly cleanup, max/memory/forget.py), with who was invited / present and the pause spans.

Step 13b (in code, no AI; each heard sentence is checked in this order: pause, note, "what did I miss", then "was Max
called?"; a note or catch-up line never reaches the agent):
- "Max, note that <decision>" (called.said_note): once the line is released (it needs its number), a note card in the
  meeting chat that only the speaker can confirm (max/calls/notes.py; ids use the calls ROW id), then Max says
  "Noted. It's in the chat to confirm." Refusals are said the same way (a guest, not in the meeting chat, the chat
  turned off, no text, the same note again within [calls] note_repeat_s, more than notes_per_call).
- "Max, what did I miss?" said aloud: Max only says to type it in the chat (the summary is private, typed only).
- These short lines wait for an answer being given (call.asking), are never said while paused or after waiting longer
  than voice_wait_s, never open the follow-up window, and talking over them stops only them (like "One moment.").

Step 14, the summary after the meeting (docs/plans/step-14.md §8):
- A call row that ends joins the meeting's waiting summary part of that team day (max/store/summaries.py), due
  [calls] summary_wait_s later; a rejoin before then stops the count-down (one summary for both calls); a rejoin
  after the summary was made gets part 2 (only the new lines). Nothing when [calls] summary is off.
- keep_summarising() (started by max/app.py) claims due parts every few seconds and makes each in a service-level task
  (never cancelled when a call ends): too short / nothing heard / paused all along -> a short card (Make one anyway);
  else ONE AI call (max/calls/summary.py) -> the owners' task cards (tasks_out, wired by max/app.py) -> the summary
  card (max/calls/summary_card.py) in the meeting chat. A failed AI call is tried again after summary_retry_s
  (summary_retries times), then a short card with Try again.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import timedelta

from zoneinfo import ZoneInfo

from max.agent.intake import Incoming, VoiceRun
from max.clock import iso, parse
from max.llm.client import CALLS_SOURCE
from max.store import calls as cstore
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import meetings as ms
from max.store import summaries
from max.teams import call_cards

from . import called, notes
from .lane import BYTES_PER_MS, Clip, Lane
from .socket import REFUSED, Outbox, SpeakerQueue, frame_bytes, parse_frame, refused
from .transcript import Line, Transcript
from .vad import Detector, load_detector

log = logging.getLogger("max.calls")

FILLER = "One moment."      # said when an answer is slow ([calls] one_moment_s)
NOT_IN_MEETING = "Only people in this meeting can do that."
NOT_COMPANY = "Only people from the company in this meeting can resume me."
CANT_CHECK = "I can't check that right now, try again."
# Internal mechanics, not settings (nobody tunes them; they don't change what Max hears or costs):
HELLO_WAIT_S = 10          # the door must say hello this soon after connecting (protocol timing)
IDLE_CHECK_S = 0.25        # how often a lane whose audio stopped mid-sentence is checked (only how fast its
                           # quiet_end_s is noticed; quiet_end_s itself is the setting)
HEARD_FACE_S = 1.5         # the "heard you" face, then back to listening (when there is no answer to give)
FRAME_S = 0.02             # Max's voice goes out in 20 ms frames (the audio format), paced in real time
FRAME_BYTES = 640          # 20 ms of PCM16 mono 16 kHz
SUMMARY_EVERY_S = 5        # Step 14: how often due summaries are looked for (only how soon after summary_wait_s)


@dataclass
class Call:
    call_id: str
    meeting_key: str
    chat_id: str
    out: Outbox
    transcript: Transcript
    people: dict[int, dict] = field(default_factory=dict)      # speaker index -> {user_id, name, in_call}
    recording: bool = False                                     # the door said Teams shows "recording"
    queues: dict[int, SpeakerQueue] = field(default_factory=dict)
    lanes: dict[int, Lane] = field(default_factory=dict)
    # the audio clock per speaker: how far each lane has processed (ms) and when (real time) its last frame was
    # processed; a speaker who joins starts at the door's clock then (no earlier audio of theirs can come)
    heard_to: dict[int, int] = field(default_factory=dict)
    seen_at: dict[int, float] = field(default_factory=dict)
    door_ms: int = 0                                            # the latest audio ms the door sent
    readers: list[asyncio.Task] = field(default_factory=list)  # one per speaker: frames into the lane
    workers: list[asyncio.Task] = field(default_factory=list)  # the idle check
    tasks: set[asyncio.Task] = field(default_factory=set)      # hearing one sentence, the chat notice
    spoke_end_ms: int | None = None                             # when Max last finished speaking (door's clock)
    face_task: asyncio.Task | None = None
    early_frames: int = 0                                       # frames dropped before recording was on
    door_seen_at: float | None = None                           # real time when the door's latest frame came
    asking: asyncio.Lock = field(default_factory=asyncio.Lock)  # 12b: one question at a time per call
    answers: set[asyncio.Task] = field(default_factory=set)    # 12b: answering (not waited for at the end)
    said: int = 0                                               # 12b: spoken lines so far (the "say" id)
    speaking: int | None = None                                 # 12b: the id of the line Max is saying now
    voiced_at_start: dict[int, int] = field(default_factory=dict)   # 12b: each lane's voiced ms when Max began
    over: bool = False                                          # the call is finishing: nothing more is said
    # Step 13a
    row_id: str = ""                                            # the stored call (max/store/calls.py)
    invited: set[str] = field(default_factory=set)             # AAD ids invited (copied from the meeting at start)
    present: dict[str, dict] = field(default_factory=dict)     # user_id -> {name, joined_utc, left_utc}
    paused: bool = False                                        # nothing is heard until Resume
    pause_n: int = 0                                            # the pause counter: +1 at every pause
    spans: list[list] = field(default_factory=list)            # [from_ms, to_ms or None] per pause (door's clock)
    notice_card: str | None = None                              # the notice card (cards row id)
    filler_pcm: bytes | None = None                             # "One moment." rendered when Max joined
    filler: int | None = None                                   # the "say" id of "One moment." while it plays
    filler_voiced: dict[int, int] = field(default_factory=dict)    # each lane's voiced ms when the filler began
    carried: dict | None = None                                 # a rejoin that starts paused: who paused, when
    # Step 13b
    subject: str = ""                                           # the meeting's subject (on decisions from the call)
    commands: dict = field(default_factory=dict)                # line key -> ("note", text) | ("catch_up", "")
    notes_made: int = 0                                         # note cards made in this call ([calls] notes_per_call)
    recent_notes: dict[str, int] = field(default_factory=dict)  # a note's words -> its start ms (note_repeat_s)
    asides: set[asyncio.Task] = field(default_factory=set)      # note cards being made, short lines to say
    # Step 14
    organizer: str = ""                                         # the meeting's organizer (AAD id; "" = unknown)
    organizer_name: str = ""
    team_day: str = ""                                          # the call's start day in the team's zone (ISO date)

    def who(self, speaker: int) -> tuple[str, str]:
        p = self.people.get(speaker) or {}
        return str(p.get("user_id") or ""), str(p.get("name") or f"Speaker {speaker}")


class Calls:
    def __init__(self, hear_llm, check_llm, meetings, chat_out, clock, limits, *, key: str | None = None,
                 detector: Detector | None = None, ask=None, voice=None, card_out=None, is_guest=None):
        """hear_llm: LLM.for_hearing(...) (None = hears nothing). check_llm: chat Max's LLM (used under source
        "calls"; None = never called). meetings: Max's database connection. chat_out: async (chat_id, text) that
        posts in a chat. clock: max.clock.Clock. limits: LimitsStore. key: the socket key (default CALL_SOCKET_KEY).
        detector: the voice detector (default: Silero from voice/models; missing = hears nothing).
        ask: async (Incoming, VoiceRun) -> the line to say or None (Step 12b; None = 12a: Max only hears).
        voice: max.llm.Voice for speaking (None = chat answers only).
        card_out: (chat_id) -> an Out with post(activity) -> message id and update(message_id, activity), for the
        notice card with Pause / Resume (Step 13a; None = the notice is plain text and there is no button).
        is_guest: async (chat_id, user_id) -> bool, from Teams: is this person a guest in the meeting chat? (Resume
        is for company people only; raising = Teams can't say: Resume is refused for now.) None = ids only."""
        self.hear_llm = hear_llm
        self.check_llm = check_llm.for_source(CALLS_SOURCE) if check_llm is not None else None
        self.meetings, self.chat_out, self.clock, self.limits = meetings, chat_out, clock, limits
        self.key = key if key is not None else os.environ.get("CALL_SOCKET_KEY", "")
        self.detector = detector if detector is not None else load_detector()
        self.running: dict[str, Call] = {}                     # meeting -> its call
        self.heard_face_s = HEARD_FACE_S
        self.now = time.monotonic                              # real time: a speaker went silent, the door's clock
        self.ask, self.voice, self.card_out, self.is_guest = ask, voice, card_out, is_guest
        self.pace_s = FRAME_S                                  # tests: 0 (Max's frames without real waiting)
        self.short_pcm: dict[str, bytes] = {}                  # "Noted." and the like, rendered once
        # Step 14: tasks_out = async (chat_id=, subject=, day=, organizer=, organizer_name=, service_url=, steps=,
        # summary_id=) -> (plan_id, sent): the owners' task cards (PlanCards.tasks_from_call; None = no tasks)
        self.tasks_out = None
        self.summarising: set[asyncio.Task] = set()            # summaries being made (not tied to any call)
        self.summary_every_s = SUMMARY_EVERY_S

    def settings(self):
        return self.limits.get().calls

    # ---------------------------------------------------------------- the socket

    async def handle(self, websocket) -> None:
        reason = refused(websocket, self.key)
        await websocket.accept()
        if reason:
            log.warning("call socket refused: %s", reason)
            await _close(websocket, REFUSED)
            return
        try:
            first = await asyncio.wait_for(websocket.receive(), HELLO_WAIT_S)
            hello = json.loads(first.get("text") or "")
        except (asyncio.TimeoutError, TimeoutError, ValueError, TypeError, RuntimeError):
            hello = None
        if not isinstance(hello, dict) or hello.get("type") != "hello":
            log.warning("call socket: the first message was not hello")
            await _close(websocket, 4400)
            return
        chat_id, join_url = str(hello.get("chat_id") or ""), str(hello.get("join_url") or "")
        meeting = ms.for_call(self.meetings, chat_id, join_url, now=iso(self.clock.now()))
        if meeting is None:
            log.warning("call %s refused: not a meeting Max knows", hello.get("call_id"))
            await _leave(websocket, "unknown meeting", 4404)
            return
        key = meeting.get("ical_uid") or meeting["key"]
        if key in self.running:
            log.warning("call %s refused: Max is already in this meeting's call", hello.get("call_id"))
            await _leave(websocket, "already in this call", 4409)
            return
        try:
            started = parse(str(hello.get("started_utc")))
        except (ValueError, TypeError):
            started = self.clock.now()
        call = Call(str(hello.get("call_id") or "") or f"call-{uuid.uuid4().hex[:12]}", key,   # (unique run ids)
                    meeting.get("chat_id") or chat_id, Outbox(websocket),
                    Transcript(started, self.settings().transcript_lines_kept))
        call.transcript.caught_up = lambda start_ms: self._caught_up(call, start_ms)
        call.invited = {p["aad"] for p in meeting.get("people") or [] if p.get("aad")}
        call.organizer, call.organizer_name = _organizer(meeting)
        self._open_row(call, meeting, started)
        self.running[key] = call
        try:
            await self._run(websocket, call)
        finally:
            if self.running.get(key) is call:       # (normally already let go when the call started finishing)
                del self.running[key]

    async def _run(self, websocket, call: Call) -> None:
        log.info("call %s: Max joined (meeting %s)", call.call_id, call.meeting_key)
        call.out.start()
        call.out.send({"type": "join"})
        call.out.send({"type": "recording", "on": True})
        self._face(call, "listening", "hello", force=True)
        if call.paused:                              # a rejoin after a restart while paused: still paused
            self._face(call, "asleep", None, force=True)
        if self.detector is None or self.hear_llm is None:
            log.warning("call %s: no voice detector or hearing model: Max joins but will hear nothing", call.call_id)
        self._new_notice(call)
        self._task(call, self._notice(call))
        call.workers.append(asyncio.create_task(self._idle_check(call)))
        if self.voice is not None and self.settings().one_moment_s > 0:
            call.workers.append(asyncio.create_task(self._render_filler(call)))
        try:
            await self._read(websocket, call)
        finally:
            await self._finish(websocket, call)

    async def _read(self, websocket, call: Call) -> None:
        while True:
            try:
                msg = await websocket.receive()
            except Exception:                        # the socket broke
                return
            if msg.get("type") == "websocket.disconnect":
                return
            if msg.get("bytes") is not None:
                self._audio(call, msg["bytes"])
                continue
            try:
                m = json.loads(msg.get("text") or "")
            except ValueError:
                continue
            kind = m.get("type") if isinstance(m, dict) else None
            if kind == "participant":
                try:
                    index = int(m["index"])
                    call.people[index] = {"user_id": str(m.get("user_id") or ""), "name": str(m.get("name") or ""),
                                          "in_call": bool(m.get("joined"))}
                except (KeyError, TypeError, ValueError):
                    continue
                self._present(call, call.people[index])
                if index and index not in call.heard_to:
                    call.heard_to[index], call.seen_at[index] = call.door_ms, self.now()
                self._release(call, call.transcript.release())      # someone who left holds nothing back
            elif kind == "recording_status":
                call.recording = m.get("on") is True
                log.info("call %s: recording %s", call.call_id, "on" if call.recording else "off")
            elif kind == "ended":
                return
            # ping, played (12b) and anything new: nothing to do

    # ---------------------------------------------------------------- hearing

    def _audio(self, call: Call, data: bytes) -> None:
        frame = parse_frame(data)
        if frame is None or frame.speaker == 0:          # junk, or Max's own voice
            return
        if not call.recording:
            call.early_frames += 1
            if call.early_frames == 1:
                log.info("call %s: audio before recording is on is not used", call.call_id)
            return
        if frame.ms >= call.door_ms:                     # the door's clock only moves forward
            call.door_ms, call.door_seen_at = frame.ms, self.now()
        if call.paused or self.detector is None or self.hear_llm is None:     # paused: nothing is heard at all
            return
        if frame.speaker not in call.heard_to:                    # someone the door never introduced
            call.heard_to[frame.speaker], call.seen_at[frame.speaker] = frame.ms, self.now()
        queue = call.queues.get(frame.speaker)
        if queue is None:
            queue = call.queues[frame.speaker] = SpeakerQueue(frame.speaker)
            speaker = frame.speaker
            call.lanes[speaker] = Lane(
                speaker, self.detector.voice(), self.settings,
                started=lambda ms: self._started(call, speaker, ms),           # keeps its place in start order
                dropped=lambda ms: self._dropped(call, (ms, speaker)))
            call.readers.append(asyncio.create_task(self._lane(call, frame.speaker)))
        queue.push(frame)

    async def _lane(self, call: Call, speaker: int) -> None:
        queue, lane = call.queues[speaker], call.lanes[speaker]
        while True:
            frame = await queue.get()
            clip = None
            if not call.paused:                      # (frames queued before a pause are never heard either)
                try:
                    clip = lane.push(frame.ms, frame.pcm)
                except Exception as e:               # e.g. the detector failed on this frame: skip it
                    log.warning("speaker %d: frame skipped (%s)", speaker, type(e).__name__)
            call.heard_to[speaker] = frame.ms + len(frame.pcm) // BYTES_PER_MS
            call.seen_at[speaker] = self.now()
            barge_in_ms = self.settings().barge_in_ms
            if call.speaking is not None and lane.talking and \
                    lane.voiced_total - call.voiced_at_start.get(speaker, 0) >= barge_in_ms:
                self._barge(call)                    # someone talks while Max speaks (new voice only): he stops
            if call.filler is not None and lane.talking and \
                    lane.voiced_total - call.filler_voiced.get(speaker, 0) >= barge_in_ms:
                self._stop_filler(call)              # talked over "One moment.": only it stops
            if clip:
                self._hear(call, clip)
            self._release(call, call.transcript.release())          # this lane moved on: maybe lines are ready

    async def _idle_check(self, call: Call) -> None:
        """The door stops sending a speaker when they stop talking: end their sentence on time anyway (the audio
        clock moved on by the real time since their last frame)."""
        while True:
            await self.clock.sleep(IDLE_CHECK_S)
            now = self.now()
            for speaker, lane in list(call.lanes.items()):
                if not lane.talking or not call.queues[speaker].empty() or speaker not in call.seen_at:
                    continue
                clip = lane.tick(call.heard_to[speaker] + int((now - call.seen_at[speaker]) * 1000))
                if clip:
                    self._hear(call, clip)
            self._release(call, call.transcript.release())          # a speaker went quiet: maybe lines are ready

    def _caught_up(self, call: Call, start_ms: int) -> bool:
        """Has every speaker's lane processed the audio past start_ms (plus the pre-roll a sentence starts with)?
        A speaker who left, or whose frames stopped coming for quiet_end_s, holds nothing back."""
        s = self.settings()
        need, now = start_ms + s.pre_roll_ms, self.now()
        for speaker, heard_to in call.heard_to.items():
            if heard_to >= need or not (call.people.get(speaker) or {}).get("in_call", True):
                continue
            queue = call.queues.get(speaker)
            if (queue is None or queue.empty()) and now - call.seen_at[speaker] >= s.quiet_end_s:
                continue
            return False
        return True

    def _started(self, call: Call, speaker: int, start_ms: int) -> None:
        """A sentence began: it keeps its place in the transcript (start order)."""
        call.transcript.expect(speaker, start_ms)

    @staticmethod
    def _stale(call: Call, key) -> bool:
        """This sentence started inside a pause (at or after where it began, before Resume): it is thrown away."""
        return any(f <= key[0] and (t is None or key[0] < t) for f, t in call.spans)

    def _dropped(self, call: Call, key) -> None:
        """A sentence that never had words (too short, too quiet, or thrown away by a pause)."""
        self._release(call, call.transcript.done(key, None))

    def _hear(self, call: Call, clip: Clip) -> None:
        """The lane registered this sentence in the transcript when it started (Lane started=...)."""
        key = (clip.start_ms, clip.speaker)
        if self._stale(call, key):
            return self._dropped(call, key)
        self._task(call, self._hear_clip(call, clip, key))

    async def _hear_clip(self, call: Call, clip: Clip, key) -> None:
        """Hear one sentence; if it may be for Max, check at once (never waiting behind someone else's long
        sentence) and pop the face up; then hand the line to the transcript, which sends it in start order."""
        hints = [p["name"] for p in call.people.values() if p.get("name")] + ["Max"]
        text = None
        try:
            text = (await self.hear_llm.hear(clip.pcm, hints)).text
        except Exception as e:                       # never stops the lane: the sentence is lost, the call goes on
            log.warning("speaker %d: hearing failed (%s)", clip.speaker, type(e).__name__)
        user_id, name = call.who(clip.speaker)
        for_max = None
        try:
            if self._stale(call, key):               # paused while it was being heard
                text = None
            s = self.settings()
            note = called.said_note(text, s.name_sounds, s.note_words) if text and clip.speaker else None
            if text and called.said_pause(text, s.name_sounds, s.pause_words, s.pause_max_words):
                # "Max, pause.": at once, in code, before any AI; it counts from the end of this line, which is kept
                self.pause(call.chat_id, user_id, name, by_voice=True, at_ms=clip.end_ms)
            elif note is not None:                   # Step 13b: done when the line is released (it needs its number)
                call.commands[key] = ("note", note)
            elif text and clip.speaker and called.said_catch_up(text, s.name_sounds, s.catch_up_words):
                call.commands[key] = ("catch_up", "")
            elif text:
                for_max = await self._was_called(call, key, name, text, clip.start_ms)
                if self._stale(call, key):           # paused while "was Max called?" ran
                    text = for_max = None
        finally:
            self._release(call, call.transcript.done(key, text, user_id=user_id, name=name, end_ms=clip.end_ms,
                                                     for_max=for_max))

    async def _was_called(self, call: Call, key, name: str, text: str, start_ms: int) -> str | None:
        """ "Was Max called?" with the lines heard so far (earlier sentences still being heard are not in it)."""
        s = self.settings()
        if not called.needs_check(text, start_ms, s.name_sounds, call.spoke_end_ms, s.followup_window_s):
            return None
        context = call.transcript.heard_before(key, s.check_lines - 1) + [(name, text)]
        for_max = await called.check(self.check_llm, context, s.check_timeout_s)
        if for_max and (call.paused or self._stale(call, key)):
            return None                              # paused meanwhile: nothing from then is answered
        if for_max:
            log.info("call %s: speaker %d spoke to Max (%s)", call.call_id, key[1], for_max)
            if not self._busy(call):                 # a queued question never covers "thinking" / "speaking"
                self._face(call, "heard", "perk")
            if call.face_task:
                call.face_task.cancel()
            if self.ask is None:                     # 12a: only heard
                call.face_task = asyncio.create_task(self._back_to_listening(call))
            else:                                    # 12b: answered in its own task (the transcript never waits)
                # the wait is counted from NOW (heard), not from when the task first runs (a busy PC)
                task = asyncio.create_task(self._answer(call, key, text, asked=(self.now(), call.asking.locked(),
                                                                                  call.pause_n)))
                call.answers.add(task)
                task.add_done_callback(call.answers.discard)
        return for_max

    def _release(self, call: Call, lines: list[Line]) -> None:
        """Lines ready in start order: to the call page, and kept (max/store/calls.py). A note or "what did I
        miss" line is acted on now (a line thrown away by a pause never gets here)."""
        for line in lines:
            call.out.send({"type": "heard", "line": line.message()})
            if call.row_id:
                try:
                    cstore.add_line(self.meetings, call.row_id, line)
                except Exception as e:               # the call goes on; only the stored copy misses a line
                    log.warning("call %s: line %d not stored (%s)", call.call_id, line.n, type(e).__name__)
            command = call.commands.pop((line.start_ms, line.speaker), None)
            if command and command[0] == "note":
                self._note(call, line, command[1])
            elif command:
                self._aside(call, self._say_short(call, notes.CATCH_UP_SPOKEN))

    async def _back_to_listening(self, call: Call) -> None:
        await self.clock.sleep(self.heard_face_s)
        if not self._busy(call):                     # (Max may be answering someone else meanwhile)
            self._face(call, "listening", None)

    @staticmethod
    def _busy(call: Call) -> bool:
        """Max is answering (thinking or speaking): his face shows that."""
        return call.asking.locked() or call.speaking is not None

    # ---------------------------------------------------------------- answering and speaking (Step 12b)

    async def _answer(self, call: Call, key, text: str, asked: tuple | None = None) -> None:
        """A line for Max: the agent answers in the meeting chat, then Max says the short line (if he may)."""
        start_ms, speaker = key
        user_id, name = call.who(speaker)
        if not user_id or user_id.startswith("guest:"):     # a guest (or someone the door never named) never asks
            log.info("call %s: speaker %d is a guest: not answered", call.call_id, speaker)
            return await self._back_to_listening(call)
        s = self.settings()
        inc = Incoming(id=f"call:{call.call_id}:{speaker}:{start_ms}", text=text, conversation_id=call.chat_id,
                       conversation_type="groupChat", asker_id=user_id, asker_name=name)
        asked, queued, pauses = asked or (self.now(), call.asking.locked(), call.pause_n)
        async with call.asking:                              # one question at a time per call
            if self._stale(call, key):                       # said after a "Max, pause." heard later: never asked
                log.info("call %s: a question from inside a pause is dropped", call.call_id)
                return self._face(call, "listening", None)
            chat_only = self.now() - asked > s.voice_wait_s  # waited too long behind another answer: no voice
            self._face(call, "thinking", None)
            lines = [f"{n}: {t}" for n, t in call.transcript.heard_before(key, s.voice_transcript_lines)]
            spoken = pcm = None
            filler = None                                    # "One moment." if the answer is slow (not when queued)
            if not queued and call.pause_n == pauses and call.filler_pcm and s.one_moment_s > 0:
                filler = asyncio.create_task(self._one_moment(call, s.one_moment_s))
            try:
                spoken = await self.ask(inc, VoiceRun(lines, self._people(call)))
            except Exception as e:                           # the agent posts its own note when it fails
                log.warning("call %s: answering failed (%s)", call.call_id, type(e).__name__)
            finally:
                if filler is not None:
                    await self._filler_done(call, filler)
            # the run may also have waited in the chat (a typed @Max task first): an answer that comes later than its
            # own time budget allows (+ voice_wait_s) is too old to say out loud
            if self.now() - asked > s.voice_wait_s + s.voice_seconds:
                chat_only = True
            # paused since it was asked (even if resumed again): the chat answer only, never said
            unpaused = call.pause_n == pauses and not call.paused
            if spoken and not chat_only and self.voice is not None and not call.over and unpaused:
                try:
                    pcm = await self.voice.speak(spoken)
                except Exception as e:                       # voice server down, time-out: chat answer only
                    log.warning("call %s: no voice (%s): chat answer only", call.call_id, type(e).__name__)
            if pcm and not call.over and call.pause_n == pauses and not call.paused:
                await self._speak(call, spoken, pcm)
            else:
                self._face(call, "listening", None)

    @staticmethod
    def _people(call: Call) -> frozenset[str]:
        """Everyone in the call now (for the late-joiner rule). Someone without an id, or a speaker the door never
        introduced, counts as unknown:<index>: never a chat member, so they can only narrow what Max uses."""
        people = {p.get("user_id") or f"unknown:{i}" for i, p in call.people.items() if i and p.get("in_call")}
        people |= {f"unknown:{i}" for i in call.lanes if i and i not in call.people}
        return frozenset(people)

    async def _speak(self, call: Call, text: str, pcm: bytes) -> None:
        """Max's line as frames on speaker 0, paced in real time; `ms` on the door's clock. A barge-in stops it
        (only voice that comes AFTER he starts: a sentence ending just then doesn't count)."""
        call.said += 1
        sid = call.speaking = call.said
        call.voiced_at_start = {spk: lane.voiced_total for spk, lane in call.lanes.items()}
        call.out.send({"type": "say", "id": sid, "text": text})
        self._face(call, "speaking", None)
        start, t0 = self.door_now(call), time.monotonic()
        try:
            for n, i in enumerate(range(0, len(pcm), FRAME_BYTES)):
                if call.speaking != sid or call.over:
                    break
                call.out.send(frame_bytes(0, n, start + i // BYTES_PER_MS, pcm[i:i + FRAME_BYTES]))
                await asyncio.sleep(max(0.0, t0 + (n + 1) * self.pace_s - time.monotonic()))
        finally:
            if call.speaking == sid:                         # finished (not stopped): he spoke to the end
                call.speaking = None
                call.spoke_end_ms = max(self.door_now(call), start + len(pcm) // BYTES_PER_MS)
                self._face(call, "listening", None)
            elif not call.paused:                            # stopped by a barge-in (clear + face already sent)
                call.spoke_end_ms = self.door_now(call)

    def _barge(self, call: Call) -> None:
        sid, call.speaking = call.speaking, None
        log.info("call %s: someone started talking: Max stops", call.call_id)
        call.out.send({"type": "clear", "id": sid})
        self._face(call, "listening", None)

    # ---------------------------------------------------------------- "One moment." (Step 13a)

    async def _render_filler(self, call: Call) -> None:
        """Once when Max joins (the voice server can be slow at first); failing = no filler in this call."""
        try:
            call.filler_pcm = await self.voice.speak(FILLER)
        except Exception as e:
            log.warning("call %s: no \"One moment.\" clip (%s)", call.call_id, type(e).__name__)

    async def _one_moment(self, call: Call, after_s: float) -> None:
        """The answer is slow: "One moment." once, sent like speech. It never moves spoke_end_ms (the follow-up
        window), the answer's barge-in counts or the transcript."""
        await self.clock.sleep(after_s)
        if call.paused or call.over or call.speaking is not None or not call.filler_pcm:
            return
        await self._play_aside(call, FILLER, call.filler_pcm)

    async def _play_aside(self, call: Call, text: str, pcm: bytes) -> None:
        """A short line that is not an answer ("One moment.", "Noted."), sent like speech. Talking over it stops only
        it (it plays as the filler); it never moves spoke_end_ms (the follow-up window) or the transcript."""
        call.said += 1
        fid = call.filler = call.said
        call.filler_voiced = {spk: lane.voiced_total for spk, lane in call.lanes.items()}
        call.out.send({"type": "say", "id": fid, "text": text})
        start, t0 = self.door_now(call), time.monotonic()
        try:
            for n, i in enumerate(range(0, len(pcm), FRAME_BYTES)):
                if call.filler != fid or call.over:
                    break
                call.out.send(frame_bytes(0, n, start + i // BYTES_PER_MS, pcm[i:i + FRAME_BYTES]))
                await asyncio.sleep(max(0.0, t0 + (n + 1) * self.pace_s - time.monotonic()))
        finally:
            if call.filler == fid:
                call.filler = None

    async def _filler_done(self, call: Call, task: asyncio.Task) -> None:
        """The answer is here: a filler still waiting is dropped; one already playing is let finish first."""
        if call.filler is None and not task.done():
            task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():  # (this answer itself was cancelled, not just the filler)
                raise
        except Exception:
            pass

    def _stop_filler(self, call: Call) -> None:
        fid, call.filler = call.filler, None
        if fid is not None:
            log.info("call %s: someone talked over \"One moment.\": it stops", call.call_id)
            call.out.send({"type": "clear", "id": fid})

    def door_now(self, call: Call) -> int:
        """The door's audio clock now: its latest frame's ms + the real time since (the door sends nothing when
        nobody talks)."""
        if call.door_seen_at is None:
            return call.door_ms
        return call.door_ms + int((self.now() - call.door_seen_at) * 1000)

    # ---------------------------------------------------------------- pause / resume (Step 13a)

    def call_in(self, chat_id: str) -> Call | None:
        """The call running now for this meeting chat."""
        return next((c for c in self.running.values() if c.chat_id == chat_id and not c.over), None)

    def pause(self, chat_id: str, user_id: str, user_name: str, by_voice: bool = False, *,
              at_ms: int | None = None) -> str:
        """Max stops hearing at once. Returns the chat note, or "" when nothing changed (already paused, no call).
        The card is updated and the note posted in the meeting chat (in the background). at_ms: where the pause
        starts on the door's clock (default: now, the click; a said pause: the end of that line). Sentences that
        started from at_ms on are thrown away (also ones already heard or waiting for their turn); earlier finished
        ones are kept; a sentence still being spoken is cut and thrown away."""
        call = self.call_in(chat_id)
        if call is None or call.paused:
            return ""
        at_ms = self.door_now(call) if at_ms is None else at_ms
        call.paused = True
        call.pause_n += 1                               # an answer running now is not spoken (even after a Resume)
        call.spans.append([at_ms, None])
        call.transcript.drop_held(at_ms)                # heard, waiting for their turn, started after the pause
        call.commands = {k: v for k, v in call.commands.items() if k[0] < at_ms}   # ... their notes go with them
        for lane in call.lanes.values():
            if lane.talking:                            # half sentences: ended now and thrown away
                clip = lane.flush()
                if clip:
                    self._dropped(call, (clip.start_ms, clip.speaker))
            lane.before.clear()                         # (its pre-roll never joins a sentence after Resume)
        if call.speaking is not None:                   # Max stops talking (like a barge-in)
            sid, call.speaking = call.speaking, None
            call.out.send({"type": "clear", "id": sid})
        self._stop_filler(call)
        self._face(call, "asleep", None, force=True)
        log.info("call %s: paused by %s%s", call.call_id, user_name or user_id, " (said)" if by_voice else "")
        self._store(lambda: cstore.set_paused(self.meetings, call.row_id, True, ms=at_ms, utc=self._utc(call, at_ms),
                                              by=user_id, by_name=user_name))
        self._card_data(call, state="paused", by=user_id, by_name=user_name, by_voice=by_voice,
                        at_text=self._hhmm())
        note = f"Paused by {user_name or 'someone'}" + (" (said in the call)." if by_voice else ".")
        self._task(call, self._show_change(call, note))
        return note

    def resume(self, chat_id: str, user_id: str, user_name: str) -> str:
        """Max hears again. Returns the chat note, or "" when nothing changed."""
        call = self.call_in(chat_id)
        if call is None or not call.paused:
            return ""
        at_ms = self.door_now(call)
        call.paused = False
        if call.spans and call.spans[-1][1] is None:
            call.spans[-1][1] = max(at_ms, call.spans[-1][0])
        self._face(call, "listening", "stretch", force=True)
        log.info("call %s: resumed by %s", call.call_id, user_name or user_id)
        self._store(lambda: cstore.set_paused(self.meetings, call.row_id, False, ms=at_ms,
                                              utc=self._utc(call, at_ms)))
        self._card_data(call, state="listening")
        note = f"Listening again ({user_name or 'someone'} resumed)."
        self._task(call, self._show_change(call, note))
        return note

    def in_meeting(self, call: Call, user_id: str) -> bool:
        """Invited, in the meeting chat (Max's copy of its members), or in the call now."""
        if not user_id:
            return False
        if user_id in call.invited or any(p.get("user_id") == user_id and p.get("in_call")
                                          for p in call.people.values()):
            return True
        place = kn.place(self.meetings, f"chat:{call.chat_id}")
        return bool(place and user_id in place["members"])

    @staticmethod
    def from_company(user_id: str) -> bool:
        """A company account (not a guest or a speaker the door never named)."""
        return bool(user_id) and not user_id.startswith(("guest:", "unknown:"))

    # ---------------------------------------------------------------- "Max, note that ..." (Step 13b)

    def _note(self, call: Call, line: Line, what: str) -> None:
        """A released note line: the checks that need no Teams now (so two notes at once are counted right), then the
        card is made in the background."""
        s = self.settings()
        if not self.from_company(line.user_id):
            return self._aside(call, self._say_short(call, notes.NOTE_GUEST))
        if f"chat:{call.chat_id}" in kn.off_places(self.meetings):
            return self._aside(call, self._say_short(call, notes.NOTE_OFF))
        if not what:
            return self._aside(call, self._say_short(call, notes.NOTE_EMPTY))
        same = notes.same_words(what)
        before = call.recent_notes.get(same)
        if before is not None and abs(line.start_ms - before) <= s.note_repeat_s * 1000:
            return self._aside(call, self._say_short(call, notes.NOTE_AGAIN))
        if s.notes_per_call and call.notes_made >= s.notes_per_call:        # 0 = no limit
            return self._aside(call, self._say_short(call, notes.NOTE_CAP))
        if self.card_out is None or not call.row_id:     # no card sender, or the call isn't stored (no ids)
            return self._aside(call, self._say_short(call, notes.NOTE_FAILED))
        call.notes_made += 1
        call.recent_notes[same] = line.start_ms
        self._aside(call, self._post_note(call, line, what, same))

    async def _post_note(self, call: Call, line: Line, what: str, same: str) -> None:
        """The note card in the meeting chat, for the speaker only (their Teams id from the chat's members, which is
        also the live "is in the meeting chat" check); then "Noted.". Anything failing: no card row left, and the
        note doesn't count."""
        def undo(say: str) -> None:
            call.notes_made -= 1
            if call.recent_notes.get(same) == line.start_ms:
                del call.recent_notes[same]
            self._aside(call, self._say_short(call, say))

        sender = self.card_out(call.chat_id)
        try:
            members = await sender.members()
        except Exception as e:
            log.warning("call %s: the meeting chat's members are unknown (%s): no note card", call.call_id,
                        type(e).__name__)
            return undo(notes.NOTE_FAILED)
        mri = next((m.get("mri") for m in members or [] if m.get("aad") == line.user_id and m.get("mri")), None)
        if mri is None:
            return undo(notes.NOTE_NOT_MEMBER)
        if self.is_guest is not None:
            try:
                guest = await self.is_guest(call.chat_id, line.user_id)
            except Exception as e:
                log.warning("call %s: could not ask Teams who is a guest (%s)", call.call_id, type(e).__name__)
                return undo(notes.NOTE_FAILED)
            if guest:
                return undo(notes.NOTE_GUEST)
        card = None
        try:
            data = notes.new_data(quote=line.text, what=what, speaker_id=line.user_id, speaker_name=line.name,
                                  utc=line.utc, call_id=call.row_id, line_n=line.n, subject=call.subject,
                                  chat_id=call.chat_id, limits=self.limits)
            card = cs.new(self.meetings, run_id=None, kind=call_cards.NOTE, conversation=call.chat_id,
                          allowed=[line.user_id], allowed_mri=[mri], data=data,
                          expires_h=self.settings().note_expire_min / 60)
            message_id = await sender.post(self._activity(card))
            cs.set_message(self.meetings, card["id"], message_id or "")
        except Exception as e:
            log.warning("call %s: the note card was not posted (%s)", call.call_id, type(e).__name__)
            if card is not None:
                cs.delete(self.meetings, card["id"])
            return undo(notes.NOTE_FAILED)
        log.info("call %s: note card for line %d", call.call_id, line.n)
        self._aside(call, self._say_short(call, notes.NOTED))

    async def _say_short(self, call: Call, text: str) -> None:
        """Say a short fixed line ("Noted.", a refusal): after any answer being given, never while paused (or once a
        pause came meanwhile), never after waiting longer than voice_wait_s (the card is in the chat anyway)."""
        if self.voice is None or call.over:
            return
        asked, pauses = self.now(), call.pause_n
        pcm = self.short_pcm.get(text)
        if pcm is None:                              # rendered OUTSIDE the answer lock (a question never waits on
            try:                                     # it), once per fixed line for this Max
                pcm = self.short_pcm[text] = await self.voice.speak(text)
            except Exception as e:
                log.warning("call %s: could not say %r (%s)", call.call_id, text, type(e).__name__)
                return
        async with call.asking:                      # the lock only to play
            if pcm and not call.over and not call.paused and call.pause_n == pauses and \
                    self.now() - asked <= self.settings().voice_wait_s:
                await self._play_aside(call, text, pcm)

    def _aside(self, call: Call, coro) -> None:
        """Note cards and short lines run on their own: never waited for or cut off when the call ends (a card
        still goes out; nothing is said after the end)."""
        task = asyncio.create_task(coro)
        call.asides.add(task)
        task.add_done_callback(call.asides.discard)

    # ---------------------------------------------------------------- the cards (notice: Step 13a, note: Step 13b)

    def card_view(self, card: dict, personal: bool = False, editing: bool = False) -> dict:
        """The notice: everyone sees the same card (who may press is checked at the click). A note card: only its
        speaker sees the buttons (max/calls/notes.py)."""
        if card["kind"] == call_cards.NOTE:
            return notes.note_view(card, personal, editing)
        if card["kind"] in (call_cards.SUMMARY, call_cards.SHORT):          # Step 14
            return _summary_card().view(self.meetings, card, self.limits, self._zone())
        return call_cards.notice(card["id"], card["data"])

    def expire_card(self, card: dict):
        """For Answers.expire_cards (the card row is already expired): the activity to show in its message, or None
        (the notice never expires)."""
        if card["kind"] in (call_cards.SUMMARY, call_cards.SHORT):          # Step 14: these never expire
            return None
        if card["kind"] != call_cards.NOTE:
            return None
        return notes.activity(cs.get(self.meetings, card["id"]) or card, self.limits)

    async def card_action(self, card: dict, verb: str, user: str, user_name: str, out=None,
                          inputs: dict | None = None) -> tuple[str, object]:
        """A click on a call card (routed here by Answers.card_action). Returns ("card", card JSON) or ("message",
        short text). Note cards work from the database alone (max/calls/notes.py); out: the clicked card's sender
        (default: the meeting chat's)."""
        if card["kind"] == call_cards.NOTE:
            if out is None and self.card_out is not None:
                out = self.card_out(card["conversation"])
            return await notes.note_action(self.meetings, card, verb, user, user_name, inputs or {}, self.limits,
                                           self.clock, out=out)
        if card["kind"] in (call_cards.SUMMARY, call_cards.SHORT):          # Step 14: from the database alone
            if out is None and self.card_out is not None:
                out = self.card_out(card["conversation"])
            return await _summary_card().action(self.meetings, card, verb, user, user_name, inputs or {}, self.limits,
                                                self.clock, out, self.start_summary, self._zone())
        if verb == "refresh":
            return "card", self.card_view(card)
        call = next((c for c in self.running.values() if c.notice_card == card["id"] and not c.over), None)
        if call is None:                                 # the call ended (or Max was restarted since)
            if card["data"].get("state") != "ended":
                cs.set_data(self.meetings, card["id"], {**card["data"], "state": "ended"})
                cs.close(self.meetings, card["id"], verb="ended")
                await self._show_card(card["conversation"], cs.get(self.meetings, card["id"]))
            return "card", self.card_view(cs.get(self.meetings, card["id"]))
        if verb not in ("pause", "resume"):
            return "message", "That button doesn't do anything here."
        if not self.in_meeting(call, user):
            return "message", NOT_IN_MEETING
        if verb == "resume":
            if not self.from_company(user):
                return "message", NOT_COMPANY
            if self.is_guest is not None:
                try:
                    guest = await self.is_guest(call.chat_id, user)
                except Exception as e:
                    log.warning("call %s: could not ask Teams who is a guest (%s)", call.call_id, type(e).__name__)
                    return "message", CANT_CHECK
                if guest:
                    return "message", NOT_COMPANY
        if verb == "pause":
            self.pause(call.chat_id, user, user_name)
        else:
            self.resume(call.chat_id, user, user_name)
        return "card", self.card_view(cs.get(self.meetings, card["id"]))

    def _new_notice(self, call: Call) -> None:
        """The card row is made at once (a pause right after joining finds it); it is posted in the background."""
        if self.card_out is None:
            return
        data = {"state": "listening", "days": self.settings().transcript_days, "emoji": self.limits.get().style.emoji,
                "meeting_key": call.meeting_key, "call": call.row_id}
        if call.paused:
            data.update(state="paused", **(call.carried or {}))
        try:
            call.notice_card = cs.new(self.meetings, run_id=None, kind=call_cards.NOTICE, conversation=call.chat_id,
                                      allowed=[], allowed_mri=[], data=data)["id"]
        except Exception as e:
            log.warning("call %s: no notice card (%s)", call.call_id, type(e).__name__)

    async def _notice(self, call: Call) -> None:
        """The notice in the meeting chat: the card (with Pause), or plain text without a card sender."""
        if self.card_out is None or call.notice_card is None:
            text = call_cards.listening_text(self.settings().transcript_days, self.limits.get().style.emoji)
            try:
                await self.chat_out(call.chat_id, text)
            except Exception as e:
                log.warning("could not post the listening notice in the meeting chat (%s)", type(e).__name__)
            return
        card = cs.get(self.meetings, call.notice_card)
        try:
            message_id = await self.card_out(call.chat_id).post(self._activity(card))
        except Exception as e:
            log.warning("could not post the listening card in the meeting chat (%s)", type(e).__name__)
            return
        cs.set_message(self.meetings, call.notice_card, message_id or "")
        now = cs.get(self.meetings, call.notice_card)
        if now["data"] != card["data"]:                  # paused / resumed while it was being posted
            await self._show_card(call.chat_id, now)

    def _card_data(self, call: Call, **changes) -> None:
        if call.notice_card is None:
            return
        card = cs.get(self.meetings, call.notice_card)
        if card is not None:
            data = {k: v for k, v in card["data"].items() if k not in ("by", "by_name", "by_voice", "at_text")}
            cs.set_data(self.meetings, call.notice_card, {**data, **changes})

    async def _show_change(self, call: Call, note: str) -> None:
        """After a pause / resume: the card changes in place, and one short note in the chat."""
        if call.notice_card is not None:
            await self._show_card(call.chat_id, cs.get(self.meetings, call.notice_card))
        try:
            await self.chat_out(call.chat_id, note)
        except Exception as e:
            log.warning("could not post the pause note in the meeting chat (%s)", type(e).__name__)

    async def _show_card(self, chat_id: str, card: dict | None) -> None:
        if card is None or not card.get("message_id") or self.card_out is None:
            return
        try:
            await self.card_out(chat_id).update(card["message_id"], self._activity(card))
        except Exception as e:
            log.warning("could not update the listening card (%s)", type(e).__name__)

    def _activity(self, card: dict):
        from max.teams.answer import card_activity
        from max.teams.style import no_emoji

        activity = card_activity(self.card_view(card))
        return activity if self.limits.get().style.emoji else no_emoji(activity)

    # ---------------------------------------------------------------- the stored transcript (Step 13a)

    def _open_row(self, call: Call, meeting: dict, started) -> None:
        """The call's row: who was invited (copied now: calendar rows go sooner). A rejoin of the same meeting the
        same day after the last call ended paused (a restart while paused) starts paused."""
        call.row_id = f"{call.call_id}:{uuid.uuid4().hex[:8]}"
        call.subject = meeting.get("subject") or ""
        pauses = []
        try:
            last = cstore.latest_for_meeting(self.meetings, call.meeting_key)
            if last is not None and last["paused"] and self._recent(last["ended_utc"]):
                span = (last["pauses"] or [{}])[-1]
                call.paused = True
                call.carried = {"by_name": span.get("by_name") or "", "by_voice": False,
                                "at_text": self._hhmm(span.get("from_utc"))}
                pauses = [{"from_ms": 0, "from_utc": iso(started), "to_ms": None, "to_utc": None,
                           "by": span.get("by") or "", "by_name": span.get("by_name") or "", "carried": True}]
            cstore.open_call(self.meetings, id=call.row_id, meeting_key=call.meeting_key, chat_id=call.chat_id,
                             subject=meeting.get("subject") or "", started_utc=iso(started),
                             invited=sorted(call.invited), paused=call.paused, pauses=pauses)
        except Exception as e:                           # the call goes on; nothing is stored for it
            log.warning("call %s: the transcript will not be kept (%s)", call.call_id, type(e).__name__)
            call.row_id = ""
        call.team_day = started.astimezone(self._zone()).date().isoformat()
        self._store(lambda: summaries.opened(self.meetings, meeting_key=call.meeting_key, team_day=call.team_day))

    def _present(self, call: Call, person: dict) -> None:
        uid = person.get("user_id")
        if not uid:
            return
        now = iso(self.clock.now())
        p = call.present.setdefault(uid, {"name": person.get("name") or "", "joined_utc": now, "left_utc": None})
        p["name"] = person.get("name") or p["name"]
        p["left_utc"] = None if person.get("in_call") else now
        if call.row_id:
            self._store(lambda: cstore.set_present(self.meetings, call.row_id, call.present))

    def _store(self, fn) -> None:
        try:
            fn()
        except Exception as e:
            log.warning("call transcript store failed (%s)", type(e).__name__)

    @staticmethod
    def _utc(call: Call, ms: int) -> str:
        return iso(call.transcript.started + timedelta(milliseconds=ms))

    def _zone(self):
        return ZoneInfo(self.limits.get().time.team_timezone)

    def _hhmm(self, utc: str | None = None) -> str:
        t = parse(utc) if utc else self.clock.now()
        return t.astimezone(self._zone()).strftime("%H:%M")

    def _recent(self, ended_utc: str | None) -> bool:
        """The last call ended (or was closed at start-up) the same team-time day, or less than the setting
        rejoin_paused_hours ago (a restart just after midnight). Still open (not closed yet): it just broke off."""
        if not ended_utc:
            return True
        tz, now, ended = self._zone(), self.clock.now(), parse(ended_utc)
        return ended.astimezone(tz).date() == now.astimezone(tz).date() or \
            (now - ended).total_seconds() < self.settings().rejoin_paused_hours * 3600

    # ---------------------------------------------------------------- helpers

    def _face(self, call: Call, state: str, move: str | None, *, force: bool = False) -> None:
        """While paused his face sleeps: other faces wait for Resume (the goodbye wave at the end always goes)."""
        if call.paused and not force and not call.over:
            return
        call.out.send({"type": "face", "state": state, "move": move})

    def _task(self, call: Call, coro) -> None:
        task = asyncio.create_task(coro)
        call.tasks.add(task)
        task.add_done_callback(call.tasks.discard)

    async def _finish(self, websocket, call: Call) -> None:
        """The call is over: hear what is still waiting, wave bye, let everything go. The meeting is free for a new
        call at once (a quick rejoin is not refused while the last sentences are still being heard)."""
        if self.running.get(call.meeting_key) is call:
            del self.running[call.meeting_key]
        call.over = True                            # an answer still running posts in the chat but says nothing
        call.speaking = call.filler = None
        try:
            s = self.settings()
            for t in call.readers:                  # the frames still queued are taken here instead
                t.cancel()
            for speaker, queue in call.queues.items():
                lane = call.lanes[speaker]
                while not queue.empty():
                    frame = queue.get_nowait()
                    if call.paused:                 # paused: never heard
                        continue
                    try:
                        clip = lane.push(frame.ms, frame.pcm)
                    except Exception as e:          # same as in _lane: skip the frame
                        log.warning("speaker %d: frame skipped (%s)", speaker, type(e).__name__)
                        continue
                    if clip:
                        self._hear(call, clip)
                clip = lane.flush()
                if clip:
                    self._hear(call, clip)
            wait_s = s.hear_timeout_s * 2 + s.check_timeout_s + 2     # hearing (+ backup), then the check
            if call.tasks:
                await asyncio.wait(set(call.tasks), timeout=wait_s)
            self._release(call, call.transcript.release(force=True))
        finally:
            for t in [*call.readers, *call.workers, *call.tasks, *([call.face_task] if call.face_task else [])]:
                t.cancel()
            self._end_row(call)
            self._summary_due(call)
            await self._end_card(call)
            self._face(call, "listening", "bye")
            await call.out.close()
            await _close(websocket, 1000)
            log.info("call %s: Max left (%d lines heard)", call.call_id, call.transcript.count)


    def _end_row(self, call: Call) -> None:
        now = iso(self.clock.now())
        for p in call.present.values():
            p["left_utc"] = p.get("left_utc") or now
        if call.row_id:
            self._store(lambda: (cstore.set_present(self.meetings, call.row_id, call.present),
                                 cstore.close_call(self.meetings, call.row_id, now)))

    async def _end_card(self, call: Call) -> None:
        """The notice card says "The call ended." (no buttons)."""
        if call.notice_card is None:
            return
        try:
            self._card_data(call, state="ended")
            cs.close(self.meetings, call.notice_card, verb="ended")
            await self._show_card(call.chat_id, cs.get(self.meetings, call.notice_card))
        except Exception as e:
            log.warning("call %s: the notice card was not closed (%s)", call.call_id, type(e).__name__)

    # ---------------------------------------------------------------- the summary after the meeting (Step 14)

    def _summary_due(self, call: Call) -> None:
        """The call ended: its row joins the meeting's waiting summary part, due summary_wait_s from now (a rejoin
        before then makes one summary of both). Nothing when [calls] summary is off or the call wasn't stored."""
        s = self.settings()
        if not s.summary or not call.row_id:
            return

        def close():
            row = cstore.get(self.meetings, call.row_id)
            if row is not None:
                summaries.closed(self.meetings, row=row, team_day=call.team_day,
                                 due_utc=iso(self.clock.now() + timedelta(seconds=s.summary_wait_s)),
                                 organizer=call.organizer, organizer_name=call.organizer_name)
        self._store(close)

    async def keep_summarising(self) -> None:
        """Runs for the whole app (max/app.py): every few seconds the due summary parts are claimed and made."""
        while True:
            try:
                for part in summaries.claim_due(self.meetings, iso(self.clock.now())):
                    self.start_summary(part["id"])
            except Exception as e:
                log.warning("due summaries not checked (%s)", type(e).__name__)
            await self.clock.sleep(self.summary_every_s)

    def start_summary(self, summary_id: str, force: bool = False) -> None:
        """Makes the summary part (already `making`) in the background and returns at once. force: Make one anyway /
        Try again (a click; the caller claimed the part): never "too short"."""
        task = asyncio.create_task(self._summarise_safely(summary_id, force))
        self.summarising.add(task)
        task.add_done_callback(self.summarising.discard)

    async def _summarise_safely(self, summary_id: str, force: bool) -> None:
        try:
            await self.summarise(summary_id, force)
        except Exception as e:                       # never left `making` by a crash: an honest card instead
            log.warning("summary %s failed (%s)", summary_id, type(e).__name__)
            try:
                part = summaries.get(self.meetings, summary_id)
                if part is not None and part["state"] == "making":
                    await self._short(part, "failed", "failed", error=type(e).__name__)
            except Exception as e2:
                log.warning("summary %s: no failure card either (%s)", summary_id, type(e2).__name__)

    async def summarise(self, summary_id: str, force: bool = False) -> None:
        """One summary part (state `making`): a short card, or the AI summary -> task cards -> the summary card."""
        conn, s, tz = self.meetings, self.settings(), self._zone()
        part = summaries.get(conn, summary_id)
        if part is None or part["state"] != "making":
            return
        rows = [r for r in (cstore.get(conn, i) for i in part["rows"]) if r is not None]
        if not rows:                                 # the call text is already gone (purged / forgotten)
            summaries.set_state(conn, summary_id, "nothing", error="no call rows")
            return
        summary = _summary()
        if not force:
            lines, _marks, _cut = summary.gather(conn, rows, s, tz, part["from_utc"])
            kind = summary.kind_of(lines, rows, s)
            if kind != "summary":
                return await self._short(part, kind, "short" if kind == "short" else "nothing")
        try:
            result = await asyncio.wait_for(
                summary.make(conn, self.check_llm, rows, s, tz, self._summary_people(part, rows), part["from_utc"]),
                s.summary_timeout_s + 10)            # (make has its own time-out; this only stops a hang)
        except (asyncio.TimeoutError, TimeoutError):
            result = {"error": "timeout"}
        if not isinstance(result, dict):
            result = {"error": "failed"}
        if result.get("error"):
            return await self._failed(part, result["error"], force)
        plan_id = await self._tasks(part, result)
        await self._post_summary(part, rows, result, plan_id)

    async def _failed(self, part: dict, error: str, force: bool) -> None:
        """Tried again after summary_retry_s while attempts <= summary_retries (not for a spent daily budget or a
        click), then a short card with Try again."""
        s = self.settings()
        attempts = (part.get("attempts") or 0) + 1
        log.warning("summary %s: no summary (%s, attempt %d)", part["id"], error, attempts)
        if error != "budget" and not force and attempts <= s.summary_retries:
            due = iso(self.clock.now() + timedelta(seconds=s.summary_retry_s))
            summaries.set_state(self.meetings, part["id"], "waiting", attempts=attempts, due_utc=due, error=error)
            return
        await self._short(part, "budget" if error == "budget" else "failed", "failed", attempts=attempts, error=error)

    async def _short(self, part: dict, reason: str, state: str, **fields) -> None:
        """The short card (too short / nothing heard / paused all along / failed / budget). Its old short card
        (Make one anyway / Try again was clicked) changes in place instead of a second card."""
        conn, chat_id = self.meetings, part["chat_id"]
        data = _summary_card().short_data(part, reason)
        old = cs.get(conn, part["short_card_id"]) if part.get("short_card_id") else None
        if old is not None:
            cs.set_data(conn, old["id"], {**old["data"], **data})
            await self._show_card(chat_id, cs.get(conn, old["id"]))
            summaries.set_state(conn, part["id"], state, **fields)
            return
        card_id = await self._post(chat_id, call_cards.SHORT, data)
        summaries.set_state(conn, part["id"], state, short_card_id=card_id, **fields)

    async def _tasks(self, part: dict, result: dict):
        """Each owner gets their task card (only steps with an owner); returns the quiet plan's id or None."""
        steps = result.get("steps") or []
        if self.tasks_out is None or not any(st.get("owner") for st in steps):
            return None
        try:
            got = await self.tasks_out(chat_id=part["chat_id"], subject=part["subject"], day=part["team_day"],
                                       organizer=part["organizer"], organizer_name=part["organizer_name"],
                                       service_url="", steps=steps, summary_id=part["id"])
        except Exception as e:                       # the summary still goes out (its steps are on the card)
            log.warning("summary %s: no task cards (%s)", part["id"], type(e).__name__)
            return None
        return got[0] if isinstance(got, (tuple, list)) else got

    async def _post_summary(self, part: dict, rows: list[dict], result: dict, plan_id) -> None:
        conn = self.meetings
        data = _plain(_summary_card().new_data(part, result, rows))
        card_id = await self._post(part["chat_id"], call_cards.SUMMARY, data)
        if card_id is None:
            summaries.set_state(conn, part["id"], "failed", plan_id=plan_id, error="not posted")
            return
        summaries.set_state(conn, part["id"], "posted", card_id=card_id, plan_id=plan_id)
        log.info("summary %s posted in %s", part["id"], part["chat_id"])
        if part.get("short_card_id"):                # Make one anyway: "Made by X, see below."
            old = cs.get(conn, part["short_card_id"])
            if old is not None:
                name = old["data"].get("made_by_name") or part.get("made_by_name") or "someone"
                cs.set_data(conn, old["id"], {**old["data"], "made_by_name": name, "made": True})
                await self._show_card(part["chat_id"], cs.get(conn, old["id"]))

    async def _post(self, chat_id: str, kind: str, data: dict) -> str | None:
        """A new card row, posted in the meeting chat; its id, or None (no card sender / Teams said no)."""
        if self.card_out is None:
            log.warning("no card sender: the %s card is not posted", kind)
            return None
        card = cs.new(self.meetings, run_id=None, kind=kind, conversation=chat_id, allowed=[], allowed_mri=[],
                      data=data)
        try:
            message_id = await self.card_out(chat_id).post(self._activity(card))
        except Exception as e:
            log.warning("the %s card was not posted (%s)", kind, type(e).__name__)
            cs.delete(self.meetings, card["id"])
            return None
        cs.set_message(self.meetings, card["id"], message_id or "")
        return card["id"]

    def _summary_people(self, part: dict, rows: list[dict]) -> dict[str, str]:
        """{AAD id: name} of the people invited or present (the AI's "who" becomes one of them, in code)."""
        people: dict[str, str] = {}
        try:
            meetings = ms.by_ical(self.meetings, part["meeting_key"]) or \
                [m for m in [ms.get(self.meetings, part["meeting_key"])] if m]
            for m in meetings:
                for p in m.get("people") or []:
                    if p.get("aad") and p.get("name"):
                        people.setdefault(p["aad"], p["name"])
        except Exception as e:
            log.warning("summary %s: the invite's names are unknown (%s)", part["id"], type(e).__name__)
        for r in rows:
            for uid, p in (r.get("present") or {}).items():
                if uid and (p or {}).get("name"):
                    people[uid] = p["name"]
        if part.get("organizer") and part.get("organizer_name"):
            people.setdefault(part["organizer"], part["organizer_name"])
        return people


def _summary():
    """max/calls/summary.py (looked up when used: tests put a fake in sys.modules)."""
    return importlib.import_module("max.calls.summary")


def _summary_card():
    """max/calls/summary_card.py (looked up when used: tests put a fake in sys.modules)."""
    return importlib.import_module("max.calls.summary_card")


def _plain(x):
    """Card data is JSON: tuples (cited lines) become lists."""
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    return x


def _organizer(meeting: dict) -> tuple[str, str]:
    """The meeting's organizer: the invite's organizer entry with a Teams id, else the calendar copy's owner (a
    private meeting keeps no people), else unknown."""
    people = meeting.get("people") or []
    org = next((p for p in people if p.get("kind") == "organizer" and p.get("aad")), None)
    if org is not None:
        return org["aad"], org.get("name") or ""
    owner = meeting.get("owner") or ""
    return owner, next((p.get("name") or "" for p in people if owner and p.get("aad") == owner), "")


async def _close(websocket, code: int) -> None:
    try:
        await websocket.close(code=code)
    except Exception:                                # already closed by the other side
        pass


async def _leave(websocket, reason: str, code: int) -> None:
    try:
        await websocket.send_text(json.dumps({"type": "leave", "reason": reason}))
    except Exception:
        pass
    await _close(websocket, code)
