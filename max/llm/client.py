"""
The one way Max talks to an AI model.

  llm = LLM.from_settings(settings)
  reply = await llm.ask("question", system="you are Max", kind="brain")
  heard = await hear_llm.hear(pcm16, ["Prince", "Max"])     calls (Step 12): one sentence of audio -> words or None

How it stays reliable (see docs/plans/step-0.md):
  main model -> timeout / server error: retry once -> rate limit: short wait or skip -> backup model
  -> all failed: LLMError (callers then say FALLBACK_MESSAGE, so Max never goes silent).
Every attempt goes through the AI usage meter (daily budget, pause switch, usage log).
Which provider answers is a setting (LLM_PROVIDER, see max/config.py); time limits come from the one limits
file (limits.toml, ai section) and apply without a restart.
"""

from __future__ import annotations

import asyncio
import io
import logging
import re
import time
import wave
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from ai_usage import Blocked, Meter
from limits import LimitsStore

from .backend import Backend, BackendError, Result, ToolCall, ToolSpec, Turn

log = logging.getLogger("max.llm")

FALLBACK_MESSAGE = "Sorry, I can't reach my AI model right now. Please try again in a minute."

RETRY_SAME_MODEL = {"timeout", "network", "server"}   # worth one more try on the same model
SKIP_TO_NEXT = {"not_found", "bad_request", "empty"}  # try the backup straight away
STOP_NOW = {"auth"}                                    # the backup uses the same key: no point
BACKOFF_S = 1.0

CALLS_SOURCE = "calls"     # AI calls made in Teams calls (hearing, "was Max called?"): their own daily budget
# Hearing prompt "wording A" (Step 12 risk check: silence, noise, typing, cough -> NO_SPEECH 12 of 12). Other
# wordings made silence come back as the name list or as "Max, can you hear me?": change only with the clip tests.
HEAR_PROMPT = ("Transcribe the speech in this audio verbatim. Names that may appear: {names}. If there is no clear "
               "speech, reply with exactly: NO_SPEECH. Do not translate, summarise or add words.")
FILLER = re.compile(r"(u+m+|u+h+|h+m+|h+u+m+|m+|m+h+m+|u+h+h+u+h+)")   # um, uh, hmm, hum, mm, mhm (any length)
LATIN = re.compile(r"[A-Za-z\u00C0-\u024F]")
WORD = re.compile(r"[^\W\d_]+")


def is_no_speech(text: str | None) -> bool:
    """Rules in code, whatever the model: NO_SPEECH, empty, punctuation only, filler only ("um", "hmm"), or no Latin
    letters at all (a "Hmm" once came back in Hindi letters) all mean nobody said anything."""
    t = (text or "").strip()
    if not t or t.strip(" .!?`'\"*").upper() == "NO_SPEECH":
        return True
    if not LATIN.search(t):
        return True
    words = WORD.findall(t.lower())
    return all(FILLER.fullmatch(w) for w in words)


def pcm_to_wav(pcm16: bytes, rate: int = 16000) -> bytes:
    """PCM16 mono as a WAV file, in memory only (audio is never written to disk)."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm16[: len(pcm16) - len(pcm16) % 2])
    return buf.getvalue()


@dataclass
class Heard:
    """What hear() understood: the words, or None when nobody said anything (or hearing failed)."""
    text: str | None
    model: str = ""
    ms: int = 0


@dataclass
class Reply:
    text: str
    model: str
    ms: int
    used_fallback: bool
    attempts: int
    tool_calls: list[ToolCall] = field(default_factory=list)   # chat(): tools the model wants run
    usage: dict = field(default_factory=dict)                   # token counts of the answering call


class LLMError(Exception):
    """No answer. reason: budget | auth | unavailable. The message is safe to log (no secrets, no prompt)."""

    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


class LLM:
    def __init__(self, backend: Backend, meter: Meter, models: list[str], *, embed_model: str | None = None,
                 timeout_s: float = 20.0,
                 deadline_s: float = 60.0, max_wait_s: float = 5.0, limits: LimitsStore | None = None,
                 source: str = "max",
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                 clock: Callable[[], float] = time.monotonic):
        self.backend, self.meter = backend, meter
        self.models = list(dict.fromkeys(m for m in models if m))  # keep order, drop blanks/duplicates
        if not self.models:
            raise ValueError("LLM needs at least one model")
        self.timeout_s, self.deadline_s, self.max_wait_s = timeout_s, deadline_s, max_wait_s
        self.limits = limits            # when set, time limits are read from it before every answer
        self.source, self.sleep, self.clock = source, sleep, clock
        self.embed_model = embed_model  # for meaning search; None = keyword search only

    def for_source(self, source: str) -> "LLM":
        """The same model client, logged under another source (e.g. "test" for quality tests)."""
        other = LLM.__new__(LLM)
        other.__dict__.update(self.__dict__)
        other.source = source
        return other

    def current_limits(self) -> tuple[float, float, float]:
        """(model time limit, whole-answer deadline, longest rate-limit wait), from the limits file if used."""
        if self.limits is None:
            return self.timeout_s, self.deadline_s, self.max_wait_s
        ai = self.limits.get().ai
        return ai.model_timeout_s, ai.answer_deadline_s, ai.rate_limit_max_wait_s

    @classmethod
    def for_hearing(cls, hear, meter: Meter | None = None, backend: Backend | None = None,
                    limits: LimitsStore | None = None) -> LLM:
        """The hearing client for calls (max.config.HearSettings): own provider and models, source "calls"."""
        if backend is None:
            from .backends import make_hear_backend
            backend = make_hear_backend(hear)
        meter = meter or Meter()
        return cls(backend, meter, hear.models, limits=limits or meter.limits_store, source=CALLS_SOURCE)

    @classmethod
    def from_settings(cls, settings, meter: Meter | None = None, backend: Backend | None = None,
                      limits: LimitsStore | None = None, source: str = "max") -> LLM:
        if backend is None:
            from .backends import make_backend
            backend = make_backend(settings)
        # Meter() = the one project-wide usage folder, the same one the dashboard controls
        meter = meter or Meter()
        return cls(backend, meter, settings.models, embed_model=getattr(settings, "llm_embed_model", None) or None,
                   limits=limits or meter.limits_store, source=source)

    async def ask(self, prompt: str, *, system: str | None = None, kind: str = "brain",
                  max_output_tokens: int | None = None, models: list[str] | None = None,
                  images: list[tuple[bytes, str]] | None = None, timeout_s: float | None = None) -> Reply:
        """`images`: pictures to read with the question, e.g. a chart: [(png_bytes, "image/png")].
        `timeout_s`: an own time limit for the whole answer (e.g. "was Max called?" in a call), instead of [ai]'s."""
        extra = {"images": images} if images else {}  # older backends (and test fakes) take no `images`
        return await self._complete(
            lambda model, timeout: self.backend.generate(model, prompt, system, max_output_tokens, timeout, **extra),
            kind, models, timeout_s)

    async def chat(self, turns: list[Turn], *, tools: list[ToolSpec] | None = None, system: str | None = None,
                   kind: str = "agent", max_output_tokens: int | None = None, models: list[str] | None = None,
                   effort: str | None = None, no_calls: bool = False) -> Reply:
        """A conversation with tools (the agent loop). The reply has text, or tool_calls to run, or both.
        Same rules as ask(): metered, time limits, retry, backup model, never an unexplained failure."""
        return await self._complete(
            lambda model, timeout: self.backend.chat(model, turns, system, list(tools or []), max_output_tokens,
                                                     timeout, effort, **({"no_calls": True} if no_calls else {})),
            kind, models)

    async def _complete(self, call: Callable[[str, float], Awaitable[Result]], kind: str,
                        models: list[str] | None, own_limit_s: float | None = None) -> Reply:
        timeout_s, deadline_s, max_wait_s = self.current_limits()
        if own_limit_s:
            timeout_s = deadline_s = own_limit_s
        start = self.clock()
        attempts = 0
        last = "no attempt made"
        for i, model in enumerate(models or self.models):
            for try_no in (1, 2):
                remaining = deadline_s - (self.clock() - start)
                if remaining < min(1.0, deadline_s / 2):
                    raise LLMError("unavailable", f"no answer within {deadline_s:.0f}s (last: {last})")
                try:
                    self.meter.check(model, self.source)
                except Blocked as e:
                    raise LLMError("budget", str(e)) from None

                attempts += 1
                timeout = min(timeout_s, remaining)
                t0 = self.clock()
                try:
                    result = await asyncio.wait_for(call(model, timeout), timeout)
                    empty = not result.text.strip() and not result.tool_calls
                    error = BackendError("empty", 200, note="empty answer") if empty else None
                except (asyncio.TimeoutError, TimeoutError):
                    result, error = None, BackendError("timeout", note=f"over {timeout:.0f}s")
                except BackendError as e:
                    result, error = None, e
                ms = int((self.clock() - t0) * 1000)

                if error is None:
                    self._record(model, kind, 200, ms, result.usage)
                    return Reply(result.text, model, ms, used_fallback=i > 0, attempts=attempts,
                                 tool_calls=list(result.tool_calls), usage=dict(result.usage or {}))

                # Failed: log it (an empty answer was still billed: status 200 keeps its cost)
                self._record(model, kind, 200 if error.kind == "empty" else error.status, ms,
                             result.usage if result else None, f"{error.kind}: {error.note}")
                last = f"{model}: {error.kind} {error.status or ''}".strip()
                log.warning("model call failed: %s (kind=%s, try %d, %d ms)", last, kind, try_no, ms)

                if error.kind in STOP_NOW:
                    raise LLMError("auth", f"The AI provider refused the API key ({error.status}). Check LLM_API_KEY in .env.")
                if try_no == 2 or error.kind in SKIP_TO_NEXT:
                    break
                if error.kind == "rate_limit":
                    wait = error.retry_after
                    time_left = deadline_s - (self.clock() - start)
                    if wait is None or wait > max_wait_s or wait > time_left - 2.0:
                        break                      # long wait (or no time for it): use the backup instead
                    await self.sleep(wait)
                elif error.kind in RETRY_SAME_MODEL:
                    await self.sleep(BACKOFF_S)
                else:
                    break
        raise LLMError("unavailable", f"no model answered (last: {last})")

    async def hear(self, pcm16: bytes, hints: list[str], *, kind: str = "stt") -> Heard:
        """One sentence of call audio (PCM16 mono 16 kHz) -> its words, or Heard(None) for no speech.
        No speech is an answer, not an error (unlike ask()). One try per model ([calls] hear_timeout_s each), the
        backup only on an error or time-out. Never raises: a failure is logged and heard as nothing, so a call's
        hearing lane never stops."""
        timeout_s = self.limits.get().calls.hear_timeout_s if self.limits is not None else self.timeout_s
        names = ", ".join(dict.fromkeys(h.strip() for h in hints if h and h.strip())) or "Max"
        wav, prompt = pcm_to_wav(pcm16), HEAR_PROMPT.format(names=names)
        last = "no model tried"
        for model in self.models:
            try:
                self.meter.check(model, self.source)
            except Blocked as e:
                log.warning("hearing skipped: %s", e)
                return Heard(None, model)
            t0 = self.clock()
            try:
                result = await asyncio.wait_for(self.backend.transcribe(wav, prompt, model, timeout_s), timeout_s)
                error = None
            except (asyncio.TimeoutError, TimeoutError):
                result, error = None, BackendError("timeout", note=f"over {timeout_s:g}s")
            except BackendError as e:
                result, error = None, e
            ms = int((self.clock() - t0) * 1000)
            if error is None:
                self._record(model, kind, 200, ms, result.usage)
                text = (result.text or "").strip()
                return Heard(None if is_no_speech(text) else text, model, ms)
            self._record(model, kind, error.status, ms, None, f"{error.kind}: {error.note}")
            last = f"{model}: {error.kind} {error.status or ''}".strip()
            if error.kind in STOP_NOW:
                break
        log.warning("hearing failed, the sentence is lost (last: %s)", last)
        return Heard(None)

    async def embed(self, texts: list[str], *, kind: str = "embed", query: bool = False) -> list[list[float]]:
        """One vector per text, for meaning search. Same rules as ask(): metered, time limit, one retry."""
        model = self.embed_model
        if not model:
            raise LLMError("unavailable", "no embedding model set (LLM_EMBED_MODEL): meaning search is off")
        timeout_s, _, _ = self.current_limits()
        last = ""
        for try_no in (1, 2):
            try:
                self.meter.check(model, self.source)
            except Blocked as e:
                raise LLMError("budget", str(e)) from None
            t0 = self.clock()
            try:
                vectors, usage = await asyncio.wait_for(
                    self.backend.embed(model, texts, timeout_s, kind="query" if query else "document"), timeout_s)
                self._record(model, kind, 200, int((self.clock() - t0) * 1000), usage)
                return vectors
            except (asyncio.TimeoutError, TimeoutError):
                error = BackendError("timeout", note=f"over {timeout_s:.0f}s")
            except BackendError as e:
                error = e
            self._record(model, kind, error.status, int((self.clock() - t0) * 1000), None, f"{error.kind}: {error.note}")
            last = f"{model}: {error.kind} {error.status or ''}".strip()
            if error.kind == "auth":
                raise LLMError("auth", f"The AI provider refused the API key ({error.status}). Check LLM_API_KEY in .env.")
            if error.kind not in RETRY_SAME_MODEL or try_no == 2:
                break
            await self.sleep(BACKOFF_S)
        raise LLMError("unavailable", f"embedding failed ({last})")

    def _record(self, model: str, kind: str, status: int, ms: int, usage: dict | None, note: str = "") -> None:
        """Log to the usage meter. A logging problem (e.g. disk full) must never lose an answer."""
        try:
            self.meter.record(model, kind, self.source, status, ms, usage, note)
        except OSError as e:
            log.error("could not write the AI usage log: %s", e)
