"""Max's Graph client: paging, polite waiting on 429, errors. Against fake servers (offline)."""

import asyncio

import httpx
import pytest

from max.graph.client import Graph, GraphError, path


def run(coro):
    return asyncio.run(coro)


def graph(handler, **kw):
    waits = []

    async def sleep(s):
        waits.append(s)

    return Graph("http://g/v1.0", transport=httpx.MockTransport(handler), sleep=sleep, **kw), waits


def test_follows_next_links():
    def handler(req):
        if "skip" in str(req.url):
            return httpx.Response(200, json={"value": [{"id": 3}]})
        return httpx.Response(200, json={"value": [{"id": 1}, {"id": 2}], "@odata.nextLink": "http://g/v1.0/x?skip=2"})

    g, _ = graph(handler)

    async def collect():
        return [i["id"] async for i in g.all("/x")]
    assert run(collect()) == [1, 2, 3]


def test_waits_on_429_then_succeeds():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(429, headers={"retry-after": "3"}) if len(calls) == 1 else httpx.Response(200, json={"ok": 1})

    g, waits = graph(handler)
    assert run(g.get("/x")) == {"ok": 1} and waits == [3.0]


def test_gives_up_on_a_too_long_wait():
    g, _ = graph(lambda req: httpx.Response(429, headers={"retry-after": "600"}))
    with pytest.raises(GraphError) as e:
        run(g.get("/x"))
    assert e.value.status == 429


def test_errors_carry_the_status():
    g, _ = graph(lambda req: httpx.Response(404, json={"detail": "team x not found"}))
    with pytest.raises(GraphError, match="team x not found") as e:
        run(g.get("/teams/x"))
    assert e.value.status == 404


def test_sends_the_token_when_signed_in():
    seen = {}

    def handler(req):
        seen["auth"] = req.headers.get("authorization")
        return httpx.Response(200, json={})

    async def token():
        return "t-123"

    g, _ = graph(handler, token=token)
    run(g.get("/x"))
    assert seen["auth"] == "Bearer t-123"


def test_ids_in_paths_are_encoded():
    assert path("teams", "abc", "channels", "19:pp-models@thread.tacv2", "messages") == \
        "/teams/abc/channels/19%3App-models%40thread.tacv2/messages"
