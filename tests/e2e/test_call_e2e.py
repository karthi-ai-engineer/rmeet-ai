"""Step 12a end to end: Karthi joins a meeting's call on the call page (Edge with a fake, silent mic), Max joins (his
tile pops in, "recording" shows), Prince says "Max, when is the launch?" (the real local voice, streamed on his own
lane) and Max's developer view shows that line, marked for Max. Real programs: the simulator, Max (hearing through
the scripted AI's /audio/transcriptions; "was Max called?" = CALLED for a line with "Max") and the voice server.

Step 12b: the same question is answered: the full answer in the meeting chat first, then Max says one short line
(the page gets say + his voice on lane 0, his face goes speaking, then back to listening). The answer shows in the call
page's own Chat pane (the normal chat view), where people can also type.

Step 13a: Pause / Resume on Max's notice card in the call's Chat pane: paused = Max asleep, a calm banner, nothing heard
(a question asked meanwhile is never answered, not even later); Resume = he listens again and answers.

Step 13b: "Max, note that ..." said in the call -> a decision card in the meeting chat (only the speaker sees Confirm)
-> Confirm -> logged, found later as said in the call. "@Max what did I miss?" typed in the meeting chat -> one short
line there, the summary (with the paused span) in the asker's 1:1 chat with Max.
(No guest test: the simulator puts only company people in a call or a meeting chat; guests are names on an invite.)

These tests have their own browser (fake mic + autoplay), launched from the shared Playwright of the other browser tests.
"""

import json
import os
import re
import time
import wave
from datetime import datetime, timedelta

import httpx
import pytest

from tests.e2e.conftest import TIMEOUT

HEARD_S = 60           # a ceiling: Prince's ~2 s line + 1 s quiet + hearing + "was Max called?"; the full run (Max reading PDFs in the background) is slow
ANSWER_S = 60          # ... + the agent's run (fake AI) + the chat post + the local voice speaking Max's line
SPOKEN = "I found it. The details are in the chat."     # tests/e2e/fake_ai.py: a voice run's SPOKEN: line


@pytest.fixture(scope="module")
def call_browser(browser, tmp_path_factory):
    """Edge with a fake mic that plays silence (so only Prince's lane has speech) and sound allowed without a click."""
    mic = tmp_path_factory.mktemp("call-mic") / "silence.wav"
    with wave.open(str(mic), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16_000)
        w.writeframes(b"\x00\x00" * 16_000 * 3)
    headed = os.environ.get("E2E_HEADED") == "1"
    b = browser.browser_type.launch(channel="msedge", headless=not headed, slow_mo=300 if headed else 0, args=[
        "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
        f"--use-file-for-fake-audio-capture={mic}", "--autoplay-policy=no-user-gesture-required"])
    yield b
    b.close()


def when(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def joinable_meeting(sim: str, people: tuple[str, ...] = ("prince",)) -> dict:
    """Karthi's next Teams meeting with these people (default Prince) in it that is not over; time travel to 5 minutes
    before it if it is further away than [calls] join_early_min (15)."""
    now = when(httpx.get(f"{sim}/api/clock", timeout=30).json()["now"])
    for m in sorted(httpx.get(f"{sim}/api/calendar", params={"as": "karthi"}, timeout=30).json(),
                    key=lambda m: m["start"]):
        if (m["online"] and m["chat_id"] and not m["cancelled"] and when(m["end"]) > now + timedelta(minutes=10)
                and set(people) <= {p["id"] for p in m["people"]}):
            if when(m["start"]) > now + timedelta(minutes=10):
                httpx.post(f"{sim}/api/clock", json={"at": (when(m["start"]) - timedelta(minutes=5)).isoformat()},
                           timeout=60).raise_for_status()
            return m
    raise AssertionError(f"Karthi has no Teams meeting with {', '.join(people)} in the next 2 weeks")


def wait_for(page, check, seconds: float):
    """Polls check() while letting Playwright deliver the page's events; its last value (falsy = timed out)."""
    end = time.time() + seconds
    while time.time() < end:
        value = check()
        if value:
            return value
        page.wait_for_timeout(200)
    return check()


def test_join_call_and_max_hears_a_question(on_pinned_day, call_browser, fake_ai_url):
    sim = on_pinned_day
    voice = httpx.get(f"{sim}/api/calls/voice", timeout=10).json()
    if not voice["model"]:
        pytest.skip("the voice server has no model files (python run.py models): Prince can't speak")
    m = joinable_meeting(sim)
    httpx.post(f"{fake_ai_url}/test/hear-script", json={"lines": ["Max, when is the launch?"]},
               timeout=10).raise_for_status()

    ctx = call_browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["microphone"])
    try:
        page = ctx.new_page()
        page.set_default_timeout(TIMEOUT)
        page.goto(f"{sim}/?as=karthi&theme=light&view=call&event={m['id']}")
        page.get_by_test_id("call-join").click()
        page.get_by_test_id("call-page").wait_for()
        page.get_by_test_id("tile-karthi").wait_for()
        page.get_by_test_id("max-tile").wait_for(timeout=20_000)            # Max said hello: his tile pops in
        page.get_by_test_id("recording").wait_for()                         # ... and asked for the recording notice
        call_id = page.get_by_test_id("call-page").get_attribute("data-call-id")
        assert call_id

        r = httpx.post(f"{sim}/api/calls/{call_id}/say", json={"as": "prince", "text": "Max, when is the launch?"},
                       timeout=60)
        assert r.status_code == 200, r.text
        page.get_by_test_id("tile-prince").wait_for()                       # Prince joined to speak
        page.get_by_test_id("call-tab-heard").click()                       # the side pane opens on Chat
        line = page.locator('[data-testid="heard-line"][data-for-max="called"]').filter(has_text="launch")
        line.first.wait_for(timeout=HEARD_S * 1000)
        assert "Prince" in line.first.inner_text()
        shots = os.environ.get("E2E_SHOTS")
        if shots:
            page.screenshot(path=os.path.join(shots, "call-heard.png"))
        # Step 12b: Max answers this line in the meeting chat; wait for it, or it lands after the next test's reset
        page.get_by_test_id("call-tab-chat").click()
        page.get_by_test_id("call-chat").locator('[data-testid="msg"][data-author="max"]').filter(
            has_text="Here is what I found").first.wait_for(timeout=ANSWER_S * 1000)
        page.get_by_test_id("call-leave").click()
    finally:
        ctx.close()


def test_join_call_and_max_answers_in_chat_and_speaks(on_pinned_day, call_browser, fake_ai_url):
    sim = on_pinned_day
    voice = httpx.get(f"{sim}/api/calls/voice", timeout=10).json()
    if not voice["model"]:
        pytest.skip("the voice server has no model files (python run.py models): nobody can speak")
    m = joinable_meeting(sim)
    httpx.post(f"{fake_ai_url}/test/hear-script", json={"lines": ["Max, when is the launch?"]},
               timeout=10).raise_for_status()

    def max_answers() -> list[dict]:
        msgs = httpx.get(f"{sim}/api/chats/{m['chat_id']}/messages", params={"as": "karthi"}, timeout=30).json()
        return [x for x in msgs if x["author"] == "max" and "Here is what I found" in x["text"]]

    events: list = []          # everything the call page's socket received, in order (JSON as dicts, voices as bytes)

    def on_socket(ws):
        if "/api/calls/" in ws.url:
            ws.on("framereceived", lambda payload: events.append(
                payload if isinstance(payload, bytes) else json.loads(payload)))

    ctx = call_browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["microphone"])
    try:
        page = ctx.new_page()
        page.set_default_timeout(TIMEOUT)
        page.on("websocket", on_socket)
        page.goto(f"{sim}/?as=karthi&theme=light&view=call&event={m['id']}")
        page.get_by_test_id("call-join").click()
        page.get_by_test_id("max-tile").wait_for(timeout=20_000)
        page.get_by_test_id("recording").wait_for()
        call_id = page.get_by_test_id("call-page").get_attribute("data-call-id")
        assert not max_answers()

        r = httpx.post(f"{sim}/api/calls/{call_id}/say", json={"as": "prince", "text": "Max, when is the launch?"},
                       timeout=60)
        assert r.status_code == 200, r.text
        pane = page.get_by_test_id("call-chat")                              # the side pane opens on Chat
        in_pane = pane.locator('[data-testid="msg"][data-author="max"]').filter(has_text="Here is what I found")
        in_pane.first.wait_for(timeout=ANSWER_S * 1000)                     # Max's answer, live in the call's Chat
        assert in_pane.count() == 1
        page.get_by_test_id("call-tab-heard").click()
        page.locator('[data-testid="heard-line"][data-for-max="called"]').first.wait_for()
        said = page.get_by_test_id("said-line").filter(has_text=SPOKEN)
        said.first.wait_for(timeout=ANSWER_S * 1000)                       # Max said his line ...
        answers = max_answers()                                              # ... after the chat had the answer
        assert len(answers) == 1, answers
        assert "I found it" not in answers[0]["text"] and "SPOKEN" not in answers[0]["text"]   # never in the chat

        def done() -> bool:                                                 # his voice played, face back to listening
            faces = [e["state"] for e in events if isinstance(e, dict) and e.get("type") == "face"]
            return "speaking" in faces and faces[-1] == "listening" and faces.index("speaking") < len(faces) - 1

        end = time.time() + 30
        while not done() and time.time() < end:
            page.wait_for_timeout(200)                                      # lets Playwright deliver the events
        assert done(), [e for e in events if isinstance(e, dict)]
        said = [e["text"] for e in events if isinstance(e, dict) and e.get("type") == "say"]
        assert said in ([SPOKEN], ["One moment.", SPOKEN]), said          # 13a: "One moment." first on a slow PC
        say_at = next(i for i, e in enumerate(events) if isinstance(e, dict) and e.get("type") == "say"
                      and e["text"] == SPOKEN)
        voice_of_max = [e for e in events[say_at:] if isinstance(e, bytes) and int.from_bytes(e[2:4], "little") == 0]
        assert len(voice_of_max) > 20                                       # more than ~0.4 s of his voice, on lane 0
        assert all(len(f) <= 16 + 640 for f in voice_of_max)
        assert not any(isinstance(e, dict) and e.get("type") == "clear" for e in events)   # nobody talked over him
        page.locator('[data-testid="max-tile"][data-face="listening"]').wait_for()
        assert page.get_by_test_id("said-line").first.get_attribute("data-cut") == "no"
        page.get_by_test_id("call-tab-chat").click()                        # people can type in the call's Chat
        pane.get_by_test_id("chat-box").fill("Thanks, that helps.")
        pane.get_by_test_id("chat-send").click()
        pane.locator('[data-testid="msg"][data-author="karthi"]').filter(has_text="Thanks, that helps.").wait_for()
        shots = os.environ.get("E2E_SHOTS")
        if shots:
            page.screenshot(path=os.path.join(shots, "call-answered.png"))
        page.get_by_test_id("call-leave").click()
    finally:
        ctx.close()


def test_pause_and_resume_from_the_chat_card(on_pinned_day, call_browser, fake_ai_url):
    sim = on_pinned_day
    voice = httpx.get(f"{sim}/api/calls/voice", timeout=10).json()
    if not voice["model"]:
        pytest.skip("the voice server has no model files (python run.py models): nobody can speak")
    m = joinable_meeting(sim)
    httpx.post(f"{fake_ai_url}/test/hear-script", json={"lines": ["Max, when is the launch?"]},
               timeout=10).raise_for_status()

    def max_answers() -> list[dict]:
        msgs = httpx.get(f"{sim}/api/chats/{m['chat_id']}/messages", params={"as": "karthi"}, timeout=30).json()
        return [x for x in msgs if x["author"] == "max" and "Here is what I found" in x["text"]]

    ctx = call_browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["microphone"])
    try:
        page = ctx.new_page()
        page.set_default_timeout(TIMEOUT)
        page.goto(f"{sim}/?as=karthi&theme=light&view=call&event={m['id']}")
        page.get_by_test_id("call-join").click()
        page.get_by_test_id("max-tile").wait_for(timeout=20_000)
        page.get_by_test_id("recording").wait_for()
        call_id = page.get_by_test_id("call-page").get_attribute("data-call-id")
        pane = page.get_by_test_id("call-chat")                              # the side pane opens on Chat
        max_msgs = pane.locator('[data-testid="msg"][data-author="max"]')
        notice = max_msgs.filter(has=page.get_by_role("button", name="Pause"))
        notice.first.wait_for()                                             # Max's notice card, with Pause
        assert "never the audio" in notice.first.inner_text()

        notice.first.get_by_role("button", name="Pause").click()            # Karthi pauses Max
        page.locator('[data-testid="max-tile"][data-face="asleep"]').wait_for()
        page.get_by_test_id("paused-banner").wait_for()
        assert "nothing is heard" in page.get_by_test_id("paused-banner").inner_text()
        assert page.get_by_test_id("recording").inner_text() == "Max is paused"
        assert "paused" in page.get_by_test_id("max-label").inner_text()
        resume = max_msgs.filter(has=page.get_by_role("button", name="Resume"))
        resume.first.wait_for()                                             # the same card, now with Resume
        assert "Paused by Karthi" in resume.first.inner_text()
        assert notice.count() == 0                                          # updated in place, no second card
        max_msgs.filter(has_text="Paused by Karthi.").first.wait_for()      # ... and a short note in the chat
        shots = os.environ.get("E2E_SHOTS")
        if shots:
            page.screenshot(path=os.path.join(shots, "call-paused.png"))

        r = httpx.post(f"{sim}/api/calls/{call_id}/say", json={"as": "prince", "text": "Max, when is the launch?"},
                       timeout=60)                                          # asked while paused: nothing is heard
        assert r.status_code == 200, r.text
        page.get_by_test_id("tile-prince").wait_for()
        page.wait_for_timeout(HEARD_S * 1000)                               # longer than hearing takes
        assert page.get_by_test_id("heard-line").count() == 0
        assert not max_answers()
        assert page.locator('[data-testid="max-tile"][data-face="asleep"]').count() == 1

        resume.first.get_by_role("button", name="Resume").click()           # Karthi resumes
        page.locator('[data-testid="max-tile"][data-face="listening"]').wait_for()
        page.get_by_test_id("paused-banner").wait_for(state="detached")
        assert page.get_by_test_id("recording").inner_text() == "Recording · Max is listening"
        max_msgs.filter(has=page.get_by_role("button", name="Pause")).first.wait_for()   # the card offers Pause again
        max_msgs.filter(has_text="Listening again").first.wait_for()

        r = httpx.post(f"{sim}/api/calls/{call_id}/say", json={"as": "prince", "text": "Max, when is the launch?"},
                       timeout=60)                                          # the same question, now heard
        assert r.status_code == 200, r.text
        max_msgs.filter(has_text="Here is what I found").first.wait_for(timeout=ANSWER_S * 1000)
        page.get_by_test_id("call-tab-heard").click()
        heard = page.locator('[data-testid="heard-line"][data-for-max="called"]').filter(has_text="launch")
        heard.first.wait_for()
        page.get_by_test_id("said-line").filter(has_text=SPOKEN).first.wait_for(timeout=ANSWER_S * 1000)
        assert heard.count() == 1                                           # only the question after Resume
        assert len(max_answers()) == 1, max_answers()
        page.get_by_test_id("call-leave").click()
    finally:
        ctx.close()


# ---------------------------------------------------------------- Step 13b: notes and "What did I miss?"
NOTE = "Max, note that we go with the blue banner"
WHAT = "we go with the blue banner"


def settled(sim: str, m: dict, seconds: float = 300) -> None:
    """Max knows the meeting chat (it is among Karthi's places: who is a guest there can be checked) and has caught
    up with the time jump: his status answers at once, three times in a row. Found 8 Dec 2026: joining while Max was
    still busy with a clock change made him miss the call's hello (10 s) and refuse the call. Max's first full read
    (~14 min on the office laptop) is not needed for this."""
    end, quick = time.time() + seconds, 0
    names: list[str] = []
    while time.time() < end and quick < 3:
        t0 = time.time()
        try:
            names = [p["name"] for p in httpx.get(f"{sim}/api/max/status", params={"as": "karthi"},
                                                  timeout=30).json()["places"]]
        except (httpx.HTTPError, ValueError, KeyError):
            names = []
        fast = time.time() - t0 < 1.5
        quick = quick + 1 if fast and any(m["subject"].lower() in n.lower() for n in names) else 0
        time.sleep(0.5)
    assert quick >= 3, f"Max is still busy or doesn't know the {m['subject']!r} chat; Karthi's places: {names}"


def chat_messages(sim: str, chat_id: str, person: str) -> list[dict]:
    return httpx.get(f"{sim}/api/chats/{chat_id}/messages", params={"as": person}, timeout=30).json()


def socket_events(page) -> list:
    """Everything the call page's socket receives, in order (JSON as dicts, voices as bytes)."""
    events: list = []

    def on_socket(ws):
        if "/api/calls/" in ws.url:
            ws.on("framereceived", lambda payload: events.append(
                payload if isinstance(payload, bytes) else json.loads(payload)))

    page.on("websocket", on_socket)
    return events


def of_type(events: list, kind: str) -> list[dict]:
    return [e for e in events if isinstance(e, dict) and e.get("type") == kind]


def join_call(ctx, sim: str, m: dict):
    """Karthi joins the meeting's call on the call page; (page, socket events, call id) once Max is in and recording."""
    page = ctx.new_page()
    page.set_default_timeout(TIMEOUT)
    events = socket_events(page)
    page.goto(f"{sim}/?as=karthi&theme=light&view=call&event={m['id']}")
    page.get_by_test_id("call-join").click()
    page.get_by_test_id("max-tile").wait_for(timeout=20_000)
    page.get_by_test_id("recording").wait_for()
    call_id = page.get_by_test_id("call-page").get_attribute("data-call-id")
    assert call_id
    return page, events, call_id


def say(sim: str, call_id: str, who: str, text: str) -> None:
    # the first line of a run loads the voice model: on a laptop busy reading PDFs that took longer than the
    # simulator waits for the voice server (60 s, 503; found 8 Dec 2026). Once more, then the model is loaded.
    for _ in range(2):
        r = httpx.post(f"{sim}/api/calls/{call_id}/say", json={"as": who, "text": text}, timeout=180)
        if r.status_code != 503:
            break
    assert r.status_code == 200, r.text


def say_and_hear(page, events: list, sim: str, call_id: str, who: str, text: str) -> None:
    """One line said and heard (one sentence at a time, so two lines never run into one clip)."""
    say(sim, call_id, who, text)
    heard = wait_for(page, lambda: [e for e in of_type(events, "heard")
                                    if text in (e["line"].get("text") or "")], HEARD_S)
    assert heard, f"never heard: {text!r}; heard: {[e['line'].get('text') for e in of_type(events, 'heard')]}"


def test_note_card_e2e(on_pinned_day, call_browser, fake_ai_url):
    """Prince says "Max, note that ..." -> Max says "Noted." after the card is in the chat; only Prince (the speaker)
    sees Confirm; he confirms -> "Logged by Prince" for everyone; "what have we decided about ...?" finds it as said in
    the call (no Teams link). The note never reaches the agent (no answer, no search)."""
    sim = on_pinned_day
    if not httpx.get(f"{sim}/api/calls/voice", timeout=10).json()["model"]:
        pytest.skip("the voice server has no model files (python run.py models): nobody can speak")
    m = joinable_meeting(sim)
    settled(sim, m)
    httpx.post(f"{fake_ai_url}/test/hear-script", json={"lines": [NOTE]}, timeout=10).raise_for_status()

    def note_cards(person: str) -> list[dict]:
        return [x for x in chat_messages(sim, m["chat_id"], person)
                if x["author"] == "max" and WHAT in json.dumps(x, ensure_ascii=False)]

    ctx = call_browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["microphone"])
    other = call_browser.new_context(viewport={"width": 1400, "height": 900})
    try:
        page, events, call_id = join_call(ctx, sim, m)
        say(sim, call_id, "prince", NOTE)
        noted = wait_for(page, lambda: [e for e in of_type(events, "say") if e["text"].startswith("Noted")],
                         ANSWER_S)
        assert noted, f"Max never said 'Noted.'; said: {[e['text'] for e in of_type(events, 'say')]}"
        assert "in the chat to confirm" in noted[0]["text"], noted
        assert len(note_cards("karthi")) == 1                               # the card was posted before he said so

        pane = page.get_by_test_id("call-chat")                              # Karthi's view: no buttons, waiting
        card = pane.locator('[data-testid="msg"][data-author="max"]').filter(has_text=WHAT)
        card.first.wait_for()
        assert "Waiting for Prince to confirm" in card.first.inner_text()
        assert "Prince" in card.first.inner_text() and "in the call" in card.first.inner_text()
        assert card.first.get_by_role("button", name="Confirm").count() == 0
        assert card.first.get_by_role("button", name="Edit").count() == 0

        prince = other.new_page()                                           # Prince's own view: Confirm / Edit / Dismiss
        prince.set_default_timeout(TIMEOUT)
        prince.goto(f"{sim}/?as=prince&theme=light&view=chat&chat={m['chat_id']}")
        his = prince.locator('[data-testid="msg"][data-author="max"]').filter(has_text=WHAT)
        his.first.locator('[data-testid="live-card"][data-refreshed="yes"]').wait_for()
        for button in ("Confirm", "Edit", "Dismiss"):
            assert his.first.get_by_role("button", name=button).count() == 1, button
        shots = os.environ.get("E2E_SHOTS")
        if shots:
            prince.screenshot(path=os.path.join(shots, "call-note-card.png"))
        his.first.get_by_role("button", name="Confirm").click()
        his.filter(has_text="Logged by Prince").first.wait_for()
        assert his.first.get_by_role("button", name="Confirm").count() == 0
        card.filter(has_text="Logged by Prince").first.wait_for()           # in place for everyone (Karthi too)
        assert len(note_cards("karthi")) == 1

        pane.get_by_test_id("chat-box").fill("@Max what have we decided about the blue banner?")
        pane.get_by_test_id("chat-send").click()
        answer = pane.locator('[data-testid="msg"][data-author="max"]').filter(has_text=f"Decided: {WHAT}")
        answer.first.wait_for(timeout=ANSWER_S * 1000)
        found = [x for x in chat_messages(sim, m["chat_id"], "karthi")
                 if x["author"] == "max" and x["text"].startswith(f"Decided: {WHAT}")]
        assert len(found) == 1 and found[0]["citations"], found
        cite = found[0]["citations"][0]
        assert "in the call" in json.dumps(cite, ensure_ascii=False).lower(), cite   # cited as said in the call ...
        assert not cite["url"], cite                                                 # ... with no Teams link

        texts = [x["text"] for x in chat_messages(sim, m["chat_id"], "karthi") if x["author"] == "max"]
        assert not [t for t in texts if "Here is what I found" in t or "couldn't find" in t], texts   # no agent run
        assert len([e for e in of_type(events, "say") if e["text"].startswith("Noted")]) == 1
        prince.close()
        page.get_by_test_id("call-leave").click()
    finally:
        other.close()
        ctx.close()


def test_catch_up_e2e(on_pinned_day, call_browser, fake_ai_url):
    """Prince says a few lines, pauses Max by voice, Karthi resumes him on the card, one more line; Praga (invited,
    late) types "@Max what did I miss?" in the meeting chat -> one short line there; the summary, with the paused span,
    is in her 1:1 chat with Max, never in the meeting chat."""
    sim = on_pinned_day
    if not httpx.get(f"{sim}/api/calls/voice", timeout=10).json()["model"]:
        pytest.skip("the voice server has no model files (python run.py models): nobody can speak")
    m = joinable_meeting(sim, ("prince", "praga"))
    settled(sim, m)
    before = ["The banner draft is almost ready.", "We still need the price list from Praga.",
              "Rachitaa sends the photos on Monday."]
    after = "The launch moves to Friday."
    httpx.post(f"{fake_ai_url}/test/hear-script", json={"lines": [*before, "Max, pause.", after]},
               timeout=10).raise_for_status()

    ctx = call_browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["microphone"])
    other = call_browser.new_context(viewport={"width": 1400, "height": 900})
    try:
        page, events, call_id = join_call(ctx, sim, m)
        for line in before:
            say_and_hear(page, events, sim, call_id, "prince", line)
        say(sim, call_id, "prince", "Max, pause.")                          # paused by voice (13a, in code)
        page.locator('[data-testid="max-tile"][data-face="asleep"]').wait_for(timeout=HEARD_S * 1000)
        resume = page.get_by_test_id("call-chat").locator('[data-testid="msg"][data-author="max"]').filter(
            has=page.get_by_role("button", name="Resume"))
        resume.first.get_by_role("button", name="Resume").click()           # Karthi resumes on the notice card
        page.locator('[data-testid="max-tile"][data-face="listening"]').wait_for()
        say_and_hear(page, events, sim, call_id, "prince", after)

        praga = other.new_page()                                            # Praga is late: asks in the meeting chat
        praga.set_default_timeout(TIMEOUT)
        praga.goto(f"{sim}/?as=praga&theme=light&view=chat&chat={m['chat_id']}")
        praga.get_by_test_id("chat-box").fill("@Max what did I miss?")
        praga.get_by_test_id("chat-send").click()
        praga.locator('[data-testid="msg"][data-author="max"]').filter(
            has_text="sent you a summary privately").first.wait_for(timeout=ANSWER_S * 1000)

        praga.goto(f"{sim}/?as=praga&theme=light&view=chat&chat=max-praga")   # her 1:1 chat with Max
        summary = praga.locator('[data-testid="msg"][data-author="max"]').filter(has_text=re.compile("paused", re.I))
        summary.first.wait_for(timeout=ANSWER_S * 1000)
        text = summary.first.inner_text()
        assert "Prince" in text, text                                       # speaker names from the cited lines
        shots = os.environ.get("E2E_SHOTS")
        if shots:
            praga.screenshot(path=os.path.join(shots, "call-catch-up.png"))

        mine = [x["text"] for x in chat_messages(sim, m["chat_id"], "praga") if x["author"] == "max"
                and "summary privately" in x["text"]]
        assert len(mine) == 1 and len(mine[0]) < 60, mine                   # one short line, nothing of the call
        texts = [x["text"] for x in chat_messages(sim, m["chat_id"], "praga") if x["author"] == "max"]
        assert not [t for t in texts if "Here is what I found" in t or "couldn't find" in t], texts   # no agent run
        praga.close()
        page.get_by_test_id("call-leave").click()
    finally:
        other.close()
        ctx.close()


# ---------------------------------------------------------------- Step 14: the summary after the meeting
# tests/e2e/fake_ai.py's summary: "we keep" / "decided" -> decided; "I will ..." -> a step owned by its speaker;
# "<Name>, can you ..." -> a step for that person; a line ending in "?" -> still open.
DECIDED = "We keep the blue banner for the launch."
STEP = "I will send the photos on Friday."
OPEN = "Who checks the price list?"
SUMMARY_S = 120        # a ceiling: the call ends 5 s after Karthi leaves, summary_wait_s (2) + the 5 s loop + the AI


class summaries_on:
    """Turns [calls] summary on in the e2e Max's limits file (it reloads without a restart), with summary_min_lines
    = min_lines (fewer lines to say); the file is put back after (the other call tests see no summary cards)."""

    def __init__(self, min_lines: int):
        from pathlib import Path

        from tests.e2e.conftest import FAKE_AI

        self.file = Path(FAKE_AI["clock_file"]).parent / "limits.toml"
        self.min_lines = min_lines

    def __enter__(self):
        self.before = self.file.read_text(encoding="utf-8")
        assert "summary = false" in self.before, self.before
        self.file.write_text(self.before.replace(
            "summary = false", f"summary = true\nsummary_min_lines = {self.min_lines}"), encoding="utf-8")
        return self

    def __exit__(self, *_):
        self.file.write_text(self.before, encoding="utf-8")
        return False


def speaker_of(m: dict) -> str:
    """Someone in the meeting who is neither Karthi nor the organizer (a plain owner: their task card is the one
    checked; Karthi listens on the call page)."""
    who = next((p["id"] for p in m["people"] if p["id"] and p["id"] not in ("karthi", m.get("organizer"))), None)
    if who is None:
        pytest.skip(f"the meeting {m['subject']!r} has nobody but Karthi and the organizer")
    return who


def max_msgs(page):
    return page.locator('[data-testid="msg"][data-author="max"]')


def summary_card(page):
    return max_msgs(page).filter(has_text=re.compile("AI summary", re.I))


def talk_then_leave(ctx, sim: str, m: dict, who: str, lines: list[str]):
    """Karthi joins, `who` says the lines (each heard), Karthi leaves: the call ends a few seconds later. Returns the
    call page (now free to open the meeting chat)."""
    page, events, call_id = join_call(ctx, sim, m)
    for line in lines:
        say_and_hear(page, events, sim, call_id, who, line)
    page.get_by_test_id("call-leave").click()
    return page


def open_chat(page, sim: str, person: str, chat_id: str) -> None:
    page.goto(f"{sim}/?as={person}&theme=light&view=chat&chat={chat_id}")


def test_summary_after_call_e2e(on_pinned_day, call_browser, fake_ai_url):
    """Talk -> leave -> the summary card in the meeting chat, unasked -> a line toggle opens the cited words -> Save
    decisions -> "what have we decided ...?" finds it as said in the call -> the step's owner gets their task card in
    their chat with Max -> OK."""
    sim = on_pinned_day
    if not httpx.get(f"{sim}/api/calls/voice", timeout=10).json()["model"]:
        pytest.skip("the voice server has no model files (python run.py models): nobody can speak")
    m = joinable_meeting(sim)
    who = speaker_of(m)
    settled(sim, m)
    httpx.post(f"{fake_ai_url}/test/hear-script", json={"lines": [DECIDED, STEP, OPEN]}, timeout=10).raise_for_status()

    ctx = call_browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["microphone"])
    other = call_browser.new_context(viewport={"width": 1400, "height": 900})
    try:
        with summaries_on(3):
            page = talk_then_leave(ctx, sim, m, who, [DECIDED, STEP, OPEN])
            open_chat(page, sim, "karthi", m["chat_id"])
            card = summary_card(page)
            card.first.wait_for(timeout=SUMMARY_S * 1000)               # posted unasked, once the call ended
        assert summary_card(page).count() == 1
        text = card.first.inner_text()
        assert "blue banner" in text and "photos" in text and "price list" in text, text

        before = len(card.first.inner_text())                         # the cited lines are hidden at first
        toggles = card.first.get_by_text(re.compile("▸"))            # "10:12 ▸" (a column's ToggleVisibility)
        assert toggles.count() >= 3, text
        for i in range(toggles.count()):
            toggles.nth(i).click()
        assert wait_for(page, lambda: len(card.first.inner_text()) > before, 10), card.first.inner_text()
        shots = os.environ.get("E2E_SHOTS")
        if shots:
            page.screenshot(path=os.path.join(shots, "call-summary.png"))

        card.first.get_by_role("button", name="Save decisions").click()
        card.filter(has_text="Saved by Karthi").first.wait_for()
        assert card.first.get_by_role("button", name="Save decisions").count() == 0

        page.get_by_test_id("chat-box").fill("@Max what have we decided about the blue banner?")
        page.get_by_test_id("chat-send").click()
        answer = max_msgs(page).filter(has_text="Decided:").filter(has_text="blue banner")
        answer.first.wait_for(timeout=ANSWER_S * 1000)
        found = [x for x in chat_messages(sim, m["chat_id"], "karthi")
                 if x["author"] == "max" and x["text"].startswith("Decided:") and "blue banner" in x["text"]]
        assert len(found) == 1 and found[0]["citations"], found
        assert "in the call" in json.dumps(found[0]["citations"][0], ensure_ascii=False).lower(), found

        owner = other.new_page()                                        # the step's owner: their task card
        owner.set_default_timeout(TIMEOUT)
        open_chat(owner, sim, who, f"max-{who}")
        task = max_msgs(owner).filter(has_text="Your tasks in").filter(has_text="photos")
        task.first.wait_for(timeout=ANSWER_S * 1000)
        assert "Please confirm or change the date." in task.first.inner_text()     # never OK'd by silence
        task.first.get_by_role("button", name="OK, they're mine").click()
        assert wait_for(owner, lambda: task.first.get_by_role("button", name="OK, they're mine").count() == 0, 30)
        owner.close()
    finally:
        other.close()
        ctx.close()


def test_short_call_make_anyway_e2e(on_pinned_day, call_browser, fake_ai_url):
    """One line, then leave: "This call was too short for a summary." + Make one anyway -> a new summary card below;
    the short card says who made it."""
    sim = on_pinned_day
    if not httpx.get(f"{sim}/api/calls/voice", timeout=10).json()["model"]:
        pytest.skip("the voice server has no model files (python run.py models): nobody can speak")
    m = joinable_meeting(sim)
    who = speaker_of(m)
    settled(sim, m)
    httpx.post(f"{fake_ai_url}/test/hear-script", json={"lines": [DECIDED]}, timeout=10).raise_for_status()

    ctx = call_browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["microphone"])
    try:
        with summaries_on(3):
            page = talk_then_leave(ctx, sim, m, who, [DECIDED])
            open_chat(page, sim, "karthi", m["chat_id"])
            short = max_msgs(page).filter(has_text="too short for a summary")
            short.first.wait_for(timeout=SUMMARY_S * 1000)
        assert summary_card(page).count() == 0
        short.first.get_by_role("button", name="Make one anyway").click()
        summary_card(page).first.wait_for(timeout=ANSWER_S * 1000)       # a new card, made on request
        assert "blue banner" in summary_card(page).first.inner_text()
        max_msgs(page).filter(has_text="Made by Karthi").first.wait_for(timeout=ANSWER_S * 1000)
        assert short.count() == 0 or "Make one anyway" not in short.first.inner_text()
        assert summary_card(page).count() == 1
    finally:
        ctx.close()


def test_forget_a_part_e2e(on_pinned_day, call_browser, fake_ai_url):
    """The speaker removes one of their lines with Forget a part: the item citing it leaves the card (for everyone)."""
    sim = on_pinned_day
    if not httpx.get(f"{sim}/api/calls/voice", timeout=10).json()["model"]:
        pytest.skip("the voice server has no model files (python run.py models): nobody can speak")
    m = joinable_meeting(sim)
    who = speaker_of(m)
    settled(sim, m)
    httpx.post(f"{fake_ai_url}/test/hear-script", json={"lines": [DECIDED, STEP, OPEN]}, timeout=10).raise_for_status()

    ctx = call_browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["microphone"])
    other = call_browser.new_context(viewport={"width": 1400, "height": 900})
    try:
        with summaries_on(3):
            page = talk_then_leave(ctx, sim, m, who, [DECIDED, STEP, OPEN])
            open_chat(page, sim, "karthi", m["chat_id"])
            summary_card(page).first.wait_for(timeout=SUMMARY_S * 1000)
        assert "price list" in summary_card(page).first.inner_text()

        speaker = other.new_page()                                     # the line's speaker forgets it
        speaker.set_default_timeout(TIMEOUT)
        open_chat(speaker, sim, who, m["chat_id"])
        card = summary_card(speaker).first
        card.wait_for()
        card.get_by_role("button", name="Forget a part").click()
        choice = card.locator("select")
        if choice.count():                                             # a drop-down (compact choice set) ...
            label = next(o for o in choice.first.locator("option").all_inner_texts() if "price list" in o)
            choice.first.select_option(label=label)
        else:                                                          # ... or radio buttons
            card.get_by_label(re.compile("price list")).first.check()
        card.get_by_role("button", name="Forget", exact=True).click()
        assert wait_for(speaker, lambda: "price list" not in summary_card(speaker).first.inner_text(), 30)
        assert wait_for(page, lambda: "price list" not in summary_card(page).first.inner_text(), 30)   # for everyone
        cards = [json.dumps(x, ensure_ascii=False) for x in chat_messages(sim, m["chat_id"], "karthi")
                 if x["author"] == "max" and "AI summary" in json.dumps(x, ensure_ascii=False)]
        assert len(cards) == 1 and "price list" not in cards[0] and "blue banner" in cards[0], cards
        speaker.close()
    finally:
        other.close()
        ctx.close()
