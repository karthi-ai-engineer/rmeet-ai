"""Step 12a: Max hears. LLM.hear() (no speech is not an error), the hearing settings, Backend.transcribe() on any
provider, and the meter for audio billed by time. Fake backends and fake servers only: no network, no cost."""

from __future__ import annotations

import asyncio
import io
import json
import logging
import wave

import httpx
import pytest

from limits import LimitsStore
from max.config import ConfigError, load_hear_settings
from max.llm import BackendError, Heard, LLM, Result
from max.llm.client import HEAR_PROMPT, is_no_speech, pcm_to_wav
from max.llm.openai_compat import OpenAICompatBackend

PCM = b"\x10\x00\xf0\xff" * 8000          # 16000 samples = 1 s of PCM16 mono 16 kHz
HEAR_NAMES = ("HEAR_PROVIDER", "HEAR_MODEL", "HEAR_FALLBACK_MODEL", "HEAR_API_KEY", "HEAR_BASE_URL", "LLM_PROVIDER",
              "LLM_API_KEY", "LLM_MODEL", "LLM_FALLBACK_MODEL", "LLM_BASE_URL", "GEMINI_API_KEY", "GEMINI_MODEL",
              "VOICE_URL", "VOICE_NAME")


@pytest.fixture(autouse=True)
def no_real_env(monkeypatch):
    for name in HEAR_NAMES:
        monkeypatch.delenv(name, raising=False)


def hear_llm(make_llm, script, **kw):
    llm, backend = make_llm(script, **kw)
    return llm.for_source("calls"), backend


# ---------------------------------------------------------------- LLM.hear()

def test_hear_no_speech_is_not_an_error(make_llm, meter):
    for reply in ("NO_SPEECH", "  no_speech. ", ""):
        llm, backend = hear_llm(make_llm, {"main": [reply], "backup": ["should not be asked"]})
        heard = asyncio.run(llm.hear(PCM, ["Prince", "Rachitaa"]))
        assert heard == Heard(text=None, model="main", ms=heard.ms)
        assert backend.calls == ["main"]                      # no backup: no speech is an answer, not a failure
    ev = meter.read_events()
    assert [(e["kind"], e["source"], e["status"]) for e in ev] == [("stt", "calls", 200)] * 3
    # the audio went as a WAV, the names in the prompt (wording A)
    sent = backend.heard[-1]
    assert sent["wav"][:4] == b"RIFF" and sent["prompt"] == HEAR_PROMPT.format(names="Prince, Rachitaa")
    assert sent["prompt"].startswith("Transcribe the speech in this audio verbatim. Names that may appear: Prince")
    assert "reply with exactly: NO_SPEECH" in sent["prompt"]


def test_hear_returns_the_words(make_llm):
    llm, _ = hear_llm(make_llm, {"main": ["  Max, when is the launch?\n"]})
    assert asyncio.run(llm.hear(PCM, ["Max"])).text == "Max, when is the launch?"


@pytest.mark.parametrize("reply", ["um", "Uh.", "hmm...", "Hmmm", "hum", "mm", "Mm-hmm", "…", "?!", "um, uh",
                                   "हम", "嗯", "...हम।", "12"])
def test_hear_filler_and_non_latin_count_as_no_speech(make_llm, reply):
    assert is_no_speech(reply)
    llm, _ = hear_llm(make_llm, {"main": [reply]})
    assert asyncio.run(llm.hear(PCM, ["Max"])).text is None


@pytest.mark.parametrize("reply", ["Hmm, Max?", "Um, the launch is Friday.", "Café ouvert", "Max"])
def test_hear_real_words_with_filler_are_kept(reply):
    assert not is_no_speech(reply)


def test_hear_error_tries_the_backup_once_then_gives_up_quietly(make_llm, caplog):
    llm, backend = hear_llm(make_llm, {"main": [BackendError("server", 503)], "backup": ["Hello there"]})
    assert asyncio.run(llm.hear(PCM, [])).text == "Hello there"
    assert backend.calls == ["main", "backup"]                # one try per model, no retry on the same one

    llm, backend = hear_llm(make_llm, {"main": [BackendError("server", 503)], "backup": [BackendError("timeout")]})
    with caplog.at_level(logging.WARNING, logger="max.llm"):
        heard = asyncio.run(llm.hear(PCM, []))
    assert heard.text is None and backend.calls == ["main", "backup"]
    assert any("hearing failed" in r.getMessage() for r in caplog.records)


def test_hear_uses_its_own_time_limit(clock, meter, tmp_path):
    from tests.unit.conftest import FakeBackend

    own = tmp_path / "own.toml"
    own.write_text("[calls]\nhear_timeout_s = 0.05\n[ai]\nmodel_timeout_s = 60\n", encoding="utf-8")
    backend = FakeBackend(clock, {"main": [("slow", 1.0)]})
    llm = LLM(backend, meter, ["main"], limits=LimitsStore(own), sleep=clock.sleep, clock=clock, source="calls")
    assert asyncio.run(llm.hear(PCM, [])).text is None
    assert backend.heard[0]["timeout_s"] == pytest.approx(0.05)


def test_hear_blocked_by_budget_is_no_speech_not_a_crash(make_llm, meter):
    meter.set_paused(True)
    llm, backend = hear_llm(make_llm, {"main": ["hello"]})
    assert asyncio.run(llm.hear(PCM, [])).text is None and backend.calls == []


def test_empty_chat_answer_still_counts_as_failure(make_llm):
    """hear() is opt-in: the normal ask() path still treats an empty reply as a failure (backup, then LLMError)."""
    from max.llm import LLMError

    llm, backend = make_llm({"main": [""], "backup": [""]})
    with pytest.raises(LLMError):
        asyncio.run(llm.ask("hi"))
    assert backend.calls == ["main", "backup"]


def test_pcm_to_wav_is_16k_mono_pcm16():
    with wave.open(io.BytesIO(pcm_to_wav(PCM))) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()) == (16000, 1, 2, 16000)


# ---------------------------------------------------------------- the openai_compatible door

def test_hear_on_openai_compatible_uses_audio_transcriptions(meter, clock, tmp_path):
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["auth"] = str(req.url), req.headers.get("authorization")
        seen["type"], seen["body"] = req.headers.get("content-type", ""), req.content
        return httpx.Response(200, json={"text": "Max, when is the launch?"})

    backend = OpenAICompatBackend("http://gpu-server:8000/v1/", api_key="k-123", extra_body={"secret_flag": True},
                                  transport=httpx.MockTransport(handler))
    r = asyncio.run(backend.transcribe(pcm_to_wav(PCM), "Names: Max", "whisper-large", 5))
    assert r.text == "Max, when is the launch?" and r.usage == {"audio_s": 1.0}
    assert seen["url"] == "http://gpu-server:8000/v1/audio/transcriptions" and seen["auth"] == "Bearer k-123"
    assert seen["type"].startswith("multipart/form-data")
    body = seen["body"]
    assert b'name="model"' in body and b"whisper-large" in body and b'name="prompt"' in body
    assert b'name="file"; filename="audio.wav"' in body and b"RIFF" in body
    assert b"secret_flag" not in body                       # no extra_body on this endpoint

    # priced by the minute: [calls] transcribe_usd_per_min / 60 x seconds, through the normal meter
    llm = LLM(backend, meter, ["whisper-large"], sleep=clock.sleep, clock=clock, source="calls")
    assert asyncio.run(llm.hear(PCM, ["Max"])).text == "Max, when is the launch?"
    e = meter.read_events()[-1]
    assert e["audio_s"] == 1.0 and e["kind"] == "stt" and e["cost"] == pytest.approx(0.006 / 60)


@pytest.mark.parametrize("status,kind", [(401, "auth"), (429, "rate_limit"), (500, "server"), (404, "not_found")])
def test_openai_transcribe_errors_are_backend_errors(status, kind):
    backend = OpenAICompatBackend("http://x/v1", api_key="k-123", transport=httpx.MockTransport(
        lambda req: httpx.Response(status, json={"error": {"message": "nope k-123"}})))
    with pytest.raises(BackendError) as e:
        asyncio.run(backend.transcribe(pcm_to_wav(PCM), "p", "m", 5))
    assert e.value.kind == kind and "k-123" not in str(e.value)


def test_openai_transcribe_odd_answer_is_unexpected():
    backend = OpenAICompatBackend("http://x/v1", transport=httpx.MockTransport(
        lambda req: httpx.Response(200, json={"words": []})))
    with pytest.raises(BackendError) as e:
        asyncio.run(backend.transcribe(pcm_to_wav(PCM), "p", "m", 5))
    assert e.value.kind == "unexpected"


# ---------------------------------------------------------------- Gemini: WAV inline, thinking minimal

def test_gemini_transcribe_sends_wav_inline_with_minimal_thinking(monkeypatch):
    from types import SimpleNamespace

    from max.llm.gemini import GeminiBackend

    seen = {}

    async def generate_content(model, contents, config):
        seen.update(model=model, contents=contents, config=config)
        part = SimpleNamespace(function_call=None, text="Hello Max", thought=None)
        meta = SimpleNamespace(prompt_token_count=60, candidates_token_count=3, thoughts_token_count=0,
                               cached_content_token_count=None,
                               prompt_tokens_details=[SimpleNamespace(modality="AUDIO", token_count=32)])
        return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))],
                               usage_metadata=meta, text="Hello Max")

    b = GeminiBackend("fake-key")
    monkeypatch.setattr(b, "client", SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(
        generate_content=generate_content))))
    r = asyncio.run(b.transcribe(b"RIFF....", "the prompt", "gemini-3.1-flash-lite", 5))
    assert r.text == "Hello Max" and r.usage["audio_in"] == 32
    audio, prompt = seen["contents"]
    assert audio.inline_data.mime_type == "audio/wav" and audio.inline_data.data == b"RIFF...." and prompt == "the prompt"
    assert str(seen["config"].thinking_config.thinking_level).upper().endswith("MINIMAL")
    # The request gets at least MIN_DEADLINE_S (10 s); the real 5 s limit is kept by max/llm/client.py.
    assert seen["config"].http_options.timeout == 10000


# ---------------------------------------------------------------- hearing settings (own class, never breaks chat Max)

def env_file(tmp_path, text):
    f = tmp_path / ".env"
    f.write_text(text, encoding="utf-8")
    return f


def test_hear_settings_default_to_the_pinned_gemini_model_and_the_chat_key(tmp_path):
    h = load_hear_settings(_env_file=env_file(tmp_path, "LLM_API_KEY=k-chat\nLLM_MODEL=gemini-3.5-flash\n"))
    assert (h.hear_provider, h.hear_model, h.hear_fallback_model) == ("gemini", "gemini-3.1-flash-lite", "")
    assert h.hear_api_key.get_secret_value() == "k-chat" and h.models == ["gemini-3.1-flash-lite"]
    assert (h.voice_url, h.voice_name) == ("http://127.0.0.1:8400", "af_heart")
    h = load_hear_settings(_env_file=env_file(tmp_path, "GEMINI_API_KEY=k-old\nHEAR_FALLBACK_MODEL=gemini-x\n"))
    assert h.hear_api_key.get_secret_value() == "k-old" and h.models == ["gemini-3.1-flash-lite", "gemini-x"]


def test_hear_settings_never_send_a_gemini_key_to_another_provider(tmp_path):
    h = load_hear_settings(_env_file=env_file(tmp_path, "LLM_API_KEY=k-gemini\nGEMINI_API_KEY=k-old\n"
                                              "HEAR_PROVIDER=openai_compatible\nHEAR_BASE_URL=http://gpu:8000/v1/\n"
                                              "HEAR_MODEL=whisper\n"))
    assert h.hear_api_key is None and h.hear_base_url == "http://gpu:8000/v1" and h.models == ["whisper"]
    assert "k-gemini" not in repr(h) and "k-old" not in repr(h)


def test_hear_settings_take_the_chat_server_only_for_the_same_provider(tmp_path):
    h = load_hear_settings(_env_file=env_file(tmp_path, "LLM_PROVIDER=openai_compatible\nLLM_API_KEY=k-q\n"
                                              "LLM_BASE_URL=http://gpu:8000/v1\nHEAR_MODEL=whisper\n"))
    assert h.hear_provider == "openai_compatible" and h.hear_base_url == "http://gpu:8000/v1"
    assert h.hear_api_key.get_secret_value() == "k-q"
    with pytest.raises(ConfigError, match="HEAR_MODEL"):        # a chat model can't hear: name the hearing model
        load_hear_settings(_env_file=env_file(tmp_path, "LLM_PROVIDER=openai_compatible\n"
                                              "LLM_BASE_URL=http://gpu:8000/v1\nLLM_MODEL=qwen\n"))
    with pytest.raises(ConfigError, match="HEAR_BASE_URL"):
        load_hear_settings(_env_file=env_file(tmp_path, "LLM_API_KEY=k\nHEAR_PROVIDER=openai_compatible\n"
                                              "HEAR_MODEL=whisper\n"))


def test_hear_settings_never_reuse_the_chat_key_on_another_server(tmp_path):
    chat = "LLM_PROVIDER=openai_compatible\nLLM_API_KEY=k-server-a\nLLM_BASE_URL=http://server-a:8000/v1\n"
    with pytest.raises(ConfigError) as e:                       # server B: its own key, never server A's
        load_hear_settings(_env_file=env_file(tmp_path, chat + "HEAR_BASE_URL=http://server-b:9000/v1\nHEAR_MODEL=w\n"))
    assert "HEAR_API_KEY" in str(e.value) and "k-server-a" not in str(e.value)
    h = load_hear_settings(_env_file=env_file(tmp_path, chat + "HEAR_BASE_URL=http://server-b:9000/v1\n"
                                              "HEAR_MODEL=w\nHEAR_API_KEY=k-b\n"))
    assert h.hear_api_key.get_secret_value() == "k-b"
    h = load_hear_settings(_env_file=env_file(tmp_path, chat + "HEAR_BASE_URL=http://server-a:8000/v1/\nHEAR_MODEL=w\n"))
    assert h.hear_api_key.get_secret_value() == "k-server-a"     # the same server: the same key is fine
    # a chat server without a key: a keyless hearing server elsewhere is fine (nothing to leak)
    h = load_hear_settings(_env_file=env_file(tmp_path, "LLM_PROVIDER=openai_compatible\nLLM_BASE_URL=http://a/v1\n"
                                              "HEAR_BASE_URL=http://b/v1\nHEAR_MODEL=w\n"))
    assert h.hear_api_key is None



def test_missing_hearing_settings_never_break_chat_max(tmp_path):
    from max.config import load_settings

    f = env_file(tmp_path, "LLM_API_KEY=k-chat\nHEAR_PROVIDER=nonsense\n")
    assert load_settings(_env_file=f).llm_model == "gemini-3.1-flash-lite"       # chat Max still starts
    with pytest.raises(ConfigError) as e:
        load_hear_settings(_env_file=f)
    assert "HEAR_PROVIDER" in str(e.value) and "k-chat" not in str(e.value)
    with pytest.raises(ConfigError, match="HEAR_API_KEY"):
        load_hear_settings(_env_file=None)


def test_hear_llm_from_settings_uses_the_calls_source_and_own_backend(tmp_path, meter):
    from max.llm.backends import make_hear_backend
    from max.llm.gemini import GeminiBackend

    h = load_hear_settings(_env_file=env_file(tmp_path, "HEAR_API_KEY=k-h\n"))
    assert isinstance(make_hear_backend(h), GeminiBackend)
    o = load_hear_settings(_env_file=env_file(tmp_path, "HEAR_PROVIDER=openai_compatible\nHEAR_MODEL=w\n"
                                              "HEAR_BASE_URL=http://gpu:8000/v1\nLLM_EXTRA_BODY={\"a\": 1}\n"))
    b = make_hear_backend(o)
    assert isinstance(b, OpenAICompatBackend) and b.extra_body == {} and b.base_url == "http://gpu:8000/v1"
    llm = LLM.for_hearing(o, meter=meter)
    assert llm.source == "calls" and llm.models == ["w"]


def test_meeting_check_has_its_own_time_limit(make_llm):
    llm, backend = make_llm({"main": [("slow", 1.0)], "backup": ["CALLED"]})
    from max.llm import LLMError

    with pytest.raises(LLMError):
        asyncio.run(llm.for_source("calls").ask("x", kind="meeting_check", timeout_s=0.05))
    assert backend.calls == ["main"]                          # the whole check fits in its own limit


def test_usage_meter_line_has_no_audio(make_llm, meter):
    llm, _ = hear_llm(make_llm, {"main": ["Hello"]})
    asyncio.run(llm.hear(PCM, ["Max"]))
    raw = b"".join(p.read_bytes() for p in meter.dir.glob("*.jsonl"))
    assert PCM[:64] not in raw and b"RIFF" not in raw and len(raw) < 1000
    assert json.loads(raw.decode().splitlines()[-1])["kind"] == "stt"
