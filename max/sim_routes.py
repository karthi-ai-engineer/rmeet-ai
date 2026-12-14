"""
Max's routes that exist ONLY with the simulated Teams (TEAMS_MODE=sim, this PC only): the simulator's search page,
the answer test and the memory test drive Max through them. Real Teams never gets them. The test-only helpers (a
fresh memory, a timer moved back, a message read again) live here too, never in Max's own code paths.

Contract of the memory routes: docs/plans/step-7.md, "Memory test contract".
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ai_usage import TEST_SOURCE
from max.agent.intake import Incoming
from max.agent.service import Metered
from max.graph.client import GraphError, path
from max.memory.forget import forget_message, may_forget
from max.store import knowledge as kn
from max.store import memory as mem
from max.store import latest_raw, put_raw
from max.store import runs as rs

log = logging.getLogger("max.app")

MEMORY_TABLES = ("fact_sources", "facts", "forget_markers", "memory_switch", "lessons", "people_left", "memory_state",
                 "thread_memory")      # (personal_chats stay: they are how Max reaches people, not memory)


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


def fact_out(f: dict) -> dict:
    """A fact as the memory routes return it."""
    return {"id": f["id"], "person": f["person"], "kind": f["kind"], "subject": f["subject"], "value": f["value"],
            "confidence": f["confidence"], "status": f["status"], "valid_from": f["valid_from"],
            "valid_until": f["valid_until"], "one_off": bool(f["one_off"]),
            "sources": [{"place": s["place_key"], "message": s["message_key"].rsplit("#", 1)[-1]
                         if "#" in s["message_key"] else None, "quote": s["quote"], "said_by": s["said_by"],
                         "said_at": s["said_at"]} for s in f.get("sources") or []]}


# ---------------------------------------------------------------- test-only helpers

def wipe_memory(conn) -> None:
    """A fresh start of Max's memory (each memory test run learns from scratch). The Max app ids stay."""
    apps = kn.own_apps(conn)
    for table in MEMORY_TABLES:
        conn.execute(f"DELETE FROM {table}")
    for app in apps:
        kn.add_own_app(conn, app)


def backdate_left(conn, person: str, name: str, days_ago: float) -> None:
    """As if Teams had said this person left `days_ago` days ago (to check the forgetting timer without waiting)."""
    at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat(timespec="seconds")
    conn.execute("INSERT INTO people_left (person, name, left_at) VALUES (?, ?, ?) ON CONFLICT (person) DO UPDATE "
                 "SET left_at = excluded.left_at, purged_at = NULL", (person, name, at))


async def reread(knowledge, place_key: str, message_id: str) -> str | None:
    """Read one message again from Teams: an earlier test run's "forget this" wiped Max's copy (keeping its old content
    hash, so a normal read would skip it), but Teams still has it. Returns its index item."""
    conn = knowledge.conn
    old = (latest_raw(conn, "message", f"{place_key}#{message_id}") or {}).get("payload") or {}
    conn.execute("DELETE FROM raw_items WHERE kind = 'message' AND item_id = ?", (f"{place_key}#{message_id}",))
    if place_key.startswith("channel:"):
        team, channel = place_key[len("channel:"):].split("/", 1)
        root = old.get("replyToId")
        url = path("teams", team, "channels", channel, "messages", root or message_id) + (
            path("replies", message_id) if root else "")
        item = f"thread:{place_key}#{root or message_id}"
    else:
        url, item = path("chats", place_key[len("chat:"):], "messages", message_id), f"chat:{place_key}"
    try:
        msg = await knowledge.graph.get(url)
    except GraphError:
        return None
    put_raw(conn, "message", f"{place_key}#{message_id}", msg)
    return item


# ---------------------------------------------------------------- the routes

def incoming_in(conn, where: str, mid: str, text: str, user: str, name: str, thread_with: str = "",
                history: list[str] | None = None) -> Incoming | None:
    """A test request as if it came from Teams: in the person's 1:1 chat ("personal") or in a place (a Max place key:
    a channel thread whose root post contains `thread_with`, else a new post; a group chat). None: unknown place."""
    if where == "personal":
        return Incoming(id=mid, text=text, conversation_id=f"test:{mid}", conversation_type="personal",
                        asker_id=user, asker_name=name, history=history)
    p = kn.place(conn, where)
    if p is None:
        return None
    if p["kind"] == "channel":
        words = thread_with.lower()
        root = next((m["id"] for m in kn.messages_in(conn, p["key"]) if not m.get("replyToId") and words and
                     words in str((m.get("body") or {}).get("content", "")).lower()), mid)
        return Incoming(id=mid, text=text, conversation_id=f"{p['graph_id']};messageid={root}",
                        conversation_type="channel", asker_id=user, asker_name=name, team_id=p["team_id"],
                        channel_id=p["graph_id"], thread_root=root, history=history)
    return Incoming(id=mid, text=text, conversation_id=p["graph_id"], conversation_type="groupChat",
                    asker_id=user, asker_name=name, history=history)


def register(web: FastAPI, knowledge, answers, nightly_housekeeping, setup=None) -> None:
    @web.get("/knowledge/status")
    async def knowledge_status(user: str | None = None):
        return knowledge.summary(user)

    @web.get("/knowledge/search")
    async def knowledge_search(q: str, user: str, top: int = 8):
        hits = await knowledge.search(q, user, top=max(1, min(top, 40)))
        return {"question": q, "hits": hits}

    @web.get("/plans")
    async def plans_tab(user: str, channel: str):
        """The Plans tab (Step 8: List view, read-only, like a Teams channel tab served by Max): the plans of one
        channel, only for a person in it NOW (asked from Teams). channel: its Teams id (19:...@thread.tacv2)."""
        from max.plans.tasks import day_text, order, progress, shown_status
        from max.store import plans as ps
        conn = knowledge.conn
        place = next((p for p in kn.places(conn) if p["graph_id"] == channel), None)
        if place is None or place["key"] in kn.off_places(conn):   # Step 10: a place turned off: hidden
            return {"plans": [], "decisions": []}
        try:
            members = set(await knowledge.live_members(place["key"]))
        except Exception:
            return JSONResponse({"error": "Teams can't say who is in this channel right now"}, status_code=503)
        if user not in members:
            return JSONResponse({"error": "not a member of this channel"}, status_code=403)
        today = answers._today() if answers is not None else datetime.now(knowledge.tz).date()   # time travel
        out = []
        for p in ps.plans_in(conn, {place["key"]}):
            tasks = order(ps.tasks_of(conn, p["id"]), today)
            out.append({"id": p["id"], "title": p["title"], "owner": p["owner_name"], "progress": progress(tasks, today),
                        "updated": p["updated_at"], "tasks": [
                            {"id": t["id"], "title": t["title"], "owner": t["owner_name"], "owner_id": t["owner"],
                             "due": t["due"], "due_text": day_text(t["due"]), "status": shown_status(t, today),
                             "note": t["note"], "confirmed": bool(t["confirmed"])} for t in tasks]})
        return {"plans": out, "decisions": await _decisions(place, user)}

    async def _decisions(place: dict, user: str) -> list[dict]:
        """Step 10: the channel's decisions (removed ones never), each with whether this person may remove it."""
        from max.plans.tasks import day_text
        from max.setup.routes import may_remove
        from max.setup.service import Refused
        from max.store import plans as ps
        who, asked = None, False
        out = []
        today = answers._today() if answers is not None else datetime.now(knowledge.tz).date()   # time travel
        for d in ps.decisions(knowledge.conn, {place["key"]}):
            can = setup is not None and user in (d["logged_by"], d["decided_by"])   # their own: Teams not asked
            if setup is not None and not can:
                if not asked:
                    asked = True
                    try:
                        who = await setup.who(user)
                    except Refused:
                        who = None
                can = who is not None and await may_remove(setup, user, d, who=who)
            day = datetime.fromisoformat(d["decided_at"].replace("Z", "+00:00")).astimezone(knowledge.tz).date()
            out.append({"id": d["id"], "what": d["what"], "topic": d["topic"], "decided_by_name": d["decided_by_name"],
                        "logged_by_name": d["logged_by_name"], "decided_at": d["decided_at"],
                        "day_text": day_text(day.isoformat()), "state": d["state"], "replaced_by": d["replaced_by"],
                        "can_remove": bool(can), "source": d.get("source") or "chat",
                        # Step 13b: noted in a call: where and when in the call (team time), there is no message
                        "said_in": ps.said_in_call(d, knowledge.tz, today) if ps.from_call(d) else ""})
        return out

    if answers is None:
        return
    learning = asyncio.Lock()          # one memory run at a time

    @web.post("/jobs/tick")
    async def jobs_tick():
        """The simulator's time travel moved the clock (it shares the offset file with Max): look for due jobs now."""
        if answers.jobs is None:
            return JSONResponse({"error": "no jobs"}, status_code=404)
        now = answers.jobs.clock.now()
        answers.jobs.rewind(now)                 # "Back": what Max did in the undone future is forgotten
        report = await answers.jobs.tick(now)
        return {"now": now.isoformat(timespec="seconds"), **report}

    @web.post("/memory/learn")
    async def memory_learn(request: Request):
        """Run the nightly learning now. Body (all optional): {"places": [place keys] (default: all),
        "threads": [thread memory keys to bring up to date now], "housekeeping": true (the nightly forgetting),
        "fresh": true (TEST ONLY: start from an empty memory: facts, markers, summaries, lessons, people who left),
        "left": [{"user": aad, "name": "...", "days_ago": 31}] (TEST ONLY: the person's leaving moved back)}.
        AI calls here are paid from the weekly test budget."""
        body = await request.json() if (await request.body()) else {}
        if answers.facts is None or answers.llm is None:
            return JSONResponse({"error": "facts memory is off (no AI model)"}, status_code=409)
        if learning.locked():
            return JSONResponse({"error": "a memory run is already going on"}, status_code=409)
        async with learning:
            return await _memory_learn(body)

    async def _memory_learn(body: dict):
        if body.get("fresh"):
            forgotten = mem.forgotten_messages(knowledge.conn)
            wipe_memory(knowledge.conn)
            items = set()
            for key in forgotten:                           # Teams still has them: read them again
                place_key, _, mid = key.rpartition("#")
                try:
                    items.add(await reread(knowledge, place_key, mid))
                except Exception as e:
                    log.warning("could not read %s again: %s", key, e)
            if items - {None}:
                await knowledge.refresh_index(only=items - {None})
        for who in body.get("left") or []:
            backdate_left(knowledge.conn, str(who["user"]), str(who.get("name", "")), float(who.get("days_ago", 0)))
        meter = Metered(answers.llm.for_source(TEST_SOURCE))
        started = time.monotonic()
        report = await answers.facts.learn(llm=meter, places=body.get("places"))
        if body.get("threads") and answers.memory is not None:
            report["threads"] = {}
            for key in body["threads"]:
                mem.activate(knowledge.conn, key, key.rsplit("#", 1)[0] if "#" in key else key)
                report["threads"][key] = await answers.memory.update(key, force=True, llm=meter)
        if body.get("housekeeping"):
            report["housekeeping"] = await nightly_housekeeping()
        report["seconds"] = round(time.monotonic() - started, 2)
        report["cost_usd"] = round(meter.cost, 6)
        return report

    @web.get("/memory/facts")
    async def memory_facts(user: str, place: str | None = None, everything: bool = False):
        """Facts about `user` usable in `place` (everyone in it may see a source), each with only those sources and
        their wording. No place: as the person themselves sees them (their 1:1 view)."""
        if answers.facts is None:
            return {"facts": []}
        if place:
            p = kn.place(knowledge.conn, place)
            if p is None:
                return JSONResponse({"error": f"unknown place {place}"}, status_code=404)
            audience = set(p["members"])
        else:
            audience = {user}
        out = [fact_out(f) for f in answers.facts.usable(audience, user)]
        if everything:                                        # closed and deleted too (the test checks history)
            out_all = [fact_out({**f, "sources": mem.sources(knowledge.conn, f["id"])})
                       for f in mem.facts(knowledge.conn, user, status=None)]
            return {"facts": out, "all": out_all}
        return {"facts": out}

    @web.get("/memory/thread")
    async def memory_thread(key: str):
        if answers.memory is None:
            return JSONResponse({"error": "thread memory is off"}, status_code=409)
        t = mem.thread(knowledge.conn, key)
        if t is None:
            return JSONResponse({"error": f"no memory for {key}"}, status_code=404)
        return {"key": key, "items": answers.memory.items(key), "text": answers.memory.render(key),
                "drift": t["drift"], "updates": t["updates"], "seen": t["seen"]}

    @web.post("/memory/forget")
    async def memory_forget(request: Request):
        """"Forget this" / delete a fact / "delete everything about me", as that person (the same rules as Max's
        forget tool: their own message, or Max's own where they are)."""
        body = await request.json()
        user, what = str(body.get("user") or ""), str(body.get("what") or "")
        if not user or what not in ("message", "fact", "everything"):
            return JSONResponse({"error": "user and what (message | fact | everything) are required"},
                                status_code=400)
        if what == "message":
            place, mid = str(body.get("place") or ""), str(body.get("message") or "")
            if not place or not mid:
                return JSONResponse({"error": "place and message are required"}, status_code=400)
            why = may_forget(knowledge.conn, place, mid, user)
            if why:
                return JSONResponse({"error": why}, status_code=403)
            return {"forgotten": await forget_message(knowledge, place, mid, by=user)}
        if answers.facts is None:
            return JSONResponse({"error": "facts memory is off"}, status_code=409)
        if what == "fact":
            ok = answers.facts.delete(int(body.get("fact") or 0), by=user)
            return {"forgotten": ok} if ok else JSONResponse({"error": "not your fact"}, status_code=403)
        return {"forgotten": answers.facts.delete_all(user)}

    @web.post("/plans/try")
    async def plans_try(request: Request):
        """The plan test (tests/plan_quality.py): a request to Max as a person in a channel thread or a chat, paid
        from the weekly test budget; nothing is posted. Returns the answer, the proposed batch (propose_tasks waits
        for approval: never approved here) and the decisions the run logged. Body: {"user", "name", "place" (place
        key), "text", "thread_with" (words of the thread's first post, channels), "keep": true (keep the logged
        decisions for the next request; default: they are removed again)}."""
        from max.store import plans as ps
        body = await request.json()
        conn = knowledge.conn
        p = kn.place(conn, str(body.get("place") or ""))
        user, text = str(body.get("user") or ""), str(body.get("text") or "").strip()
        if p is None or not user or not text:
            return JSONResponse({"error": "place, user and text are required"}, status_code=400)
        mid = f"plans-test-{uuid.uuid4().hex}"
        if p["kind"] == "channel":
            words = str(body.get("thread_with") or "").lower()
            root = next((m["id"] for m in kn.messages_in(conn, p["key"]) if not m.get("replyToId") and words and
                         words in str((m.get("body") or {}).get("content", "")).lower()), mid)
            inc = Incoming(id=mid, text=text, conversation_id=f"{p['graph_id']};messageid={root}",
                           conversation_type="channel", asker_id=user, asker_name=str(body.get("name") or ""),
                           team_id=p["team_id"], channel_id=p["graph_id"], thread_root=root)
        else:
            inc = Incoming(id=mid, text=text, conversation_id=p["graph_id"], conversation_type="groupChat",
                           asker_id=user, asker_name=str(body.get("name") or ""))
        before = conn.execute("SELECT COALESCE(MAX(id), 0) FROM decisions").fetchone()[0]
        rid = await answers.take(inc, CaptureOut(), test=True)
        run = await answers.finished(rid)
        paused = rs.paused(conn, rid) or {}
        logged = [dict(r) for r in conn.execute("SELECT * FROM decisions WHERE id > ?", (before,))]
        out = {"answer": run["answer"], "state": run["state"], "pending": paused.get("pending"),
               "decisions": logged, "replaced": [ps.decision(conn, d["replaces"]) for d in logged if d["replaces"]],
               "trail": rs.trail(conn, rid), "cost_usd": run["cost_usd"]}
        if run["state"] == "waiting_approval":                    # never approved here: the run ends
            rs.finish(conn, rid, state="done", status="answered", answer="(plan test: not approved)")
        if not body.get("keep"):
            _drop_decisions(conn, [d["id"] for d in logged])
        return out

    def _drop_decisions(conn, ids: list[int]) -> None:
        """TEST ONLY: a test's decisions leave the log again (a replaced one becomes active again)."""
        for i in ids:
            d = conn.execute("SELECT replaces FROM decisions WHERE id = ?", (i,)).fetchone()
            if d and d["replaces"]:
                conn.execute("UPDATE decisions SET state = 'active', replaced_by = NULL WHERE id = ?",
                             (d["replaces"],))
            conn.execute("DELETE FROM decisions WHERE id = ?", (i,))

    @web.post("/plans/forget")
    async def plans_forget(request: Request):
        """TEST ONLY (tests/plan_quality.py): decisions a scenario kept for its next step are removed."""
        ids = [int(i) for i in (await request.json()).get("decisions") or []]
        _drop_decisions(knowledge.conn, ids)
        return {"removed": len(ids)}

    @web.post("/mail/try")
    async def mail_try(request: Request):
        """Step 9c, the mail test (tests/mail_quality.py): a request to Max as a person, in their 1:1 chat (place
        "personal") or in a channel thread / group chat (a place key), paid from the weekly test budget; nothing is
        posted and nothing is ever sent (an email card is never approved here). Returns the answer, the email card's
        frozen copy if one was made (pending), the tools used (trail)."""
        body = await request.json()
        conn = knowledge.conn
        user, text = str(body.get("user") or ""), str(body.get("text") or "").strip()
        where = str(body.get("place") or "personal")
        mid = f"mail-test-{uuid.uuid4().hex}"
        name = str(body.get("name") or "")
        if not user or not text:
            return JSONResponse({"error": "user and text are required"}, status_code=400)
        inc = incoming_in(conn, where, mid, text, user, name, str(body.get("thread_with") or ""))
        if inc is None:
            return JSONResponse({"error": f"unknown place {where}"}, status_code=400)
        rid = await answers.take(inc, CaptureOut(), test=True)
        run = await answers.finished(rid)
        paused = rs.paused(conn, rid) or {}
        pending = paused.get("pending") if (paused.get("pending") or {}).get("card_kind") == "email" else None
        out = {"answer": run["answer"], "state": run["state"], "pending": pending, "trail": rs.trail(conn, rid),
               "cost_usd": run["cost_usd"]}
        if run["state"] == "waiting_approval":                    # never approved here: the card ends, the run too
            from max.store import cards as cs
            for c in cs.for_run(conn, rid, "email"):
                cs.expire(conn, c["id"])
            rs.finish(conn, rid, state="done", status="answered", answer="(mail test: not sent)")
        return out

    @web.post("/meetings/try")          # Step 9d
    async def meetings_try(request: Request):
        """The meeting test (tests/meeting_quality.py): a request to Max as a person, in their 1:1 chat or (with
        "place") a channel thread / chat, paid from the weekly test budget; nothing is posted and nothing is booked
        (the card is never clicked: it is closed here). Returns the answer, the card's data (pending) and the trail.
        Body: {"user", "name", "text", "place" (optional place key)}."""
        from max.store import cards as cs
        body = await request.json()
        conn = knowledge.conn
        user, text = str(body.get("user") or ""), str(body.get("text") or "").strip()
        if not user or not text:
            return JSONResponse({"error": "user and text are required"}, status_code=400)
        mid = f"meetings-test-{uuid.uuid4().hex}"
        p = kn.place(conn, str(body.get("place") or "")) if body.get("place") else None
        if p is not None and p["kind"] == "channel":
            inc = Incoming(id=mid, text=text, conversation_id=f"{p['graph_id']};messageid={mid}",
                           conversation_type="channel", asker_id=user, asker_name=str(body.get("name") or ""),
                           team_id=p["team_id"], channel_id=p["graph_id"], thread_root=mid)
        elif p is not None:
            inc = Incoming(id=mid, text=text, conversation_id=p["graph_id"], conversation_type="groupChat",
                           asker_id=user, asker_name=str(body.get("name") or ""))
        else:
            inc = Incoming(id=mid, text=text, conversation_id=f"test:{mid}", conversation_type="personal",
                           asker_id=user, asker_name=str(body.get("name") or ""))
        rid = await answers.take(inc, CaptureOut(), test=True)
        run = await answers.finished(rid)
        paused = rs.paused(conn, rid) or {}
        out = {"answer": run["answer"], "state": run["state"], "pending": paused.get("pending"),
               "trail": rs.trail(conn, rid), "cost_usd": run["cost_usd"]}
        if run["state"] == "waiting_approval":                    # never clicked here: the run ends, the card closes
            rs.finish(conn, rid, state="done", status="answered", answer="(meeting test: not clicked)")
            for c in cs.for_run(conn, rid):
                cs.close(conn, c["id"], verb="test")
        return out

    @web.post("/agent/ask")
    async def agent_ask(request: Request):
        """The answer test (tests/answer_quality.py) asks here: a question as a person in their 1:1 chat, or (Step 11)
        in a shared place ("place": a Max place key; the audience is then its members now), with an optional
        conversation so far. Nothing is posted to Teams; the answer comes back with its sources."""
        body = await request.json()
        question, user = str(body.get("question") or "").strip(), str(body.get("user") or "")
        if not question or not user:
            return JSONResponse({"error": "question and user are required"}, status_code=400)
        mid = uuid.uuid4().hex
        where = str(body.get("place") or "personal")
        inc = incoming_in(knowledge.conn, where, mid, question, user, str(body.get("name") or ""),
                          str(body.get("thread_with") or ""), [str(h) for h in body.get("history") or []])
        if inc is None:
            return JSONResponse({"error": f"unknown place {where}"}, status_code=400)
        started = time.monotonic()
        rid = await answers.take(inc, CaptureOut(), test=True)
        run = await answers.finished(rid)
        return {"answer": run["answer"], "status": run["status"], "state": run["state"], "error": run["error"],
                "sources": run["sources"], "steps": run["steps"], "cost_usd": run["cost_usd"],
                "seconds": round(time.monotonic() - started, 2), "trail": rs.trail(knowledge.conn, rid),
                "checklist": rs.checklist(knowledge.conn, rid)}           # Step 8 (tests/long_task_quality.py)
