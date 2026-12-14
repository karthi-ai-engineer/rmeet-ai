"""Step 9e end to end: the meeting brief. Time travel to 16 minutes before Prince's next meeting that gets a brief:
nothing yet; at 15 minutes the brief card appears in its meeting chat ("Starts in 15 min") within a tick; after the
start the same card says "Started · Join now". Two real programs, real ports, the browser shows the card."""

import json
import os
import time
from datetime import datetime, timedelta

import httpx

from tests.e2e.conftest import open_as, pin_clock, FAKE_AI
from tests.e2e.test_live_updates_e2e import ready, wait_until  # noqa: F401 (ready: the fixture)

TICK_S = 75            # one job tick ([jobs] check_every_s = 30) + Graph reads, on a busy PC


def clock_now(sim) -> datetime:
    return datetime.fromisoformat(httpx.get(f"{sim}/api/clock", timeout=30).json()["now"])


def jump(sim, at: datetime) -> None:
    httpx.post(f"{sim}/api/clock", json={"at": at.isoformat()}, timeout=60).raise_for_status()


def next_brief_meeting(sim) -> dict:
    """Prince's next meeting the rules brief: a Teams meeting he organizes, not cancelled or private, nobody from
    outside, an agenda, at least 2 people coming, starting more than 20 minutes from now."""
    now = clock_now(sim)
    for m in sorted(httpx.get(f"{sim}/api/calendar", params={"as": "prince"}, timeout=30).json(),
                    key=lambda m: m["start"]):
        start = datetime.fromisoformat(m["start"].replace("Z", "+00:00"))
        coming = [p for p in m["people"] if p["response"] != "declined"]
        if (start > now + timedelta(minutes=20) and m["online"] and m["is_organizer"] and not m["cancelled"]
                and not m["private"] and m["agenda"] and len(coming) >= 2 and not any(p["outside"] for p in m["people"])):
            return {**m, "start_dt": start, "end_dt": datetime.fromisoformat(m["end"].replace("Z", "+00:00"))}
    raise AssertionError("Prince has no meeting to brief in the next 2 weeks")


def max_cards(sim, chat) -> list[str]:
    msgs = httpx.get(f"{sim}/api/chats/{chat}/messages", params={"as": "prince"}, timeout=30).json()
    return [json.dumps(m, ensure_ascii=False) for m in msgs if m.get("author") == "max"]


def test_the_brief_appears_15_minutes_before_and_counts_down(ready, browser):
    pin_clock(FAKE_AI["clock_file"])  # the pinned world's meetings are still ahead (forward travel only)
    time.sleep(1.5)
    m = next_brief_meeting(ready)
    chat = m["chat_id"]
    assert max_cards(ready, chat) == []

    jump(ready, m["start_dt"] - timedelta(minutes=16))
    time.sleep(5)
    assert max_cards(ready, chat) == [], "no brief 16 minutes before"

    jump(ready, m["start_dt"] - timedelta(minutes=15))
    cards = wait_until(lambda: max_cards(ready, chat), TICK_S)
    assert len(cards) == 1, "the brief appears within a tick"
    assert "Starts in" in cards[0] and m["subject"] in cards[0] and "Join meeting" in cards[0]
    assert m["agenda"][0] in cards[0]

    jump(ready, m["start_dt"] + timedelta(minutes=1))
    started = wait_until(lambda: [c for c in max_cards(ready, chat) if "Join now" in c], TICK_S)
    assert len(started) == 1 and len(max_cards(ready, chat)) == 1, "the same card, edited"
    assert "Started · **Join now**" in started[0] and "Join meeting" in started[0]

    page = open_as(browser, ready, "prince", f"view=chat&chat={chat}")
    page.get_by_text("Join now").first.wait_for()
    page.locator('[data-testid="live-card"][data-refreshed="yes"]').first.wait_for()   # the organizer's own view
    page.get_by_text("No briefs for this series").first.wait_for()
    shots = os.environ.get("E2E_SHOTS")
    if shots:
        page.screenshot(path=os.path.join(shots, "brief-started.png"))
    page.close()
