"""
OpenAI-style backend: any server that speaks the OpenAI chat-completions format.
Used for the company Qwen gateway (vLLM), other open models on our own servers, and Gemini's OpenAI door.
Hearing (Step 12) uses the standard POST /audio/transcriptions.
Plain httpx (no provider SDK); errors become the same BackendError kinds as the Gemini backend.
"""

from __future__ import annotations

import base64
import io
import json
import uuid
import wave

import httpx

from .backend import BackendError, Result, ToolCall, ToolSpec, Turn


def _message(resp: httpx.Response) -> str:
    """The error text a server sent (Gemini's door wraps it in a list). Never contains our key."""
    try:
        body = resp.json()
    except ValueError:
        return resp.text
    if isinstance(body, list) and body:
        body = body[0]
    if isinstance(body, dict):
        err = body.get("error", body)
        if isinstance(err, dict):
            return str(err.get("message") or err.get("status") or "")
        return str(err)
    return ""


def _retry_after(resp: httpx.Response) -> float | None:
    value = resp.headers.get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


def convert(resp: httpx.Response, secret: str | None) -> BackendError:
    code = resp.status_code
    note = _message(resp)
    if secret:
        note = note.replace(secret, "***")    # hide the key first, then shorten (never cut a key in half)
    note = note[:200]
    if code == 429:
        return BackendError("rate_limit", code, _retry_after(resp), note)
    if code in (401, 403) or (code == 400 and "api key" in note.lower()):
        return BackendError("auth", code, note=note)
    if code == 404:
        return BackendError("not_found", code, note=note)
    if code in (408, 504):
        return BackendError("timeout", code, note=note)
    if code >= 500:
        return BackendError("server", code, note=note)
    return BackendError("bad_request", code, note=note)


def _count(d, key) -> int:
    try:
        return max(0, int((d or {}).get(key) or 0)) if isinstance(d, dict) else 0
    except (TypeError, ValueError):
        return 0


def usage_from(u: dict | None) -> dict:
    """Token counts in the meter's format. In the OpenAI format completion_tokens already INCLUDES reasoning
    tokens, so they are split out here (the meter adds out + think: counting them twice would over-bill)."""
    u = u if isinstance(u, dict) else {}
    think = _count(u.get("completion_tokens_details"), "reasoning_tokens")
    return {"in": _count(u, "prompt_tokens"), "out": max(0, _count(u, "completion_tokens") - think),
            "think": think, "cached": _count(u.get("prompt_tokens_details"), "cached_tokens"),
            "audio_in": _count(u.get("prompt_tokens_details"), "audio_tokens")}


def _text(content) -> str:
    """content is a string, or (allowed in the OpenAI format) a list of parts like {"type": "text", "text": ...}."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return str(content)


def wav_seconds(wav: bytes) -> float:
    """Length of a WAV file in seconds (0 if it can't be read)."""
    try:
        with wave.open(io.BytesIO(wav)) as w:
            return round(w.getnframes() / float(w.getframerate()), 2)
    except (wave.Error, EOFError, ZeroDivisionError):
        return 0.0


def chat_messages(turns: list[Turn], system: str | None) -> list[dict]:
    """Our neutral turns in the OpenAI chat format."""
    out: list[dict] = [{"role": "system", "content": system}] if system else []
    for t in turns:
        if t.role == "tool":
            out.append({"role": "tool", "tool_call_id": t.tool_call_id, "content": t.text})
        elif t.role == "assistant":
            m: dict = {"role": "assistant", "content": t.text or None}
            if t.tool_calls:
                m["tool_calls"] = [{"id": c.id, "type": "function",
                                    "function": {"name": c.name, "arguments": json.dumps(c.args, ensure_ascii=False)}}
                                   for c in t.tool_calls]
            out.append(m)
        else:
            out.append({"role": "user", "content": t.text})
    return out


def read_tool_calls(message: dict) -> list[ToolCall]:
    """Tool calls from an OpenAI-format answer. Arguments the model wrote as broken JSON reach the tool as
    {"_bad_arguments": text}, so the tool can say so (and the model can fix it) instead of the run failing."""
    calls = []
    for c in message.get("tool_calls") or []:
        fn = c.get("function") or {}
        raw = fn.get("arguments") or "{}"
        try:
            args = json.loads(raw) if isinstance(raw, str) else dict(raw)
            if not isinstance(args, dict):
                args = {"_bad_arguments": str(raw)[:500]}
        except (ValueError, TypeError):
            args = {"_bad_arguments": str(raw)[:500]}
        calls.append(ToolCall(id=c.get("id") or f"max-{uuid.uuid4().hex[:12]}", name=fn.get("name") or "", args=args))
    return calls


class OpenAICompatBackend:
    def __init__(self, base_url: str, api_key: str | None = None, extra_body: dict | None = None,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or None
        self.extra_body = dict(extra_body or {})
        self.transport = transport          # tests pass a fake server here

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def _client(self, timeout_s: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout_s, transport=self.transport, headers=self._headers())

    async def generate(self, model: str, prompt: str, system: str | None,
                       max_output_tokens: int | None, timeout_s: float, images=None) -> Result:
        user: str | list = prompt
        if images:  # the OpenAI format: text part + one image part per picture (as a data URL)
            user = [{"type": "text", "text": prompt}] + [
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode()}"}}
                for data, mime in images]
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
        body = {"model": model, "messages": messages, **self.extra_body}
        if max_output_tokens:
            body["max_tokens"] = max_output_tokens
        try:
            async with self._client(timeout_s) as client:
                resp = await client.post(f"{self.base_url}/chat/completions", json=body)
        except httpx.TimeoutException:
            raise BackendError("timeout") from None
        except httpx.HTTPError as e:
            raise BackendError("network", note=type(e).__name__) from None
        except Exception as e:  # bad address, odd library errors: never escape as-is
            raise BackendError("unexpected", note=type(e).__name__) from None
        if resp.status_code != 200:
            raise convert(resp, self.api_key)
        try:
            data = resp.json()
            message = data["choices"][0]["message"]
            text = _text(message.get("content"))
        except Exception:
            raise BackendError("unexpected", 200, note="answer was not in the OpenAI chat format") from None
        return Result(text=text, usage=usage_from(data.get("usage")))

    async def chat(self, model: str, turns: list[Turn], system: str | None, tools: list[ToolSpec],
                   max_output_tokens: int | None, timeout_s: float, effort: str | None = None,
                   no_calls: bool = False) -> Result:
        body: dict = {"model": model, "messages": chat_messages(turns, system), **self.extra_body}
        if tools:
            body["tools"] = [{"type": "function", "function": {"name": t.name, "description": t.description,
                                                               "parameters": t.parameters}} for t in tools]
            if no_calls:
                body["tool_choice"] = "none"
        if max_output_tokens:
            body["max_tokens"] = max_output_tokens
        # `effort` is not sent: servers differ (vLLM / Qwen use enable_thinking, set in LLM_EXTRA_BODY)
        data = await self._post("/chat/completions", timeout_s, json=body)
        try:
            message = data["choices"][0]["message"]
            text = _text(message.get("content"))
            calls = read_tool_calls(message)
        except Exception:
            raise BackendError("unexpected", 200, note="answer was not in the OpenAI chat format") from None
        return Result(text=text, usage=usage_from(data.get("usage")), tool_calls=calls)

    async def transcribe(self, wav: bytes, prompt: str, model: str, timeout_s: float) -> Result:
        """The standard speech-to-text endpoint (multipart form). Billed by audio time: usage = seconds of audio
        (the meter prices them with [calls] transcribe_usd_per_min). No extra_body here (chat completions only)."""
        data = await self._post("/audio/transcriptions", timeout_s, data={"model": model, "prompt": prompt},
                                files={"file": ("audio.wav", wav, "audio/wav")})
        text = data.get("text") if isinstance(data, dict) else None
        if not isinstance(text, str):
            raise BackendError("unexpected", 200, note="answer was not in the OpenAI transcription format")
        return Result(text=text, usage={"audio_s": wav_seconds(wav)})

    async def _post(self, path: str, timeout_s: float, **request) -> dict:
        """POST (json=... or data=/files=...); the answer as JSON, errors as BackendError."""
        try:
            async with self._client(timeout_s) as client:
                resp = await client.post(f"{self.base_url}{path}", **request)
        except httpx.TimeoutException:
            raise BackendError("timeout") from None
        except httpx.HTTPError as e:
            raise BackendError("network", note=type(e).__name__) from None
        except Exception as e:  # bad address, odd library errors: never escape as-is
            raise BackendError("unexpected", note=type(e).__name__) from None
        if resp.status_code != 200:
            raise convert(resp, self.api_key)
        try:
            return resp.json()
        except ValueError:
            raise BackendError("unexpected", 200, note="answer was not JSON") from None

    async def embed(self, model: str, texts: list[str], timeout_s: float, kind: str = "document"):
        try:
            async with self._client(timeout_s) as client:
                resp = await client.post(f"{self.base_url}/embeddings", json={"model": model, "input": texts})
        except httpx.TimeoutException:
            raise BackendError("timeout") from None
        except httpx.HTTPError as e:
            raise BackendError("network", note=type(e).__name__) from None
        except Exception as e:
            raise BackendError("unexpected", note=type(e).__name__) from None
        if resp.status_code != 200:
            raise convert(resp, self.api_key)
        try:
            data = resp.json()
            rows = sorted(data["data"], key=lambda d: d.get("index", 0))
            vectors = [list(map(float, r["embedding"])) for r in rows]
        except Exception:
            raise BackendError("unexpected", 200, note="answer was not in the OpenAI embeddings format") from None
        if len(vectors) != len(texts):
            raise BackendError("unexpected", 200, note=f"{len(vectors)} vectors for {len(texts)} texts")
        return vectors, {"in": _count(data.get("usage"), "prompt_tokens")}

    async def model_listed(self, model: str) -> bool:
        """Does the server offer this model? (used by the live check)"""
        async with self._client(15) as client:
            resp = await client.get(f"{self.base_url}/models")
        if resp.status_code != 200:
            raise convert(resp, self.api_key)
        ids = {str(m.get("id", "")) for m in resp.json().get("data", [])}
        return model in ids or f"models/{model}" in ids
