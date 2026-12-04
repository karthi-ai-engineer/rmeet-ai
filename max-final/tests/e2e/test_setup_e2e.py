"""
Step 10 end to end: two real programs + the browser (AI: tests/e2e/fake_ai.py).
- Prince (owner of Max's home team) walks the Setup wizard, changes one thing on each screen, sees it all on Review;
  Max has the new values at once (no restart).
- Rachitaa (owner of Sales only) sees only the Places step with her own team's places and her group chat; Max
  refuses her if she tries a team-wide setting anyway.
Every test starts from Reset world, which also resets setup (places, change log, the setup settings).
"""

import httpx
from playwright.sync_api import expect

from tests.e2e.conftest import open_as
from tests.e2e.test_live_updates_e2e import ready  # noqa: F401 (the fixture)

LONG = 30_000


def setup_as(sim: str, person: str) -> dict:
    r = httpx.get(f"{sim}/api/max/setup", params={"as": person}, timeout=30)
    r.raise_for_status()
    return r.json()


def save(page):
    page.get_by_test_id("save-continue").click()
    expect(page.get_by_test_id("setup-saved")).to_be_visible(timeout=LONG)


def test_team_lead_sets_up_max_and_it_applies_at_once(browser, ready):
    page = open_as(browser, ready, "prince", "view=max&mtab=setup")
    expect(page.get_by_test_id("setup-step")).to_have_count(6, timeout=LONG)

    # 1. Places: Pricing off (Max forgets what he read there)
    pricing = page.get_by_test_id("place-row").filter(has_text="Pricing")
    expect(pricing).to_have_count(1)
    expect(page.get_by_test_id("place-row").filter(has_text="Budget")).to_have_count(1)      # private, he is in it
    pricing.get_by_test_id("place-switch").click()
    save(page)

    # 2. Approvals: posting elsewhere needs the team lead
    expect(page.get_by_test_id("approval-fixed")).to_have_count(2)                 # email, meetings: asker only
    page.locator('[data-testid="approval-choice"][data-action="post_elsewhere"]').get_by_role(
        "radio").nth(1).check()                                                    # asker / lead / either
    save(page)

    # 3. Working hours: the nightly check moves to 03:00
    page.locator('[data-testid="time-field"][data-field="nightly_check_at"]').fill("03:00")
    save(page)

    # 4. Limits: a good value is saved (the box itself stops values below its minimum; Max refuses them too)
    box = page.get_by_test_id("limit-field").first
    field = box.get_attribute("data-field")
    bad = httpx.post(f"{ready}/api/max/setup/limits", json={"as": "prince", "version": setup_as(ready, "prince")["version"],
                                                            "changes": {field: -5}}, timeout=30)
    assert bad.status_code == 400 and field in bad.json()["fields"]
    box.fill("3")
    box.press("Tab")                                                       # the box takes its value when left
    save(page)

    # 5. Style: emoji off
    page.locator('[data-testid="style-field"][data-field="emoji"]').click()
    save(page)

    # 6. Review: every screen, and the change log names what changed
    expect(page.get_by_test_id("review-row")).to_have_count(5)
    expect(page.get_by_test_id("setup-change").filter(has_text="03:00")).to_have_count(1, timeout=LONG)

    s = setup_as(ready, "prince")                                                  # Max has it at once
    assert s["time"]["nightly_check_at"] == "03:00"
    assert s["style"]["emoji"] is False
    assert s["approvals"]["post_elsewhere"] == "lead"
    assert next(p for p in s["places"] if p["name"].endswith("Pricing"))["reading"] is False
    page.close()


def test_a_team_owner_changes_only_their_own_places(browser, ready):
    page = open_as(browser, ready, "rachitaa", "view=max&mtab=setup")
    expect(page.get_by_test_id("setup-step")).to_have_count(1, timeout=LONG)        # Places only
    rows = page.get_by_test_id("place-row")
    expect(rows.filter(has_text="Big accounts")).to_have_count(1)                   # her team
    expect(rows.filter(has_text="New model sync")).to_have_count(1)                 # her group chat
    expect(rows.filter(has_text="Budget")).to_have_count(0)                         # a private channel she isn't in
    s = setup_as(ready, "rachitaa")
    assert s["viewer"]["role"] != "admin" and s["limits"] is None
    r = httpx.post(f"{ready}/api/max/setup/limits", json={"as": "rachitaa", "version": s["version"],
                                                          "changes": {"search.max_searches_per_question": 9}},
                   timeout=30)
    assert r.status_code == 403                                                     # Max checks, not just the page
    page.close()
