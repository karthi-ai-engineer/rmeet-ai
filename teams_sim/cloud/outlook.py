"""
The Outlook part of the fake Microsoft Graph (v1.0): people's calendars and mailboxes, in the shapes real Graph
returns, only what Max calls (docs/research/step-9-brief-and-sim.md §2.2). Users are addressed by their AAD id or
their mail address ({person}@thirdwave.example), like Graph accepts the userPrincipalName.

  GET   /users/{id}/calendarView?startDateTime=&endDateTime=     meetings overlapping the range (paged: $top, $skiptoken)
  GET   /users/{id}/events/{event}                               one meeting (this person's copy)
  POST  /users/{id}/calendar/getSchedule                         free/busy: scheduleItems, availabilityView, workingHours
                                                                 (at most 20 schedules, a window under 62 days: else 400)
  POST  /users/{id}/events                                       book: copies for every attendee, invitations,
                                                                 a Teams meeting chat; same transactionId = same meeting
  PATCH /users/{id}/events/{event}                               the organizer changes it ("Updated:" mail); a new body
                                                                 is kept exactly as sent
  POST  /users/{id}/events/{event}/cancel  {comment}             organizer only (400 otherwise) -> 202; the organizer's
                                                                 copy is deleted (404, change note "deleted"), the
                                                                 attendees' copies stay with isCancelled ("updated")
  GET   /users/{id}/mailFolders/{inbox|sentitems}/messages       newest first ($top, $skiptoken, a few $filter forms)
  GET   /users/{id}/messages/{message}
  POST  /users/{id}/sendMail  {message, saveToSentItems}         -> 202
  POST  /users/{id}/messages/{message}/reply  {comment}          -> 202

Every attendee has their own copy of a meeting (own id, same iCalUId). Times: UTC unless the request says
`Prefer: outlook.timezone="Tokyo Standard Time"` (or an IANA name). A Teams meeting's joinUrl holds its meeting
chat id, URL-encoded: unquote(joinUrl) contains "19:meeting_…@thread.v2" (the chat Max posts the brief in).
Mail to an address that isn't a company person is never delivered: it lands in the simulator-only outbound log
(GET /api/outbound). Max's own address (max@…) is inside the company: never in that log, never a "Guest", no inbox.
Mail and meetings Max wrote carry the category "Max" (the screens mark them).
Not simulated (not needed in Step 9): recurrence rules (each occurrence is its own event with seriesMasterId),
accept/decline through Graph (people answer in the simulator's Calendar), attachments, drafts, rooms, mail change
notes, findMeetingTimes (delegated only in real Graph).
"""

from __future__ import annotations

import base64
import html
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from teams_sim.cloud import clock, mail_view, store
from teams_sim.cloud.bot_connector import TENANT_ID, guid

MAX_TOP = 50
MAX_SCHEDULES, MAX_SCHEDULE_DAYS = 20, 62      # getSchedule: Graph's own limits (more people / a longer window: 400)
# Windows time zone names Outlook uses <-> IANA names
WINDOWS_ZONES = {"Tokyo Standard Time": "Asia/Tokyo", "UTC": "UTC", "W. Europe Standard Time": "Europe/Berlin",
                 "GMT Standard Time": "Europe/London", "India Standard Time": "Asia/Kolkata",
                 "Pacific Standard Time": "America/Los_Angeles", "Eastern Standard Time": "America/New_York"}
SHOW_AS_CODE = {"free": "0", "tentative": "1", "busy": "2", "oof": "3", "workingElsewhere": "4"}
CODE_RANK = {"3": 4, "2": 3, "1": 2, "4": 1, "0": 0}   # which wins when two meetings share a slot
DAY_NAMES = {"Mon": "monday", "Tue": "tuesday", "Wed": "wednesday", "Thu": "thursday", "Fri": "friday",
             "Sat": "saturday", "Sun": "sunday"}
TEAMS_LINE = "_" * 80


# ---------------------------------------------------------------- ids, links, times

def meeting_chat_id(key: str) -> str:
    """A Teams meeting chat's id (the part between "19:" and "@thread.v2"): meeting_ + base64 of a GUID, like Teams."""
    return "meeting_" + base64.b64encode(str(guid("meetingchat", key)).encode()).decode().rstrip("=")


def join_url(chat_id: str, organizer: str) -> str:
    """The Teams join link, as Graph's onlineMeeting.joinUrl: the meeting chat id inside, URL-encoded."""
    context = quote(json.dumps({"Tid": TENANT_ID, "Oid": guid("user", organizer)}, separators=(",", ":")), safe="")
    return f"https://teams.microsoft.com/l/meetup-join/{quote(f'19:{chat_id}@thread.v2', safe='')}/0?context={context}"


def teams_block(url: str) -> str:
    """The join block Outlook adds to a Teams meeting's invite."""
    return (f"<div>{TEAMS_LINE}</div><div><b>Microsoft Teams meeting</b><br>Join on your computer, mobile app or "
            f'room device<br><a href="{html.escape(url)}">Click here to join the meeting</a></div>'
            f"<div>{TEAMS_LINE}</div>")


def zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(WINDOWS_ZONES.get(name or "UTC", name or "UTC"))
    except Exception:
        raise HTTPException(400, f"unknown time zone {name!r}")


def windows_name(tz: ZoneInfo) -> str:
    return next((w for w, iana in WINDOWS_ZONES.items() if iana == tz.key), tz.key)


def parse_time(value: str, tz_name: str | None = None) -> datetime:
    """Graph's dateTime ("2026-11-30T10:00:00.0000000", maybe with Z or an offset) in tz_name -> aware UTC."""
    try:
        v = re.sub(r"(\.\d{6})\d+", r"\1", str(value).strip()).replace("Z", "+00:00")
        dt = datetime.fromisoformat(v)
    except ValueError:
        raise HTTPException(400, f"bad date and time {value!r}")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=zone(tz_name))
    return dt.astimezone(timezone.utc)


def graph_time(iso: str, tz: ZoneInfo, tz_name: str) -> dict:
    t = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(tz)
    return {"dateTime": t.strftime("%Y-%m-%dT%H:%M:%S.0000000"), "timeZone": tz_name}


def prefer_zone(request: Request) -> tuple[ZoneInfo, str]:
    """The zone the caller wants times in (Prefer: outlook.timezone="..."), else UTC."""
    m = re.search(r'outlook\.timezone="([^"]+)"', request.headers.get("prefer", ""))
    name = m.group(1) if m else "UTC"
    return zone(name), name


def html_text(body: str) -> str:
    """An HTML body as plain text (everything, hidden parts too: like the text Exchange keeps)."""
    t = re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", body or "", flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def text_html(text: str) -> str:
    return "".join("<p>" + html.escape(p).replace("\n", "<br>") + "</p>" for p in str(text).split("\n\n") if p.strip())


def _address(r: dict) -> dict:
    """Graph recipient/attendee {emailAddress: {address, name}} -> {address, name}; 400 without an address."""
    ea = (r or {}).get("emailAddress") or {}
    if not isinstance(ea.get("address"), str) or "@" not in ea["address"]:
        raise HTTPException(400, "every recipient needs emailAddress.address")
    return {"address": ea["address"].strip(), "name": ea.get("name") or ea["address"].strip()}


def ea(name: str, address: str) -> dict:
    return {"emailAddress": {"name": name, "address": address}}


# ---------------------------------------------------------------- the service

class Outlook:
    """Calendars and mailboxes. The Graph routes (router()) and the simulator's screens (server.py) both use the
    actions here, so a change always tells the same people: change notes to Max, live updates to open screens."""

    def __init__(self, conn, live=None, notifier=None):
        self.conn, self.live, self.notifier = conn, live, notifier

    # ---------------------------------------------------------------- who
    def user(self, uid: str) -> str:
        """An AAD user id or mail address -> the company person (404 if there's no such mailbox)."""
        if "@" in uid:
            pid = store.person_by_address(self.conn, uid)
        else:
            pid = next((p["id"] for p in store.everyone(self.conn) if guid("user", p["id"]) == uid), None)
        if pid is None:
            raise HTTPException(404, f"user {uid} not found")
        return pid

    # ---------------------------------------------------------------- telling people
    async def announce_event(self, ev: dict, change: str, renamed: bool = False) -> None:
        """A meeting changed: an id-only note for each person's copy (Max; a deleted copy: "deleted"), a live update
        to their screens. The chat list only changes when a meeting chat appears (created) or is renamed."""
        people = [p for p in ev["people"] if p["person"]]
        if self.notifier is not None:
            for p in people:
                await self.notifier.event_changed(p["person"], p["copy_id"], "deleted" if p["deleted"] else change)
        if self.live is not None:
            await self.live.send_to([p["person"] for p in people], {"type": "calendar"})
            if ev["chat_id"] and (change == "created" or renamed):
                await self.live.send_to([p["person"] for p in people], {"type": "chats"})

    async def announce_mail(self, mids: list[str]) -> None:
        if self.live is not None:
            owners = sorted({o for mid in mids for o in store.mail_owners(self.conn, mid)})
            await self.live.send_to(owners, {"type": "mail"})
            await self.live.send_all({"type": "outbound"})

    # ---------------------------------------------------------------- meetings: actions
    def create_event(self, organizer: str, body: dict) -> tuple[dict, bool, list[str]]:
        """Book a meeting as `organizer` -> (meeting, new?, mail ids). Same transactionId again = the same meeting."""
        txid = body.get("transactionId")
        if txid:
            old = store.event_by_transaction(self.conn, organizer, str(txid))
            if old:
                return store.event(self.conn, old), False, []
        start = parse_time((body.get("start") or {}).get("dateTime"), (body.get("start") or {}).get("timeZone"))
        end = parse_time((body.get("end") or {}).get("dateTime"), (body.get("end") or {}).get("timeZone"))
        if end <= start:
            raise HTTPException(400, "end must be after start")
        online = bool(body.get("isOnlineMeeting"))
        provider = body.get("onlineMeetingProvider", "teamsForBusiness")
        if online and provider != "teamsForBusiness":
            raise HTTPException(400, f"online meeting provider {provider!r} is not available (teamsForBusiness only)")
        attendees = []
        for a in body.get("attendees") or []:
            kind = a.get("type", "required")
            if kind not in ("required", "optional"):
                raise HTTPException(400, f"attendee type must be required or optional, not {kind!r}")
            attendees.append({**_address(a), "kind": kind, "response": "none"})
        subject = str(body.get("subject") or "")
        b = body.get("body") or {}
        content = str(b.get("content") or "")
        content = content if (b.get("contentType") or "text").lower() == "html" else text_html(content)
        sensitivity = body.get("sensitivity", "normal")
        show_as = body.get("showAs", "busy")
        if show_as not in SHOW_AS_CODE or sensitivity not in ("normal", "personal", "private", "confidential"):
            raise HTTPException(400, "bad showAs or sensitivity")
        eid = "ev-" + uuid.uuid4().hex
        chat = url = None
        with store.transaction(self.conn):
            if online:
                chat, inside = meeting_chat_id(eid), [store.person_by_address(self.conn, a["address"]) for a in attendees]
                url = join_url(chat, organizer)
                members = list(dict.fromkeys([organizer, *[p for p in inside if p], "max"]))
                store.add_chat(self.conn, chat, "meeting", subject or "Meeting", members)
                content += teams_block(url)
            store.add_event(self.conn, eid=eid, subject=subject, body=content, start=store.iso_utc(start),
                            end=store.iso_utc(end), organizer=organizer, attendees=attendees, online=online,
                            chat_id=chat, join_url=url, location=str((body.get("location") or {}).get("displayName") or ""),
                            show_as=show_as, sensitivity=sensitivity, transaction_id=str(txid) if txid else None,
                            categories=[str(c) for c in body.get("categories") or []])
            mids = [self._invite(store.event(self.conn, eid), "meetingRequest", subject)] if attendees else []
        return store.event(self.conn, eid), True, mids

    def _invite(self, ev: dict, kind: str, subject: str, extra: str = "") -> str:
        """The invitation (or update / cancellation) mail from the organizer to everyone invited."""
        org = next(p for p in ev["people"] if p["kind"] == "organizer")
        to = [{"address": p["address"], "name": p["name"]} for p in ev["people"] if p["kind"] != "organizer"]
        return store.add_mail(self.conn, sender=org["address"], sender_name=org["name"], subject=subject,
                              body=extra + ev["body"], to=to, meeting_type=kind, event_id=ev["id"],
                              categories=ev["categories"])

    def own_copy(self, pid: str, copy_id: str, include_deleted: bool = False) -> dict:
        """This person's copy of a meeting (404 if it isn't theirs, or was deleted: Graph never shows a deleted
        copy; the simulator's own screens pass include_deleted)."""
        try:
            ev, owner = store.event_copy(self.conn, copy_id, include_deleted)
        except store.NotFound:
            owner = None
        if owner != pid:
            raise HTTPException(404, f"event {copy_id} not found")
        return ev

    def change_event(self, pid: str, copy_id: str, body: dict) -> tuple[dict, list[str]]:
        ev = self.own_copy(pid, copy_id)
        if ev["organizer"] != pid:
            raise HTTPException(400, "only the organizer can change this meeting")
        if ev["cancelled"]:
            raise HTTPException(400, "this meeting was cancelled")
        changes = {}
        if "subject" in body:
            changes["subject"] = str(body["subject"] or "")
        if "body" in body:
            b = body["body"] or {}
            content = str(b.get("content") or "")
            changes["body"] = content if (b.get("contentType") or "text").lower() == "html" else text_html(content)
        for key, col in (("start", "start_at"), ("end", "end_at")):
            if key in body:
                changes[col] = store.iso_utc(parse_time((body[key] or {}).get("dateTime"), (body[key] or {}).get("timeZone")))
        if "location" in body:
            changes["location"] = str((body["location"] or {}).get("displayName") or "")
        unknown = set(body) - {"subject", "body", "start", "end", "location"}
        if unknown:
            raise HTTPException(400, f"the simulator can't change {sorted(unknown)}")
        if changes.get("end_at", ev["end_at"]) <= changes.get("start_at", ev["start_at"]):
            raise HTTPException(400, "end must be after start")
        with store.transaction(self.conn):
            ev = store.change_event(self.conn, ev["id"], **changes)
            if "subject" in changes and ev["chat_id"]:
                self.conn.execute("UPDATE chats SET title = ? WHERE id = ?", (ev["subject"] or "Meeting", ev["chat_id"]))
            others = [p for p in ev["people"] if p["kind"] != "organizer"]
            mids = [self._invite(ev, "meetingRequest", f"Updated: {ev['subject']}")] if others else []
        return ev, mids

    def cancel_event(self, pid: str, copy_id: str, comment: str, include_deleted: bool = False) -> tuple[dict, list[str]]:
        """Only the organizer can cancel (400 otherwise, like Graph). Like Outlook, the organizer's copy is then
        deleted (Graph: 404) and every attendee's copy stays with isCancelled; everyone invited gets "Canceled: …"
        with the comment."""
        ev = self.own_copy(pid, copy_id, include_deleted)
        if ev["organizer"] != pid:
            raise HTTPException(400, "only the organizer can cancel a meeting")
        if ev["cancelled"]:
            raise HTTPException(400, "this meeting is already cancelled")
        with store.transaction(self.conn):
            ev = store.cancel_event(self.conn, ev["id"])
            others = [p for p in ev["people"] if p["kind"] != "organizer"]
            mids = [self._invite(ev, "meetingCancelled", f"Canceled: {ev['subject']}",
                                 text_html(comment) if comment else "")] if others else []
        return ev, mids

    def respond(self, pid: str, copy_id: str, answer: str, include_deleted: bool = False) -> dict:
        ev = self.own_copy(pid, copy_id, include_deleted)
        if ev["cancelled"]:
            raise HTTPException(400, "this meeting was cancelled")
        try:
            return store.respond(self.conn, ev["id"], pid, answer)
        except (store.NotAllowed, store.NotFound) as e:
            raise HTTPException(400, str(e))

    # ---------------------------------------------------------------- meetings: shapes
    @staticmethod
    def my_show_as(ev: dict, pid: str) -> str:
        """How the meeting shows in this person's calendar: unanswered = tentative, declined or cancelled = free."""
        me = next((p for p in ev["people"] if p["person"] == pid), None)
        if ev["cancelled"] or (me and me["response"] == "declined"):
            return "free"
        if me and me["response"] in ("none", "tentativelyAccepted"):
            return "tentative"
        return ev["show_as"]

    def event_json(self, ev: dict, pid: str, tz: ZoneInfo, tz_name: str) -> dict:
        me = next(p for p in ev["people"] if p["person"] == pid)
        org = next(p for p in ev["people"] if p["kind"] == "organizer")
        mine = me["kind"] == "organizer"
        return {
            "@odata.etag": f'W/"{ev["modified_at"]}"', "id": me["copy_id"], "iCalUId": ev["ical_uid"],
            "createdDateTime": ev["created_at"], "lastModifiedDateTime": ev["modified_at"],
            "subject": ev["subject"], "bodyPreview": html_text(ev["body"])[:255],
            "body": {"contentType": "html", "content": ev["body"]},
            "start": graph_time(ev["start_at"], tz, tz_name), "end": graph_time(ev["end_at"], tz, tz_name),
            "organizer": ea(org["name"], org["address"]), "isOrganizer": mine,
            "attendees": [{"type": p["kind"], "status": {"response": p["response"], "time": p["response_at"] or "0001-01-01T00:00:00Z"},
                           **ea(p["name"], p["address"])} for p in ev["people"] if p["kind"] != "organizer"],
            "responseStatus": {"response": me["response"], "time": me["response_at"] or "0001-01-01T00:00:00Z"},
            "isOnlineMeeting": bool(ev["online"]), "onlineMeetingProvider": "teamsForBusiness" if ev["online"] else "unknown",
            "onlineMeeting": {"joinUrl": ev["join_url"]} if ev["online"] else None,
            "isCancelled": bool(ev["cancelled"]), "isAllDay": bool(ev["all_day"]),
            "showAs": self.my_show_as(ev, pid), "sensitivity": ev["sensitivity"],
            "type": "occurrence" if ev["series"] else "singleInstance",
            "seriesMasterId": store.outlook_id("series", ev["series"], pid) if ev["series"] else None,
            "location": {"displayName": ev["location"]}, "categories": ev["categories"],
            "webLink": f"https://outlook.office365.com/owa/?itemid={quote(me['copy_id'], safe='')}&exvsurl=1&path=/calendar/item",
            "transactionId": ev["transaction_id"] if mine else None,
        }

    def schedule(self, address: str, start: datetime, end: datetime, interval: int, tz: ZoneInfo, tz_name: str) -> dict:
        """One person's free/busy for getSchedule: their meetings (not declined, not cancelled) as items, and one
        code per `interval` minutes (0 free, 1 tentative, 2 busy, 3 out of office, 4 working elsewhere)."""
        pid = store.person_by_address(self.conn, address)
        if pid is None:
            return {"scheduleId": address, "availabilityView": "", "scheduleItems": [],
                    "error": {"message": "the mailbox isn't in this company's directory", "responseCode": "ErrorMailboxNotFound"}}
        evs = [e for e in store.events_for(self.conn, pid, store.iso_utc(start), store.iso_utc(end))
               if not e["cancelled"] and next(p for p in e["people"] if p["person"] == pid)["response"] != "declined"]
        items = []
        for e in evs:
            private = e["sensitivity"] == "private"
            item = {"isPrivate": private, "status": self.my_show_as(e, pid), "isMeeting": len(e["people"]) > 1,
                    "isRecurring": bool(e["series"]), "isException": False, "isReminderSet": False,
                    "start": graph_time(e["start_at"], tz, tz_name), "end": graph_time(e["end_at"], tz, tz_name)}
            if not private:
                item |= {"subject": e["subject"], "location": e["location"]}
            items.append(item)
        view, t = [], start
        while t < end:
            slot_end = min(t + timedelta(minutes=interval), end)
            a, b = store.iso_utc(t), store.iso_utc(slot_end)
            codes = [SHOW_AS_CODE[self.my_show_as(e, pid)] for e in evs if e["start_at"] < b and e["end_at"] > a]
            view.append(max(codes, key=CODE_RANK.get, default="0"))
            t = slot_end
        wh = clock.working_hours()
        return {"scheduleId": address, "availabilityView": "".join(view), "scheduleItems": items,
                "workingHours": {"daysOfWeek": [DAY_NAMES[d] for d in wh["days"]],
                                 "startTime": wh["start"].strftime("%H:%M:%S.0000000"),
                                 "endTime": wh["end"].strftime("%H:%M:%S.0000000"),
                                 "timeZone": {"name": windows_name(wh["tz"])}}}

    # ---------------------------------------------------------------- mail: actions and shapes
    def send(self, pid: str, message: dict, save: bool = True, conversation_id: str | None = None,
             subject: str | None = None, body_html: str | None = None) -> str:
        """Send as this person. Company people get it in their Inbox; any other address goes to the outbound log."""
        to = [_address(r) for r in message.get("toRecipients") or []]
        cc = [_address(r) for r in message.get("ccRecipients") or []]
        bcc = [_address(r) for r in message.get("bccRecipients") or []]
        if not (to or cc or bcc):
            raise HTTPException(400, "the message needs at least one recipient")
        headers = message.get("internetMessageHeaders") or []
        for h in headers:
            if not str(h.get("name", "")).lower().startswith("x-"):
                raise HTTPException(400, "internetMessageHeaders must start with x-")
        b = message.get("body") or {}
        content = str(b.get("content") or "")
        content = content if (b.get("contentType") or "text").lower() == "html" else text_html(content)
        me = store.person(self.conn, pid)
        with store.transaction(self.conn):
            return store.add_mail(self.conn, sender=store.address_of(pid), sender_name=me["name"],
                                  subject=subject if subject is not None else str(message.get("subject") or ""),
                                  body=body_html if body_html is not None else content, to=to, cc=cc, bcc=bcc,
                                  categories=[str(c) for c in message.get("categories") or []],
                                  headers=[{"name": str(h["name"]), "value": str(h.get("value", ""))} for h in headers],
                                  save_sent=save, conversation_id=conversation_id)

    def own_mail(self, pid: str, copy_id: str) -> dict:
        try:
            m = store.mail_copy(self.conn, copy_id)
        except store.NotFound:
            m = None
        if m is None or m["owner"] != pid:
            raise HTTPException(404, f"message {copy_id} not found")
        return m

    def message_json(self, m: dict) -> dict:
        rec = lambda rows: [ea(r["name"], r["address"]) for r in rows]  # noqa: E731
        out = {
            "@odata.type": {"meetingRequest": "#microsoft.graph.eventMessageRequest",
                            "meetingCancelled": "#microsoft.graph.eventMessage"}.get(m["meeting_type"], "#microsoft.graph.message"),
            "id": m["copy_id"], "createdDateTime": m["sent_at"], "lastModifiedDateTime": m["sent_at"],
            "receivedDateTime": m["sent_at"], "sentDateTime": m["sent_at"], "subject": m["subject"],
            "bodyPreview": html_text(m["body"])[:255], "body": {"contentType": "html", "content": m["body"]},
            "from": ea(m["sender_name"], m["sender"]), "sender": ea(m["sender_name"], m["sender"]),
            "toRecipients": rec(m["to"]), "ccRecipients": rec(m["cc"]), "bccRecipients": rec(m["bcc"]), "replyTo": [],
            "isRead": m["is_read"], "isDraft": False, "importance": "normal", "hasAttachments": False,
            "conversationId": m["conversation_id"], "internetMessageId": m["internet_id"],
            "parentFolderId": store.outlook_id("folder", m["owner"], m["folder"]), "categories": m["categories"],
            "webLink": f"https://outlook.office365.com/owa/?ItemID={quote(m['copy_id'], safe='')}&exvsurl=1&viewmodel=ReadMessageItem",
        }
        if m["headers"]:
            out["internetMessageHeaders"] = m["headers"]
        if m["meeting_type"]:
            out["meetingMessageType"] = m["meeting_type"]
        return out

    @staticmethod
    def mail_filter(expr: str):
        """The few $filter forms the simulator understands (joined with "and"): from/emailAddress/address eq '…',
        receivedDateTime ge|gt|le|lt <time>, isRead eq true|false. Anything else: 400 (never silently ignored)."""
        tests = []
        for part in re.split(r"\s+and\s+", expr.strip(), flags=re.I):
            if m := re.fullmatch(r"from/emailAddress/address eq '([^']*)'", part.strip(), flags=re.I):
                want = m.group(1).lower()
                tests.append(lambda x, w=want: x["sender"] == w)
            elif m := re.fullmatch(r"receivedDateTime (ge|gt|le|lt) (\S+)", part.strip(), flags=re.I):
                op, at = m.group(1).lower(), store.iso_utc(parse_time(m.group(2).strip("'")))
                tests.append(lambda x, op=op, at=at: {"ge": x["sent_at"] >= at, "gt": x["sent_at"] > at,
                                                       "le": x["sent_at"] <= at, "lt": x["sent_at"] < at}[op])
            elif m := re.fullmatch(r"isRead eq (true|false)", part.strip(), flags=re.I):
                tests.append(lambda x, v=m.group(1).lower() == "true": x["is_read"] == v)
            else:
                raise HTTPException(400, f"$filter {part!r} is not supported by the simulator")
        return lambda x: all(t(x) for t in tests)

    # ---------------------------------------------------------------- the Graph routes
    def router(self) -> APIRouter:
        router = APIRouter(prefix="/graph/v1.0")

        def page(request: Request, items: list[dict], default_top: int = 10) -> dict:
            """Graph paging: $top items per page, @odata.nextLink to the next one."""
            try:
                top = max(1, min(int(request.query_params.get("$top", default_top)), MAX_TOP))
                skip = int(request.query_params.get("$skiptoken", 0))
            except ValueError:
                raise HTTPException(400, "bad $top / $skiptoken")
            out = {"value": items[skip:skip + top]}
            if skip + top < len(items):
                out["@odata.nextLink"] = str(request.url.include_query_params(**{"$top": top, "$skiptoken": skip + top}))
            return out

        async def json_body(request: Request) -> dict:
            try:
                body = await request.json()
            except ValueError:
                raise HTTPException(400, "the body must be JSON")
            if not isinstance(body, dict):
                raise HTTPException(400, "the body must be a JSON object")
            return body

        @router.get("/users/{uid}/calendarView")
        async def calendar_view(uid: str, request: Request):
            pid = self.user(uid)
            q = request.query_params
            if not q.get("startDateTime") or not q.get("endDateTime"):
                raise HTTPException(400, "startDateTime and endDateTime are required")
            start, end = parse_time(q["startDateTime"]), parse_time(q["endDateTime"])
            tz, name = prefer_zone(request)
            evs = store.events_for(self.conn, pid, store.iso_utc(start), store.iso_utc(end))
            return page(request, [self.event_json(e, pid, tz, name) for e in evs])

        @router.get("/users/{uid}/events/{copy_id}")
        async def get_event(uid: str, copy_id: str, request: Request):
            pid = self.user(uid)
            tz, name = prefer_zone(request)
            return self.event_json(self.own_copy(pid, copy_id), pid, tz, name)

        @router.post("/users/{uid}/calendar/getSchedule")
        async def get_schedule(uid: str, request: Request):
            self.user(uid)
            body = await json_body(request)
            if not body.get("schedules") or not body.get("startTime") or not body.get("endTime"):
                raise HTTPException(400, "schedules, startTime and endTime are required")
            interval = int(body.get("availabilityViewInterval") or 30)
            if not 5 <= interval <= 1440:
                raise HTTPException(400, "availabilityViewInterval must be 5 to 1440 minutes")
            tz_name = body["startTime"].get("timeZone") or "UTC"
            start = parse_time(body["startTime"].get("dateTime"), tz_name)
            end = parse_time(body["endTime"].get("dateTime"), body["endTime"].get("timeZone") or tz_name)
            if end <= start:
                raise HTTPException(400, "endTime must be after startTime")
            if not isinstance(body["schedules"], list) or len(body["schedules"]) > MAX_SCHEDULES:
                raise HTTPException(400, f"at most {MAX_SCHEDULES} schedules in one request")
            if end - start >= timedelta(days=MAX_SCHEDULE_DAYS):
                raise HTTPException(400, f"the time window must be shorter than {MAX_SCHEDULE_DAYS} days")
            tz = zone(tz_name)
            return {"value": [self.schedule(str(a), start, end, interval, tz, tz_name) for a in body["schedules"]]}

        @router.post("/users/{uid}/events")
        async def create_event(uid: str, request: Request):
            pid = self.user(uid)
            ev, new, mids = self.create_event(pid, await json_body(request))
            if new:
                await self.announce_event(ev, "created")
                await self.announce_mail(mids)
            tz, name = prefer_zone(request)
            return JSONResponse(self.event_json(ev, pid, tz, name), status_code=201)

        @router.patch("/users/{uid}/events/{copy_id}")
        async def update_event(uid: str, copy_id: str, request: Request):
            pid = self.user(uid)
            body = await json_body(request)
            ev, mids = self.change_event(pid, copy_id, body)
            await self.announce_event(ev, "updated", renamed="subject" in body)
            await self.announce_mail(mids)
            tz, name = prefer_zone(request)
            return self.event_json(ev, pid, tz, name)

        @router.post("/users/{uid}/events/{copy_id}/cancel")
        async def cancel_event(uid: str, copy_id: str, request: Request):
            pid = self.user(uid)
            body = await json_body(request)
            ev, mids = self.cancel_event(pid, copy_id, str(body.get("comment") or ""))
            await self.announce_event(ev, "updated")
            await self.announce_mail(mids)
            return Response(status_code=202)

        @router.get("/users/{uid}/mailFolders/{folder}/messages")
        async def list_mail(uid: str, folder: str, request: Request):
            pid = self.user(uid)
            folder = {"inbox": "inbox", "sentitems": "sentitems"}.get(folder.lower())
            if folder is None:
                raise HTTPException(404, "the simulator has the folders inbox and sentitems")
            mails = store.mailbox(self.conn, pid, folder)
            if request.query_params.get("$filter"):
                keep = self.mail_filter(request.query_params["$filter"])
                mails = [m for m in mails if keep(m)]
            return page(request, [self.message_json(m) for m in mails])

        @router.get("/users/{uid}/messages/{copy_id}")
        async def get_mail(uid: str, copy_id: str):
            return self.message_json(self.own_mail(self.user(uid), copy_id))

        @router.post("/users/{uid}/sendMail")
        async def send_mail(uid: str, request: Request):
            pid = self.user(uid)
            body = await json_body(request)
            if not isinstance(body.get("message"), dict):
                raise HTTPException(400, "message is required")
            mid = self.send(pid, body["message"], save=body.get("saveToSentItems", True) is not False)
            await self.announce_mail([mid])
            return Response(status_code=202)

        @router.post("/users/{uid}/messages/{copy_id}/reply")
        async def reply(uid: str, copy_id: str, request: Request):
            """Reply to the sender of a mail in this person's mailbox: "RE: …", the same conversation, the comment
            above the original."""
            pid = self.user(uid)
            orig = self.own_mail(pid, copy_id)
            body = await json_body(request)
            extra = body.get("message") if isinstance(body.get("message"), dict) else {}
            message = {**extra, "toRecipients": extra.get("toRecipients") or [ea(orig["sender_name"], orig["sender"])]}
            subject = orig["subject"] if orig["subject"].lower().startswith("re:") else f"RE: {orig['subject']}"
            quoted = (f"<hr><p><b>From:</b> {html.escape(orig['sender_name'])}<br><b>Sent:</b> {orig['sent_at']}<br>"
                      f"<b>Subject:</b> {html.escape(orig['subject'])}</p>{orig['body']}")
            mid = self.send(pid, message, conversation_id=orig["conversation_id"], subject=subject,
                            body_html=text_html(str(body.get("comment") or "")) + quoted)
            await self.announce_mail([mid])
            return Response(status_code=202)

        return router

    # ---------------------------------------------------------------- the simulator's screens (server.py)
    def screen_event(self, ev: dict, pid: str) -> dict:
        """A meeting as the Calendar screen shows it to this person."""
        me = next(p for p in ev["people"] if p["person"] == pid)
        body = re.sub(rf"<div>{TEAMS_LINE}</div>.*", "", ev["body"], flags=re.S)  # the Teams join block
        agenda = [html_text(x) for x in re.findall(r"<li>(.*?)</li>", body, flags=re.S)]
        notes = html_text(re.sub(r"<p>Agenda</p>\s*<ol>.*?</ol>", "", body, flags=re.S))
        briefed = bool(ev["chat_id"]) and self.conn.execute(
            "SELECT 1 FROM messages WHERE where_kind = 'chat' AND where_id = ? AND author = 'max' AND deleted = 0 "
            "AND pending = 0 LIMIT 1", (ev["chat_id"],)).fetchone() is not None
        return {"id": me["copy_id"], "subject": ev["subject"], "start": ev["start_at"], "end": ev["end_at"],
                "organizer": ev["organizer"], "is_organizer": me["kind"] == "organizer",
                "people": [{"id": p["person"], "name": p["name"], "address": p["address"], "response": p["response"],
                            "outside": p["person"] is None and not store.bot_by_address(self.conn, p["address"])}
                           for p in ev["people"]],
                "my_response": me["response"], "show_as": self.my_show_as(ev, pid), "online": bool(ev["online"]),
                "join_url": ev["join_url"], "chat_id": ev["chat_id"], "cancelled": bool(ev["cancelled"]),
                "by_max": "Max" in ev["categories"], "location": ev["location"],
                "private": ev["sensitivity"] == "private", "series": ev["series"], "agenda": agenda, "notes": notes,
                "brief": briefed}

    def screen_mail(self, m: dict) -> dict:
        """A mail as the Mail screen shows it. Written with Max = the category "Max" (approved by the sender, the
        only one who may approve a mail in their name); X-Max-Approved-At, if sent, says when."""
        by_max = "Max" in m["categories"]
        approved_at = next((h["value"] for h in m["headers"] if h["name"].lower() == "x-max-approved-at"), None)
        return {"id": m["copy_id"], "subject": m["subject"], "from": {"name": m["sender_name"], "address": m["sender"]},
                "to": m["to"], "cc": m["cc"], "at": m["sent_at"], "body": m["body"],
                "preview": re.sub(r"\s+", " ", mail_view.html_to_text(m["body"]))[:140],   # what a person sees
                "is_read": m["is_read"], "folder": m["folder"], "meeting_type": m["meeting_type"],
                "written_with_max": by_max, "approved_by": m["sender_name"] if by_max else None,
                "approved_at": approved_at}
