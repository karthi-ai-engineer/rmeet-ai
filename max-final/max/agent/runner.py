"""
The agent loop: THINK ⇄ GATES ⇄ ACT (04-agent-design.md section 11). THE ONLY FILE THAT KNOWS PYDANTIC AI.

Everything it needs comes in as plain Python, so LangGraph (or a hand-written loop) can replace this file:

  outcome = await run_loop(llm, Loop(system=..., prompt=..., tools=[(name, description, schema)], act=act,
                                     effort="low", max_requests=20))

`act(name, args) -> str` runs the gates and the tool (max/agent/service.py). It may raise Halt to stop the loop
(budget used up, the model asked for more steps, loop guard, Stop). For "budget" / "continue" the run either PAUSES
(Loop.pause_on_budget: the Continue card; outcome.paused is the conversation so far, saved as JSON, and
Loop(resume=...) goes on from it later, also after a restart) or wraps up at once: one more model call without tools
answers with what was found (wrap_up).

Step 8: Loop.notes() is added as the last turn of every model call (the checklist + notes; never kept in the history)
and Loop.check_answer() may send an answer back to the model once (open checklist steps). Another runner only needs
to do the same two things.

The model is reached through max/llm (LLM.chat): Pydantic AI talks to it via a FunctionModel adapter, so the AI
usage meter, time limits, retries and the backup model work exactly as for every other AI call, on any provider.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from typing import Awaitable, Callable

from pydantic_ai import Agent, ModelRetry, Tool, UsageLimits
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import (ModelMessage, ModelRequest, ModelResponse, RetryPromptPart, TextPart, ToolCallPart,
                                  ToolReturnPart, UserPromptPart)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

from max.llm import LLM, ToolCall, ToolSpec, Turn

log = logging.getLogger("max.agent")

WRAP_UP = ("Stop using tools now: the budget for this question is used up. Answer the question with what you have "
           "found so far, cite the sources you used, say clearly what is still missing, and end with the STATUS line.")
CONTINUE_NOTE = "Your budget was refilled. Go on where you stopped: finish the task, then answer as before."
NOT_RUN = "Not run: the budget was used up before this call. Call it again if you still need it."


class Halt(Exception):
    """Raised by `act` to end the loop. reason: budget | continue (the model asked for more steps) | approval (an L3
    action waits for the right person) | loop | stopped. budget, continue and approval pause the run."""

    def __init__(self, reason: str, message: str = ""):
        super().__init__(message or reason)
        self.reason = reason


@dataclass
class Loop:
    system: str
    prompt: str
    tools: list[tuple[str, str, dict]]
    act: Callable[[str, dict, str], Awaitable[str]]    # (tool name, arguments, the call's id) -> result
    effort: str | None = None
    max_requests: int = 20            # a backstop; the real budget is enforced by `act`
    on_model: Callable[[int, dict], None] | None = None   # called after each model reply (ms, usage) for the audit
    pause_on_budget: bool = False     # True: a used-up budget pauses the run (Continue card) instead of wrapping up
    resume: list[Turn] | None = None  # go on from a paused run's conversation
    compact: Callable[[list[Turn]], Awaitable[list[Turn]]] | None = None   # shortens a long run (max/agent/compact.py)
    # Step 8, the notepad: text added as the LAST turn of every model call (the checklist + notes) and never kept in
    # the history, so compaction can't cut it. "" = nothing to add.
    notes: Callable[[], str] | None = None
    # Step 8: looks at an answer before it ends the loop; a returned text goes back to the model once more (e.g.
    # "steps 4-5 are still open"), None accepts the answer.
    check_answer: Callable[[str], str | None] | None = None


@dataclass
class Outcome:
    text: str
    halted: str | None = None         # None, or the Halt reason
    halt_message: str = ""
    model_calls: int = 0
    usage: list[dict] = field(default_factory=list)
    paused: list[Turn] | None = None  # the conversation so far, when the run paused for a Continue card


def _turns(messages: list[ModelMessage]) -> list[Turn]:
    """Pydantic AI's message history in our neutral shape (max/llm)."""
    out: list[Turn] = []
    for m in messages:
        if isinstance(m, ModelRequest):
            for p in m.parts:
                if isinstance(p, UserPromptPart):
                    out.append(Turn("user", p.content if isinstance(p.content, str) else str(p.content)))
                elif isinstance(p, ToolReturnPart):
                    content = p.content if isinstance(p.content, str) else json.dumps(p.content, default=str)
                    out.append(Turn("tool", content, tool_call_id=p.tool_call_id, name=p.tool_name))
                elif isinstance(p, RetryPromptPart):
                    text = p.content if isinstance(p.content, str) else json.dumps(p.content, default=str)
                    if p.tool_name:
                        out.append(Turn("tool", f"Problem: {text}", tool_call_id=p.tool_call_id, name=p.tool_name))
                    else:
                        out.append(Turn("user", text))
        elif isinstance(m, ModelResponse):
            text = "".join(p.content for p in m.parts if isinstance(p, TextPart))
            calls = [ToolCall(p.tool_call_id, p.tool_name, p.args_as_dict(), dict(p.provider_details or {}))
                     for p in m.parts if isinstance(p, ToolCallPart)]
            out.append(Turn("assistant", text, calls))
    return out


def _messages(turns: list[Turn]) -> list[ModelMessage]:
    """Our neutral turns back into Pydantic AI's history (to continue a paused run)."""
    out: list[ModelMessage] = []
    parts: list = []
    for t in turns:
        if t.role == "assistant":
            if parts:
                out.append(ModelRequest(parts=parts))
                parts = []
            body: list = [TextPart(t.text)] if t.text else []
            body += [ToolCallPart(c.name, c.args, tool_call_id=c.id, provider_details=c.meta or None) for c in t.tool_calls]
            out.append(ModelResponse(parts=body or [TextPart("")]))
        elif t.role == "tool":
            parts.append(ToolReturnPart(t.name, t.text, tool_call_id=t.tool_call_id))
        else:
            parts.append(UserPromptPart(t.text))
    if parts:
        out.append(ModelRequest(parts=parts))
    return out


def turns_to_json(turns: list[Turn]) -> list[dict]:
    return [asdict(t) for t in turns]


def turns_from_json(data: list[dict]) -> list[Turn]:
    return [Turn(d["role"], d.get("text", ""), [ToolCall(**c) for c in d.get("tool_calls") or []],
                 d.get("tool_call_id", ""), d.get("name", "")) for d in data]


async def run_loop(llm: LLM, loop: Loop) -> Outcome:
    """THINK ⇄ GATES ⇄ ACT until the model answers. A Halt stops it: "loop" / "stopped" end the run; "budget" /
    "continue" either pause it (loop.pause_on_budget: outcome.paused holds the conversation, see resume_turns) or wrap
    up at once with what was found."""
    outcome = Outcome(text="")
    seen: list[Turn] = []                 # the conversation as the model last saw it
    specs = [ToolSpec(n, d, s) for n, d, s in loop.tools]

    async def think(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        turns = _turns(messages)
        if loop.compact is not None:          # working memory: shorten a long run (may raise Halt("budget"))
            turns = await loop.compact(turns)
        seen[:] = turns
        reply = await llm.chat(with_notes(turns, loop), tools=specs, system=info.instructions or loop.system,
                               effort=loop.effort)
        _count(outcome, loop, reply)
        parts: list = [TextPart(reply.text)] if reply.text else []
        parts += [ToolCallPart(c.name, c.args, tool_call_id=c.id, provider_details=c.meta or None) for c in reply.tool_calls]
        seen.append(Turn("assistant", reply.text, list(reply.tool_calls)))
        return ModelResponse(parts=parts, model_name=reply.model,
                             usage=RequestUsage(input_tokens=int(reply.usage.get("in", 0)),
                                                output_tokens=int(reply.usage.get("out", 0))))

    done: dict[str, str] = {}             # results of tools that ran, by name + arguments

    def make_tool(name: str, description: str, schema: dict) -> Tool:
        async def run_tool(ctx, **kwargs) -> str:
            # the call's own id goes along: a decision made later (approval, Continue) lands in exactly this slot
            result = await loop.act(name, kwargs, ctx.tool_call_id or "")
            done[name + json.dumps(kwargs, sort_keys=True, default=str)] = result
            return result
        return Tool.from_schema(run_tool, name=name, description=description, json_schema=schema, takes_ctx=True)

    agent = Agent(FunctionModel(think, model_name="max"), instructions=loop.system,
                  tools=[make_tool(*t) for t in loop.tools], retries=2)
    if loop.check_answer is not None:
        @agent.output_validator
        async def _check(output: str) -> str:      # async: a plain function would run in another thread (SQLite)
            reminder = loop.check_answer(str(output or ""))
            if reminder:
                raise ModelRetry(reminder)
            return output
    history = _messages(loop.resume) if loop.resume else None
    prompt = CONTINUE_NOTE if loop.resume else loop.prompt
    try:
        result = await agent.run(prompt, message_history=history,
                                 usage_limits=UsageLimits(request_limit=loop.max_requests))
        outcome.text = str(result.output or "")
        return outcome
    except Halt as h:
        outcome.halted, outcome.halt_message = h.reason, str(h)
        if h.reason not in ("budget", "continue", "approval"):
            return outcome
    except UsageLimitExceeded:
        outcome.halted = "budget"

    turns = _close_open_calls(list(seen), done)
    if loop.pause_on_budget or outcome.halted == "approval":    # an approval always waits (also in a test run)
        outcome.paused = turns
        return outcome
    return await wrap_up(llm, loop, turns, outcome)


def _close_open_calls(turns: list[Turn], done: dict[str, str]) -> list[Turn]:
    """The last round of tool calls gets its results: what ran before the stop keeps its result; the rest 'not run'."""
    last = turns[-1] if turns and turns[-1].role == "assistant" else None
    answered = {t.tool_call_id for t in turns if t.role == "tool"}
    if last:
        for c in last.tool_calls:
            if c.id not in answered:
                result = done.get(c.name + json.dumps(c.args, sort_keys=True, default=str), NOT_RUN)
                turns.append(Turn("tool", result, tool_call_id=c.id, name=c.name))
    return turns


async def wrap_up(llm: LLM, loop: Loop, turns: list[Turn], outcome: Outcome | None = None) -> Outcome:
    """One last model call without tools: answer with what was found so far."""
    outcome = outcome or Outcome(text="", halted="budget")
    specs = [ToolSpec(n, d, s) for n, d, s in loop.tools]
    reply = await llm.chat(with_notes(turns, loop) + [Turn("user", WRAP_UP)], tools=specs, system=loop.system,
                           effort=loop.effort, no_calls=True)
    _count(outcome, loop, reply)
    outcome.text = reply.text
    return outcome


def with_notes(turns: list[Turn], loop: Loop) -> list[Turn]:
    """The turns as sent: the notepad last (recency), the history itself unchanged."""
    text = loop.notes() if loop.notes is not None else ""
    return turns + [Turn("user", text)] if text else turns


def _count(outcome: Outcome, loop: Loop, reply) -> None:
    outcome.model_calls += 1
    outcome.usage.append({"model": reply.model, **reply.usage})
    if loop.on_model:
        loop.on_model(reply.ms, {"model": reply.model, **reply.usage})
