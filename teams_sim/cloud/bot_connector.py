"""
The fake Microsoft bot service. It speaks the real Bot Framework contract, so Max (built with the Teams SDK for
Python) can't tell it from real Teams:

  to Max     POST {bot_url} with an "activity" (the same JSON Teams sends: sender, conversation, mentions, ...)
             POST {bot_url} with an "invoke" message/submitAction when someone sends 👍/👎 on Max's answer
             POST {bot_url} with an "invoke" adaptiveCard/action when someone presses a card button (Action.Execute)
                  or views a card that refreshes for them (refresh.userIds); Max answers with the card to show
  from Max   POST   /v3/conversations/{conversation}/activities          new message / typing / streaming
             POST   /v3/conversations/{conversation}/activities/{id}     reply (older SDK style)
             PUT    /v3/conversations/{conversation}/activities/{id}     edit Max's own message
             DELETE /v3/conversations/{conversation}/activities/{id}     delete Max's own message
             GET    /v3/conversations/{conversation}/members             who is in it (people, not Max)
             GET    /v3/conversations/{conversation}/pagedmembers        the same, in pages (pageSize, continuationToken)
             GET    /v3/conversations/{conversation}/members/{user id}   one person

Like real Teams (without extra permissions), Max gets every message in its own 1:1 chats, and in channels and group
chats only messages that @mention it. Conversation ids look like Teams ids:
  channel thread  19:{channel}@thread.tacv2;messageid={root post id}
  group chat      19:{chat}@thread.v2
  1:1 with Max    a:{chat}
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid

import httpx
from fastapi import APIRouter, HTTPException, Request

from teams_sim.cloud import store

log = logging.getLogger("teams_sim.bot")

NS = uuid.UUID("6f1d3c52-7a0e-4b8e-9d55-1c2a3b4c5d6e")  # makes stable, real-looking GUIDs from our short ids
BOT_APP_ID = str(uuid.uuid5(NS, "app:max"))
BOT_ID = f"28:{BOT_APP_ID}"
TENANT_ID = str(uuid.uuid5(NS, "tenant:thirdwave"))
INVOKE_TIMEOUT_S = 15  # Teams gives a bot about 15 s to answer an invoke
MAX_CITATIONS = 20     # Teams shows at most 20 citations on a message


def guid(kind: str, key: str) -> str:
    return str(uuid.uuid5(NS, f"{kind}:{key}"))


def user_id(pid: str) -> str:
    return BOT_ID if pid == "max" else f"29:{guid('user', pid)}"


# ---------------------------------------------------------------- conversation ids

def conversation_id(kind: str, where: str, thread_id: str | None = None) -> str:
    if kind == "channel":
        return f"19:{where}@thread.tacv2" + (f";messageid={thread_id}" if thread_id else "")
    if where.startswith("max-"):
        return f"a:{where}"
    return f"19:{where}@thread.v2"


def parse_conversation(conv: str) -> tuple[str, str, str | None]:
    """Conversation id -> (kind, place id, thread root id or None)."""
    if conv.startswith("a:") and len(conv) > 2:
        return "chat", conv[2:], None
    m = re.fullmatch(r"19:([^@;]+)@thread\.tacv2(?:;messageid=(\d+))?", conv)
    if m:
        return "channel", m.group(1), m.group(2)
    m = re.fullmatch(r"19:([^@;]+)@thread\.v2", conv)
    if m:
        return "chat", m.group(1), None
    raise ValueError(f"not a conversation id: {conv!r}")


# ---------------------------------------------------------------- to Max

def should_deliver(conn, msg: dict) -> bool:
    """Max gets every message of the channels and chats he is in: the one-time install grants Teams' resource-specific
    consent (ChannelMessage.Read.Group, ChatMessage.Read.Chat; 08-personality.md Part 2). He decides himself whether to
    answer (an @mention, his 1:1 chat, a follow-up), so most of these get no answer."""
    if msg["author"] == "max" or not store.can_see(conn, "max", msg["where_kind"], msg["where_id"]):
        return False
    return True


def build_activity(conn, msg: dict, service_url: str) -> dict:
    """The activity Teams would send Max for this message."""
    sender = store.person(conn, msg["author"])
    kind, where = msg["where_kind"], msg["where_id"]
    text, entities = msg["text"], []
    for pid in msg["mentions"]:
        name = store.person(conn, pid)["name"]
        tag = f"<at>{name}</at>"
        text = re.sub(rf"@{re.escape(name)}\b", tag, text, flags=re.IGNORECASE)
        entities.append({"type": "mention", "text": tag, "mentioned": {"id": user_id(pid), "name": name}})
    channel_data: dict = {"tenant": {"id": TENANT_ID}}
    if kind == "channel":
        ch = store.channel(conn, where)
        team = next(t for t in store.teams_for(conn, "max") if t["id"] == ch["team_id"])
        conv = {"id": conversation_id(kind, where, msg["thread_id"] or msg["id"]), "conversationType": "channel",
                "isGroup": True, "tenantId": TENANT_ID, "name": ch["name"]}
        general = team["channels"][0]["id"]  # in Teams a team's id is its General channel's id
        channel_data["team"] = {"id": conversation_id("channel", general), "name": team["name"], "aadGroupId": guid("team", team["id"])}
        channel_data["channel"] = {"id": conversation_id(kind, where), "name": ch["name"], "type": "private" if ch["private"] else "standard"}
    else:
        c = store.chat(conn, where)
        personal = c["kind"] == "max"
        conv = {"id": conversation_id(kind, where), "conversationType": "personal" if personal else "groupChat",
                "tenantId": TENANT_ID}
        if not personal:
            conv["isGroup"] = True
            if c["title"]:
                conv["name"] = c["title"]
    activity = {
        "type": "message",
        "id": msg["id"],
        "timestamp": msg["created_at"],
        "localTimestamp": msg["created_at"],
        "channelId": "msteams",
        "serviceUrl": service_url,
        "from": {"id": user_id(sender["id"]), "name": sender["name"], "aadObjectId": guid("user", sender["id"])},
        "conversation": conv,
        "recipient": {"id": BOT_ID, "name": "Max"},
        "text": text,
        "textFormat": "plain",
        "locale": "en-US",
        "entities": entities,
        "channelData": channel_data,
    }
    if msg["thread_id"]:
        activity["replyToId"] = msg["thread_id"]
    if msg.get("quote"):   # a quote-reply: Teams adds a quotedReply entity naming the quoted message and its sender
        q = msg["quote"]
        entities.append({"type": "quotedReply", "quotedReply": {
            "messageId": q["id"], "senderId": user_id(q["author"]) if q.get("author") else None,
            "senderName": store.person(conn, q["author"])["name"] if q.get("author") else None,
            "preview": (q.get("text") or "")[:200]}})
    return activity


def _feedback_activity(conn, msg: dict, pid: str, service_url: str, name: str, value: dict) -> dict:
    activity = build_activity(conn, {**msg, "author": pid, "mentions": [], "text": ""}, service_url)
    for k in ("text", "textFormat"):
        activity.pop(k)
    now = store._now()
    activity.update({"type": "invoke", "name": name, "id": f"f:{uuid.uuid4()}", "timestamp": now,
                     "localTimestamp": now, "replyToId": msg["id"], "value": value})
    return activity


def build_feedback_invoke(conn, msg: dict, pid: str, reaction: str, text: str, service_url: str,
                          inputs: dict | None = None) -> dict:
    """What Teams sends the bot when someone submits the feedback form on the bot's message `msg`: Teams' default
    form ({"feedbackText": ...}) or the bot's own form (its input values, as JSON text, the same way)."""
    form = inputs if inputs else {"feedbackText": text}
    return _feedback_activity(conn, msg, pid, service_url, "message/submitAction",
                              {"actionName": "feedback",
                               "actionValue": {"reaction": reaction, "feedback": json.dumps(form)}})


def build_feedback_form_invoke(conn, msg: dict, pid: str, reaction: str, service_url: str) -> dict:
    """The bot asked for its own feedback form (feedbackLoop type "custom"): a 👍/👎 click makes Teams ask the bot
    for the dialog to show (message/fetchTask)."""
    return _feedback_activity(conn, msg, pid, service_url, "message/fetchTask",
                              {"data": {"actionName": "feedback", "actionValue": {"reaction": reaction}}})


CARD = "application/vnd.microsoft.card.adaptive"
TRIGGERS = ("manual", "automatic")


def card_of(msg: dict) -> dict | None:
    """The message's Adaptive Card (the first one), or None."""
    for a in msg.get("attachments") or []:
        if isinstance(a, dict) and a.get("contentType") == CARD and isinstance(a.get("content"), dict):
            return a["content"]
    return None


def refresh_of(card: dict | None) -> dict | None:
    """The card's automatic refresh: {"action": Action.Execute, "userIds": [...]} or None."""
    r = (card or {}).get("refresh")
    if isinstance(r, dict) and isinstance(r.get("action"), dict) and r["action"].get("type") == "Action.Execute":
        return r
    return None


def refreshes_for(card: dict | None, pid: str) -> bool:
    """Teams refreshes a card by itself only for the people listed in refresh.userIds (at most 60)."""
    r = refresh_of(card)
    return bool(r) and user_id(pid) in (r.get("userIds") or [])[:60]


def build_card_invoke(conn, msg: dict, pid: str, verb: str, data: dict, trigger: str, service_url: str) -> dict:
    """What Teams sends the bot when `pid` presses an Action.Execute button on the bot's card in `msg`
    (trigger "manual"), or views a card that refreshes for them (trigger "automatic")."""
    activity = build_activity(conn, {**msg, "author": pid, "mentions": [], "text": ""}, service_url)
    for k in ("text", "textFormat"):
        activity.pop(k)
    now = store._now()
    activity.update({
        "type": "invoke", "name": "adaptiveCard/action", "id": f"c:{uuid.uuid4()}", "timestamp": now,
        "localTimestamp": now, "replyToId": msg["id"],
        "value": {"action": {"type": "Action.Execute", "verb": verb, "data": data}, "trigger": trigger},
    })
    return activity


async def invoke(bot_url: str, activity: dict) -> tuple[int, object]:
    """POST an invoke and wait for the bot's answer, like Teams: (HTTP status, JSON body or None). 0 = not reachable."""
    try:
        async with httpx.AsyncClient(timeout=INVOKE_TIMEOUT_S) as client:
            r = await client.post(bot_url, json=activity)
    except httpx.HTTPError as e:
        log.warning("Max is not reachable at %s (%s)", bot_url, e.__class__.__name__)
        return 0, None
    if r.status_code >= 300:
        log.warning("Max answered %s to %s: %s", r.status_code, activity.get("name"), r.text[:200])
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, None


async def send_and_wait(bot_url: str, activity: dict) -> int:
    """POST an activity (an invoke, a conversationUpdate) and wait for the bot's answer, like Teams. Returns the HTTP
    status (0 = not reachable)."""
    return (await invoke(bot_url, activity))[0]


def member_account(conn, pid: str) -> dict:
    """A person as the Bot Framework lists conversation members (TeamsChannelAccount)."""
    p = store.person(conn, pid)
    given, _, surname = p["name"].partition(" ")
    mail = f"{pid}@thirdwave.example"  # the same address Graph gives (users/{id}.mail)
    return {"id": user_id(pid), "name": p["name"], "aadObjectId": guid("user", pid), "givenName": given,
            "surname": surname or None, "email": mail, "userPrincipalName": mail, "tenantId": TENANT_ID,
            "userRole": "user"}


async def deliver(conn, msg: dict, bot_url: str, service_url: str) -> None:
    """Send one message to Max. Like Teams, waits for Max's answer to the POST (Max replies through /v3 meanwhile)."""
    try:
        activity = build_activity(conn, msg, service_url)
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(bot_url, json=activity)
        if r.status_code >= 300:
            log.warning("Max answered %s for message %s: %s", r.status_code, msg["id"], r.text[:200])
    except httpx.HTTPError as e:
        log.warning("Max is not reachable at %s (%s)", bot_url, e.__class__.__name__)
    except Exception:
        log.exception("could not deliver message %s to Max", msg["id"])


def build_member_event(conn, tid: str, pid: str, added: bool, service_url: str) -> dict:
    """The conversationUpdate Teams sends a bot installed in a team when someone joins or leaves the team
    (channelData.eventType teamMemberAdded / teamMemberRemoved; the conversation is the team's General channel)."""
    t = store.team(conn, tid)
    general = store.general_channel(conn, tid)
    who = store.person(conn, pid)
    member = {"id": user_id(pid), "name": who["name"], "aadObjectId": guid("user", pid)}
    team_id = conversation_id("channel", general)
    return {
        "type": "conversationUpdate",
        "id": str(uuid.uuid4()),
        "channelId": "msteams",
        "serviceUrl": service_url,
        "from": {"id": user_id(pid), "aadObjectId": guid("user", pid)},
        "conversation": {"id": team_id, "conversationType": "channel", "isGroup": True, "tenantId": TENANT_ID},
        "recipient": {"id": BOT_ID, "name": "Max"},
        ("membersAdded" if added else "membersRemoved"): [member],
        "channelData": {"tenant": {"id": TENANT_ID}, "eventType": "teamMemberAdded" if added else "teamMemberRemoved",
                        "team": {"id": team_id, "name": t["name"], "aadGroupId": guid("team", tid)}},
    }


def build_chat_member_event(conn, cid: str, pid: str, added: bool, by: str, service_url: str) -> dict:
    """The conversationUpdate Teams sends a bot in a group chat when someone is added to or removed from the chat
    (membersAdded / membersRemoved; the conversation is the chat itself). Whether they got the history is not in
    it: Max reads that from Graph (the chat's members, visibleHistoryStartDateTime)."""
    who = store.person(conn, pid)
    member = {"id": user_id(pid), "name": who["name"], "aadObjectId": guid("user", pid)}
    return {
        "type": "conversationUpdate",
        "id": str(uuid.uuid4()),
        "channelId": "msteams",
        "serviceUrl": service_url,
        "from": {"id": user_id(by), "aadObjectId": guid("user", by)},
        "conversation": {"id": conversation_id("chat", cid), "conversationType": "groupChat", "isGroup": True,
                         "tenantId": TENANT_ID},
        "recipient": {"id": BOT_ID, "name": "Max"},
        ("membersAdded" if added else "membersRemoved"): [member],
        "channelData": {"tenant": {"id": TENANT_ID}},
    }


# ---------------------------------------------------------------- from Max

QUOTE = re.compile(r'^\s*<quoted messageId="(\d+)"\s*/>\s*')
AT = re.compile(r"<at>([^<]+)</at>")


def make_router(conn, live, notifier=None) -> APIRouter:
    router = APIRouter()

    async def json_body(request: Request) -> dict:
        """Only JSON, like the real service (also stops simple cross-site form posts from a web page)."""
        if not request.headers.get("content-type", "").lower().startswith("application/json"):
            raise HTTPException(415, "send JSON (Content-Type: application/json)")
        body = await request.json()
        if not isinstance(body, dict):
            raise HTTPException(400, "the activity must be a JSON object")
        return body

    def place(conv: str) -> tuple[str, str, str | None]:
        try:
            kind, where, thread = parse_conversation(conv)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not _exists(conn, kind, where):
            raise HTTPException(404, f"no conversation {conv}")
        if kind == "chat" and (store.chat(conn, where)["kind"] == "max") != conv.startswith("a:"):
            raise HTTPException(404, f"no conversation {conv}")  # one id per chat: "a:" only for 1:1 with Max
        if not store.can_see(conn, "max", kind, where):
            raise HTTPException(403, "Max is not in this conversation")
        return kind, where, thread

    def own_message(mid: str, kind: str, where: str) -> dict:
        try:
            msg = store.get_message(conn, mid)
        except store.NotFound:
            raise HTTPException(404, f"no message {mid}")
        if (msg["where_kind"], msg["where_id"]) != (kind, where):
            raise HTTPException(404, f"no message {mid} in this conversation")
        if msg["author"] != "max":
            raise HTTPException(403, "a bot can only change its own messages")
        return msg

    def thread_of(kind: str, where: str, mid: str | None) -> str | None:
        """Replying to a channel message puts the answer in that message's thread."""
        if kind != "channel" or not mid:
            return None
        try:
            m = store.get_message(conn, mid)
        except store.NotFound:
            raise HTTPException(404, f"no message {mid}")
        if (m["where_kind"], m["where_id"]) != (kind, where):
            raise HTTPException(404, f"no message {mid} in this conversation")
        return m["thread_id"] or m["id"]

    async def create(conv: str, body: dict, reply_to: str | None = None) -> dict:
        kind, where, thread = place(conv)
        if body.get("type") != "typing":  # a typing notice's replyToId doesn't matter
            thread = thread or thread_of(kind, where, reply_to or body.get("replyToId"))
        stream = _stream_info(body)
        personal = kind == "chat" and store.chat(conn, where)["kind"] == "max"
        if stream is not None and not personal:
            raise HTTPException(403, "Streaming is not allowed in this conversation (only in 1:1 chats)")
        sid = (stream or {}).get("streamId") or (body.get("id") if stream is not None else None)
        if body.get("type") == "typing":
            if stream is None:
                await live.send({"type": "typing", "kind": kind, "where": where, "thread_id": thread, "who": "max"}, kind, where)
                return {}
            if not sid:  # first chunk: the answer gets its real message id now (hidden until final)
                sid = store.post(conn, "max", kind, where, "", pending=True)["id"]
            else:
                own_message(sid, kind, where)
            await live.send({"type": "stream", "kind": kind, "where": where, "thread_id": thread,
                             "stream_id": sid, "text": body.get("text", "")}, kind, where)
            return {"id": sid}
        if body.get("type", "message") != "message":
            return {}
        text = body.get("text") or ""
        quote_id = None
        m = QUOTE.match(text)
        if m:
            quote_id, text = m.group(1), text[m.end():]
        for e in body.get("entities") or []:
            if e.get("type") == "quotedReply":
                quote_id = (e.get("quotedReply") or {}).get("messageId") or quote_id
        text = AT.sub(r"@\1", text)
        members = set(store.members_of(conn, kind, where))
        mentions = [p for p in (_pid_of(conn, (e.get("mentioned") or {}).get("id", ""))
                                for e in body.get("entities") or [] if e.get("type") == "mention")
                    if p in members and p != "max"]
        flags = {"ai_label": _ai_generated(body), "feedback": _feedback(body), "citations": _citations(body)}
        try:
            if sid:  # the final message of a stream
                own_message(sid, kind, where)
                msg = store.finish(conn, sid, text, attachments=body.get("attachments"), quote_id=quote_id,
                                   mentions=mentions, **flags)
            else:
                msg = store.post(conn, "max", kind, where, text, thread_id=thread, quote_id=quote_id,
                                 mentions=mentions, attachments=body.get("attachments") or None, **flags)
        except store.NotAllowed as e:
            raise HTTPException(400, str(e))
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        await live.send({"type": "message", "message": msg, "stream_id": sid}, kind, where)
        await _note(msg, "created")
        return {"id": msg["id"]}

    async def _note(msg: dict, change: str) -> None:
        if notifier is not None:
            await notifier.changed(msg["where_kind"], msg["where_id"], msg, change)

    @router.post("/v3/conversations")
    async def create_conversation(request: Request):
        """Bot Framework "create conversation": the bot opens a person's 1:1 chat with it (a proactive message). Like
        Teams, only for someone the bot is installed for (here: who has a 1:1 chat with Max). The member is given by
        their Teams id (29:...) or their Entra (AAD) object id. Returns the conversation id."""
        body = await json_body(request)
        members = body.get("members") or []
        if body.get("isGroup") or len(members) != 1:
            raise HTTPException(400, "only a 1:1 conversation with one person can be created here")
        want = {str(members[0].get("id") or ""), str(members[0].get("aadObjectId") or "")} - {""}
        pid = next((p["id"] for p in store.everyone(conn) if {user_id(p["id"]), guid("user", p["id"])} & want), None)
        if pid is None:
            raise HTTPException(404, "no such person")
        try:
            store.chat(conn, f"max-{pid}")
        except store.NotFound:
            raise HTTPException(403, "Max is not installed for this person")
        return {"id": f"a:max-{pid}"}

    @router.post("/v3/conversations/{conv}/activities")
    async def send_to_conversation(conv: str, request: Request):
        return await create(conv, await json_body(request))

    @router.post("/v3/conversations/{conv}/activities/{mid}")
    async def reply_to_activity(conv: str, mid: str, request: Request):
        return await create(conv, await json_body(request), reply_to=mid)

    @router.put("/v3/conversations/{conv}/activities/{mid}")
    async def update_activity(conv: str, mid: str, request: Request):
        body = await json_body(request)
        kind, where, _ = place(conv)
        old = own_message(mid, kind, where)
        text = AT.sub(r"@\1", body.get("text") or "")
        try:
            if old["pending"]:  # the SDK's fallback when a stream times out: the final text as an edit of the stream
                msg = store.finish(conn, mid, text, attachments=body.get("attachments"),
                                   ai_label=_ai_generated(body), feedback=_feedback(body), citations=_citations(body))
                await live.send({"type": "message", "message": msg, "stream_id": mid}, kind, where)
                await _note(msg, "created")
                return {"id": mid}
            msg = store.edit(conn, mid, text, body.get("attachments"), citations=_citations(body),
                             ai_label=_ai_generated(body), feedback=_feedback(body))   # the whole activity is replaced
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        except store.NotAllowed as e:
            raise HTTPException(400, str(e))
        await live.send({"type": "update", "message": msg}, msg["where_kind"], msg["where_id"])
        await _note(msg, "updated")
        return {"id": mid}

    def people_in(conv: str) -> list[str]:
        """A conversation's members as Teams lists them for the bot: the people of the channel (any thread of it)
        or chat, without the bot itself."""
        kind, where, _ = place(conv)
        return [p for p in store.members_of(conn, kind, where) if p != "max"]

    @router.get("/v3/conversations/{conv}/members")
    async def conversation_members(conv: str):
        return [member_account(conn, p) for p in people_in(conv)]

    @router.get("/v3/conversations/{conv}/members/{member}")
    async def conversation_member(conv: str, member: str):
        p = next((p for p in people_in(conv) if member in (user_id(p), guid("user", p))), None)
        if p is None:
            raise HTTPException(404, f"{member} is not a member of this conversation")
        return member_account(conn, p)

    @router.get("/v3/conversations/{conv}/pagedmembers")
    @router.get("/v3/conversations/{conv}/pagedMembers")  # the Teams SDK's spelling
    async def paged_members(conv: str, pageSize: int = 200, continuationToken: str | None = None):  # noqa: N803
        everyone = people_in(conv)
        try:
            start = int(continuationToken or 0)
        except ValueError:
            raise HTTPException(400, "bad continuationToken")
        size = max(1, min(pageSize, 500))
        out: dict = {"members": [member_account(conn, p) for p in everyone[start:start + size]]}
        if start + size < len(everyone):
            out["continuationToken"] = str(start + size)
        return out

    @router.delete("/v3/conversations/{conv}/activities/{mid}")
    async def delete_activity(conv: str, mid: str):
        kind, where, _ = place(conv)
        own_message(mid, kind, where)
        msg = store.delete(conn, mid)
        await live.send({"type": "update", "message": msg}, msg["where_kind"], msg["where_id"])
        await _note(msg, "deleted")
        return {}

    return router


def _ai_generated(body: dict) -> bool:
    """Teams shows "AI generated" when the bot adds this entity (the SDK's add_ai_generated())."""
    return any(e.get("type") == "https://schema.org/Message" and "AIGeneratedContent" in (e.get("additionalType") or [])
               for e in body.get("entities") or [])


FEEDBACK_DEFAULT, FEEDBACK_CUSTOM = 1, 2


def _feedback(body: dict) -> int:
    """Teams shows 👍/👎 when the bot turns on the feedback loop: 0 = off, 1 = Teams' form, 2 = the bot's own form
    (Teams asks the bot for it: message/fetchTask)."""
    data = body.get("channelData") or {}
    loop = data.get("feedbackLoop")
    if isinstance(loop, dict) and loop.get("type") == "custom":
        return FEEDBACK_CUSTOM
    return FEEDBACK_DEFAULT if loop or data.get("feedbackLoopEnabled") is True else 0


def _citations(body: dict) -> list[dict]:
    """Teams' citations (the SDK's add_citation()): numbered claims on the schema.org Message entity.
    Kept as {n, title, abstract, url, keywords}; only web links are kept as links."""
    out = {}
    for e in body.get("entities") or []:
        if e.get("type") != "https://schema.org/Message":
            continue
        for claim in e.get("citation") or []:
            a = claim.get("appearance") or {}
            n = claim.get("position")
            if not isinstance(n, int) or isinstance(n, bool) or n < 1 or not isinstance(a.get("name"), str):
                continue
            url = a.get("url")
            out[n] = {"n": n, "title": a["name"], "abstract": a.get("abstract") if isinstance(a.get("abstract"), str) else "",
                      "url": url if isinstance(url, str) and url.startswith(("https://", "http://")) else None,
                      "keywords": [k for k in a.get("keywords") or [] if isinstance(k, str)]}
    return [out[n] for n in sorted(out)][:MAX_CITATIONS]


def _stream_info(body: dict) -> dict | None:
    for e in body.get("entities") or []:
        if e.get("type") == "streaminfo":
            return e
    return None


def _exists(conn, kind: str, where: str) -> bool:
    try:
        store.channel(conn, where) if kind == "channel" else store.chat(conn, where)
        return True
    except store.NotFound:
        return False


def _pid_of(conn, teams_id: str) -> str | None:
    if teams_id == BOT_ID:
        return "max"
    for p in store.people(conn):
        if user_id(p["id"]) == teams_id:
            return p["id"]
    return None


def start_delivery(tasks: set, conn, msg: dict, bot_url: str | None, service_url: str) -> None:
    """Fire and forget (the screen must not wait for Max). Keeps a reference so the task isn't lost."""
    if not bot_url or not should_deliver(conn, msg):
        return
    task = asyncio.create_task(deliver(conn, msg, bot_url, service_url))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
