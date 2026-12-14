"""
Step 8 round 2 end to end: two real programs + the browser (AI: tests/e2e/fake_ai.py).
"@Max make a dated plan" in a channel -> Approve all -> a task for Rachitaa due the Tuesday after next Monday -> time
travel to next Monday 09:00 (the day before it is due) -> the chase arrives in Rachitaa's 1:1 chat ("why" line first,
Done / New date / Blocked, Stop these) -> she presses Done -> the plan card in the channel updates -> the weekly digest
is in the channel (Monday 09:00), naming the task, never the person.
"""

from playwright.sync_api import expect

from tests.e2e.conftest import messages, open_as
from tests.e2e.test_live_updates_e2e import ready  # noqa: F401 (the fixture)

LONG = 45_000


def max_card(page, text):
    return messages(page, "max").filter(has_text=text).last


def test_chase_the_day_before_done_updates_the_plan_card_and_the_monday_digest(browser, ready):
    prince = open_as(browser, ready, "prince", "channel=pp-models")
    prince.get_by_test_id("post-box").fill("@Max make a dated plan")
    prince.get_by_test_id("post-send").click()
    approval = max_card(prince, "Make the plan")
    expect(approval.get_by_role("button", name="Approve all")).to_be_visible(timeout=LONG)
    approval.get_by_role("button", name="Approve all").click()
    expect(max_card(prince, "📅 Dated plan")).to_contain_text("0 of 1 done", timeout=LONG)

    chat = open_as(browser, ready, "rachitaa", "view=chat&chat=max-rachitaa")
    expect(messages(chat, "max").filter(has_text="You're getting this because")).to_have_count(0)   # not yet
    chat.get_by_test_id("time-travel").click()
    chat.get_by_test_id("time-monday").click()
    chase = max_card(chat, "You're getting this because")
    expect(chase).to_be_visible(timeout=LONG)
    expect(chase).to_contain_text("Banner draft")
    expect(chase).to_contain_text("due tomorrow")
    expect(chase.get_by_role("button", name="Stop these")).to_be_visible()
    chase.get_by_role("button", name="Done").click()
    expect(max_card(chat, "You're getting this because")).to_contain_text("done, thanks!", timeout=LONG)

    expect(max_card(prince, "📅 Dated plan")).to_contain_text("1 of 1 done", timeout=LONG)    # the plan card, in place
    digest = max_card(prince, "Weekly digest")
    expect(digest).to_be_visible(timeout=LONG)
    expect(digest).to_contain_text("Banner draft")
    expect(digest).not_to_contain_text("Rachitaa")                    # the task, never the person
    chat.close(), prince.close()
