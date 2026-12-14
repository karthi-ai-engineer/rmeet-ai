"""
Step 11: one working day through R1, end to end with the scripted AI (tests/e2e/fake_ai.py), people acting only through
the simulated Teams' API (no browser): the morning brief -> a question -> an email (approved, in Praga's inbox) -> a
plan (approved) -> a reminder set -> **Max restarted** -> the reminder still fires -> Monday 09:00: the chase to the
owner (Done) -> the same plan card updated -> the weekly digest. Its own simulator + Max on free ports (Max must be
restarted mid-way, so it doesn't share the session's programs).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta

import httpx
import pytest

from tests.e2e.conftest import ROOT, free_port, pin_clock, wait_until_up
from tests.e2e.test_brief_e2e import TICK_S, jump, max_cards, next_brief_meeting

ANSWER_S = 60
READY_S = 300


def wait_until(check, seconds: float, every: float = 0.5):
    end = time.time() + seconds
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(every)
    return check()


class Day:
    """The simulated Teams + Max (+ the scripted AI), with Max restartable."""

    def __init__(self, folder):
        from teams_sim.cloud.bot_connector import guid
        from tests.e2e import fake_ai

        self.folder = folder
        sim_port, bot_port, ai_port = free_port(), free_port(), free_port()
        self.ai = fake_ai.start(ai_port)
        self.sim, self.max = f"http://127.0.0.1:{sim_port}", f"http://127.0.0.1:{bot_port}"
        self.env = {**os.environ, "PYTHONUTF8": "1", "TEAMS_SIM_PORT": str(sim_port), "BOT_PORT": str(bot_port),
                    "TEAMS_MODE": "sim", "MAX_BOT_URL": f"{self.max}/api/messages",
                    "TEAMS_SIM_DB": str(folder / "teams_sim.db"), "TEAMS_SIM_TODAY": "2026-11-27",
                    "WORLD_CACHE_DIR": str(folder / "world_cache"), "MAX_DATA_DIR": str(folder / "max_data"),
                    "LIMITS_FILE": str(folder / "limits.toml"), "GRAPH_URL": f"{self.sim}/graph/v1.0",
                    "LLM_PROVIDER": "openai_compatible", "LLM_BASE_URL": f"http://127.0.0.1:{ai_port}/v1",
                    "LLM_API_KEY": "fake", "LLM_MODEL": "fake", "LLM_FALLBACK_MODEL": "", "LLM_EMBED_MODEL": "",
                    "AI_USAGE_DIR": str(folder / "ai_usage"), "SIM_CLOCK_FILE": str(folder / "sim_clock.json"),
                    "MAX_HOME_TEAM": guid("team", "planning"), "MAX_SETUP_ADMINS": guid("user", "karthi")}
        self.env.pop("MAX_AI_SOURCE", None)
        (folder / "limits.toml").write_text("[knowledge]\nai_vision = false\nmeaning_search = false\n",
                                            encoding="utf-8")
        self.procs: dict[str, subprocess.Popen] = {}
        self.logs: list = []

    def start(self, name: str, module: str, url: str) -> None:
        log = self.folder / f"{name}.log"
        out = open(log, "a", encoding="utf-8")
        self.logs.append(out)
        self.procs[name] = subprocess.Popen([sys.executable, "-m", module], cwd=ROOT, env=self.env, stdout=out,
                                            stderr=subprocess.STDOUT)
        wait_until_up(url, self.procs[name], log, seconds=60)

    def start_max(self) -> None:
        self.start("max", "max.app", f"{self.max}/health")

    def stop(self, name: str) -> None:
        p = self.procs.pop(name, None)
        if p is not None:
            p.terminate()
            try:
                p.wait(15)
            except subprocess.TimeoutExpired:
                p.kill()

    def close(self) -> None:
        for name in list(self.procs):
            self.stop(name)
        for out in self.logs:
            out.close()
        self.ai.should_exit = True

    # ---- as people
    def post(self, who: str, kind: str, where: str, text: str, thread: str | None = None) -> dict:
        r = httpx.post(f"{self.sim}/api/messages", json={"as": who, "kind": kind, "where": where, "text": text,
                                                         "thread_id": thread}, timeout=60)
        r.raise_for_status()
        return r.json()

    def messages(self, who: str, kind: str, where: str) -> list[dict]:
        if kind == "channel":
            threads = httpx.get(f"{self.sim}/api/channels/{where}/threads", params={"as": who}, timeout=60).json()
            return [m for t in threads for m in [t, *t.get("replies", [])]]
        return httpx.get(f"{self.sim}/api/chats/{where}/messages", params={"as": who}, timeout=60).json()

    def from_max(self, who: str, kind: str, where: str, words: str, after: int = 0) -> list[dict]:
        return [m for m in self.messages(who, kind, where) if m["author"] == "max" and int(m["id"]) > after
                and not m.get("pending") and words in json.dumps(m, ensure_ascii=False)]

    def wait_max(self, who, kind, where, words, after=0, seconds=ANSWER_S) -> dict | None:
        got = wait_until(lambda: self.from_max(who, kind, where, words, after), seconds)
        return got[-1] if got else None

    def press(self, who: str, msg: dict, title: str) -> httpx.Response:
        """A button on Max's card as this person sees it (their refreshed card)."""
        view = httpx.post(f"{self.sim}/api/card-action", json={"as": who, "message_id": str(msg["id"]),
                                                               "trigger": "automatic"}, timeout=60)
        card = view.json()["value"] if view.status_code == 200 else msg["attachments"][0]["content"]
        return self.press_on(who, msg, card, title)

    def press_on(self, who: str, msg: dict, card: dict, title: str) -> httpx.Response:
        """A button on this exact card (what Teams shows right now) of the message."""
        found = []

        def walk(node):
            if isinstance(node, dict):
                if node.get("type") == "Action.Execute" and node.get("title") == title:
                    found.append(node)
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)
        walk(card)
        assert found, f"{who} has no {title!r} button on: {json.dumps(card)[:300]}"
        return httpx.post(f"{self.sim}/api/card-action", json={"as": who, "message_id": str(msg["id"]),
                                                               "verb": found[0]["verb"], "data": found[0]["data"]},
                          timeout=120)

    def seen(self, who: str, msg_id) -> str:
        """A card as this person sees it in Teams (refreshed for them, else the stored one), as text."""
        view = httpx.post(f"{self.sim}/api/card-action", json={"as": who, "message_id": str(msg_id),
                                                               "trigger": "automatic"}, timeout=60)
        if view.status_code == 200:
            return json.dumps(view.json().get("value"), ensure_ascii=False)
        return json.dumps(next((x for x in self.messages(who, "channel", "pp-models") if str(x["id"]) == str(msg_id)),
                               {}), ensure_ascii=False)

    def now(self) -> datetime:
        return datetime.fromisoformat(httpx.get(f"{self.sim}/api/clock", timeout=30).json()["now"])

    def travel(self, to: str) -> None:
        httpx.post(f"{self.sim}/api/clock", json={"to": to}, timeout=60).raise_for_status()

    def ready(self) -> bool:
        def ok():
            try:
                s = httpx.get(f"{self.sim}/api/max/status", timeout=30).json()
            except (httpx.HTTPError, ValueError):
                return None
            return s.get("state") == "ready" and s["sync"]["subscribed"] and s["stats"]["pieces"] > 100 \
                and not s["busy"]
        return bool(wait_until(ok, READY_S, every=1))


@pytest.fixture(scope="module")
def day(tmp_path_factory):
    d = Day(tmp_path_factory.mktemp("working_day"))
    pin_clock(d.folder / "sim_clock.json")   # start on the pinned day: its meetings are still ahead
    try:
        d.start("teams_sim", "teams_sim.server", f"{d.sim}/api/state?as=prince")
        d.start_max()
        assert d.ready(), "Max did not finish reading the world"
        yield d
    finally:
        d.close()


def test_a_working_day_with_a_restart_in_the_middle(day):
    from zoneinfo import ZoneInfo

    tokyo = ZoneInfo("Asia/Tokyo")

    # 1. the morning brief: 15 minutes before Prince's next meeting, in its meeting chat
    m = next_brief_meeting(day.sim)
    jump(day.sim, m["start_dt"] - timedelta(minutes=15))
    brief = wait_until(lambda: max_cards(day.sim, m["chat_id"]), TICK_S)
    assert len(brief) == 1 and m["subject"] in brief[0] and "Starts in" in brief[0]

    # 2. a question in the sync chat
    q = day.post("praga", "chat", "sync", "@Max what's the launch date?")
    assert day.wait_max("praga", "chat", "sync", "Here is what I found", after=int(q["id"])), "no answer"

    # 3. an email in Prince's name: the card, his click, Praga's inbox
    inbox = len(httpx.get(f"{day.sim}/api/mail", params={"as": "praga"}, timeout=30).json())
    e = day.post("prince", "chat", "max-prince", "email Praga the launch date moved")
    card = day.wait_max("prince", "chat", "max-prince", "Send this email?", after=int(e["id"]))
    assert card, "no email card"
    assert day.press("prince", card, "Approve and send").status_code == 200
    assert wait_until(lambda: len(httpx.get(f"{day.sim}/api/mail", params={"as": "praga"}, timeout=30).json())
                      == inbox + 1, 30), "the email never reached Praga"
    assert httpx.get(f"{day.sim}/api/outbound", timeout=30).json()["count"] == 0

    # 4. a plan with one task, due the Tuesday after the next Monday (simulated time)
    today = (day.now() + timedelta(hours=1, minutes=5)).astimezone(tokyo).date()   # the day after step 5's +1 hour
    monday = today + timedelta(days=1)
    while monday.weekday() != 0:
        monday += timedelta(days=1)
    p = day.post("prince", "channel", "pp-models", f"@Max make a plan due {(monday + timedelta(days=1)).isoformat()}")
    approval = day.wait_max("prince", "channel", "pp-models", "Make the plan", after=int(p["id"]))
    assert approval, "no plan approval card"
    assert day.press("prince", approval, "Approve all").status_code == 200
    plan = day.wait_max("prince", "channel", "pp-models", "Banner plan", after=int(approval["id"]))
    assert plan and "0 of 1 done" in json.dumps(plan, ensure_ascii=False)

    # 5. a reminder, then Max is restarted: the reminder still fires an hour later
    r = day.post("karthi", "channel", "pp-pricing", "@Max remind me in 1 hour to call Northwind")
    assert day.wait_max("karthi", "channel", "pp-pricing", "(Tokyo)", after=int(r["id"])), "no read-back"
    day.stop("max")
    day.start_max()
    assert day.ready(), "Max did not catch up after the restart"
    chat0 = max([int(x["id"]) for x in day.messages("karthi", "chat", "max-karthi")] or [0])
    day.travel("hour")
    assert day.wait_max("karthi", "chat", "max-karthi", "Reminder: call Northwind", after=chat0, seconds=TICK_S), \
        "the reminder set before the restart never fired"

    # 6. Monday 09:00: the chase to the owner, privately; Done updates the same plan card; the weekly digest
    chase0 = max([int(x["id"]) for x in day.messages("rachitaa", "chat", "max-rachitaa")] or [0])
    chan0 = max([int(x["id"]) for x in day.messages("prince", "channel", "pp-models")] or [0])
    day.travel("monday_9")
    chase = day.wait_max("rachitaa", "chat", "max-rachitaa", "getting this because", after=chase0, seconds=TICK_S)
    assert chase and "Banner draft" in json.dumps(chase, ensure_ascii=False)
    assert not day.from_max("prince", "channel", "pp-models", "getting this because", after=chan0), \
        "a chase in the channel"
    # her FIRST Done works (fixed 5 Dec 2026: the automatic "silence = OK" confirmation in the same tick as the
    # chase no longer makes the chase card outdated)
    done = day.press("rachitaa", chase, "Done")
    assert done.status_code == 200 and "done, thanks" in done.text, done.text[:300]
    for who in ("prince", "rachitaa"):                    # the same card, as everyone sees it
        assert wait_until(lambda: "1 of 1 done" in day.seen(who, plan["id"]), 60), \
            f"plan card not updated ({who}): {day.seen(who, plan['id'])[:600]}"
    assert [m["id"] for m in day.from_max("prince", "channel", "pp-models", "of 1 done")] == [plan["id"]], \
        "a second plan card"
    digest = day.wait_max("prince", "channel", "pp-models", "Weekly digest", after=chan0, seconds=TICK_S)
    assert digest and "Banner draft" in json.dumps(digest, ensure_ascii=False)
