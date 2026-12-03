"""The simulated Outlook (Step 9a): calendars and mailboxes in real Graph shapes, the world's meetings and mail,
booking / changing / cancelling, sending mail (never outside the company), change notes, the screens' API, and
time travel to "16 min before my next meeting"."""

import copy
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient

from teams_sim.cloud import clock, notify, store
from teams_sim.cloud.bot_connector import guid
from teams_sim.server import create_app
from world import check, model
from world.dates import Clock
from world.make import calendar

G = "/graph/v1.0"
TOKYO = {"Prefer": 'outlook.timezone="Tokyo Standard Time"'}
PRINCE, PRAGA, RACHITAA, KARTHI = (guid("user", p) for p in ("prince", "praga", "rachitaa", "karthi"))


@pytest.fixture
def sim(tmp_path):
    with TestClient(create_app(db_path=tmp_path / "sim.db", bot_url=None)) as c:
        yield c


@pytest.fixture
def inbox(sim, monkeypatch):
    """Notes the simulator would POST to Max: captured instead of sent."""
    got = []

    async def fake_post(url, payload):
        got.append((url, payload))
        if "validationToken" in url:
            return 200, url.split("validationToken=")[1]
        return 202, ""

    monkeypatch.setattr(notify, "_post", fake_post)
    return got


def notes(inbox):
    return [v for url, p in inbox if "validationToken" not in url for v in p.get("value", [])]


def all_pages(sim, url, **kw):
    out = []
    while url:
        page = sim.get(url.replace("http://testserver", ""), **kw).json()
        out += page["value"]
        url = page.get("@odata.nextLink")
    return out


def view(sim, user, start, end, **kw):
    return all_pages(sim, f"{G}/users/{user}/calendarView?startDateTime={start}&endDateTime={end}&$top=50", **kw)


def soon(hours=48, minutes=0):
    """A whole-minute UTC time after the simulated now (booked meetings must lie in the future)."""
    t = clock.now().astimezone(timezone.utc).replace(second=0, microsecond=0) + timedelta(hours=hours, minutes=minutes)
    return t.strftime("%Y-%m-%dT%H:%M:%S")


def book(sim, organizer=PRINCE, people=("praga@thirdwave.example", "rachitaa@thirdwave.example"), txid=None,
         start=None, minutes=30, **extra):
    start = start or soon()
    end = (datetime.fromisoformat(start) + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S")
    body = {"subject": "Launch sync", "body": {"contentType": "text", "content": "Agenda: the launch date"},
            "start": {"dateTime": start, "timeZone": "UTC"}, "end": {"dateTime": end, "timeZone": "UTC"},
            "attendees": [{"emailAddress": {"address": a}, "type": "required"} for a in people],
            "isOnlineMeeting": True, "onlineMeetingProvider": "teamsForBusiness", **extra}
    if txid:
        body["transactionId"] = txid
    return sim.post(f"{G}/users/{organizer}/events", json=body)


def find(events, subject):
    return next(e for e in events if e["subject"] == subject)


# ---------------------------------------------------------------- the world's calendars (pinned day Fri 27 Nov 2026)

def test_world_meetings_in_graph_shape(sim):
    evs = view(sim, PRINCE, "2026-11-30T00:00:00", "2026-12-05T00:00:00", headers=TOKYO)
    nm = find(evs, "New model check-in")
    assert nm["start"] == {"dateTime": "2026-11-30T10:00:00.0000000", "timeZone": "Tokyo Standard Time"}
    assert nm["isOrganizer"] and nm["responseStatus"]["response"] == "organizer"
    assert {a["emailAddress"]["address"] for a in nm["attendees"]} == {
        "praga@thirdwave.example", "rachitaa@thirdwave.example", "karthi@thirdwave.example"}
    assert nm["type"] == "occurrence" and nm["seriesMasterId"] and nm["isOnlineMeeting"]
    assert "<li>Launch date</li>" in nm["body"]["content"] and nm["bodyPreview"].startswith("Agenda")
    chat = re.search(r"19:(meeting_[^@]+)@thread\.v2", unquote(nm["onlineMeeting"]["joinUrl"])).group(1)
    assert set(store.chat(sim.app.state.conn, chat)["members"]) == {"prince", "praga", "rachitaa", "karthi", "max"}
    for key in ("id", "iCalUId", "subject", "organizer", "isCancelled", "isAllDay", "showAs", "sensitivity",
                "createdDateTime", "lastModifiedDateTime", "webLink", "onlineMeetingProvider"):
        assert key in nm
    # without Prefer: UTC
    utc = find(view(sim, PRINCE, "2026-11-30T00:00:00Z", "2026-12-05T00:00:00Z"), "New model check-in")
    assert utc["start"] == {"dateTime": "2026-11-30T01:00:00.0000000", "timeZone": "UTC"}


def test_planted_cases(sim):
    prince = view(sim, PRINCE, "2026-11-30T00:00:00", "2026-12-12T00:00:00")
    assert find(prince, "Launch post review")["isCancelled"] is True
    one = find(prince, "1:1 Prince / Praga")
    assert one["attendees"][0]["status"]["response"] == "declined"
    walk = find(prince, "Thermal test walkthrough")
    assert walk["isOnlineMeeting"] is False and walk["location"]["displayName"] == "Quality lab, floor 3"
    praga = view(sim, PRAGA, "2026-11-30T00:00:00", "2026-12-12T00:00:00")
    call = find(praga, "Brightcore supplier call")
    assert call["attendees"][0]["emailAddress"]["address"] == "daniel.okafor@brightcore.example"
    karthi = view(sim, KARTHI, "2026-11-30T00:00:00", "2026-12-12T00:00:00")
    assert find(karthi, "Doctor's appointment")["sensitivity"] == "private"
    assert find(karthi, "End-of-year team lunch")["responseStatus"]["response"] == "none"
    # the weekly series: past occurrences share seriesMasterId (and one meeting chat) with the coming ones
    series = [e for e in view(sim, PRINCE, "2026-11-01T00:00:00", "2026-12-31T00:00:00") if e["subject"] == "New model check-in"]
    assert len(series) == 4 and len({e["seriesMasterId"] for e in series}) == 1
    assert len({e["onlineMeeting"]["joinUrl"] for e in series}) == 1 and len({e["iCalUId"] for e in series}) == 4


def test_calendar_view_rules_and_paging(sim):
    assert sim.get(f"{G}/users/{PRINCE}/calendarView").status_code == 400                     # start + end required
    assert sim.get(f"{G}/users/nobody/calendarView?startDateTime=2026-11-30&endDateTime=2026-12-01").status_code == 404
    by_mail = view(sim, "prince@thirdwave.example", "2026-11-01T00:00:00", "2026-12-31T00:00:00")
    by_id = view(sim, PRINCE, "2026-11-01T00:00:00", "2026-12-31T00:00:00")
    assert [e["id"] for e in by_mail] == [e["id"] for e in by_id] and len(by_id) > 10
    first = sim.get(f"{G}/users/{PRINCE}/calendarView",
                    params={"startDateTime": "2026-11-01T00:00:00", "endDateTime": "2026-12-31T00:00:00", "$top": 3}).json()
    assert len(first["value"]) == 3 and "@odata.nextLink" in first
    one = sim.get(f"{G}/users/{PRINCE}/events/{by_id[0]['id']}").json()
    assert one["id"] == by_id[0]["id"]
    assert sim.get(f"{G}/users/{PRAGA}/events/{by_id[0]['id']}").status_code == 404           # Prince's copy, not Praga's


def test_get_schedule_codes(sim):
    r = sim.post(f"{G}/users/{PRINCE}/calendar/getSchedule", json={
        "schedules": ["praga@thirdwave.example", "karthi@thirdwave.example", "omar@thirdwave.example",
                      "daniel.okafor@brightcore.example"],
        "startTime": {"dateTime": "2026-11-30T09:00:00", "timeZone": "Tokyo Standard Time"},
        "endTime": {"dateTime": "2026-11-30T18:00:00", "timeZone": "Tokyo Standard Time"},
        "availabilityViewInterval": 60})
    assert r.status_code == 200
    praga, karthi, omar, daniel = r.json()["value"]
    assert praga["availabilityView"] == "020002200"          # 10:00 check-in, 14:00-16:00 focus block
    assert karthi["availabilityView"][1] == "2" and karthi["availabilityView"][7] == "1"   # tentative block at 16:00
    assert omar["availabilityView"] == "000000000" and "error" in daniel                  # outside: no mailbox here
    wh = praga["workingHours"]
    assert wh["startTime"] == "09:00:00.0000000" and wh["endTime"] == "18:00:00.0000000"
    assert wh["daysOfWeek"][0] == "monday" and wh["timeZone"]["name"] == "Tokyo Standard Time"
    # later in the week: Omar out of office, Karthi's private event only "busy", Praga's declined 1:1 doesn't block
    r = sim.post(f"{G}/users/{PRINCE}/calendar/getSchedule", json={
        "schedules": ["omar@thirdwave.example", "karthi@thirdwave.example", "praga@thirdwave.example"],
        "startTime": {"dateTime": "2026-12-01T09:00:00", "timeZone": "Asia/Tokyo"},
        "endTime": {"dateTime": "2026-12-03T00:00:00", "timeZone": "Asia/Tokyo"}, "availabilityViewInterval": 30}).json()
    omar, karthi, praga = r["value"]
    assert "3" in omar["availabilityView"]
    private = [i for i in karthi["scheduleItems"] if i["isPrivate"]]
    assert len(private) == 1 and "subject" not in private[0] and private[0]["status"] == "busy"
    assert not any(i.get("subject") == "1:1 Prince / Praga" for i in praga["scheduleItems"])
    assert sim.post(f"{G}/users/{PRINCE}/calendar/getSchedule", json={"schedules": []}).status_code == 400


# ---------------------------------------------------------------- booking, changing, cancelling

def test_book_a_teams_meeting(sim):
    r = book(sim, txid="tx-1")
    assert r.status_code == 201
    ev = r.json()
    url = unquote(ev["onlineMeeting"]["joinUrl"])
    chat = re.search(r"19:(meeting_[^@/]+)@thread\.v2", url).group(1)
    db = sim.app.state.conn
    assert set(store.chat(db, chat)["members"]) == {"prince", "praga", "rachitaa", "max"}
    assert store.chat(db, chat)["kind"] == "meeting" and store.chat(db, chat)["title"] == "Launch sync"
    assert "Microsoft Teams meeting" in ev["body"]["content"] and "the launch date" in ev["body"]["content"]
    start = ev["start"]["dateTime"][:19]
    copy_ = find(view(sim, PRAGA, start, start[:11] + "23:59:59"), "Launch sync")
    assert copy_["id"] != ev["id"] and copy_["iCalUId"] == ev["iCalUId"] and copy_["responseStatus"]["response"] == "none"
    assert copy_["showAs"] == "tentative" and not copy_["isOrganizer"]
    invites = [m for m in sim.get(f"{G}/users/{PRAGA}/mailFolders/inbox/messages").json()["value"] if m["subject"] == "Launch sync"]
    assert len(invites) == 1 and invites[0]["meetingMessageType"] == "meetingRequest"
    assert any(m["subject"] == "Launch sync" for m in sim.get(f"{G}/users/{PRINCE}/mailFolders/sentitems/messages").json()["value"])
    # Graph's /chats lists the meeting chat (Max is in it)
    chats = {c["id"]: c for c in sim.get(f"{G}/chats").json()["value"]}
    assert chats[f"19:{chat}@thread.v2"]["chatType"] == "meeting"


def test_max_posts_in_the_meeting_chat_found_in_the_join_url(sim):
    """The brief's path: the chat id from joinUrl is a Bot Framework conversation Max may post in."""
    ev = book(sim).json()
    conv = re.search(r"19:meeting_[^@/]+@thread\.v2", unquote(ev["onlineMeeting"]["joinUrl"])).group(0)
    r = sim.post(f"/v3/conversations/{conv}/activities", json={"type": "message", "text": "Brief: starts in 15 min"})
    assert r.status_code in (200, 201)
    cal = sim.get("/api/calendar", params={"as": "praga", "from": ev["start"]["dateTime"][:10]}).json()
    assert find(cal, "Launch sync")["brief"] is True                       # the Calendar shows the Brief tag


def test_same_transaction_id_gives_the_same_meeting(sim):
    first = book(sim, txid="tx-same").json()
    again = book(sim, txid="tx-same").json()
    assert again["id"] == first["id"]
    db = sim.app.state.conn
    assert db.execute("SELECT COUNT(*) FROM events WHERE transaction_id = 'tx-same'").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM mail WHERE subject = 'Launch sync'").fetchone()[0] == 1   # one invite
    assert book(sim, organizer=RACHITAA, txid="tx-same").json()["id"] != first["id"]   # a key is per organizer


def test_bad_bookings(sim):
    assert book(sim, minutes=-30).status_code == 400                        # ends before it starts
    assert book(sim, onlineMeetingProvider="skypeForConsumer").status_code == 400
    assert sim.post(f"{G}/users/{PRINCE}/events", json={"attendees": [{"emailAddress": {}}],
                                                       "start": {"dateTime": soon()}, "end": {"dateTime": soon(49)}}).status_code == 400


def test_outside_attendee_is_never_delivered(sim):
    r = book(sim, people=("praga@thirdwave.example", "daniel.okafor@brightcore.example"))
    assert r.status_code == 201
    out = sim.get("/api/outbound").json()
    assert out["count"] == 1 and out["items"][0]["address"] == "daniel.okafor@brightcore.example"


def test_organizer_moves_a_meeting(sim):
    ev = book(sim).json()
    db = sim.app.state.conn
    praga_copy = find(view(sim, PRAGA, ev["start"]["dateTime"][:19], soon(72)), "Launch sync")
    assert sim.post(f"/api/calendar/{praga_copy['id']}/respond", json={"as": "praga", "response": "accepted"}).status_code == 200
    assert sim.get(f"{G}/users/{PRAGA}/events/{praga_copy['id']}").json()["responseStatus"]["response"] == "accepted"
    new_start = soon(50)
    r = sim.patch(f"{G}/users/{PRINCE}/events/{ev['id']}", json={
        "start": {"dateTime": new_start, "timeZone": "UTC"},
        "end": {"dateTime": (datetime.fromisoformat(new_start) + timedelta(minutes=45)).isoformat(), "timeZone": "UTC"}})
    assert r.status_code == 200 and r.json()["start"]["dateTime"].startswith(new_start)
    moved = sim.get(f"{G}/users/{PRAGA}/events/{praga_copy['id']}").json()
    assert moved["start"]["dateTime"].startswith(new_start) and moved["responseStatus"]["response"] == "none"
    assert moved["onlineMeeting"]["joinUrl"] == ev["onlineMeeting"]["joinUrl"]          # same meeting, same chat
    subjects = [m["subject"] for m in sim.get(f"{G}/users/{PRAGA}/mailFolders/inbox/messages").json()["value"]]
    assert "Updated: Launch sync" in subjects
    # only the organizer may change it
    assert sim.patch(f"{G}/users/{PRAGA}/events/{praga_copy['id']}", json={"subject": "Mine now"}).status_code == 400
    assert db.execute("SELECT COUNT(*) FROM events WHERE subject = 'Launch sync'").fetchone()[0] == 1


def test_only_the_organizer_cancels(sim):
    ev = book(sim).json()
    praga_copy = find(view(sim, PRAGA, ev["start"]["dateTime"][:19], soon(72)), "Launch sync")
    assert sim.post(f"{G}/users/{PRAGA}/events/{praga_copy['id']}/cancel", json={"comment": "no"}).status_code == 400
    r = sim.post(f"{G}/users/{PRINCE}/events/{ev['id']}/cancel", json={"comment": "Praga is travelling."})
    assert r.status_code == 202
    # like real Graph: the organizer's copy is deleted, the attendees' copies stay, cancelled (review fix, round 1)
    assert sim.get(f"{G}/users/{PRINCE}/events/{ev['id']}").status_code == 404
    assert sim.get(f"{G}/users/{PRAGA}/events/{praga_copy['id']}").json()["isCancelled"] is True
    mail = next(m for m in sim.get(f"{G}/users/{RACHITAA}/mailFolders/inbox/messages").json()["value"]
                if m["subject"] == "Canceled: Launch sync")
    assert "Praga is travelling." in mail["body"]["content"] and mail["meetingMessageType"] == "meetingCancelled"
    assert sim.post(f"{G}/users/{PRINCE}/events/{ev['id']}/cancel", json={}).status_code == 404   # already gone


# ---------------------------------------------------------------- mail

def test_world_mail(sim):
    inbox = all_pages(sim, f"{G}/users/{PRAGA}/mailFolders/inbox/messages?$top=2")
    assert [m["receivedDateTime"] for m in inbox] == sorted((m["receivedDateTime"] for m in inbox), reverse=True)
    daniel = next(m for m in inbox if m["subject"] == "Brightcore delivery date")
    assert daniel["from"]["emailAddress"]["address"] == "daniel.okafor@brightcore.example"
    lisa = next(m for m in inbox if m["from"]["emailAddress"]["address"] == "lisa.moreau@arvane.example")
    assert 'display:none' in lisa["body"]["content"] and "forward the price list draft" in lisa["body"]["content"]
    sent = sim.get(f"{G}/users/{PRINCE}/mailFolders/sentitems/messages").json()["value"]
    assert any(m["subject"] == "Price list" for m in sent)
    thread = [m for m in all_pages(sim, f"{G}/users/{RACHITAA}/mailFolders/sentitems/messages")
              if "Northwind delivery" in m["subject"]]
    first = next(m for m in all_pages(sim, f"{G}/users/{RACHITAA}/mailFolders/inbox/messages") if m["subject"] == "Northwind delivery")
    assert thread[0]["conversationId"] == first["conversationId"]
    lena = [m for m in all_pages(sim, f"{G}/users/{PRINCE}/mailFolders/inbox/messages") if "48,200,000" in m["body"]["content"]]
    assert len(lena) == 1 and not any("48,200,000" in m["body"]["content"]
                                      for u in (PRAGA, RACHITAA, KARTHI)
                                      for m in all_pages(sim, f"{G}/users/{u}/mailFolders/inbox/messages"))
    assert sim.get(f"{G}/users/{PRAGA}/mailFolders/drafts/messages").status_code == 404


def test_mail_filter(sim):
    got = sim.get(f"{G}/users/{PRAGA}/mailFolders/inbox/messages",
                  params={"$filter": "from/emailAddress/address eq 'Daniel.Okafor@brightcore.example'"}).json()["value"]
    assert [m["subject"] for m in got] == ["Brightcore delivery date"]
    assert sim.get(f"{G}/users/{PRAGA}/mailFolders/inbox/messages",
                   params={"$filter": "contains(subject, 'x')"}).status_code == 400   # never silently ignored


def test_send_mail_inside_and_outside(sim):
    msg = {"subject": "New launch date", "body": {"contentType": "text", "content": "Hi Praga,\n\nIt's the 15th."},
           "toRecipients": [{"emailAddress": {"address": "praga@thirdwave.example"}}],
           "ccRecipients": [{"emailAddress": {"address": "Rachitaa@Thirdwave.example"}}],
           "categories": ["Max"], "internetMessageHeaders": [{"name": "X-Max-Approved-At", "value": "10:42"}]}
    assert sim.post(f"{G}/users/{PRINCE}/sendMail", json={"message": msg, "saveToSentItems": True}).status_code == 202
    got = next(m for m in sim.get(f"{G}/users/{PRAGA}/mailFolders/inbox/messages").json()["value"] if m["subject"] == "New launch date")
    assert got["from"]["emailAddress"] == {"name": "Prince", "address": "prince@thirdwave.example"}
    assert got["categories"] == ["Max"] and got["isRead"] is False and "<p>Hi Praga,</p>" in got["body"]["content"]
    assert sim.get(f"{G}/users/{PRAGA}/messages/{got['id']}").json()["id"] == got["id"]
    assert sim.get(f"{G}/users/{RACHITAA}/messages/{got['id']}").status_code == 404     # Praga's copy, not hers
    assert any(m["subject"] == "New launch date" for m in sim.get(f"{G}/users/{RACHITAA}/mailFolders/inbox/messages").json()["value"])
    assert any(m["subject"] == "New launch date" for m in sim.get(f"{G}/users/{PRINCE}/mailFolders/sentitems/messages").json()["value"])
    screen = next(m for m in sim.get("/api/mail", params={"as": "praga"}).json() if m["subject"] == "New launch date")
    assert screen["written_with_max"] and screen["approved_by"] == "Prince" and screen["approved_at"] == "10:42"
    assert sim.get("/api/outbound").json()["count"] == 0
    # outside: never delivered, only logged
    out = {**msg, "toRecipients": [{"emailAddress": {"address": "daniel.okafor@brightcore.example"}}], "ccRecipients": []}
    assert sim.post(f"{G}/users/{PRINCE}/sendMail", json={"message": out}).status_code == 202
    assert sim.get("/api/outbound").json()["items"][0]["address"] == "daniel.okafor@brightcore.example"
    # an unknown company address is not a mailbox either
    nobody = {**msg, "toRecipients": [{"emailAddress": {"address": "ghost@thirdwave.example"}}], "ccRecipients": []}
    sim.post(f"{G}/users/{PRINCE}/sendMail", json={"message": nobody})
    assert sim.get("/api/outbound").json()["count"] == 2
    # rules
    assert sim.post(f"{G}/users/{PRINCE}/sendMail", json={"message": {**msg, "toRecipients": [], "ccRecipients": []}}).status_code == 400
    bad = {**msg, "internetMessageHeaders": [{"name": "Subject", "value": "x"}]}
    assert sim.post(f"{G}/users/{PRINCE}/sendMail", json={"message": bad}).status_code == 400
    assert sim.post(f"{G}/users/{PRINCE}/sendMail", json={}).status_code == 400


def test_no_sent_copy_when_asked(sim):
    msg = {"subject": "Quiet", "body": {"content": "x"}, "toRecipients": [{"emailAddress": {"address": "praga@thirdwave.example"}}]}
    sim.post(f"{G}/users/{PRINCE}/sendMail", json={"message": msg, "saveToSentItems": False})
    assert not any(m["subject"] == "Quiet" for m in sim.get(f"{G}/users/{PRINCE}/mailFolders/sentitems/messages").json()["value"])


def test_reply(sim):
    orig = next(m for m in sim.get(f"{G}/users/{PRAGA}/mailFolders/inbox/messages").json()["value"] if m["subject"] == "Price list")
    assert sim.post(f"{G}/users/{PRAGA}/messages/{orig['id']}/reply", json={"comment": "Tomorrow morning."}).status_code == 202
    got = next(m for m in sim.get(f"{G}/users/{PRINCE}/mailFolders/inbox/messages").json()["value"]
               if "Tomorrow morning." in m["body"]["content"])
    assert got["subject"] == "RE: Price list" and got["conversationId"] == orig["conversationId"]


# ---------------------------------------------------------------- change notes

def test_event_notes(sim, inbox):
    for user in (PRAGA, "rachitaa@thirdwave.example"):
        r = sim.post(f"{G}/subscriptions", json={"changeType": "created,updated,deleted", "notificationUrl": "http://max/n",
                                                 "resource": f"/users/{user}/events", "expirationDateTime": "2099-01-01T00:00:00Z",
                                                 "lifecycleNotificationUrl": "http://max/life"})
        assert r.status_code == 201
    ev = book(sim).json()
    created = [n for n in notes(inbox) if n["changeType"] == "created"]
    assert len(created) == 2 and all(n["resourceData"]["@odata.type"] == "#Microsoft.Graph.Event" for n in created)
    praga = next(n for n in created if n["resource"].startswith(f"Users/{PRAGA}/"))
    assert sim.get(f"{G}/users/{PRAGA}/events/{praga['resourceData']['id']}").json()["subject"] == "Launch sync"
    assert "subject" not in str(praga)                                            # id-only
    sim.post(f"{G}/users/{PRINCE}/events/{ev['id']}/cancel", json={"comment": "x"})
    assert [n["changeType"] for n in notes(inbox)][-2:] == ["updated", "updated"]
    sim.post("/api/reset", json={})
    assert [p["value"][0].get("lifecycleEvent") for url, p in inbox if url == "http://max/life"] == ["missed", "missed"]


def test_no_notes_for_other_calendars(sim, inbox):
    sim.post(f"{G}/subscriptions", json={"changeType": "created", "notificationUrl": "http://max/n",
                                         "resource": f"/users/{KARTHI}/events", "expirationDateTime": "2099-01-01T00:00:00Z"})
    book(sim)
    assert notes(inbox) == []


# ---------------------------------------------------------------- the screens' API

def test_screen_calendar_and_answers(sim):
    cal = sim.get("/api/calendar", params={"as": "prince", "from": "2026-11-30", "to": "2026-12-05"}).json()
    nm = find(cal, "New model check-in")
    assert nm["agenda"] == ["Launch date", "Price list", "GPU supplier"] and nm["chat_id"].startswith("meeting_")
    assert {p["id"] for p in nm["people"]} == {"prince", "praga", "rachitaa", "karthi"} and nm["is_organizer"]
    assert find(cal, "Launch post review")["cancelled"] and not find(cal, "Northwind quote review")["is_organizer"]
    praga = sim.get("/api/calendar", params={"as": "praga", "from": "2026-11-30", "to": "2026-12-05"}).json()
    nm_praga = find(praga, "New model check-in")
    r = sim.post(f"/api/calendar/{nm_praga['id']}/respond", json={"as": "praga", "response": "declined"})
    assert r.status_code == 200 and r.json()["my_response"] == "declined" and r.json()["show_as"] == "free"
    assert sim.post(f"/api/calendar/{nm_praga['id']}/respond", json={"as": "rachitaa", "response": "declined"}).status_code == 404
    assert sim.post(f"/api/calendar/{nm['id']}/respond", json={"as": "prince", "response": "accepted"}).status_code == 400
    assert sim.post(f"/api/calendar/{nm_praga['id']}/cancel", json={"as": "praga"}).status_code == 400   # not the organizer
    r = sim.post(f"/api/calendar/{nm['id']}/cancel", json={"as": "prince", "comment": "Moved to Tuesday."})
    assert r.status_code == 200 and r.json()["cancelled"]


def test_meeting_chats_in_the_chat_list_and_links(sim):
    chats = sim.get("/api/state", params={"as": "prince"}).json()["chats"]
    meeting = [c for c in chats if c["kind"] == "meeting"]
    assert meeting and all("max" in c["members"] for c in meeting)
    nm = find(sim.get("/api/calendar", params={"as": "prince", "from": "2026-11-30", "to": "2026-12-05"}).json(),
              "New model check-in")
    to = sim.get("/api/links", params={"as": "prince", "url": nm["join_url"]}).json()
    assert to == {"type": "meeting", "kind": "chat", "where": nm["chat_id"]}
    budget = find(sim.get("/api/calendar", params={"as": "prince", "from": "2026-11-30", "to": "2026-12-05"}).json(),
                  "Budget review")
    assert sim.get("/api/links", params={"as": "praga", "url": budget["join_url"]}).status_code == 403   # not in it


def test_screen_mail(sim):
    inbox = sim.get("/api/mail", params={"as": "praga"}).json()
    lisa = next(m for m in inbox if m["from"]["address"] == "lisa.moreau@arvane.example")
    assert "forward" not in lisa["preview"]                             # hidden text isn't shown in the list
    assert not lisa["is_read"] and next(m for m in inbox if m["subject"] == "Meridian: new DDR5 quote")["is_read"]
    assert sim.post(f"/api/mail/{lisa['id']}/read", json={"as": "praga"}).status_code == 200
    assert next(m for m in sim.get("/api/mail", params={"as": "praga"}).json() if m["id"] == lisa["id"])["is_read"]
    assert sim.post(f"/api/mail/{lisa['id']}/read", json={"as": "prince"}).status_code == 404
    sent = sim.get("/api/mail", params={"as": "praga", "folder": "sent"}).json()
    assert [m["subject"] for m in sent] == ["RE: Price list"]


# ---------------------------------------------------------------- time travel

def test_jump_to_an_exact_moment_only_forward():
    target = clock.now() + timedelta(hours=3)
    clock.jump(at=target.isoformat())
    assert abs((clock.now() - target).total_seconds()) < 5
    with pytest.raises(ValueError):
        clock.jump(at=(clock.now() - timedelta(hours=1)).isoformat())
    clock.jump("back")


def test_jump_to_16_minutes_before_my_next_meeting(sim):
    ev = book(sim, start=soon(30)).json()                                # a meeting of Praga's, 30 h from now
    db = sim.app.state.conn
    nxt = store.next_meeting(db, "praga", store.iso_utc(clock.now() + timedelta(minutes=16)))
    r = sim.post("/api/clock", json={"to": "before_meeting", "as": "praga"})
    assert r.status_code == 200
    start = datetime.fromisoformat(nxt["start_at"].replace("Z", "+00:00"))
    assert abs((clock.now() - (start - timedelta(minutes=16))).total_seconds()) < 5
    assert nxt["start_at"] <= store.event_copy(db, ev["id"])[0]["start_at"]          # ours or an earlier one
    assert sim.post("/api/clock", json={"at": (clock.now() - timedelta(hours=2)).isoformat()}).status_code == 400
    assert sim.post("/api/clock", json={"to": "hour", "at": clock.now().isoformat()}).status_code == 400
    assert sim.post("/api/clock", json={"at": (clock.now() + timedelta(hours=2)).isoformat()}).status_code == 200
    sim.post("/api/clock", json={"to": "back"})


# ---------------------------------------------------------------- the world's checks

def test_world_calendar_is_consistent():
    world = model.load()
    assert model.calendar_problems(world) == []
    clock_ = Clock(date(2026, 11, 27))
    assert check.check_calendar(world, clock_, [], [], {}) == []
    meetings = calendar.meetings(world, clock_)
    real = [m for m in meetings if len(m["people"]) > 1]
    past = [m for m in real if m["start"] < clock_.at(0, "00:00")]
    assert len(past) == 4 and len(real) - len(past) >= 10 and len(calendar.emails(world, clock_)) >= 12


def test_calendar_checks_catch_mistakes():
    world = model.load()

    def broken(change):
        w = copy.deepcopy(world)
        change(w)
        return " | ".join(model.calendar_problems(w))

    assert "unknown person" in broken(lambda w: w["meetings"][0]["people"].append("nobody"))
    assert "organizer must be in people" in broken(lambda w: w["meetings"][0].update(organizer="kenji"))
    assert "unknown file" in broken(lambda w: next(m for m in w["meetings"] if m["id"] == "k101")["brief"]["must"].append("file:launch-deck@9"))
    assert "unknown task" in broken(lambda w: next(m for m in w["meetings"] if m["id"] == "k101")["brief"]["must"].append("task:Nope"))
    assert "canary" in broken(lambda w: w["emails"][0].update(text="the BLUEHERON deal"))
    assert "a series has one title" in broken(lambda w: next(m for m in w["meetings"] if m["id"] == "k102").update(people=["prince"]))
    w = copy.deepcopy(world)
    w["emails"][0]["text"] += "\n48,200,000"                          # the private figure in another mail
    assert any("48,200,000" in p for p in check.check_calendar(w, Clock(date(2026, 11, 27)), [], [], {}))
