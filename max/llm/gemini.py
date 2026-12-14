"""Gemini backend: the official google-genai SDK, with its errors turned into our BackendError."""

from __future__ import annotations

import base64
import re
import uuid

import httpx
from google import genai
from google.genai import errors, types

from .backend import BackendError, Result, ToolCall, ToolSpec, Turn

try:  # the SDK may use httpx or its fork httpx2, depending on what is installed
    import httpx2
    _HTTP_ERRORS: tuple = (httpx.HTTPError, httpx2.HTTPError)
    _TIMEOUTS: tuple = (httpx.TimeoutException, httpx2.TimeoutException)
except ImportError:
    _HTTP_ERRORS = (httpx.HTTPError,)
    _TIMEOUTS = (httpx.TimeoutException,)


def usage_from(meta) -> dict:
    """Token counts from Gemini's usage_metadata, in the meter's format."""
    if meta is None:
        return {}
    audio = sum((d.token_count or 0) for d in (meta.prompt_tokens_details or [])
                if str(getattr(d.modality, "value", d.modality)).upper() == "AUDIO")
    return {"in": meta.prompt_token_count or 0, "out": meta.candidates_token_count or 0,
            "think": meta.thoughts_token_count or 0, "cached": meta.cached_content_token_count or 0,
            "audio_in": audio}


def retry_after_from(details) -> float | None:
    """Google puts the wait time in error.details[].retryDelay, e.g. '31s' or '1.5s'."""
    try:
        err = details.get("error", details) if isinstance(details, dict) else {}
        for d in err.get("details", []) or []:
            delay = d.get("retryDelay") if isinstance(d, dict) else None
            if delay:
                m = re.fullmatch(r"\s*([\d.]+)s\s*", str(delay))
                if m:
                    return float(m.group(1))
    except (AttributeError, TypeError, ValueError):
        pass
    return None


def _bad_key(e: errors.APIError) -> bool:
    """Gemini answers a wrong key with 400 INVALID_ARGUMENT + reason API_KEY_INVALID (checked 25 Nov 2026)."""
    return "API_KEY_INVALID" in str(e.details) or "API key not valid" in (e.message or "")


def convert(e: errors.APIError) -> BackendError:
    code = e.code or 0
    note = (e.message or e.status or "")[:200]
    if code == 429:
        return BackendError("rate_limit", code, retry_after_from(e.details), note)
    if code in (401, 403) or (code == 400 and _bad_key(e)):
        return BackendError("auth", code, note=note)
    if code == 404:
        return BackendError("not_found", code, note=note)
    if code == 408 or code == 504:
        return BackendError("timeout", code, note=note)
    if code >= 500:
        return BackendError("server", code, note=note)
    return BackendError("bad_request", code, note=note)


def contents(prompt: str, images: list[tuple[bytes, str]] | None):
    """What goes to Gemini: the text alone, or the pictures followed by the text."""
    if not images:
        return prompt
    return [*(types.Part.from_bytes(data=data, mime_type=mime) for data, mime in images), prompt]


def embed_contents(texts: list[str]) -> list:
    """Each text as its own content: multimodal embedding models (gemini-embedding-2) treat a plain list of
    strings as ONE input and return one vector (found 30 Nov 2026)."""
    return [types.Content(parts=[types.Part(text=t)]) for t in texts]


# Gemini 3 models sign their tool calls ("thought signature") and want the signature back with the conversation.
# A call without one (e.g. one the backup model made) gets Google's documented placeholder instead.
NO_SIGNATURE = b"skip_thought_signature_validator"
OWN_ID = "max-"          # ids we made up for calls Gemini sent without one (never sent back to Gemini)
EFFORT = {"off": "MINIMAL", "minimal": "MINIMAL", "low": "LOW", "medium": "MEDIUM", "high": "HIGH"}

# Gemini refuses a request deadline under 10 s ("Minimum allowed deadline is 10s", found 8 Dec 2026: every call
# sentence failed with hear_timeout_s = 5). The real, shorter limit is kept by max/llm/client.py (asyncio.wait_for
# around every call), so the request itself may get the minimum.
MIN_DEADLINE_S = 10.0


def _http(timeout_s: float) -> types.HttpOptions:
    return types.HttpOptions(timeout=int(max(timeout_s, MIN_DEADLINE_S) * 1000))


def _their_id(call_id: str) -> str | None:
    return None if not call_id or call_id.startswith(OWN_ID) else call_id


def chat_contents(turns: list[Turn]) -> list:
    """Our neutral turns as Gemini contents. Tool results that follow each other go into ONE user content (Gemini
    wants all answers to a set of parallel calls together)."""
    out: list = []
    results_at = -1                      # index of the content collecting the latest run of tool results
    for t in turns:
        if t.role == "tool":
            part = types.Part(function_response=types.FunctionResponse(id=_their_id(t.tool_call_id), name=t.name,
                                                                       response={"result": t.text}))
            if results_at == len(out) - 1 and results_at >= 0:
                out[-1].parts.append(part)
            else:
                out.append(types.Content(role="user", parts=[part]))
                results_at = len(out) - 1
        elif t.role == "assistant":
            parts = [types.Part(text=t.text)] if t.text else []
            for n, c in enumerate(t.tool_calls):
                sig = c.meta.get("gemini_signature")
                signature = base64.b64decode(sig) if sig else (NO_SIGNATURE if n == 0 else None)
                parts.append(types.Part(function_call=types.FunctionCall(id=_their_id(c.id), name=c.name, args=c.args),
                                        thought_signature=signature))
            out.append(types.Content(role="model", parts=parts or [types.Part(text="")]))
        else:
            out.append(types.Content(role="user", parts=[types.Part(text=t.text)]))
    return out


def read_reply(resp) -> tuple[str, list[ToolCall]]:
    """The answer text (thoughts left out) and the tool calls, from a Gemini response."""
    texts, calls = [], []
    cands = resp.candidates or []
    parts = (cands[0].content.parts if cands and cands[0].content else None) or []
    for n, part in enumerate(parts):
        if part.function_call is not None:
            fc = part.function_call
            meta = {"gemini_signature": base64.b64encode(part.thought_signature).decode()} if part.thought_signature else {}
            calls.append(ToolCall(id=fc.id or f"{OWN_ID}{uuid.uuid4().hex[:12]}", name=fc.name or "", args=dict(fc.args or {}), meta=meta))
        elif part.text and not part.thought:
            texts.append(part.text)
    return "".join(texts), calls


async def _call(coro):
    """Run an SDK call; its errors become our BackendError."""
    try:
        return await coro
    except errors.APIError as e:
        raise convert(e) from None
    except _TIMEOUTS:
        raise BackendError("timeout") from None
    except _HTTP_ERRORS as e:
        raise BackendError("network", note=type(e).__name__) from None
    except Exception as e:  # anything else from the SDK (odd responses, bad URLs): never escape as-is
        raise BackendError("unexpected", note=type(e).__name__) from None


class GeminiBackend:
    def __init__(self, api_key: str):
        self.client = genai.Client(api_key=api_key)

    async def generate(self, model: str, prompt: str, system: str | None,
                       max_output_tokens: int | None, timeout_s: float, images=None) -> Result:
        config = types.GenerateContentConfig(
            system_instruction=system,
            max_output_tokens=max_output_tokens,
            http_options=_http(timeout_s),
        )
        resp = await _call(self.client.aio.models.generate_content(model=model, contents=contents(prompt, images),
                                                                   config=config))
        return Result(text=resp.text or "", usage=usage_from(resp.usage_metadata))

    async def chat(self, model: str, turns: list[Turn], system: str | None, tools: list[ToolSpec],
                   max_output_tokens: int | None, timeout_s: float, effort: str | None = None,
                   no_calls: bool = False) -> Result:
        config = types.GenerateContentConfig(
            system_instruction=system,
            max_output_tokens=max_output_tokens,
            http_options=_http(timeout_s),
            tools=[types.Tool(function_declarations=[
                types.FunctionDeclaration(name=t.name, description=t.description, parameters_json_schema=t.parameters)
                for t in tools])] if tools else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="NONE"))
            if tools and no_calls else None,
            thinking_config=types.ThinkingConfig(thinking_level=EFFORT[effort]) if effort in EFFORT else None,
        )
        resp = await _call(self.client.aio.models.generate_content(model=model, contents=chat_contents(turns),
                                                                   config=config))
        text, calls = read_reply(resp)
        return Result(text=text, usage=usage_from(resp.usage_metadata), tool_calls=calls)

    async def transcribe(self, wav: bytes, prompt: str, model: str, timeout_s: float) -> Result:
        """The WAV inline, then the instructions; thinking minimal (hearing must be fast)."""
        config = types.GenerateContentConfig(
            http_options=_http(timeout_s),
            thinking_config=types.ThinkingConfig(thinking_level=EFFORT["minimal"]),
        )
        resp = await _call(self.client.aio.models.generate_content(
            model=model, contents=contents(prompt, [(wav, "audio/wav")]), config=config))
        text, _ = read_reply(resp)
        return Result(text=text, usage=usage_from(resp.usage_metadata))

    async def embed(self, model: str, texts: list[str], timeout_s: float, kind: str = "document"):
        config = types.EmbedContentConfig(http_options=_http(timeout_s))
        resp = await _call(self.client.aio.models.embed_content(model=model, contents=embed_contents(texts),
                                                                config=config))
        vectors = [list(e.values or []) for e in (resp.embeddings or [])]
        if len(vectors) != len(texts):
            raise BackendError("unexpected", 200, note=f"{len(vectors)} vectors for {len(texts)} texts")
        return vectors, {"in": sum(len(t) for t in texts) // 4}  # Gemini doesn't report tokens here: ~4 chars each

    async def model_info(self, model: str) -> dict:
        """Input/output token limits of a model (used by the live check)."""
        m = await self.client.aio.models.get(model=model)
        return {"input_tokens": m.input_token_limit, "output_tokens": m.output_token_limit}
