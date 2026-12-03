"""
Max reads the team's calendars (Step 9e): one row per meeting in his own `meetings` table (max/store/meetings.py),
kept up to date the way Step 4 keeps messages:

  - Graph change notes on each team member's calendar (/users/{id}/events: created, updated, deleted; ids only),
    each note answered by reading that one event again;
  - a full catch-up with calendarView (the last 30 days and the next [briefs] read_ahead_days, at least the digest's
    coming week + 1) at start, after a "missed" note, nightly, and when Max's clock (time travel) moves past the
    window read last.

Whose copy: every attendee has their own copy of a meeting (own id, own showAs and seriesMasterId). Max keeps ONE
copy per meeting, the ORGANIZER's when the organizer is in one of Max's teams (else the first such attendee's who
still has a copy), so the meeting looks the same on every read. The organizer's copy deleted (real Graph deletes it
when they cancel) or a copy that says isCancelled marks the meeting cancelled: it is never briefed or listed. An
attendee deleting their OWN copy only drops that copy: another attendee's copy is kept instead (none left: gone).

Private events (sensitivity private, personal or confidential: brief_rules.PRIVATE): only the busy time is kept, never
the title, the invite or the people.

  cal = Calendar(knowledge, notify_url="http://127.0.0.1:3978/graph/notify/calendar", clock=jobs.clock)
  await cal.run()                      # catch up, subscribe, then work off notes, renew, nightly (background task)
  cal.take(payload)                    # the notes endpoint (max/app.py)
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, unquote

from max import clock as mclock
from max.clock import Clock, iso, parse
from max.graph.client import GraphError, path
from max.mail.text import html_to_text
from max.meetings.brief_rules import PRIVATE, meeting_chat_id
from max.meetings.times import graph_time
from max.store import knowledge as kn
from max.store import meetings as ms

log = logging.getLogger("max.calendar")

READ_BACK_DAYS = 30      # the catch-up reads this far back (the previous meeting of a series); ahead: read_ahead()
SUB_MINUTES = 24 * 60    # how long a calendar subscription is asked for (Outlook allows just under 3 days)
RENEW_EVERY_S = 6 * 3600
BATCH_PAUSE_S = 0.5
LIFECYCLE = ("missed", "subscriptionRemoved", "reauthorizationRequired")
RESOURCE = re.compile(r"users/([^/]+)/events/([^/?]+)", re.I)
TEAMS_LINE = re.compile(r"^_{20,}\s*$", re.M)
PRIVATE_KEEP = ("id", "iCalUId", "start", "end", "showAs", "sensitivity", "isAllDay", "isCancelled", "type",
                "isOrganizer")


def chat_id_of(event: dict) -> str | None:
    """The meeting chat Max posts the brief in. The one place this is worked out: today from the Teams join link
    (it holds 19:meeting_…@thread.v2). Known real-tenant gap: Microsoft's newer short join links
    (teams.microsoft.com/meet/<digits>?p=…) carry no chat id; the fallback then is Graph onlineMeetings ->
    chatInfo.threadId, added here when a real tenant is used."""
    return meeting_chat_id(((event.get("onlineMeeting") or {}).get("joinUrl")) or "")


def invite_text(body_html: str) -> str:
    """The invite as plain text without Teams' join block (the part from the first long ____ line)."""
    text = html_to_text(body_html or "")
    m = TEAMS_LINE.search(text)
    return (text[:m.start()] if m else text).strip()


def address(who: dict | None) -> str:
    return ((who or {}).get("emailAddress") or {}).get("address", "").strip().lower()


def key_of(event: dict) -> str:
    """One row per meeting: its iCalUId; an occurrence of a series also its start (real Graph gives every
    occurrence the series' iCalUId)."""
    uid = event.get("iCalUId") or event["id"]
    if event.get("type") in ("occurrence", "exception"):
        return f"{uid}/{iso(graph_time(event['start']))}"
    return uid


def row_from_event(event: dict, owner: str, by_address: dict[str, str]) -> dict:
    """A Graph event (one person's copy) -> a `meetings` row. Private events keep only their busy time."""
    e = event
    start, end = iso(graph_time(e["start"])), iso(graph_time(e["end"]))
    private = (e.get("sensitivity") or "normal").lower() in PRIVATE
    org = address(e.get("organizer"))
    row = {"key": key_of(e), "ical_uid": e.get("iCalUId") or e["id"], "owner": owner, "copy_id": e["id"],
           "start_at": start, "end_at": end, "cancelled": bool(e.get("isCancelled")),
           "sensitivity": (e.get("sensitivity") or "normal").lower(), "show_as": e.get("showAs") or "busy",
           "all_day": bool(e.get("isAllDay")), "modified": e.get("lastModifiedDateTime") or "", "organizer": org,
           "deleted": False}
    if private:
        return {**row, "subject": "", "body": "", "people": [], "online": False, "join_url": "", "chat_id": "",
                "series": "", "raw": {k: e[k] for k in PRIVATE_KEEP if k in e}}
    people = [{"address": org, "name": ((e.get("organizer") or {}).get("emailAddress") or {}).get("name", ""),
               "aad": by_address.get(org, ""), "kind": "organizer", "response": "organizer"}]
    for a in e.get("attendees") or []:
        addr = address(a)
        if not addr or addr == org:
            continue
        people.append({"address": addr, "name": (a.get("emailAddress") or {}).get("name", ""),
                       "aad": by_address.get(addr, ""), "kind": (a.get("type") or "required").lower(),
                       "response": ((a.get("status") or {}).get("response") or "none")})
    join = (e.get("onlineMeeting") or {}).get("joinUrl") or ""
    return {**row, "subject": e.get("subject") or "", "body": invite_text((e.get("body") or {}).get("content", "")),
            "people": people, "online": bool(e.get("isOnlineMeeting")), "join_url": join,
            "chat_id": chat_id_of(e) or "", "series": e.get("seriesMasterId") or "",
            "raw": {k: v for k, v in e.items() if k not in ("body", "bodyPreview")}}


def owner_of(event: dict, by_address: dict[str, str], people: set[str]) -> str | None:
    """Whose copy Max keeps: the organizer when they are in one of Max's teams, else the first such attendee."""
    org = by_address.get(address(event.get("organizer")))
    if org and org in people:
        return org
    others = sorted(a for a in (by_address.get(address(x)) for x in event.get("attendees") or []) if a in people)
    return others[0] if others else None


class Calendar:
    def __init__(self, knowledge, notify_url: str | None, clock: Clock | None = None):
        self.k = knowledge
        self.conn, self.graph = knowledge.conn, knowledge.graph
        self.notify_url = notify_url
        self.clock = clock or Clock()
        self.client_state = secrets.token_hex(16)
        self.subs: dict[str, dict] = {}
        self.notes: list[dict] = []
        self.wake = asyncio.Event()
        self.lock = asyncio.Lock()
        self.window: tuple[datetime, datetime] | None = None     # what the last catch-up read
        self.health = {"subscribed": 0, "notes": 0, "catch_ups": 0, "last_catch_up": None, "problem": None}

    # ---------------------------------------------------------------- who
    def people(self) -> set[str]:
        """Everyone in one of Max's teams (the members of the channels he reads): their calendars are read."""
        return {m for p in kn.places(self.conn) if p["kind"] == "channel" for m in p["members"]}

    async def by_address(self) -> dict[str, str]:
        """Mail address -> directory (AAD) id, from the company directory."""
        out = {}
        for u in await self.k.directory():
            for a in (u.get("mail"), u.get("userPrincipalName")):
                if a and u.get("id"):
                    out[a.strip().lower()] = u["id"]
        return out

    def read_ahead(self) -> int:
        """Days the catch-up reads ahead: [briefs] read_ahead_days, at least the digest's coming week + 1 and the
        brief's lead time (all settings)."""
        lim = self.k.limits.get()
        return max(lim.briefs.read_ahead_days, lim.digest.coming_up_days + 1, math.ceil(lim.briefs.lead_min / 1440) + 1)

    def _keep(self, event: dict, user: str, by_address: dict, people: set[str], *, from_note: bool) -> str | None:
        """Store this copy if it is the one Max keeps (or, from a note, the first copy Max hears of: the owner's own
        note follows; or the copy Max already keeps). `people`: who may own it (the catch-up passes only those who
        still have a copy). Returns the meeting key when stored."""
        if event.get("isCancelled") and event.get("iCalUId"):
            ms.set_cancelled(self.conn, event["iCalUId"])
        owner = owner_of(event, by_address, people) or user
        key = key_of(event)
        before = ms.get(self.conn, key)
        if owner != user:
            kept_here = from_note and before is not None and before["owner"] == user and not before["deleted"]
            if not kept_here and (not from_note or before is not None):
                return None
        row = row_from_event(event, user, by_address)
        if before and before["cancelled"]:
            row["cancelled"] = True                       # an attendee's copy already said so
        self.conn.execute("UPDATE meetings SET deleted = 1 WHERE owner = ? AND copy_id = ? AND key != ?",
                          (user, event["id"], key))       # the same copy at a new time (moved): one row only
        ms.upsert(self.conn, row)
        return key

    # ---------------------------------------------------------------- catching up
    async def catch_up(self, why: str) -> int:
        """Read every team member's calendar for the window; meetings the owner's calendar no longer lists are gone.
        Returns how many meetings Max keeps in the window."""
        async with self.lock:
            log.info("calendar catch-up: %s", why)
            now = self.clock.now()
            start, end = now - timedelta(days=READ_BACK_DAYS), now + timedelta(days=self.read_ahead())
            people = self.people()
            by_address = await self.by_address() if people else {}
            kept = 0
            q = f"?startDateTime={quote(iso(start))}&endDateTime={quote(iso(end))}&$top=50"
            calendars: dict[str, list[dict]] = {}
            for user in sorted(people):
                try:
                    calendars[user] = [e async for e in self.graph.all(path("users", user, "calendarView") + q)]
                except GraphError as e:
                    log.warning("calendar of %s not read: %s", user, e)
                    self.health["problem"] = f"a calendar could not be read: {e}"
            holders: dict[str, set[str]] = {}            # meeting -> who still has a copy (only they may own it)
            for user, events in calendars.items():
                for e in events:
                    holders.setdefault(key_of(e), set()).add(user)
            stored: dict[str, set[str]] = {}
            for user, events in calendars.items():
                stored[user] = set()
                for e in events:
                    org = by_address.get(address(e.get("organizer")))
                    if org != user and org in calendars and org not in holders[key_of(e)]:
                        continue                         # the organizer's own copy is gone (they cancelled it)
                    if k := self._keep(e, user, by_address, holders[key_of(e)], from_note=False):
                        stored[user].add(k)
            for user in calendars:                       # after every copy is stored: an owner may have changed
                for gone in ms.keys_of_owner_between(self.conn, user, iso(start), iso(end)) - stored[user]:
                    ms.set_gone(self.conn, gone)
                kept += len(stored[user])
            ms.purge(self.conn, iso(start))
            self.window = (start, end)
            self.health.update(catch_ups=self.health["catch_ups"] + 1, last_catch_up=iso(now))
            try:
                await self.subscribe_new()           # someone joined a team meanwhile: their calendar too
            except Exception as e:
                log.warning("could not subscribe to new calendars: %s", e)
            return kept

    async def ensure_window(self, now: datetime) -> None:
        """Time travel (or a long run) moved past what was read: read again."""
        if self.window is not None and now + timedelta(days=1) > self.window[1]:
            await self.catch_up("the clock moved past the window read")

    # ---------------------------------------------------------------- notes in
    def take(self, payload: dict) -> int:
        """Notes from Graph, checked and queued at once (the HTTP answer must be quick). Returns how many were kept."""
        kept = 0
        for note in payload.get("value", []):
            if note.get("clientState") != self.client_state:
                log.warning("calendar note with a wrong clientState ignored")
                continue
            self.notes.append({"change": note.get("lifecycleEvent") or note.get("changeType") or "?",
                               "resource": note.get("resource", "")})
            kept += 1
        if kept:
            self.health["notes"] += kept
            self.wake.set()
        return kept

    async def work(self) -> dict:
        """Work off the queued notes: a lifecycle note means a full catch-up; else each event read again (the last
        note per event counts). Lost notes (a restart) are covered by the nightly catch-up."""
        notes, self.notes = self.notes, []
        if not notes:
            return {"notes": 0}
        if any(n["change"] in LIFECYCLE for n in notes):
            await self.catch_up("Graph said calendar notes were missed")
            return {"notes": len(notes)}
        latest: dict[str, str] = {}
        for n in notes:
            latest[n["resource"]] = n["change"]
        people = self.people()
        by_address = await self.by_address()
        failed = 0
        async with self.lock:
            for resource, change in latest.items():
                m = RESOURCE.search(resource)
                if not m:
                    log.warning("calendar note for an unknown resource: %s", resource)
                    continue
                user, copy = unquote(m.group(1)), unquote(m.group(2))
                user = by_address.get(user.lower(), user) if "@" in user else user
                try:
                    await self._note(user, copy, change, people, by_address)
                except Exception as e:                    # one bad note never blocks the others
                    failed += 1
                    log.warning("calendar note for %s failed: %s", resource, e)
        return {"notes": len(notes), "failed": failed}

    async def _note(self, user: str, copy: str, change: str, people: set[str], by_address: dict) -> None:
        if change != "deleted":
            try:
                event = await self.graph.get(path("users", user, "events", copy))
            except GraphError as e:
                if e.status != 404:
                    raise
            else:
                self._keep(event, user, by_address, people, from_note=True)
                return
        row = ms.by_copy(self.conn, user, copy)          # deleted (the organizer cancelled it, or it was removed)
        if row is None or row["deleted"]:
            return
        if (row.get("raw") or {}).get("isOrganizer"):    # the organizer's copy: cancelled for everyone
            ms.set_gone(self.conn, row["key"], cancelled=True)
            return
        if not await self._other_copy(row, user, people, by_address):   # an attendee removed only their own copy
            ms.set_gone(self.conn, row["key"])           # nobody in Max's teams has it any more (not cancelled)

    async def _other_copy(self, row: dict, user: str, people: set[str], by_address: dict) -> bool:
        """Keep another attendee's copy of this meeting instead of `user`'s (deleted). True when one was found."""
        others = sorted(p["aad"] for p in row.get("people") or [] if p.get("aad") in people and p["aad"] != user)
        start, end = parse(row["start_at"]), parse(row["end_at"])
        q = f"?startDateTime={quote(iso(start))}&endDateTime={quote(iso(end))}&$top=50"
        for other in others:
            try:
                events = [e async for e in self.graph.all(path("users", other, "calendarView") + q)]
            except GraphError as e:
                log.warning("calendar of %s not read: %s", other, e)
                continue
            for e in events:
                if key_of(e) == row["key"]:
                    new = row_from_event(e, other, by_address)
                    new["cancelled"] = new["cancelled"] or bool(row["cancelled"])
                    ms.upsert(self.conn, new)
                    return True
        return False

    async def worker(self) -> None:
        while True:
            await self.wake.wait()
            await asyncio.sleep(BATCH_PAUSE_S)
            self.wake.clear()
            try:
                await self.work()
            except Exception as e:
                log.exception("working off calendar notes failed")
                self.health["problem"] = f"{type(e).__name__}: {str(e)[:150]}"

    # ---------------------------------------------------------------- subscriptions
    def _resource(self, user: str) -> str:
        return f"/users/{user}/events"

    async def subscribe(self) -> None:
        """One subscription per team member's calendar. Old ones of ours are removed first."""
        if not self.notify_url:
            self.health["problem"] = "no notify URL set: Max reads calendars only on start, at night and on demand"
            return
        try:
            async for s in self.graph.all("/subscriptions"):
                if s.get("notificationUrl") == self.notify_url:
                    await self.graph.delete(path("subscriptions", s["id"]))
        except GraphError as e:
            log.warning("could not list old calendar subscriptions: %s", e)
        self.subs = {}
        for user in sorted(self.people()):
            await self._subscribe(user)
        self.health["subscribed"] = len(self.subs)

    async def _subscribe(self, user: str) -> None:
        expires = _iso(datetime.now(timezone.utc) + timedelta(minutes=SUB_MINUTES))
        sub = await self.graph.post("/subscriptions", {
            "changeType": "created,updated,deleted", "notificationUrl": self.notify_url,
            "resource": self._resource(user), "lifecycleNotificationUrl": self.notify_url,
            "expirationDateTime": expires, "clientState": self.client_state})
        self.subs[sub["id"]] = sub

    async def subscribe_new(self) -> int:
        if not self.notify_url or not self.subs:
            return 0
        have = {s["resource"] for s in self.subs.values()}
        new = [u for u in sorted(self.people()) if self._resource(u) not in have]
        for user in new:
            await self._subscribe(user)
        self.health["subscribed"] = len(self.subs)
        return len(new)

    async def renew_once(self) -> bool:
        expires = _iso(datetime.now(timezone.utc) + timedelta(minutes=SUB_MINUTES))
        for sid in list(self.subs):
            try:
                await self.graph.patch(path("subscriptions", sid), {"expirationDateTime": expires})
            except GraphError:
                await self.subscribe()
                await self.catch_up("a calendar subscription was lost")
                return False
        return True

    # ---------------------------------------------------------------- running
    async def run(self) -> None:
        """For as long as Max runs (started by max/app.py once the knowledge service has read the teams)."""
        while not any(p["kind"] == "channel" for p in kn.places(self.conn)):
            await asyncio.sleep(5)                       # the teams aren't read yet: nobody to read calendars of
        try:
            await self.catch_up("start")
        except Exception as e:
            log.exception("first calendar catch-up failed")
            self.health["problem"] = f"catch-up: {type(e).__name__}: {str(e)[:150]}"
        try:
            await self.subscribe()
        except Exception as e:
            log.exception("could not subscribe to calendar notes")
            self.health["problem"] = f"no calendar notes: {type(e).__name__}: {str(e)[:150]}"
        await asyncio.gather(self.worker(), self._renew_loop(), self._nightly())

    async def _renew_loop(self) -> None:
        while True:
            await asyncio.sleep(RENEW_EVERY_S)
            try:
                await self.renew_once()
            except Exception as e:
                log.exception("renewing calendar subscriptions failed")
                self.health["problem"] = f"renewing: {type(e).__name__}"

    async def _nightly(self) -> None:
        while True:
            at = self.k.limits.get().knowledge.nightly_check_at
            await asyncio.sleep(mclock.seconds_until(at, datetime.now(self.k.tz)))
            try:
                await self.catch_up("nightly")
            except Exception as e:
                log.exception("nightly calendar catch-up failed")
                self.health["problem"] = f"nightly: {type(e).__name__}"


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds").replace("+00:00", "Z")
