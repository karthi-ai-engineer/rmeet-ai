"""Places on/off and their history (Step 10): a place turned off is hidden at once and forgotten everywhere (search,
answers, digest, decisions list, facts, thread summaries, files) but its decisions only hidden; on again, or a longer
history: read back at once (also after a restart); a shorter history forgets the older messages. Each test has its
own copy of the read world (it changes what Max has read)."""

from datetime import datetime, time
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from limits import LimitsStore
from max.agent import sweeps
from max.graph.client import path
from max.knowledge.pieces import plain_text
from max.setup.service import Setup
from max.store import knowledge as kn
from max.store import latest_raw
from max.store import memory as mem
from max.store import plans as ps
from max.store import setup as ss
from teams_sim.cloud.bot_connector import guid
from tests import world_copy
from tests.unit.test_agent import ID, Brain, Out, last_tool, limits_with, personal, place, say, tool_call
from tests.unit.test_agent import first_source  # noqa: F401
from max.agent.service import Answers
from max.llm import LLM

PINNED = datetime.combine(datetime.fromisoformat(world_copy.DAY).date(), time(23, 59), ZoneInfo("Asia/Tokyo"))


@pytest.fixture
def w(tmp_path, monkeypatch):
    monkeypatch.setenv("TEAMS_SIM_TODAY", world_copy.DAY)
    world_copy.quick_readers(monkeypatch)
    got = world_copy.open_a(tmp_path / "world")
    k = got["k"]
    k.limits = LimitsStore(user_file=tmp_path / "own.toml")
    k.reading_now = lambda: PINNED                    # the pinned world's reading window (as the unit conftest does)
    got["setup"] = setup_for(k)
    yield got
    got["loop"].close()


def setup_for(k):
    s = Setup(k, None, SimpleNamespace(max_home_team=guid("team", "planning"), setup_admins=set()))
    s.start = lambda: None                            # each test runs the background work itself (work_once)
    return s


def run(w, coro):
    return w["loop"].run_until_complete(coro)


def save(w, who, places):
    return run(w, w["setup"].save(ID(who), "places", {"changes": {"places": places}}))


def lead_of(p) -> str:
    """Who may change this place: a chat's member, else its team's owner."""
    if p["kind"] == "chat":
        return "rachitaa"
    return {guid("team", "planning"): "prince", guid("team", "procurement"): "praga",
            guid("team", "sales"): "rachitaa"}[p["team_id"]]


def hits(w, q, who):
    return run(w, w["k"].search(q, ID(who), top=20))


def found_in(w, q, who):
    return {h["piece"]["place_key"] for h in hits(w, q, who)}


# ---------------------------------------------------------------- off: hidden at once, then forgotten

def test_place_off_is_forgotten_everywhere(w):
    k = w["k"]
    first = hits(w, "Northwind order number", "rachitaa")[0]["piece"]
    key = first["place_key"]
    p = kn.place(k.conn, key)
    mem.activate(k.conn, f"chat:{key}" if p["kind"] == "chat" else f"thread:{key}#x", key)
    assert save(w, lead_of(p), [{"key": key, "reading": False}])[0] == 200
    assert key not in found_in(w, "Northwind order number", "rachitaa")              # hidden at once
    assert key not in kn.visible_places(k.conn, ID("rachitaa"))
    assert key not in kn.places_for_audience(k.conn, {ID("rachitaa")})
    assert run(w, w["setup"].work_once()) == 1                                         # then forgotten
    assert ss.place_setting(k.conn, key)["pending"] == ""
    raws = [r for r in k.conn.execute("SELECT item_id FROM raw_items WHERE kind = 'message' AND item_id LIKE ?",
                                      (key + "#%",))]
    assert raws and all(latest_raw(k.conn, "message", r[0])["deleted"] for r in raws)
    assert k.conn.execute("SELECT COUNT(*) FROM pieces WHERE place_key = ?", (key,)).fetchone()[0] == 0
    assert kn.files_of_place(k.conn, key) == [] and mem.threads_of_place(k.conn, key) == []
    assert all(key != p["key"] for chans in sweeps._teams(k.conn).values() for p in chans)   # the digest
    # notes from it are ignored; the nightly read leaves it alone (it stays forgotten)
    run(w, k.update())
    assert all(latest_raw(k.conn, "message", r[0])["deleted"] for r in raws)
    assert key not in found_in(w, "Northwind order number", "rachitaa")


def test_place_off_keeps_decisions(w):
    k = w["k"]
    pricing = place(k, "Product Planning > Pricing")
    d = ps.add_decision(k.conn, place_key=pricing["key"], thread_root=None, topic="price", what="Prices final",
                        quote="Prices final", message_id="m1", decided_by=ID("prince"), decided_by_name="Prince",
                        decided_at="2026-11-26T01:00:00+00:00", logged_by=ID("prince"), logged_by_name="Prince")
    assert save(w, "prince", [{"key": pricing["key"], "reading": False}])[0] == 200
    run(w, w["setup"].work_once())
    allowed = kn.places_for_audience(k.conn, set(pricing["members"]))
    assert ps.decisions(k.conn, allowed) == []                                        # hidden
    assert ps.decision(k.conn, d)["state"] == "active"                                # not removed
    from max.setup import routes
    assert run(w, routes.remove(w["setup"], ID("prince"), d, pricing["graph_id"], "asked"))[0] == 404   # hidden
    assert save(w, "prince", [{"key": pricing["key"], "reading": True}])[0] == 200
    run(w, w["setup"].work_once())
    allowed = kn.places_for_audience(k.conn, set(pricing["members"]))
    assert [x["id"] for x in ps.decisions(k.conn, allowed)] == [d]                    # back when it is on again


def test_off_place_refuses_decisions_and_plans(w, tmp_path, meter):
    k = w["k"]
    sync = place(k, "New model sync")
    assert save(w, "prince", [{"key": sync["key"], "reading": False}])[0] == 200
    brain = Brain([tool_call("record_decision", what="Launch moves to 9 Jan", topic="launch date",
                             quote="the launch moves to 9 Jan"),
                   lambda turns: say(f"{last_tool(turns)}\nSTATUS: answered")])
    answers = Answers(k, LLM(brain, meter, ["main"]), limits_with(tmp_path, rerank=False, fact_check=False))
    from max.agent.intake import Incoming
    inc = Incoming(id="q1", text="@Max we decided: the launch moves to 9 Jan", conversation_id=sync["graph_id"],
                   conversation_type="groupChat", asker_id=ID("prince"), asker_name="Prince", asker_mri="29:prince")

    async def go():
        await answers.take(inc, Out())
        await answers.wait()
    run(w, go())
    assert "not reading this place" in last_tool(brain.turns[-1])
    assert k.conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 0


# ---------------------------------------------------------------- on again, history per place, restart

def _old_thread(w, name, older_than_days, newer_than_days):
    """A thread of this channel last active between those ages (seen through Graph, as Max reads)."""
    k = w["k"]
    p = place(k, name)

    async def find():
        async for root in k.graph.all(path("teams", p["team_id"], "channels", p["graph_id"], "messages") + "?$top=50"):
            replies = [r async for r in k.graph.all(path("teams", p["team_id"], "channels", p["graph_id"], "messages",
                                                         root["id"], "replies") + "?$top=50")]
            last = max(datetime.fromisoformat((m.get("lastModifiedDateTime") or m["createdDateTime"])
                                              .replace("Z", "+00:00")) for m in [root, *replies])
            age = (PINNED - last).days
            words = plain_text(root.get("body")).split()
            if newer_than_days > age >= older_than_days and len(words) >= 4 and (root.get("from") or {}).get("user"):
                return root
        return None
    return p, run(w, find())


def test_history_per_place(w):
    k = w["k"]
    for name in ("Product Planning > General", "Product Planning > New models", "Product Planning > Pricing",
                 "Procurement > General", "Procurement > Suppliers", "Sales > General", "Sales > Big accounts"):
        p, old = _old_thread(w, name, 31, 89)
        if old is not None:
            break
    assert old is not None, "the world has no thread 31-89 days old"
    key = f"{p['key']}#{old['id']}"
    assert latest_raw(k.conn, "message", key) is None                               # outside the 30 days
    status, body = save(w, lead_of(p), [{"key": p["key"], "history_days": 90}])
    assert status == 200 and "back to 90 days" in body["note"]
    assert run(w, w["setup"].work_once()) == 1                                         # read back at once
    assert latest_raw(k.conn, "message", key) is not None
    words = " ".join(plain_text(old.get("body")).split()[:6])
    member = next(m for m in p["members"])
    assert any(h["piece"]["place_key"] == p["key"] for h in run(w, k.search(words, member, top=20)))
    run(w, k.update())                                                               # the nightly read keeps it
    assert not latest_raw(k.conn, "message", key)["deleted"]
    assert save(w, lead_of(p), [{"key": p["key"], "history_days": 15}])[0] == 200
    run(w, w["setup"].work_once())                                                   # shorter: older ones forgotten
    assert latest_raw(k.conn, "message", key)["deleted"]
    assert not any(h["piece"]["place_key"] == p["key"] and old["id"] in str(h["piece"].get("item_key", ""))
                   for h in run(w, k.search(words, member, top=20)))


def test_place_on_read_resumes_after_restart(w):
    k = w["k"]
    sync = place(k, "New model sync")
    assert save(w, "prince", [{"key": sync["key"], "reading": False}])[0] == 200
    run(w, w["setup"].work_once())
    assert kn.messages_in(k.conn, sync["key"]) == []
    assert save(w, "prince", [{"key": sync["key"], "reading": True}])[0] == 200
    assert ss.place_setting(k.conn, sync["key"])["pending"] == "read"                # Max stops here
    again = setup_for(k)                                                             # ... and starts again
    v = run(w, again.get(ID("prince")))[1]
    assert next(p for p in v["places"] if p["key"] == sync["key"])["state"] == "reading"
    assert run(w, again.work_once()) == 1
    assert kn.messages_in(k.conn, sync["key"]) and ss.place_setting(k.conn, sync["key"])["pending"] == ""


def test_answer_checks_with_place_off(w, tmp_path, meter):
    k = w["k"]
    first = hits(w, "Northwind order number", "rachitaa")[0]["piece"]
    name = "Product Planning > Pricing" if place(k, "Product Planning > Pricing")["key"] != first["place_key"] \
        else "Product Planning > General"
    off = place(k, name)["key"]                                     # a place Rachitaa is in, not the answer's one
    assert save(w, "prince", [{"key": off, "reading": False}])[0] == 200
    run(w, w["setup"].work_once())
    from tests.unit.test_agent import first_source as fs
    brain = Brain([tool_call("search_knowledge", query="Northwind order number"),
                   lambda turns: say(f"Northwind's order number is **NW-26-0418** [{fs(turns)}].\nSTATUS: answered")])
    answers = Answers(k, LLM(brain, meter, ["main"]), limits_with(tmp_path, rerank=False, fact_check=False))
    out = Out()

    async def go():
        rid = await answers.take(personal(k, "rachitaa", "What's Northwind's order number?"), out)
        await answers.wait()
        return rid
    rid = run(w, go())
    from max.store import runs as rs
    r = rs.get(k.conn, rid)
    assert r["state"] == "done" and "NW-26-0418" in r["answer"] and "not sure" not in r["answer"].lower()
    assert "There is no source" not in " ".join(str(s) for s in rs.trail(k.conn, rid))
