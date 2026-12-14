"""Step 13a: the call transcript kept (max/store/calls.py): written as lines are released, with who was there and
the pause spans; closed at start-up after a crash; deleted after [calls] transcript_days, for a leaver, and with a
deleted meeting chat. Text only, never the audio."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from max.clock import iso
from max.memory import forget as fg
from max.store import calls as cstore
from max.store import cards as cs
from max.store import memory as mem
from tests.unit.test_calls_fakes import CallLimits, FakeHear, FakeSocket, hello, meeting_db, play
from tests.unit.test_calls_pause import CHAT, ended, join, make, meeting_conn, started
from tests.unit.test_calls_service import BUDGET, QUESTION
from tests.unit.test_calls_speak import play_from, until


def a_call(conn, cid, *, chat=CHAT, ended_utc=None, lines=(), paused=False, started_utc="2026-12-07T01:00:00Z"):
    """A stored call with some lines: [(user_id, name, text)]."""
    cstore.open_call(conn, id=cid, meeting_key="ical-launch", chat_id=chat, subject="Launch sync",
                     started_utc=started_utc, invited=["aad-prince", "aad-praga"], paused=paused)
    cstore.set_present(conn, cid, {"aad-praga": {"name": "Praga", "joined_utc": started_utc, "left_utc": None}})
    for n, (uid, name, text) in enumerate(lines, 1):
        cstore.add_line(conn, cid, type("L", (), dict(n=n, speaker=n, user_id=uid, name=name, start_ms=n * 1000,
                                                       end_ms=n * 1000 + 800, utc=started_utc, text=text,
                                                       for_max=None)))
    if ended_utc:
        cstore.close_call(conn, cid, ended_utc)


def test_transcript_lines_stored_with_pause_spans(meter):
    hear = FakeHear({QUESTION: "The launch is on Monday.", BUDGET: "The budget is fine."})
    calls = make(meter, hear=hear)

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi"})
        play(ws, {4: [(0, 1500, QUESTION)]}, 3000)
        task, call = await started(calls, ws)
        await until(lambda: ws.of("heard"))
        calls.pause(CHAT, "aad-prince", "Prince")
        play_from(ws, 4, 3000, [(3000, 4500, QUESTION)], 6000)          # never heard
        await until(lambda: call.door_ms >= 5980)
        calls.resume(CHAT, "aad-karthi", "Karthi")
        join(ws, 1, "Prince")
        play_from(ws, 1, 6000, [(6000, 7500, BUDGET)], 9000)
        await ended(ws, task)
        return call

    call = asyncio.run(scenario())
    conn = calls.meetings
    row = cstore.get(conn, call.row_id)
    assert row["meeting_key"] == "ical-launch" and row["chat_id"] == CHAT and row["subject"] == "Launch sync"
    assert row["started_utc"] == "2026-12-07T01:00:00Z" and row["ended_utc"]
    assert row["invited"] == ["aad-karthi", "aad-prince", "aad-rachitaa"]                 # copied at start
    assert set(row["present"]) == {"aad-karthi", "aad-prince"}
    assert all(p["joined_utc"] and p["left_utc"] for p in row["present"].values())     # everyone left at the end
    [span] = row["pauses"]
    assert span["by"] == "aad-prince" and span["by_name"] == "Prince" and span["from_utc"] < span["to_utc"]
    assert span["from_ms"] <= 3000 <= 5980 <= span["to_ms"] and not row["paused"]
    lines = cstore.lines(conn, call.row_id)
    assert [(l["n"], l["name"], l["text"]) for l in lines] == [(1, "Karthi", "The launch is on Monday."),
                                                               (2, "Prince", "The budget is fine.")]
    start = datetime(2026, 12, 7, 1, tzinfo=timezone.utc)
    assert lines[1]["start_ms"] >= 6000 and lines[1]["utc"] == iso(start + timedelta(milliseconds=lines[1]["start_ms"]))
    for l in lines:                                                  # text only: never any audio
        assert all(isinstance(v, (str, int)) or v is None for v in l.values())


def test_open_calls_closed_at_start():
    conn = meeting_db()
    a_call(conn, "c-crashed", paused=True)
    cstore.set_paused(conn, "c-crashed", True, ms=1000, utc="2026-12-07T01:00:01Z", by="aad-prince", by_name="Prince")
    a_call(conn, "c-done", ended_utc="2026-12-07T01:30:00Z")
    assert cstore.close_open_calls(conn, "2026-12-07T02:00:00Z") == 1
    crashed = cstore.get(conn, "c-crashed")
    assert crashed["ended_utc"] == "2026-12-07T02:00:00Z" and crashed["paused"]     # the pause marker stays
    assert crashed["pauses"][-1]["to_utc"] == "2026-12-07T02:00:00Z"
    assert cstore.get(conn, "c-done")["ended_utc"] == "2026-12-07T01:30:00Z"
    assert cstore.close_open_calls(conn, "2026-12-07T03:00:00Z") == 0


def test_transcript_purged_after_days():
    conn = meeting_db()
    now = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)
    a_call(conn, "c-old", ended_utc=iso(now - timedelta(days=31)), lines=[("aad-praga", "Praga", "Old words.")])
    a_call(conn, "c-week", ended_utc=iso(now - timedelta(days=5)), lines=[("aad-praga", "Praga", "Newer words.")])
    a_call(conn, "c-live", started_utc=iso(now - timedelta(days=40)), lines=[("aad-praga", "Praga", "Still on.")])
    def card(call_id, closed):
        c = cs.new(conn, run_id=None, kind="call_notice", conversation=CHAT, allowed=[], allowed_mri=[],
                   data={"state": "paused", "by_name": "Praga", "call": call_id})
        if closed:
            cs.close(conn, c["id"], verb="ended")
        conn.execute("UPDATE cards SET created_at = ? WHERE id = ?", ((now - timedelta(days=40)).isoformat(), c["id"]))
        return c["id"]
    old_card, crashed_card, live_card = card("c-old", True), card("c-old", False), card("c-live", False)
    report = fg.housekeeping(conn, CallLimits(), now=now)            # transcript_days = 30
    assert report["call_transcripts"] == 1
    assert cs.get(conn, old_card) is None and cs.get(conn, crashed_card) is None    # its notice cards too (also
    assert cs.get(conn, live_card) is not None                       # one left open by a crash); a live call's stays
    assert cstore.get(conn, "c-old") is None and cstore.lines(conn, "c-old") == []
    assert cstore.get(conn, "c-week") is not None
    report = fg.housekeeping(conn, CallLimits(transcript_days=3), now=now)    # the setting lowered
    assert report["call_transcripts"] == 1 and cstore.get(conn, "c-week") is None
    assert cstore.get(conn, "c-live") is not None                   # a call still running is never purged


def test_leaver_lines_forgotten(tmp_path):
    conn = meeting_db()
    a_call(conn, "c1", ended_utc="2026-12-07T01:30:00Z",
           lines=[("aad-praga", "Praga", "My salary talk."), ("aad-prince", "Prince", "The plan."),
                  ("guest:1", "Visitor", "Hello.")])
    assert fg.people_to_watch(conn) == mem.people_with_memory(conn) == set()     # call-only speakers: not watched
    cstore.set_paused(conn, "c1", True, ms=500, utc="2026-12-07T01:00:00Z", by="aad-praga", by_name="Praga")
    card = cs.new(conn, run_id=None, kind="call_notice", conversation=CHAT, allowed=[], allowed_mri=[],
                  data={"state": "paused", "by": "aad-praga", "by_name": "Praga", "call": "c1"})
    mem.left(conn, "aad-praga", "Praga")
    conn.execute("UPDATE people_left SET left_at = ?", (iso(datetime.now(timezone.utc) - timedelta(days=400)),))
    assert fg.purge_people_who_left(conn, CallLimits()) == 1
    assert [l["text"] for l in cstore.lines(conn, "c1")] == ["The plan.", "Hello."]
    row = cstore.get(conn, "c1")
    assert "aad-praga" not in row["invited"] and "aad-praga" not in row["present"]
    assert row["pauses"][0]["by"] == row["pauses"][0]["by_name"] == ""           # who paused: blanked
    assert cs.get(conn, card["id"])["data"]["by_name"] == "" and cs.get(conn, card["id"])["data"]["by"] == ""


def test_forgetting_a_meeting_chat_on_the_setup_page_forgets_its_calls(monkeypatch):
    """The setup page's "Forget" / reading off for a meeting chat also deletes its kept call transcripts. (Teams
    deleting a chat has no trigger in Max yet.)"""
    from types import SimpleNamespace

    from max.setup import service as setup_service

    conn = meeting_db()
    a_call(conn, "c1", ended_utc="2026-12-07T01:30:00Z", lines=[("aad-praga", "Praga", "Words.")])
    a_call(conn, "c2", chat="19:other-chat", ended_utc="2026-12-07T01:30:00Z")
    monkeypatch.setattr(setup_service, "forget_place", lambda knowledge, key, before=None: None)

    async def refresh_index(locked=False):
        pass

    setup = setup_service.Setup.__new__(setup_service.Setup)
    setup.knowledge = SimpleNamespace(conn=conn, refresh_index=refresh_index)
    asyncio.run(setup._do({"place_key": f"chat:{CHAT}", "pending": "forget", "reading_on": 0}))
    assert cstore.get(conn, "c1") is None and cstore.lines(conn, "c1") == [] and cstore.get(conn, "c2")


def test_deleted_meeting_chat_forgets_transcript():
    conn = meeting_db()
    a_call(conn, "c1", ended_utc="2026-12-07T01:30:00Z", lines=[("aad-praga", "Praga", "Words.")])
    a_call(conn, "c2", chat="19:other-chat", ended_utc="2026-12-07T01:30:00Z", lines=[("aad-prince", "Prince", "x")])
    assert fg.forget_meeting_chat(conn, CHAT) == 1
    assert cstore.get(conn, "c1") is None and cstore.lines(conn, "c1") == []
    assert cstore.get(conn, "c2") is not None and fg.forget_meeting_chat(conn, "") == 0


def test_call_crossing_midnight_stored_in_utc(meter):
    """Tokyo 23:59:30 -> the line 60 s later is on the next day in team time; stored in UTC, one call."""
    hear = FakeHear({QUESTION: "Happy new day."})
    calls = make(meter, hear=hear, conn=meeting_conn())

    async def scenario():
        ws = FakeSocket()
        hello(ws, people={4: "Karthi"}, started="2026-12-07T14:59:30Z")
        play_from(ws, 4, 60000, [(60000, 61500, QUESTION)], 63000)
        task, call = await started(calls, ws)
        await ended(ws, task)
        return call

    call = asyncio.run(scenario())
    [line] = cstore.lines(calls.meetings, call.row_id)
    assert line["utc"] == "2026-12-07T15:00:30Z" and line["start_ms"] == 60000
    assert cstore.get(calls.meetings, call.row_id)["started_utc"] == "2026-12-07T14:59:30Z"
