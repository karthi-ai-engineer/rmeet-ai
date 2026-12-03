"""Step 9 review fixes (round 1) for the simulated Outlook: PATCH keeps the body as sent, cancelling follows real
Graph (the organizer's copy is deleted), getSchedule's limits, Max's own address is inside the company, chat-list
updates only when a meeting chat appears or is renamed, the clock tells the screens the team zone and brief lead,
and the mail list's preview hides hidden text with the same rules as Max."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import pytest

from limits import LimitsStore
from max.mail.text import html_to_text as max_html_to_text
from teams_sim.cloud import clock, mail_view, store
from teams_sim.cloud.outlook import Outlook
from tests.unit.test_mail_text_review import SECRET
from tests.unit.test_sim_outlook import (G, PRAGA, PRINCE, RACHITAA, book, find, inbox, notes, sim, soon,  # noqa: F401
                                         view)


# ---------------------------------------------------------------- PATCH keeps the body exactly

def test_patch_stores_the_body_exactly_as_sent(sim):
    ev = book(sim).json()
    html = "<p>New agenda, no join block</p>"
    r = sim.patch(f"{G}/users/{PRINCE}/events/{ev['id']}", json={"body": {"contentType": "html", "content": html}})
    assert r.status_code == 200 and r.json()["body"]["content"] == html
    assert sim.get(f"{G}/users/{PRINCE}/events/{ev['id']}").json()["body"]["content"] == html
    assert r.json()["onlineMeeting"]["joinUrl"] == ev["onlineMeeting"]["joinUrl"]       # still a Teams meeting


# ---------------------------------------------------------------- cancel, like real Graph

def test_cancel_deletes_the_organizers_copy_and_cancels_the_attendees(sim, inbox):
    for user in (PRINCE, PRAGA):
        sim.post(f"{G}/subscriptions", json={"changeType": "created,updated,deleted", "notificationUrl": "http://max/n",
                                             "resource": f"/users/{user}/events", "expirationDateTime": "2099-01-01T00:00:00Z"})
    ev = book(sim).json()
    start = ev["start"]["dateTime"][:19]
    praga_copy = find(view(sim, PRAGA, start, soon(72)), "Launch sync")
    inbox.clear()
    assert sim.post(f"{G}/users/{PRINCE}/events/{ev['id']}/cancel", json={"comment": "Off."}).status_code == 202
    # the organizer's copy is gone from Graph
    assert sim.get(f"{G}/users/{PRINCE}/events/{ev['id']}").status_code == 404
    assert not [e for e in view(sim, PRINCE, start, soon(72)) if e["subject"] == "Launch sync"]
    assert sim.post(f"{G}/users/{PRINCE}/events/{ev['id']}/cancel", json={}).status_code == 404
    assert sim.patch(f"{G}/users/{PRINCE}/events/{ev['id']}", json={"subject": "x"}).status_code == 404
    # attendees keep a cancelled copy
    got = sim.get(f"{G}/users/{PRAGA}/events/{praga_copy['id']}").json()
    assert got["isCancelled"] is True
    changes = {n["resource"].split("/")[1]: n["changeType"] for n in notes(inbox)}
    assert changes == {PRINCE: "deleted", PRAGA: "updated"}
    # the simulator's own screens still show it struck through, for the organizer too
    for who in ("prince", "praga"):
        cal = sim.get("/api/calendar", params={"as": who, "from": start[:10]}).json()
        assert find(cal, "Launch sync")["cancelled"] is True, who
    assert sim.post(f"/api/calendar/{ev['id']}/cancel", json={"as": "prince"}).status_code == 400   # already


def test_a_world_meeting_cancelled_by_its_organizer_is_gone_from_her_graph_calendar(sim):
    rachitaa = view(sim, RACHITAA, "2026-11-30T00:00:00", "2026-12-12T00:00:00")
    assert not [e for e in rachitaa if e["subject"] == "Launch post review"]
    assert find(view(sim, PRINCE, "2026-11-30T00:00:00", "2026-12-12T00:00:00"), "Launch post review")["isCancelled"]
    screen = sim.get("/api/calendar", params={"as": "rachitaa", "from": "2026-11-30", "to": "2026-12-12"}).json()
    assert find(screen, "Launch post review")["cancelled"] is True


# ---------------------------------------------------------------- getSchedule limits

def schedule(sim, schedules, days):
    start = datetime.fromisoformat(soon())
    return sim.post(f"{G}/users/{PRINCE}/calendar/getSchedule", json={
        "schedules": schedules, "availabilityViewInterval": 60,
        "startTime": {"dateTime": start.isoformat(), "timeZone": "UTC"},
        "endTime": {"dateTime": (start + timedelta(days=days)).isoformat(), "timeZone": "UTC"}})


def test_get_schedule_limits_like_graph(sim):
    assert schedule(sim, ["praga@thirdwave.example"] * 20, 1).status_code == 200
    assert schedule(sim, ["praga@thirdwave.example"] * 21, 1).status_code == 400
    assert schedule(sim, ["praga@thirdwave.example"], 61).status_code == 200
    assert schedule(sim, ["praga@thirdwave.example"], 62).status_code == 400


# ---------------------------------------------------------------- Max's own address is inside

def test_max_as_an_attendee_is_inside(sim):
    r = book(sim, people=("praga@thirdwave.example", "max@thirdwave.example"))
    assert r.status_code == 201
    assert sim.get("/api/outbound").json()["count"] == 0
    cal = sim.get("/api/calendar", params={"as": "prince", "from": r.json()["start"]["dateTime"][:10]}).json()
    max_row = next(p for p in find(cal, "Launch sync")["people"] if p["address"] == "max@thirdwave.example")
    assert max_row["outside"] is False and max_row["name"] == "Max"


# ---------------------------------------------------------------- live updates: "chats" only when it matters

class FakeLive:
    def __init__(self):
        self.sent = []

    async def send_to(self, people, event):
        self.sent.append(event["type"])

    async def send_all(self, event):
        self.sent.append(event["type"])


def test_chat_list_updates_only_on_create_or_rename(sim):
    live = FakeLive()
    outlook = Outlook(sim.app.state.conn, live)
    ev = store.event_copy(sim.app.state.conn, book(sim).json()["id"])[0]
    asyncio.run(outlook.announce_event(ev, "created"))
    assert live.sent == ["calendar", "chats"]
    live.sent.clear()
    asyncio.run(outlook.announce_event(ev, "updated"))                   # an answer, a new time: no chat change
    assert live.sent == ["calendar"]
    live.sent.clear()
    asyncio.run(outlook.announce_event(ev, "updated", renamed=True))
    assert live.sent == ["calendar", "chats"]


# ---------------------------------------------------------------- the clock tells the screens the settings

def test_clock_has_the_team_zone_and_the_brief_lead(sim):
    c = sim.get("/api/clock").json()
    lim = LimitsStore().get()
    assert c["team_timezone"] == lim.time.team_timezone and c["brief_lead_min"] == lim.briefs.lead_min


def test_jump_before_a_meeting_uses_the_brief_lead_plus_one(sim):
    lead = LimitsStore().get().briefs.lead_min
    book(sim, start=soon(30))
    nxt = store.next_meeting(sim.app.state.conn, "praga", store.iso_utc(clock.now() + timedelta(minutes=lead + 1)))
    assert sim.post("/api/clock", json={"to": "before_meeting", "as": "praga"}).status_code == 200
    start = datetime.fromisoformat(nxt["start_at"].replace("Z", "+00:00"))
    assert abs((clock.now() - (start - timedelta(minutes=lead + 1))).total_seconds()) < 5
    sim.post("/api/clock", json={"to": "back"})


# ---------------------------------------------------------------- the mail preview hides hidden text like Max

def test_mail_preview_hides_text_with_the_same_rules_as_max(sim):
    html = (f"<style>.a .b{{display:none}}</style><p>Delivery in week 3.</p>"
            f"<div class='a'><span class='b'>{SECRET}</span></div>"
            f"<span style='color:#fefefe'>{SECRET}</span><span style='position:absolute;left:-9999px'>{SECRET}</span>"
            "<p>Thanks, Daniel</p>")
    msg = {"subject": "Delivery", "body": {"contentType": "html", "content": html},
           "toRecipients": [{"emailAddress": {"address": "praga@thirdwave.example"}}]}
    assert sim.post(f"{G}/users/{PRINCE}/sendMail", json={"message": msg}).status_code == 202
    got = next(m for m in sim.get("/api/mail", params={"as": "praga"}).json() if m["subject"] == "Delivery")
    assert "forward" not in got["preview"] and got["preview"].startswith("Delivery in week 3.")


@pytest.mark.parametrize("module", ["test_mail_text_review", "test_recipients"])
def test_the_simulator_and_max_read_hidden_text_the_same_way(module):
    import importlib
    mod = importlib.import_module(f"tests.unit.{module}")
    samples = []
    for name in ("test_more_hidden_text_tricks_are_removed", "test_visible_styled_text_stays",
                 "test_hidden_text_is_removed"):
        fn = getattr(mod, name, None)
        for mark in getattr(fn, "pytestmark", []):
            samples += [v if isinstance(v, str) else v[0] for v in mark.args[1]]
    samples += ["<style>.wrap .x{display:none}</style><div class='wrap'><i class='x'>a</i></div>b",
                "A​B\U000e0041C", "<div style='background:#003366'><span style='color:#fff'>Join</span></div>"]
    assert samples
    for s in samples:
        html = f"<p>Hi.</p>{s}<p>Bye.</p>"
        assert mail_view.html_to_text(html) == max_html_to_text(html), s
