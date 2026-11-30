"""
The agent loop: THINK ⇄ GATES ⇄ ACT (04-agent-design.md section 11). THE ONLY FILE THAT KNOWS PYDANTIC AI.

Everything it needs comes in as plain Python, so LangGraph (or a hand-written loop) can replace this file:

  outcome = await run_loop(llm, Loop(system=..., prompt=..., tools=[(name, description, schema)], act=act,
                                     effort="low", max_requests=20))

`act(name, args) -> str` runs the gates and the tool (max/agent/service.py). It may raise Halt to stop the loop
(budget used up, loop guard, Stop). After a Halt for "budget" the model is asked once more, without tools, to answer
with what it found so far (Step 6 turns this into the Continue card).

The model is reached through max/llm (LLM.chat): Pydantic AI talks to it via a FunctionModel adapter, so the AI
usage meter, time limits, retries and the backup model work exactly as for every other AI call, on any provider.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from pydantic_ai import Agent, Tool, UsageLimits
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import (ModelMessage, ModelRequest, ModelResponse, RetryPromptPart, TextPart, ToolCallPart,
                                  ToolReturnPart, UserPromptPart)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

from max.llm import LLM, ToolCall, ToolSpec, Turn

log = logging.getLogger("max.agent")

WRAP_UP = ("Stop using tools now ({reason}). Answer the question with what you have found so far, cite the sources "
           "you used, say clearly what is still missing, and end with the STATUS line.")


class Halt(Exception):
    """Raised by `act` to end the loop. reason: budget | loop | stopped."""

    def __init__(self, reason: str, message: str = ""):
        super().__init__(message or reason)
        self.reason = reason


@dataclass
class Loop:
    system: str
    prompt: str
    tools: list[tuple[str, str, dict]]
    act: Callable[[str, dict], Awaitable[str]]
    effort: str | None = None
    max_requests: int = 20            # a backstop; the real budget is enforced by `act`
    on_model: Callable[[int, dict], None] | None = None   # called after each model reply (ms, usage) for the audit


@dataclass
class Outcome:
    text: str
    halted: str | None = None         # None, or the Halt reason
    halt_message: str = ""
    model_calls: int = 0
    usage: list[dict] = field(default_factory=list)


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


async def run_loop(llm: LLM, loop: Loop) -> Outcome:
    outcome = Outcome(text="")
    seen: list[Turn] = []                 # the conversation as the model last saw it (for the wrap-up)
    specs = [ToolSpec(n, d, s) for n, d, s in loop.tools]

    async def think(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        turns = _turns(messages)
        seen[:] = turns
        reply = await llm.chat(turns, tools=specs, system=info.instructions or loop.system, effort=loop.effort)
        outcome.model_calls += 1
        outcome.usage.append({"model": reply.model, **reply.usage})
        if loop.on_model:
            loop.on_model(reply.ms, {"model": reply.model, **reply.usage})
        parts: list = [TextPart(reply.text)] if reply.text else []
        parts += [ToolCallPart(c.name, c.args, tool_call_id=c.id, provider_details=c.meta or None) for c in reply.tool_calls]
        seen.append(Turn("assistant", reply.text, list(reply.tool_calls)))
        return ModelResponse(parts=parts, model_name=reply.model,
                             usage=RequestUsage(input_tokens=int(reply.usage.get("in", 0)),
                                                output_tokens=int(reply.usage.get("out", 0))))

    done: dict[str, str] = {}             # results of tools that ran, by name + arguments (for the wrap-up)

    def make_tool(name: str, description: str, schema: dict) -> Tool:
        async def run_tool(**kwargs) -> str:
            result = await loop.act(name, kwargs)
            done[name + json.dumps(kwargs, sort_keys=True, default=str)] = result
            return result
        return Tool.from_schema(run_tool, name=name, description=description, json_schema=schema)

    agent = Agent(FunctionModel(think, model_name="max"), instructions=loop.system,
                  tools=[make_tool(*t) for t in loop.tools], retries=2)
    try:
        result = await agent.run(loop.prompt, usage_limits=UsageLimits(request_limit=loop.max_requests))
        outcome.text = str(result.output or "")
        return outcome
    except Halt as h:
        outcome.halted, outcome.halt_message = h.reason, str(h)
        if h.reason != "budget":
            return outcome
        reason = "the step, time or cost budget for this question is used up"
    except UsageLimitExceeded:
        outcome.halted, reason = "budget", "the step budget for this question is used up"

    # Wrap up: the open tool calls get their result if they ran before the stop, else "not run"; then one last
    # model call without tools.
    turns = list(seen)
    last = turns[-1] if turns and turns[-1].role == "assistant" else None
    answered = {t.tool_call_id for t in turns if t.role == "tool"}
    if last:
        for c in last.tool_calls:
            if c.id not in answered:
                result = done.get(c.name + json.dumps(c.args, sort_keys=True, default=str),
                                  "Not run: the budget is used up.")
                turns.append(Turn("tool", result, tool_call_id=c.id, name=c.name))
    turns.append(Turn("user", WRAP_UP.format(reason=reason)))
    reply = await llm.chat(turns, tools=specs, system=loop.system, effort=loop.effort, no_calls=True)
    outcome.model_calls += 1
    outcome.usage.append({"model": reply.model, **reply.usage})
    if loop.on_model:
        loop.on_model(reply.ms, {"model": reply.model, **reply.usage})
    outcome.text = reply.text
    return outcome
