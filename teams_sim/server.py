"""
The simulated Teams server (port 5100): the Teams screens, a small API for them, live updates, and the fake
Microsoft bot service Max talks to. Start it with `python run.py start`.

  GET  /api/state?as=prince                  who I am, my departments + channels, my chats, everyone
  GET  /api/channels/{id}/threads?as=...     posts with replies
  GET  /api/chats/{id}/messages?as=...
  POST /api/messages                         {as, kind, where, text, thread_id?, quote_id?, mentions?}
  POST /api/messages/{id}/delete             {as}: the author deletes their message (Max gets the change note)
  POST /api/chats/{id}/members               {as, person, action: add|remove, history: all|none}: a group / meeting chat's
                                             member adds / removes someone (Max gets the conversationUpdate)
  POST /api/feedback                         {as, message_id, reaction: like|dislike, text, inputs?}: the 👍/👎 form -> Max
  POST /api/feedback-form                    {as, message_id, reaction}: Max's own form (message/fetchTask) -> the dialog
  POST /api/card-action                      {as, message_id, verb, data, trigger: manual|automatic}: a card button
                                             (or a card refreshing for this person) -> Max; returns Max's answer
  GET  /api/links?as=...&url=...             a Teams / SharePoint link (Max's citations) -> where it points
  POST /api/reset                            back to the start set (?fresh=1: always rebuilt from the world);
                                             also undoes the setup page's changes in Max (POST /setup/reset)
  GET  /api/max/setup?as=  | POST /api/max/setup/{screen} {as, version, changes}   the setup page (Step 10), relayed
  GET  /api/max/setup/changes?as=            to Max as the person (X-Max-User), status and JSON unchanged
  POST /api/max/plans/decisions/{id}/remove  {as, channel}: "Remove" on a decision in the Plans tab
  GET  /api/clock | POST /api/clock          time travel: {to: hour|tomorrow_9|monday_9|back|before_meeting, as?}
                                             or {at: iso} (forward only)
  GET  /api/calendar?as=&from=&to=           the person's meetings (Calendar screen)
  POST /api/calendar/{id}/respond            {as, response: accepted|tentativelyAccepted|declined}
  POST /api/calendar/{id}/cancel             {as, comment}: the organizer cancels
  GET  /api/mail?as=&folder=inbox|sent       the person's mail (Mail screen); POST /api/mail/{id}/read {as, read}
  GET  /api/outbound                         mail addressed outside the company (never delivered; should be 0)
  WS   /api/live?as=prince                   every new/changed message this person can see; "calendar", "mail",
                                             "chats", "outbound" when those change
  /api/calls/...                             Teams calls (Step 12): join a meeting's call, the call page's socket,
                                             simulated people speaking; Max on his call socket (cloud/calls.py)
  /v3/...                                    the fake Bot Framework service (bot_connector.py)
  /graph/v1.0/...                            the fake Microsoft Graph Max reads with (graph.py, outlook.py)
  /                                          the screens (teams_sim/web/dist)
"""

from __future__ import annotations

import asyncio
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from teams_sim.cloud import bot_connector, clock, graph, links, store
from teams_sim.cloud.calls import Calls
from teams_sim.cloud.notify import Notifier
from teams_sim.cloud.outlook import Outlook

# All handlers are async on purpose: they all run on the one event loop, so the single SQLite connection is
# never used by two threads at once (sync handlers would run in a thread pool).

ROOT = Path(__file__).resolve().parents[1]
WEB_DIST = Path(__file__).resolve().parent / "web" / "dist"


class NewMessage(BaseModel):
    as_: str = Field(alias="as")  # the person posting
    kind: str
    where: str
    text: str = ""
    thread_id: str | None = None
    quote_id: str | None = None
    mentions: list[str] = []  # ignored: mentions are always read from the text (@Name of someone in that place)


class PersonOnly(BaseModel):
    as_: str = Field(alias="as")  # the person doing it


class Membership(BaseModel):
    team: str                         # the department, e.g. "sales"
    person: str                       # who joins or leaves, e.g. "omar"
    action: Literal["remove", "add"]


class ChatMembership(BaseModel):
    as_: str = Field(alias="as")      # a member of the chat who adds or removes someone
    person: str                       # who is added or removed, e.g. "omar"
    action: Literal["remove", "add"]
    history: Literal["all", "none"] = "all"   # add: with the chat history, or only from now on


class Feedback(BaseModel):
    as_: str = Field(alias="as")  # the person giving feedback
    message_id: str
    reaction: str                 # like | dislike
    text: str = Field("", max_length=4000)
    inputs: dict | None = None    # Max's own form: its input values (Teams sends them to Max as the feedback)


class FeedbackForm(BaseModel):
    as_: str = Field(alias="as")
    message_id: str
    reaction: str


class TimeTravel(BaseModel):
    to: Literal["hour", "tomorrow_9", "monday_9", "back", "before_meeting"] | None = None
    at: str | None = None              # an exact moment (ISO); time only moves forward
    as_: str | None = Field(None, alias="as")   # before_meeting: whose next meeting
    lead_min: int | None = Field(None, ge=0, le=24 * 60)  # before_meeting: minutes before it starts
                                                          # (none: Max's [briefs] lead_min + 1, just before the brief)


class Respond(BaseModel):
    as_: str = Field(alias="as")
    response: Literal["accepted", "tentativelyAccepted", "declined"]


class Cancel(BaseModel):
    as_: str = Field(alias="as")
    comment: str = Field("", max_length=2000)


class MailRead(BaseModel):
    as_: str = Field(alias="as")
    read: bool = True


class CardAction(BaseModel):
    as_: str = Field(alias="as")  # the person pressing the button / viewing the card
    message_id: str
    verb: str = ""                # automatic: taken from the card's refresh action instead (what Teams does)
    data: dict = {}
    trigger: str = "manual"       # manual = a button press, automatic = the card refreshes as this person views it


class Live:
    """Open browser tabs, each playing one person. Sends each change only to people who can see it, to all tabs
    at once. A tab that doesn't take an update in time is closed: it reconnects and reloads by itself, so one
    stuck tab can never hold up everyone else or silently miss updates."""

    def __init__(self, conn, send_timeout: float = 2):
        self.conn = conn
        self.send_timeout = send_timeout
        self.sockets: set[tuple[str, WebSocket]] = set()

    async def send(self, event: dict, kind: str, where: str) -> None:
        await self._send([e for e in list(self.sockets) if store.can_see(self.conn, e[0], kind, where)], event)

    async def send_all(self, event: dict) -> None:
        await self._send(list(self.sockets), event)

    async def send_to(self, people: list[str], event: dict) -> None:
        """Only these people's tabs (their calendar or mailbox changed)."""
        await self._send([e for e in list(self.sockets) if e[0] in people], event)

    async def _send(self, entries: list, event: dict) -> None:
        async def one(entry):
            try:
                await asyncio.wait_for(entry[1].send_json(event), timeout=self.send_timeout)
            except Exception:  # tab closed or stuck
                self.sockets.discard(entry)
                try:
                    await asyncio.wait_for(entry[1].close(code=1011), timeout=1)
                except Exception:
                    pass

        await asyncio.gather(*(one(e) for e in entries))


def _ignore_closed_tabs(loop) -> None:
    """Windows reports every browser tab that closes its connection as an error; it is normal. Hide only that."""
    previous = loop.get_exception_handler()

    def handler(loop, context):
        if isinstance(context.get("exception"), ConnectionResetError):
            return
        if previous:
            previous(loop, context)
        else:
            loop.default_exception_handler(context)

    loop.set_exception_handler(handler)


def create_app(db_path: str | Path | None = None, bot_url: str | None = None,
               service_url: str = "http://127.0.0.1:5100/", call_key: str | None = None,
               voice_url: str | None = None) -> FastAPI:
    """bot_url: where Max listens (None = Max not connected). service_url: this server, as Max should call it.
    call_key: the secret for Max's call socket (default: CALL_SOCKET_KEY). voice_url: the local voice server
    (default: VOICE_URL, else http://127.0.0.1:8400)."""
    db_path = Path(db_path or ROOT / "data" / "teams_sim.db")
    conn = store.connect(db_path)
    store.drop_unfinished(conn)
    live = Live(conn)
    notifier = Notifier(conn)  # Graph change notes to Max
    outlook = Outlook(conn, live, notifier)  # calendars and mailboxes
    deliveries: set = set()

    @asynccontextmanager
    async def lifespan(app):
        _ignore_closed_tabs(asyncio.get_running_loop())
        yield
        await calls.end_all()     # Max hears that the calls are over
        conn.close()

    app = FastAPI(title="Simulated Teams", lifespan=lifespan)
    app.state.conn, app.state.live, app.state.notifier = conn, live, notifier

    @app.middleware("http")
    async def json_only(request, call_next):
        """Changes must be JSON. A web page can make "simple" cross-site form posts without asking first;
        requiring JSON stops any page open on this PC from posting or resetting behind your back."""
        if request.method in ("POST", "PUT", "PATCH") and                 not request.headers.get("content-type", "").lower().startswith("application/json"):
            return JSONResponse({"detail": "send JSON (Content-Type: application/json)"}, status_code=415)
        return await call_next(request)

    def need_person(pid: str) -> dict:
        try:
            p = store.person(conn, pid)
        except store.NotFound:
            raise HTTPException(404, f"no person {pid!r}")
        if p["is_bot"]:
            raise HTTPException(403, "bots use the Bot Framework API")
        if not p["playable"]:
            raise HTTPException(403, f"{p['name']} is part of the history and can't be played")
        return p

    def need_access(pid: str, kind: str, where: str) -> None:
        need_person(pid)
        if not store.can_see(conn, pid, kind, where):
            raise HTTPException(403, f"{pid} can't see {kind} {where}")

    @app.get("/api/state")
    async def state(as_: str = Query(alias="as")):
        me = need_person(as_)
        me = {**me, "teams_id": bot_connector.user_id(as_)}  # how Teams knows this person (cards' refresh.userIds)
        return {"me": me, "people": store.people(conn), "directory": store.directory(conn),
                "teams": store.teams_for(conn, as_), "chats": store.chats_for(conn, as_)}

    def with_my_votes(pid: str, msgs: list[dict]) -> list[dict]:
        """Each of Max's answers says which thumb this person pressed (Teams shows it filled)."""
        votes = store.my_votes(conn, pid)
        mark = lambda m: {**m, "my_reaction": votes.get(m["id"])}  # noqa: E731
        return [{**mark(m), "replies": [mark(r) for r in m["replies"]]} if "replies" in m else mark(m) for m in msgs]

    @app.get("/api/channels/{cid}/threads")
    async def threads(cid: str, as_: str = Query(alias="as")):
        need_access(as_, "channel", cid)
        return with_my_votes(as_, store.channel_threads(conn, cid))

    @app.get("/api/channels/{cid}/files")
    async def channel_files(cid: str, as_: str = Query(alias="as")):
        need_access(as_, "channel", cid)
        return store.channel_files(conn, cid)

    @app.get("/api/files/{fid}")
    async def download(fid: str, as_: str = Query(alias="as"), v: int | None = None):
        need_person(as_)
        if not store.can_see_file(conn, as_, fid):  # first: outsiders learn nothing about versions
            raise HTTPException(403 if store.file_exists(conn, fid) else 404, f"{as_} can't see file {fid}")
        try:
            f = store.file_version(conn, fid, v)
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        return FileResponse(f["path"], filename=f["name"], content_disposition_type="inline")

    @app.get("/api/chats/{cid}/messages")
    async def chat_messages(cid: str, as_: str = Query(alias="as")):
        need_access(as_, "chat", cid)
        since = store.chat(conn, cid)["since"].get(as_)   # added without the history (Step 11): from then on only
        msgs = store.chat_messages(conn, cid)
        return with_my_votes(as_, [m for m in msgs if not since or m["created_at"] >= since])

    def feedback_target(person: str, message_id: str, reaction: str) -> dict:
        need_person(person)
        try:
            msg = store.get_message(conn, message_id)
        except store.NotFound:
            raise HTTPException(404, f"no message {message_id}")
        if not store.can_see(conn, person, msg["where_kind"], msg["where_id"]):
            raise HTTPException(403, f"{person} can't see this message")
        if msg["author"] != "max" or not msg["feedback"] or msg["deleted"] or msg["pending"]:
            raise HTTPException(400, "this message doesn't ask for feedback")
        if reaction not in store.REACTIONS:
            raise HTTPException(400, f"reaction must be one of {store.REACTIONS}")
        if not bot_url:
            raise HTTPException(503, "Max is not connected")
        return msg

    @app.post("/api/feedback-form")
    async def feedback_form(body: FeedbackForm):
        """Max asked for his own feedback form: like Teams, ask Max for the dialog (message/fetchTask invoke) and
        return it ({title, card}) for the person to fill in."""
        msg = feedback_target(body.as_, body.message_id, body.reaction)
        if msg["feedback"] != bot_connector.FEEDBACK_CUSTOM:
            raise HTTPException(400, "this message uses Teams' own feedback form")
        activity = bot_connector.build_feedback_form_invoke(conn, msg, body.as_, body.reaction, service_url)
        status, answer = await bot_connector.invoke(bot_url, activity)
        task = (answer or {}).get("task") if isinstance(answer, dict) else None
        if not 200 <= status < 300 or not isinstance(task, dict) or task.get("type") != "continue":
            raise HTTPException(502, "Max didn't return a form" if status else "Max is not reachable")
        value = task.get("value") or {}
        card = (value.get("card") or {}).get("content")
        if not isinstance(card, dict):
            raise HTTPException(502, "Max's form has no card")
        return {"title": value.get("title") or "Feedback", "card": card}

    @app.post("/api/feedback")
    async def feedback(body: Feedback):
        """The feedback form was sent (Teams' default one, or Max's own with its inputs): Teams hands it to the bot
        as an invoke (message/submitAction) and waits for its answer."""
        msg = feedback_target(body.as_, body.message_id, body.reaction)
        inputs = {k: v for k, v in (body.inputs or {}).items() if isinstance(k, str)} or None
        activity = bot_connector.build_feedback_invoke(conn, msg, body.as_, body.reaction, body.text, service_url,
                                                       inputs)
        status = await bot_connector.send_and_wait(bot_url, activity)
        if not 200 <= status < 300:
            raise HTTPException(502, "Max didn't take the feedback" if status else "Max is not reachable")
        text = str((inputs or {}).get("feedbackText") or body.text)
        return store.vote(conn, body.as_, msg["id"], body.reaction, text)

    @app.post("/api/card-action")
    async def card_action(body: CardAction):
        """An Action.Execute on Max's card: Teams sends Max an adaptiveCard/action invoke, waits for the answer and
        shows the person what Max returned (a card in place of this one, or a short message)."""
        need_person(body.as_)
        try:
            msg = store.get_message(conn, body.message_id)
        except store.NotFound:
            raise HTTPException(404, f"no message {body.message_id}")
        if not store.can_see(conn, body.as_, msg["where_kind"], msg["where_id"]):
            raise HTTPException(403, f"{body.as_} can't see this message")
        card = bot_connector.card_of(msg)
        if msg["author"] != "max" or card is None or msg["deleted"] or msg["pending"]:
            raise HTTPException(400, "this message has no card of Max's")
        if body.trigger not in bot_connector.TRIGGERS:
            raise HTTPException(400, f"trigger must be one of {bot_connector.TRIGGERS}")
        verb, data = body.verb, body.data
        if body.trigger == "automatic":  # only for the people the card refreshes for, with the card's own action
            if not bot_connector.refreshes_for(card, body.as_):
                raise HTTPException(400, "this card doesn't refresh for this person")
            action = bot_connector.refresh_of(card)["action"]
            verb, data = action.get("verb") or "", action.get("data") if isinstance(action.get("data"), dict) else {}
        elif not verb:
            raise HTTPException(400, "a button needs a verb")
        if not bot_url:
            raise HTTPException(503, "Max is not connected")
        activity = bot_connector.build_card_invoke(conn, msg, body.as_, verb, data, body.trigger, service_url)
        status, answer = await bot_connector.invoke(bot_url, activity)
        if status == 0:
            raise HTTPException(502, "Max is not reachable")
        code = answer.get("statusCode") if isinstance(answer, dict) else None
        if not 200 <= status < 300 or code != 200:  # Max's error (or an HTTP error): passed on as it is
            return JSONResponse(answer if isinstance(answer, dict) else {"detail": "Max didn't answer"},
                                status_code=code if isinstance(code, int) and code >= 400 else status if status >= 400 else 502)
        kind = {bot_connector.CARD: dict, "application/vnd.microsoft.activity.message": str}.get(answer.get("type"))
        if kind is None or not isinstance(answer.get("value"), kind):
            raise HTTPException(502, f"Max answered with an unknown type {answer.get('type')!r}")
        return answer

    @app.get("/api/links")
    async def open_link(url: str, as_: str = Query(alias="as")):
        """Where a Teams or SharePoint link points (Max's citations), if this person may open it."""
        need_person(as_)
        try:
            to = links.resolve(conn, url)
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        kind, where = ("channel", to["channel"]) if to["type"] == "file" else (to["kind"], to["where"])
        if not store.can_see(conn, as_, kind, where):
            raise HTTPException(403, "you don't have access to this")
        return to

    @app.post("/api/messages")
    async def new_message(body: NewMessage):
        need_access(body.as_, body.kind, body.where)
        try:
            mentions = store.find_mentions(conn, body.text, body.kind, body.where)  # only people really tagged
            msg = store.post(conn, body.as_, body.kind, body.where, body.text, thread_id=body.thread_id,
                             quote_id=body.quote_id, mentions=mentions)
        except (store.NotAllowed, store.NotFound) as e:
            raise HTTPException(400, str(e))
        await live.send({"type": "message", "message": msg}, msg["where_kind"], msg["where_id"])
        await notifier.changed(msg["where_kind"], msg["where_id"], msg, "created")
        bot_connector.start_delivery(deliveries, conn, msg, bot_url, service_url)
        return msg

    @app.post("/api/messages/{mid}/delete")
    async def delete_message(mid: str, body: PersonOnly):
        """A person deletes their own message (Step 11: behaviour scenario B21), as in Teams: only its author may;
        Graph then shows it with deletedDateTime and an empty body, and Max gets Teams' change note."""
        need_person(body.as_)
        try:
            msg = store.get_message(conn, mid)
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        if msg["author"] != body.as_:
            raise HTTPException(403, "only the author can delete a message")
        if msg.get("deleted"):
            return msg
        msg = store.delete(conn, mid)
        await live.send({"type": "update", "message": msg}, msg["where_kind"], msg["where_id"])
        await notifier.changed(msg["where_kind"], msg["where_id"], msg, "deleted")
        return msg

    @app.post("/api/members")
    async def change_members(body: Membership):
        """A TEST route (no screen uses it, and nobody is checked as a team owner): someone leaves or joins a
        department, the members change and Max gets Teams' conversationUpdate (membersRemoved / membersAdded), as
        when a team owner changes it in Teams. The memory test uses it for a person who left."""
        try:
            changed = store.set_team_member(conn, body.team, body.person, body.action == "add")
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        except store.NotAllowed as e:
            raise HTTPException(400, str(e))
        told = None                              # Max's HTTP answer (0 = not reachable, None = not told)
        if changed and bot_url:
            event = bot_connector.build_member_event(conn, body.team, body.person, body.action == "add", service_url)
            told = await bot_connector.send_and_wait(bot_url, event)
        return {"changed": changed, "max": told}

    @app.post("/api/chats/{chat_id}/members")
    async def change_chat_members(chat_id: str, body: ChatMembership):
        """A TEST route (Step 11, late joiners): a member of a group chat adds someone (with all of the history or
        none of it: Graph's visibleHistoryStartDateTime, none = the moment added) or removes someone. Max gets Teams'
        conversationUpdate in that chat. 400 for a chat that isn't a group or meeting chat, or for Max himself."""
        try:
            store.chat(conn, chat_id)
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        need_access(body.as_, "chat", chat_id)
        try:
            before = store.chat(conn, chat_id)["members"]
            changed = store.set_chat_member(conn, chat_id, body.person, body.action == "add",
                                            with_history=body.history == "all")
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        except store.NotAllowed as e:
            raise HTTPException(400, str(e))
        told = None                              # Max's HTTP answer (0 = not reachable, None = not told)
        if changed:
            await live.send_to(sorted(set(before) | {body.person}), {"type": "chats"})
            if bot_url:
                event = bot_connector.build_chat_member_event(conn, chat_id, body.person, body.action == "add",
                                                              body.as_, service_url)
                told = await bot_connector.send_and_wait(bot_url, event)
        c = store.chat(conn, chat_id)
        return {"changed": changed, "max": told, "members": c["members"], "since": c["since"]}

    start_set: list[sqlite3.Connection] = []   # a pinned day's start set, saved after the first full reset

    @app.post("/api/reset")
    async def reset(fresh: bool = False):
        """Back to the start set. On a pinned day (TEAMS_SIM_TODAY: tests) the start set never changes, so it is
        saved (SQLite online backup, in memory) after the first full reset and later resets restore it in place:
        the same open database, no file swapped (a browser test resets before every test). ?fresh=1, or real
        time (the start set slides with the clock), always rebuilds it from the world."""
        clock.set_offset(0)       # back to the real time
        await calls.end_all()     # Step 12: running calls end (Max is told)
        if start_set and not fresh and os.environ.get("TEAMS_SIM_TODAY"):
            start_set[0].backup(conn)
        else:
            store.reset(conn)
            if os.environ.get("TEAMS_SIM_TODAY"):
                saved = sqlite3.connect(":memory:", check_same_thread=False)
                conn.backup(saved)
                for old in start_set:
                    old.close()
                start_set[:] = [saved]
        await live.send_all({"type": "reset"})
        await notifier.missed()  # everything changed at once: subscribers catch up
        if max_base is not None:  # Step 10: the setup page's changes in Max go too (best effort: Max may be off)
            try:
                async with httpx.AsyncClient(timeout=120) as client:
                    await client.post(f"{max_base}/setup/reset", json={})
            except httpx.HTTPError:
                pass
        return {"ok": True}

    max_base = bot_url.rsplit("/api/", 1)[0] if bot_url else None
    calls = Calls(conn, max_base=max_base,
                  call_key=os.environ.get("CALL_SOCKET_KEY", "") if call_key is None else call_key,
                  voice_url=voice_url or os.environ.get("VOICE_URL") or "http://127.0.0.1:8400")
    app.state.calls = calls

    async def relay(method: str, path_: str, as_: str, body: dict | None = None,
                    params: dict | None = None) -> JSONResponse:
        """Step 10: the setup page and "Remove" ask Max as this person (header X-Max-User: their AAD id; a body never
        carries who); Max's status code and JSON come back unchanged (the page shows its {error, fields})."""
        if max_base is None:
            return JSONResponse({"error": "Max is not connected"}, status_code=503)
        need_person(as_)
        headers = {"X-Max-User": bot_connector.guid("user", as_)}
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                r = await client.request(method, f"{max_base}{path_}", headers=headers, params=params,
                                         json=body if method != "GET" else None)
        except httpx.HTTPError:
            return JSONResponse({"error": "Max is not reachable (is it running? python run.py start)"},
                                status_code=503)
        try:
            data = r.json()
        except ValueError:
            data = {"error": r.text[:200]}
        return JSONResponse(data, status_code=r.status_code)

    async def ask_max(path_: str, params: dict) -> dict:
        """The search page asks Max (like a Teams tab would): the person as their AAD user id, never a name."""
        if max_base is None:
            raise HTTPException(503, "Max is not connected")
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                r = await client.get(f"{max_base}{path_}", params=params)
        except httpx.HTTPError:
            raise HTTPException(503, "Max is not reachable (is it running? python run.py start)")
        if r.status_code >= 400:
            raise HTTPException(r.status_code, r.text[:200])
        return r.json()

    def clock_state() -> dict:
        """The simulated time, plus the settings the screens need: the team's time zone ([time]) and how long
        before a meeting Max posts its brief ([briefs] lead_min)."""
        tz, start = clock.team_time()                  # the [time] settings: the label and "Tomorrow 09:00"
        return {"now": clock.now().isoformat(timespec="seconds"), "offset_s": clock.offset_s(), "tz": tz.key,
                "team_timezone": tz.key, "brief_lead_min": clock.brief_lead_min(), "start": f"{start:%H:%M}"}

    @app.get("/api/clock")
    async def get_clock():
        """The simulated time (Dev tools: time travel)."""
        return clock_state()

    @app.post("/api/clock")
    async def time_travel(body: TimeTravel):
        """Time travel (simulator only): +1 hour, tomorrow 9:00, Monday 9:00, back to now, an exact moment
        {"at": iso}, or {"to": "before_meeting", "as": person} = lead_min (default: [briefs] lead_min + 1) minutes
        before that person's next meeting. Max shares the offset and is asked to look for due jobs at once."""
        if (body.to is None) == (body.at is None):
            raise HTTPException(400, "send either to or at")
        target = body.at
        if body.to == "before_meeting":
            need_person(body.as_ or "")
            lead = timedelta(minutes=body.lead_min if body.lead_min is not None else clock.brief_lead_min() + 1)
            ev = store.next_meeting(conn, body.as_, store.iso_utc(clock.now() + lead))
            if ev is None:
                raise HTTPException(404, "no meeting coming up")
            target = (datetime.fromisoformat(ev["start_at"].replace("Z", "+00:00")) - lead).isoformat()
        try:
            clock.jump(None if target else body.to, at=target)
        except ValueError as e:
            raise HTTPException(400, str(e))

        async def tell_max():                    # in the background: Max's sends come back through this server
            try:
                async with httpx.AsyncClient(timeout=60) as client:
                    await client.post(f"{max_base}/jobs/tick", json={})
            except httpx.HTTPError:
                pass                             # Max looks again within [jobs] check_every_s anyway
        if max_base is not None:
            deliveries.add(task := asyncio.create_task(tell_max()))
            task.add_done_callback(deliveries.discard)
        await live.send_all({"type": "clock"})
        return clock_state()

    # ---------------------------------------------------------------- Calendar and Mail screens
    def day_start(value: str | None, default: datetime) -> str:
        """A date (2026-11-30, a Tokyo day) or a full time from the screen -> stored UTC time."""
        if not value:
            return store.iso_utc(default)
        try:
            t = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(400, f"bad date {value!r}")
        return store.iso_utc(t if t.tzinfo else t.replace(tzinfo=clock.team_time()[0]))

    @app.get("/api/calendar")
    async def calendar(as_: str = Query(alias="as"), from_: str | None = Query(None, alias="from"),
                       to: str | None = None):
        """The person's meetings between from and to (default: the next 2 weeks), with everyone's answers. A meeting
        the person cancelled as its organizer is still listed (struck through), though Graph no longer has it."""
        need_person(as_)
        now = clock.now()
        start, end = day_start(from_, now - timedelta(days=7)), day_start(to, now + timedelta(days=14))
        return [outlook.screen_event(e, as_) for e in store.events_for(conn, as_, start, end, include_deleted=True)]

    @app.post("/api/calendar/{copy_id}/respond")
    async def respond(copy_id: str, body: Respond):
        """Accept or decline as the person playing (people answer in Outlook / Teams, not through Max)."""
        need_person(body.as_)
        ev = outlook.respond(body.as_, copy_id, body.response, include_deleted=True)
        await outlook.announce_event(ev, "updated")
        return outlook.screen_event(ev, body.as_)

    @app.post("/api/calendar/{copy_id}/cancel")
    async def cancel(copy_id: str, body: Cancel):
        """The organizer cancels their meeting (a person's own action in Outlook)."""
        need_person(body.as_)
        ev, mids = outlook.cancel_event(body.as_, copy_id, body.comment, include_deleted=True)
        await outlook.announce_event(ev, "updated")
        await outlook.announce_mail(mids)
        return outlook.screen_event(ev, body.as_)

    @app.get("/api/mail")
    async def mail(as_: str = Query(alias="as"), folder: Literal["inbox", "sent"] = "inbox"):
        need_person(as_)
        box = store.mailbox(conn, as_, "sentitems" if folder == "sent" else "inbox")
        return [outlook.screen_mail(m) for m in box]

    @app.post("/api/mail/{copy_id}/read")
    async def mail_read(copy_id: str, body: MailRead):
        need_person(body.as_)
        outlook.own_mail(body.as_, copy_id)
        store.mark_read(conn, copy_id, body.read)
        return {"ok": True}

    @app.get("/api/outbound")
    async def outbound():
        """Mail (or invites) addressed outside the company: never delivered, only counted (should stay 0)."""
        items = store.outbound(conn)
        return {"count": len(items), "items": items}

    @app.get("/api/max/status")
    async def max_status(as_: str | None = Query(None, alias="as")):
        """Max's state and counts; place and file names only those the person may see."""
        params = {}
        if as_:
            need_person(as_)
            params["user"] = bot_connector.guid("user", as_)
        return await ask_max("/knowledge/status", params)

    @app.get("/api/max/search")
    async def max_search(q: str, as_: str = Query(alias="as"), top: int = 8):
        need_person(as_)
        return await ask_max("/knowledge/search", {"q": q, "user": bot_connector.guid("user", as_), "top": top})

    @app.get("/api/max/plans")
    async def max_plans(channel: str, as_: str = Query(alias="as")):
        """The Plans tab asks Max (like a Teams channel tab): the plans of this channel, as this person."""
        need_access(as_, "channel", channel)
        return await ask_max("/plans", {"user": bot_connector.guid("user", as_),
                                        "channel": f"19:{channel}@thread.tacv2"})

    @app.get("/api/max/setup")
    async def max_setup(as_: str = Query(alias="as")):
        return await relay("GET", "/setup", as_)

    @app.get("/api/max/setup/changes")
    async def max_setup_changes(as_: str = Query(alias="as")):
        return await relay("GET", "/setup/changes", as_)

    @app.post("/api/max/setup/{screen}")
    async def max_setup_save(screen: str, body: dict):
        return await relay("POST", f"/setup/{screen}", str(body.get("as") or ""),
                           {"version": body.get("version"), "changes": body.get("changes")})

    @app.post("/api/max/plans/decisions/{decision_id}/remove")
    async def max_remove_decision(decision_id: int, body: dict):
        as_ = str(body.get("as") or "")
        channel = str(body.get("channel") or "")
        need_access(as_, "channel", channel)
        return await relay("POST", f"/plans/decisions/{decision_id}/remove", as_,
                           {"why": "asked", "channel": f"19:{channel}@thread.tacv2"})

    @app.websocket("/api/live")
    async def live_updates(ws: WebSocket, as_: str = Query(alias="as")):
        try:
            need_person(as_)
        except HTTPException:
            await ws.close(code=4404)
            return
        await ws.accept()
        entry = (as_, ws)
        live.sockets.add(entry)
        try:
            while True:
                await ws.receive_text()  # we only push; reading keeps the connection open
        except WebSocketDisconnect:
            pass
        finally:
            live.sockets.discard(entry)

    app.include_router(bot_connector.make_router(conn, live, notifier))
    app.include_router(notifier.router())
    app.include_router(graph.make_router(conn))
    app.include_router(outlook.router())
    app.include_router(calls.router())        # Step 12: Teams calls (the browser socket checks Origin itself)

    if WEB_DIST.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
    return app


def main() -> None:
    """Settings come from the environment (run.py start sets them): TEAMS_SIM_PORT, MAX_BOT_URL, TEAMS_SIM_DB."""
    import uvicorn

    port = int(os.environ.get("TEAMS_SIM_PORT", "5100"))
    app = create_app(db_path=os.environ.get("TEAMS_SIM_DB") or None,
                     bot_url=os.environ.get("MAX_BOT_URL", "http://127.0.0.1:3978/api/messages"),
                     service_url=f"http://127.0.0.1:{port}/")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
