"""Decisions log, tasks and the living plan card (Step 8 lane B), offline and free: a scripted model over the real
simulated world. Code (not the AI) sets who decided and when, owners, places and privacy; the plan card stays open
with once-only item clicks."""

import re
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx

from max.agent import plan_tools, tools
from max.agent.intake import Incoming
from max.agent.service import Answers
from max.llm import LLM
from max.plans import tasks as tk
from max.store import cards as cs
from max.store import connect
from max.store import plans as ps
from max.store import runs as rs
from max.teams import plan_cards as pj
from tests.unit.test_agent import (ID, Brain, Out, buttons, card_of, card_text, json_text, last_tool, limits_with,
                                   personal, place, say, tool_call, world)  # noqa: F401 (world: the fixture)


# ---------------------------------------------------------------- pure parts

def test_a_reversal_keeps_both_and_links_them(tmp_path):
    conn = connect(tmp_path / "x.db")
    common = dict(place_key="chat:x", thread_root=None, topic="launch date", quote="q", decided_by="u",
                  decided_by_name="U", logged_by="u", logged_by_name="U")
    a = ps.add_decision(conn, what="Launch on 2 Jan", message_id="m1", decided_at="2026-11-01T00:00:00+00:00", **common)
    b = ps.add_decision(conn, what="Launch on 7 Jan", message_id="m2", decided_at="2026-11-20T00:00:00+00:00",
                        replaces=a, **common)
    old, new = ps.decision(conn, a), ps.decision(conn, b)
    assert old["state"] == "replaced" and old["replaced_by"] == b and new["replaces"] == a and new["state"] == "active"
    assert [d["id"] for d in ps.decisions(conn, {"chat:x"})] == [b, a]
    assert ps.decisions(conn, {"chat:other"}) == []                     # privacy: only the places given
    assert [d["id"] for d in ps.same_topic(conn, {"chat:x"}, "launch date")] == [b]


def test_working_days_order_and_progress():
    fri = datetime(2026, 11, 27, 10, 0)
    assert tk.working_days_later(fri, 1).date() == date(2026, 11, 30)  # over the weekend
    today = date(2026, 11, 27)
    t = lambda i, s, due: {"id": i, "status": s, "due": due, "title": f"t{i}", "owner": "", "owner_name": "",  # noqa
                           "note": "", "confirmed": 1, "rev": 0}
    tasks = [t(1, "done", "2026-11-20"), t(2, "open", "2026-12-01"), t(3, "open", "2026-11-24"), t(4, "blocked", None)]
    assert [x["id"] for x in tk.order(tasks, today)] == [3, 4, 2, 1]   # late, blocked, open, done
    assert tk.progress(tasks, today) == "1 of 4 done · 1 late · 1 blocked"
    assert tk.day_text(None) == "no date" and tk.parse_day("2026-12-04") == "2026-12-04"


def test_the_plan_card_buttons_only_for_the_owner_and_under_the_size_budget():
    p = {"id": 1, "title": "Raptor X9 launch", "owner_name": "Prince"}
    tasks = [{"id": i, "title": f"Task {i} " + "x" * 150, "owner": "praga" if i % 2 else "rachitaa",
              "owner_name": "Praga" if i % 2 else "Rachitaa", "due": "2026-12-04", "status": "open", "note": "",
              "confirmed": 1, "rev": 0} for i in range(1, 40)]
    today = date(2026, 11, 27)
    base = pj.plan("c1", p, tasks, today, open_items=8)
    assert "Done" not in json_text(base) and "+ 31 more open" in json_text(base)
    mine = pj.plan("c1", p, tasks, today, viewer="praga", open_items=8, owner_buttons=3)
    acts = [a for b in mine["body"][-1]["items"] if b.get("type") == "ActionSet" for a in b["actions"]]
    assert {a["data"]["task"] for a in acts if a.get("verb") == "done"} == {1, 3, 5}   # own items, at most 3
    small = pj.plan_fitting("c1", p, tasks, today, max_kb=4, open_items=8, viewer="praga")
    assert pj.size_kb(small) <= 4


def test_item_clicks_happen_once(tmp_path):
    conn = connect(tmp_path / "x.db")
    assert ps.claim_click(conn, "c", "7:done:0", "u") and not ps.claim_click(conn, "c", "7:done:0", "u")
    assert ps.claim_click(conn, "c", "7:done:1", "u")                    # a later version of the task: a new click


def test_every_new_tool_is_registered_with_its_level():
    lv = {t.name: t.level for t in tools.for_task("answer")}
    assert lv["record_decision"] == "L2" and lv["propose_tasks"] == "L3" and lv["update_task"] == "L2"
    assert lv["list_decisions"] == lv["list_tasks"] == lv["offer_decision"] == "L1" and lv["show_plan"] == "L2"
    assert set(plan_tools.ACTIONS) <= set(lv)


# ---------------------------------------------------------------- runs over the simulated world

class Private(Out):
    """1:1 chats with Max: what each person got privately."""

    def __init__(self):
        super().__init__()
        self.where = []


def make(world, tmp_path, meter, steps, **plans):
    brain = Brain(steps)
    lim = limits_with(tmp_path, rerank=False, fact_check=False)
    text = (tmp_path / "limits.toml").read_text(encoding="utf-8")
    plans = {"card_update_every_s": 0, **plans}
    text += "\n[plans]\n" + "\n".join(f"{k} = {v}" for k, v in plans.items()) + "\n"
    (tmp_path / "limits.toml").write_text(text, encoding="utf-8")
    answers = Answers(world["k"], LLM(brain, meter, ["main"]), lim)
    private = Private()

    async def open_personal(person, service_url=""):
        return f"a:{person}"

    def out_to(run, conversation):
        private.where.append(conversation)
        return private
    answers.open_personal, answers.out_to = open_personal, out_to
    return answers, brain, private


def ask(world, answers, inc, out=None):
    out = out or Out()

    async def go():
        rid = await answers.take(inc, out)
        await answers.wait()
        return rid
    return world["loop"].run_until_complete(go()), out


def click(world, answers, card_id, verb, who, out, inputs=None):
    async def go():
        got = await answers.card_action(card_id, verb, ID(who), who.capitalize(), out, inputs)
        await answers.wait()
        return got
    return world["loop"].run_until_complete(go())


def in_place(k, pid, name, text):
    """A message to Max in a channel thread or a group chat."""
    mid = uuid.uuid4().hex[:8]
    p = place(k, name)
    if p["kind"] == "channel":
        return Incoming(id=mid, text=text, conversation_id=f"{p['graph_id']};messageid={mid}",
                        conversation_type="channel", asker_id=ID(pid), asker_name=pid.capitalize(),
                        team_id=p["team_id"], channel_id=p["graph_id"], thread_root=mid, asker_mri=f"29:{pid}")
    return Incoming(id=mid, text=text, conversation_id=p["graph_id"], conversation_type="groupChat",
                    asker_id=ID(pid), asker_name=pid.capitalize(), asker_mri=f"29:{pid}")


def fresh(world):
    conn = world["k"].conn
    for table in ("card_clicks", "tasks", "plans", "decisions"):
        conn.execute(f"DELETE FROM {table}")


def test_a_decision_said_to_max_is_logged_with_the_real_decider_and_a_reversal_replaces_the_old(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("record_decision", what="Raptor X9 launch date set", topic="launch date",
                  quote="It replaces the Raptor X7 in our gaming line"),
        lambda turns: say(last_tool(turns).split(" Tell")[0] + "\nSTATUS: answered"),
    ])
    rid, out = ask(world, answers, in_place(k, "karthi", "Product Planning > New models", "@Max log 'It replaces the "
                                            "Raptor X7 in our gaming line' as a decision"))   # quoted by the asker
    first = ps.decisions(k.conn, {place(k, "Product Planning > New models")["key"]})
    assert len(first) == 1 and first[0]["decided_by"] == ID("prince")       # from the message, not the asker
    assert first[0]["logged_by"] == ID("karthi") and "📌 Recorded" in out.posted[-1].text
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("record_decision", what="Launch moves 5 days later", topic="launch date",
                  quote="the Raptor X9 launch moves from"),
        lambda turns: tool_call("record_decision", what="Launch moves 5 days later", topic="launch date",
                                quote="the Raptor X9 launch moves from",
                                replaces=int(re.search(r"D(\d+)", last_tool(turns)).group(1))),
        lambda turns: say(last_tool(turns).split(" Tell")[0] + "\nSTATUS: answered"),
    ])
    rid, out = ask(world, answers, in_place(k, "prince", "Product Planning > New models", "@Max log the move"))
    assert "Not saved yet" in brain.turns[1][-1].text                   # code showed the same-topic decision first
    old, new = ps.decision(k.conn, first[0]["id"]), ps.decisions(k.conn, {first[0]["place_key"]}, state="active")[0]
    assert old["state"] == "replaced" and new["replaces"] == old["id"] and "Replaces" in out.posted[-1].text


def test_a_reversal_never_links_a_decision_of_another_place(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    models = place(k, "Product Planning > New models")
    old = ps.add_decision(k.conn, place_key=models["key"], thread_root=None, topic="price list date",
                          what="Price list due Monday", quote="q", message_id="m", decided_by=ID("prince"),
                          decided_by_name="Prince", decided_at="2026-11-20T01:00:00+00:00", logged_by=ID("prince"),
                          logged_by_name="Prince")
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("record_decision", what="Price list new date", topic="price list date",
                  quote="it's blocked until memory prices settle", replaces=old), say("ok")])
    ask(world, answers, in_place(k, "prince", "New model sync", "@Max log Praga's new date"))
    assert "isn't a decision of this conversation" in last_tool(brain.turns[-1])
    assert ps.decision(k.conn, old)["state"] == "active"
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("record_decision", what="Price list new date", topic="price list date",
                  quote="it's blocked until memory prices settle"), say("ok")])
    ask(world, answers, in_place(k, "prince", "New model sync", "@Max log Praga's new date"))
    assert "Recorded" in last_tool(brain.turns[-1])        # no candidates from New models: saved at once
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("record_decision", what="Okay", topic="price list", quote="sorry"), say("ok")])
    ask(world, answers, in_place(k, "prince", "New model sync", "@Max log it"))
    assert "exact words" in last_tool(brain.turns[-1])     # a one-word quote matches anything: refused


def test_a_new_owner_gets_buttons_and_a_private_card(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "New model sync", "@Max make a plan from this"))
    click(world, answers, cs.for_run(k.conn, rid, "task_approval")[0]["id"], "approve", "prince", out)
    plan = ps.plans_in(k.conn, {place(k, "New model sync")["key"]})[0]
    spec = next(x for x in ps.tasks_of(k.conn, plan["id"]) if x["title"] == "Spec sheet check")
    answers, brain, private = make(world, tmp_path, meter, [
        tool_call("update_task", task=spec["id"], owner="Praga", why="she has the specs"), say("ok")])
    ask(world, answers, in_place(k, "prince", "New model sync", "@Max give the spec check to Praga"))
    t = ps.task(k.conn, spec["id"])
    assert t["owner"] == ID("praga") and t["confirmed"] == 0 and t["confirm_by"]
    assert ID("praga") in cs.get(k.conn, plan["card_id"])["allowed"]
    assert any(spec["id"] in c["data"]["tasks"] for c in cs.open_of_kind(k.conn, "my_tasks")
               if c["data"]["owner"] == ID("praga"))


def test_adding_to_an_existing_plan_needs_its_owner(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "New model sync", "@Max make a plan from this"))
    click(world, answers, cs.for_run(k.conn, rid, "task_approval")[0]["id"], "approve", "prince", out)
    plan = ps.plans_in(k.conn, {place(k, "New model sync")["key"]})[0]
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("search_knowledge", query="price list"),
        tool_call("propose_tasks", plan=plan["id"], items=[{"title": "Stock check", "owner": "Rachitaa",
                                                             "source": "S1"}]), say("ok")])
    rid2, _ = ask(world, answers, in_place(k, "rachitaa", "New model sync", "@Max add a stock check to the plan"))
    assert cs.for_run(k.conn, rid2, "task_approval")[0]["allowed"] == [ID("prince")]


def test_a_made_up_quote_is_never_logged(world, tmp_path, meter):
    fresh(world)
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("record_decision", what="Prices go down 10%", topic="pricing", quote="prices go down ten percent"),
        say("I couldn't log it.\nSTATUS: answered")])
    ask(world, answers, in_place(world["k"], "prince", "Product Planning > New models", "@Max log it"))
    assert "exact words" in last_tool(brain.turns[-1]) and ps.decisions(world["k"].conn,
                                                                         {p["key"] for p in []}) == []
    assert world["k"].conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 0


def test_list_decisions_only_from_places_everyone_here_may_see(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    budget = place(k, "Product Planning > Budget")
    ps.add_decision(k.conn, place_key=budget["key"], thread_root=None, topic="GPU budget", what="GPU budget frozen",
                    quote="frozen", message_id="m", decided_by=ID("prince"), decided_by_name="Prince",
                    decided_at="2026-11-20T01:00:00+00:00", logged_by=ID("prince"), logged_by_name="Prince")
    answers, brain, _ = make(world, tmp_path, meter, [tool_call("list_decisions", topic="budget"), say("ok")])
    ask(world, answers, in_place(k, "prince", "Product Planning > New models", "@Max what did we decide on budget?"))
    assert "GPU budget frozen" not in last_tool(brain.turns[-1])           # a private channel's decision: not here
    answers, brain, _ = make(world, tmp_path, meter, [tool_call("list_decisions", topic="budget"), say("ok")])
    ask(world, answers, personal(k, "prince", "what did we decide on budget?"))
    assert "GPU budget frozen" in last_tool(brain.turns[-1])               # Prince's own 1:1 chat: he may see it


DUE = (date.today() + timedelta(days=30)).isoformat()      # a due day in the future (past ones are refused)


def plan_steps(owner_extra=None):
    items = [{"title": "Price list", "owner": "Praga", "due": DUE, "source": "S1"},
             {"title": "Launch post", "owner": "Rachitaa", "source": "S1"},
             {"title": "Spec sheet check", "owner": "Prince", "source": "S1"}] + (owner_extra or [])
    return [tool_call("search_knowledge", query="price list launch"),
            tool_call("propose_tasks", plan_title="Raptor X9 launch", items=items),
            lambda turns: say(f"{last_tool(turns).split(' Tell')[0]}\nSTATUS: answered")]


def test_make_a_plan_approve_then_the_owner_presses_done_and_the_card_updates_in_place(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "New model sync", "@Max make a plan from this"))
    assert rs.get(k.conn, rid)["state"] == "waiting_approval" and ps.plans_in(k.conn, {place(k, "New model sync")["key"]}) == []
    approval = cs.for_run(k.conn, rid, "task_approval")[0]
    assert "Price list" in json_text(card_of(out.posted[-1])) and buttons(card_of(out.posted[-1])) == []
    assert click(world, answers, approval["id"], "approve", "praga", out) == \
        ("message", "Only Prince can approve this.")
    kind, done = click(world, answers, approval["id"], "approve", "prince", out)
    assert kind == "card" and "3 tasks" in card_text(done)
    plan = ps.plans_in(k.conn, {place(k, "New model sync")["key"]})[0]
    tasks = {t["title"]: t for t in ps.tasks_of(k.conn, plan["id"])}
    assert plan["owner"] == ID("prince") and tasks["Price list"]["due"] == DUE
    assert tasks["Launch post"]["due"] is None                                # no date given: none guessed
    assert tasks["Spec sheet check"]["confirmed"] == 1 and tasks["Price list"]["confirmed"] == 0
    assert tasks["Price list"]["confirm_by"]                                  # silence = OK after a working day
    assert sorted(private.where) == sorted([f"a:{ID('praga')}", f"a:{ID('rachitaa')}"])   # one card per owner
    assert "Approved by Prince" in rs.get(k.conn, rid)["answer"]
    card = cs.get(k.conn, plan["card_id"])
    base = card_of(next(a for a in out.posted if card_of(a) and "Raptor X9 launch" in card_text(card_of(a))
                        and "📅" in card_text(card_of(a))))
    assert "Done" not in json_text(base)                                       # the base card has no buttons
    kind, praga_view = click(world, answers, card["id"], "refresh", "praga", out)
    assert '"verb": "done"' in json_text(praga_view) and '"task": %d' % tasks["Price list"]["id"] in json_text(praga_view)
    assert '"task": %d' % tasks["Launch post"]["id"] not in json_text(praga_view)      # only her own items
    t = tasks["Price list"]
    assert click(world, answers, card["id"], "done", "rachitaa", out, {"task": t["id"], "rev": t["rev"]}) == \
        ("message", "Only Praga can update this task.")
    before = len(out.updates)
    kind, after = click(world, answers, card["id"], "done", "praga", out, {"task": t["id"], "rev": t["rev"]})
    assert ps.task(k.conn, t["id"])["status"] == "done" and "1 of 3 done" in card_text(after)
    assert out.updates[-1][0] == card["message_id"] and len(out.updates) > before     # the same card, in place
    click(world, answers, card["id"], "done", "praga", out, {"task": t["id"], "rev": t["rev"]})   # a double click
    assert ps.task(k.conn, t["id"])["rev"] == t["rev"] + 1                    # done once


def test_blocked_needs_a_reason_shows_it_and_tells_the_plan_owner_privately(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "New model sync", "@Max make a plan from this"))
    click(world, answers, cs.for_run(k.conn, rid, "task_approval")[0]["id"], "approve", "prince", out)
    plan = ps.plans_in(k.conn, {place(k, "New model sync")["key"]})[0]
    t = next(x for x in ps.tasks_of(k.conn, plan["id"]) if x["title"] == "Launch post")
    assert click(world, answers, plan["card_id"], "blocked", "rachitaa", out, {"task": t["id"], "rev": t["rev"]}) == \
        ("message", "Write what's blocking it first.")
    private.posted.clear()
    kind, view = click(world, answers, plan["card_id"], "blocked", "rachitaa", out,
                       {"task": t["id"], "rev": t["rev"], f"reason_{t['id']}": "waiting for the spec"})
    assert "blocked: waiting for the spec" in json_text(view)
    assert any("waiting for the spec" in (a.text or "") for a in private.posted)   # Prince told privately


def test_owners_confirm_on_one_private_card_and_silence_counts_as_ok(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "New model sync", "@Max make a plan from this"))
    click(world, answers, cs.for_run(k.conn, rid, "task_approval")[0]["id"], "approve", "prince", out)
    plan_id = ps.plans_in(k.conn, {place(k, "New model sync")["key"]})[0]["id"]
    mine = {c["data"]["owner"]: c for c in cs.open_of_kind(k.conn, "my_tasks") if c["data"]["plan_id"] == plan_id}
    assert set(mine) == {ID("praga"), ID("rachitaa")}                         # not the approver
    praga = mine[ID("praga")]
    assert "OK, they're mine" in buttons(click(world, answers, praga["id"], "refresh", "praga", private)[1])
    t = ps.task(k.conn, praga["data"]["tasks"][0])
    click(world, answers, praga["id"], "change_date", "praga", private,
          {"task": t["id"], "rev": t["rev"], f"due_{t['id']}": "2026-12-03"})
    t = ps.task(k.conn, t["id"])
    assert t["due"] == "2026-12-03" and t["confirmed"] == 1
    later = datetime(2030, 1, 1, tzinfo=timezone.utc)
    assert world["loop"].run_until_complete(answers.confirm_due(later)) == 1        # Rachitaa said nothing: OK
    assert all(x["confirmed"] for x in ps.tasks_of(k.conn, t["plan_id"]))


def test_an_owner_outside_the_place_is_warned_about_and_gets_the_task_privately(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "Product Planning > New models", "@Max make a plan from this"))
    approval = card_of(out.posted[-1])
    assert "Praga isn't in Product Planning > New models" in json_text(approval)
    click(world, answers, cs.for_run(k.conn, rid, "task_approval")[0]["id"], "approve", "prince", out)
    plan = ps.plans_in(k.conn, {place(k, "Product Planning > New models")["key"]})[0]
    praga = next(c for c in cs.open_of_kind(k.conn, "my_tasks") if c["data"]["owner"] == ID("praga")
                 and c["data"]["plan_id"] == plan["id"])
    assert praga["data"]["outside"] is True and praga["conversation"] == f"a:{ID('praga')}"
    assert ID("praga") not in cs.get(k.conn, plan["card_id"])["allowed"]          # no buttons in a place she isn't in


def test_after_a_restart_an_answered_plan_approval_ends_its_run(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "New model sync", "@Max make a plan from this"))
    card = cs.for_run(k.conn, rid, "task_approval")[0]
    cs.claim(k.conn, card["id"], by=ID("prince"), by_name="Prince", verb="deny")     # clicked, then Max stopped
    assert world["loop"].run_until_complete(answers.recover(lambda run: out)) == 1
    assert rs.get(k.conn, rid)["state"] == "done" and out.posted[-1].text == "Nothing changed."


def test_tasks_need_a_source_and_a_real_owner(world, tmp_path, meter):
    fresh(world)
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("propose_tasks", plan_title="X", items=[{"title": "Ghost task", "owner": "Nobody Here",
                                                            "source": "S9"}]), say("ok")])
    ask(world, answers, in_place(world["k"], "prince", "New model sync", "@Max make a plan from this"))
    result = last_tool(brain.turns[-1])
    assert "S9 is not one you read" in result and world["k"].conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0] == 0


def _a_human_message(k, name):
    """Words of a real person's message in that place (at least 6 words), and its id."""
    from max.knowledge.pieces import plain_text
    from max.store import knowledge as kn
    for m in reversed(kn.messages_in(k.conn, place(k, name)["key"])):
        words = plain_text(m.get("body")).split()
        if (m.get("from") or {}).get("user") and len(words) >= 6:
            return " ".join(words[:6]), m["id"]
    raise AssertionError("no human message")


def test_a_task_from_this_conversation_is_found_by_its_exact_words(world, tmp_path, meter):
    """Plan test 2 Dec 2026: asked "make a plan from this chat", the model had no source id for the chat itself
    and made one up ("S-thread"); now source 'here' + the message's exact words, checked by code."""
    fresh(world)
    k = world["k"]
    quote, mid = _a_human_message(k, "New model sync")
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("propose_tasks", plan_title="X", items=[{"title": "Price list", "owner": "Praga", "source": "here",
                                                            "quote": quote}]), say("ok")])
    rid, _ = ask(world, answers, in_place(k, "prince", "New model sync", "@Max make a plan from this chat"))
    assert rs.get(k.conn, rid)["state"] == "waiting_approval"
    pending = rs.paused(k.conn, rid)["pending"]
    assert pending["items"][0]["source_message"] == mid


def test_a_made_up_quote_for_here_is_refused(world, tmp_path, meter):
    fresh(world)
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("propose_tasks", plan_title="X", items=[{"title": "Ghost", "owner": "Praga", "source": "here",
                                                            "quote": "nobody ever wrote these exact words here"}]),
        say("ok")])
    ask(world, answers, in_place(world["k"], "prince", "New model sync", "@Max make a plan from this"))
    assert "is not one you read" in last_tool(brain.turns[-1])


def test_a_due_day_in_the_past_is_refused(world, tmp_path, meter):
    """Plan test 2 Dec 2026: the model wrote the wrong year (2025-12-23 for a date next month)."""
    fresh(world)
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("search_knowledge", query="price list"),
        tool_call("propose_tasks", plan_title="X", items=[{"title": "Price list", "owner": "Praga", "source": "S1",
                                                            "due": "2020-01-10"}]), say("ok")])
    ask(world, answers, in_place(world["k"], "prince", "New model sync", "@Max make a plan from this"))
    assert "is in the past" in last_tool(brain.turns[-1])
    assert world["k"].conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0] == 0


def test_today_follows_maxs_clock_not_the_pc_clock(world, tmp_path, meter):
    """Step 12 (7 Dec 2026): in the simulator Max's clock (time travel) was 10 days behind the PC; reminders and briefs
    followed it, but the agent's "today" came from the PC, so a plan due tomorrow (Max's time) was refused as past."""
    from types import SimpleNamespace

    fresh(world)
    back = datetime.now(timezone.utc) - timedelta(days=10)
    tomorrow = (back.astimezone(world["k"].tz) + timedelta(days=1)).date().isoformat()
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("search_knowledge", query="price list"),
        tool_call("propose_tasks", plan_title="X", items=[{"title": "Price list", "owner": "Praga", "source": "S1",
                                                            "due": tomorrow}]), say("ok")])
    answers.jobs = SimpleNamespace(clock=SimpleNamespace(now=lambda: back), unblock=lambda who: None)
    ask(world, answers, in_place(world["k"], "prince", "New model sync", "@Max make a plan from this"))
    assert "is in the past" not in last_tool(brain.turns[-1])
    assert f"{back.astimezone(world['k'].tz):%d %b %Y}" in str(brain.turns[0]) + str(brain.systems[0])  # "Today:"


def test_an_approval_waits_also_in_a_test_run(world, tmp_path, meter):
    """Plan test 2 Dec 2026: in a test run (budget pauses off) an approval stop was wrapped up as a plain answer, so
    the proposed batch was lost; an approval always waits."""
    fresh(world)
    k = world["k"]
    answers, brain, _ = make(world, tmp_path, meter, plan_steps())
    inc = in_place(k, "prince", "New model sync", "@Max make a plan from this")
    inc.id = "plans-test-" + inc.id

    async def go():
        rid = await answers.take(inc, Out(), test=True)
        await answers.wait()
        return rid
    rid = world["loop"].run_until_complete(go())
    assert rs.get(k.conn, rid)["state"] == "waiting_approval"
    assert len(rs.paused(k.conn, rid)["pending"]["items"]) == 3


def test_update_task_by_the_owner_at_once_by_someone_else_with_the_plan_owners_approval(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "New model sync", "@Max make a plan from this"))
    click(world, answers, cs.for_run(k.conn, rid, "task_approval")[0]["id"], "approve", "prince", out)
    plan = ps.plans_in(k.conn, {place(k, "New model sync")["key"]})[0]
    t = {x["title"]: x for x in ps.tasks_of(k.conn, plan["id"])}
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("update_task", task=t["Launch post"]["id"], status="done", why="sent it"), say("ok")])
    ask(world, answers, in_place(k, "rachitaa", "New model sync", "@Max the launch post is done"))
    assert ps.task(k.conn, t["Launch post"]["id"])["status"] == "done"          # her own task: L2
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("update_task", task=t["Price list"]["id"], due="2026-12-10", why="memory prices"), say("ok")])
    rid2, out2 = ask(world, answers, in_place(k, "rachitaa", "New model sync", "@Max move the price list"))
    assert ps.task(k.conn, t["Price list"]["id"])["due"] == DUE        # not hers: waits for Prince
    card = cs.for_run(k.conn, rid2, "task_approval")[0]
    assert card["allowed"] == [ID("prince")]
    click(world, answers, card["id"], "approve", "prince", out2)
    assert ps.task(k.conn, t["Price list"]["id"])["due"] == "2026-12-10"


def test_log_it_offer_rides_on_the_reply_and_logs_on_click(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, _ = make(world, tmp_path, meter, [
        tool_call("offer_decision", what="Price list new date", topic="price list",
                  quote="it's blocked until memory prices settle"),
        say("The price list is blocked until memory prices settle. This looks like a decision. Log it?\n"
            "STATUS: answered")])
    rid, out = ask(world, answers, in_place(k, "prince", "New model sync", "@Max what's up with the price list?"))
    reply = out.posted[-1]
    assert "Log it?" in reply.text and "Log it" in buttons(card_of(reply))           # one message, not two
    assert ps.decisions(k.conn, {place(k, "New model sync")["key"]}) == []        # nothing logged yet
    offer = cs.for_run(k.conn, rid, "decision_offer")[0]
    kind, card = click(world, answers, offer["id"], "log", "rachitaa", out)
    d = ps.decisions(k.conn, {place(k, "New model sync")["key"]})[0]
    assert d["decided_by"] == ID("praga") and d["logged_by"] == ID("rachitaa") and "Logged by Rachitaa" in card_text(card)
    assert out.updates[-1][1].text.startswith("The price list is blocked")       # the answer text stays


def test_the_plans_tab_lists_a_channels_plans_only_for_its_members(world, tmp_path, meter):
    fresh(world)
    k = world["k"]
    answers, brain, private = make(world, tmp_path, meter, plan_steps())
    rid, out = ask(world, answers, in_place(k, "prince", "Product Planning > New models", "@Max make a plan from this"))
    click(world, answers, cs.for_run(k.conn, rid, "task_approval")[0]["id"], "approve", "prince", out)
    from fastapi import FastAPI

    from max import sim_routes
    web = FastAPI()
    sim_routes.register(web, k, None, None)
    channel = place(k, "Product Planning > New models")["graph_id"]

    async def get(user):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web), base_url="http://max") as c:
            return await c.get("/plans", params={"user": ID(user), "channel": channel})
    ok = world["loop"].run_until_complete(get("rachitaa"))
    assert ok.status_code == 200 and ok.json()["plans"][0]["title"] == "Raptor X9 launch"
    assert {t["title"] for t in ok.json()["plans"][0]["tasks"]} == {"Price list", "Launch post", "Spec sheet check"}
    assert world["loop"].run_until_complete(get("praga")).status_code == 403     # not in the channel
