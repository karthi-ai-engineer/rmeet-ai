"""
Sending a message Max starts himself (a proactive message), the way Teams wants it:

- 429 (too many), 412, 502, 504: wait and try again, longer each time, with random jitter (Teams' rate-limit guide);
- 403 with MessageWritesBlocked: the person blocked Max -> Blocked (stop every proactive message to them);
- any other 403 / 404 for a 1:1 chat: Max isn't installed for them -> NotInstalled (tell whoever asked).

  message_id = await send_with_retry(lambda: out.post(activity), sleep=asyncio.sleep)
"""

from __future__ import annotations

import asyncio
import random
from typing import Awaitable, Callable

RETRY_STATUS = {412, 429, 502, 504}
TRIES = 4                 # the first try + 3 retries
BASE_WAIT_S = 1.0         # 1 s, 2 s, 4 s (+ up to the same again at random)


class Blocked(Exception):
    """The person blocked Max in Teams (403 MessageWritesBlocked)."""


class NotInstalled(Exception):
    """Max can't open a chat with the person (not installed for them, or they left)."""


def status_of(e: BaseException) -> tuple[int | None, str]:
    """(HTTP status, body text) of an error from the Teams SDK (httpx) or the simulator."""
    resp = getattr(e, "response", None)
    status = getattr(resp, "status_code", None) or getattr(e, "status", None) or getattr(e, "status_code", None)
    try:
        body = resp.text if resp is not None else str(e)
    except Exception:
        body = str(e)
    return (int(status) if isinstance(status, int) else None), body or ""


async def send_with_retry(send: Callable[[], Awaitable[str | None]], *, sleep=asyncio.sleep,
                          rand: Callable[[], float] = random.random, tries: int = TRIES) -> str | None:
    for attempt in range(tries):
        try:
            return await send()
        except (Blocked, NotInstalled):
            raise
        except Exception as e:
            status, body = status_of(e)
            if status == 403 and "MessageWritesBlocked" in body:
                raise Blocked(body[:200]) from e
            if status in (403, 404):
                raise NotInstalled(body[:200]) from e
            if status not in RETRY_STATUS or attempt == tries - 1:
                raise
            wait = BASE_WAIT_S * 2 ** attempt
            await sleep(wait + wait * rand())
    return None
