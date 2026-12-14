"""Step 14, track D: the summary after the meeting is triggered when a call ends (max/calls/service.py). The summary
maker (max/calls/summary.py) and the card (max/calls/summary_card.py) are fakes here (their own tests are elsewhere);
the call socket and the card sender are the usual fakes. Audio time only; Max's clock can be moved forward."""

from __future__ import annotations

import asyncio
import json
import sys
import types
from datetime import timedelta

import pytest

from max.clock import Clock, iso
from max.store import cards as cs
from max.store import summaries
from tests.unit.test_calls_fakes import FakeSocket, hello
from tests.unit.test_calls_pause import CHAT, ended, make, started
from tests.unit.test_calls_speak import until

MEETING = "ical-launch"
DAY = "2026-12-07"           # 01:00 UTC = 10:00 team time (Asia/Tokyo)
OK = {"recap": "The team chose the blue banner.",
      "decided": [{"text": "We go with the blue banner.", "cites": [("r1", 1)], "utc": "2026-12-07T01:01:00Z"}],
      "steps": [{"text": "Send the photos", "owner": "aad-rachitaa", "owner_name": "Rachitaa", "due": "2026-12-08",
                 "cites": [("r1", 2)], "utc": "2026-12-07T01:02:00Z"},
                {"text": "Check the price list", "owner": "", "owner_name": "", "due": None, "cites": [("r1", 3)],
                 "utc": "2026-12-07T01:03:00Z"}],
      "open": [], "marks": [], "cut_from": None}


class ShiftClock(Clock):
    """Max's real clock, moved forward by `shift` seconds (the summary waits summary_wait_s)."""

    def __init__(self):
        super().__init__()
        self.shift = 0.0

    def now(self):
        return super().now() + timedelta(seconds=self.shift)


class FakeSummary(types.ModuleType):
    """Stands in for max/calls/summary.py: `kind` for kind_of, `results` popped by make (else OK), `gate` holds make."""

    def __init__(self):
        super().__init__("max.calls.summary")
        self.kind, self.results, self.gate = "summary", [], None
        self.gathered, self.made = [], []

    def gather(self, conn, rows, settings, tz, from_utc=None):
        self.gathered.append(([r["id"] for r in rows], from_utc))
        return [], [], None

    def kind_of(self, lines, rows, settings):
        return self.kind

    async def make(self, conn, llm, rows, settings, tz, people, from_utc=None):
        self.made.append({"rows": [r["id"] for r in rows], "people": dict(people), "from_utc": from_utc})
        if self.gate is not None:
            await self.gate.wait()
        return self.results.pop(0) if self.results else OK


class FakeSummaryCard(types.ModuleType):
    """Stands in for max/calls/summary_card.py."""

    def __init__(self):
        super().__init__("max.calls.summary_card")
        self.actions = []

    def new_data(self, summary, made, rows):
        return {"summary_id": summary["id"], "chat_id": summary["chat_id"], "subject": summary["subject"],
                "day": summary["team_day"], "start_utc": rows[0]["started_utc"], "end_utc": rows[-1]["ended_utc"],
                "people_n": len({k for r in rows for k in r["present"]}), "organizer": summary["organizer"],
                "recap": made["recap"], "decided": made["decided"], "steps": made["steps"], "open": made["open"],
                "marks": made["marks"], "cut_from": made["cut_from"], "from_utc": summary["from_utc"], "saved": None}

    def short_data(self, summary, reason):
        return {"summary_id": summary["id"], "reason": reason, "made_by_name": "", "made": False}

    def view(self, conn, card, limits, tz):
        return {"type": "AdaptiveCard", "version": "1.5",
                "body": [{"type": "TextBlock", "text": f"{card['kind']} {json.dumps(card['data'])}"}]}

    async def action(self, conn, card, verb, user, user_name, inputs, limits, clock, out, start_summary, tz):
        self.actions.append({"verb": verb, "user": user, "inputs": inputs, "out": out, "start": start_summary})
        return "message", "done"


class FakeTasks:
    def __init__(self):
        self.calls = []

    async def __call__(self, **kw):
        self.calls.append(kw)
        return 7, 1


@pytest.fixture
def fakes(monkeypatch):
    summary, card = FakeSummary(), FakeSummaryCard()
    monkeypatch.setitem(sys.modules, "max.calls.summary", summary)
    monkeypatch.setitem(sys.modules, "max.calls.summary_card", card)
    return summary, card


def summary_calls(meter, **settings):
    clock = ShiftClock()
    calls = make(meter, clock=clock, **{"summary": True, "summary_wait_s": 60, **settings})
    calls.tasks_out = FakeTasks()
    calls.summary_every_s = 0.01
    return calls, clock


async def one_call(calls, at="2026-12-07T01:00:00Z", during=None):
    """Karthi alone in the meeting's call (no audio); during(call) runs while it is on. Returns the call."""
    ws = FakeSocket()
    hello(ws, people={4: "Karthi"}, started=at)
    task, call = await started(calls, ws)
    if during is not None:
        during(call)
    await ended(ws, task)
    return call


async def loop_for(calls, cond=None, seconds=0.1):
    """keep_summarising() runs until cond() (or for `seconds`) and the summaries it started are done."""
    loop = asyncio.create_task(calls.keep_summarising())
    try:
        if cond is not None:
            await until(cond)
        else:
            await asyncio.sleep(seconds)
        await until(lambda: not calls.summarising)
    finally:
        loop.cancel()


def parts(calls):
    return summaries.for_meeting(calls.meetings, MEETING, DAY)


def of_kind(calls, kind):
    return cs.of_kind(calls.meetings, kind)


# ---------------------------------------------------------------- the tests

def test_summary_posted_once_after_wait(meter, fakes):
    summary, card_mod = fakes
    calls, clock = summary_calls(meter)

    async def scenario():
        call = await one_call(calls)
        [part] = parts(calls)
        assert part["state"] == "waiting" and part["rows"] == [call.row_id] and part["due_utc"]
        assert (part["organizer"], part["organizer_name"]) == ("aad-prince", "Prince")   # the meeting's owner
        await loop_for(calls)                                    # not due yet: nothing happens
        assert parts(calls)[0]["state"] == "waiting" and summary.made == []
        clock.shift = 61
        await loop_for(calls, lambda: of_kind(calls, "call_summary"))
        await loop_for(calls)                                    # the loop goes on: no second summary
        return call

    call = asyncio.run(scenario())
    [card] = of_kind(calls, "call_summary")
    [part] = parts(calls)
    assert part["state"] == "posted" and part["card_id"] == card["id"] and part["plan_id"] == 7
    assert len(summary.made) == 1 and len(calls.cards.posted) == 2          # the notice, then the summary
    assert card["message_id"] == "msg-2" and card["conversation"] == CHAT
    made = summary.made[0]
    assert made["rows"] == [call.row_id] and made["from_utc"] is None
    assert made["people"]["aad-karthi"] == "Karthi" and made["people"]["aad-rachitaa"] == "Rachitaa"
    [tasks] = calls.tasks_out.calls
    assert tasks == {"chat_id": CHAT, "subject": "Launch sync", "day": DAY, "organizer": "aad-prince",
                     "organizer_name": "Prince", "service_url": "", "steps": OK["steps"], "summary_id": part["id"]}
    d = card["data"]
    assert d["summary_id"] == part["id"] and d["chat_id"] == CHAT and d["subject"] == "Launch sync"
    assert d["day"] == DAY and d["start_utc"] == "2026-12-07T01:00:00Z" and d["end_utc"] and d["people_n"] == 1
    assert d["organizer"] == "aad-prince" and d["recap"] == OK["recap"] and d["saved"] is None
    assert d["decided"][0]["cites"] == [["r1", 1]] and len(d["steps"]) == 2 and d["from_utc"] is None
    assert "call_summary" in json.dumps(calls.cards.posted[1])              # drawn by summary_card.view

    # the card's clicks go to summary_card (with start_summary), never the notice's code; no expiry
    kind, text = asyncio.run(calls.card_action(card, "save", "aad-karthi", "Karthi", None, inputs={"x": 1}))
    assert (kind, text) == ("message", "done")
    [act] = card_mod.actions
    assert act["verb"] == "save" and act["inputs"] == {"x": 1} and act["start"] == calls.start_summary
    assert act["out"] is calls.cards
    assert calls.expire_card(card) is None
    assert "call_summary" in json.dumps(calls.card_view(card))


def test_rejoin_within_wait_one_summary_part_two_after(meter, fakes):
    summary, _ = fakes
    calls, clock = summary_calls(meter)

    async def scenario():
        first = await one_call(calls)
        seen = []
        second = await one_call(calls, during=lambda call: seen.append(parts(calls)[0]["due_utc"]))
        assert seen == [None]                                   # a rejoin stops the count-down
        [part] = parts(calls)
        assert part["rows"] == [first.row_id, second.row_id] and part["due_utc"]
        clock.shift = 61
        await loop_for(calls, lambda: of_kind(calls, "call_summary"))
        third = await one_call(calls, at="2026-12-07T02:00:00Z")   # after the summary: part 2, the new lines only
        p1, p2 = parts(calls)
        assert p1["state"] == "posted" and p2["state"] == "waiting" and p2["part"] == 2
        assert p2["rows"] == [third.row_id] and p2["from_utc"] == "2026-12-07T02:00:00Z"
        clock.shift = 122
        await loop_for(calls, lambda: len(of_kind(calls, "call_summary")) == 2)
        return first, second, third

    first, second, third = asyncio.run(scenario())
    assert summary.gathered == [([first.row_id, second.row_id], None), ([third.row_id], "2026-12-07T02:00:00Z")]
    assert [p["state"] for p in parts(calls)] == ["posted", "posted"]
    assert [c["data"]["from_utc"] for c in of_kind(calls, "call_summary")] == [None, "2026-12-07T02:00:00Z"]


def test_failure_retries_then_try_again_card(meter, fakes):
    summary, _ = fakes
    summary.results = [{"error": "failed"}, {"error": "timeout"}]
    calls, clock = summary_calls(meter, summary_wait_s=0, summary_retries=1, summary_retry_s=30)

    async def scenario():
        await one_call(calls)
        await loop_for(calls, lambda: summary.made)
        [part] = parts(calls)
        assert part["state"] == "waiting" and part["attempts"] == 1 and part["due_utc"] > iso(clock.now())
        assert not of_kind(calls, "call_short")                 # tried again later, nothing in the chat yet
        clock.shift = 31
        await loop_for(calls, lambda: parts(calls)[0]["state"] == "failed")
        [short] = of_kind(calls, "call_short")
        assert short["data"] == {"summary_id": part["id"], "reason": "failed", "made_by_name": "", "made": False}
        assert parts(calls)[0]["short_card_id"] == short["id"] and parts(calls)[0]["attempts"] == 2
        # Try again (summary_card claims the part, then starts it): this time the AI answers
        assert summaries.claim(calls.meetings, part["id"], ("short", "failed"), "Karthi")
        calls.start_summary(part["id"], force=True)
        await until(lambda: not calls.summarising)
        return part, short

    part, short = asyncio.run(scenario())
    assert len(summary.made) == 3 and len(of_kind(calls, "call_summary")) == 1
    assert parts(calls)[0]["state"] == "posted"
    [short] = of_kind(calls, "call_short")
    assert short["data"]["made_by_name"] == "Karthi" and short["data"]["made"]   # "Made by Karthi, see below."
    assert calls.cards.updated[-1][0] == short["message_id"]


def test_short_call_short_card_then_make_anyway(meter, fakes):
    summary, _ = fakes
    summary.kind = "short"
    calls, clock = summary_calls(meter, summary_wait_s=0)

    async def scenario():
        await one_call(calls)
        await loop_for(calls, lambda: parts(calls)[0]["state"] == "short")
        assert summary.made == []                               # no AI for a short call
        [part] = parts(calls)
        assert summaries.claim(calls.meetings, part["id"], ("short", "failed"), "Prince")
        calls.start_summary(part["id"], force=True)             # Make one anyway: kind_of is skipped
        await until(lambda: not calls.summarising)

    asyncio.run(scenario())
    [short] = of_kind(calls, "call_short")
    assert short["data"]["reason"] == "short" and short["data"]["made_by_name"] == "Prince" and short["data"]["made"]
    assert len(of_kind(calls, "call_summary")) == 1 and parts(calls)[0]["state"] == "posted"
    assert calls.expire_card(short) is None


def test_finish_does_not_cancel_summary_task(meter, fakes):
    summary, _ = fakes
    calls, clock = summary_calls(meter, summary_wait_s=0)

    async def scenario():
        summary.gate = asyncio.Event()                          # (made inside the test's event loop)
        await one_call(calls)
        for p in summaries.claim_due(calls.meetings, iso(clock.now())):
            calls.start_summary(p["id"])
        await until(lambda: summary.made)                      # the AI is busy with the first call's summary ...
        [task] = list(calls.summarising)
        await one_call(calls, at="2026-12-07T01:20:00Z")       # ... while another call of the meeting starts and ends
        assert not task.done()
        summary.gate.set()
        await until(lambda: not calls.summarising)
        return task

    task = asyncio.run(scenario())
    assert not task.cancelled()
    p1, p2 = parts(calls)
    assert p1["state"] == "posted" and len(of_kind(calls, "call_summary")) == 1
    assert p2["state"] == "waiting" and p2["part"] == 2         # the second call waits for its own part


def test_summary_off_posts_nothing(meter, fakes):
    summary, _ = fakes
    calls, clock = summary_calls(meter, summary=False, summary_wait_s=0)

    async def scenario():
        await one_call(calls)
        await loop_for(calls, seconds=0.1)

    asyncio.run(scenario())
    assert calls.meetings.execute("SELECT count(*) FROM call_summaries").fetchone()[0] == 0
    assert summary.made == [] and summary.gathered == []
    assert not of_kind(calls, "call_summary") and not of_kind(calls, "call_short")
    assert len(calls.cards.posted) == 1                          # only the notice


def test_real_summary_card_is_posted_and_made_by_shown(meter, fakes, monkeypatch):
    """The same flow with the real card (max/calls/summary_card.py): the summary card is drawn and posted; a short
    card's Make one anyway ends in "Made by ..."."""
    monkeypatch.delitem(sys.modules, "max.calls.summary_card")
    summary, _ = fakes
    summary.kind = "short"
    calls, clock = summary_calls(meter, summary_wait_s=0)

    async def scenario():
        await one_call(calls)
        await loop_for(calls, lambda: parts(calls)[0]["state"] == "short")
        [short] = of_kind(calls, "call_short")
        kind, _ = await calls.card_action(short, "make", "aad-karthi", "Karthi", None)
        assert kind == "card"
        await until(lambda: not calls.summarising)

    asyncio.run(scenario())
    [card] = of_kind(calls, "call_summary")
    posted = json.dumps(calls.cards.posted, ensure_ascii=False)
    assert "AI summary" in posted and "blue banner" in posted and card["message_id"]
    assert "Made by Karthi" in json.dumps(calls.cards.last(), ensure_ascii=False)
    assert parts(calls)[0]["state"] == "posted"
