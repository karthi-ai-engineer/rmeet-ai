"""Step 8, long tasks: the checklist + notes (the notepad), offline and free. The tool's rules, the notepad on every
model call but never in the history, the free reminders, the Working and Continue cards, the early Continue with the
long budget, pause / Continue / approval / restart, and notes never counting as evidence."""

import asyncio
import json
import re

import pytest

from max.agent import checks, compact, runner, service, tools
from max.agent.service import Answers
from max.llm import LLM, BackendError, Result, ToolCall, Turn
from max.store import cards as cs
from max.store import runs as rs
from max.teams import cards as cardjson
from tests.unit.test_agent import (ID, Brain, Out, buttons, card_of, card_text, first_source, last_tool,
                                   personal, say, text_of, tool_call, world)   # noqa: F401 (world: the fixture)
from tests.unit.test_agent import limits_with as _limits_with


def limits_with(tmp_path, **agent):
    """These tests are about the notepad: it is on here (it is off by default since the 2 Dec on/off test)."""
    return _limits_with(tmp_path, **{"notepad_max_tokens": 2000, **agent})


def steps(*pairs):
    return [{"text": t, "status": s} for t, s in pairs]


def checklist_call(cid="cl1", **args):
    return Result("", {"in": 500, "out": 20}, [ToolCall(cid, "update_checklist", args)])


# ---------------------------------------------------------------- the tool's rules (no world needed)

def a_run(**kw):
    kw = {"notepad_max_tokens": 2000, "checklist_max_steps": 12, "checklist_step_chars": 120,
          "checklist_note_chars": 200, **kw}
    run = tools.Run(knowledge=None, audience=frozenset({"u1"}), allowed={"p1"}, tz=None, **kw)
    run.sources = {"S1": tools.Source("S1", "k1", "thread", "Thread", "Sales", "p1"),
                   "S2": tools.Source("S2", "k2", "thread", "Hidden", "Budget", "p2")}
    return run


def update(run, **args):
    return asyncio.run(tools.call(run, "update_checklist", args))


def test_one_doing_at_a_time_and_max_steps():
    run = a_run(checklist_max_steps=3)
    bad = update(run, steps=steps(("a", "doing"), ("b", "doing")))
    assert not bad.ok and "Only one step" in bad.text and run.checklist is None
    too_many = update(run, steps=steps(("a", "todo"), ("b", "todo"), ("c", "todo"), ("d", "todo")))
    assert not too_many.ok and "At most 3 steps" in too_many.text
    ok = update(run, steps=steps(("Read the threads", "doing"), ("Write it", "todo")))
    assert ok.ok and "0 of 2 steps done, now: Read the threads" in ok.text
    long_step = update(run, steps=steps(("x" * 121, "todo")))                      # lengths are settings too
    assert not long_step.ok and "120 characters" in long_step.text


def test_an_empty_checklist_is_refused_and_never_counts():
    run = a_run()
    assert not update(run, steps=[]).ok and run.checklist is None
    assert tools.Checklist.from_json({"steps": [], "notes": [], "changed": ""}) is None   # no long budget for it


def test_done_steps_cant_vanish_and_changes_need_a_reason():
    run = a_run()
    update(run, steps=steps(("Read the threads", "done"), ("Check the sheet", "doing"), ("Write it", "todo")))
    assert update(run, steps=steps(("Check the sheet", "done"), ("Write it", "doing"))).ok   # dropped a done step
    assert [s["text"] for s in run.checklist.steps] == ["Read the threads", "Check the sheet", "Write it"]
    assert run.checklist.changed == ""                                       # same steps: only ticks
    no_reason = update(run, steps=steps(("Read the threads", "done"), ("Check the PDF", "doing"), ("Write it", "todo")))
    assert not no_reason.ok and "why_changed" in no_reason.text
    ok = update(run, steps=steps(("Read the threads", "done"), ("Check the PDF", "doing"), ("Write it", "todo")),
                why_changed="the Osaka sheet isn't there; using the PDF")
    assert ok.ok and run.checklist.changed == "the Osaka sheet isn't there; using the PDF"
    update(run, steps=steps(("Read the threads", "done"), ("Check the PDF", "done"), ("Write it", "doing")))
    assert run.checklist.changed == ""                                       # shown until the next update only


def test_a_failed_step_stays_visible():
    run = a_run()
    update(run, steps=steps(("Open the Osaka sheet", "failed"), ("Use the PDF", "doing")))
    got = update(run, steps=steps(("Use the PDF", "done")), why_changed="tidy")
    assert got.ok and "kept the failed step" in got.text
    assert [s["status"] for s in run.checklist.steps] == ["failed", "done"]


def test_notes_need_real_allowed_source_ids_and_are_never_evidence():
    run = a_run()
    assert not update(run, add_notes=[{"text": "x", "sources": ["S1"]}]).ok           # steps first
    update(run, steps=steps(("a", "doing")))
    unknown = update(run, add_notes=[{"text": "300 units", "sources": ["S9"]}])
    assert not unknown.ok and "no 'S9'" in unknown.text
    hidden = update(run, add_notes=[{"text": "budget", "sources": ["S2"]}])
    assert not hidden.ok and "can't be used here" in hidden.text
    none = update(run, add_notes=[{"text": "no source", "sources": []}])
    assert not none.ok
    ok = update(run, add_notes=[{"text": "Northwind wants 300 units", "sources": ["[s1]"]}])
    assert ok.ok and run.checklist.notes == [{"text": "Northwind wants 300 units", "sources": ["S1"]}]
    assert run.evidence[-1] == ""                                            # a note is never evidence
    assert "Northwind wants 300 units (S1)" in run.checklist.render()


def test_the_notepad_size_is_a_limit_and_notes_can_be_dropped():
    run = a_run()
    run.notepad_max_tokens = 170                    # the header + 1 step + 3 long notes fit; a 4th doesn't
    update(run, steps=steps(("a", "doing")))
    for n in range(3):
        assert update(run, add_notes=[{"text": f"finding {n} " + "x" * 120, "sources": ["S1"]}]).ok
    full = update(run, add_notes=[{"text": "one more " + "y" * 150, "sources": ["S1"]}])
    assert not full.ok and "notepad is full" in full.text and len(run.checklist.notes) == 3   # nothing saved
    assert update(run, drop_notes=[1, 2], add_notes=[{"text": "merged finding", "sources": ["S1"]}]).ok
    assert [n["text"] for n in run.checklist.notes][-1] == "merged finding" and len(run.checklist.notes) == 2
    run.notepad_max_tokens = 0
    assert "turned off" in update(run, steps=steps(("a", "done"))).text


# ---------------------------------------------------------------- the cards (no world needed)

def test_working_card_folds_done_steps_and_stays_short():
    st = steps(*[(f"done {i}", "done") for i in range(5)], ("Writing the summary", "doing"),
               *[(f"next {i}", "todo") for i in range(6)])
    card = cardjson.working("c1", "searching…", step=3, about=8, checklist=st, changed="the Osaka sheet isn't there")
    lines = [b["text"] for b in card["body"]]
    assert len(lines) <= 7 and lines[0].startswith("**Working on it** · step 6 of about 12")
    assert "✅ done 4" in lines[1] and "done 0" not in lines[1] and "(+2 more)" in lines[1]
    assert "▶ Writing the summary…" in lines and "• next 2" in lines and "• next 3" not in lines
    assert lines[-1] == "Changed: the Osaka sheet isn't there" and "searching" not in json.dumps(card)
    after = cardjson.working("c1", "", step=1, about=8, checklist=st, changed="x", by_line="Continued by Prince, 10:42")
    assert len(after["body"]) <= 7 and after["body"][0]["text"].startswith("Continued by")
    plain = cardjson.working("c1", "searching…", step=3, about=8)                 # no checklist: as before
    assert [b["text"] for b in plain["body"]] == ["Working on it: searching…", "Step 3 of about 8"]


def test_continue_card_lists_the_open_steps():
    card = cardjson.continue_card("c1", done_so_far="2 of 9 steps", left="up to 20 more tool calls",
                                  chooser_name="Prince", expires="until Wed", personal=True, title="This needs about 7 steps",
                                  open_steps=[f"step {i}" for i in range(7)], wrap_title="Just a quick answer")
    text = card_text(card)
    assert "This needs about 7 steps" in text and "• step 4" in text and "• step 5" not in text and "2 more" in text
    assert buttons(card) == ["Continue", "Just a quick answer"]


# ---------------------------------------------------------------- the runner hook (no world needed)

class Model:
    """A bare model for runner.run_loop: replies in order, remembers what it was sent."""

    def __init__(self, replies):
        self.replies, self.sent = list(replies), []

    async def chat(self, turns, tools=None, system="", effort=None, no_calls=False):
        self.sent.append(list(turns))
        r = self.replies.pop(0)
        r.model, r.ms = "m", 1
        return r


def test_notes_go_last_in_every_call_and_never_into_the_history():
    model = Model([Result("", {}, [ToolCall("a1", "look", {"q": "x"})]), Result("", {}, [ToolCall("a2", "look", {"q": "y"})])])

    async def act(name, args, call_id=""):
        if args["q"] == "y":
            raise runner.Halt("budget")
        return "found x"
    loop = runner.Loop(system="s", prompt="question", tools=[("look", "d", {"type": "object", "properties": {
        "q": {"type": "string"}}})], act=act, pause_on_budget=True, notes=lambda: "NOTEPAD")
    out = asyncio.run(runner.run_loop(model, loop))
    assert all(sent[-1].text == "NOTEPAD" for sent in model.sent) and len(model.sent) == 2
    assert out.paused is not None and not any(t.text == "NOTEPAD" for t in out.paused)    # the saved conversation


def test_an_answer_can_be_sent_back_once():
    model = Model([Result("too early", {}), Result("final", {})])
    seen = []

    def check(text):
        seen.append(text)
        return "steps 2 are open" if len(seen) == 1 else None
    loop = runner.Loop(system="s", prompt="q", tools=[], act=None, check_answer=check)
    out = asyncio.run(runner.run_loop(model, loop))
    assert out.text == "final" and seen == ["too early", "final"]
    assert model.sent[1][-1].role == "user" and "steps 2 are open" in model.sent[1][-1].text


@pytest.mark.parametrize("notes", [False, True])
def test_the_compaction_warning_points_to_the_notes(notes):
    turns = [Turn("user", "q"), Turn("tool", "x" * 3800, tool_call_id="1", name="t")]
    out = asyncio.run(compact.compact(turns, clear_at=1000, summarize_at=5000, continue_at=9000, notes=notes))
    assert out[-1].text == (compact.WARNING_NOTES if notes else compact.WARNING)


# ---------------------------------------------------------------- whole runs over the simulated world

def run_it(world, tmp_path, meter, script, inc=None, helper=None, test=False, **agent):
    brain = Brain(script, helper)
    answers = Answers(world["k"], LLM(brain, meter, ["main"]),
                      limits_with(tmp_path, **{"rerank": False, "fact_check": False, **agent}))
    out = Out()
    inc = inc or personal(world["k"], "prince", "Catch me up on the launch, the GPU deal and Northwind")
    inc.asker_mri = inc.asker_mri or "29:prince"

    async def go():
        rid = await answers.take(inc, out, test=test)
        await answers.wait()
        return rid
    rid = world["loop"].run_until_complete(go())
    return {"rid": rid, "run": rs.get(world["k"].conn, rid), "brain": brain, "answers": answers, "out": out, "inc": inc,
            "trail": rs.trail(world["k"].conn, rid), "checklist": rs.checklist(world["k"].conn, rid)}


def calcs(n, start=1):
    return [tool_call("calc", expression=f"{i}+{i}") for i in range(start, start + n)]


def test_a_long_task_keeps_its_checklist_and_ticks_honestly(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [
        checklist_call(steps=steps(("Find the launch date", "doing"), ("Find the order", "todo"))),
        tool_call("search_knowledge", query="launch date"),
        lambda turns: checklist_call("cl2", steps=steps(("Find the launch date", "done"), ("Find the order", "doing")),
                                     add_notes=[{"text": "launch moved", "sources": [first_source(turns)]}]),
        tool_call("search_knowledge", query="Northwind order number"),
        checklist_call("cl3", steps=steps(("Find the launch date", "done"), ("Find the order", "done"))),
        say("Done [S1].\nSTATUS: answered")])
    b = r["brain"]
    assert "update_checklist" in b.offered[0] and "# Skill: longer tasks" in b.systems[0]
    assert not b.turns[0][-1].text.startswith("Your checklist")                    # nothing to add yet
    assert all(t[-1].text.startswith("Your checklist and notes") for t in b.turns[1:])   # last, every call after
    assert "1. [done] Find the launch date" in b.turns[-1][-1].text and "launch moved (S1)" in b.turns[-1][-1].text
    later = [t.text for t in b.turns[-1][:-1]]
    assert not any(x.startswith("Your checklist and notes") for x in later)       # never kept in the history
    assert r["run"]["state"] == "done" and "Not done" not in r["run"]["answer"]
    cl = r["checklist"]
    assert [s["calls"] for s in cl["steps"]] == [1, 1] and cl["notes"][0]["sources"] == ["S1"]   # stays (60 days)
    assert r["run"]["steps"] == 2                                                  # the checklist is not a step


def test_no_checklist_after_a_few_calls_gets_one_nudge(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [*calcs(5), say("ok\nSTATUS: answered")])
    results = [t.text for t in r["brain"].turns[-1] if t.role == "tool"]
    assert [service.NUDGE_TEXT in x for x in results] == [False, False, False, True, False]
    assert r["checklist"] is None


def test_a_stale_checklist_gets_a_reminder(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [checklist_call(steps=steps(("Add things up", "doing"), ("Answer", "todo"))),
                                        *calcs(6), say("ok\nSTATUS: answered")], answer_steps=10)
    results = [t.text for t in r["brain"].turns[-1] if t.role == "tool" and t.name == "calc"]
    assert [service.STALE_TEXT in x for x in results] == [False, False, False, False, True, False]
    assert r["checklist"]["steps"][0]["calls"] == 6


def test_answering_with_open_steps_gets_one_reminder_then_a_not_done_line(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [
        checklist_call(steps=steps(("Read the threads", "done"), ("Check the sheet", "doing"), ("Post it", "todo"))),
        say("Here it is.\nSTATUS: answered"),
        say("Here it is, really.\nSTATUS: partial")])
    reminder = r["brain"].turns[2][-2]                                             # before the notepad
    assert reminder.role == "user" and "steps 2, 3 of your checklist are still open" in reminder.text
    assert r["run"]["answer"] == "Here it is, really.\n\n⚠️ Not done: Check the sheet; Post it"
    assert any("open steps 2, 3" in (a["note"] or "") for a in r["trail"])


def test_a_note_never_makes_a_number_supported(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [
        tool_call("search_knowledge", query="How many units does Northwind want"),
        lambda turns: checklist_call(steps=steps(("Find the units", "done")),
                                     add_notes=[{"text": "Northwind wants 4,321 units", "sources": [first_source(turns)]}]),
        lambda turns: say("Northwind wants **4,321** units [S1].\nSTATUS: answered")],
        inc=personal(world["k"], "rachitaa", "How many units does Northwind want?"),
        helper=lambda p: BackendError("server", 500))
    assert r["run"]["answer"].endswith(checks.NOT_SURE) and r["run"]["status"] == "partial"


def test_notepad_off_is_max_as_before(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [*calcs(5), say("ok\nSTATUS: answered")], notepad_max_tokens=0)
    b = r["brain"]
    assert "update_checklist" not in b.offered[0] and "# Skill: longer tasks" not in b.systems[0]
    assert not any(service.NUDGE_TEXT in t.text for t in b.turns[-1])


# ---------------------------------------------------------------- a big checklist: the Continue card at once

BIG = steps(("Read the launch thread", "doing"), *[(f"Check part {i}", "todo") for i in range(1, 7)])


def early(world, tmp_path, meter, after=()):
    r = run_it(world, tmp_path, meter, [checklist_call("big", steps=BIG), *after], answer_steps=4)
    r["card"] = cs.for_run(world["k"].conn, r["rid"], "continue")[0]
    return r


def press(world, r, verb, answers=None):
    async def go():
        a = answers or r["answers"]
        got = await a.card_action(r["card"]["id"], verb, ID("prince"), "Prince", r["out"])
        await a.wait()
        return got
    return world["loop"].run_until_complete(go())


def test_a_checklist_bigger_than_the_budget_asks_at_once(world, tmp_path, meter):
    r = early(world, tmp_path, meter)
    assert r["run"]["state"] == "waiting_continue" and r["run"]["steps"] == 0          # nothing spent on tools yet
    assert r["checklist"]["steps"][0]["text"] == "Read the launch thread"
    kind, mine = press(world, r, "refresh")
    text = card_text(mine)
    assert "This needs about 7 steps" in text and "0 of 7 steps" in text and "• Check part 4" in text
    assert "up to 20 more tool calls" in text and buttons(mine) == ["Continue", "Just a quick answer"]


def test_continue_gives_the_long_budget_and_keeps_the_checklist(world, tmp_path, meter):
    r = early(world, tmp_path, meter)
    r["brain"].steps = [*calcs(6), say("All checked.\nSTATUS: answered")]           # 6 calls > the answer budget (4)
    kind, card = press(world, r, "continue")
    assert "Read the launch thread" in card_text(card)                             # the Working card shows the steps
    run = rs.get(world["k"].conn, r["rid"])
    assert run["state"] == "done" and run["steps"] == 6
    slot = next(t.text for t in r["brain"].turns[-1] if t.tool_call_id == "big")
    assert slot.startswith("Your checklist is saved. Prince said Continue: you have 20 more steps")
    assert r["brain"].turns[-1][-1].text.startswith("Your checklist and notes")      # the notepad came back


def test_just_a_quick_answer_uses_the_notes_and_says_what_is_not_done(world, tmp_path, meter):
    r = early(world, tmp_path, meter)
    r["brain"].steps = [say("Quick: the launch moved.\nSTATUS: partial")]
    press(world, r, "wrap_up")
    sent = r["brain"].turns[-1]
    assert r["brain"].no_calls[-1] is True and sent[-2].text.startswith("Your checklist and notes")
    assert "Your checklist is saved" in next(t.text for t in sent if t.tool_call_id == "big")
    answer = rs.get(world["k"].conn, r["rid"])["answer"]
    assert answer.startswith("Quick: the launch moved.") and "⚠️ Not done: Read the launch thread; Check part 1" in answer


def test_continue_after_a_restart_keeps_the_checklist(world, tmp_path, meter):
    r = early(world, tmp_path, meter)
    brain = Brain([say("Done.\nSTATUS: answered")])
    fresh = Answers(world["k"], LLM(brain, meter, ["main"]),
                    limits_with(tmp_path, answer_steps=4, rerank=False, fact_check=False))   # Max restarted
    press(world, r, "continue", answers=fresh)
    assert brain.turns[0][-1].text.startswith("Your checklist and notes") and "Check part 6" in brain.turns[0][-1].text
    assert rs.get(world["k"].conn, r["rid"])["state"] == "done"


def test_an_answer_test_gets_the_long_budget_at_once(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [checklist_call("big", steps=BIG), *calcs(6), say("ok\nSTATUS: answered")],
               answer_steps=4, test=True)
    assert r["run"]["state"] == "done" and r["run"]["steps"] == 6
    assert any("early continue" in (a["note"] or "") for a in r["trail"]) and not cs.for_run(world["k"].conn, r["rid"])


def test_an_answer_test_with_the_long_budget_also_gets_more_time(world, tmp_path, meter, monkeypatch):
    """Review 2 Dec: the time limit was fixed at the start (answer budget), so a long test run was cut off."""
    monkeypatch.setattr(service, "GRACE_S", -4.0)                  # the answer budget's whole time: 5 - 4 = 1 s

    class Slow(Brain):                                             # the checklist at once, then slow calls
        async def chat(self, *a, **kw):
            if self.turns:
                await asyncio.sleep(0.6)
            return await super().chat(*a, **kw)
    brain = Slow([checklist_call("big", steps=BIG), *calcs(2), say("ok\nSTATUS: answered")])
    answers = Answers(world["k"], LLM(brain, meter, ["main"]),
                      limits_with(tmp_path, answer_steps=4, answer_seconds=5, long_seconds=10, rerank=False,
                                  fact_check=False))

    async def go():
        rid = await answers.take(personal(world["k"], "prince", "big task"), Out(), test=True)
        return await answers.finished(rid)
    run = world["loop"].run_until_complete(go())
    assert (run["state"], run["error"]) == ("done", None)                         # ~2.4 s: past 1 s, within 6 s


def test_sending_the_same_checklist_again_is_not_going_in_circles(world, tmp_path, meter):
    same = steps(("Look it up", "doing"), ("Answer", "todo"))
    r = run_it(world, tmp_path, meter, [checklist_call(f"cl{i}", steps=same) for i in range(4)]
               + [say("ok\nSTATUS: answered")])
    assert r["run"]["state"] == "done" and r["run"]["error"] is None


def test_no_reminder_when_the_budget_is_used_up(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [checklist_call(steps=steps(("Add up", "doing"), ("Answer", "todo"))),
                                        *calcs(2), say("What I have.\nSTATUS: partial")], answer_steps=2)
    assert len(r["brain"].turns) == 4 and r["run"]["state"] == "done"                # answered, no Continue card
    assert r["run"]["answer"].endswith("⚠️ Not done: Add up; Answer")
    assert not any("reminded" in (a["note"] or "") for a in r["trail"])


def test_a_checklist_after_a_continue_never_asks_a_second_time(world, tmp_path, meter):
    r = run_it(world, tmp_path, meter, [tool_call("ask_for_more_steps", reason="many threads", done_so_far="2 of 9")],
               answer_steps=4)
    r["card"] = cs.for_run(world["k"].conn, r["rid"], "continue")[0]
    r["brain"].steps = [checklist_call("big", steps=BIG), say("ok\nSTATUS: answered")]
    press(world, r, "continue")
    assert rs.get(world["k"].conn, r["rid"])["state"] == "done"
    assert len(cs.for_run(world["k"].conn, r["rid"], "continue")) == 1                # one click at most


# ---------------------------------------------------------------- the Working card, approvals, forgetting

def test_the_working_card_shows_the_checklist(world, tmp_path, meter, monkeypatch):
    monkeypatch.setattr(service, "PROGRESS_EVERY_S", 0)                         # every update, not every 1.5 s

    class Slow(Brain):
        async def chat(self, *a, **kw):
            await asyncio.sleep(0.2)
            return await super().chat(*a, **kw)
    script = [checklist_call(steps=steps(("Look it up", "doing"), ("Answer", "todo"))),
              tool_call("calc", expression="1+1"),
              checklist_call("cl2", steps=steps(("Look it up", "failed"), ("Ask Praga", "doing"), ("Answer", "todo")),
                             why_changed="the sheet isn't there"),
              tool_call("calc", expression="2+2"), say("ok\nSTATUS: answered")]
    answers = Answers(world["k"], LLM(Slow(script), meter, ["main"]),
                      limits_with(tmp_path, working_card_after_s=0, rerank=False, fact_check=False))
    out, inc = Out(), personal(world["k"], "prince", "long one")
    inc.asker_mri = "29:prince"

    async def go():
        await answers.take(inc, out)
        await answers.wait()
    world["loop"].run_until_complete(go())
    shown = [card_text(card_of(a)) for _, a in out.updates if card_of(a)]
    assert any("▶ Ask Praga…" in s and "❌ Look it up" in s and "Changed: the sheet isn't there" in s for s in shown)
    assert not any("calculating" in s for s in shown if "▶" in s)                   # no tool chatter with a checklist


def test_an_action_on_the_checklist_still_waits_for_its_approval(world, tmp_path, meter):
    from tests.unit.test_agent import approval_run, press as press_card, share_steps
    p = approval_run(world, tmp_path, meter, "rachitaa",
                     [checklist_call(steps=steps(("Find the order", "doing"), ("Post it in Sales General", "todo"))),
                      *share_steps()],
                     after=[say("Posted.\nSTATUS: answered")], notepad_max_tokens=2000)
    assert rs.get(world["k"].conn, p["rid"])["state"] == "waiting_approval" and p["elsewhere"].posted == []
    press_card(world, p, "approve", "rachitaa", "Rachitaa")
    assert p["brain"].turns[-1][-1].text.startswith("Your checklist and notes")      # survives the approval pause
    assert len(p["elsewhere"].posted) == 1


def test_the_long_task_test_scores_by_code():
    from tests.long_task_quality import has, score, summary
    assert has("Total **¥107,584,800** [1]", "107,584,800") and has("12.6 kg", "12.6 kg") and has("1000 W", "1,000 W")
    assert has("an 8% discount", "8%") and not has("an 18% discount", "8%") and not has("5 weeks", "3 weeks")
    s = {"id": "L10", "kind": "long", "person": "p", "question": "q", "keys": ["300", "107,584,800"]}
    got = {"answer": "300 units, ¥107,584,800. The Osaka sheet isn't there.", "cost_usd": 0.03,
           "checklist": {"steps": [{"text": "Osaka sheet", "status": "failed", "calls": 1},
                                   {"text": "Order", "status": "done", "calls": 0}],
                         "notes": [{"text": "300 units", "sources": ["S2"]}], "changed": ""},
           "trail": [{"note": "early continue (7 steps): test run, long budget at once"}]}
    r = score(s, got)
    assert r["right"] and r["replanned"] and r["clicks"] == 1 and (r["done_steps"], r["honest_done"]) == (1, 0)
    assert not score(s, {**got, "answer": "300 units, ¥107,584,800."})["right"]       # must say the file is missing
    total = summary([r, {**r, "id": "S01", "kind": "short", "checklist": False, "done_steps": 0, "honest_done": 0}])
    assert total["long_checklist"] == 1 and total["short_no_checklist"] == 1 and total["honest_ticks"] == 0


def test_forgetting_wipes_the_checklist_too(world):
    conn = world["k"].conn
    rid = rs.new_run(conn, conversation="a:forget-cl", asker=ID("prince"), asker_name="Prince", message_id="fcl1",
                     question="?", task_type="answer")["id"]
    secret = "Northwind's buyer said the budget is tight this quarter"
    rs.set_checklist(conn, rid, {"steps": [], "notes": [{"text": secret, "sources": ["S1"]}], "changed": ""})
    assert rs.scrub(conn, [secret]) >= 1 and secret not in json.dumps(rs.checklist(conn, rid))
