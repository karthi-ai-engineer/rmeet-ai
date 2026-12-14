"""
Step 9c end to end (two real programs + the browser; AI: tests/e2e/fake_ai.py):
Prince asks Max in his 1:1 chat to email Praga -> the approval card shows the exact email (From Prince, To Praga,
"Written with Max") -> Approve and send -> the card becomes "Handed to Outlook" -> the email is in Praga's Inbox and
Prince's Sent Items, marked as written with Max, and nothing went outside the company.
"""

import httpx
from playwright.sync_api import expect

from tests.e2e.conftest import messages, open_as
from tests.e2e.test_live_updates_e2e import ready, wait_until  # noqa: F401 (the fixture)

LONG = 30_000


def mail(sim, who, folder="inbox"):
    return httpx.get(f"{sim}/api/mail", params={"as": who, "folder": folder}, timeout=30).json()


def test_email_praga_approve_and_it_is_in_her_inbox(browser, ready):
    before = len(mail(ready, "praga"))
    page = open_as(browser, ready, "prince", "view=chat&chat=max-prince")
    page.get_by_test_id("chat-box").fill("email Praga the launch date moved")
    page.get_by_test_id("chat-send").click()
    card = messages(page, "max").filter(has_text="Send this email?").last
    expect(card).to_be_visible(timeout=LONG)
    expect(card).to_contain_text("praga@thirdwave.example")
    expect(card).to_contain_text("Written with Max")
    expect(card.get_by_role("button", name="Approve and send")).to_be_visible(timeout=LONG)
    card.get_by_role("button", name="Approve and send").click()
    expect(messages(page, "max").filter(has_text="Handed to Outlook").first).to_be_visible(timeout=LONG)
    assert wait_until(lambda: len(mail(ready, "praga")) == before + 1, 30), "the email never reached Praga"
    got = mail(ready, "praga")[0]
    assert got["subject"] == "The launch date moved" and got["written_with_max"] and got["approved_by"] == "Prince"
    assert got["from"]["address"] == "prince@thirdwave.example" and "Written with Max" in got["body"]
    assert mail(ready, "prince", "sent")[0]["subject"] == "The launch date moved"
    assert httpx.get(f"{ready}/api/outbound", timeout=30).json()["count"] == 0
    page.close()
