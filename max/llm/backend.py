"""
What every model provider must offer, so the rest of Max doesn't care which one is used.
Gemini (gemini.py) and any OpenAI-style server (openai_compat.py). Tests use a fake one.

Two ways to talk to a model:
  generate()  one prompt in, text out (summaries, pictures, small helper steps)
  chat()      a conversation with TOOLS: the model answers with text or asks for tool calls (the agent loop).
              The conversation is a list of Turns in our own neutral shape; each backend translates it.
Plus transcribe() (speech to text, hearing in calls) and embed() (meaning search).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class ToolCall:
    """The model asks to run a tool. `meta` holds provider data that must be sent back unchanged with the
    conversation (e.g. Gemini's thought signature); other providers ignore it."""
    id: str
    name: str
    args: dict
    meta: dict = field(default_factory=dict)


@dataclass
class Turn:
    """One message of a chat with tools.
    role: user (the question, or a note from Max's code) | assistant (the model: text and/or tool calls) |
          tool (a tool's result, for tool_call_id)."""
    role: str
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str = ""
    name: str = ""          # role tool: which tool answered


@dataclass
class ToolSpec:
    """A tool the model may call: name, what it does, and its inputs as a JSON schema."""
    name: str
    description: str
    parameters: dict


@dataclass
class Result:
    text: str
    usage: dict = field(default_factory=dict)  # token counts: in, out, think, cached, audio_in
    tool_calls: list[ToolCall] = field(default_factory=list)


class BackendError(Exception):
    """A model call failed.

    kind: timeout | network | rate_limit | server | bad_request | auth | not_found
    status: HTTP status (0 when there was no answer)
    retry_after: seconds the provider asked us to wait (rate limits), if it said
    """

    def __init__(self, kind: str, status: int = 0, retry_after: float | None = None, note: str = ""):
        super().__init__(f"{kind} ({status}) {note}".strip())
        self.kind, self.status, self.retry_after, self.note = kind, status, retry_after, note


Image = tuple[bytes, str]  # (file bytes, mime type), e.g. a chart picture to read


class Backend(Protocol):
    async def generate(self, model: str, prompt: str, system: str | None,
                       max_output_tokens: int | None, timeout_s: float, images: list[Image] | None = None) -> Result: ...

    async def chat(self, model: str, turns: list[Turn], system: str | None, tools: list[ToolSpec],
                   max_output_tokens: int | None, timeout_s: float, effort: str | None = None,
                   no_calls: bool = False) -> Result:
        """effort: how hard the model thinks (low | medium | high), where the model supports it.
        no_calls: the tools stay declared (the conversation mentions them) but the model must answer in text."""
        ...

    async def embed(self, model: str, texts: list[str], timeout_s: float,
                    kind: str = "document") -> tuple[list[list[float]], dict]:
        """One vector per text (same order) + usage. kind: document (to store) or query (to search with)."""
        ...

    async def transcribe(self, wav: bytes, prompt: str, model: str, timeout_s: float) -> Result:
        """Speech to text (Step 12, hearing in calls): one sentence as a WAV file (16 kHz mono PCM16) + the
        instructions. Result.text = the words (may be empty). usage: tokens, or audio_s for services that bill
        audio by time."""
        ...
