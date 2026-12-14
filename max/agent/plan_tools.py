"""
Max's tools for decisions, tasks and plans (Step 8; 05-tools.md Parts 2-3). Plain Python like every tool: the model
gives words, code checks them and sets everything that matters (who decided and when, owners, places, privacy).

- record_decision (L2) / offer_decision (L1): only when someone asks or tells Max a decision; offer = a "Log it?"
  button on the reply Max is giving anyway, never a separate message.
- list_decisions, list_tasks (L1): only from places everyone in the audience may see.
- propose_tasks (L3): "@Max make a plan from this": the person who asked approves the batch on a card.
- update_task (L2 for the task's owner or the plan owner, else L3), show_plan (L2: the plan card, re-posted here).

(No `from __future__ import annotations` here: the tool registry reads the argument classes from the annotations.)
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from max.agent.tools import Run, ToolError, ToolResult, _day, live_check, message_link, message_now, tool
from max.plans import decisions as dec
from max.plans import tasks as tk
from max.store import knowledge as kn
from max.store import plans as ps

ACTIONS = ("record_decision", "propose_tasks", "update_task", "show_plan")   # handled by the service (cards, approval)


@dataclass
class PlanContext:
    """What these tools need beyond a Run (set by the service for each run)."""
    incoming: Any                                   # max.agent.intake.Incoming
    limits: Any
    offers: list[dict] = field(default_factory=list)


def _ctx(run: Run) -> PlanContext:
    if run.plans is None:
        raise ToolError("Plans and decisions aren't available here.")
    return run.plans


async def _places(run: Run) -> set[str]:
    """The places everyone in the audience may see, checked with Teams now."""
    return await live_check(run, set(run.allowed))


def _place_name(conn, key: str) -> str:
    return (kn.place(conn, key) or {}).get("name", "a chat")


# ---------------------------------------------------------------- decisions

class DecisionArgs(BaseModel):
    what: str = Field(min_length=3, max_length=300, description="The decision in one line, e.g. 'Launch moves to "
                                                                 "15 Jan'")
    topic: str = Field(min_length=2, max_length=80, description="What it is about, in 2-4 words (e.g. 'launch date')")
    quote: str = Field(min_length=4, max_length=500, description="The exact words from the message in THIS "
                                                                  "conversation where the decision was said")
    replaces: int | None = Field(None, ge=0, description="Leave empty the first time. If you were shown active "
                                                         "decisions on the same topic: the id it replaces, or 0 for none")


NOT_READING_SAY = ("I'm not reading this place (the team lead turned it off on the Setup page), so I can't log "
                   "decisions or make plans here.")
# Step 11 fix (B19): the model told people "I don't have access to this channel, ask me in our 1:1 chat" (wrong
# reason, wrong advice): the words to say are given, as schedule_job gives its time
NOT_READING = (f"Not done: this place is turned off on the Setup page, so you don't read it. Tell them in one line, in "
               f"these words: \"{NOT_READING_SAY}\" Don't suggest another place or chat.")


def check_decision(run: Run, args: DecisionArgs, places: set[str]) -> tuple[dict, list[dict]]:
    """(the message it was said in, active decisions on the same topic). Raises if it can't be logged."""
    ctx = _ctx(run)
    conn = run.knowledge.conn
    if not run.place_key:
        raise ToolError("I haven't read this conversation yet, so I can't log a decision from it.")
    if run.place_key in kn.off_places(conn):           # Step 10: turned off on the setup page
        raise ToolError(NOT_READING)
    msg = dec.said_in(conn, run.place_key, args.quote, ctx.incoming)
    if msg is None:
        raise ToolError("The quote must be the exact words of a person's message in this conversation. Quote them "
                        "exactly (or ask the person to say the decision to you).")
    if ps.logged(conn, run.place_key, msg["id"], args.what):
        raise ToolError("That decision is already in the log.")
    # a reversal links only decisions of the SAME place: the old one's place would otherwise show the new one's text
    same = ps.same_topic(conn, {run.place_key}, args.topic, args.what)
    return msg, same


def decision_line(conn, d: dict, tz, today: date | None = None) -> str:
    # Step 13b: a decision noted in a call says where and when in the call it was said (team time)
    when = ps.said_in_call(d, tz, today) if ps.from_call(d) else _day(d["decided_at"], tz)
    line = f"D{d['id']} · {d['what']} · decided by {d['decided_by_name'] or 'someone'}, {when} · in " \
           f"{_place_name(conn, d['place_key'])}"
    if d["state"] == "replaced" and d["replaced_by"]:
        new = ps.decision(conn, d["replaced_by"]) or {}
        line += f" · REPLACED on {_day(new.get('decided_at', ''), tz)} by D{d['replaced_by']} ({new.get('what', '')})"
    return line


def candidates_text(conn, same: list[dict], tz) -> str:
    return ("Not saved yet. These active decisions look like the same topic:\n" +
            "\n".join(decision_line(conn, d, tz) for d in same) +
            "\nCall again with replaces=<the number after D> if the new decision replaces one, or replaces=0 if not.")


@tool("L2")
async def record_decision(run: Run, args: DecisionArgs) -> ToolResult:
    """Log a decision in the decisions log. ONLY when someone asks you to log one ("log this as a decision") or tells
    you a decision ("@Max we decided: ..."). Never on your own. Code takes who decided and when from the message."""
    return ToolResult("Recorded.")   # never runs: the service records it (max/agent/plan_cards.py)


@tool("L1")
async def offer_decision(run: Run, args: DecisionArgs) -> ToolResult:
    """While answering anyway: you see a clear decision in THIS conversation that is not in the log. Adds a 'Log it?'
    button to your reply (people decide; nothing is logged now). At most one per reply."""
    ctx = _ctx(run)
    places = await _places(run)
    msg, same = check_decision(run, args, places)
    if ctx.offers:
        raise ToolError("One 'Log it?' offer per reply.")
    old = next((d for d in same if d["id"] == args.replaces), None) if args.replaces else \
        (same[0] if len(same) == 1 and args.replaces is None else None)
    ctx.offers.append({"what": args.what, "topic": args.topic, "quote": args.quote, "message": msg,
                       "replaces": old["id"] if old else None, "old_what": old["what"] if old else "",
                       "old_at": _day(old["decided_at"], run.tz) if old else "", "place_key": run.place_key})
    return ToolResult("A 'Log it?' button comes with your reply for the people here. Add one short line, e.g. "
                      "'This looks like a decision. Log it?'.", evidence="")


class ListDecisionsArgs(BaseModel):
    topic: str | None = Field(None, max_length=80, description="What about (words), empty = all")
    from_date: date | None = Field(None, description="Decided on or after this day (YYYY-MM-DD)")
    to_date: date | None = Field(None, description="Decided on or before this day (YYYY-MM-DD)")


@tool("L1")
async def list_decisions(run: Run, args: ListDecisionsArgs) -> ToolResult:
    """The decisions log ("what have we decided about X?"): newest first, active ones, and replaced ones with when
    they changed. Only decisions from places everyone here may see. Decisions from before you joined are not in it:
    search for those and say they are 'from chat, not in the log'."""
    conn = run.knowledge.conn
    places = await _places(run)
    found = ps.decisions(conn, places, cutoffs=kn.history_cutoffs(conn, places, run.audience))
    if args.topic:
        want = ps.words(args.topic)
        found = [d for d in found if want & ps.words(d["topic"] + " " + d["what"])]
    if args.from_date:
        found = [d for d in found if _local_day(d["decided_at"], run.tz) >= args.from_date]
    if args.to_date:
        found = [d for d in found if _local_day(d["decided_at"], run.tz) <= args.to_date]
    if not found:
        return ToolResult("Nothing in the decisions log matches. Search the chats for older talk and say it is "
                          "'from chat, not in the log'.", note="nothing found")
    limit = _ctx(run).limits.get().plans.decisions_listed
    found = sorted(found, key=lambda d: d["state"] != "active")[:limit]     # active first, each newest first
    today = _today(run)
    lines, sids = ["From the decisions log (newest first; REPLACED ones are history, say when they changed):"], []
    for d in found:
        place = kn.place(conn, d["place_key"]) or {"name": "a chat", "kind": "chat", "graph_id": ""}
        if ps.from_call(d):       # Step 13b: said in a call: no Teams message to link to or read again
            src = run.cite(f"decision:{d['id']}", kind="messages", title=f"Decision: {d['what'][:80]}",
                           place=place["name"], place_key=d["place_key"], who=d["decided_by_name"],
                           when=ps.said_in_call(d, run.tz, today), quote=d["quote"][:300], link="",
                           location={"kind": "call", "place": d["place_key"], "call": d["call_id"],
                                     "line": d["line_n"]})
            extra = ""
        else:
            src = run.cite(f"decision:{d['id']}", kind="messages", title=f"Decision: {d['what'][:80]}",
                           place=place["name"], place_key=d["place_key"], who=d["decided_by_name"],
                           when=_day(d["decided_at"], run.tz), quote=d["quote"][:300],
                           link=message_link(place, d["message_id"], d["thread_root"])
                           if place.get("graph_id") else "",
                           location={"kind": "messages", "place": d["place_key"], "messages": [d["message_id"]]})
            said = message_now(run, d["place_key"], d["message_id"])   # its message as it is now: the concrete date
            extra = f" · its message now: \"{said}\"" if said and said[:80] not in d["quote"] else ""
        lines.append(f"[{src.sid}] {decision_line(conn, d, run.tz, today)} · \"{d['quote'][:200]}\"{extra}")
        sids.append(src.sid)
    return ToolResult("\n".join(lines), sids)


def _local_day(iso: str, tz) -> date:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(tz).date()


def _today(run: Run) -> date:
    """Today in team time, by Max's clock (follows time travel in the simulator)."""
    clock = getattr(run.jobs, "clock", None)
    return (clock.now().astimezone(run.tz) if clock is not None else datetime.now(run.tz)).date()


# ---------------------------------------------------------------- tasks and plans

class TaskItem(BaseModel):
    title: str = Field(min_length=2, max_length=200, description="The task, short (e.g. 'Price list')")
    owner: str | None = Field(None, max_length=80, description="Who does it (a person's name as people wrote it); "
                                                              "empty if nobody was named")
    due: date | None = Field(None, description="Due day (YYYY-MM-DD) ONLY if a message gives one; never guess")
    source: str = Field(min_length=2, max_length=10, description="The source id (S3) the task comes from, or 'here' "
                                                                 "when it comes from a message of THIS conversation "
                                                                 "(then quote that message's exact words)")
    offered: bool = Field(False, description="True only if the owner offered it in their own words ('I'll send it')")
    quote: str | None = Field(None, max_length=300, description="Exact words of the message the task comes from "
                                                                "(needed for source 'here'); for offered=true: the "
                                                                "owner's own words")


class ProposeArgs(BaseModel):
    plan_title: str | None = Field(None, max_length=100, description="A new plan's title (e.g. 'Raptor X9 launch')")
    plan: int | None = Field(None, ge=1, description="Or the number of an existing plan here (from list_tasks)")
    items: list[TaskItem] = Field(min_length=1, max_length=50)


@tool("L3")
async def propose_tasks(run: Run, args: ProposeArgs) -> ToolResult:
    """'Make a plan from this' (a thread, this chat, or a file the person names): propose the tasks with owners and
    due days. The person who asked approves the whole batch on a card; then the tasks are in the plan. Every task
    needs a source you read; due days only where a message gives one."""
    return ToolResult("Proposed.")   # never runs: the service asks for approval (max/agent/plan_cards.py)


class UpdateArgs(BaseModel):
    task: int = Field(ge=1, description="The task's number (from list_tasks)")
    status: Literal["open", "done", "blocked"] | None = None
    due: date | None = Field(None, description="A new due day (YYYY-MM-DD)")
    owner: str | None = Field(None, max_length=80, description="A new owner (name)")
    note: str | None = Field(None, max_length=300, description="Why it is blocked (needed for status=blocked)")
    why: str = Field(min_length=2, max_length=300, description="Why it changes (the person's words)")


@tool("L2")
async def update_task(run: Run, args: UpdateArgs) -> ToolResult:
    """Change a task (done, new date, blocked with the reason, new owner) when someone asks. The task's owner or the
    plan's owner: at once; anyone else: the plan's owner approves on a card."""
    return ToolResult("Updated.")    # never runs: the service does it (max/agent/plan_cards.py)


class ListTasksArgs(BaseModel):
    plan: int | None = Field(None, ge=1, description="One plan's number")
    owner: str | None = Field(None, max_length=80, description="Only this person's tasks (name)")
    status: Literal["open", "late", "blocked", "done"] | None = None
    due_before: date | None = Field(None, description="Due on or before this day")


@tool("L1")
async def list_tasks(run: Run, args: ListTasksArgs) -> ToolResult:
    """Plans and their tasks (title, owner, due, status), from Max's plans: the one source of truth. Only plans of
    places everyone here may see."""
    conn = run.knowledge.conn
    today = _today(run)                                     # Max's clock: follows time travel in the simulator
    places = await _places(run)
    plans = [p for p in ps.plans_in(conn, places, cutoffs=kn.history_cutoffs(conn, places, run.audience))
             if not args.plan or p["id"] == args.plan]
    if not plans:
        return ToolResult("There are no plans here yet. People make one with '@Max make a plan from this'.",
                          note="nothing found")
    lines = []
    for p in plans:
        place = kn.place(conn, p["place_key"]) or {"name": "a chat"}
        src = run.cite(f"plan:{p['id']}", kind="plan", title=f"Plan: {p['title']}", place=place["name"],
                       place_key=p["place_key"], who=p["owner_name"], quote=p["title"])
        tasks = tk.order(ps.tasks_of(conn, p["id"]), today)
        lines.append(f"[{src.sid}] Plan {p['id']}: {p['title']} · owner {p['owner_name']} · {place['name']} · "
                     f"{tk.progress(tasks, today)}")
        for t in tasks:
            status = tk.shown_status(t, today)
            if args.status and status != args.status:
                continue
            if args.owner and args.owner.lower() not in (t["owner_name"] or "").lower():
                continue
            if args.due_before and (not t["due"] or t["due"] > args.due_before.isoformat()):
                continue
            extra = (f" · blocked: {t['note']}" if t["note"] and status == "blocked" else "") + \
                ("" if t["confirmed"] else " · not confirmed yet")
            lines.append(f"  task {t['id']}: {t['title']} · {t['owner_name'] or 'owner needed'} · due "
                         f"{tk.day_text(t['due'])} · {status}{extra}")
    return ToolResult("\n".join(lines))


class ShowPlanArgs(BaseModel):
    plan: int = Field(ge=1, description="The plan's number (from list_tasks)")


@tool("L2")
async def show_plan(run: Run, args: ShowPlanArgs) -> ToolResult:
    """'Plan status': post the plan's living card here, fresh (the older copy turns into a pointer). Only for a plan
    of this conversation."""
    return ToolResult("Shown.")      # never runs: the service posts the card (max/agent/plan_cards.py)
