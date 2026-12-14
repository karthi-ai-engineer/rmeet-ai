"""
Max's Microsoft Graph client: the one way Max reads teams, channels, messages, chats, members and files.
The same code reads the simulated Teams (TEAMS_MODE=sim) and real Microsoft 365 (TEAMS_MODE=teams): only the
address and the sign-in differ.

  graph = Graph(base_url, token=async_fn_or_None)
  async for item in graph.all("/teams/{id}/channels/{id}/messages")    every page (@odata.nextLink)
  data = await graph.get("/chats"); raw = await graph.content("/drives/{d}/items/{i}/content")

Polite like Graph asks: waits on 429 / 503 for the Retry-After time (a limit, then gives up), retries a network
error once. Errors become GraphError with the HTTP status.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from urllib.parse import quote

import httpx

MAX_WAIT_S = 30        # longest Retry-After Max honours before giving up on a request
TRIES = 4


class GraphError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"Graph {status}: {message}")
        self.status = status


def path(*parts: str) -> str:
    """'/teams/{a}/channels/{b}': each id safely encoded (channel ids contain ':' and '@')."""
    return "/" + "/".join(quote(p, safe="") if i % 2 else p for i, p in enumerate(parts))


class Graph:
    def __init__(self, base_url: str, token: Callable[[], Awaitable[str]] | None = None,
                 transport: httpx.AsyncBaseTransport | None = None, timeout_s: float = 30,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep):
        self.base = base_url.rstrip("/")
        self.token, self.sleep = token, sleep
        self.client = httpx.AsyncClient(transport=transport, timeout=timeout_s, follow_redirects=True)

    async def close(self) -> None:
        await self.client.aclose()

    async def _request(self, url: str, method: str = "GET", body: dict | None = None) -> httpx.Response:
        url = url if url.startswith("http") else self.base + url
        headers = {"Authorization": f"Bearer {await self.token()}"} if self.token else {}
        last = ""
        for attempt in range(1, TRIES + 1):
            try:
                r = await self.client.request(method, url, headers=headers, json=body)
            except httpx.HTTPError as e:
                last = type(e).__name__
                if attempt == TRIES:
                    raise GraphError(0, f"network: {last}") from None
                await self.sleep(1.0)
                continue
            if r.status_code in (429, 503, 504):
                wait = float(r.headers.get("retry-after") or 2 ** attempt)
                if wait > MAX_WAIT_S or attempt == TRIES:
                    raise GraphError(r.status_code, f"busy (asked to wait {wait:.0f} s)")
                await self.sleep(wait)
                continue
            if r.status_code >= 400:
                raise GraphError(r.status_code, _message(r))
            return r
        raise GraphError(0, last or "no answer")

    async def get(self, url: str) -> dict:
        return (await self._request(url)).json()

    async def post(self, url: str, body: dict) -> dict:
        return (await self._request(url, "POST", body)).json()

    async def patch(self, url: str, body: dict) -> dict:
        return (await self._request(url, "PATCH", body)).json()

    async def delete(self, url: str) -> None:
        await self._request(url, "DELETE")

    async def all(self, url: str) -> AsyncIterator[dict]:
        """Every item of a list, following @odata.nextLink page by page."""
        while url:
            page = await self.get(url)
            for item in page.get("value", []):
                yield item
            url = page.get("@odata.nextLink")

    async def content(self, url: str) -> bytes:
        return (await self._request(url)).content


def _message(r: httpx.Response) -> str:
    try:
        err = r.json().get("error") or r.json().get("detail") or r.json()
        return str(err.get("message") if isinstance(err, dict) else err)[:200]
    except Exception:
        return r.text[:200]
