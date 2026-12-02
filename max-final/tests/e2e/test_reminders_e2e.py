"""
Step 8a end to end: a reminder, two real programs + the browser (AI: tests/e2e/fake_ai.py).
"@Max remind me in 1 hour to call Northwind" in a channel -> Max reads the time back with the time zone -> time travel
+1 hour (the simulator and Max share the clock) -> the reminder arrives in Karthi's 1:1 chat with Max, with Later.
"""

import re

from playwright.sync_api import expect

from tests.e2e.conftest import messages, open_as
from tests.e2e.test_live_updates_e2e import ready  # noqa: F401 (the fixture)

LONG = 30_000


def test_remind_me_in_one_hour_then_time_travel(browser, ready):
    channel = open_as(browser, ready, "karthi", "channel=pp-pricing")
    channel.get_by_test_id("post-box").fill("@Max remind me in 1 hour to call Northwind")
    channel.get_by_test_id("post-send").click()
    readback = messages(channel, "max").filter(has_text="call Northwind").last
    expect(readback).to_be_visible(timeout=LONG)
    expect(readback).to_contain_text(re.compile(r"Reminder #\d+ set: (Today|Tomorrow) \d\d:\d\d \(Tokyo\)"))
    channel.close()

    chat = open_as(browser, ready, "karthi", "view=chat&chat=max-karthi")
    expect(messages(chat, "max").filter(has_text="Reminder: call Northwind")).to_have_count(0)   # not yet
    chat.get_by_test_id("time-travel").click()
    chat.get_by_test_id("time-plus-hour").click()
    expect(chat.get_by_test_id("time-travel")).to_contain_text("+1.0 h", timeout=LONG)
    reminder = messages(chat, "max").filter(has_text="Reminder: call Northwind").last
    expect(reminder).to_be_visible(timeout=LONG)
    reminder.get_by_role("button", name="Later").click()
    reminder.get_by_role("button", name="In 1 hour").click()
    expect(reminder).to_contain_text(re.compile(r"Moved to (Today|Tomorrow) \d\d:\d\d \(Tokyo\)"), timeout=LONG)
    chat.close()
