"""
Step 9d end to end: two real programs + the browser (AI: tests/e2e/fake_ai.py).
Prince, in his chat with Max: "set up 30 min with Praga and Rachitaa next week about the price list" -> the card with
3 times (only Prince sees the buttons) -> he picks one -> ONE Teams meeting in all three calendars, marked as Max's,
with a join link; the card becomes the record and Max confirms. Then "cancel the meeting about the price list because
…" -> the cancel card with the reason -> Cancel meeting -> cancelled for everyone.
"""

import re

import httpx
from playwright.sync_api import expect

from tests.e2e.conftest import messages, open_as
from tests.e2e.test_live_updates_e2e import ready, wait_until  # noqa: F401 (the fixture)

LONG = 30_000


def max_card(page, text):
    return messages(page, "max").filter(has_text=text).last


def price_list(sim, who):
    return [e for e in httpx.get(f"{sim}/api/calendar", params={"as": who}, timeout=30).json()
            if e["subject"] == "Price list"]


def test_book_then_cancel_a_meeting(browser, ready):
    chat = open_as(browser, ready, "prince", "view=chat&chat=max-prince")
    chat.get_by_test_id("chat-box").fill("Set up 30 min with Praga and Rachitaa next week about the price list")
    chat.get_by_test_id("chat-send").click()
    card = max_card(chat, "Book this meeting?")
    expect(card).to_be_visible(timeout=LONG)
    expect(card).to_contain_text("Prince, Praga, Rachitaa")
    expect(card).to_contain_text("JST")
    times = card.get_by_role("button", name=re.compile(r"^(Mon|Tue|Wed|Thu|Fri) \d+ \w+ \d\d:\d\d$"))
    expect(times).to_have_count(3, timeout=LONG)
    expect(card.get_by_role("button", name="Other time")).to_be_visible()
    times.first.click()
    expect(max_card(chat, "Meeting booked")).to_contain_text("invites sent from Prince's calendar", timeout=LONG)
    expect(messages(chat, "max").filter(has_text="Booked (approved by Prince)").last).to_be_visible(timeout=LONG)

    found = {who: price_list(ready, who) for who in ("prince", "praga", "rachitaa")}
    assert all(len(evs) == 1 for evs in found.values()), found
    for evs in found.values():
        assert evs[0]["by_max"] and evs[0]["online"] and evs[0]["join_url"].startswith("https://teams.microsoft.com/")
        assert not evs[0]["cancelled"] and evs[0]["agenda"] == ["price list"]
    assert found["prince"][0]["is_organizer"] and found["praga"][0]["start"] == found["prince"][0]["start"]

    chat.get_by_test_id("chat-box").fill("Cancel the meeting about the price list because the list is final now")
    chat.get_by_test_id("chat-send").click()
    cancel = max_card(chat, "Cancel this meeting?")
    expect(cancel).to_contain_text("the list is final now", timeout=LONG)
    cancel.get_by_role("button", name="Cancel meeting").click()
    expect(max_card(chat, "Meeting cancelled")).to_be_visible(timeout=LONG)
    assert wait_until(lambda: all(e["cancelled"] for who in ("praga", "rachitaa") for e in price_list(ready, who))
                      or None, 30), "not cancelled for everyone"
    chat.close()


def test_deny_books_nothing(browser, ready):
    chat = open_as(browser, ready, "rachitaa", "view=chat&chat=max-rachitaa")
    chat.get_by_test_id("chat-box").fill("Set up 30 min with Praga next week about the Kestrel quotes")
    chat.get_by_test_id("chat-send").click()
    card = max_card(chat, "Book this meeting?")
    expect(card.get_by_role("button", name=re.compile(r"^(Mon|Tue|Wed|Thu|Fri) \d+ \w+ \d\d:\d\d$"))).to_have_count(
        3, timeout=LONG)
    card.get_by_role("button", name="Deny").click()
    expect(max_card(chat, "Not booked")).to_contain_text("Nothing was booked.", timeout=LONG)
    chat.close()
