"""
Step 6b end to end (two real programs + the browser; AI: tests/e2e/fake_ai.py):
- Max asks before posting into another channel: the approval card in the asker's chat, Approve → the post appears
  in that channel and the card becomes the record.
- Follow-ups without @Max: the same person's next question is answered; once someone else writes, Max is quiet.
"""

import time

import httpx
from playwright.sync_api import expect

from tests.e2e.conftest import messages, open_as
from tests.e2e.test_live_updates_e2e import ready, wait_until  # noqa: F401 (the fixture)

LONG = 30_000


def test_approval_then_the_post_appears_in_the_other_channel(browser, ready):
    page = open_as(browser, ready, "rachitaa", "view=chat&chat=max-rachitaa")
    page.get_by_test_id("chat-box").fill("Find the Northwind order sheet and post it in Sales General")
    page.get_by_test_id("chat-send").click()
    card = messages(page, "max").filter(has_text="Post this in Sales > General?").last
    expect(card).to_be_visible(timeout=LONG)
    expect(card.get_by_role("button", name="Approve and post")).to_be_visible(timeout=LONG)
    card.get_by_role("button", name="Approve and post").click()
    expect(messages(page, "max").filter(has_text="Posted in Sales > General").last).to_be_visible(timeout=LONG)
    sales = open_as(browser, ready, "rachitaa", "channel=sa-general")
    expect(messages(sales, "max").filter(has_text="Posted by Max for Rachitaa").last).to_be_visible(timeout=LONG)
    page.close(), sales.close()


def chat(sim, who, text):
    r = httpx.post(f"{sim}/api/messages", json={"as": who, "kind": "chat", "where": "sync", "text": text,
                                                 "mentions": ["max"] if "@Max" in text else []})
    r.raise_for_status()
    return r.json()


def max_after(sim, msg_id):
    msgs = httpx.get(f"{sim}/api/chats/sync/messages", params={"as": "praga"}).json()
    return [m for m in msgs if m["author"] == "max" and int(m["id"]) > int(msg_id)]


def test_follow_ups_without_at_max_and_quiet_when_people_talk(ready):
    q = chat(ready, "praga", "@Max what's the launch date?")
    assert wait_until(lambda: max_after(ready, q["id"]), 60), "no answer to the @Max question"
    follow = chat(ready, "praga", "and who decided that?")                    # no @Max: a follow-up
    assert wait_until(lambda: max_after(ready, follow["id"]), 60), "the follow-up was not answered"
    other = chat(ready, "prince", "lunch at 12?")                           # someone else joins: Max steps back
    time.sleep(4)
    assert max_after(ready, other["id"]) == []
    again = chat(ready, "praga", "and the GPU supplier?")                   # closed now: quiet until @Max
    time.sleep(4)
    assert max_after(ready, again["id"]) == []
