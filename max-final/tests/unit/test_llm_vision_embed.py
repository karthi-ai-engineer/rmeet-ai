"""Two abilities Step 4 needs from the model client: reading pictures (charts, scans) and embeddings for meaning
search. Both stay provider-neutral and go through the usage meter. Offline: fake backends / fake servers."""

import asyncio
import base64
import json

import httpx
import pytest

from max.llm import LLM, LLMError, Result
from max.llm.openai_compat import OpenAICompatBackend

PNG = b"\x89PNG\r\n\x1a\nfake"


class PictureBackend:
    def __init__(self):
        self.seen = None

    async def generate(self, model, prompt, system, max_output_tokens, timeout_s, images=None):
        self.seen = images
        return Result("Week 3: 700 units", {"in": 300, "out": 10})

    async def embed(self, model, texts, timeout_s, kind="document"):
        return [[float(len(t)), 1.0] for t in texts], {"in": sum(len(t) for t in texts) // 4}


def test_ask_passes_pictures_to_the_backend(meter):
    b = PictureBackend()
    llm = LLM(b, meter, ["main"])
    r = asyncio.run(llm.ask("What does the chart show?", images=[(PNG, "image/png")], kind="vision"))
    assert r.text.startswith("Week 3") and b.seen == [(PNG, "image/png")]
    assert meter.read_events()[0]["kind"] == "vision"


def test_ask_without_pictures_keeps_the_old_call(make_llm):
    llm, backend = make_llm({"main": ["fine"]})                     # the old fake has no `images` argument
    assert asyncio.run(llm.ask("hi")).text == "fine"


def test_embed_returns_one_vector_per_text_and_is_metered(meter):
    llm = LLM(PictureBackend(), meter, ["main"], embed_model="embedder")
    vecs = asyncio.run(llm.embed(["memory price", "launch date"]))
    assert len(vecs) == 2 and vecs[0][0] == 12.0
    ev = meter.read_events()
    assert ev[0]["model"] == "embedder" and ev[0]["kind"] == "embed" and ev[0]["in"] > 0


def test_embed_without_a_model_is_a_clear_error(meter):
    llm = LLM(PictureBackend(), meter, ["main"])
    with pytest.raises(LLMError, match="embedding model"):
        asyncio.run(llm.embed(["x"]))


def test_embed_respects_the_budget(meter):
    meter.set_paused(True)
    llm = LLM(PictureBackend(), meter, ["main"], embed_model="embedder")
    with pytest.raises(LLMError) as e:
        asyncio.run(llm.embed(["x"]))
    assert e.value.reason == "budget"


# ---------------------------------------------------------------- OpenAI-style servers

def compat(handler):
    return OpenAICompatBackend("http://gpu:8000/v1", api_key="k", transport=httpx.MockTransport(handler))


def test_openai_style_pictures_become_image_parts():
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "a chart"}}], "usage": {}})

    asyncio.run(compat(handler).generate("m", "describe", None, None, 10, images=[(PNG, "image/png")]))
    parts = seen["body"]["messages"][-1]["content"]
    assert parts[0] == {"type": "text", "text": "describe"}
    assert parts[1]["image_url"]["url"] == "data:image/png;base64," + base64.b64encode(PNG).decode()


def test_openai_style_embeddings():
    seen = {}

    def handler(req):
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx.Response(200, json={"data": [{"index": 1, "embedding": [0.0, 1.0]}, {"index": 0, "embedding": [1.0, 0.0]}],
                                         "usage": {"prompt_tokens": 7}})

    vecs, usage = asyncio.run(compat(handler).embed("emb", ["a", "b"], 10))
    assert seen["url"].endswith("/embeddings") and seen["body"] == {"model": "emb", "input": ["a", "b"]}
    assert vecs == [[1.0, 0.0], [0.0, 1.0]] and usage == {"in": 7}               # back in the order asked


def test_gemini_contents_with_pictures():
    from google.genai import types

    from max.llm.gemini import contents

    c = contents("describe", [(PNG, "image/png")])
    assert isinstance(c[0], types.Part) and c[0].inline_data.mime_type == "image/png" and c[-1] == "describe"
    assert contents("plain", None) == "plain"


def test_gemini_embeds_each_text_separately():
    """gemini-embedding-2 returns ONE vector for a plain list of strings; each text must be its own content."""
    from max.llm.gemini import embed_contents

    c = embed_contents(["a", "b", "c"])
    assert len(c) == 3 and [x.parts[0].text for x in c] == ["a", "b", "c"]
