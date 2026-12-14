"""Step 13b, track B: decisions noted in a call ("Max, note that ..."). Readers cite where in the call it was said
(team time, no Teams link, the message is never read again); who sees it = the meeting chat's own rules; forgetting:
note cards go with the transcript, unsent ones nightly, a leaver's cards go, confirmed decisions stay."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from limits import LimitsStore
from max.agent import plan_tools, sweeps
from max.agent.tools import Run
from max.clock import iso
from max.knowledge import index
from max.meetings import briefs
from max.memory import forget as fg
from max.plans import decisions as dec
from max.store import calls as cstore
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import memory as mem
from max.store import plans as ps
from max.store import put_raw
from max.store import setup as ss
from tests.unit.test_calls_fakes import CallLimits, meeting_db

TZ = ZoneInfo("Asia/Tokyo")
CHAT = "19:meeting-launch"
KEY = f"chat:{CHAT}"
CHANNEL = "channel:team-1/19:general"
NOW = datetime(2026, 12, 7, 3, 0, tzinfo=timezone.utc)          # 12:00 team time


def world_db():
    """The meeting chat (Prince, Praga) and a channel (Prince, Praga, Karthi)."""
    conn = meeting_db()
    kn.upsert_place(conn, key=KEY, kind="chat", graph_id=CHAT, name="Launch sync", chat_type="meeting",
                    members=["aad-prince", "aad-praga"])
    kn.upsert_place(conn, key=CHANNEL, kind="channel", graph_id="19:general", team_id="team-1",
                    name="Product > General", members=["aad-prince", "aad-praga", "aad-karthi"])
    return conn


def a_call(conn, cid="c1", *, chat=CHAT, ended_utc=None, lines=(), started_utc="2026-12-07T01:00:00Z"):
    cstore.open_call(conn, id=cid, meeting_key="ical-launch", chat_id=chat, subject="Launch sync",
                     started_utc=started_utc, invited=["aad-prince", "aad-praga"], paused=False)
    for n, (uid, name, text) in enumerate(lines, 1):
        cstore.add_line(conn, cid, SimpleNamespace(n=n, speaker=n, user_id=uid, name=name, start_ms=n * 1000,
                                                   end_ms=n * 1000 + 800, utc=started_utc, text=text, for_max=None))
    if ended_utc:
        cstore.close_call(conn, cid, ended_utc)


def call_decision(conn, *, what="We go with the blue banner", call_id="c1", line_n=2, at="2026-12-07T01:42:00Z",
                  by="aad-praga", by_name="Praga", chat=CHAT, subject="Launch sync"):
    return ps.add_decision(conn, place_key=f"chat:{chat}", thread_root=None, topic="banner", what=what,
                           quote=f"Max, note that {what.lower()}", message_id=f"call:{call_id}:{line_n}",
                           decided_by=by, decided_by_name=by_name, decided_at=at, logged_by=by, logged_by_name=by_name,
                           source="call", call_id=call_id, line_n=line_n, call_subject=subject)


def chat_decision(conn, *, what="Price list due Monday", mid="m-1", place=KEY, at="2026-12-06T01:00:00Z"):
    return ps.add_decision(conn, place_key=place, thread_root=None, topic="price list", what=what, quote=what,
                           message_id=mid, decided_by="aad-prince", decided_by_name="Prince", decided_at=at,
                           logged_by="aad-prince", logged_by_name="Prince")


def note_card(conn, *, speaker="aad-praga", call_id="c1", chat=CHAT, sent=True, closed=False, age_days=0.0):
    c = cs.new(conn, run_id=None, kind="call_note", conversation=chat, allowed=[speaker], allowed_mri=[],
               data={"quote": "Max, note that we go with the blue banner", "what": "we go with the blue banner",
                     "speaker_id": speaker, "speaker_name": "Praga", "utc": "2026-12-07T01:42:00Z",
                     "call_id": call_id, "line_n": 2, "subject": "Launch sync", "chat_id": chat},
               expires_h=2)
    if sent:
        cs.set_message(conn, c["id"], f"msg-{c['id'][:6]}")
    if closed:
        cs.close(conn, c["id"], verb="confirm", by=speaker, by_name="Praga")
    if age_days:
        conn.execute("UPDATE cards SET created_at = ? WHERE id = ?",
                     ((datetime.now(timezone.utc) - timedelta(days=age_days)).isoformat(timespec="seconds"), c["id"]))
    return c["id"]


def listed(conn, audience, *, today=date(2026, 12, 7), allowed=None, **args):
    """list_decisions as a run for this audience would get it (Teams' live members = Max's copy)."""
    async def live_members(key):
        return kn.place(conn, key)["members"]
    allowed = set(allowed if allowed is not None else kn.places_for_audience(conn, set(audience)))
    clock = SimpleNamespace(now=lambda: datetime(today.year, today.month, today.day, 3, tzinfo=timezone.utc))
    run = Run(knowledge=SimpleNamespace(conn=conn, live_members=live_members), audience=frozenset(audience),
              allowed=allowed, tz=TZ, plans=plan_tools.PlanContext(incoming=None, limits=LimitsStore()),
              jobs=SimpleNamespace(clock=clock))
    result = asyncio.run(plan_tools.list_decisions(run, plan_tools.ListDecisionsArgs(**args)))
    return result, run


# ---------------------------------------------------------------- readers

def test_call_decision_listed_without_chat_link():
    conn = world_db()
    did = call_decision(conn)
    result, run = listed(conn, {"aad-prince", "aad-praga"})
    assert "We go with the blue banner" in result.text
    assert "said in the call Launch sync, 10:42" in result.text          # team time, today: just the time
    assert "its message now" not in result.text                          # no Teams message to read again
    [src] = run.sources.values()
    assert src.key == f"decision:{did}" and src.link == "" and src.when == "said in the call Launch sync, 10:42"
    assert src.location["kind"] == "call" and src.location["call"] == "c1" and src.location["line"] == 2
    assert "messages" not in src.location                                # never looked up as a Teams message
    # the brief and the weekly digest: no link either
    d = ps.decision(conn, did)
    line = briefs.decision_line(d, "https://teams.example/should-not-show", TZ, date(2026, 12, 8))
    assert "should-not-show" not in line and "said in the call Launch sync, Mon 07 Dec 2026, 10:42" in line
    places = {p["key"]: p for p in kn.places(conn)}
    assert sweeps._decision_link(conn, places, d) == ""
    # the line shown before a reversal (candidates) also says the call
    assert "said in the call Launch sync" in plan_tools.decision_line(conn, d, TZ)


def test_call_decision_audience_is_meeting_chat():
    conn = world_db()
    call_decision(conn)
    result, _ = listed(conn, {"aad-prince", "aad-praga"})                 # the meeting chat's own people
    assert "blue banner" in result.text
    result, _ = listed(conn, {"aad-prince", "aad-karthi"})                # Karthi isn't in the meeting chat
    assert "blue banner" not in result.text
    result, _ = listed(conn, {"aad-karthi"})                              # not even asked privately
    assert "blue banner" not in result.text
    # someone added to the meeting chat later WITHOUT its history: a decision from before they came stays hidden
    kn.set_members(conn, KEY, ["aad-prince", "aad-praga", "aad-mei"])
    kn.set_member_since(conn, KEY, {"aad-mei": "2026-12-07T02:00:00Z"})
    result, _ = listed(conn, {"aad-prince", "aad-praga", "aad-mei"})
    assert "blue banner" not in result.text
    call_decision(conn, what="Ship on Friday", line_n=5, at="2026-12-07T02:30:00Z")
    result, _ = listed(conn, {"aad-prince", "aad-praga", "aad-mei"})
    assert "Ship on Friday" in result.text and "blue banner" not in result.text
    # the meeting chat turned off on the setup page: its decisions are never shown
    ss.set_place(conn, KEY, reading_on=False, history_days=None, pending="", by="", by_name="")
    result, _ = listed(conn, {"aad-prince", "aad-praga"})
    assert "Ship on Friday" not in result.text


def test_call_decision_time_in_team_zone():
    conn = world_db()
    did = call_decision(conn, at="2026-12-07T15:00:30Z")                   # 00:00 next day in team time
    d = ps.decision(conn, did)
    assert ps.said_in_call(d, TZ, date(2026, 12, 8)) == "said in the call Launch sync, 00:00"
    assert ps.said_in_call(d, TZ, date(2026, 12, 7)) == "said in the call Launch sync, Tue 08 Dec 2026, 00:00"
    assert ps.said_in_call(d, TZ) == "said in the call Launch sync, Tue 08 Dec 2026, 00:00"     # today unknown
    assert ps.said_in_call({**d, "call_subject": None}, TZ, date(2026, 12, 8)) == "said in a call, 00:00"
    result, _ = listed(conn, {"aad-prince", "aad-praga"}, today=date(2026, 12, 8))
    assert "said in the call Launch sync, 00:00" in result.text
    result, _ = listed(conn, {"aad-prince", "aad-praga"}, today=date(2026, 12, 8), from_date="2026-12-08",
                       to_date="2026-12-08")                              # the day filter uses team time too
    assert "blue banner" in result.text
    result, _ = listed(conn, {"aad-prince", "aad-praga"}, today=date(2026, 12, 8), to_date="2026-12-07")
    assert "blue banner" not in result.text


def test_typed_note_unchanged():
    conn = world_db()
    did = chat_decision(conn, place=CHANNEL)
    d = ps.decision(conn, did)
    assert d["source"] == "chat" and d["call_id"] is None and not ps.from_call(d)
    assert plan_tools.decision_line(conn, d, TZ) == \
        f"D{did} · Price list due Monday · decided by Prince, Sun 06 Dec 2026 · in Product > General"
    places = {p["key"]: p for p in kn.places(conn)}
    assert sweeps._decision_link(conn, places, d).startswith("https://teams.microsoft.com/l/message/")
    assert briefs.decision_line(d, "https://x", TZ, date(2026, 12, 7)) == "📌 [Price list due Monday](https://x) · " + \
        briefs.day_text("2026-12-06")
    result, run = listed(conn, {"aad-prince", "aad-praga"})
    [src] = run.sources.values()
    assert src.link.startswith("https://teams.microsoft.com/") and src.location["messages"] == ["m-1"]
    # a Teams message deleted (or forgotten) removes only ITS decisions: never one noted in a call
    cid = call_decision(conn)
    assert dec.remove_with_message(conn, KEY, "c1") == [] and dec.remove_with_message(conn, KEY, "2") == []
    assert dec.remove_with_message(conn, CHANNEL, "m-1") == [did]
    assert ps.decision(conn, cid)["state"] == "active"


# ---------------------------------------------------------------- forgetting

def test_confirmed_note_survives_transcript_purge():
    conn = world_db()
    now = datetime.now(timezone.utc)
    a_call(conn, ended_utc=iso(now - timedelta(days=31)),
           lines=[("aad-prince", "Prince", "Shall we pick a colour?"),
                  ("aad-praga", "Praga", "Max, note that we go with the blue banner")])
    note = note_card(conn, closed=True, age_days=31)
    did = call_decision(conn)
    report = fg.housekeeping(conn, CallLimits(), now=now)                 # transcript_days = 30
    assert report["call_transcripts"] == 1 and cstore.lines(conn, "c1") == []
    assert cs.get(conn, note) is None                                     # the card held the heard line: gone
    d = ps.decision(conn, did)                                            # the decision keeps its own copy
    assert d["state"] == "active" and d["quote"] == "Max, note that we go with the blue banner"
    assert d["call_subject"] == "Launch sync" and d["line_n"] == 2
    result, _ = listed(conn, {"aad-prince", "aad-praga"})
    assert "said in the call Launch sync, 10:42" in result.text


def test_old_note_cards_purged():
    conn = world_db()
    now = datetime.now(timezone.utc)
    a_call(conn, "c-old", ended_utc=iso(now - timedelta(days=31)))
    a_call(conn, "c-week", ended_utc=iso(now - timedelta(days=5)))
    a_call(conn, "c-live", started_utc=iso(now - timedelta(days=40)))
    old = note_card(conn, call_id="c-old", age_days=31)
    old_open = note_card(conn, call_id="c-old", age_days=31)              # never clicked: goes too
    week = note_card(conn, call_id="c-week", age_days=5)
    live = note_card(conn, call_id="c-live", age_days=40)                 # its call still runs
    gone = note_card(conn, call_id="c-purged-earlier", age_days=40)       # its call was already purged
    fg.housekeeping(conn, CallLimits(), now=now)
    assert cs.get(conn, old) is None and cs.get(conn, old_open) is None and cs.get(conn, gone) is None
    assert cs.get(conn, week) is not None and cs.get(conn, live) is not None
    fg.housekeeping(conn, CallLimits(transcript_days=3), now=now)         # the setting lowered
    assert cs.get(conn, week) is None and cs.get(conn, live) is not None


def test_unsent_note_card_cleaned():
    conn = world_db()
    now = datetime.now(timezone.utc)
    a_call(conn, started_utc=iso(now - timedelta(hours=1)))
    stale = note_card(conn, sent=False, age_days=1 / 12)                  # 2 h ago, never posted (Max stopped)
    fresh = note_card(conn, sent=False)                                   # being posted right now
    posted = note_card(conn, age_days=1 / 12)                             # posted, waiting for Confirm
    fg.housekeeping(conn, CallLimits(note_expire_min=60), now=now)
    assert cs.get(conn, stale) is None
    assert cs.get(conn, fresh) is not None and cs.get(conn, posted) is not None
    fg.housekeeping(conn, CallLimits(note_expire_min=180), now=now)       # the setting is followed
    assert cs.get(conn, fresh) is not None


def test_leaver_lines_gone_decision_stays():
    conn = world_db()
    a_call(conn, ended_utc="2026-12-07T01:30:00Z",
           lines=[("aad-praga", "Praga", "Max, note that we go with the blue banner"),
                  ("aad-prince", "Prince", "Good.")])
    theirs = note_card(conn, speaker="aad-praga", closed=True)
    other = note_card(conn, speaker="aad-prince")
    did = call_decision(conn, by="aad-praga")
    mem.left(conn, "aad-praga", "Praga")
    conn.execute("UPDATE people_left SET left_at = ?", (iso(datetime.now(timezone.utc) - timedelta(days=400)),))
    assert fg.purge_people_who_left(conn, CallLimits()) == 1
    assert [l["text"] for l in cstore.lines(conn, "c1")] == ["Good."]
    assert cs.get(conn, theirs) is None and cs.get(conn, other) is not None
    d = ps.decision(conn, did)                                            # the team's decision stays, as in chat
    assert d["state"] == "active" and d["decided_by_name"] == "Praga"


def test_forget_meeting_chat_with_call_decisions(monkeypatch):
    """The setup page turns a meeting chat off ("Forget"): its transcript and note cards go; its confirmed decisions
    (from the call and typed) stay, like any place's decisions (they are the team's log)."""
    from max.setup import service as setup_service

    conn = world_db()
    a_call(conn, ended_utc="2026-12-07T01:30:00Z", lines=[("aad-praga", "Praga", "Max, note that blue it is")])
    a_call(conn, "c2", chat="19:other-chat", ended_utc="2026-12-07T01:30:00Z")
    here, there = note_card(conn), note_card(conn, call_id="c2", chat="19:other-chat")
    from_call, typed = call_decision(conn), chat_decision(conn)
    monkeypatch.setattr(setup_service, "forget_place", lambda knowledge, key, before=None: None)

    async def refresh_index(locked=False):
        pass

    setup = setup_service.Setup.__new__(setup_service.Setup)
    setup.knowledge = SimpleNamespace(conn=conn, refresh_index=refresh_index)
    asyncio.run(setup._do({"place_key": KEY, "pending": "forget", "reading_on": 0}))
    assert cstore.get(conn, "c1") is None and cstore.lines(conn, "c1") == []
    assert cs.get(conn, here) is None and cs.get(conn, there) is not None and cstore.get(conn, "c2")
    assert ps.decision(conn, from_call)["state"] == ps.decision(conn, typed)["state"] == "active"
    # a meeting chat deleted in Teams: the same
    third = note_card(conn, call_id="c2", chat="19:other-chat")
    assert fg.forget_meeting_chat(conn, "19:other-chat") == 1
    assert cs.get(conn, there) is None and cs.get(conn, third) is None
    assert fg.forget_meeting_chat(conn, "") == 0


def test_call_lines_not_in_search():
    """Call lines, note cards and call decisions never reach the search index: only Teams messages and files do."""
    conn = world_db()
    put_raw(conn, "message", f"{KEY}#m-1", {
        "id": "m-1", "createdDateTime": "2026-12-07T00:30:00Z", "body": {"contentType": "html",
                                                                         "content": "Agenda: the banner colour"},
        "from": {"user": {"id": "aad-prince", "displayName": "Prince"}}})
    a_call(conn, lines=[("aad-praga", "Praga", "Max, note that the zebrafinch banner wins")])
    note_card(conn)
    call_decision(conn, what="The zebrafinch banner wins")
    asyncio.run(index.refresh(conn, tz=TZ, gap_min=30))
    texts = [r["text"] + " " + r["search_text"] for r in conn.execute("SELECT text, search_text FROM pieces")]
    assert any("banner colour" in t for t in texts)                       # the index was built
    assert not any("zebrafinch" in t.lower() for t in texts)
    assert conn.execute("SELECT COUNT(*) FROM pieces WHERE location LIKE '%call:%'").fetchone()[0] == 0
