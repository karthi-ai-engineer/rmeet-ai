"""
Reminder tools (05-tools.md Part 4): schedule_job, list_jobs, cancel_job. Plain Python, registered with the same
@tool registry as the other tools (imported at the end of tools.py).

The model gives STRUCTURED fields (a date, a time, minutes from now, a repeat); code does all date maths and checks
(in the future, a real time, repeats no more often than [jobs] min_repeat_min) and repeats the time back with the time
zone: "Today 16:00 (Tokyo)". A day without a time means the start of working hours (09:00).

Levels (05-tools.md Part 3): schedule_job L2 (for yourself, this chat, or another person: sent privately to them,
counting toward their daily private-message limit); list_jobs L1; cancel_job L2 for your own (someone else's: only
who set it, the person it is for, or the team lead).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, field_validator

from max.agent import jobs as jobs_mod
from max.agent.tools import Run, ToolError, ToolResult, tool
from max.clock import at_local, parse, utc

Day = Literal["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class ScheduleArgs(BaseModel):
    text: str = Field(min_length=1, max_length=300, description="What to remind about, in the person's words "
                                                                "(e.g. 'call Northwind')")
    who: str = Field("me", max_length=60, description="'me' (the person asking: privately, in their 1:1 chat with "
                                                     "you), 'this chat' (posted here) or another person's name "
                                                     "(sent privately to them)")
    in_minutes: int | None = Field(None, ge=1, le=60 * 24 * 366, description="From now, e.g. 60 for 'in 1 hour'")
    day: date | None = Field(None, description="The day (YYYY-MM-DD); with no time it means the start of the work "
                                               "day (09:00)")
    time: str | None = Field(None, description="The time of day, 24 h 'HH:MM' (e.g. '15:00')")
    repeat: Literal["no", "daily", "weekdays", "weekly", "every_n_minutes"] = Field(
        "no", description="Repeat: daily, on weekdays, weekly on repeat_days, or every every_minutes")
    repeat_days: list[Day] = Field(default_factory=list, max_length=7, description="For weekly: e.g. ['Mon']")
    every_minutes: int | None = Field(None, ge=1, le=60 * 24, description="For every_n_minutes, e.g. 120")
    until: date | None = Field(None, description="Last day of a repeat (YYYY-MM-DD), if they said one")

    @field_validator("time")
    @classmethod
    def _hhmm(cls, v):
        if v is None:
            return v
        parts = v.strip().split(":")
        if len(parts) != 2 or not all(p.isdigit() for p in parts) or not (0 <= int(parts[0]) < 24 and
                                                                         0 <= int(parts[1]) < 60):
            raise ValueError("use 24 h 'HH:MM', e.g. '15:00'")
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}"


def when_from(args: ScheduleArgs, now: datetime, tz_name: str, work_start: str) -> datetime:
    """The first time, worked out by code. Raises ToolError for a time in the past or no time at all."""
    tz = ZoneInfo(tz_name)
    if args.in_minutes and (args.day or args.time):
        raise ToolError("Give either in_minutes or a day / time, not both.")
    if args.in_minutes:
        t = utc(now) + timedelta(minutes=args.in_minutes)
    elif args.day or args.time:
        t = at_local(args.day or now.astimezone(tz).date(), args.time or work_start, tz)
    elif args.repeat == "no":
        raise ToolError("When? Ask them for a day or a time (or 'in N minutes').")
    else:
        t = utc(now)
    if args.repeat != "no":     # a repeat's first time comes from its rule: its days and 'until' count (review)
        rep = repeat_from(args, t, work_start, tz)
        first = jobs_mod.next_time(rep, tz, max(t, utc(now)) - timedelta(seconds=1))
        if first is None:
            raise ToolError("That repeat has already ended (its last day has passed).")
        return first
    if t <= utc(now):
        raise ToolError(f"{jobs_mod.when_text(t, tz_name, now)} has already passed. Ask them which day they mean "
                        "(e.g. tomorrow) in one short question.")
    return t


def repeat_from(args: ScheduleArgs, first: datetime, work_start: str, tz) -> dict | None:
    if args.repeat == "no":
        return None
    at = args.time or (f"{first.astimezone(tz):%H:%M}" if args.in_minutes else work_start)
    until = args.until.isoformat() if args.until else ""
    if args.repeat == "every_n_minutes":
        if not args.every_minutes:
            raise ToolError("every_n_minutes needs every_minutes.")
        return {"freq": "minutes", "every": args.every_minutes, "start": jobs_mod.iso(first), "until": until}
    if args.repeat == "daily":
        return {"freq": "daily", "every": 1, "at": at, "start": jobs_mod.iso(first), "until": until}
    days = list(jobs_mod.DAYS[:5]) if args.repeat == "weekdays" else list(dict.fromkeys(args.repeat_days))
    if not days:
        raise ToolError("A weekly repeat needs repeat_days, e.g. ['Mon'].")
    return {"freq": "weekly", "every": 1, "days": days, "at": at, "start": jobs_mod.iso(first), "until": until}


async def _person(run: Run, name: str) -> tuple[str, str]:
    """(AAD id, display name) of a person in the directory, by part of their name."""
    try:
        people = await run.knowledge.directory()
    except Exception as e:
        raise ToolError(f"The company directory can't be read right now ({type(e).__name__}).")
    want = name.lower().strip().lstrip("@")
    hits = [p for p in people if want and want in (p.get("displayName") or "").lower() and p.get("id")]
    if not hits:
        raise ToolError(f"Nobody called {name!r} is in the directory.")
    if len(hits) > 1:
        raise ToolError(f"{name!r} matches several people: {', '.join(sorted(p['displayName'] for p in hits))}. "
                        "Ask which one.")
    return hits[0]["id"], hits[0].get("displayName") or name


@tool("L2")
async def schedule_job(run: Run, args: ScheduleArgs) -> ToolResult:
    """Set a reminder: once (in N minutes, or a day and/or time) or repeating. For 'me' it comes privately in the
    person's 1:1 chat with you; 'this chat' posts it here; another person's name sends it privately to them. Give
    the time as fields; you get the exact time back: repeat it to the person exactly as given."""
    engine = run.jobs
    if engine is None:
        raise ToolError("Reminders aren't available right now.")
    lim = engine.limits.get()
    tz_name = lim.time.team_timezone
    now = engine.clock.now()
    first = when_from(args, now, tz_name, lim.time.work_start)
    repeat = repeat_from(args, first, lim.time.work_start, ZoneInfo(tz_name))
    who = args.who.strip().lower()
    target = {}
    if who in ("me", "myself", run.asker_name.lower(), (run.asker_name.split() or [""])[0].lower()):
        if engine.blocked(run.asker):        # they'd never get it: say so now, not silently later (review)
            raise ToolError("They turned off messages from you in Teams, so a private reminder can't reach them. "
                            "Offer to post it in this chat instead (who: 'this chat').")
        target = {"person": run.asker, "person_name": run.asker_name}
        where = "in our 1:1 chat"
    elif who in ("this chat", "here", "this channel", "this thread", "us", "everyone"):
        target = {"conversation": run.conversation, "service_url": run.service_url, "bot_id": run.bot_id,
                  "place_name": run.place_name}
        where = "here"
    else:
        pid, pname = await _person(run, args.who)
        if pid == run.asker:
            target, where = {"person": run.asker, "person_name": run.asker_name}, "in our 1:1 chat"
        else:
            if engine.blocked(pid):
                raise ToolError(f"{pname} has turned off messages from me, so I can't remind them.")
            target, where = {"person": pid, "person_name": pname}, f"to {pname}, privately"
    target.setdefault("service_url", run.service_url)    # a first 1:1 chat is opened at the right Teams service
    target.setdefault("bot_id", run.bot_id)
    try:
        job = engine.add("reminder", due_at=first, tz=tz_name, owner=run.asker, owner_name=run.asker_name,
                         text=args.text.strip(), repeat=repeat, **target)
    except jobs_mod.JobError as e:
        raise ToolError(str(e))
    when = jobs_mod.when_text(parse(job["due_at"]), tz_name, now)
    rep = f", repeating {jobs_mod.repeat_text(job['repeat'])}" if job["repeat"] else ""
    return ToolResult(f"Reminder #{job['id']} set: {when}{rep}, {where}: “{job['text']}”. Tell them in one line, "
                      f"with the time exactly as written here ({when}).",
                      evidence=f"Reminder #{job['id']} set: {when}{rep}, {where}: “{job['text']}”")


class ListArgs(BaseModel):
    pass


@tool("L1")
async def list_jobs(run: Run, args: ListArgs) -> ToolResult:
    """The reminders the person asking has set, or that go to them (soonest first), with their numbers (to cancel)."""
    engine = run.jobs
    if engine is None:
        raise ToolError("Reminders aren't available right now.")
    now = engine.clock.now()
    mine = engine.mine(run.asker)
    if run.shared:      # privacy: in a shared place only the reminders that go to this place are shown
        here = [j for j in mine if j["conversation"] and j["conversation"] == run.conversation]
        hidden = len(mine) - len(here)
        lines = [jobs_mod.personal_note(j, now) for j in here]
        if hidden:
            lines.append(f"({hidden} private reminder{'s' if hidden != 1 else ''}: ask me in our 1:1 chat to see "
                         f"{'them' if hidden != 1 else 'it'})")
    else:
        lines = [jobs_mod.personal_note(j, now) for j in mine]
    if not lines:
        return ToolResult("No active reminders.")
    return ToolResult("Active reminders:\n" + "\n".join(lines))


class CancelArgs(BaseModel):
    job: int = Field(ge=1, description="The reminder's number (#12 from list_jobs or the read-back)")


@tool("L2")
async def cancel_job(run: Run, args: CancelArgs) -> ToolResult:
    """Cancel a reminder by its number. Only who set it, the person it is for, or the team lead may."""
    engine = run.jobs
    if engine is None:
        raise ToolError("Reminders aren't available right now.")
    lead = False
    job = engine.get(args.job)
    mine = job is not None and run.asker and run.asker in (job["owner"], job["person"])
    # the team lead: only for reminders posted into THIS conversation (never someone's private one; review)
    if job is not None and not mine and job["conversation"] and run.place_key and \
            job["conversation"].split(";messageid=")[0] == run.conversation.split(";messageid=")[0]:
        try:
            lead = run.asker in set(await run.knowledge.team_owners(run.place_key) or [])
        except Exception:
            lead = False
    if not mine and not lead:
        raise ToolError(f"There is no reminder #{args.job} you can cancel. Only who set it, the person it is for, "
                        "or the team lead (for reminders in this chat) can.")
    ok, text = engine.cancel(args.job, by=run.asker, lead=lead)
    if not ok:
        raise ToolError(f"There is no reminder #{args.job} you can cancel.")
    private = job["person"] or (run.shared and job["conversation"] != run.conversation)
    if not mine or private and run.shared:
        return ToolResult(f"Cancelled reminder #{args.job}. Say so in one line (don't repeat its words).")
    return ToolResult(text + " Say so in one line.")


class TaskRemindersArgs(BaseModel):
    on: bool = Field(description="true: turn them back on; false: stop them")
    kind: Literal["chases", "plan_notes"] = Field("chases", description="'chases': my kind reminders about the "
                                                  "person's own tasks; 'plan_notes': my notes about late tasks in "
                                                  "plans they own")


@tool("L2")
async def task_reminders(run: Run, args: TaskRemindersArgs) -> ToolResult:
    """Turn the private task reminders (chases) or late-task notes for the person asking off ("Stop these") or back
    on. Only for themselves."""
    from max.store import plans as ps
    if not run.asker:
        raise ToolError("I don't know who is asking.")
    ps.set_stopped(run.knowledge.conn, run.asker, args.kind, not args.on)
    what = "task reminders" if args.kind == "chases" else "notes about late tasks in your plans"
    return ToolResult(f"{what.capitalize()} are {'back on' if args.on else 'off'} for {run.asker_name or 'them'}. "
                      "Say so in one line.")
