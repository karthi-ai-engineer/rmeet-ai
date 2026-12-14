"""
The voice detector: is someone talking in this bit of audio? Silero VAD v5 as an ONNX file, run with onnxruntime
only (no torch). One model session for all calls (1 thread); each speaker has their own small state.

  detector = load_detector()            None (and a log line) when the model file is missing: Max then hears nothing
  voice = detector.voice()              one per speaker
  p = voice.probability(pcm16_frame)    0..1, for the latest complete 32 ms window

Silero v5 wants 512-sample windows (16 kHz) with the previous window's last 64 samples in front, a state (2, 1, 128)
carried from window to window, and the rate as int64. The call sends 20 ms frames (320 samples), so frames are
re-buffered here. Tests use a fake detector (the Detector protocol); the model file is not in git
(voice/models/silero_vad.onnx, fetched by `run.py models`).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Protocol

import numpy as np

log = logging.getLogger("max.calls")

MODEL_FILE = Path(__file__).resolve().parents[2] / "voice" / "models" / "silero_vad.onnx"
RATE = 16000
WINDOW = 512        # samples per model step (32 ms)
CONTEXT = 64        # samples of the previous window put in front of each window


class Voice(Protocol):
    def probability(self, pcm16: bytes) -> float:
        """Speech probability (0..1) of the latest complete window, after adding this audio."""
        ...


class Detector(Protocol):
    def voice(self) -> Voice:
        """A fresh detector state for one speaker."""
        ...


class SileroVoice:
    """One speaker's detector state."""

    def __init__(self, session):
        self.session = session
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        self.context = np.zeros(CONTEXT, dtype=np.float32)
        self.buffer = np.zeros(0, dtype=np.float32)
        self.last = 0.0

    def probability(self, pcm16: bytes) -> float:
        samples = np.frombuffer(pcm16[: len(pcm16) - len(pcm16) % 2], dtype="<i2").astype(np.float32) / 32768.0
        self.buffer = np.concatenate((self.buffer, samples))
        while len(self.buffer) >= WINDOW:
            window, self.buffer = self.buffer[:WINDOW], self.buffer[WINDOW:]
            x = np.concatenate((self.context, window))[np.newaxis, :]
            out, self.state = self.session.run(None, {"input": x, "state": self.state,
                                                      "sr": np.array(RATE, dtype=np.int64)})
            self.context = x[0, -CONTEXT:]
            self.last = float(np.asarray(out).reshape(-1)[0])
        return self.last


class Silero:
    def __init__(self, path: Path):
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])

    def voice(self) -> SileroVoice:
        return SileroVoice(self.session)


def load_detector(path: Path | str = MODEL_FILE) -> Silero | None:
    """The voice detector, or None (logged) when the model file is missing or broken."""
    path = Path(path)
    if not path.exists():
        log.warning("voice detector model missing (%s): Max can join calls but hears nothing. "
                    "Run: python run.py models", path)
        return None
    try:
        return Silero(path)
    except Exception as e:                    # a broken or wrong file: never crash Max
        log.error("voice detector could not load (%s: %s): Max hears nothing in calls", path.name, type(e).__name__)
        return None
