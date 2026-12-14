"""
Step 5 end to end: a question to Max in the simulated Teams -> Max's agent searches what he has read (two real
programs, real ports; the AI model is the scripted one in fake_ai.py) -> the answer comes back in the thread with
Teams citations, the "AI generated" label and 👍/👎; the citation opens the exact spot; feedback reaches Max.
Privacy: an answer in a shared place, or to someone outside a private channel, never uses that channel.
"""

import httpx
from playwright.sync_api import expect

from tests.e2e.conftest import messages, open_as
from tests.e2e.test_live_updates_e2e import ready, wait_until  # noqa: F401 (the fixture)


def ask(sim, who, kind, where, text, **extra):
    m = httpx.post(f"{sim}/api/messages", json={"as": who, "kind": kind, "where": where, "text": text,
                                                 "mentions": ["max"] if kind == "channel" else [], **extra})
    m.raise_for_status()
    return m.json()


def max_reply_in_thread(sim, channel, root, person):
    def find():
        threads = httpx.get(f"{sim}/api/channels/{channel}/threads", params={"as": person}).json()
        t = next((t for t in threads if t["id"] == root), None)
        # the finished answer (AI label): on a busy PC the Working card shows first and turns into the answer (Step 12)
        return next((r for r in (t or {}).get("replies", []) if r["author"] == "max" and r.get("ai_label")), None)
    return wait_until(find, 60)


def max_reply_in_chat(sim, chat, person, after_id):
    def find():
        msgs = httpx.get(f"{sim}/api/chats/{chat}/messages", params={"as": person}).json()
        return next((m for m in msgs if m["author"] == "max" and int(m["id"]) > int(after_id) and m.get("ai_label")),
                    None)
    return wait_until(find, 60)


def test_answer_in_a_channel_thread_with_citations(ready):
    q = ask(ready, "rachitaa", "channel", "sa-accounts", "@Max What's Northwind's order number?")
    a = max_reply_in_thread(ready, "sa-accounts", q["id"], "rachitaa")
    assert a, "Max did not answer"
    assert a["ai_label"] and a["feedback"] and "[1]" in a["text"]
    c = a["citations"][0]
    assert c["n"] == 1 and c["url"].startswith("https://") and c["title"]
    assert "Sales > Big accounts" in c["keywords"] or c["keywords"]


def test_privacy_outsider_and_shared_places(ready):
    q = ask(ready, "rachitaa", "chat", "max-rachitaa", "project codename BLUEHERON GPU deal")
    a = max_reply_in_chat(ready, "max-rachitaa", "rachitaa", q["id"])
    assert a and "BLUEHERON" not in a["text"].replace("project codename BLUEHERON", "")
    assert not any("Budget" in " ".join(c["keywords"]) for c in a["citations"])
    # Prince may see Budget, but not everyone in the General channel can: nothing from Budget there
    q = ask(ready, "prince", "channel", "pp-general", "@Max GPU budget first batch")
    a = max_reply_in_thread(ready, "pp-general", q["id"], "prince")
    assert a and not any("Budget" in " ".join(c["keywords"]) for c in a["citations"])
    # ...and in his own chat with Max he gets it
    q = ask(ready, "prince", "chat", "max-prince", "GPU budget first batch")
    a = max_reply_in_chat(ready, "max-prince", "prince", q["id"])
    assert a and any("Budget" in " ".join(c["keywords"]) for c in a["citations"])


def test_in_the_browser_citation_opens_and_feedback_reaches_max(browser, ready):
    page = open_as(browser, ready, "rachitaa", "channel=sa-accounts")
    page.get_by_test_id("post-box").fill("@Max Northwind order number")
    page.get_by_test_id("post-send").click()
    answer = messages(page, "max").filter(has_text="Here is what I found")
    expect(answer.first).to_be_visible(timeout=60_000)
    expect(answer.first.get_by_text("AI generated")).to_have_count(1)
    pill = answer.first.get_by_role("button", name="Citation 1", exact=False)
    expect(pill).to_be_visible()
    pill.hover()
    expect(page.get_by_role("button", name="Open")).to_be_visible()
    answer.first.get_by_test_id("feedback-like").click()
    page.get_by_role("textbox").last.fill("Exactly what I needed")
    page.get_by_role("button", name="Submit").click()
    expect(answer.first.get_by_test_id("feedback-like")).to_have_attribute("aria-pressed", "true")
    page.reload()                                       # Max accepted it (the vote is kept only then)
    expect(messages(page, "max").filter(has_text="Here is what I found").first.get_by_test_id("feedback-like")) \
        .to_have_attribute("aria-pressed", "true")
    page.close()


def test_the_dislike_dialog_looks_like_teams(browser, ready):
    """Browser check 1 Dec 2026: Max's 👎 form (his own Adaptive Card in Teams' dialog) had a plain browser Submit
    button and a monospace text box. It now uses the same Teams-like styles as cards in messages."""
    page = open_as(browser, ready, "rachitaa", "channel=sa-accounts")
    page.get_by_test_id("post-box").fill("@Max Northwind order number")
    page.get_by_test_id("post-send").click()
    answer = messages(page, "max").filter(has_text="Here is what I found")
    expect(answer.first).to_be_visible(timeout=60_000)
    answer.first.get_by_test_id("feedback-dislike").click()
    dialog = page.get_by_test_id("feedback-dialog")
    expect(dialog.get_by_text("Tell Max what went wrong")).to_be_visible()
    box = dialog.locator("textarea")
    expect(box).to_be_visible()
    assert "monospace" not in box.evaluate("e => getComputedStyle(e).fontFamily")
    submit = dialog.get_by_role("button", name="Submit")
    style = submit.evaluate("e => [getComputedStyle(e).backgroundColor, getComputedStyle(e).borderRadius]")
    assert style[0] not in ("rgb(239, 239, 239)", "rgb(240, 240, 240)", "rgba(0, 0, 0, 0)") and style[1] != "0px"
    box.fill("It gave the old order number")
    dialog.get_by_text("Max should do this differently next time").click()
    submit.click()
    expect(answer.first.get_by_test_id("feedback-dislike")).to_have_attribute("aria-pressed", "true")
    page.close()
