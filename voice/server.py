"""
The local voice server (Step 12): text to speech on this PC with Kokoro (ONNX, CPU). Port VOICE_PORT (8400), this PC
only. `python run.py start` starts it; without model files it still runs and says so (Max then answers in the chat
only, the simulator's people stay silent).

  GET  /health                 {"ok": true, "model": true/false}   model = the model files are there (and loadable)
  GET  /voices                 {"voices": [...], "default": "af_heart"}   503 without model files
  POST /speak {"text","voice"} audio/wav, 16 kHz mono PCM16 (the call's audio format); 503 without model files,
                               400 for an unknown voice, 415 for a body that is not JSON

The model is loaded on the first request that needs it (a start without model files stays fast), and only one
sentence is made at a time (a predictable CPU load). Nothing is written to disk. Model files: voice/models/
(VOICE_MODELS_DIR may point elsewhere, e.g. for tests): kokoro-v1.0.onnx, voices-v1.0.bin (`python run.py models`).
This program knows nothing of Max or the simulator.
"""

from __future__ import annotations

import asyncio
import io
import os
import time
import wave
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
MODEL_FILE, VOICES_FILE = "kokoro-v1.0.onnx", "voices-v1.0.bin"
DEFAULT_VOICE = "af_heart"          # Max's voice
RATE = 16_000                        # the call's audio: 16 kHz mono PCM16


def models_dir() -> Path:
    return Path(os.environ.get("VOICE_MODELS_DIR") or HERE / "models")


class Engine:
    """Kokoro, loaded when first needed. `create` runs in a worker thread (never two at once: the app's lock)."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.kokoro = None
        self.failed: str | None = None   # loading failed once: why (then model = false until restart)

    def available(self) -> bool:
        return self.failed is None and (self.folder / MODEL_FILE).is_file() and (self.folder / VOICES_FILE).is_file()

    def load(self) -> None:
        if self.kokoro is not None:
            return
        from kokoro_onnx import Kokoro

        t = time.perf_counter()
        try:
            self.kokoro = Kokoro(str(self.folder / MODEL_FILE), str(self.folder / VOICES_FILE))
        except Exception as e:  # a broken file: say so, keep running
            self.failed = f"{type(e).__name__}: {e}"
            raise
        print(f"voice: Kokoro ready in {time.perf_counter() - t:.1f} s", flush=True)

    def voices(self) -> list[str]:
        self.load()
        return sorted(self.kokoro.get_voices())

    def create(self, text: str, voice: str):
        """(samples float32 -1..1, sample rate)."""
        self.load()
        return self.kokoro.create(text, voice=voice, speed=1.0, lang="en-us")


def to_wav_16k(samples, rate: int) -> bytes:
    """Kokoro's audio (24 kHz float) as the call's format: 16 kHz mono PCM16 WAV."""
    import numpy as np

    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    if rate != RATE:
        from math import gcd

        from scipy.signal import resample_poly

        g = gcd(RATE, rate)
        x = resample_poly(x, RATE // g, rate // g)          # 24 kHz: (2, 3)
    pcm = (np.clip(x, -1.0, 1.0) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return buf.getvalue()


class Speak(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    voice: str = DEFAULT_VOICE


NO_MODEL = "no voice model files (python run.py models)"


def create_app(folder: Path | None = None) -> FastAPI:
    app = FastAPI(title="Max voice")
    app.state.engine = Engine(folder or models_dir())
    lock = asyncio.Lock()                # one synthesis at a time

    @app.middleware("http")
    async def json_only(request, call_next):
        """POSTs must be JSON: a web page can make "simple" cross-site form posts without asking first."""
        if request.method in ("POST", "PUT", "PATCH") and                 not request.headers.get("content-type", "").lower().startswith("application/json"):
            return JSONResponse({"detail": "send JSON (Content-Type: application/json)"}, status_code=415)
        return await call_next(request)

    def engine() -> Engine:
        eng = app.state.engine
        if not eng.available():
            raise HTTPException(503, NO_MODEL if eng.failed is None else f"voice model failed to load: {eng.failed}")
        return eng

    async def run(fn, *args):
        async with lock:
            try:
                return await asyncio.to_thread(fn, *args)
            except HTTPException:
                raise
            except Exception as e:
                if not app.state.engine.available():
                    raise HTTPException(503, f"voice model failed to load: {app.state.engine.failed}")
                raise HTTPException(500, f"speaking failed: {type(e).__name__}")

    @app.get("/health")
    async def health():
        return {"ok": True, "model": app.state.engine.available()}

    @app.get("/voices")
    async def voices():
        eng = engine()
        return {"voices": await run(eng.voices), "default": DEFAULT_VOICE}

    @app.post("/speak")
    async def speak(body: Speak):
        eng = engine()
        text = body.text.strip()
        if not text:
            raise HTTPException(400, "text is empty")
        if body.voice not in await run(eng.voices):
            raise HTTPException(400, f"unknown voice {body.voice!r}")
        t = time.perf_counter()
        samples, rate = await run(eng.create, text, body.voice)
        wav = await asyncio.to_thread(to_wav_16k, samples, rate)
        secs = (len(wav) - 44) / (2 * RATE)
        print(f"voice: {body.voice} {secs:.1f} s of audio in {time.perf_counter() - t:.2f} s", flush=True)  # never the text
        return Response(wav, media_type="audio/wav")

    return app


def main() -> None:
    import uvicorn

    port = int(os.environ.get("VOICE_PORT", "8400"))
    app = create_app()
    if not app.state.engine.available():
        print(f"voice: {NO_MODEL}; running without a voice", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
