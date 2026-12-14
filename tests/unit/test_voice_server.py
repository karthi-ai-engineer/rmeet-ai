"""Step 12: the local voice server (voice/server.py). A fake Kokoro: no model files needed, fast."""

import io
import wave

import numpy as np
from fastapi.testclient import TestClient

from voice.server import create_app


def test_voice_server_health_without_models(tmp_path):
    """No model files: the server still runs, says model false, and refuses to speak with a clear 503."""
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/health").json() == {"ok": True, "model": False}
        r = c.post("/speak", json={"text": "Hello", "voice": "af_heart"})
        assert r.status_code == 503 and "run.py models" in r.json()["detail"]
        assert c.get("/voices").status_code == 503


class FakeKokoro:
    """Kokoro's shape: 24 kHz float samples. One second of a 440 Hz tone per call."""

    def __init__(self):
        self.made = []

    def available(self):
        return True

    def voices(self):
        return ["af_heart", "bm_george"]

    def create(self, text, voice):
        self.made.append((text, voice))
        t = np.arange(24_000) / 24_000
        return (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32), 24_000


def test_speak_returns_16k_wav(tmp_path):
    app = create_app(tmp_path)
    app.state.engine = fake = FakeKokoro()
    with TestClient(app) as c:
        assert c.get("/health").json()["model"] is True
        assert c.get("/voices").json() == {"voices": ["af_heart", "bm_george"], "default": "af_heart"}
        r = c.post("/speak", json={"text": "Max, when is the launch?", "voice": "bm_george"})
        assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
        with wave.open(io.BytesIO(r.content)) as w:
            assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16_000, 1, 2)
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        assert len(pcm) == 16_000                                    # 1 s at 24 kHz -> 1 s at 16 kHz
        assert 0.3 < np.abs(pcm).max() / 32767 < 0.6                 # the tone kept its loudness
        assert fake.made == [("Max, when is the launch?", "bm_george")]
        assert c.post("/speak", json={"text": "Hi", "voice": "nobody"}).status_code == 400
        assert c.post("/speak", json={"text": "", "voice": "af_heart"}).status_code == 422


def test_voice_server_binds_this_pc_only():
    """(Its imports are checked by test_boundaries: nothing of max/, teams_sim/, world/, ai_usage/.)"""
    import inspect

    import voice.server as vs

    assert 'host="127.0.0.1"' in inspect.getsource(vs.main)


def test_speak_takes_json_only(tmp_path):
    """Like the simulator: a web page can make "simple" cross-site form posts without asking; JSON-only stops that."""
    app = create_app(tmp_path)
    app.state.engine = FakeKokoro()
    with TestClient(app) as c:
        r = c.post("/speak", content="text=hi&voice=af_heart", headers={"content-type": "application/x-www-form-urlencoded"})
        assert r.status_code == 415
        assert c.post("/speak", content='{"text": "hi"}', headers={"content-type": "text/plain"}).status_code == 415
        assert c.post("/speak", json={"text": "hi", "voice": "af_heart"}).status_code == 200
