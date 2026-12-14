"""
Max, the bot program (port 3978). Built with Microsoft's Teams SDK for Python, so the same code runs against the
simulated Teams (TEAMS_MODE=sim, default) and real Teams (TEAMS_MODE=teams). Start: `python run.py start`
(or `python -m max.app`).

Step 5: Max answers questions from what he has read (max/agent), with sources. Without an AI model he says so.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message=r".*is in preview")  # the SDK announces preview features on import

import uvicorn
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from microsoft_teams.api import MessageActivity
from microsoft_teams.api.activities.utils import StripMentionsTextOptions
from microsoft_teams.apps import ActivityContext, App, FastAPIAdapter

from max import sim_routes
from max.agent.intake import Incoming
from max.agent.service import Answers
from max.config import ROOT, ConfigError, TeamsSettings, load_settings, load_teams_settings
from max.knowledge.service import Knowledge
from max.llm import LLM
from max.log import setup_logging
from max.memory.facts import FactsMemory
from max.memory.threads import ThreadMemory
from max.store import memory as mem
from max.store import runs as rs
from max.teams.answer import plain_activity, typing_activity
from max.teams.followups import FollowUps
from max.teams.hello import hello_text, should_answer
from max.teams.style import strip_card, strip_emoji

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
        handshake = request.url.path in ("/graph/notify", "/graph/notify/calendar") and \
            "validationToken" in request.query_params          # (Step 9e: the calendar notes have their own path)
        json_body = request.headers.get("content-type", "").lower().startswith("application/json")
        if request.method == "POST" and not handshake and not json_body:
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

        async def open_personal(person: str, service_url: str = "") -> str | None:
            """Max opens a person's 1:1 chat himself (Bot Framework "create conversation"; works where Max is
            installed for them): private cards (09-cards.md Part 5) go there. The person is given by their Entra id;
            service_url: the Teams service the activity came from (Teams gives it; the default is a guess)."""
            from microsoft_teams.api import Account
            from microsoft_teams.api.clients.conversation.params import CreateConversationParams

            api = app.api.clone(service_url=service_url) if service_url and \
                service_url.rstrip("/") != app.api.service_url else app.api
            made = await api.conversations.create(CreateConversationParams(
                members=[Account(id=person, aad_object_id=person)], tenant_id=settings.tenant_id or None))
            return made.id
        answers.open_personal = open_personal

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

        @web.post("/graph/notify/calendar")
        async def calendar_notes(request: Request):
            """Step 9e: change notes on the team's calendars (max/meetings/calendar.py). Same handshake."""
            token = request.query_params.get("validationToken")
            if token is not None:
                return PlainTextResponse(token)
            calendar = getattr(answers, "calendar", None)
            if calendar is None:
                return Response(status_code=404)
            kept = calendar.take(await request.json())
            return Response(status_code=202 if kept else 400)

    async def nightly_housekeeping() -> dict:
        """The nightly forgetting: who left or came back (asked from Teams), the rules by age and by people who left,
        then lesson cards that couldn't be sent before."""
        from max.memory.forget import housekeeping, members_changed

        from max.memory.forget import people_to_watch
        await members_changed(knowledge, people_to_watch(knowledge.conn))   # memory people + people in stored calls
        report = housekeeping(knowledge.conn, answers.limits)
        report["lesson_cards"] = await answers.send_waiting_lesson_cards()
        if answers.jobs is not None:                 # finished jobs, chase records, reminder and chase cards
            report["jobs"] = answers.jobs.purge()
        return report

    setup = None
    if knowledge is not None:                # Step 10: the setup page (its work for places resumes after a restart)
        from max.setup.service import Setup
        setup = Setup(knowledge, answers, settings)
        if answers is not None:
            answers.setup = setup

        @web.on_event("startup")
        async def setup_work():
            setup.start()

    if knowledge is not None and settings.teams_mode == "sim":
        # the simulator's search page, the answer test and the memory test: simulator mode only (this PC)
        sim_routes.register(web, knowledge, answers, nightly_housekeeping, setup)
        from max.setup.routes import register as setup_routes   # Step 10: sim mode only (this PC), for now
        setup_routes(web, setup)
        if getattr(answers, "briefs", None) is not None:   # Step 9e: the brief test's routes (simulator only)
            from max.meetings.briefs import register_sim_routes
            register_sim_routes(web, answers)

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
        if me and knowledge is not None and knowledge.own_app_seen(me):     # Max's own posts: never his sources
            app_tasks.append(asyncio.create_task(knowledge.refresh_index()))
        others = any(e.get("type") == "mention" and (e.get("mentioned") or {}).get("id") not in (me, None)
                     for e in entities)
        quoted = [(e.get("quotedReply") or {}) for e in entities if e.get("type") == "quotedReply"]
        quotes_max = any(q.get("senderId") == me or (q.get("messageId") and knowledge is not None and
                                                     rs.by_answer(knowledge.conn, str(q["messageId"]), a.conversation.id))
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
            inc = incoming_from(a)
            inc.quoted_id = next((str(q["messageId"]) for q in quoted if q.get("messageId")), None)
            await answers.take(inc, ContextOut(ctx, app), service_url=a.service_url or "",
                               bot_id=a.recipient.id if a.recipient else "")

        if conv_type == "personal" or mentioned:          # no check needed: straight in (keeps tests and logs simple)
            await decide_and_take()
        else:
            task = asyncio.create_task(decide_and_take())
            app_tasks.append(task)
            task.add_done_callback(lambda t: app_tasks.remove(t) if t in app_tasks else None)

    @app.on_message_fetch_task
    async def on_feedback_form(ctx):
        """Teams' custom feedback loop: a 👍/👎 click asks Max for the form to show (a dialog). A 👎 also asks
        "Should Max do this differently next time?" (only then it can become a lesson). Teams contract:
        message/fetchTask -> a task module "continue" response with the Adaptive Card."""
        from microsoft_teams.api import (Attachment, CardTaskModuleTaskInfo, TaskModuleContinueResponse,
                                         TaskModuleResponse)

        from max.teams.cards import feedback_form

        reaction = str(ctx.activity.value.data.action_value.reaction)
        title = "Tell Max what you liked" if reaction == "like" else "Tell Max what went wrong"
        card = Attachment(content_type="application/vnd.microsoft.card.adaptive", content=feedback_form(reaction))
        return TaskModuleResponse(task=TaskModuleContinueResponse(value=CardTaskModuleTaskInfo(title=title,
                                                                                               card=card)))

    @app.on_message_submit_feedback
    async def on_feedback(ctx) -> None:
        """Teams' 👍/👎 under an answer and what the person filled in: kept; with a reason and "do this
        differently next time" a 👎 becomes a lesson proposal (Step 7b)."""
        a = ctx.activity
        if knowledge is None or a.value is None:
            return
        target = a.reply_to_id or ""
        raw = a.value.action_value.feedback or ""
        form = raw if isinstance(raw, dict) else {}
        if isinstance(raw, str):  # Teams sends the form as JSON text: {"feedbackText": "...", "next_time": "true"}
            try:
                parsed = json.loads(raw) if raw.strip().startswith("{") else {"feedbackText": raw}
                form = parsed if isinstance(parsed, dict) else {}
            except ValueError:
                form = {"feedbackText": raw}
        reaction = str(a.value.action_value.reaction)
        user, name = a.from_.aad_object_id or a.from_.id, a.from_.name or ""
        if answers is None:
            run = rs.by_answer(knowledge.conn, target, a.conversation.id) if target else None
            rs.add_feedback(knowledge.conn, message_id=target, run_id=run["id"] if run else None, user_id=user,
                            reaction=reaction, text=str(form.get("feedbackText") or ""))
        else:
            async def handle():
                try:
                    out = await answers.feedback(message_id=target, user=user, user_name=name, reaction=reaction,
                                                 form=form, out=ContextOut(ctx, app), conversation=a.conversation.id)
                    log.info("feedback %s on %s: %s", reaction, target, out)
                except Exception:
                    log.exception("feedback on %s failed", target)
            task = asyncio.create_task(handle())       # Teams wants the invoke answered quickly
            app_tasks.append(task)
            task.add_done_callback(lambda t: app_tasks.remove(t) if t in app_tasks else None)

    if knowledge is not None:
        @app.on_conversation_update
        async def on_members(ctx) -> None:
            """Teams: people were added to or removed from a team / chat. Someone gone from every place Max knows
            them from has their personal memory deleted after [memory] forget_left_after_days (cancelled if they
            come back)."""
            from max.memory.forget import members_changed

            a = ctx.activity
            me = a.recipient.id if a.recipient else ""
            people = {m.aad_object_id for m in (a.members_removed or []) + (a.members_added or [])
                      if m.aad_object_id and m.id != me}
            if people:
                log.info("members changed: %s", await members_changed(knowledge, people))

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
            if not answers.limits.get().style.emoji:            # Step 10: emoji off (the setup page)
                payload = strip_card(payload) if kind == "card" else strip_emoji(str(payload))
            if kind == "card":
                return AdaptiveCardActionCardResponse(value=AdaptiveCard.model_validate(payload))
            return AdaptiveCardActionMessageResponse(value=str(payload))

        calls = getattr(answers, "calls", None)
        if calls is not None:                    # Step 12: the call side (simulator now, audio door later)
            @web.websocket("/calls/media")
            async def call_media(websocket: WebSocket):
                await calls.handle(websocket)    # checks this PC + the key itself (the HTTP guard skips sockets)

        @web.on_event("startup")
        async def recover_runs():
            out_for = lambda run: ProactiveOut(app, run)  # noqa: E731
            n = await answers.recover(out_for)
            if n:
                log.info("%d unfinished run(s) from before the restart were stopped; the askers were told", n)
            app_tasks.append(asyncio.create_task(answers.keep_expiring(out_for)))  # cards past their expiry
            if answers.memory is not None:                                          # thread summaries
                app_tasks.append(asyncio.create_task(answers.memory.keep_up()))
            if answers.facts is not None:                    # nightly: learn facts, then forget what is due
                app_tasks.append(asyncio.create_task(answers.facts.keep_up(nightly_housekeeping)))
            if answers.jobs is not None:                     # reminders (and later: chase sweep, digest)
                app_tasks.append(asyncio.create_task(answers.jobs.loop()))
            if getattr(answers, "calendar", None) is not None:   # Step 9e: Max reads the team's calendars
                app_tasks.append(asyncio.create_task(answers.calendar.run()))
            if calls is not None:                            # Step 14: the summaries after meetings
                app_tasks.append(asyncio.create_task(calls.keep_summarising()))

    return app, web, server


def data_dir() -> Path:
    return Path(os.environ.get("MAX_DATA_DIR") or ROOT / "data")


def ai_source(settings: TeamsSettings) -> str:
    """Whose budget Max's AI calls use: "max" (the team's daily budget). Step 11: a quality round runs its own Max in
    the simulated Teams with MAX_AI_SOURCE=test, so every call counts against the weekly TEST budget. Never in real
    Teams: there the switch is ignored."""
    if settings.teams_mode == "sim" and os.environ.get("MAX_AI_SOURCE", "").strip() == "test":
        from ai_usage import TEST_SOURCE

        return TEST_SOURCE
    return "max"


def knowledge_for(settings: TeamsSettings) -> Knowledge:
    """Max's knowledge service. Without an AI key Max still reads and searches (keywords, OCR for pictures)."""
    from limits import LimitsStore

    try:
        llm = LLM.from_settings(load_settings(), source=ai_source(settings))
    except ConfigError as e:
        log.warning("no AI model (%s): keyword search only, pictures read by OCR", e)
        llm = None
    return Knowledge(settings, data_dir(), LimitsStore(), llm=llm, notify_url=settings.notes_url)


def jobs_for(settings: TeamsSettings, answers: Answers):
    """Max's jobs (reminders). Simulator mode: the clock follows the simulator's time travel (one shared offset)."""
    from max.agent import reminder_cards
    from max.agent.jobs import AppSender, Jobs
    from max.clock import Clock, sim_clock_file

    clock = Clock(offset_file=sim_clock_file() if settings.teams_mode == "sim" else None)
    jobs = Jobs(answers.conn, answers.limits, clock=clock, sender=AppSender(answers))
    jobs.cards = lambda job, due, text: reminder_cards.build(answers, job, due, text)
    return jobs


def calls_for(answers: Answers):
    """Max in calls (Step 12). Without hearing settings Max still joins and shows his face, but hears nothing;
    chat Max is never affected."""
    from max.calls import Calls
    from max.config import HearSettings, load_hear_settings

    from max.llm import Voice

    try:
        hear = load_hear_settings()
        hear_llm = LLM.for_hearing(hear, limits=answers.limits)
        voice_url, voice_name = hear.voice_url, hear.voice_name
    except ConfigError as e:
        log.warning("calls: no hearing model (%s); Max hears nothing in calls", e)
        hear_llm = None
        defaults = HearSettings.model_fields                 # one place for the defaults (max/config.py)
        voice_url = os.environ.get("VOICE_URL") or defaults["voice_url"].default
        voice_name = os.environ.get("VOICE_NAME") or defaults["voice_name"].default

    def target(chat_id: str) -> dict:
        return {"service_url": getattr(answers, "service_url", ""), "bot_id": "", "conversation": chat_id}

    async def chat_out(chat_id: str, text: str) -> None:
        """A plain message in a (meeting) chat, posted by Max himself."""
        if answers.out_to is None:
            return
        await answers.out_to(target(chat_id), chat_id).post(plain_activity(text))

    async def ask(inc, voice_run):
        """Step 12b: a question said to Max in the call -> the same agent as the chat, in voice mode; the full answer
        goes to the meeting chat, the spoken line comes back (None = say nothing)."""
        if answers.out_to is None:
            return None
        return await answers.answer_by_voice(inc, answers.out_to(target(inc.conversation_id), inc.conversation_id),
                                             voice_run)

    voice = Voice(voice_url, voice_name, lambda: answers.limits.get().calls.speak_timeout_s)

    is_guest = guest_check(answers)
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    from max.clock import iso
    from max.store import calls as cstore
    from max.store import summaries
    now = answers.jobs.clock.now()
    left_open = cstore.open_rows(answers.conn)                       # Step 14: they still get their summary
    cstore.close_open_calls(answers.conn, iso(now))                  # calls left open by a crash (13a)
    s, zone = answers.limits.get().calls, ZoneInfo(answers.limits.get().time.team_timezone)
    if s.summary:
        for row in left_open:
            day = datetime.fromisoformat(row["started_utc"].replace("Z", "+00:00")).astimezone(zone).date().isoformat()
            summaries.closed(answers.conn, row=row, team_day=day, due_utc=iso(now + timedelta(seconds=s.summary_wait_s)))
    # card_out: a lambda, because answers.out_to is set later in build_app (the Pause / Resume card, Step 13a)
    calls = Calls(hear_llm, answers.llm, answers.conn, chat_out, answers.jobs.clock, answers.limits,
                  ask=ask, voice=voice, card_out=lambda chat_id: answers.out_to(target(chat_id), chat_id),
                  is_guest=is_guest)

    async def tasks_out(**kw):
        """Step 14: the owners' task cards from a summary (max/agent/plan_cards.py tasks_from_call)."""
        kw["service_url"] = kw.get("service_url") or getattr(answers, "service_url", "")
        return await answers.tasks_from_call(**kw)
    calls.tasks_out = tasks_out
    return calls


def guest_check(answers: Answers):
    """Resume and "What did I miss?" are for company people only (Step 13): ask Teams who in the meeting chat is a
    guest. A chat Max doesn't know yet can't be checked: raise, and the person hears "I can't check that right now"."""
    async def is_guest(chat_id: str, user_id: str) -> bool:
        from max.store import knowledge as kn
        key = f"chat:{chat_id}"
        if kn.place(answers.knowledge.conn, key) is None:
            raise LookupError(f"meeting chat {chat_id} not known yet")
        return user_id in await answers.knowledge.guests_in(key)
    return is_guest


def catch_up_for(answers: Answers):
    """Step 13b: "What did I miss?" typed in a meeting (max/calls/catch_up.py); it reads the stored call text."""
    from max.calls.catch_up import CatchUp

    return CatchUp(answers.conn, answers.llm, answers.limits, answers.jobs.clock, is_guest=guest_check(answers),
                   personal_out=answers._personal_out,
                   running=lambda: answers.calls.running if getattr(answers, "calls", None) is not None else {})


async def serve(settings: TeamsSettings) -> None:
    from limits import LimitsStore

    knowledge = knowledge_for(settings)
    answers = Answers(knowledge, knowledge.llm, LimitsStore())
    answers.memory = ThreadMemory(knowledge, knowledge.llm, answers.limits)   # what long threads / chats were about
    answers.facts = FactsMemory(knowledge, knowledge.llm, answers.limits)     # work facts about people
    answers.jobs = jobs_for(settings, answers)
    from max.agent import sweeps
    sweeps.setup(answers.jobs, answers)         # the chase sweep, the weekly digest, silence = OK (Step 8 round 2)
    from max.meetings import briefs
    from max.meetings.calendar import Calendar
    answers.calendar = Calendar(knowledge, f"{settings.notes_url}/calendar" if settings.notes_url else None,
                                clock=answers.jobs.clock)         # Step 9e: the calendars, the meeting brief
    if settings.teams_mode == "sim":            # the simulator's Bot Framework (a brief goes where nobody wrote to Max)
        answers.service_url = settings.graph.rsplit("/graph/", 1)[0] + "/"
    briefs.setup(answers.jobs, answers, answers.calendar)
    answers.calls = calls_for(answers)          # Step 12: Max in Teams calls
    answers.catch_up = catch_up_for(answers)    # Step 13b: "What did I miss?"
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
    secrets += [v for v in (os.environ.get("CALL_SOCKET_KEY", ""), os.environ.get("HEAR_API_KEY", "")) if v]
    setup_logging("max", data_dir(), secrets=secrets)     # data/logs, or MAX_DATA_DIR/logs (tests: never the real one)
    logging.getLogger("microsoft_teams").setLevel(logging.ERROR)  # hides the SDK's expected warnings in sim mode
    log.info("Max starting (%s mode) on %s:%s", settings.teams_mode, settings.bot_host, settings.bot_port)
    asyncio.run(serve(settings))


if __name__ == "__main__":
    main()
