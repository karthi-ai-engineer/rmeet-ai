"""
Step 6a end to end: Max's cards with Universal Actions, two real programs + the browser (AI: tests/e2e/fake_ai.py).
- A long task shows "Working on it" + Stop; the asker and the team's owner see Stop, others see the card without it;
  Stop ends the run and everyone sees "Stopped by …".
- A task bigger than its budget shows "This is bigger than expected" + Continue; Continue finishes it in the card.
"""

import re

from playwright.sync_api import expect

from tests.e2e.conftest import messages, open_as
from tests.e2e.test_live_updates_e2e import ready  # noqa: F401 (the fixture)

LONG = 30_000


def max_card(page, text):
    return messages(page, "max").filter(has_text=text).last


def test_working_card_stop_by_the_team_owner(browser, ready):
    rachitaa = open_as(browser, ready, "rachitaa", "channel=pp-pricing")
    prince = open_as(browser, ready, "prince", "channel=pp-pricing")      # owner of Product Planning
    karthi = open_as(browser, ready, "karthi", "channel=pp-pricing")      # a member, not an owner
    rachitaa.get_by_test_id("post-box").fill("@Max go through the pricing threads slowly")
    rachitaa.get_by_test_id("post-send").click()
    for page in (rachitaa, prince, karthi):
        expect(max_card(page, "Working on it")).to_be_visible(timeout=LONG)
    expect(max_card(rachitaa, "Working on it").get_by_role("button", name="Stop")).to_be_visible(timeout=LONG)
    expect(max_card(prince, "Working on it").get_by_role("button", name="Stop")).to_be_visible(timeout=LONG)
    expect(max_card(karthi, "Working on it").get_by_role("button", name="Stop")).to_have_count(0)
    max_card(prince, "Working on it").get_by_role("button", name="Stop").click()
    for page in (rachitaa, prince, karthi):
        expect(max_card(page, "Stopped by Prince")).to_be_visible(timeout=LONG)
    expect(max_card(karthi, "Stopped by Prince")).to_contain_text("Nothing was posted or sent")
    rachitaa.wait_for_timeout(8000)                                      # the AI's slow turn ends: nothing comes
    expect(messages(rachitaa, "max").filter(has_text=re.compile("Here is what I found|couldn't find"))).to_have_count(0)
    for page in (rachitaa, prince, karthi):
        page.close()


def test_continue_card_and_continue(browser, ready):
    page = open_as(browser, ready, "praga", "view=chat&chat=max-praga")
    page.get_by_test_id("chat-box").fill("Summarise everything about the GPU suppliers")
    page.get_by_test_id("chat-send").click()
    card = max_card(page, "bigger than expected")
    expect(card).to_be_visible(timeout=LONG)
    expect(card).to_contain_text("read the first 10 threads")
    card.get_by_role("button", name="Continue").click()
    expect(max_card(page, "Done: I went through everything")).to_be_visible(timeout=LONG)
    expect(messages(page, "max").filter(has_text="bigger than expected")).to_have_count(0)   # the card became the answer
    page.close()


def test_stop_here_posts_what_max_has(browser, ready):
    page = open_as(browser, ready, "prince", "view=chat&chat=max-prince")
    page.get_by_test_id("chat-box").fill("Check everything in the launch plan")
    page.get_by_test_id("chat-send").click()
    card = max_card(page, "bigger than expected")
    expect(card).to_be_visible(timeout=LONG)
    card.get_by_role("button", name="Stop here, post what you have").click()
    expect(max_card(page, "Here is what I have so far")).to_be_visible(timeout=LONG)
    page.close()
