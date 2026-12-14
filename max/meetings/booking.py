"""
Max's Microsoft Graph calls for meetings (Step 9d). Always `/users/{asker}/...`: the asker is the organizer, the
invites go out from their calendar (decision 1). Times go to Graph in UTC and come back in UTC (no Prefer header).

  sched = await schedules(graph, asker, [addresses], start, end)     free/busy (getSchedule), as slots.Schedule
  evs   = await calendar(graph, asker, start, end)                    the asker's own meetings (calendarView)
  ev    = await event(graph, asker, event_id)                         one of them, fresh
  ev    = await create(graph, asker, body)                            book (transactionId = the done-once key)
  ev    = await find_booked(graph, asker, start, end, key, title)     no clear answer: was it booked? (or None)
  ev    = await move(graph, asker, event_id, start, end)              PATCH start/end only (the Teams link stays)
  await cancel(graph, asker, event_id, reason)                        organizer only; the reason goes to everyone
  body  = new_meeting(title, agenda, people, start, end, key, asker_name)

Other people's meeting titles never leave this file: schedules() returns times and "busy" only (slots.parse_schedule).
"""

from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from max.graph.client import path
from max.meetings import slots as sl
from max.meetings.times import graph_time

MAX_SPAN_DAYS = 61            # one getSchedule call covers less than 62 days (Graph's limit)
CATEGORY = "Max"              # meetings Max booked carry this category (Outlook and the simulator show it)


def utc_text(t: datetime) -> str:
    """A Graph dateTime in UTC without the zone suffix (the zone goes in timeZone)."""
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def _when(t: datetime) -> dict:
    return {"dateTime": utc_text(t), "timeZone": "UTC"}


def start_end(ev: dict) -> tuple[datetime, datetime]:
    """A Graph event's start and end as aware UTC times."""
    return graph_time(ev["start"]), graph_time(ev["end"])


async def schedules(graph, asker: str, addresses: list[str], start: datetime, end: datetime) -> list[sl.Schedule]:
    """Free/busy of everyone (the asker too) from `start` to `end`. Longer than Graph allows: cut at MAX_SPAN_DAYS."""
    end = min(end, start + timedelta(days=MAX_SPAN_DAYS))
    body = {"schedules": list(addresses), "startTime": _when(start), "endTime": _when(end),
            "availabilityViewInterval": 30}
    return sl.parse_schedule(await graph.post(path("users", asker, "calendar", "getSchedule"), body))


async def calendar(graph, asker: str, start: datetime, end: datetime) -> list[dict]:
    """The asker's own meetings that overlap start..end, every page, earliest first."""
    url = (path("users", asker, "calendarView") + f"?startDateTime={quote(utc_text(start) + 'Z')}"
           f"&endDateTime={quote(utc_text(end) + 'Z')}&$top=50")
    found = [e async for e in graph.all(url)]
    return sorted(found, key=lambda e: start_end(e)[0])


async def event(graph, asker: str, event_id: str) -> dict:
    return await graph.get(path("users", asker, "events", event_id))


async def create(graph, asker: str, body: dict) -> dict:
    return await graph.post(path("users", asker, "events"), body)


async def find_booked(graph, asker: str, start: datetime, end: datetime, key: str, title: str) -> dict | None:
    """After a booking with no clear answer: the meeting Max booked, if it is in the asker's calendar (Max's
    category, not cancelled, and the same transactionId; when Outlook doesn't return transactionId, the same title
    at the same time). None: not found (the asker checks; it is never sent again with a new key)."""
    for ev in await calendar(graph, asker, start, end):
        if CATEGORY not in (ev.get("categories") or []) or ev.get("isCancelled"):
            continue
        tx = ev.get("transactionId")
        if tx == key or (not tx and ev.get("subject") == title and start_end(ev) == (start, end)):
            return ev
    return None


async def move(graph, asker: str, event_id: str, start: datetime, end: datetime) -> dict:
    """Only start and end change: the same meeting, the same Teams link and meeting chat, one update notice."""
    return await graph.patch(path("users", asker, "events", event_id), {"start": _when(start), "end": _when(end)})


async def cancel(graph, asker: str, event_id: str, reason: str) -> None:
    """POST .../cancel answers 202 with no body (so not graph.post, which reads JSON)."""
    await graph._request(path("users", asker, "events", event_id, "cancel"), "POST", {"comment": reason})


def invite_html(agenda: list[str], asker_name: str) -> str:
    """The invite text: the agenda as a numbered list (Outlook and the simulator show it as the agenda), then a small
    line saying Max set it up. Outlook adds the Teams join block itself."""
    parts = []
    if agenda:
        parts.append("<p>Agenda</p><ol>" + "".join(f"<li>{html.escape(a)}</li>" for a in agenda) + "</ol>")
    parts.append(f"<p>Set up with Max for {html.escape(asker_name)}.</p>")
    return "".join(parts)


def new_meeting(*, title: str, agenda: list[str], people: list[dict], start: datetime, end: datetime, key: str,
                asker_name: str) -> dict:
    """The POST /users/{asker}/events body: a Teams meeting, everyone required, marked as Max's, done once (key)."""
    return {"subject": title, "body": {"contentType": "HTML", "content": invite_html(agenda, asker_name)},
            "start": _when(start), "end": _when(end),
            "attendees": [{"emailAddress": {"address": p["address"], "name": p["name"]}, "type": "required"}
                          for p in people],
            "isOnlineMeeting": True, "onlineMeetingProvider": "teamsForBusiness", "allowNewTimeProposals": True,
            "transactionId": key, "categories": [CATEGORY]}


def join_url(ev: dict) -> str:
    return ((ev.get("onlineMeeting") or {}).get("joinUrl")) or ""


def is_organizer(ev: dict, asker_address: str) -> bool:
    if "isOrganizer" in ev:
        return bool(ev["isOrganizer"])
    org = ((ev.get("organizer") or {}).get("emailAddress") or {}).get("address") or ""
    return bool(asker_address) and org.lower() == asker_address.lower()


def organizer_name(ev: dict) -> str:
    ea = (ev.get("organizer") or {}).get("emailAddress") or {}
    return ea.get("name") or ea.get("address") or "the organizer"


def attendees(ev: dict) -> list[dict]:
    """Everyone invited (not the organizer): [{name, address, response}]."""
    out = []
    for a in ev.get("attendees") or []:
        ea = a.get("emailAddress") or {}
        if ea.get("address"):
            out.append({"name": ea.get("name") or ea["address"], "address": ea["address"].lower(),
                        "response": ((a.get("status") or {}).get("response") or "none")})
    return out
