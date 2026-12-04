"""Removing a decision (Step 10): who may, twice, a chain, logging it again, a real deletion in Teams (never an aged-out
message), "forget this", and gone everywhere: the log, the Plans tab, the digest, the list tool, the thread summary."""

from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from limits import LimitsStore
from max import sim_routes
from max.agent import sweeps
from max.knowledge import read
from max.knowledge.pieces import plain_text
from max.memory.forget import forget_message
from max.plans import decisions as dec
from max.setup import routes
from max.setup.service import Setup
from max.store import connect, latest_all
from max.store import knowledge as kn
from max.store import memory as mem
from max.store import plans as ps
from teams_sim.cloud import store as sim_store
from teams_sim.cloud.bot_connector import guid
from tests.unit.test_agent import ID, last_tool, place, say, tool_call, world  # noqa: F401 (world: the fixture)
from tests.unit.test_plans import ask, fresh, in_place, make


def run(world, coro):
    return world["loop"].run_until_complete(coro)


def add(conn, place_key, what, mid, *, replaces=None, by="prince", logged="prince", root=None, at=None):
    return ps.add_decision(conn, place_key=place_key, thread_root=root, topic="launch date", what=what, quote=what,
                           message_id=mid, decided_by=ID(by), decided_by_name=by.capitalize(), logged_by=ID(logged),
                           logged_by_name=logged.capitalize(), replaces=replaces,
                           decided_at=at or datetime.now(timezone.utc).isoformat(timespec="seconds"))


@pytest.fixture
def su(world, tmp_path):
    k = world["k"]
    before = k.limits
    k.limits = LimitsStore(user_file=tmp_path / "own.toml")
    fresh(world)
    s = Setup(k, None, SimpleNamespace(max_home_team=guid("team", "planning"), setup_admins={ID("karthi")}))
    s.start = lambda: None
    yield s
    fresh(world)
    k.limits = before


# ---------------------------------------------------------------- pure: the log

def test_remove_in_a_chain(tmp_path):
    conn = connect(tmp_path / "x.db")
    a = add(conn, "chat:x", "Launch 2 Jan", "m1")
    b = add(conn, "chat:x", "Launch 7 Jan", "m2", replaces=a)
    c = add(conn, "chat:x", "Launch 9 Jan", "m3", replaces=b)
    assert dec.remove(conn, b, by="u", by_name="U", why="asked") is None          # the middle one
    assert ps.decision(conn, c)["replaces"] == a and ps.decision(conn, a)["replaced_by"] == c
    assert ps.decision(conn, a)["state"] == "replaced" and ps.decision(conn, c)["state"] == "active"
    assert [d["id"] for d in ps.decisions(conn, {"chat:x"})] == [c, a]
    restored = dec.remove(conn, c, by="u", by_name="U", why="asked")              # the active one: A comes back
    assert restored["id"] == a and ps.decision(conn, a)["state"] == "active"
    gone = ps.decision(conn, b)
    assert (gone["state"], gone["removed_by"], gone["removed_why"]) == ("removed", "u", "asked") and gone["removed_at"]


def test_remove_twice(world, su):
    conn = world["k"].conn
    models = place(world["k"], "Product Planning > New models")
    d = add(conn, models["key"], "Launch 2 Jan", "m1")
    dec.remove(conn, d, by="u", by_name="U", why="asked")
    with pytest.raises(dec.AlreadyRemoved):
        dec.remove(conn, d, by="u", by_name="U", why="asked")
    d2 = add(conn, models["key"], "Launch 3 Jan", "m2")
    first = run(world, routes.remove(su, ID("prince"), d2, models["graph_id"], "asked"))
    second = run(world, routes.remove(su, ID("prince"), d2, models["graph_id"], "asked"))
    assert first == (200, {"ok": True, "removed": d2, "restored": None})
    assert second == (409, {"error": "already removed"})


def test_relog_after_remove(world, su):
    conn = world["k"].conn
    models = place(world["k"], "Product Planning > New models")
    d = add(conn, models["key"], "Launch 2 Jan", "m1")
    assert ps.logged(conn, models["key"], "m1", "Launch 2 Jan")["id"] == d
    dec.remove(conn, d, by="u", by_name="U", why="asked")
    assert ps.logged(conn, models["key"], "m1", "Launch 2 Jan") is None             # it may be logged again
    again = add(conn, models["key"], "Launch 2 Jan", "m1")
    assert [x["id"] for x in ps.decisions(conn, {models["key"]})] == [again]


# ---------------------------------------------------------------- who may

def test_who_may_remove_a_decision(world, su):
    conn = world["k"].conn
    models = place(world["k"], "Product Planning > New models")

    def attempt(who):
        d = add(conn, models["key"], f"Decision for {who}", f"m-{who}", by="aiko", logged="sven")
        return run(world, routes.remove(su, ID(who), d, models["graph_id"], "asked"))[0]
    assert attempt("sven") == 200            # logged it
    assert attempt("aiko") == 200            # made it
    assert attempt("prince") == 200          # the team's owner (and a setup admin)
    assert attempt("karthi") == 200          # MAX_SETUP_ADMINS
    assert attempt("lena") == 403            # in the channel, nothing else
    assert attempt("praga") == 403           # not in the channel
    d = add(conn, models["key"], "Other channel", "m-x")
    assert run(world, routes.remove(su, ID("prince"), d, "19:pp-pricing@thread.tacv2", "asked"))[0] == 404
    assert run(world, routes.remove(su, ID("prince"), 999999, None, "asked"))[0] == 404


def test_logger_or_decider_removes_without_asking_teams_who_owns_what(world, su, monkeypatch):
    conn = world["k"].conn
    models = place(world["k"], "Product Planning > New models")

    async def down(team_id):
        raise httpx.ConnectError("Teams down")
    monkeypatch.setattr(world["k"], "owners_of_team", down)       # owners unknown: only the setup check needs them
    d = add(conn, models["key"], "Logged by Sven", "m-sven", by="aiko", logged="sven")
    assert run(world, routes.remove(su, ID("sven"), d, models["graph_id"], "asked"))[0] == 200
    d = add(conn, models["key"], "Made by Aiko", "m-aiko", by="aiko", logged="sven")
    assert run(world, routes.remove(su, ID("aiko"), d, models["graph_id"], "asked"))[0] == 200
    d = add(conn, models["key"], "Someone else's", "m-lena", by="aiko", logged="sven")
    assert run(world, routes.remove(su, ID("lena"), d, models["graph_id"], "asked"))[0] == 503   # never by default


# ---------------------------------------------------------------- a real deletion only

def _human_message(k, name):
    p = place(k, name)
    m = next(m for m in reversed(kn.messages_in(k.conn, p["key"]))
             if (m.get("from") or {}).get("user") and len(plain_text(m.get("body")).split()) >= 3)
    return p, m


def test_deleted_message_removes_its_decision(world, su):
    k = world["k"]
    p, m = _human_message(k, "New model sync")
    old = add(k.conn, p["key"], "Launch 2 Jan", "older-message")
    new = add(k.conn, p["key"], "Launch 9 Jan", m["id"], replaces=old)
    sim_store.delete(world["sim"].state.conn, m["id"])
    chat = p["graph_id"]
    run(world, k.sync._fetch(f"chats('{chat}')/messages('{m['id']}')", "deleted"))
    gone = ps.decision(k.conn, new)
    assert gone["state"] == "removed" and gone["removed_why"] == "message deleted"
    assert ps.decision(k.conn, old)["state"] == "active"                              # the one it replaced is back
    # the nightly read sees a deleted message (Graph's deletedDateTime) the same way
    other = add(k.conn, p["key"], "Price list 1 Dec", "m-read")
    run(world, read._keep(k.conn, p["key"], {"id": "m-read", "deletedDateTime": "2026-11-27T01:00:00Z",
                                             "body": {"contentType": "html", "content": ""}}))
    assert ps.decision(k.conn, other)["state"] == "removed"


def test_aged_out_message_keeps_decision(world, su):
    k = world["k"]
    p, m = _human_message(k, "New model sync")
    d = add(k.conn, p["key"], "Launch 2 Jan", m["id"])
    seen = {r["item_id"] for r in latest_all(k.conn, "message") if r["item_id"] != f"{p['key']}#{m['id']}"}
    read._forget_vanished(k.conn, seen, {f["item_id"] for f in kn.current_files(k.conn)})   # gone from the window
    assert ps.decision(k.conn, d)["state"] == "active"
    from max.store import put_raw
    put_raw(k.conn, "message", f"{p['key']}#{m['id']}", m)                         # (back for the next tests)


def test_forget_removes_decision(world, su):
    k = world["k"]
    p, m = _human_message(k, "Product Planning > New models")
    d = add(k.conn, p["key"], "Launch 2 Jan", m["id"])
    out = run(world, forget_message(k, p["key"], m["id"], by=ID("prince")))
    assert out["decisions_removed"] == 1
    gone = ps.decision(k.conn, d)
    assert gone["state"] == "removed" and gone["removed_why"] == "forgotten" and gone["removed_by"] == ID("prince")


# ---------------------------------------------------------------- gone everywhere

def test_removed_decision_is_gone_everywhere(world, su, tmp_path, meter):
    k = world["k"]
    models = place(k, "Product Planning > New models")
    keep = add(k.conn, models["key"], "Spec sheet stays as is", "m-keep")
    d = add(k.conn, models["key"], "Raptor launch moves to 9 Jan", "m-gone", root="m-gone")
    key = f"{models['key']}#m-gone"                                                  # its thread's memory
    mem.activate(k.conn, key, models["key"])
    mem.save(k.conn, key, items=[{"id": "D1", "section": "decisions", "text": "Raptor launch moves to 9 Jan",
                                  "sources": ["m-gone"], "state": "open"}], seen=[], updates=0)
    assert run(world, routes.remove(su, ID("prince"), d, models["graph_id"], "asked"))[0] == 200
    assert [x["id"] for x in ps.decisions(k.conn, {models["key"]})] == [keep]        # the log
    assert mem.thread(k.conn, key)["items"][0]["state"] == "closed"                  # the thread summary line

    async def plans_tab():                                                         # the Plans tab
        web = FastAPI()
        sim_routes.register(web, k, None, None, su)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web), base_url="http://max") as c:
            return (await c.get("/plans", params={"user": ID("prince"), "channel": models["graph_id"]})).json()
    tab = run(world, plans_tab())
    assert [x["id"] for x in tab["decisions"]] == [keep] and tab["decisions"][0]["can_remove"] is True
    channels = [p for p in kn.places(k.conn) if p.get("team_id") == models["team_id"] and not p["private"]]
    members = set(models["members"])
    card = sweeps.digest_card(k.conn, k.limits.get(), "Product Planning", channels, members,
                              datetime.now(timezone.utc), k.tz)                    # the digest
    import json
    assert "9 Jan" not in json.dumps(card, ensure_ascii=False) and "Spec sheet" in json.dumps(card, ensure_ascii=False)
    answers, brain, _ = make(world, tmp_path, meter, [tool_call("list_decisions", topic="launch"),
                                                      say("ok\nSTATUS: answered")])
    rid, out = ask(world, answers, in_place(k, "prince", "Product Planning > New models", "@Max what did we decide?"))
    listed = last_tool(brain.turns[-1])
    assert "9 Jan" not in listed and f"D{d}" not in listed                      # the list tool, so never in answers
    assert "Spec sheet" in listed


def test_answer_never_uses_removed_decision(world, su, tmp_path, meter):
    k = world["k"]
    models = place(k, "Product Planning > New models")
    d = add(k.conn, models["key"], "Prices drop 10% in December", "m-price")
    dec.remove(k.conn, d, by=ID("prince"), by_name="Prince", why="asked")
    answers, brain, _ = make(world, tmp_path, meter, [tool_call("list_decisions", topic="prices"),
                                                      lambda turns: say(f"{last_tool(turns)[:60]}\nSTATUS: answered")])
    rid, out = ask(world, answers, in_place(k, "prince", "Product Planning > New models", "@Max what about prices?"))
    from max.store import runs as rs
    trail = " ".join(str(s) for s in rs.trail(k.conn, rid))
    assert f"decision:{d}" not in trail and "Prices drop 10%" not in last_tool(brain.turns[-1])
    assert "Prices drop" not in (rs.get(k.conn, rid)["answer"] or "")
