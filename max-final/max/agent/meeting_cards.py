"""
Meetings around a run (Step 9d; step-9.md decisions 1, 4, 5, 11-15), framework-free. Mixed into Answers
(max/agent/service.py) like PlanCards.

- get_calendar: the asker's own meetings, live from Outlook, each cited (S3). In a shared place a meeting shows its
  details only if everyone here is invited (else only its time: "details only in your 1:1 chat").
- propose_meeting / move_meeting / cancel_meeting: code checks everything (people inside the company, the asker is
  the organizer, no whole series), reads free/busy and finds the times; the run pauses on a card only the asker can
  press. Other people show only as "busy", never with their meeting titles.
- At the click: free/busy is read AGAIN. Taken -> the same card shows who is now busy and fresh times (no AI call).
  Free -> Outlook is called once (a done-once key; a booking's transactionId), the card becomes the record and the
  run goes on so Max can confirm in one line.
"""

from __future__ import annotations

import logging
import math
from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from max.agent import meeting_tools as mt
from max.agent import tools
from max.agent.runner import Halt
from max.clock import at_local, iso, parse, utc
from max.graph.client import GraphError
from max.mail import recipients
from max.meetings import booking
from max.meetings import slots as sl
from max.store import cards as cs
from max.store import meetings as ms
from max.store import runs as rs
from max.teams import cards as cardjson
from max.teams import meeting_cards as mj
from max.teams.answer import card_activity

log = logging.getLogger("max.agent")

KINDS = ("meeting_book", "meeting_move", "meeting_cancel")
VERB = {"book": "book", "move": "move", "cancel": "cancel"}
NOTHING = {"book": "Nothing was booked.", "move": "Nothing was moved.", "cancel": "Nothing was cancelled."}
SERIES_TEXT = "I can only change one meeting of a repeating series. Please change the whole series in Outlook."
RANGE_WORDS = {"today": "today", "tomorrow": "tomorrow", "this_week": "this week", "next_week": "next week"}


def _slot_dict(s: sl.Slot) -> dict:
    return {"start": iso(s.start), "end": iso(s.end), "tentative": list(s.tentative),
            "back_to_back": list(s.back_to_back), "busy": list(s.busy), "away": list(s.away)}


def _slot(d: dict) -> sl.Slot:
    return sl.Slot(parse(d["start"]), parse(d["end"]), tuple(d.get("tentative") or ()),
                   tuple(d.get("back_to_back") or ()), tuple(d.get("busy") or ()), tuple(d.get("away") or ()))


def _without(people: list[sl.Schedule], old: tuple[datetime, datetime] | None) -> list[sl.Schedule]:
    """Moving a meeting: its own time doesn't count as busy (for anyone in it). (Same as slots.py's newer
    `ignore=(start, end)` keyword; works with either version.)"""
    if old is None:
        return people
    return [replace(p, busy=tuple(b for b in p.busy if (b.start, b.end) != old)) for p in people]


def _names(people: list[str] | tuple, names: dict) -> str:
    shown = [names.get(p, p) for p in people]
    if len(shown) <= 1:
        return "".join(shown)
    return ", ".join(shown[:-1]) + " and " + shown[-1]


def _in_words(text: str, names: dict) -> str:
    """A slots.py sentence ("praga@… is busy then") with people's names instead of their addresses."""
    for address, name in names.items():
        text = text.replace(address, name)
    return text


def slot_notes(s: dict, names: dict) -> str:
    """What to know about one offered time, in plain words (no meeting titles: only who)."""
    out = []
    if s.get("busy"):
        out.append(f"{_names(s['busy'], names)} {'is' if len(s['busy']) == 1 else 'are'} busy then")
    if s.get("away"):
        out.append(f"{_names(s['away'], names)} {'is' if len(s['away']) == 1 else 'are'} out of office")
    if s.get("tentative"):
        out.append(f"{_names(s['tentative'], names)} {'has' if len(s['tentative']) == 1 else 'have'} a tentative "
                   "meeting then")
    if s.get("back_to_back"):
        out.append(f"right next to another meeting for {_names(s['back_to_back'], names)}")
    return " · ".join(out)


class MeetingCards:
    """Mixed into Answers: uses its conn, knowledge, limits, _now (PlanCards), _post, _update, _start, _locked,
    _run and view()."""

    # ---------------------------------------------------------------- the tools (called from act())

    async def _meeting_action(self, job, name: str, args: dict, call_id: str = "") -> str:
        try:
            job.doing = "checking calendars…"
            if name == "get_calendar":
                return await self._calendar_tool(job, mt.CalendarArgs.model_validate(args))
            if name == "propose_meeting":
                return await self._propose_meeting(job, mt.ProposeMeetingArgs.model_validate(args), call_id)
            if name == "move_meeting":
                return await self._move_meeting(job, mt.MoveMeetingArgs.model_validate(args), call_id)
            if name == "cancel_meeting":
                return await self._cancel_meeting(job, mt.CancelMeetingArgs.model_validate(args), call_id)
        except tools.ToolError as e:
            rs.audit(self.conn, job.run_id, "tool", tool=name, input=args, note=f"problem: {e}")
            return f"Problem: {e}"
        except Halt:
            raise
        except ValueError as e:   # wrong inputs (pydantic)
            return f"Problem: wrong input for {name}: {str(e)[:300]}"
        return f"Problem: there is no tool {name!r}."

    def _team_tz(self) -> ZoneInfo:
        return ZoneInfo(self.limits.get().time.team_timezone)

    async def _directory(self) -> list[dict]:
        try:
            return await self.knowledge.directory()
        except Exception as e:
            raise tools.ToolError(f"I can't read the company directory right now ({type(e).__name__}).")

    async def _me(self, job, people: list[dict] | None = None) -> dict:
        """The asker as {id, name, address} (their mailbox: the meeting is theirs)."""
        people = people if people is not None else await self._directory()
        me = next((p for p in people if p.get("id") == job.inc.asker_id), None)
        address = ((me or {}).get("mail") or (me or {}).get("userPrincipalName") or "").strip().lower()
        if not address:
            raise tools.ToolError("I can't find your mailbox in the company directory, so I can't use your calendar.")
        return {"id": job.inc.asker_id, "name": (me or {}).get("displayName") or job.inc.asker_name,
                "address": address}

    async def _invitees(self, job, names: list[str]) -> tuple[dict, list[dict]]:
        """Names -> company members (code, never the AI). Anyone outside, a guest, unknown or ambiguous: no card."""
        people = await self._directory()
        me = await self._me(job, people)
        found = recipients.resolve(names, people, self.limits.get().mail.company_domains)
        ambiguous = [r for r in found if r.problem == "ambiguous"]
        if ambiguous:
            raise tools.ToolError("; ".join(r.reason for r in ambiguous) + f". Ask {job.inc.asker_name} which one "
                                  "they mean (no card yet), then call again with the full name.")
        bad = [r for r in found if not r.ok]
        if bad:
            raise tools.ToolError("; ".join(r.reason for r in bad) + ". I can only invite people inside the company, "
                                  f"so there is no card. Tell {job.inc.asker_name} in one line.")
        out, seen = [], {me["address"]}
        for r in found:
            if r.address not in seen:
                seen.add(r.address)
                out.append({"name": r.name or r.address, "address": r.address})
        if not out:
            raise tools.ToolError("Who should come? Name at least one other person.")
        return me, out

    async def _schedules(self, asker: str, addresses: list[str], start: datetime, end: datetime):
        try:
            return await booking.schedules(self.knowledge.graph, asker, addresses, start, end)
        except GraphError as e:
            raise tools.ToolError(f"I can't read the calendars right now ({e}). Try again in a minute.")

    async def _find(self, asker: str, addresses: list[str], duration: int, range_: str | None, part: str,
                    now: datetime, old: tuple | None = None) -> tuple[sl.Found, sl.Window]:
        """Fresh free/busy for everyone, then the times by code (slots.find_slots)."""
        lim = self.limits.get()
        try:
            window = sl.resolve_range(range_, part, now, lim)
        except (ValueError, IndexError) as e:          # (IndexError: older slots.py when no work time fits)
            raise tools.ToolError(f"{e}. For when, use {mt.RANGE_HELP}.")
        if not window.days:
            raise tools.ToolError("There is no working day with time left in that range: ask for another one.")
        tz = self._team_tz()
        extra = math.ceil(lim.meetings.widen_days * 7 / max(1, len(lim.time.days))) + 7   # room to widen once
        start = max(utc(now), at_local(window.days[0], "00:00", tz))
        end = at_local(window.days[-1] + timedelta(days=1 + extra), "00:00", tz)
        people = _without(await self._schedules(asker, addresses, start, end), old)
        try:
            found = sl.find_slots(people, duration, window, now, lim)
        except ValueError as e:
            raise tools.ToolError(str(e))
        return found, window

    def _found_notes(self, found: sl.Found, range_: str | None, names: dict) -> tuple[list[str], list[str]]:
        """(notes, warnings) for the card about how the times were found."""
        lim = self.limits.get()
        notes, warnings = [], []
        if found.window.note:
            notes.append(found.window.note)
        if found.widened:
            r = (range_ or "").lower()
            words = RANGE_WORDS.get(r) or (sl.day_text(date.fromisoformat(r[5:])) if r.startswith("date:") else
                                           f"the next {lim.meetings.default_days} work days")
            notes.append(f"Nothing fit {words}, so I looked up to {lim.meetings.widen_days} more work days ahead.")
        if found.unknown:
            notes.append(f"I couldn't read {_names(found.unknown, names)}'s calendar, so their free time isn't "
                         "checked.")
        if found.kind == "least_bad":
            warnings.append("Nobody is free at the same time then: these are the times with the fewest people busy.")
        return notes, warnings

    async def _times(self, job, *, me: dict, addresses: list[str], names: dict, duration: int, args,
                     old: tuple | None = None) -> dict:
        """The times for the card: the typed one if it fits, else what code finds. Raises when nothing at all fits."""
        lim, tz, now = self.limits.get(), self._team_tz(), self._now()
        notes, warnings = [], []
        if args.at:
            today = now.astimezone(tz).date()
            try:
                day = mt.one_day(args.range, today)
            except ValueError:
                day = None
            if day is None:
                raise tools.ToolError("With at, give the day as range: today, tomorrow or date:YYYY-MM-DD.")
            if day < today:
                raise tools.ToolError(f"{sl.day_text(day)} is in the past (today is {today.isoformat()}).")
            start = at_local(day, args.at, tz)
            end = start + timedelta(minutes=duration)
            people = _without(await self._schedules(me["id"], addresses, start, end), old)
            problems = sl.problems_at(start, duration, people, now, lim)
            if old is not None and (start, end) == old:
                problems = ["that's the time it already has"]
            if not problems:
                return {"slots": [_slot_dict(sl.Slot(start, end))], "found": "typed", "notes": [], "warnings": []}
            notes.append(_in_words(f"{mt.short_when(start, tz)} doesn't work: {'; '.join(problems)}. Other times:",
                                   names))
        found, _ = await self._find(me["id"], addresses, duration, args.range, args.part_of_day, now, old)
        if found.kind == "none":
            raise tools.ToolError("No time fits inside everyone's working hours in that range, not even after "
                                  "looking further. Ask for another range (or fewer people).")
        more, warn = self._found_notes(found, args.range, names)
        return {"slots": [_slot_dict(s) for s in found.slots], "found": found.kind, "notes": notes + more,
                "warnings": warnings + warn}

    async def _calendar_tool(self, job, args: mt.CalendarArgs) -> str:
        """get_calendar: the asker's own meetings, cited. Shared place: details only if everyone here is invited."""
        run, tz = job.run, self._team_tz()
        try:
            start, end, words = mt.calendar_span(args.range, self._now(), tz)
        except ValueError:
            raise tools.ToolError(f"Use range {mt.RANGE_HELP}.")
        people = await self._directory()
        me = await self._me(job, people)
        ids = {(p.get("mail") or "").lower(): p.get("id") for p in people if p.get("mail")}
        try:
            events = await booking.calendar(self.knowledge.graph, me["id"], start, end)
        except GraphError as e:
            raise tools.ToolError(f"I can't read your calendar right now ({e}).")
        shared = job.situation is None or job.situation.shared
        audience = set(job.situation.audience) if job.situation is not None else {me["id"]}
        lines = [f"Your meetings, {words} (team time, your own calendar; use the id to move or cancel one):"]
        n = 0
        for ev in events:
            if ev.get("isCancelled"):
                continue
            n += 1
            if n > mt.CALENDAR_MAX:
                lines.append("(more meetings: ask for a shorter range)")
                break
            s, e = booking.start_end(ev)
            when = mt.when_text(s, e, tz)
            mine = booking.is_organizer(ev, me["address"])
            invited = booking.attendees(ev)
            org = ((ev.get("organizer") or {}).get("emailAddress") or {}).get("address", "").lower()
            in_it = {ids.get(a) for a in [org] + [p["address"] for p in invited]} | {me["id"]}
            private = (ev.get("sensitivity") or "normal") in ("private", "confidential")
            hidden = shared and (private or not audience <= in_it)
            src = run.cite(f"meeting:{ev['id']}", kind="meeting",
                           title="A meeting in your calendar" if hidden else f"Meeting: {ev.get('subject') or ''}",
                           place="your calendar", place_key="", when=when,
                           location={"kind": "meeting", "event": ev["id"], "start": iso(s), "end": iso(e),
                                     "hidden": hidden})
            if hidden:
                lines.append(f"[{src.sid}] {when} · {'a private event' if private else 'a meeting'} (its details only "
                             "in your 1:1 chat with me)")
                continue
            others = [p["name"] for p in invited if p["address"] != me["address"]]
            line = (f"[{src.sid}] {when} · {ev.get('subject') or '(no title)'} · "
                    + ("you organize" if mine else f"organizer {booking.organizer_name(ev)}")
                    + (f" · with {', '.join(others)}" if others else " · just you")
                    + (" · Teams meeting" if ev.get("isOnlineMeeting") else ""))
            if ev.get("type") == "occurrence":
                line += " · one of a repeating series"
            if ((ev.get("responseStatus") or {}).get("response") or "") == "declined":
                line += " · you declined"
            if booking.CATEGORY in (ev.get("categories") or []):
                line += " · booked with Max"
            lines.append(line)
        if n == 0:
            lines.append(f"No meetings {words}.")
        text = "\n".join(lines)
        run.evidence.append(text)
        rs.audit(self.conn, job.run_id, "tool", tool="get_calendar", input=args.model_dump(), size=len(text))
        return text

    def _wait_for_click(self, job, pending: dict, call_id: str, what: str) -> None:
        job.pending = {**pending, "call_id": call_id, "place": f"{job.inc.asker_name}'s calendar"}
        job.waiting_call = call_id
        rs.audit(self.conn, job.run_id, "gate", tool=what, note=f"needs {job.inc.asker_name}'s click")
        raise Halt("approval")

    async def _propose_meeting(self, job, args: mt.ProposeMeetingArgs, call_id: str) -> str:
        if job.pending is not None:
            raise tools.ToolError("Another action is already waiting for approval. Do one action at a time.")
        lim = self.limits.get()
        me, others = await self._invitees(job, args.people)
        if len(others) + 1 > lim.meetings.max_people:
            raise tools.ToolError(f"At most {lim.meetings.max_people} people in one meeting (asked: "
                                  f"{len(others) + 1} with you).")
        sources = []
        for sid in args.sources:
            src = job.run.sources.get(sid.strip().strip("[]").upper())
            if src is None:
                raise tools.ToolError(f"There is no source {sid!r}: leave sources empty or use an id you were shown.")
            sources.append(src.title[:80])
        names = {me["address"]: me["name"], **{p["address"]: p["name"] for p in others}}
        duration = args.duration_min or lim.meetings.default_minutes
        addresses = [me["address"]] + [p["address"] for p in others]
        times = await self._times(job, me=me, addresses=addresses, names=names, duration=duration, args=args)
        self._wait_for_click(job, {
            "card_kind": "meeting_book", "action": "book", "title": " ".join(args.title.split()),
            "agenda": args.agenda, "people": others, "asker_id": me["id"], "asker_name": me["name"],
            "asker_address": me["address"], "names": names, "duration": duration, "range": args.range,
            "part": args.part_of_day, "sources": sources, **times}, call_id, "propose_meeting")

    async def _own_meeting(self, job, sid: str, verb: str) -> tuple[dict, dict]:
        """(the asker, the meeting fresh from Outlook) for a get_calendar source id. Only meetings the asker
        organizes, never a whole series, never a cancelled one."""
        src = job.run.sources.get(sid.strip().strip("[]").upper())
        if src is None or src.kind != "meeting":
            raise tools.ToolError("Use the meeting's id from get_calendar (e.g. S3); call get_calendar first.")
        loc = src.location or {}
        if loc.get("hidden") and (job.situation is None or job.situation.shared):
            raise tools.ToolError(f"That meeting's details are private here: ask {job.inc.asker_name} to ask me in "
                                  f"our 1:1 chat to {verb} it.")
        me = await self._me(job)
        try:
            ev = await booking.event(self.knowledge.graph, me["id"], loc["event"])
        except GraphError as e:
            if e.status == 404:
                raise tools.ToolError("That meeting isn't in the calendar any more.")
            raise tools.ToolError(f"I can't read the calendar right now ({e}).")
        if ev.get("isCancelled"):
            raise tools.ToolError("That meeting is already cancelled.")
        if ev.get("type") == "seriesMaster":
            raise tools.ToolError(SERIES_TEXT)
        if not booking.is_organizer(ev, me["address"]):
            raise tools.ToolError(f"Only the organizer, {booking.organizer_name(ev)}, can {verb} it: I only {verb} "
                                  f"meetings {job.inc.asker_name} organizes. Say so in one line.")
        return me, ev

    def _meeting_basics(self, me: dict, ev: dict) -> dict:
        s, e = booking.start_end(ev)
        people = [p for p in booking.attendees(ev) if p["address"] != me["address"]]
        return {"event_id": ev["id"], "title": ev.get("subject") or "(no title)", "old_start": iso(s),
                "old_end": iso(e), "people": [{"name": p["name"], "address": p["address"]} for p in people],
                "series": ev.get("type") == "occurrence", "asker_id": me["id"], "asker_name": me["name"],
                "asker_address": me["address"],
                "names": {me["address"]: me["name"], **{p["address"]: p["name"] for p in people}},
                "duration": max(1, int((e - s).total_seconds() // 60))}

    async def _move_meeting(self, job, args: mt.MoveMeetingArgs, call_id: str) -> str:
        if job.pending is not None:
            raise tools.ToolError("Another action is already waiting for approval. Do one action at a time.")
        if args.whole_series:
            raise tools.ToolError(SERIES_TEXT)
        me, ev = await self._own_meeting(job, args.meeting, "move")
        base = self._meeting_basics(me, ev)
        old = (parse(base["old_start"]), parse(base["old_end"]))
        if old[1] <= self._now():
            raise tools.ToolError("That meeting is already over.")
        addresses = [me["address"]] + [p["address"] for p in base["people"]]
        times = await self._times(job, me=me, addresses=addresses, names=base["names"], duration=base["duration"],
                                  args=args, old=old)
        self._wait_for_click(job, {"card_kind": "meeting_move", "action": "move", "range": args.range,
                                   "part": args.part_of_day, **base, **times}, call_id, "move_meeting")

    async def _cancel_meeting(self, job, args: mt.CancelMeetingArgs, call_id: str) -> str:
        if job.pending is not None:
            raise tools.ToolError("Another action is already waiting for approval. Do one action at a time.")
        if args.whole_series:
            raise tools.ToolError(SERIES_TEXT)
        me, ev = await self._own_meeting(job, args.meeting, "cancel")
        base = self._meeting_basics(me, ev)
        if parse(base["old_end"]) <= self._now():
            raise tools.ToolError("That meeting is already over.")
        self._wait_for_click(job, {"card_kind": "meeting_cancel", "action": "cancel", "slots": [],
                                   "reason": " ".join(args.reason.split()), **base}, call_id, "cancel_meeting")

    # ---------------------------------------------------------------- how the cards look

    def _who(self, d: dict) -> str:
        return ", ".join([d["asker_name"]] + [p["name"] for p in d["people"]])

    def meeting_view(self, card: dict, personal: bool = False) -> dict:
        d, state, action = card["data"], card["state"], card["data"]["action"]
        tz = self._team_tz()
        at = cardjson.hhmm(card.get("done_at"), tz)
        if state == "expired":
            return cardjson.expired(f"Expired. {NOTHING[action]}")
        old = mt.when_text(parse(d["old_start"]), parse(d["old_end"]), tz) if d.get("old_start") else ""
        if state == "done":
            done, who = d.get("done"), card.get("done_name") or ""
            if card.get("done_verb") == "deny":
                return mj.record({"book": "Not booked", "move": "Not moved", "cancel": "Not cancelled"}[action],
                                 [("Meeting", d["title"])], f"Denied by {who}, {at}. {NOTHING[action]}")
            if done:
                when = mt.when_text(parse(done["start"]), parse(done["end"]), tz) if done.get("start") else old
                if action == "book":
                    return mj.record("✅ Meeting booked", [("When", when), ("Who", self._who(d)), ("Topic", d["title"])],
                                     f"Booked after {who}'s OK, {at} · invites sent from {d['asker_name']}'s calendar",
                                     join_url=done.get("join_url", ""))
                if action == "move":
                    return mj.record("✅ Meeting moved", [("Meeting", d["title"]), ("Was", old), ("Now", when)],
                                     f"Moved after {who}'s OK, {at} · everyone got the update; the Teams link stays",
                                     join_url=done.get("join_url", ""))
                return mj.record("✅ Meeting cancelled", [("Meeting", d["title"]), ("When", old),
                                                         ("Reason", d.get("reason", ""))],
                                 f"Cancelled after {who}'s OK, {at} · the reason went to everyone")
            if d.get("failed"):
                return mj.record({"book": "Not booked", "move": "Not moved", "cancel": "Not cancelled"}[action],
                                 [("Meeting", d["title"])], f"{who} said yes at {at}, but {NOTHING[action].lower()} "
                                 f"{d['failed']}")
            return mj.checking("Checking the calendars again…")
        names = d.get("names") or {}
        options = [{"label": mt.short_when(parse(s["start"]), tz),
                    "text": mt.when_text(parse(s["start"]), parse(s["end"]), tz),
                    "notes": slot_notes(s, names)} for s in d.get("slots") or []]
        first = parse(d["slots"][0]["start"]).astimezone(tz) if d.get("slots") else self._now().astimezone(tz)
        warnings = ([d["notice"]] if d.get("notice") else []) + list(d.get("warnings") or [])
        expires = f" · open {d['expires']}" if d.get("expires") else ""
        mris = card["allowed_mri"] if state == "open" else None
        common = dict(warnings=warnings, notes=d.get("notes") or [], personal=personal and state == "open", mris=mris,
                      other_day=first.date().isoformat(), other_time=f"{first:%H:%M}")
        zone = mt.tz_name(tz, first)
        if action == "book":
            sources = f" · agenda from {', '.join(d['sources'])}" if d.get("sources") else ""
            return mj.ask(card["id"], head="📅 Book this meeting?",
                          why=f"{d['asker_name']} asked me to set this up. The invite goes out from "
                              f"{d['asker_name']}'s calendar, with a Teams link.",
                          facts=[("Who", self._who(d)), ("Topic", d["title"]), ("Length", f"{d['duration']} min")],
                          agenda=d.get("agenda"), options=options, pick_title="Book",
                          foot=f"Only {d['asker_name']} can book · times in {zone}{expires}{sources}", **common)
        if action == "move":
            series = " (one meeting of a series)" if d.get("series") else ""
            return mj.ask(card["id"], head="📅 Move this meeting?",
                          why=f"{d['asker_name']} asked me to move it. Everyone gets one update; the Teams link "
                              "stays the same.",
                          facts=[("Meeting", d["title"] + series), ("Now", old), ("Who", self._who(d))],
                          options=options, pick_title="Move to",
                          foot=f"Only {d['asker_name']} can move it · times in {zone}{expires}", **common)
        return mj.ask(card["id"], head="📅 Cancel this meeting?",
                      why=f"{d['asker_name']} asked me to cancel it. Everyone invited gets the reason.",
                      facts=[("Meeting", d["title"]), ("When", old), ("Who", self._who(d)),
                             ("Reason", d.get("reason", ""))],
                      other=False, confirm_title="Cancel meeting", deny_title="Keep it",
                      foot=f"Only {d['asker_name']} can cancel it{expires}",
                      **{**common, "notes": [], "warnings": [d["notice"]] if d.get("notice") else []})

    # ---------------------------------------------------------------- clicks

    async def meeting_card_action(self, card: dict, verb: str, user: str, user_name: str, inputs: dict, out):
        d = card["data"]
        if verb == "refresh":
            return "card", self.meeting_view(card, personal=user in card["allowed"])
        if card["state"] != "open":
            return "card", self.meeting_view(card)
        if user not in card["allowed"]:
            return "message", f"Only {d['asker_name']} can {VERB[d['action']]} this meeting (it's in their name)."
        expected = ("approve", "deny") if d["action"] == "cancel" else ("pick", "other", "deny")
        if verb not in expected:
            return "message", "That button doesn't do anything here."
        chosen = None
        if verb == "pick":
            try:
                chosen = _slot(d["slots"][int(inputs.get("slot"))])
            except (TypeError, ValueError, IndexError, KeyError):
                return "message", "That time isn't on this card any more."
        if verb == "other":
            try:
                day = date.fromisoformat(str(inputs.get("other_day") or "").strip())
                start = at_local(day, mt._hhmm(str(inputs.get("other_time") or "").strip()[:5]), self._team_tz())
            except (TypeError, ValueError):
                return "message", "Pick a day and a time first."
            chosen = sl.Slot(start, start + timedelta(minutes=d["duration"]))
        if not cs.claim(self.conn, card["id"], by=user, by_name=user_name, verb=verb):
            return "card", self.meeting_view(cs.get(self.conn, card["id"]))     # someone was faster: first wins
        card = cs.get(self.conn, card["id"])
        rs.audit(self.conn, card["run_id"], "card", note=f"{verb} by {user_name}")
        try:
            result = await self._meeting_decide(card, verb, chosen)
        except Exception as e:                        # never leave the run waiting: say what happened
            log.exception("meeting card %s failed", card["id"])
            cs.set_data(self.conn, card["id"], {**cs.get(self.conn, card["id"])["data"],
                                                "failed": f"something went wrong ({type(e).__name__})."})
            result = f"Approved, but something went wrong, so {NOTHING[d['action']].lower()} Say so in one line."
        card = cs.get(self.conn, card["id"])
        if result is None:                            # the time was taken / didn't fit: the same card, new times
            if card.get("message_id"):
                await self._update(out, card["message_id"], card_activity(self.meeting_view(card)))
            return "card", self.meeting_view(card, personal=True)
        rs.audit(self.conn, card["run_id"], "act", tool=f"{d['action']}_meeting", note=result)
        self._meeting_resume(card, result, out)
        if card.get("message_id"):
            await self._update(out, card["message_id"], card_activity(self.meeting_view(card)))
        return "card", self.meeting_view(card)

    def _again(self, card: dict, d: dict, notice: str, times: dict | None = None) -> None:
        """Not done: the same card opens again with what changed (and fresh times)."""
        cs.set_data(self.conn, card["id"], {**d, "notice": notice, **(times or {})})
        cs.reopen(self.conn, card["id"])

    async def _meeting_decide(self, card: dict, verb: str, chosen: sl.Slot | None) -> str | None:
        """Deny, or check again and do it. Returns what the run is told; None = not done, the card is open again."""
        d = dict(card["data"])
        who, action = card["done_name"], d["action"]
        if verb == "deny":
            return f"{who} said no: {NOTHING[action]} Acknowledge it in one line."
        if action == "cancel":
            return await self._do_cancel(card, d)
        lim, tz, now = self.limits.get(), self._team_tz(), self._now()
        names = d.get("names") or {}
        old = (parse(d["old_start"]), parse(d["old_end"])) if action == "move" else None
        addresses = [d["asker_address"]] + [p["address"] for p in d["people"]]
        try:
            fresh = _without(await booking.schedules(self.knowledge.graph, d["asker_id"], addresses, chosen.start,
                                                     chosen.end), old)
        except GraphError as e:
            self._again(card, d, f"I couldn't read the calendars again ({e}): nothing was done. Try again.")
            return None
        when = mt.short_when(chosen.start, tz)
        if verb == "other":
            problems = sl.problems_at(chosen.start, d["duration"], fresh, now, lim)
            if old is not None and (chosen.start, chosen.end) == old:
                problems = ["that's the time it already has"]
            if problems:
                self._again(card, d, _in_words(f"{when} doesn't work: {'; '.join(problems)}. Pick another time.",
                                               names))
                return None
        else:
            busy = sl.now_busy(chosen, fresh, lim.meetings.tentative_is_busy)
            too_soon = chosen.start < utc(now) + timedelta(minutes=lim.meetings.min_notice_min)
            if busy or too_soon:
                notice = (f"That time was just taken: {_names(busy, names)} {'is' if len(busy) == 1 else 'are'} "
                          "now busy." if busy else f"{when} is too soon now.")
                try:
                    found, _ = await self._find(d["asker_id"], addresses, d["duration"], d.get("range"),
                                                d.get("part") or "any", now, old)
                    times = {"slots": [_slot_dict(s) for s in found.slots], "found": found.kind}
                    notes, warnings = self._found_notes(found, d.get("range"), names)
                    times.update(notes=notes, warnings=warnings)
                    notice += " Here are new times." if found.slots else " I found no new times: use Other time."
                except tools.ToolError as e:
                    times, notice = {"slots": []}, notice + f" {e}"
                self._again(card, d, notice, times)
                return None
        if action == "book":
            return await self._do_book(card, d, chosen)
        return await self._do_move(card, d, chosen)

    def _failed(self, card: dict, d: dict, why: str) -> str:
        cs.set_data(self.conn, card["id"], {**d, "failed": why})
        return f"{card['done_name']} said yes, but {NOTHING[d['action']].lower()} {why} Say so in one line."

    async def _do_book(self, card: dict, d: dict, s: sl.Slot) -> str:
        key = f"max-{card['id']}-{s.start:%Y%m%dT%H%M}"
        ms.start(self.conn, key, run_id=card["run_id"], card_id=card["id"], asker=d["asker_id"], kind="book",
                 start_at=iso(s.start), end_at=iso(s.end))
        body = booking.new_meeting(title=d["title"], agenda=d.get("agenda") or [], people=d["people"], start=s.start,
                                   end=s.end, key=key, asker_name=d["asker_name"])
        try:
            ev = await booking.create(self.knowledge.graph, d["asker_id"], body)
        except GraphError as e:
            ms.finish(self.conn, key, "failed", note=str(e))
            return self._failed(card, d, f"Outlook didn't accept it ({e}).")
        ms.finish(self.conn, key, "done", event_id=ev.get("id", ""))
        cs.set_data(self.conn, card["id"], {**d, "done": {"start": iso(s.start), "end": iso(s.end),
                                                          "event_id": ev.get("id", ""),
                                                          "join_url": booking.join_url(ev)}})
        when = mt.when_text(s.start, s.end, self._team_tz())
        return (f"Booked (approved by {card['done_name']}): \"{d['title']}\", {when}, with "
                f"{_names([p['name'] for p in d['people']], {})}. The invites went out from {d['asker_name']}'s "
                f"calendar with a Teams link (the card shows it). Tell {d['asker_name']} in one line.")

    async def _fresh(self, card: dict, d: dict) -> dict | str:
        """The meeting again right before changing it: unchanged, or why not (a str)."""
        try:
            ev = await booking.event(self.knowledge.graph, d["asker_id"], d["event_id"])
        except GraphError as e:
            return "it isn't in the calendar any more." if e.status == 404 else f"I couldn't read it again ({e})."
        if ev.get("isCancelled"):
            return "it was already cancelled."
        if not booking.is_organizer(ev, d["asker_address"]):
            return f"{d['asker_name']} isn't its organizer any more."
        s, e = booking.start_end(ev)
        if (iso(s), iso(e)) != (d["old_start"], d["old_end"]):
            return "its time changed meanwhile."
        return ev

    async def _do_move(self, card: dict, d: dict, s: sl.Slot) -> str:
        ev = await self._fresh(card, d)
        if isinstance(ev, str):
            return self._failed(card, d, ev)
        key = f"max-move-{card['id']}-{s.start:%Y%m%dT%H%M}"
        ms.start(self.conn, key, run_id=card["run_id"], card_id=card["id"], asker=d["asker_id"], kind="move",
                 event_id=d["event_id"], start_at=iso(s.start), end_at=iso(s.end))
        try:
            ev = await booking.move(self.knowledge.graph, d["asker_id"], d["event_id"], s.start, s.end)
        except GraphError as e:
            ms.finish(self.conn, key, "failed", note=str(e))
            return self._failed(card, d, f"Outlook didn't accept it ({e}).")
        ms.finish(self.conn, key, "done", event_id=d["event_id"])
        cs.set_data(self.conn, card["id"], {**d, "done": {"start": iso(s.start), "end": iso(s.end),
                                                          "event_id": d["event_id"],
                                                          "join_url": booking.join_url(ev)}})
        tz = self._team_tz()
        return (f"Moved (approved by {card['done_name']}): \"{d['title']}\" from "
                f"{mt.when_text(parse(d['old_start']), parse(d['old_end']), tz)} to {mt.when_text(s.start, s.end, tz)}."
                f" Everyone got the update; the Teams link stays. Tell {d['asker_name']} in one line.")

    async def _do_cancel(self, card: dict, d: dict) -> str:
        ev = await self._fresh(card, d)
        if isinstance(ev, str):
            return self._failed(card, d, ev)
        key = f"max-cancel-{card['id']}"
        ms.start(self.conn, key, run_id=card["run_id"], card_id=card["id"], asker=d["asker_id"], kind="cancel",
                 event_id=d["event_id"], start_at=d["old_start"], end_at=d["old_end"])
        try:
            await booking.cancel(self.knowledge.graph, d["asker_id"], d["event_id"], d["reason"])
        except GraphError as e:
            ms.finish(self.conn, key, "failed", note=str(e))
            return self._failed(card, d, f"Outlook didn't accept it ({e}).")
        ms.finish(self.conn, key, "done", event_id=d["event_id"])
        cs.set_data(self.conn, card["id"], {**d, "done": {"event_id": d["event_id"]}})
        when = mt.when_text(parse(d["old_start"]), parse(d["old_end"]), self._team_tz())
        return (f"Cancelled (approved by {card['done_name']}): \"{d['title']}\", {when}. Everyone invited got the "
                f"reason: {d['reason']}. Tell {d['asker_name']} in one line.")

    def _meeting_resume(self, card: dict, result: str, out) -> None:
        """The run goes on with the result as the tool's answer (and as evidence: the times Max may repeat)."""
        from max.agent.intake import Incoming
        from max.agent.service import with_result
        run_id = card["run_id"]
        saved = rs.paused(self.conn, run_id) if run_id else None
        if not saved:
            return
        saved = {**saved, "evidence": list(saved.get("evidence") or []) + [result]}
        resume = with_result(saved, saved.get("waiting_call") or card["data"].get("call_id", ""), result)
        inc = Incoming(**rs.incoming(self.conn, run_id))
        self._start(self._locked(inc.conversation_id, self._run(run_id, inc, out, saved.get("test", False),
                                                                resume=resume, card=None)), run_id)

    def meeting_restart_text(self, card: dict) -> tuple[str, bool]:
        """After a restart, for a run whose meeting card was clicked just before: (what to tell, done?)."""
        d, action = card["data"], card["data"]["action"]
        if card["done_verb"] == "deny":
            return NOTHING[action], True
        if d.get("done"):
            return (f"✅ Done: {d['title']} ({VERB[action]}). I was restarted just after, so this is my short answer.",
                    True)
        if d.get("failed"):
            return f"{NOTHING[action]} {d['failed']}", True
        if any(a["state"] == "doing" for a in ms.of_card(self.conn, card["id"])):
            return ("I was restarted while I was doing this in Outlook: please check the calendar before asking "
                    "again.", False)
        return f"I was restarted before I could do this. {NOTHING[action]} Please ask again.", False
