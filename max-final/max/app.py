"""
Max, the bot program (port 3978). Built with Microsoft's Teams SDK for Python, so the same code runs against the
simulated Teams (TEAMS_MODE=sim, default) and real Teams (TEAMS_MODE=teams). Start: `python run.py start`
(or `python -m max.app`).

Step 5: Max answers questions from what he has read (max/agent), with sources. Without an AI model he says so.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message=r".*is in preview")  # the SDK announces preview features on import

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from microsoft_teams.api import MessageActivity
from microsoft_teams.api.activities.utils import StripMentionsTextOptions
from microsoft_teams.apps import ActivityContext, App, FastAPIAdapter

from max.agent.intake import Incoming
from max.agent.service import Answers
from max.config import ROOT, ConfigError, TeamsSettings, load_settings, load_teams_settings
from max.knowledge.service import Knowledge
from max.llm import LLM
from max.log import setup_logging
from max.store import runs as rs
from max.teams.answer import typing_activity
from max.teams.followups import FollowUps
from max.teams.hello import hello_text, should_answer

log = logging.getLogger("max.app")

# The SDK reads these from the environment (and loads .env on import). In simulator mode none of them may apply:
# real credentials would make the SDK fetch a real token and send it to whatever address an unsigned message names.
SIM_UNSAFE_ENV = ("CLIENT_ID", "CLIENT_SECRET", "TENANT_ID", "MANAGED_IDENTITY_CLIENT_ID", "SERVICE_URL",
                  "DANGEROUSLY_ALLOW_UNAUTHENTICATED_REQUESTS", "SKIP_AUTH")
LOCAL_HOSTS = {"127.0.0.1", "::1"}
LOCAL_NAMES = {"127.0.0.1", "localhost", "::1"}
QUOTED_TAG = re.compile(r'<quoted messageId="[^"]*"\s*/>\s*')


def _only_this_pc(web: FastAPI) -> None:
    """Simulator mode: answer only direct requests from this PC, JSON only. Blocks tunnels and proxies (they add
    Forwarded headers) and "simple" cross-site form posts from web pages."""

    @web.middleware("http")
    async def guard(request: Request, call_next):
        host = request.client.host if request.client else ""
        named = (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]").lower()
        if host not in LOCAL_HOSTS or "forwarded" in request.headers or "x-forwarded-for" in request.headers \
                or named not in LOCAL_NAMES:   # a web page using another name for this PC (DNS rebinding)
            return JSONResponse({"error": "simulator mode: only this PC"}, status_code=403)
        handshake = request.url.path == "/graph/notify" and "validationToken" in request.query_params
        if request.method == "POST" and not handshake and                 not request.headers.get("content-type", "").lower().startswith("application/json"):
            return JSONResponse({"error": "send JSON"}, status_code=415)
        return await call_next(request)


class ContextOut:
    """How a run talks to Teams while answering: through the incoming message's context (its conversation,
    service address and thread)."""

    def __init__(self, ctx: ActivityContext, app: App | None = None):
        self.ctx, self.app = ctx, app

    async def typing(self) -> None:
        await self.ctx.send(typing_activity())

    async def post(self, activity) -> str | None:
        sent = await self.ctx.send(activity)
        return getattr(sent, "id", None)

    async def update(self, message_id: str, activity) -> None:
        activity.id = message_id                    # an activity with an id updates that message (Teams SDK)
        await self.ctx.send(activity)

    async def members(self) -> list[dict]:
        a = self.ctx.activity
        return await conversation_members(self.app, a.service_url or "", a.conversation.id)


async def conversation_members(app: App | None, service_url: str, conversation: str) -> list[dict]:
    """Teams' member list of a conversation (Bot Framework): Teams ids (29:...) with their directory (AAD) ids."""
    if app is None:
        return []
    api = app.api.clone(service_url=service_url) if service_url and service_url.rstrip("/") != app.api.service_url else app.api
    found = await api.conversations.get_members(conversation)
    return [{"mri": m.id, "aad": getattr(m, "aad_object_id", None), "name": m.name} for m in found or []]


class CaptureOut:
    """Answer tests: the answer is kept, nothing is sent to Teams."""

    async def update(self, message_id: str, activity) -> None:
        return None

    async def members(self) -> list[dict]:
        return []

    async def typing(self) -> None:
        return None

    async def post(self, activity) -> str | None:
        return None


class ProactiveOut:
    """Max speaks first in a conversation (e.g. after a restart), with what the run row kept about it."""

    def __init__(self, app: App, run: dict):
        self.app, self.run = app, run

    async def typing(self) -> None:
        return None

    async def post(self, activity) -> str | None:
        from microsoft_teams.api import Account, ConversationAccount, ConversationReference
        from microsoft_teams.apps.activity_send import send_or_update_activity

        r = self.run
        conv = r["conversation"]
        ref = ConversationReference(channel_id="msteams", service_url=r["service_url"] or self.app.api.service_url,
                                    bot=Account(id=r["bot_id"] or (self.app.id or "")),
                                    conversation=ConversationAccount(id=conv))
        sent = await send_or_update_activity(self.app.api, activity, ref)
        return getattr(sent, "id", None)

    async def update(self, message_id: str, activity) -> None:
        activity.id = message_id
        await self.post(activity)

    async def members(self) -> list[dict]:
        return await conversation_members(self.app, self.run.get("service_url", ""), self.run["conversation"])


def incoming_from(a: MessageActivity) -> Incoming:
    """The parts of a Teams message the agent needs."""
    conv = a.conversation
    data = a.channel_data
    team = getattr(data, "team", None) if data else None
    channel = getattr(data, "channel", None) if data else None
    root = None
    if conv.conversation_type == "channel":
        root = conv.id.split(";messageid=", 1)[1] if ";messageid=" in conv.id else (a.reply_to_id or a.id)
    return Incoming(id=a.id, text=(a.text or "").strip(), conversation_id=conv.id,
                    conversation_type=conv.conversation_type or "personal",
                    asker_id=a.from_.aad_object_id or a.from_.id, asker_name=a.from_.name or "",
                    team_id=getattr(team, "aad_group_id", None), channel_id=getattr(channel, "id", None),
                    thread_root=root, asker_mri=a.from_.id or "")


def build_app(settings: TeamsSettings, knowledge: Knowledge | None = None,
              answers: Answers | None = None) -> tuple[App, FastAPI, uvicorn.Server]:
    web = FastAPI(title="Max")
    app_tasks: list[asyncio.Task] = []      # background loops started with the server (kept so they aren't lost)
    follow = None
    if answers is not None:                 # after Max answers someone in a shared place, a follow-up may come
        follow = FollowUps(answers.llm, answers.limits)
        answers.on_answer = lambda inc, text: follow.opened(inc.conversation_id, inc.asker_id, inc.asker_name, text) \
            if inc.conversation_type != "personal" else None
        # an approved post into another channel or chat: Max posts there himself (a proactive message)
        answers.out_to = lambda run, conversation: ProactiveOut(app, {**run, "conversation": conversation})

    @web.get("/health")
    def health():
        return {"ok": True, "teams_mode": settings.teams_mode}

    if knowledge is not None:
        @web.post("/graph/notify")
        async def graph_notes(request: Request):
            """Microsoft Graph's change notes. First the validation handshake: echo the token as plain text."""
            token = request.query_params.get("validationToken")
            if token is not None:
                return PlainTextResponse(token)
            kept = knowledge.sync.take(await request.json())
            return Response(status_code=202 if kept else 400)

    if knowledge is not None and settings.teams_mode == "sim":
        # The simulator's search page asks here (by the person's AAD id). Real Teams: Max's own tab with Teams
        # sign-in comes later; until then these routes exist only in simulator mode.
        @web.get("/knowledge/status")
        async def knowledge_status(user: str | None = None):
            return knowledge.summary(user)

        @web.get("/knowledge/search")
        async def knowledge_search(q: str, user: str, top: int = 8):
            hits = await knowledge.search(q, user, top=max(1, min(top, 40)))
            return {"question": q, "hits": hits}

    if answers is not None and settings.teams_mode == "sim":
        @web.post("/agent/ask")
        async def agent_ask(request: Request):
            """The answer test (tests/answer_quality.py) asks here: a question as a person in their 1:1 chat, with an
            optional conversation so far. Nothing is posted to Teams; the answer comes back with its sources."""
            import uuid

            body = await request.json()
            question, user = str(body.get("question") or "").strip(), str(body.get("user") or "")
            if not question or not user:
                return JSONResponse({"error": "question and user are required"}, status_code=400)
            mid = uuid.uuid4().hex
            inc = Incoming(id=mid, text=question, conversation_id=f"test:{mid}", conversation_type="personal",
                           asker_id=user, asker_name=str(body.get("name") or ""),
                           history=[str(h) for h in body.get("history") or []])
            started = time.monotonic()
            rid = await answers.take(inc, CaptureOut(), test=True)
            run = await answers.finished(rid)
            return {"answer": run["answer"], "status": run["status"], "state": run["state"], "error": run["error"],
                    "sources": run["sources"], "steps": run["steps"], "cost_usd": run["cost_usd"],
                    "seconds": round(time.monotonic() - started, 2), "trail": rs.trail(knowledge.conn, rid)}

    server = uvicorn.Server(uvicorn.Config(web, host=settings.bot_host, port=settings.bot_port, log_level="warning"))
    options: dict = {"http_server_adapter": FastAPIAdapter(app=web, server_factory=lambda _: server)}
    if settings.teams_mode == "sim":
        # The simulator can't sign messages the way Microsoft does, so signature checks are off. That is safe only
        # because Max then answers this PC alone (127.0.0.1, no proxies) and holds no real credentials.
        for name in SIM_UNSAFE_ENV:
            os.environ.pop(name, None)
        options["dangerously_allow_unauthenticated_requests"] = True
        _only_this_pc(web)
    else:
        # Real Teams: always check Microsoft's signature, whatever the environment says.
        options.update(client_id=settings.client_id, client_secret=settings.client_secret.get_secret_value(),
                       tenant_id=settings.tenant_id, dangerously_allow_unauthenticated_requests=False)
    app = App(**options)

    @app.on_message
    async def on_message(ctx: ActivityContext[MessageActivity]) -> None:
        a = ctx.activity
        conv_type = a.conversation.conversation_type
        mentioned = a.is_recipient_mentioned()
        if answers is None:  # no knowledge service (tests of the bare contract): Max just says hello
            if not should_answer(conv_type, mentioned):
                return
            sent = await ctx.send(hello_text(a.from_.name))
            if knowledge is not None and getattr(sent, "id", None):
                knowledge.sync.expect_echo(sent.id)
            return
        # Max gets every message of the places he is in: is this one for him? (follow-ups without @Max)
        entities = a.model_dump(by_alias=True, exclude_none=True).get("entities") or []
        me = a.recipient.id if a.recipient else ""
        others = any(e.get("type") == "mention" and (e.get("mentioned") or {}).get("id") not in (me, None)
                     for e in entities)
        quoted = [(e.get("quotedReply") or {}) for e in entities if e.get("type") == "quotedReply"]
        quotes_max = any(q.get("senderId") == me or (q.get("messageId") and knowledge is not None
                                                     and rs.by_answer(knowledge.conn, str(q["messageId"])))
                         for q in quoted)
        a.text = QUOTED_TAG.sub("", a.text or "")       # Teams puts <quoted messageId="…"/> into a quote-reply's text

        async def decide_and_take():
            """Teams wants its request answered quickly: the follow-up check (maybe an AI call) and the run happen
            in the background; answers come through the context."""
            ok, why = await follow.decide(conversation=a.conversation.id, kind=conv_type or "personal",
                                          sender=a.from_.aad_object_id or a.from_.id, text=a.text or "",
                                          mentioned=mentioned, mentions_others=others, quotes_max=quotes_max)
            if not ok:
                return
            a.strip_mentions_text(StripMentionsTextOptions(account_id=a.recipient.id))
            log.info("message in %s from %s (%s)", conv_type, a.from_.name, why)
            await answers.take(incoming_from(a), ContextOut(ctx, app), service_url=a.service_url or "",
                               bot_id=a.recipient.id if a.recipient else "")

        if conv_type == "personal" or mentioned:          # no check needed: straight in (keeps tests and logs simple)
            await decide_and_take()
        else:
            task = asyncio.create_task(decide_and_take())
            app_tasks.append(task)
            task.add_done_callback(lambda t: app_tasks.remove(t) if t in app_tasks else None)

    @app.on_message_submit_feedback
    async def on_feedback(ctx) -> None:
        """Teams' 👍/👎 under an answer (and the reason someone typed): kept for lessons (Step 7)."""
        a = ctx.activity
        if knowledge is None or a.value is None:
            return
        target = a.reply_to_id or ""
        run = rs.by_answer(knowledge.conn, target) if target else None
        text = str(a.value.action_value.feedback or "")
        try:  # Teams sends the typed reason as JSON text: {"feedbackText": "..."}
            import json
            parsed = json.loads(text) if text.strip().startswith("{") else None
            if isinstance(parsed, dict):
                text = str(parsed.get("feedbackText") or "")
        except ValueError:
            pass
        rs.add_feedback(knowledge.conn, message_id=target, run_id=run["id"] if run else None,
                        user_id=a.from_.aad_object_id or a.from_.id, reaction=str(a.value.action_value.reaction),
                        text=text)
        log.info("feedback %s on %s", a.value.action_value.reaction, target)

    if answers is not None:
        @app.on_card_action_execute
        async def on_card(ctx):
            """A click on one of Max's card buttons, or Teams asking for a person's own view of a card ("refresh").
            Teams contract: Universal Actions (adaptiveCard/action); the answer is that person's updated card or a
            short notice."""
            from microsoft_teams.api import AdaptiveCardActionCardResponse, AdaptiveCardActionMessageResponse
            from microsoft_teams.cards import AdaptiveCard

            a = ctx.activity
            action = a.value.action
            data = action.data or {}
            inputs = {k: v for k, v in data.items() if k != "card"}      # the card's fields (an edited post)
            kind, payload = await answers.card_action(str(data.get("card") or ""), action.verb or "",
                                                      a.from_.aad_object_id or a.from_.id, a.from_.name or "",
                                                      ContextOut(ctx, app), inputs, conversation=a.conversation.id)
            if kind == "card":
                return AdaptiveCardActionCardResponse(value=AdaptiveCard.model_validate(payload))
            return AdaptiveCardActionMessageResponse(value=str(payload))

        @web.on_event("startup")
        async def recover_runs():
            out_for = lambda run: ProactiveOut(app, run)  # noqa: E731
            n = await answers.recover(out_for)
            if n:
                log.info("%d unfinished run(s) from before the restart were stopped; the askers were told", n)
            app_tasks.append(asyncio.create_task(answers.keep_expiring(out_for)))  # cards past their expiry

    return app, web, server


def data_dir() -> Path:
    return Path(os.environ.get("MAX_DATA_DIR") or ROOT / "data")


def knowledge_for(settings: TeamsSettings) -> Knowledge:
    """Max's knowledge service. Without an AI key Max still reads and searches (keywords, OCR for pictures)."""
    from limits import LimitsStore

    try:
        llm = LLM.from_settings(load_settings(), source="max")
    except ConfigError as e:
        log.warning("no AI model (%s): keyword search only, pictures read by OCR", e)
        llm = None
    return Knowledge(settings, data_dir(), LimitsStore(), llm=llm, notify_url=settings.notes_url)


async def serve(settings: TeamsSettings) -> None:
    from limits import LimitsStore

    knowledge = knowledge_for(settings)
    answers = Answers(knowledge, knowledge.llm, LimitsStore())
    app, _, _ = build_app(settings, knowledge, answers)
    reading = asyncio.create_task(knowledge.run())  # Max reads the team and keeps up, in the background
    try:
        await app.start(settings.bot_port)
    finally:
        reading.cancel()


def main() -> None:
    try:
        settings = load_teams_settings()
    except ConfigError as e:
        raise SystemExit(str(e))
    secrets = [settings.client_secret.get_secret_value()] if settings.client_secret else []
    setup_logging("max", ROOT / "data", secrets=secrets)
    logging.getLogger("microsoft_teams").setLevel(logging.ERROR)  # hides the SDK's expected warnings in sim mode
    log.info("Max starting (%s mode) on %s:%s", settings.teams_mode, settings.bot_host, settings.bot_port)
    asyncio.run(serve(settings))


if __name__ == "__main__":
    main()
