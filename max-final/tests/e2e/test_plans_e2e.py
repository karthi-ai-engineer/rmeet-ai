"""
Step 8 (lane B) end to end: two real programs + the browser (AI: tests/e2e/fake_ai.py).
- "@Max make a plan from this" → the batch approval card (only the asker approves; an owner outside the channel is
  warned about) → Approve all → the living plan card → the owner presses Done → the same card updates in place for
  everyone; the Plans tab shows the plan.
- A decision said to Max is logged (who decided: from the message), then "what have we decided about …?" finds it.
"""

from playwright.sync_api import expect

from tests.e2e.conftest import messages, open_as
from tests.e2e.test_live_updates_e2e import ready  # noqa: F401 (the fixture)

LONG = 30_000


def max_card(page, text):
    return messages(page, "max").filter(has_text=text).last


def test_make_a_plan_approve_done_and_the_card_updates_in_place(browser, ready):
    prince = open_as(browser, ready, "prince", "channel=pp-models")
    prince.get_by_test_id("post-box").fill("@Max make a plan from this")
    prince.get_by_test_id("post-send").click()
    approval = max_card(prince, "Make the plan")
    expect(approval.get_by_role("button", name="Approve all")).to_be_visible(timeout=LONG)
    expect(approval).to_contain_text("Praga isn't in Product Planning > New models")
    rachitaa = open_as(browser, ready, "rachitaa", "channel=pp-models")
    expect(max_card(rachitaa, "Make the plan").get_by_role("button", name="Approve all")).to_have_count(0)
    approval.get_by_role("button", name="Approve all").click()
    expect(max_card(prince, "📅 Launch plan")).to_be_visible(timeout=LONG)
    plan = max_card(rachitaa, "📅 Launch plan")
    expect(plan.get_by_role("button", name="Done")).to_have_count(1, timeout=LONG)     # only her own item
    expect(max_card(prince, "📅 Launch plan").get_by_role("button", name="Done")).to_have_count(0)
    plan.get_by_role("button", name="Done").click()
    expect(max_card(rachitaa, "📅 Launch plan")).to_contain_text("1 of 2 done", timeout=LONG)
    expect(max_card(prince, "📅 Launch plan")).to_contain_text("1 of 2 done", timeout=LONG)   # everyone, in place
    expect(messages(prince, "max").filter(has_text="📅 Launch plan")).to_have_count(1)
    rachitaa.get_by_role("tab", name="Plans").click()
    launch = rachitaa.get_by_test_id("plan").filter(has_text="Launch plan")    # other e2e runs may add plans here
    expect(launch).to_be_visible(timeout=LONG)
    expect(launch.get_by_test_id("plan-task")).to_have_count(2)
    prince.close(), rachitaa.close()


def test_a_decision_said_to_max_is_logged_and_found(browser, ready):
    page = open_as(browser, ready, "rachitaa", "channel=pp-models")
    page.get_by_test_id("post-box").fill("@Max we decided: the launch post goes out on Monday")
    page.get_by_test_id("post-send").click()
    expect(max_card(page, "Recorded as a decision")).to_be_visible(timeout=LONG)
    expect(max_card(page, "Recorded as a decision")).to_contain_text("said by Rachitaa")
    page.get_by_test_id("post-box").fill("@Max what have we decided about the launch post?")
    page.get_by_test_id("post-send").click()
    expect(max_card(page, "Decided: the launch post goes out on Monday")).to_be_visible(timeout=LONG)
    page.close()


def test_a_wrong_decision_is_removed_from_the_plans_tab(browser, ready):
    """Step 10: the person who said it removes a wrong decision (confirm first); it is gone from the log."""
    page = open_as(browser, ready, "rachitaa", "channel=pp-models")
    page.get_by_test_id("post-box").fill("@Max we decided: the price sheet goes out on Friday")
    page.get_by_test_id("post-send").click()
    expect(max_card(page, "Recorded as a decision")).to_be_visible(timeout=LONG)
    page.get_by_role("tab", name="Plans").click()
    row = page.get_by_test_id("decision").filter(has_text="price sheet goes out on Friday")
    expect(row).to_have_count(1, timeout=LONG)
    row.get_by_test_id("decision-remove").click()
    row.get_by_test_id("cancel-remove").click()                         # changed her mind: still there
    expect(row).to_have_count(1)
    row.get_by_test_id("decision-remove").click()
    row.get_by_test_id("confirm-remove").click()
    expect(page.get_by_test_id("decision").filter(has_text="price sheet goes out on Friday")).to_have_count(
        0, timeout=LONG)
    page.close()
