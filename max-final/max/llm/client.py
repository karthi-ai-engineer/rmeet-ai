"""
The one way Max talks to an AI model.

  llm = LLM.from_settings(settings)
  reply = await llm.ask("question", system="you are Max", kind="brain")

How it stays reliable (see docs/plans/step-0.md):
  main model -> timeout / server error: retry once -> rate limit: short wait or skip -> backup model
  -> all failed: LLMError (callers then say FALLBACK_MESSAGE, so Max never goes silent).
Every attempt goes through the AI usage meter (daily budget, pause switch, usage log).
Which provider answers is a setting (LLM_PROVIDER, see max/config.py); time limits come from the one limits
file (limits.toml, ai section) and apply without a restart.
"""

from __future__ import annotations

import asyncio
import logging
import time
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
                  images: list[tuple[bytes, str]] | None = None) -> Reply:
        """`images`: pictures to read with the question, e.g. a chart: [(png_bytes, "image/png")]."""
        extra = {"images": images} if images else {}  # older backends (and test fakes) take no `images`
        return await self._complete(
            lambda model, timeout: self.backend.generate(model, prompt, system, max_output_tokens, timeout, **extra),
            kind, models)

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
                        models: list[str] | None) -> Reply:
        timeout_s, deadline_s, max_wait_s = self.current_limits()
        start = self.clock()
        attempts = 0
        last = "no attempt made"
        for i, model in enumerate(models or self.models):
            for try_no in (1, 2):
                remaining = deadline_s - (self.clock() - start)
                if remaining < 1.0:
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
