"""The setup page for the team lead (Step 10), offline and free, over the real simulated world: who may change what,
bad values, saves at once, a locked file, Teams down, restarts, times applied at once, approvals per action, emoji off,
and Max pointing people to the setup page. (Places off / history: test_places_setting.py. Decisions:
test_decision_remove.py.)"""

import asyncio
import json
import threading
import time
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

import limits as limits_mod
from limits import LimitsInvalid, LimitsSaveError, LimitsStore
from max.agent import service, tools
from max.agent.jobs import Jobs
from max.clock import Clock
from max.graph.client import GraphError
from max.knowledge.service import Knowledge
from max.llm import LLM
from max.setup import routes
from max.setup import service as setup_service
from max.setup.service import NOT_ALLOWED, NOT_CONFIGURED, WHO_DOWN, Refused, Setup
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import plans as ps
from max.store import runs as rs
from max.store import setup as ss
from max.teams.style import no_emoji, strip_card, strip_emoji
from teams_sim.cloud.bot_connector import guid
from tests.unit.test_agent import (ID, Brain, Out, card_of, json_text, last_tool, limits_with, personal, place, say,
                                   tool_call, world)  # noqa: F401 (world: the fixture)
from tests.unit.test_plans import ask, click, in_place, make, plan_steps, fresh  # noqa: F401

HOME = guid("team", "planning")


@pytest.fixture
def su(world, tmp_path):
    """A Setup over the world with its own limits file; nothing left behind for the next test."""
    k = world["k"]
    before = k.limits
    k.limits = LimitsStore(user_file=tmp_path / "own.toml")
    ss.reset(k.conn)
    s = Setup(k, None, SimpleNamespace(max_home_team=HOME, setup_admins={ID("karthi")}))
    s.start = lambda: None              # the background work for places: test_places_setting.py runs it itself
    yield s
    ss.reset(k.conn)
    k.limits = before


def run(world, coro):
    return world["loop"].run_until_complete(coro)


def get(world, s, who):
    return run(world, s.get(ID(who)))[1]


def save(world, s, who, screen, changes, version=None):
    return run(world, s.save(ID(who), screen, {"version": version, "changes": changes}))


def key_of(world, name):
    return place(world["k"], name)["key"]


# ---------------------------------------------------------------- who may

def test_setup_refuses_non_admins(world, su):
    v = get(world, su, "kenji")
    assert v["viewer"]["role"] == "member" and v["can_open"] is False
    assert v["approvals"] is None and v["time"] is None and v["limits"] is None and v["style"] is None
    assert all(not p["can_change"] for p in v["places"])
    assert save(world, su, "kenji", "time", {"work_start": "08:00"}) == (403, {"error": NOT_ALLOWED})
    status, body = save(world, su, "kenji", "places",
                        {"places": [{"key": key_of(world, "Product Planning > Pricing"), "reading": False}]})
    assert status == 403 and body["error"] == NOT_ALLOWED
    assert su.limits.get().time.work_start == "09:00" and ss.changes(world["k"].conn) == []
    admin = get(world, su, "prince")
    assert admin["viewer"]["role"] == "admin" and admin["can_open"] and admin["home_team"]["name"] == "Product Planning"
    assert get(world, su, "karthi")["viewer"]["role"] == "admin"          # MAX_SETUP_ADMINS

    async def by_route():                       # the route: who is asking comes only from the header
        web = FastAPI()
        routes.register(web, su)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web), base_url="http://max") as c:
            anon = await c.get("/setup")
            mine = await c.post("/setup/time", json={"version": 0, "changes": {"work_start": "08:00"},
                                                     "as": "prince", "user": ID("prince")},
                                headers={"X-Max-User": ID("kenji")})
            return anon, mine
    anon, mine = run(world, by_route())
    assert anon.status_code == 401 and mine.status_code == 403        # a body naming someone else changes nothing


def test_other_team_owner_changes_only_own_places(world, su):
    v = get(world, su, "praga")
    assert v["viewer"]["role"] == "owner" and v["can_open"] and v["may_edit"] == \
        {"places": True, "approvals": False, "time": False, "limits": False, "style": False}
    names = {p["name"]: p for p in v["places"]}
    assert names["Procurement > Suppliers"]["can_change"] and "Product Planning > Pricing" not in names
    ok = save(world, su, "praga", "places",
              {"places": [{"key": key_of(world, "Procurement > Suppliers"), "history_days": 60}]})
    assert ok[0] == 200 and ok[1]["changed"][0]["new"] == 60
    status, body = save(world, su, "praga", "places",
                        {"places": [{"key": key_of(world, "Product Planning > Pricing"), "reading": False}]})
    assert status == 400 and "unknown place" in json.dumps(body)       # not hers: not even shown
    assert save(world, su, "praga", "approvals", {"tasks": "lead"})[0] == 403
    assert save(world, su, "praga", "limits", {"ai.daily_budget_usd": 3})[0] == 403
    assert kn.off_places(world["k"].conn) == set()


def test_chat_member_may_turn_chat_off(world, su):
    sync = key_of(world, "New model sync")
    v = get(world, su, "rachitaa")
    assert next(p for p in v["places"] if p["key"] == sync)["kind"] == "group_chat"
    assert not any(p["kind"] == "group_chat" and p["key"] != sync for p in v["places"])   # no 1:1 or meeting chats
    assert save(world, su, "kenji", "places", {"places": [{"key": sync, "reading": False}]})[0] == 400
    assert sync not in kn.off_places(world["k"].conn)
    status, body = save(world, su, "rachitaa", "places", {"places": [{"key": sync, "reading": False}]})
    assert status == 200 and sync in kn.off_places(world["k"].conn)           # hidden at once
    row = next(p for p in body["setup"]["places"] if p["key"] == sync)
    assert row["reading"] is False and row["state"] == "forgetting" and row["changed_by"]
    assert "stops reading" in body["note"]


def test_guests_are_never_admins(tmp_path):
    members = [{"userId": "real", "displayName": "Real Owner", "roles": ["owner"], "tenantId": "t1"},
               {"userId": "guest", "displayName": "Guest", "roles": ["owner", "guest"], "tenantId": "t1"},
               {"userId": "outside", "displayName": "Outside", "roles": ["owner"], "tenantId": "other"},
               {"userId": "member", "displayName": "Member", "roles": [], "tenantId": "t1"}]

    def graph(request):
        return httpx.Response(200, json={"value": members})
    from max.config import load_teams_settings
    k = Knowledge(load_teams_settings(_env_file=None, teams_mode="sim", tenant_id="t1"), tmp_path, LimitsStore(None),
                  transport=httpx.MockTransport(graph))
    assert asyncio.run(k.owners_of_team("team1")) == ["real"]           # made owner, but a guest: never counted
    assert [m["userId"] for m in members if k.is_guest(m)] == ["guest", "outside"]   # (a group chat's guests too)
    s = Setup(k, None, SimpleNamespace(max_home_team="team1", setup_admins=set()))

    async def owner_of(person):
        return (await s.who(person)).owner_of
    assert asyncio.run(owner_of("real")) == {"team1"}
    assert asyncio.run(owner_of("guest")) == asyncio.run(owner_of("outside")) == set()


def test_private_places_hidden_from_non_members(world, su):
    budget = key_of(world, "Product Planning > Budget")
    assert budget in {p["key"] for p in get(world, su, "prince")["places"]}
    other_admin = Setup(world["k"], None, SimpleNamespace(max_home_team=HOME, setup_admins={ID("kenji")}))
    assert get(world, other_admin, "kenji")["viewer"]["role"] == "admin"
    assert budget not in {p["key"] for p in get(world, other_admin, "kenji")["places"]}   # an admin, but not in it
    assert save(world, su, "prince", "places", {"places": [{"key": budget, "history_days": 60}]})[0] == 200
    assert any("Budget" in c["what"] for c in run(world, su.changes(ID("prince")))[1]["changes"])
    assert not any("Budget" in c["what"] for c in run(world, other_admin.changes(ID("kenji")))[1]["changes"])
    assert run(world, su.changes(ID("rachitaa")))[1]["changes"] == []          # not an admin, not in Budget


# ---------------------------------------------------------------- double click, restart, unclear results

def test_two_saves_at_once(world, su):
    v = get(world, su, "prince")["version"]

    async def both():
        return await asyncio.gather(su.save(ID("prince"), "time", {"version": v, "changes": {"work_start": "08:00"}}),
                                    su.save(ID("karthi"), "limits", {"version": v,
                                                                     "changes": {"ai.daily_budget_usd": 2.0}}))
    a, b = run(world, both())
    assert a[0] == b[0] == 200
    lim = su.limits.get()
    assert lim.time.work_start == "08:00" and lim.ai.daily_budget_usd == 2.0        # both, nothing half saved
    assert [c["field"] for c in ss.changes(world["k"].conn)] == ["ai.daily_budget_usd", "time.work_start"]
    v = get(world, su, "prince")["version"]

    async def same_field():
        return await asyncio.gather(su.save(ID("prince"), "time", {"version": v, "changes": {"nightly_check_at": "03:00"}}),
                                    su.save(ID("karthi"), "time", {"version": v, "changes": {"nightly_check_at": "04:00"}}))
    first, second = run(world, same_field())
    assert first[0] == 200 and second[0] == 409 and second[1]["error"].startswith("Changed meanwhile by ")
    assert su.limits.get().knowledge.nightly_check_at == "03:00" and second[1]["setup"]["version"] > v

    store = LimitsStore(user_file=su.limits.user_file)          # two programs saving at once (threads)
    errors = []

    def one(section, name, value):
        try:
            store.update({section: {name: value}})
        except Exception as e:
            errors.append(e)
    ts = [threading.Thread(target=one, args=("messages", "chases_per_task_per_day", 2)),
          threading.Thread(target=one, args=("search", "max_searches_per_question", 4))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    fresh_store = LimitsStore(user_file=su.limits.user_file)
    assert not errors and fresh_store.get().messages.chases_per_task_per_day == 2 and \
        fresh_store.get().search.max_searches_per_question == 4
    assert not list(su.limits.user_file.parent.glob("*.tmp")) and not list(su.limits.user_file.parent.glob("*.lock"))


def test_setup_survives_restart(world, su):
    pricing = key_of(world, "Product Planning > Pricing")
    assert save(world, su, "prince", "time", {"team_timezone": "Europe/Berlin", "digest_day": "Tue"})[0] == 200
    assert save(world, su, "prince", "places", {"places": [{"key": pricing, "reading": False}]})[0] == 200
    again = Setup(world["k"], None, SimpleNamespace(max_home_team=HOME, setup_admins=set()))
    world["k"].limits = LimitsStore(user_file=su.limits.user_file)               # Max started again
    v = get(world, again, "prince")
    assert v["time"]["team_timezone"] == "Europe/Berlin" and v["time"]["digest"]["day"] == "Tue"
    assert next(p for p in v["places"] if p["key"] == pricing)["reading"] is False
    assert pricing in kn.off_places(world["k"].conn)


def test_locked_settings_file(world, su, monkeypatch):
    def locked(*a, **kw):
        raise PermissionError("in use")
    monkeypatch.setattr(limits_mod.os, "replace", locked)
    monkeypatch.setattr(limits_mod.time, "sleep", lambda s: None)
    status, body = save(world, su, "prince", "time", {"work_start": "08:00"})
    assert status == 503 and body == {"error": "The settings file is in use: try again"}
    assert su.limits.get().time.work_start == "09:00" and ss.changes(world["k"].conn) == []
    assert not list(su.limits.user_file.parent.glob("*.tmp"))
    with pytest.raises(LimitsSaveError):
        su.limits.update({"time": {"work_start": "08:00"}})


def test_owner_check_down_refuses(world, su, monkeypatch):
    async def down(team_id):
        raise httpx.ConnectError("Teams down")
    monkeypatch.setattr(world["k"], "owners_of_team", down)
    v = get(world, su, "prince")
    assert v["problem"] == WHO_DOWN and v["can_open"] is False and v["places"] == []
    assert save(world, su, "prince", "time", {"work_start": "08:00"}) == (503, {"error": WHO_DOWN})
    assert save(world, su, "karthi", "time", {"work_start": "08:00"}) == (503, {"error": WHO_DOWN})   # never by default
    assert su.limits.get().time.work_start == "09:00"


def test_home_team_not_configured(world, su):
    none = Setup(world["k"], None, SimpleNamespace(max_home_team="", setup_admins={ID("karthi")}))
    v = get(world, none, "prince")
    assert v["viewer"]["role"] == "owner" and v["home_team"]["problem"] == NOT_CONFIGURED
    assert get(world, none, "karthi")["viewer"]["role"] == "admin"             # MAX_SETUP_ADMINS still work
    gone = Setup(world["k"], None, SimpleNamespace(max_home_team=guid("team", "nope"), setup_admins=set()))
    assert get(world, gone, "prince")["home_team"] == {"name": "", "ok": False, "problem": NOT_CONFIGURED}


def test_setup_reset_undoes_everything(world, su, monkeypatch):
    su.limits.update({"ai": {"daily_budget_usd": 3.0}})                    # an own edit from before the setup page
    budget = key_of(world, "Product Planning > Budget")
    pricing = key_of(world, "Product Planning > Pricing")
    assert save(world, su, "prince", "limits", {"ai.daily_budget_usd": 2.0})[0] == 200
    assert save(world, su, "prince", "approvals", {"tasks": "lead"})[0] == 200
    assert save(world, su, "prince", "style", {"emoji": False})[0] == 200
    assert save(world, su, "prince", "places", {"places": [{"key": budget, "history_days": 60},
                                                           {"key": pricing, "reading": False}]})[0] == 200
    reads, trims = [], []

    async def read_place(key, days, locked=False):
        reads.append((key, days))

    async def refresh_index(locked=False):
        pass
    monkeypatch.setattr(world["k"], "read_place", read_place, raising=False)   # (the work itself: test_places_setting)
    monkeypatch.setattr(world["k"], "refresh_index", refresh_index)
    monkeypatch.setattr(setup_service, "forget_place", lambda k, key, before=None: trims.append((key, before)))
    out = run(world, su.reset())
    lim = su.limits.get()
    assert lim.ai.daily_budget_usd == 3.0 and lim.approvals.tasks == "asker" and lim.style.emoji is True
    assert "approvals" not in su.limits.user_file.read_text(encoding="utf-8")       # the setup keys are gone
    assert ss.changes(world["k"].conn) == [] and ss.place_settings(world["k"].conn) == {}
    assert reads == [(pricing, 30)] and out["places"] == 2                         # off: read back with the default
    assert [k for k, _ in trims] == [budget] and trims[0][1] is not None           # 60 days: older than 30 forgotten


def test_setup_reset_keeps_the_log_when_the_file_fails(world, su, monkeypatch):
    assert save(world, su, "prince", "style", {"emoji": False})[0] == 200
    real = su.limits.remove

    def locked(names):
        raise LimitsSaveError("limits.toml is in use by another program")
    monkeypatch.setattr(su.limits, "remove", locked)
    with pytest.raises(Refused) as e:
        run(world, su.reset())
    assert e.value.status == 503 and "try again" in e.value.body["error"]
    assert len(ss.changes(world["k"].conn)) == 1 and su.limits.get().style.emoji is False   # nothing half undone

    async def by_route():
        web = FastAPI()
        routes.register(web, su)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web), base_url="http://max") as c:
            return await c.post("/setup/reset", json={})
    answer = run(world, by_route())
    assert answer.status_code == 503 and "try again" in answer.json()["error"]          # a clear answer, not a 500
    monkeypatch.setattr(su.limits, "remove", real)
    assert run(world, su.reset())["ok"] and ss.changes(world["k"].conn) == [] and su.limits.get().style.emoji is True


# ---------------------------------------------------------------- bad, past and far input

def test_limits_out_of_range_refused(world, su):
    main = get(world, su, "prince")["limits"]["main"]
    assert len(main) == 8 and all(r["min"] is not None and r["max"] is not None for r in main)
    assert sum(bool(r["why"]) for r in main) >= 5                               # from limits.toml's comments
    for r in main:
        for bad in (r["min"] - 1, r["max"] + 1, "abc"):
            status, body = save(world, su, "prince", "limits", {r["field"]: bad})
            assert status == 400 and r["field"] in body["fields"], (r["field"], bad, body)
    assert not su.limits.user_file.exists() and ss.changes(world["k"].conn) == []
    with pytest.raises(LimitsInvalid) as e:
        su.limits.update({"ai": {"daily_budget_usd": -1}})
    assert e.value.fields == {"ai.daily_budget_usd": "must be 0 or more"} and "daily_budget_usd" in str(e.value)
    assert save(world, su, "prince", "limits", {"ai.daily_budget_usd": 2.5})[0] == 200


def test_bad_setup_values_refused(world, su):
    def fields(screen, changes):
        status, body = save(world, su, "prince", screen, changes)
        assert status == 400, body
        return body["fields"]
    assert "work_end" in fields("time", {"work_end": "08:00"})                      # before the start (09:00)
    assert "unknown time zone" in fields("time", {"team_timezone": "Mars/Base"})["team_timezone"]
    assert "work_days" in fields("time", {"work_days": []})
    pricing = key_of(world, "Product Planning > Pricing")
    assert "15 / 30 / 60 / 90" in fields("places", {"places": [{"key": pricing, "history_days": 45}]})[pricing]
    assert "post_elsewhere" in fields("approvals", {"post_elsewhere": "boss"})
    assert fields("places", {"places": [{"key": "channel:nope/x", "reading": False}]}) == \
        {"channel:nope/x": "unknown place"}
    assert fields("style", {"colour": "blue"}) == {"colour": "is not a setting here"}
    assert fields("limits", {"ai.nope": 1}) == {"ai.nope": "is not a known limit"}
    assert ss.changes(world["k"].conn) == [] and not su.limits.user_file.exists()
    assert save(world, su, "prince", "approvals", {"post_elsewhere": "lead", "tasks": "either"})[0] == 200
    v = get(world, su, "prince")["approvals"]
    assert (v["post_elsewhere"], v["tasks"]) == ("lead", "either") and [f["action"] for f in v["fixed"]] == \
        ["email", "meetings"]


def test_time_edges(world, su):
    assert "nightly_check_at" in save(world, su, "prince", "time", {"nightly_check_at": "24:00"})[1]["fields"]
    assert "digest_day" in save(world, su, "prince", "time", {"digest_day": "Funday"})[1]["fields"]
    status, body = save(world, su, "prince", "time", {"work_start": "00:00", "work_end": "23:59",
                                                      "work_days": ["Sun", "Mon"]})
    assert status == 200 and su.limits.get().time.work_days == "Mon,Sun"
    assert {c["field"]: c["new"] for c in body["changed"]}["work_days"] == ["Mon", "Sun"]
    assert get(world, su, "prince")["time"]["work_end"] == "23:59"


# ---------------------------------------------------------------- applied at once

def _with_jobs(world, su):
    jobs = Jobs(world["k"].conn, su.limits, clock=Clock())
    from max.agent import sweeps
    sweeps.ensure(jobs)
    su.answers = SimpleNamespace(jobs=jobs)
    return jobs


def _digest(world):
    return dict(world["k"].conn.execute("SELECT * FROM jobs WHERE kind = 'digest' AND owner = ''").fetchone())


def test_time_zone_change_applies_at_once(world, su):
    k = world["k"]
    jobs = _with_jobs(world, su)

    async def go():
        nightly = asyncio.create_task(k.sync.nightly())
        await asyncio.sleep(0.05)
        tz_before = k.sync.next_nightly.tzinfo.key
        due_before = _digest(world)["due_at"]
        assert (await su.save(ID("prince"), "time", {"changes": {"team_timezone": "Europe/Berlin"}}))[0] == 200
        await asyncio.sleep(0.05)
        tz_after = k.sync.next_nightly.tzinfo.key
        nightly.cancel()
        return tz_before, tz_after, due_before, _digest(world)
    tz_before, tz_after, due_before, digest = run(world, go())
    assert (tz_before, tz_after) == ("Asia/Tokyo", "Europe/Berlin")
    assert digest["tz"] == "Europe/Berlin" and digest["due_at"] != due_before
    assert jobs.hours().tz.key == "Europe/Berlin"                              # working hours follow too
    jobs.conn.execute("DELETE FROM jobs WHERE owner = ''")


def test_schedule_changes_apply_at_once(world, su):
    k = world["k"]
    _with_jobs(world, su)

    async def go():
        nightly = asyncio.create_task(k.sync.nightly())
        await asyncio.sleep(0.05)
        before = k.sync.next_nightly
        assert (await su.save(ID("prince"), "time", {"changes": {"nightly_check_at": "05:30", "digest_time": "16:15",
                                                                 "digest_day": "Wed"}}))[0] == 200
        await asyncio.sleep(0.05)
        after = k.sync.next_nightly
        nightly.cancel()
        return before, after
    before, after = run(world, go())
    assert before.strftime("%H:%M") == "02:00" and after.strftime("%H:%M") == "05:30"   # not after the next run
    digest = _digest(world)
    repeat = json.loads(digest["repeat"])
    assert repeat["at"] == "16:15" and repeat["days"] == ["Wed"]
    assert datetime.fromisoformat(digest["due_at"]).astimezone(k.tz).strftime("%a %H:%M") == "Wed 16:15"
    k.conn.execute("DELETE FROM jobs WHERE owner = ''")


# ---------------------------------------------------------------- approvals per action

def _approvals(tmp_path, **values):
    with open(tmp_path / "limits.toml", "a", encoding="utf-8") as f:
        f.write("\n[approvals]\n" + "".join(f'{k} = "{v}"\n' for k, v in values.items()))


class Private(Out):
    def __init__(self):
        super().__init__()
        self.where = []


def post_run(world, tmp_path, meter, who, prepare=None, **approvals):
    brain = Brain([tool_call("post_message", text="Team lunch on Friday.", place="Product Planning > General"),
                   lambda turns: say(f"{last_tool(turns)}\nSTATUS: answered")])
    answers = service.Answers(world["k"], LLM(brain, meter, ["main"]),
                              limits_with(tmp_path, rerank=False, fact_check=False))
    _approvals(tmp_path, **approvals)
    elsewhere = Private()

    def out_to(run_, conversation):
        elsewhere.where.append(conversation)
        return elsewhere

    async def open_personal(person, service_url=""):
        return f"a:{person}"
    answers.out_to, answers.open_personal = out_to, open_personal
    if prepare is not None:
        prepare(answers)
    out, inc = Out(), personal(world["k"], who, "Tell Product Planning General: team lunch on Friday")
    inc.asker_mri = f"29:{who}"

    async def go():
        rid = await answers.take(inc, out)
        await answers.wait()
        return rid
    rid = run(world, go())
    cards = cs.for_run(world["k"].conn, rid, "approval")
    return {"rid": rid, "answers": answers, "out": out, "elsewhere": elsewhere, "card": cards[0] if cards else None,
            "inc": inc}


def test_approvals_follow_setup(world, tmp_path, meter):
    k = world["k"]
    asker = post_run(world, tmp_path, meter, "rachitaa", post_elsewhere="asker")
    assert asker["card"]["allowed"] == [ID("rachitaa")] and asker["card"]["conversation"] == asker["inc"].conversation_id
    (tmp_path / "e").mkdir()
    either = post_run(world, tmp_path / "e", meter, "rachitaa", post_elsewhere="either")
    assert sorted(either["card"]["allowed"]) == sorted([ID("rachitaa"), ID("prince")])
    assert either["card"]["conversation"] == either["inc"].conversation_id          # the asker is here
    (tmp_path / "l").mkdir()
    lead = post_run(world, tmp_path / "l", meter, "rachitaa", post_elsewhere="lead")
    card = lead["card"]
    assert card["allowed"] == [ID("prince")] and card["conversation"] == f"a:{ID('prince')}"   # Prince's own 1:1
    assert any("Waiting for Prince" in (a.text or "") for a in lead["out"].posted)
    assert rs.get(k.conn, lead["rid"])["state"] == "waiting_approval"

    async def press(who, conversation):
        got = await lead["answers"].card_action(card["id"], "approve", ID(who), who.capitalize(), lead["elsewhere"],
                                                conversation=conversation)
        await lead["answers"].wait()
        return got
    assert run(world, press("prince", lead["inc"].conversation_id)) == ("message", "This card is no longer active.")
    assert run(world, press("rachitaa", card["conversation"]))[1].startswith("Only Prince")
    kind, done = run(world, press("prince", card["conversation"]))
    assert kind == "card" and "19:pp-general@thread.tacv2" in lead["elsewhere"].where
    assert lead["elsewhere"].where[-1] == lead["inc"].conversation_id       # the run goes on in Rachitaa's chat
    assert rs.get(k.conn, lead["rid"])["state"] == "done"
    assert cs.get(k.conn, asker["card"]["id"])["allowed"] == [ID("rachitaa")]   # waiting cards keep their approvers


def test_lead_approval_when_owners_unknown(world, tmp_path, meter, monkeypatch):
    async def down(place_key):
        raise httpx.ConnectError("Teams down")
    monkeypatch.setattr(world["k"], "team_owners", down)
    p = post_run(world, tmp_path, meter, "rachitaa", post_elsewhere="lead")
    assert p["card"] is None and p["elsewhere"].posted == []
    assert "can't check who the team lead is" in rs.get(world["k"].conn, p["rid"])["answer"]


def test_task_approvals_follow_setup_and_the_plan_owner_stays_the_asker(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    _approvals(tmp_path, tasks="lead")
    rid, out = ask(world, answers, in_place(k, "karthi", "Product Planning > New models", "@Max make a plan from this"))
    approval = cs.for_run(k.conn, rid, "task_approval")[0]
    assert approval["allowed"] == [ID("prince")]                                # the team lead, in this channel
    assert click(world, answers, approval["id"], "approve", "karthi", out)[1].startswith("Only Prince")
    kind, done = click(world, answers, approval["id"], "approve", "prince", out)
    from max.store import plans as ps
    plan = ps.plans_in(k.conn, {place(k, "Product Planning > New models")["key"]})[0]
    assert plan["owner"] == ID("karthi")                                       # the asker owns the plan
    fresh(world)


# ---------------------------------------------------------------- emoji off, settings only on the page

def test_emoji_off(world, tmp_path, meter):
    assert strip_emoji("✅ Done 📌 Recorded · 15 → 16 ✓") == "Done Recorded · 15 → 16 ✓"
    card = {"type": "AdaptiveCard", "body": [{"type": "TextBlock", "text": "📅 Tue 1 Dec ⚠️ late"}],
            "actions": [{"title": "👍 Yes", "verb": "ok", "data": {"card": "x", "note": "🔍"}}]}
    assert json_text(strip_card(card)).count("📅") == 0 and strip_card(card)["actions"][0]["data"]["note"] == "🔍"

    def ask_once(emoji: bool, sub: str):
        (tmp_path / sub).mkdir()
        brain = Brain([say("✅ Prices are final 📌\nSTATUS: answered")])
        lim = limits_with(tmp_path / sub, rerank=False, fact_check=False)
        with open(tmp_path / sub / "limits.toml", "a", encoding="utf-8") as f:
            f.write(f"\n[style]\nemoji = {str(emoji).lower()}\n")
        answers = service.Answers(world["k"], LLM(brain, meter, ["main"]), lim)
        out = Out()

        async def go():
            await answers.take(personal(world["k"], "prince", "Are prices final?"), out)
            await answers.wait()
        run(world, go())
        return brain, out
    brain, out = ask_once(False, "off")
    assert out.posted[-1].text.startswith("Prices are final") and "✅" not in out.posted[-1].text
    assert service.NO_EMOJI in brain.systems[0]
    brain, out = ask_once(True, "on")
    assert "✅" in out.posted[-1].text and service.NO_EMOJI not in brain.systems[0]
    from max.teams.answer import card_activity
    sent = no_emoji(card_activity(card))
    assert "📅" not in json_text(card_of(sent))


def test_max_points_to_setup():
    names = [t.name for t in tools.for_task("answer")]
    assert not any(w in n for n in names for w in ("setting", "setup", "limit", "config", "emoji"))
    text = service.instructions()
    assert "Setup page" in text and "point them there" in text


# ---------------------------------------------------------------- code review fixes (Step 10)

def test_lead_approves_in_own_chat_plan_card_goes_to_the_channel(world, tmp_path, meter, monkeypatch):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    _approvals(tmp_path, tasks="lead")
    outs: dict[str, Out] = {}
    answers.out_to = lambda run_, conversation: outs.setdefault(conversation, Out())
    real_intake = service.intake

    async def lead_not_here(inc, knowledge, limits, **kw):            # Prince (the lead) isn't in this conversation now
        s = await real_intake(inc, knowledge, limits, **kw)
        s.audience = frozenset(s.audience - {ID("prince")})
        return s
    monkeypatch.setattr(service, "intake", lead_not_here)
    inc = in_place(k, "karthi", "Product Planning > New models", "@Max make a plan from this")
    rid, out = ask(world, answers, inc)
    approval = cs.for_run(k.conn, rid, "task_approval")[0]
    from max.store import memory as mem
    lead_chat = mem.personal_chat(k.conn, ID("prince"))["conversation"]           # Prince's 1:1 chat with Max
    assert approval["conversation"] == lead_chat and approval["allowed"] == [ID("prince")]

    async def press():
        got = await answers.card_action(approval["id"], "approve", ID("prince"), "Prince", outs[lead_chat],
                                        conversation=lead_chat)
        await answers.wait()
        return got
    assert run(world, press())[0] == "card"
    plan = ps.plans_in(k.conn, {place(k, "Product Planning > New models")["key"]})[0]
    card = cs.get(k.conn, plan["card_id"])
    assert card["conversation"] == inc.conversation_id and card["message_id"]
    channel = outs[inc.conversation_id]

    def plan_cards_in(o):
        return [a for a in o.posted if card_of(a) and "Raptor X9 launch" in json_text(card_of(a))
                and "📅" in json_text(card_of(a))]
    assert plan_cards_in(channel) and not plan_cards_in(outs[lead_chat])      # the living plan card: in the channel
    assert len(outs[lead_chat].posted) == 1                                    # Prince's chat: only the approval card
    assert ID("karthi") in card["allowed"]
    answer = rs.get(k.conn, rid)["answer"]
    assert "Approved by Prince" in answer and "in this conversation" in answer  # true: the run goes on in the channel
    assert channel.posted[-1].text and "Approved by Prince" in channel.posted[-1].text
    fresh(world)


def test_emoji_strip_keeps_text_symbols_code_and_spaces():
    assert strip_emoji("Intel® Core™ i7, ©2026 ‼ ⁉ ℹ") == "Intel® Core™ i7, ©2026 ‼ ⁉ ℹ"   # text, not emoji
    assert strip_emoji("Read ℹ️ this") == "Read this"                                    # ... unless shown as emoji
    assert strip_emoji("Done ✅ now") == "Done now"
    assert strip_emoji("✅ Done") == "Done"
    assert strip_emoji("Done✅ now") == "Done now"
    assert strip_emoji("Done ✅") == "Done" and strip_emoji("Done ✅.") == "Done."
    assert strip_emoji("line one\n📌 line two\n⚠️ late") == "line one\nline two\nlate"
    assert strip_emoji("Step 1️⃣ first, 2⃣ second") == "Step first, second"               # keycaps
    assert strip_emoji("👨‍👩‍👧 family 👍🏽 ok") == "family ok"
    keep = 'Room 12, "quoted 3" and 2026 · 15 → 16 ✓'
    assert strip_emoji(keep) == keep                                                   # numbers, quotes, arrows
    assert strip_emoji("`a  b ✅`  and ✅ x") == "`a  b ✅`  and x"                       # code is never touched
    block = "```\nx  = 1   # ✅ aligned\ny  = 22  # 📌\n```"
    assert strip_emoji("✅ Code:\n" + block) == "Code:\n" + block
    card = {"type": "TextBlock", "text": "Intel® ✅ ok", "id": "✅x", "verb": "✅", "url": "http://x/✅",
            "data": {"t": "✅"}}
    assert strip_card(card) == {**card, "text": "Intel® ok"}


def test_one_team_not_found_does_not_break_setup(world, su, monkeypatch, caplog):
    real = world["k"].owners_of_team
    procurement = guid("team", "procurement")

    def failing(status):
        async def owners(team_id):
            if team_id == procurement:
                raise GraphError(status, "team not found" if status == 404 else "server error")
            return await real(team_id)
        return owners
    monkeypatch.setattr(world["k"], "owners_of_team", failing(404))       # e.g. a team deleted, Max removed from it
    caplog.set_level("INFO", logger="max.setup")
    v = get(world, su, "prince")
    assert v["viewer"]["role"] == "admin" and v["problem"] is None and v["places"]
    assert get(world, su, "praga")["viewer"]["role"] == "member"           # that team has no owners now
    assert "not found" in caplog.text
    assert save(world, su, "prince", "time", {"work_start": "08:00"})[0] == 200
    monkeypatch.setattr(world["k"], "owners_of_team", failing(500))       # any other error: never allowed by default
    assert get(world, su, "prince")["problem"] == WHO_DOWN
    assert save(world, su, "prince", "time", {"work_start": "08:30"}) == (503, {"error": WHO_DOWN})


def test_task_change_nobody_here_can_approve_is_refused(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    sync = place(k, "New model sync")
    outside = next(p for p in ("lena", "sven", "aiko", "kenji", "praga", "prince") if ID(p) not in sync["members"])
    asker = next(p for p in ("rachitaa", "prince", "praga") if ID(p) in sync["members"] and p != outside)
    pid = ps.new_plan(k.conn, title="Stock plan", place_key=sync["key"], conversation=sync["graph_id"], owner=ID(outside),
                      owner_name=outside.capitalize())
    tid = ps.add_task(k.conn, plan_id=pid, title="Stock check", owner=ID(outside), owner_name=outside.capitalize(),
                      due=None, confirmed=True, confirm_by=None, offered=False)
    answers, brain, _ = make(world, tmp_path, meter, [tool_call("update_task", task=tid, status="done", why="finished"),
                                                      lambda turns: say(f"{last_tool(turns)}\nSTATUS: answered")])
    _approvals(tmp_path, tasks="lead")                       # a group chat has no team lead: the plan's owner approves
    rid, out = ask(world, answers, in_place(k, asker, "New model sync", "@Max mark the stock check done"))
    assert cs.for_run(k.conn, rid, "task_approval") == []                   # no card nobody here could press
    assert "can change this" in last_tool(brain.turns[-1]) and ps.task(k.conn, tid)["status"] != "done"
    fresh(world)


def test_lead_chat_gone_when_the_card_is_made_ends_clearly(world, tmp_path, meter):
    def flaky(answers):
        real, calls = answers._personal_out, []

        async def personal_out(person, service_url="", bot_id=""):
            calls.append(person)                              # reachable when asked, gone when the card is made
            return await real(person, service_url, bot_id) if len(calls) == 1 else (None, None)
        answers._personal_out = personal_out
    p = post_run(world, tmp_path, meter, "rachitaa", prepare=flaky, post_elsewhere="lead")
    assert p["card"] is None and p["elsewhere"].posted == []
    r = rs.get(world["k"].conn, p["rid"])
    assert r["state"] == "failed" and "can't reach Prince" in r["answer"]
    assert "can't reach Prince" in p["out"].posted[-1].text


def test_place_work_backs_off_and_never_waits_under_the_lock(world, su):
    su.limits.update({"setup": {"place_retry_s": 1, "place_retry_max_s": 5}})
    failing, once = key_of(world, "Product Planning > Pricing"), key_of(world, "Product Planning > General")
    for key in (failing, once):
        ss.set_place(world["k"].conn, key, reading_on=True, history_days=60, pending="read", by="", by_name="")

    async def do(s):
        if s["place_key"] == failing:
            raise RuntimeError("Teams down")
    su._do = do
    waits = []

    async def pause(seconds):
        assert not world["k"].lock.locked()                   # never waiting while holding Max's reading lock
        waits.append(seconds)
        if len(waits) == 6:
            raise asyncio.CancelledError
    su._pause = pause
    with pytest.raises(asyncio.CancelledError):
        run(world, su.work())
    assert waits == [1, 1, 2, 4, 5, 5]               # progress: 1 s; then growing waits up to the cap
    ss.done(world["k"].conn, failing, "read")
    waits.clear()

    async def stop_after_one(seconds):
        waits.append(seconds)
        raise asyncio.CancelledError
    su._pause = stop_after_one
    with pytest.raises(asyncio.CancelledError):
        run(world, su.work())
    assert waits == [su.limits.get().setup.place_check_every_s]               # nothing left: the long wait


def test_settings_save_keeps_the_loop_running(world, su, monkeypatch):
    real_update, real_remove = su.limits.update, su.limits.remove

    def slow_update(changes, **kw):
        time.sleep(0.3)
        return real_update(changes, **kw)

    def slow_remove(names):
        time.sleep(0.3)
        return real_remove(names)
    monkeypatch.setattr(su.limits, "update", slow_update)
    monkeypatch.setattr(su.limits, "remove", slow_remove)
    ticks = []

    async def go():
        async def tick():
            while True:
                ticks.append(time.monotonic())
                await asyncio.sleep(0.01)
        t = asyncio.create_task(tick())
        saved = await su.save(ID("prince"), "time", {"changes": {"work_start": "08:00"}})
        during_save = len(ticks)
        await su.reset()
        t.cancel()
        return saved, during_save, len(ticks)
    saved, during_save, total = run(world, go())
    assert saved[0] == 200 and during_save >= 10 and total - during_save >= 10    # the loop ran while saving
    assert su.limits.get().time.work_start == "09:00"


def test_guests_in_a_group_chat_may_not_change_it(world, su, monkeypatch):
    sync = key_of(world, "New model sync")
    graph = world["k"].graph
    real = graph.all

    def all_(url, *a, **kw):
        async def gen():
            async for m in real(url, *a, **kw):
                if url.startswith("/chats/") and m.get("userId") == ID("rachitaa"):
                    m = {**m, "roles": ["guest"]}
                yield m
        return gen()
    monkeypatch.setattr(graph, "all", all_)
    row = next(p for p in get(world, su, "rachitaa")["places"] if p["key"] == sync)
    assert row["can_change"] is False
    status, body = save(world, su, "rachitaa", "places", {"places": [{"key": sync, "reading": False}]})
    assert status == 403 and body["error"] == NOT_ALLOWED and sync not in kn.off_places(world["k"].conn)


def test_conflict_answer_never_500(world, su, monkeypatch):
    v = get(world, su, "prince")["version"]
    assert save(world, su, "karthi", "time", {"nightly_check_at": "03:00"})[0] == 200
    real, calls = su.who, []

    async def who(user):
        calls.append(user)
        if len(calls) > 1:
            raise Refused(503, {"error": WHO_DOWN})               # Teams gone between the check and the answer
        return await real(user)
    monkeypatch.setattr(su, "who", who)
    status, body = save(world, su, "prince", "time", {"nightly_check_at": "04:00"}, version=v)
    assert status == 409 and body["setup"]["version"] > v and len(calls) == 1


def test_more_than_zero_is_shown_and_checked_as_such(world, su):
    v = get(world, su, "prince")["limits"]
    rows = {r["field"]: r for r in v["main"] + v["all"]}
    assert (rows["ai.model_timeout_s"]["min"], rows["ai.model_timeout_s"]["min_exclusive"]) == (0, True)
    assert rows["approvals.expire_after_h"]["min_exclusive"] is True
    assert rows["ai.daily_budget_usd"]["min_exclusive"] is False and rows["ai.daily_budget_usd"]["min"] == 0
    status, body = save(world, su, "prince", "limits", {"ai.model_timeout_s": 0})
    assert status == 400 and body["fields"]["ai.model_timeout_s"] == "must be more than 0"


def test_untouched_default_history_saves(world, su):
    su.limits.update({"knowledge": {"history_choices": [15, 60, 90]}})       # the default 30 is no longer a choice
    pricing = key_of(world, "Product Planning > Pricing")
    status, body = save(world, su, "prince", "places", {"places": [{"key": pricing, "reading": False,
                                                                     "history_days": 30}]})
    assert status == 200, body                                               # untouched: still 30, fine
    assert save(world, su, "prince", "places", {"places": [{"key": pricing, "history_days": 45}]})[0] == 400
    assert save(world, su, "prince", "places", {"places": [{"key": pricing, "history_days": 60}]})[0] == 200


def test_change_list_length_is_a_setting(world, su):
    su.limits.update({"setup": {"changes_shown": 2}})
    for t in ("07:00", "07:30", "08:00"):
        assert save(world, su, "prince", "time", {"work_start": t})[0] == 200
    shown = run(world, su.changes(ID("prince")))[1]["changes"]
    assert [c["new"] for c in shown] == ["08:00", "07:30"]
