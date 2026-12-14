"""
Max's voice (Step 12b): text -> speech from the local voice server (voice/server.py, Kokoro on this PC or the
company server). Local, so not metered.

  voice = Voice(VOICE_URL, VOICE_NAME, timeout_s)    timeout_s: seconds, or a function giving the live setting
  pcm = await voice.speak("The launch is on Monday.")   PCM16 mono 16 kHz, without the WAV header

Any problem (server down, no model files: 503, time-out, not 16 kHz mono PCM16) raises VoiceError: the caller falls
back to the chat answer only.
"""

from __future__ import annotations

import io
import wave
from typing import Callable

import httpx

RATE = 16000          # the call audio format (16 kHz mono PCM16), not a setting


class VoiceError(Exception):
    pass


class Voice:
    def __init__(self, url: str, name: str, timeout_s: float | Callable[[], float], *,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.url, self.name, self.timeout_s, self.transport = url.rstrip("/"), name, timeout_s, transport

    async def speak(self, text: str) -> bytes:
        timeout = self.timeout_s() if callable(self.timeout_s) else self.timeout_s
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=self.transport) as client:
                r = await client.post(f"{self.url}/speak", json={"text": text, "voice": self.name})
        except (httpx.HTTPError, OSError) as e:
            raise VoiceError(f"voice server unreachable ({type(e).__name__})") from e
        if r.status_code != 200:
            raise VoiceError(f"voice server said {r.status_code}")
        try:
            with wave.open(io.BytesIO(r.content), "rb") as w:
                if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
                    raise VoiceError(f"voice server sent {w.getframerate()} Hz, {w.getnchannels()} channel(s), "
                                     f"{8 * w.getsampwidth()} bit (expected 16 kHz mono 16 bit)")
                pcm = w.readframes(w.getnframes())
        except (wave.Error, EOFError) as e:
            raise VoiceError("voice server sent no WAV audio") from e
        if not pcm:
            raise VoiceError("voice server sent empty audio")
        return pcm
