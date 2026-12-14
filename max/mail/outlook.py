"""
Max's Microsoft Graph calls for mail (Step 9c), through max/graph/client.py. Always `/users/{id}/...` (the person who
asked), so app permissions limited to the company's mailboxes and delegated sign-in work with the same code.

  people = await directory(graph)                                   who an email may go to (max/mail/recipients.py)
  mails = await read(graph, user, folder="inbox", top=5)            the person's own mailbox, newest first
  await send(graph, user, message, key=..., approved_at=...)        ONE try, never retried (SendUnclear: maybe sent)
  await reply(graph, user, message_id, to=..., comment=..., cc=..., key=..., approved_at=...)   To: always given
  await find_sent(graph, user, key)                                 after an unclear send: is it in Sent Items?

Every email Max sends carries the category "Max" and two headers: X-Max-Id (the done-once key) and
X-Max-Approved-At (when the person approved it on the card).
"""

from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

import httpx

from max.graph.client import GraphError, path
from max.mail.text import html_to_text

DIRECTORY = "/users?$select=id,displayName,mail,userPrincipalName,userType,accountEnabled"
FOLDERS = {"inbox": "inbox", "sent": "sentitems"}
CATEGORY = "Max"


class SendUnclear(Exception):
    """No clear answer from Outlook (the network broke, a time-out, a server error): the email may have gone out."""


async def directory(graph) -> list[dict]:
    """The company directory as the recipient checks need it (members, guests, switched-off accounts)."""
    return [u async for u in graph.all(DIRECTORY)]


def _address(r: dict | None) -> tuple[str, str]:
    ea = (r or {}).get("emailAddress") or {}
    return (ea.get("name") or "", (ea.get("address") or "").strip().lower())


def plain(message: dict) -> dict:
    """A Graph message as Max uses it: plain visible text (hidden parts dropped), people as (name, address)."""
    body = message.get("body") or {}
    content = body.get("content") or ""
    text = html_to_text(content) if (body.get("contentType") or "").lower() == "html" else content.strip()
    return {"id": message.get("id", ""), "subject": message.get("subject") or "(no subject)",
            "from": _address(message.get("from")),
            "to": [_address(r) for r in message.get("toRecipients") or []],
            "cc": [_address(r) for r in message.get("ccRecipients") or []],
            "at": message.get("receivedDateTime") or message.get("sentDateTime") or "",
            "is_read": bool(message.get("isRead")), "text": text, "link": message.get("webLink") or "",
            "headers": {str(h.get("name", "")).lower(): str(h.get("value", ""))
                        for h in message.get("internetMessageHeaders") or []}}


async def read(graph, user: str, *, folder: str = "inbox", since: datetime | None = None, unread: bool = False,
               top: int = 25) -> list[dict]:
    """The newest emails of one of the person's own folders (inbox | sent), as plain() dicts."""
    filters = []
    if since is not None:
        filters.append(f"receivedDateTime ge {since.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    if unread:
        filters.append("isRead eq false")
    url = path("users", user, "mailFolders", FOLDERS[folder], "messages") + f"?$top={top}"
    if filters:
        url += "&$filter=" + quote(" and ".join(filters), safe="")
    page = await graph.get(url)
    return [plain(m) for m in page.get("value", [])][:top]


async def message(graph, user: str, message_id: str) -> dict:
    return plain(await graph.get(path("users", user, "messages", message_id)))


def _recipients(people: list[dict]) -> list[dict]:
    return [{"emailAddress": {"name": p.get("name") or p["address"], "address": p["address"]}} for p in people]


def _marks(key: str, approved_at: str) -> dict:
    return {"categories": [CATEGORY],
            "internetMessageHeaders": [{"name": "X-Max-Id", "value": key},
                                       {"name": "X-Max-Approved-At", "value": approved_at}]}


async def _once(graph, url: str, body: dict) -> None:
    """One POST, never retried (a retry could send the email twice). 202 = handed to Outlook."""
    url = url if url.startswith("http") else graph.base + url
    headers = {"Authorization": f"Bearer {await graph.token()}"} if graph.token else {}
    try:
        r = await graph.client.request("POST", url, headers=headers, json=body)
    except httpx.HTTPError as e:
        raise SendUnclear(f"no answer from Outlook ({type(e).__name__})") from None
    if r.status_code >= 500:
        raise SendUnclear(f"Outlook answered {r.status_code}")
    if r.status_code >= 400:
        try:
            why = (r.json().get("error") or {}).get("message") or r.json().get("detail") or r.text
        except Exception:
            why = r.text
        raise GraphError(r.status_code, str(why)[:200])


async def send(graph, user: str, *, to: list[dict], cc: list[dict], subject: str, body: str, key: str,
               approved_at: str) -> None:
    """A new email from the person's own mailbox (a copy lands in their Sent Items). to / cc: {name, address}."""
    message = {"subject": subject, "body": {"contentType": "Text", "content": body}, "toRecipients": _recipients(to),
               "ccRecipients": _recipients(cc), **_marks(key, approved_at)}
    await _once(graph, path("users", user, "sendMail"), {"message": message, "saveToSentItems": True})


async def reply(graph, user: str, message_id: str, *, to: list[dict], comment: str, cc: list[dict], key: str,
                approved_at: str) -> None:
    """A reply in the thread of a message in the person's own mailbox (Outlook adds the quote). `to` is always sent
    (the checked sender): never left to the original's Reply-To, which could point anywhere."""
    message = {**_marks(key, approved_at), "toRecipients": _recipients(to),
               **({"ccRecipients": _recipients(cc)} if cc else {})}
    await _once(graph, path("users", user, "messages", message_id, "reply"), {"comment": comment, "message": message})


async def find_sent(graph, user: str, key: str, top: int = 20) -> bool:
    """After an unclear send: is an email with this X-Max-Id among the newest in the person's Sent Items?"""
    url = path("users", user, "mailFolders", "sentitems", "messages") + \
        f"?$top={top}&$select=id,subject,internetMessageHeaders"
    page = await graph.get(url)
    return any(plain(m)["headers"].get("x-max-id") == key for m in page.get("value", []))
