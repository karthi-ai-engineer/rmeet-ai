"""Step 11 groundwork (contract section 6): prices are settings, a person deletes their message in the simulator,
the round's Max bills the test budget (sim only), tasks remember when they were done, /agent/ask in a place."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from ai_usage import TEST_SOURCE, prices
from limits import LimitsStore
from max.app import ai_source
from max.plans import digest
from max.store import connect
from max.store import plans as ps
from teams_sim.server import create_app


# ---------------------------------------------------------------- prices are settings

def test_prices_are_settings(tmp_path):
    own = tmp_path / "limits.toml"
    store = LimitsStore(own)
    table = prices.table(store)
    assert table["gemini-3.1-flash-lite"] == {"in": 0.25, "audio_in": 0.50, "cached": 0.025, "out": 1.50}
    e = {"model": "gemini-3.1-flash-lite", "in": 1_000_000, "out": 1_000_000}
    assert prices.cost_usd(e, prices=table) == pytest.approx(1.75)
    # a changed price is used at once (no restart), only the changed model differs
    own.write_text('[prices]\n"gemini-3.1-flash-lite" = {in = 1.0, audio_in = 1.0, cached = 0.1, out = 2.0}\n',
                   encoding="utf-8")
    table = prices.table(store)
    assert prices.cost_usd(e, prices=table) == pytest.approx(3.0)
    assert table["gemini-3.5-flash-lite"]["out"] == 2.50
    # a model not listed: None, or the highest known price of each kind with worst_case
    unknown = {"model": "some-new-model", "in": 1_000_000}
    assert prices.cost_usd(unknown, prices=table) is None
    assert prices.cost_usd(unknown, worst_case=True, prices=table) == pytest.approx(1.0)


def test_a_bad_price_keeps_the_last_good_values(tmp_path):
    own = tmp_path / "limits.toml"
    store = LimitsStore(own)
    good = prices.table(store)
    own.write_text('[prices]\n"gemini-3.1-flash-lite" = {in = -1.0, audio_in = 0.5, cached = 0.0, out = 1.5}\n',
                   encoding="utf-8")
    assert prices.table(store) == good and "0 or more" in store.problem
    own.write_text('[prices]\n"gemini-3.1-flash-lite" = {in = 0.25}\n', encoding="utf-8")
    assert prices.table(store) == good and "missing" in store.problem


def test_quality_marks_are_in_the_settings(tmp_path):
    own = tmp_path / "limits.toml"
    store = LimitsStore(own)
    q = store.get().quality
    assert (q.answer_correct, q.numbers_exact, q.round_budget_usd, q.parallel) == (0.85, 1.0, 3.0, 4)
    own.write_text("[quality]\nanswer_correct = 0.9\n", encoding="utf-8")
    assert store.get().quality.answer_correct == 0.9


def test_the_own_file_can_hold_prices_when_saved(tmp_path):
    """The setup page rewrites the own file: a [prices] table there must survive as valid TOML."""
    own = tmp_path / "limits.toml"
    own.write_text('[prices]\n"gemini-3.1-flash-lite" = {in = 1.0, audio_in = 1.0, cached = 0.1, out = 2.0}\n',
                   encoding="utf-8")
    store = LimitsStore(own)
    store.update({"ai": {"daily_requests": 1500}})
    lim = LimitsStore(own).get()
    assert lim.ai.daily_requests == 1500 and lim.prices["gemini-3.1-flash-lite"]["in"] == 1.0


# ---------------------------------------------------------------- the round's Max bills the test budget

def test_ai_source_switch_sim_only(monkeypatch):
    monkeypatch.delenv("MAX_AI_SOURCE", raising=False)
    assert ai_source(SimpleNamespace(teams_mode="sim")) == "max"
    monkeypatch.setenv("MAX_AI_SOURCE", "test")
    assert ai_source(SimpleNamespace(teams_mode="sim")) == TEST_SOURCE
    assert ai_source(SimpleNamespace(teams_mode="teams")) == "max"      # never in real Teams


def test_reading_window_counts_from_the_pinned_day_in_the_simulator(monkeypatch):
    """Found 5 Dec 2026: the e2e world is pinned to 27 Nov but the running Max counted his 30-day window back from the
    real date, so one more file fell out every real day (29 files instead of 30+). Real Teams: always now."""
    from max.knowledge.service import Knowledge

    monkeypatch.setenv("TEAMS_SIM_TODAY", "2026-11-27")
    assert Knowledge.reading_now(SimpleNamespace(sim=True)) == datetime(2026, 11, 27, 14, 59, tzinfo=timezone.utc)
    real = Knowledge.reading_now(SimpleNamespace(sim=False))
    assert abs((real - datetime.now(timezone.utc)).total_seconds()) < 5
    monkeypatch.delenv("TEAMS_SIM_TODAY")
    assert abs((Knowledge.reading_now(SimpleNamespace(sim=True)) - datetime.now(timezone.utc)).total_seconds()) < 5


# ---------------------------------------------------------------- a person deletes their message

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(db_path=tmp_path / "teams_sim.db", bot_url=None)) as c:
        yield c


def test_message_delete_route(client):
    m = client.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models",
                                           "text": "Wrong number, ignore"}).json()
    assert client.post(f"/api/messages/{m['id']}/delete", json={"as": "rachitaa"}).status_code == 403
    assert client.post("/api/messages/999999999/delete", json={"as": "prince"}).status_code == 404
    assert client.post(f"/api/messages/{m['id']}/delete", json={"as": "nobody"}).status_code == 404
    r = client.post(f"/api/messages/{m['id']}/delete", json={"as": "prince"})
    assert r.status_code == 200 and r.json()["deleted"]
    again = client.post(f"/api/messages/{m['id']}/delete", json={"as": "prince"})   # twice: still fine, once
    assert again.status_code == 200 and again.json()["deleted"]
    threads = client.get("/api/channels/pp-models/threads", params={"as": "karthi"}).json()
    gone = next((t for t in threads if t["id"] == m["id"]), None)
    assert gone is None or gone.get("deleted")


def test_a_late_joiner_sees_only_new_chat_messages_on_screen(client):
    """Added to a group chat without the history: the chat screen shows only what was said after (as Teams)."""
    old = client.get("/api/chats/sync/messages", params={"as": "prince"}).json()
    assert old, "the world's sync chat has history"
    r = client.post("/api/chats/sync/members", json={"as": "prince", "person": "karthi", "action": "add",
                                                     "history": "none"})
    assert r.status_code == 200 and r.json()["changed"]
    assert client.get("/api/chats/sync/messages", params={"as": "karthi"}).json() == []
    new = client.post("/api/messages", json={"as": "prince", "kind": "chat", "where": "sync", "text": "Welcome!"}).json()
    assert [m["id"] for m in client.get("/api/chats/sync/messages", params={"as": "karthi"}).json()] == [new["id"]]
    assert len(client.get("/api/chats/sync/messages", params={"as": "praga"}).json()) == len(old) + 1


# ---------------------------------------------------------------- tasks remember when they were done

def test_done_at(tmp_path):
    conn = connect(tmp_path / "max.db")
    pid = ps.new_plan(conn, title="Launch", place_key="channel:x", conversation="c", owner="u1", owner_name="Prince")
    tid = ps.add_task(conn, plan_id=pid, title="Price list", owner="u2", owner_name="Praga", due="2026-12-01",
                      confirmed=True, confirm_by=None, offered=False)
    assert ps.task(conn, tid)["done_at"] is None
    done = ps.update_task(conn, tid, status="done")
    assert done["done_at"]
    first = done["done_at"]
    later = ps.update_task(conn, tid, note="kept", title="Price list v2")     # a later edit keeps the done time
    assert later["done_at"] == first
    assert ps.update_task(conn, tid, status="done")["done_at"] == first       # done again: still the first time
    assert ps.update_task(conn, tid, status="open")["done_at"] is None        # reopened: cleared


def test_silence_ok_keeps_a_shown_card_clickable(tmp_path):
    """Found by the working-day e2e (Step 11): a chase sent in the same tick as the owner's automatic confirmation
    carried the old rev, so the owner's first Done only said "here's the latest". Confirming never changes the rev."""
    conn = connect(tmp_path / "max.db")
    pid = ps.new_plan(conn, title="Launch", place_key="channel:x", conversation="c", owner="u1", owner_name="Prince")
    tid = ps.add_task(conn, plan_id=pid, title="Banner", owner="u2", owner_name="Rachitaa", due="2026-12-07",
                      confirmed=False, confirm_by="2026-12-01T00:00:00+00:00", offered=False)
    shown = ps.task(conn, tid)["rev"]                                   # the rev on the chase card
    assert [t["id"] for t in ps.unconfirmed_due(conn, "2026-12-02T00:00:00+00:00")] == [tid]
    ps.confirm(conn, tid)
    after = ps.task(conn, tid)
    assert after["confirmed"] == 1 and after["confirm_by"] is None and after["rev"] == shown
    assert ps.unconfirmed_due(conn, "2026-12-02T00:00:00+00:00") == []


def test_decisions_and_plans_from_before_a_late_joiner_are_left_out(tmp_path):
    conn = connect(tmp_path / "max.db")
    chat = "chat:19:sync@thread.v2"
    common = dict(place_key=chat, thread_root=None, topic="launch date", quote="q", decided_by="u1",
                  decided_by_name="Prince", logged_by="u1", logged_by_name="Prince")
    ps.add_decision(conn, what="Launch moves", message_id="m1", decided_at="2026-11-20T01:00:00Z", **common)
    ps.add_decision(conn, what="Bundle a monitor", message_id="m2", decided_at="2026-12-02T01:00:00Z", **common)
    pid = ps.new_plan(conn, title="Old plan", place_key=chat, conversation="c", owner="u1", owner_name="Prince")
    cut = {chat: "2026-12-01T00:00:00.000Z"}
    assert [d["what"] for d in ps.decisions(conn, {chat}, cutoffs=cut)] == ["Bundle a monitor"]
    assert len(ps.decisions(conn, {chat})) == 2                       # nobody late: everything, as before
    assert ps.plans_in(conn, {chat}, cutoffs={chat: "2099-01-01T00:00:00.000Z"}) == []
    assert [p["id"] for p in ps.plans_in(conn, {chat})] == [pid]


def test_digest_counts_done_by_done_at():
    since = datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat()
    old = (datetime(2026, 11, 20, tzinfo=timezone.utc)).isoformat()
    new = (datetime(2026, 12, 1, tzinfo=timezone.utc)).isoformat()
    tasks = [{"title": "done last month, edited now", "status": "done", "due": None, "done_at": old, "updated_at": new},
             {"title": "done this week", "status": "done", "due": None, "done_at": new, "updated_at": new}]
    s = digest.sections([], tasks, today=datetime(2026, 12, 2).date(), since=since, coming_days=7)
    assert [t["title"] for t in s["done"]] == ["done this week"]


# ---------------------------------------------------------------- fix-phase changes in shared files (5 Dec 2026)

def test_place_names_match_however_they_are_written():
    from max.agent.tools import _norm_place

    want = _norm_place("Product Planning > General")
    for written in ("Product Planning - General", "product planning/general", "Product Planning › General",
                    "#Product Planning: General"):
        assert _norm_place(written) == want
    assert _norm_place("General") in want and _norm_place("Pricing") not in want


def test_a_quote_reply_is_named_to_the_model():
    from datetime import datetime

    from max.agent.intake import Incoming, Situation, task_budget
    from max.agent.service import situation_text

    inc = Incoming(id="m2", text="forget this", conversation_id="c", conversation_type="channel", asker_id="u1",
                   asker_name="Rachitaa", quoted_id="1700000000001")
    budget = task_budget(LimitsStore(None), "answer")
    s = Situation(incoming=inc, task_type="answer", budget=budget, place_key=None, place_name="Sales > General",
                  audience=frozenset({"u1"}), audience_names=["Rachitaa"], now=datetime(2026, 12, 4, 10, 0),
                  history=[], speakers=[])
    text = situation_text(s)
    assert "quote-replied to an earlier message (id 1700000000001)" in text
    assert text.index("quote-replied") < text.index("The new message from Rachitaa")
    inc.quoted_id = None
    assert "quote-replied" not in situation_text(s)


def test_the_working_card_comes_sooner_in_channels(tmp_path):
    lim = LimitsStore(tmp_path / "limits.toml").get().agent
    assert lim.working_card_channel_after_s <= 2 < lim.working_card_after_s


def test_people_leave_meeting_chats_too(client):
    state = client.get("/api/state", params={"as": "prince"}).json()
    meeting = next((c for c in state["chats"] if c.get("kind") == "meeting"), None)
    if meeting is None:
        pytest.skip("no meeting chat for Prince in this world")
    other = next(p for p in meeting["members"] if p not in ("prince", "max"))
    r = client.post(f"/api/chats/{meeting['id']}/members", json={"as": "prince", "person": other, "action": "remove"})
    assert r.status_code == 200 and r.json()["changed"]
    assert client.post("/api/chats/max-prince/members",
                       json={"as": "prince", "person": "karthi", "action": "add"}).status_code == 400
