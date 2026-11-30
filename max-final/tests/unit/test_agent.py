"""Answering (Step 5), offline and free: a scripted model plays the AI's turns over the real simulated world, so every
path of the loop is checked: answer with sources, privacy by audience, live member check, checks before posting,
budget, loop guard, model down, queue, duplicates, restart."""

import asyncio
import re
import uuid

import httpx
import pytest
from docx import Document
from pypdf import PdfReader

from limits import LimitsStore
from max.agent import checks, service, tools
from max.agent.intake import Incoming
from max.agent.service import Answers
from max.config import load_teams_settings
from max.knowledge import extract
from max.knowledge.service import Knowledge
from max.llm import LLM, BackendError, Result, ToolCall
from max.store import knowledge as kn
from max.store import runs as rs
from teams_sim.cloud.bot_connector import guid
from teams_sim.server import create_app

ID = lambda p: guid("user", p)  # noqa: E731


# ---------------------------------------------------------------- the world, read once for this file

@pytest.fixture(scope="module")
def world(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("agent")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TEAMS_SIM_TODAY", "2026-11-27")
        mp.setenv("LIMITS_FILE", str(tmp / "limits.toml"))
        mp.setattr(extract, "read_docx", lambda p: [
            {"title": "text", "where": {"section": ""}, "text": "\n".join(x.text for x in Document(p).paragraphs)}])

        async def pdf(p, name, see):
            pages = [pg.extract_text() or "" for pg in PdfReader(p).pages]
            return [{"title": f"page {n}", "where": {"page": n}, "text": t} for n, t in enumerate(pages, 1) if t.strip()], "ok", "", 0
        mp.setattr(extract, "read_pdf", pdf)
        sim = create_app(db_path=tmp / "sim.db", bot_url=None)
        settings = load_teams_settings(_env_file=None, teams_mode="sim")
        k = Knowledge(settings, tmp / "max", LimitsStore(), transport=httpx.ASGITransport(app=sim))
        k.graph.base = "http://sim/graph/v1.0"
        loop = asyncio.new_event_loop()
        loop.run_until_complete(k.update())
        yield {"sim": sim, "k": k, "loop": loop}
        loop.close()


def place(k, name):
    return next(p for p in kn.places(k.conn) if p["name"] == name)


def personal(k, pid, text, mid=None):
    mid = mid or uuid.uuid4().hex[:8]
    return Incoming(id=mid, text=text, conversation_id=f"a:{pid}-{mid}", conversation_type="personal",
                    asker_id=ID(pid), asker_name=pid.capitalize())


def in_channel(k, pid, name, text, mid=None):
    mid = mid or uuid.uuid4().hex[:8]
    p = place(k, name)
    return Incoming(id=mid, text=text, conversation_id=f"{p['graph_id']};messageid={mid}", conversation_type="channel",
                    asker_id=ID(pid), asker_name=pid.capitalize(), team_id=p["team_id"], channel_id=p["graph_id"],
                    thread_root=mid)


# ---------------------------------------------------------------- a scripted model

def tool_call(name, **args):
    return Result("", {"in": 500, "out": 20}, [ToolCall(f"c{abs(hash((name, str(args)))) % 10**6}", name, args)])


def say(text):
    return Result(text, {"in": 900, "out": 60})


def last_tool(turns):
    return next(t.text for t in reversed(turns) if t.role == "tool")


def first_source(turns):
    m = re.search(r"\[(S\d+)\]", last_tool(turns))
    return m.group(1) if m else "S1"


class Brain:
    """Plays the model. Each step: a Result, an exception, or a function(turns) -> Result.
    `helper(prompt)` answers the small AI steps (re-rank, fact-check, fix)."""

    def __init__(self, steps, helper=None):
        self.steps, self.helper = list(steps), helper or (lambda prompt: '{"ok": true}')
        self.turns, self.asks, self.no_calls = [], [], []

    async def generate(self, model, prompt, system, max_output_tokens, timeout_s, images=None):
        self.asks.append(prompt)
        out = self.helper(prompt)
        if isinstance(out, Exception):
            raise out
        return Result(out, {"in": 300, "out": 10})

    async def chat(self, model, turns, system, tools, max_output_tokens, timeout_s, effort=None, no_calls=False):
        self.turns.append(list(turns))
        self.no_calls.append(no_calls)
        step = self.steps.pop(0) if self.steps else say("Done.\nSTATUS: answered")
        if callable(step):
            step = step(turns)
        if isinstance(step, Exception):
            raise step
        return step

    async def embed(self, *a, **kw):
        raise BackendError("not_found", 404)


class Out:
    def __init__(self):
        self.posted, self.typed = [], 0

    async def typing(self):
        self.typed += 1

    async def post(self, activity):
        self.posted.append(activity)
        return f"m{len(self.posted)}"


def limits_with(tmp_path, **agent):
    lines = ["[agent]"] + [f"{k} = {str(v).lower() if isinstance(v, bool) else v}" for k, v in agent.items()]
    (tmp_path / "limits.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return LimitsStore(user_file=tmp_path / "limits.toml")


def answer(world, tmp_path, meter, steps, inc, helper=None, **agent):
    brain = Brain(steps, helper)
    llm = LLM(brain, meter, ["main"])
    agent = {"rerank": False, "fact_check": False, **agent}
    answers = Answers(world["k"], llm, limits_with(tmp_path, **agent))
    out = Out()

    async def go():
        rid = await answers.take(inc, out)
        await answers.wait()
        return rid
    rid = world["loop"].run_until_complete(go())
    return {"run": rs.get(world["k"].conn, rid) if rid else None, "out": out, "brain": brain, "answers": answers,
            "trail": rs.trail(world["k"].conn, rid) if rid else []}


def text_of(activity):
    return activity.text


def entities(activity):
    return activity.model_dump(by_alias=True, exclude_none=True).get("entities") or []


# ---------------------------------------------------------------- the happy path

def test_answer_with_numbered_teams_citations(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [
        tool_call("search_knowledge", query="Northwind order number", other_phrasings=["Northwind PO"]),
        lambda turns: say(f"Northwind's order number is **NW-26-0418** [{first_source(turns)}].\nSTATUS: answered"),
    ], personal(world["k"], "rachitaa", "What's Northwind's order number?"))
    run, posted = r["run"], r["out"].posted
    assert run["state"] == "done" and run["status"] == "answered"
    assert len(posted) == 1 and text_of(posted[0]) == "Northwind's order number is **NW-26-0418** [1]."
    msg = entities(posted[0])[0]
    assert "AIGeneratedContent" in msg["additionalType"]                   # Teams' "AI generated" label
    cite = msg["citation"][0]
    assert cite["position"] == 1 and cite["appearance"]["url"].startswith("https://")
    assert posted[0].channel_data.feedback_loop.type == "default"           # Teams' 👍/👎
    assert [s["n"] for s in run["sources"]] == [1] and run["steps"] == 1
    assert [a["node"] for a in r["trail"]][:3] == ["intake", "think", "tool"] and r["trail"][-1]["node"] == "reply"
    assert "STATUS" not in text_of(posted[0])


def test_the_model_sees_the_situation_and_the_conversation(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [say("Hello Prince 👋\nSTATUS: answered")],
               in_channel(world["k"], "prince", "Product Planning > General", "@Max hi"))
    prompt = r["brain"].turns[0][0].text
    assert "Prince asks you in a thread in the channel Product Planning > General" in prompt
    assert "Everyone here will see your answer" in prompt and "Today:" in prompt


def test_numbers_by_code_query_sheet_sums_only_the_matching_rows(world, tmp_path, meter):
    def sheet(turns):
        sid = re.search(r"\[(S\d+)\][^\n]*Parts prices\.xlsx", last_tool(turns)).group(1)
        return tool_call("query_sheet", file_id=sid, sheet="Memory orders", op="sum", column="Line total (JPY)",
                         filter={"Month": "October"})
    r = answer(world, tmp_path, meter, [
        tool_call("search_knowledge", query="Memory orders sheet", kind="file"),
        sheet,
        lambda turns: say(f"¥**{re.search(r'sum = ([\d,]+)', last_tool(turns)).group(1)}** [S2]\nSTATUS: answered"),
    ], personal(world["k"], "praga", "Total memory spend in October?"))
    tool_out = last_tool(r["brain"].turns[-1])
    assert "sum = 29,790,000" in tool_out and "rows 2-5" in tool_out
    assert text_of(r["out"].posted[0]).startswith("¥**29,790,000** [")


# ---------------------------------------------------------------- privacy (R-8): the audience is set by code

def _search_canary(world, tmp_path, meter, inc):
    r = answer(world, tmp_path, meter, [tool_call("search_knowledge", query="project codename for the GPU deal"),
                                        say("ok\nSTATUS: not_found")], inc)
    return last_tool(r["brain"].turns[-1])


def test_private_channel_only_in_a_members_own_chat(world, tmp_path, meter):
    k = world["k"]
    assert "BLUEHERON" in _search_canary(world, tmp_path, meter, personal(k, "prince", "codename?"))
    assert "BLUEHERON" not in _search_canary(world, tmp_path, meter, personal(k, "rachitaa", "codename?"))
    # Prince is in Budget, but the General channel's members are not: nothing from Budget there
    assert "BLUEHERON" not in _search_canary(world, tmp_path, meter,
                                             in_channel(k, "prince", "Product Planning > General", "codename?"))


def test_ids_the_model_never_saw_open_nothing(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [tool_call("read_thread", thread_id="S7"), say("ok\nSTATUS: not_found")],
               personal(world["k"], "rachitaa", "open S7"))
    assert "There is no source 'S7'" in last_tool(r["brain"].turns[-1])


def test_live_member_check_drops_a_place_someone_left(world, tmp_path, meter):
    k, db = world["k"], world["sim"].state.conn
    budget = place(k, "Product Planning > Budget")
    assert ID("karthi") in budget["members"]                     # Max's copy still says Karthi is in Budget
    db.execute("DELETE FROM channel_members WHERE channel_id = 'pp-budget' AND person_id = 'karthi'")
    try:
        out = _search_canary(world, tmp_path, meter, personal(k, "karthi", "codename?"))
        assert "BLUEHERON" not in out
        assert ID("karthi") not in place(k, "Product Planning > Budget")["members"]   # and the copy is fixed
    finally:
        db.execute("INSERT INTO channel_members VALUES ('pp-budget', 'karthi')")
        kn.set_members(k.conn, budget["key"], budget["members"])


# ---------------------------------------------------------------- checks before posting

def test_unknown_sources_are_removed(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [
        tool_call("search_knowledge", query="Northwind order number"),
        lambda turns: say(f"It's NW-26-0418 [{first_source(turns)}] [S9].\nSTATUS: answered"),
    ], personal(world["k"], "rachitaa", "Northwind order?"), helper=lambda p: "It's NW-26-0418 [S9].\nSTATUS: answered")
    assert text_of(r["out"].posted[0]) == "It's NW-26-0418."            # the fix kept S9: removed anyway
    assert any("don't exist: S9" in (a["note"] or "") for a in r["trail"])


def test_a_number_no_tool_gave_is_fixed_once(world, tmp_path, meter):
    def fixer(prompt):
        assert "4,321" in prompt and "Tool results" in prompt
        return "Northwind wants **300** units [S1].\nSTATUS: answered"
    r = answer(world, tmp_path, meter, [
        tool_call("search_knowledge", query="How many units does Northwind want"),
        lambda turns: say(f"Northwind wants **4,321** units [{first_source(turns)}].\nSTATUS: answered"),
    ], personal(world["k"], "rachitaa", "How many units does Northwind want?"), helper=fixer)
    assert text_of(r["out"].posted[0]) == "Northwind wants **300** units [1]."


def test_still_unsupported_after_the_fix_says_not_sure(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [
        tool_call("search_knowledge", query="Northwind units"),
        lambda turns: say(f"They want 4,321 units [{first_source(turns)}].\nSTATUS: answered"),
    ], personal(world["k"], "rachitaa", "Northwind units?"), helper=lambda p: BackendError("server", 500))
    assert text_of(r["out"].posted[0]).endswith(checks.NOT_SURE) and r["run"]["status"] == "partial"


def test_fact_check_problems_go_to_the_fixer(world, tmp_path, meter):
    asked = []

    def helper(prompt):
        asked.append(prompt[:40])
        if "Check an answer against its sources" in prompt:
            return '{"ok": false, "problems": ["the discount is 8%, not 10%"]}'
        return "Northwind got **8%** [S1].\nSTATUS: answered"
    r = answer(world, tmp_path, meter, [
        tool_call("search_knowledge", query="Northwind discount"),
        lambda turns: say(f"Northwind got **10%** [{first_source(turns)}].\nSTATUS: answered"),
    ], personal(world["k"], "rachitaa", "What discount did we offer Northwind?"), helper=helper, fact_check=True)
    assert text_of(r["out"].posted[0]) == "Northwind got **8%** [1]."
    assert any("the discount is 8%, not 10%" in (a["note"] or "") for a in r["trail"])


# ---------------------------------------------------------------- budgets, loop guard, failures

def test_budget_used_up_answers_with_what_was_found(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [
        tool_call("search_knowledge", query="launch date"),
        tool_call("search_knowledge", query="launch moved"),
        tool_call("search_knowledge", query="launch plan"),        # step 3 > budget of 2: not run
        say("Here is what I found so far: the launch date moved [S1].\nSTATUS: partial"),
    ], personal(world["k"], "prince", "When is the launch?"), answer_steps=2)
    assert r["run"]["state"] == "done" and r["run"]["steps"] == 2 and r["run"]["status"] == "partial"
    assert r["brain"].no_calls[-1] is True                         # the last turn: tools declared, no calls allowed
    assert "Not run: the budget is used up." in [t.text for t in r["brain"].turns[-1] if t.role == "tool"]


def test_loop_guard_stops_the_third_identical_call(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [tool_call("calc", expression="1+1")] * 5,
               personal(world["k"], "prince", "loop"))
    assert r["run"]["state"] == "failed" and r["run"]["error"] == "loop guard"
    assert text_of(r["out"].posted[0]) == service.LOOP_TEXT


def test_model_down_says_so_never_silence(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [BackendError("server", 503)] * 4, personal(world["k"], "prince", "hi"))
    assert r["run"]["state"] == "failed" and text_of(r["out"].posted[0]).startswith("Sorry, I can't reach my AI model")


def test_daily_budget_reached_says_so(world, tmp_path, meter):
    meter.set_paused(True)
    try:
        r = answer(world, tmp_path, meter, [say("x")], personal(world["k"], "prince", "hi"))
    finally:
        meter.set_paused(False)
    assert text_of(r["out"].posted[0]) == service.PAUSED_TEXT


def test_a_tool_that_breaks_never_breaks_the_run(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [tool_call("calc", expression="__import__('os')"),
                                        lambda turns: say(f"Can't. ({last_tool(turns)[:20]})\nSTATUS: not_found")],
               personal(world["k"], "prince", "calc"))
    assert "Problem: Only numbers" in last_tool(r["brain"].turns[-1]) and r["run"]["state"] == "done"


# ---------------------------------------------------------------- queue, duplicates, restart

def test_one_run_at_a_time_per_conversation_and_none_dropped(world, tmp_path, meter):
    brain = Brain([say("first\nSTATUS: answered"), say("second\nSTATUS: answered")])
    answers = Answers(world["k"], LLM(brain, meter, ["main"]), limits_with(tmp_path, rerank=False, fact_check=False))
    out = Out()
    a = personal(world["k"], "prince", "one")
    b = Incoming(**{**a.__dict__, "id": "qb", "text": "two"})

    async def go():
        await answers.take(a, out)
        await answers.take(b, out)
        await answers.wait()
    world["loop"].run_until_complete(go())
    assert [text_of(x) for x in out.posted] == [service.QUEUED_TEXT, "first", "second"]


def test_the_same_question_delivered_twice_is_one_run(world, tmp_path, meter):
    answers = Answers(world["k"], LLM(Brain([say("x\nSTATUS: answered")]), meter, ["main"]), limits_with(tmp_path))
    inc = personal(world["k"], "prince", "dup")

    async def go():
        first = await answers.take(inc, Out())
        second = await answers.take(inc, Out())
        await answers.wait()
        return first, second
    first, second = world["loop"].run_until_complete(go())
    assert first and second is None


def test_after_a_restart_unfinished_runs_are_told(world, tmp_path, meter):
    conn = world["k"].conn
    rid = rs.new_run(conn, conversation="a:restart", asker=ID("prince"), asker_name="Prince", message_id=uuid.uuid4().hex,
                     question="?", task_type="answer")["id"]
    rs.start(conn, rid)
    answers = Answers(world["k"], None, limits_with(tmp_path))
    out = Out()
    n = world["loop"].run_until_complete(answers.recover(lambda run: out))
    assert n >= 1 and rs.get(conn, rid)["state"] == "failed" and text_of(out.posted[-1]) == service.RESTARTED_TEXT


# ---------------------------------------------------------------- pieces of the tools

def test_calculator_is_arithmetic_only():
    assert tools.safe_eval("(16,900 - 14,200) / 14,200 * 100") == pytest.approx(19.0140845)
    for bad in ("__import__('os')", "a + 1", "2 ** 1000", "open('x')", "[1, 2]"):
        with pytest.raises(tools.ToolError):
            tools.safe_eval(bad)


def test_snippet_keeps_the_heading_and_the_best_lines():
    text = "Heading line\n" + "\n".join(f"filler {i}" for i in range(200)) + "\nThe GPU price is 62000\n" + "end"
    s = tools.snippet(text, "GPU price")
    assert s.startswith("Heading line") and "The GPU price is 62000" in s and len(s) < 1500


def test_status_line_is_read_and_removed():
    assert service.split_status("Answer.\n**STATUS:** not found") == ("Answer.", "not_found")
    assert service.split_status("Answer without status") == ("Answer without status", "answered")
    assert service.split_status("Answer\nSTATUS: answered\n\nMore after it") == ("Answer\n\nMore after it", "answered")
    assert service.split_status("A\nSTATUS: not_answered")[1] == "not_found"
    assert service.split_status("A\nSTATUS: COMPLETED")[1] == "answered"


# ---------------------------------------------------------------- review fixes (30 Nov 2026)

def test_stopping_max_mid_answer_leaves_the_run_for_please_ask_again(world, tmp_path, meter):
    class Hang(Brain):
        async def chat(self, *a, **kw):
            await asyncio.sleep(30)
    answers = Answers(world["k"], LLM(Hang([]), meter, ["main"], timeout_s=60, deadline_s=90), limits_with(tmp_path))

    async def go():
        rid = await answers.take(personal(world["k"], "prince", "stop?"), Out())
        await asyncio.sleep(0.3)
        for t in list(answers.tasks):
            t.cancel()                                   # what asyncio does when Max is stopped
        await asyncio.gather(*answers.tasks, return_exceptions=True)
        return rid
    rid = world["loop"].run_until_complete(go())
    assert rs.get(world["k"].conn, rid)["state"] == "running"      # recover() will tell the asker


def test_audience_unknown_when_teams_cant_say_who_is_here(world, tmp_path, meter, monkeypatch):
    async def down(key):
        raise RuntimeError("Graph down")
    monkeypatch.setattr(world["k"], "live_members", down)
    r = answer(world, tmp_path, meter, [tool_call("search_knowledge", query="Northwind order number"),
                                        say("x\nSTATUS: not_found")],
               in_channel(world["k"], "rachitaa", "Sales > Big accounts", "order?"))
    assert r["run"]["audience"] == [] and "Nothing found" in last_tool(r["brain"].turns[-1])


def test_calc_refuses_giant_numbers_fast_and_made_up_inputs(world):
    import time as t
    t0 = t.time()
    with pytest.raises(tools.ToolError):
        tools.safe_eval("((((99**99)**99)**99)**99)")
    assert t.time() - t0 < 0.5
    run = tools.Run(knowledge=world["k"], audience=frozenset(), allowed=set(), tz=world["k"].tz,
                    evidence=["row 3: 14200 | 16900"])
    ok = world["loop"].run_until_complete(tools.call(run, "calc", {"expression": "(16900 - 14200) / 14200 * 100"}))
    bad = world["loop"].run_until_complete(tools.call(run, "calc", {"expression": "123456 + 0"}))
    assert ok.ok and "19.0141" in ok.text and run.evidence[-1] == "19.0141"
    assert not bad.ok and "123456" in bad.text


def test_number_check_sees_every_tool_result(world):
    from types import SimpleNamespace
    run = tools.Run(knowledge=world["k"], audience=frozenset(), allowed=set(), tz=world["k"].tz,
                    evidence=["first search: total 29,790,000"] + ["x" * 9000] * 3)
    situation = SimpleNamespace(incoming=SimpleNamespace(text="total?"), history=[])
    assert checks.code_problems("It is ¥29,790,000.", run, situation) == []


def test_recover_does_not_post_for_answer_tests(world, tmp_path):
    conn = world["k"].conn
    rid = rs.new_run(conn, conversation="test:abc", asker=ID("prince"), asker_name="Prince", message_id=uuid.uuid4().hex,
                     question="?", task_type="answer")["id"]
    rs.start(conn, rid)
    out = Out()
    world["loop"].run_until_complete(Answers(world["k"], None, limits_with(tmp_path)).recover(lambda run: out))
    assert rs.get(conn, rid)["state"] == "failed" and not any("test:abc" in str(x) for x in out.posted)


def test_number_check():
    ev = "(16900-14200)/14200*100 = 19.014085\nrow 3: 32 GB | 14200 | 16900\nsum = 29,790,000"
    assert checks.unsupported_numbers("**+19.0%** (14,200 → 16,900), ¥29.79M, 3 weeks", ev) == []
    assert checks.unsupported_numbers("about 4,321 units", ev) == ["4,321"]


def test_only_reading_tools_and_no_L4_in_step_5():
    assert {t.name for t in tools.for_task("answer")} == {"search_knowledge", "read_thread", "list_recent", "read_file",
                                                          "query_sheet", "calc", "list_people"}
    assert all(t.level == "L1" for t in tools.for_task("answer"))


def test_chat_history_is_only_the_current_conversation(world):
    from datetime import datetime, timedelta, timezone
    from max.agent.intake import history_of
    k = world["k"]
    p = place(k, next(x["name"] for x in kn.places(k.conn) if x["graph_id"] == "19:max-prince@unq.gbl.spaces"))
    now = datetime.now(timezone.utc)
    msgs = [("old", now - timedelta(hours=3)), ("recent 1", now - timedelta(minutes=20)), ("recent 2", now - timedelta(minutes=5))]
    from max.store import put_raw
    for n, (text, at) in enumerate(msgs):
        put_raw(k.conn, "message", f"{p['key']}#h{n}", {"id": f"h{n}", "createdDateTime": at.isoformat().replace("+00:00", "Z"),
                                                       "from": {"user": {"displayName": "Prince"}},
                                                       "body": {"content": text}})
    inc = personal(k, "prince", "and now?")
    got = history_of(k.conn, inc, p["key"], 20, k.tz, gap_min=45)
    assert [g.split(": ", 1)[1] for g in got] == ["recent 1", "recent 2"]


def test_a_run_that_takes_too_long_stops_with_a_message(world, tmp_path, meter, monkeypatch):
    monkeypatch.setattr(service, "GRACE_S", 0.2)

    class SlowBrain(Brain):
        async def chat(self, *a, **kw):
            await asyncio.sleep(10)
    answers = Answers(world["k"], LLM(SlowBrain([]), meter, ["main"], timeout_s=30, deadline_s=60),
                      limits_with(tmp_path, answer_seconds=5))
    out = Out()

    async def go():
        rid = await answers.take(personal(world["k"], "prince", "slow?"), out)
        return await answers.finished(rid)
    run = world["loop"].run_until_complete(go())
    assert run["error"] == "time limit" and text_of(out.posted[-1]) == service.SLOW_TEXT


def test_list_people_reads_the_company_directory(world, tmp_path, meter):
    r = answer(world, tmp_path, meter, [tool_call("list_people", department="Finance"), say("Lena.\nSTATUS: answered")],
               personal(world["k"], "prince", "Who is in Finance?"))
    out = last_tool(r["brain"].turns[-1])
    assert "Lena Fischer · controller · Finance" in out and "Prince" not in out
