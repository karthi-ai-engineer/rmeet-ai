"""Chat with tools (the agent loop's model call): the neutral shape, and how each provider sees it. Offline."""

import asyncio
import base64
import json

import httpx
from google.genai import types

from max.llm import BackendError, LLMError, Result, ToolCall, ToolSpec, Turn
from max.llm import gemini, openai_compat

SEARCH = ToolSpec("search_knowledge", "Search the team's knowledge", {"type": "object", "properties": {"query": {"type": "string"}}})


def chat(llm, turns, **kw):
    return asyncio.run(llm.chat(turns, tools=[SEARCH], **kw))


def test_chat_returns_tool_calls(make_llm, meter):
    call = ToolCall("c1", "search_knowledge", {"query": "memory price"})
    llm, backend = make_llm({"main": [Result("", {"in": 50, "out": 5}, [call])]})
    r = chat(llm, [Turn("user", "What does 32 GB cost?")], system="you are Max")
    assert r.tool_calls == [call] and r.text == "" and r.model == "main"
    assert backend.seen[0]["tools"] == ["search_knowledge"] and backend.seen[0]["system"] == "you are Max"
    assert meter.read_events()[0]["kind"] == "agent"


def test_chat_uses_the_backup_model_like_ask(make_llm):
    llm, backend = make_llm({"main": [BackendError("server", 500)], "backup": ["The answer"]})
    r = chat(llm, [Turn("user", "q")])
    assert r.text == "The answer" and r.used_fallback


def test_chat_with_neither_text_nor_tools_counts_as_empty(make_llm):
    llm, _ = make_llm({"main": [Result("", {})], "backup": [Result("", {})]})
    try:
        chat(llm, [Turn("user", "q")])
        assert False, "should fail"
    except LLMError as e:
        assert e.reason == "unavailable"


# ---------------------------------------------------------------- Gemini

def test_gemini_parallel_tool_results_go_in_one_content():
    sig = base64.b64encode(b"sig-bytes").decode()
    turns = [Turn("user", "q"),
             Turn("assistant", "", [ToolCall("a", "search_knowledge", {"query": "x"}, {"gemini_signature": sig}),
                                    ToolCall("b", "read_file", {"file_id": "f"})]),
             Turn("tool", "result a", tool_call_id="a", name="search_knowledge"),
             Turn("tool", "result b", tool_call_id="b", name="read_file"),
             Turn("user", "note from Max's code")]
    out = gemini.chat_contents(turns)
    assert [c.role for c in out] == ["user", "model", "user", "user"]
    calls = out[1].parts
    assert calls[0].thought_signature == b"sig-bytes" and calls[1].thought_signature is None  # only the first is signed
    assert [p.function_response.name for p in out[2].parts] == ["search_knowledge", "read_file"]
    assert out[2].parts[0].function_response.response == {"result": "result a"}


def test_gemini_unsigned_call_gets_the_placeholder_and_own_ids_stay_home():
    turns = [Turn("assistant", "", [ToolCall("max-abc", "calc", {"expression": "1+1"})]),
             Turn("tool", "2", tool_call_id="max-abc", name="calc")]
    out = gemini.chat_contents(turns)
    part = out[0].parts[0]
    assert part.thought_signature == gemini.NO_SIGNATURE
    assert part.function_call.id is None and out[1].parts[0].function_response.id is None


def test_gemini_reply_skips_thoughts_and_keeps_signatures():
    resp = types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(role="model", parts=[
        types.Part(text="thinking...", thought=True),
        types.Part(text="Let me look."),
        types.Part(function_call=types.FunctionCall(id="g1", name="search_knowledge", args={"query": "q"}),
                   thought_signature=b"s1"),
        types.Part(function_call=types.FunctionCall(name="calc", args={"expression": "2*3"})),
    ]))])
    text, calls = gemini.read_reply(resp)
    assert text == "Let me look."
    assert calls[0].id == "g1" and calls[0].meta == {"gemini_signature": base64.b64encode(b"s1").decode()}
    assert calls[1].id.startswith(gemini.OWN_ID) and calls[1].args == {"expression": "2*3"}
    assert calls[1].id != gemini.read_reply(resp)[1][1].id          # made-up ids never repeat


def test_gemini_empty_response_has_no_text_and_no_calls():
    assert gemini.read_reply(types.GenerateContentResponse(candidates=[])) == ("", [])


# ---------------------------------------------------------------- OpenAI-style servers

def test_openai_messages_shape():
    turns = [Turn("user", "q"), Turn("assistant", "", [ToolCall("t1", "calc", {"expression": "1+2"})]),
             Turn("tool", "3", tool_call_id="t1", name="calc")]
    m = openai_compat.chat_messages(turns, "sys")
    assert m[0] == {"role": "system", "content": "sys"}
    assert m[2]["tool_calls"][0]["function"] == {"name": "calc", "arguments": '{"expression": "1+2"}'}
    assert m[3] == {"role": "tool", "tool_call_id": "t1", "content": "3"}


def test_openai_broken_arguments_reach_the_tool_as_a_note():
    calls = openai_compat.read_tool_calls({"tool_calls": [{"id": "x", "function": {"name": "calc", "arguments": "{oops"}}]})
    assert calls[0].args == {"_bad_arguments": "{oops"}


def test_openai_chat_end_to_end_with_a_fake_server():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "call_1", "type": "function", "function": {"name": "search_knowledge", "arguments": '{"query": "gpu"}'}}]}}],
            "usage": {"prompt_tokens": 30, "completion_tokens": 4}})

    b = openai_compat.OpenAICompatBackend("http://x/v1", transport=httpx.MockTransport(handler),
                                          extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    r = asyncio.run(b.chat("qwen", [Turn("user", "gpu?")], "sys", [SEARCH], None, 10, effort="low"))
    assert r.tool_calls[0].name == "search_knowledge" and r.tool_calls[0].args == {"query": "gpu"}
    assert seen["tools"][0]["function"]["name"] == "search_knowledge" and "reasoning_effort" not in seen
    assert seen["chat_template_kwargs"] == {"enable_thinking": False}
