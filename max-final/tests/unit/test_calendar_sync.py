"""Max reads the team's calendars (Step 9e), offline against the simulator: the catch-up keeps one row per meeting
(the organizer's copy), private events only as busy time, change notes keep the rows current (new, changed, moved,
cancelled, deleted / 404), "missed" means a catch-up, a wrong secret is refused, time travel reads again."""

import asyncio
import json
import shutil
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from limits import LimitsStore
from max.config import load_teams_settings
from max.graph.client import GraphError
from max.knowledge.service import Knowledge
from max.meetings import calendar as calmod
from max.meetings.calendar import Calendar, chat_id_of, invite_text
from max.store import meetings as ms
from teams_sim.cloud import notify
from teams_sim.cloud.bot_connector import guid
from teams_sim.server import create_app
from tests.unit.test_sync import _quick_readers, synced  # noqa: F401  (the read-once world, shared)

ID = lambda p: guid("user", p)  # noqa: E731
NOTES = "http://max/graph/notify/calendar"


class Fixed:
    def __init__(self, at: datetime):
        self.at = at

    def now(self) -> datetime:
        return self.at


@pytest.fixture
def cal(tmp_path, monkeypatch, synced):  # noqa: F811
    """Simulator + Max's knowledge (already read) + the calendar reader; the simulator's notes go straight to Max."""
    _quick_readers(monkeypatch)
    shutil.copy(synced / "sim.db", tmp_path / "sim.db")
    shutil.copytree(synced / "max", tmp_path / "max")
    sim = create_app(db_path=tmp_path / "sim.db", bot_url=None)
    k = Knowledge(load_teams_settings(_env_file=None, teams_mode="sim"), tmp_path / "max", LimitsStore(),
                  transport=httpx.ASGITransport(app=sim), notify_url="http://max/graph/notify")
    k.graph.base = "http://sim/graph/v1.0"
    c = Calendar(k, NOTES, clock=Fixed(datetime(2026, 11, 27, 0, 0, tzinfo=timezone.utc)))
    delivered = []

    async def to_max(url, payload):
        if "validationToken=" in url:
            return 200, url.split("validationToken=")[1]
        delivered.append((url, payload))
        if url == NOTES:
            return (202 if c.take(payload) else 400), ""
        return 202, ""
    monkeypatch.setattr(notify, "_post", to_max)
    monkeypatch.setattr(calmod, "BATCH_PAUSE_S", 0)
    loop = asyncio.new_event_loop()
    yield {"sim": sim, "k": k, "cal": c, "loop": loop, "delivered": delivered}
    loop.close()


def run(s, coro):
    return s["loop"].run_until_complete(coro)


def graph(s, method, url, body=None):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=s["sim"]), base_url="http://sim") as c:
            r = await c.request(method, "/graph/v1.0" + url, json=body)
            r.raise_for_status()
            return r.json() if r.content else None
    return run(s, go())


def rows(s):
    return [ms.get(s["k"].conn, r[0]) for r in s["k"].conn.execute("SELECT key FROM meetings")]


def by_subject(s, subject):
    return [m for m in rows(s) if m["subject"] == subject]


def book(s, subject="Otter sync", start="2026-11-30T10:00:00", who=("karthi",), body="Agenda\n- Otter pricing"):
    end = (datetime.fromisoformat(start) + timedelta(minutes=30)).isoformat()
    return graph(s, "POST", "/users/prince@thirdwave.example/events", {
        "subject": subject, "body": {"contentType": "text", "content": body},
        "start": {"dateTime": start, "timeZone": "Tokyo Standard Time"},
        "end": {"dateTime": end, "timeZone": "Tokyo Standard Time"}, "isOnlineMeeting": True,
        "attendees": [{"emailAddress": {"address": f"{p}@thirdwave.example", "name": p.capitalize()},
                       "type": "required"} for p in who]})


# ---------------------------------------------------------------- small pieces

def test_chat_id_and_invite_text():
    url = "https://teams.microsoft.com/l/meetup-join/19%3ameeting_abc%40thread.v2/0?context=%7b%7d"
    assert chat_id_of({"onlineMeeting": {"joinUrl": url}}) == "19:meeting_abc@thread.v2"
    assert chat_id_of({"onlineMeeting": {"joinUrl": "https://teams.microsoft.com/meet/1234567?p=x"}}) is None
    assert chat_id_of({"onlineMeeting": None}) is None
    html = "<p>Agenda</p><ul><li>Launch plan</li></ul><div>" + "_" * 40 + "</div><div>Microsoft Teams meeting</div>"
    text = invite_text(html)
    assert "Launch plan" in text and "Microsoft Teams" not in text and "____" not in text


# ---------------------------------------------------------------- the catch-up

def test_catch_up_keeps_one_row_per_meeting_from_the_organizer(cal):
    n = run(cal, cal["cal"].catch_up("test"))
    all_rows = rows(cal)
    assert n > 10 and len(all_rows) == len({m["ical_uid"] for m in all_rows})     # one row per meeting
    weekly = by_subject(cal, "Pricing weekly")
    assert weekly and all(m["owner"] == m["people"][0]["aad"] for m in weekly)   # the organizer's copy
    m = weekly[0]
    assert m["chat_id"].startswith("19:meeting_") and m["online"] and m["series"]
    assert m["raw"]["isOrganizer"] is True and "body" not in m["raw"]
    assert "Microsoft Teams meeting" not in m["body"]
    assert all(p["aad"] for p in m["people"])                                     # team members: their ids known


def test_private_events_are_only_busy_time(cal):
    run(cal, cal["cal"].catch_up("test"))
    private = [m for m in rows(cal) if m["sensitivity"] in ("private", "personal")]
    assert private, "the world has private events"
    for m in private:
        assert m["subject"] == "" and m["body"] == "" and m["people"] == [] and m["join_url"] == ""
        assert "subject" not in m["raw"] and "attendees" not in m["raw"]
    dump = json.dumps([dict(r) for r in cal["k"].conn.execute("SELECT * FROM meetings")])
    assert "Doctor" not in dump


def test_meetings_gone_from_the_calendar_are_marked_gone_at_the_next_catch_up(cal):
    run(cal, cal["cal"].catch_up("test"))
    m = by_subject(cal, "Pricing weekly")[0]
    cal["k"].conn.execute("UPDATE meetings SET copy_id = 'old', key = 'stale-key' WHERE key = ?", (m["key"],))
    run(cal, cal["cal"].catch_up("again"))
    assert ms.get(cal["k"].conn, "stale-key")["deleted"] == 1
    assert ms.get(cal["k"].conn, m["key"])["deleted"] == 0                        # read again from the calendar


def test_time_travel_past_the_window_reads_again(cal):
    run(cal, cal["cal"].catch_up("test"))
    c = cal["cal"]
    run(cal, c.ensure_window(c.clock.now() + timedelta(days=5)))
    assert c.health["catch_ups"] == 1
    run(cal, c.ensure_window(c.clock.now() + timedelta(days=13, hours=1)))
    assert c.health["catch_ups"] == 2


# ---------------------------------------------------------------- change notes

def test_subscribes_per_team_member_without_touching_the_knowledge_subscriptions(cal):
    run(cal, cal["k"].sync.subscribe())
    run(cal, cal["cal"].catch_up("start"))
    run(cal, cal["cal"].subscribe())
    people = cal["cal"].people()
    assert ID("prince") in people and cal["cal"].health["subscribed"] == len(people)
    subs = cal["sim"].state.notifier.subs.values()
    assert sum(s["notificationUrl"] == NOTES for s in subs) == len(people)
    assert sum(s["notificationUrl"] == "http://max/graph/notify" for s in subs) == 3 + 5 + 10
    run(cal, cal["cal"].subscribe())                                              # again: old ones replaced
    assert sum(s["notificationUrl"] == NOTES for s in cal["sim"].state.notifier.subs.values()) == len(people)


def test_new_changed_moved_and_cancelled_meetings_follow_the_notes(cal):
    c = cal["cal"]
    run(cal, c.catch_up("start"))
    run(cal, c.subscribe())
    made = book(cal)
    assert c.health["notes"] >= 2                                                  # prince's and karthi's copies
    run(cal, c.work())
    m = by_subject(cal, "Otter sync")
    assert len(m) == 1 and m[0]["owner"] == ID("prince") and m[0]["chat_id"].startswith("19:meeting_")
    assert "Otter pricing" in m[0]["body"] and [p["aad"] for p in m[0]["people"]] == [ID("prince"), ID("karthi")]

    graph(cal, "PATCH", f"/users/prince@thirdwave.example/events/{made['id']}", {"subject": "Otter pricing sync"})
    run(cal, c.work())
    assert not by_subject(cal, "Otter sync") and len(by_subject(cal, "Otter pricing sync")) == 1

    graph(cal, "PATCH", f"/users/prince@thirdwave.example/events/{made['id']}",
          {"start": {"dateTime": "2026-12-01T10:00:00", "timeZone": "Tokyo Standard Time"},
           "end": {"dateTime": "2026-12-01T10:30:00", "timeZone": "Tokyo Standard Time"}})
    run(cal, c.work())
    live = [r for r in by_subject(cal, "Otter pricing sync") if not r["deleted"]]
    assert len(live) == 1 and live[0]["start_at"] == "2026-12-01T01:00:00Z"

    graph(cal, "POST", f"/users/prince@thirdwave.example/events/{made['id']}/cancel", {"comment": "no need"})
    run(cal, c.work())
    after = [r for r in by_subject(cal, "Otter pricing sync") if not r["deleted"]]
    assert all(r["cancelled"] for r in after)                                    # gone or cancelled: never briefed


def test_a_deleted_note_or_a_404_marks_the_meeting_gone(cal):
    c = cal["cal"]
    run(cal, c.catch_up("start"))
    m = by_subject(cal, "Pricing weekly")[0]
    run(cal, c._note(m["owner"], m["copy_id"], "deleted", c.people(), {}))
    assert ms.get(cal["k"].conn, m["key"])["deleted"] == 1

    other = by_subject(cal, "Pricing weekly")[1]

    async def gone(url):
        raise GraphError(404, "not found")
    c.graph.get = gone                                       # the organizer's copy is deleted when they cancel
    run(cal, c._note(other["owner"], other["copy_id"], "updated", c.people(), {}))
    after = ms.get(cal["k"].conn, other["key"])
    assert after["deleted"] == 1 and after["cancelled"] == 1


def test_an_attendee_copy_never_replaces_the_organizer_copy(cal):
    c = cal["cal"]
    run(cal, c.catch_up("start"))
    m = by_subject(cal, "Pricing weekly")[0]
    attendee = next(p["aad"] for p in m["people"][1:] if p["aad"])
    copy = next(e for e in run(cal, _all(c, attendee)) if e["iCalUId"] == m["ical_uid"])
    run(cal, c._note(attendee, copy["id"], "updated", c.people(), run(cal, c.by_address())))
    assert ms.get(cal["k"].conn, m["key"])["owner"] == m["owner"]


async def _all(c, user):
    q = "?startDateTime=2026-10-01T00:00:00Z&endDateTime=2026-12-31T00:00:00Z&$top=50"
    return [e async for e in c.graph.all(f"/users/{user}/calendarView{q}")]


def test_max_answers_the_calendar_notes_handshake_and_takes_notes(tmp_path):
    from fastapi.testclient import TestClient

    from max.agent.service import Answers
    from max.app import build_app
    settings = load_teams_settings(_env_file=None, teams_mode="sim")
    k = Knowledge(settings, tmp_path / "max", LimitsStore(), notify_url="http://127.0.0.1:3978/graph/notify")
    answers = Answers(k, None, LimitsStore())
    answers.calendar = Calendar(k, "http://127.0.0.1:3978/graph/notify/calendar")
    _, web, _ = build_app(settings, k, answers)
    c = TestClient(web, client=("127.0.0.1", 50000), base_url="http://127.0.0.1")
    r = c.post("/graph/notify/calendar?validationToken=abc%20123")              # no body, no JSON: Graph's way
    assert r.status_code == 200 and r.text == "abc 123"
    note = {"clientState": answers.calendar.client_state, "changeType": "updated", "resource": "Users/u/Events/e"}
    assert c.post("/graph/notify/calendar", json={"value": [note]}).status_code == 202
    assert c.post("/graph/notify/calendar", json={"value": [{**note, "clientState": "nope"}]}).status_code == 400
    assert answers.calendar.notes == [{"change": "updated", "resource": "Users/u/Events/e"}]


def test_missed_means_a_catch_up_and_wrong_secrets_are_refused(cal):
    c = cal["cal"]
    run(cal, c.catch_up("start"))
    run(cal, c.subscribe())
    run(cal, cal["sim"].state.notifier.missed())
    run(cal, c.work())
    assert c.health["catch_ups"] == 2
    assert c.take({"value": [{"clientState": "wrong", "changeType": "created", "resource": "Users/x/Events/y"}]}) == 0
