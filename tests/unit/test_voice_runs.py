"""Step 12b: voice runs (a question asked out loud in a Teams call). The same agent as the chat, offline and free (a
scripted model over the real simulated world): the full answer goes to the meeting chat first, then one short spoken
line comes back. Answer only (no cards, jobs or actions), the meeting skill and the call transcript only in voice
runs, the SPOKEN line never stored anywhere, the late-joiner rule for people in the call, and the restart note."""

from __future__ import annotations

import json
import re
import uuid

from limits import LimitsStore
from max.agent import checks, service
from max.agent.intake import Incoming, VoiceRun
from max.agent.service import Answers, instructions
from max.llm import LLM
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import runs as rs
from tests.unit.test_agent import ID, Brain, Out, say, seed_memory, tool_call, world  # noqa: F401 (world: fixture)
from tests.unit.test_agent import an_item, sync_chat

FALLBACK = "The answer is in the chat."


def limits(tmp_path, **agent):
    agent = {"rerank": False, "fact_check": False, "working_card_after_s": 300, **agent}
    lines = ["[agent]"] + [f"{k} = {str(v).lower() if isinstance(v, bool) else v}" for k, v in agent.items()]
    lines += ["[knowledge]", "chat_gap_min = 100000000"]          # the whole chat counts as one conversation
    (tmp_path / "limits.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return LimitsStore(user_file=tmp_path / "limits.toml")


def question(world, text="Max, when is the launch?", who="praga"):
    p = sync_chat(world)
    return Incoming(id=f"call:c1:4:{uuid.uuid4().hex[:6]}", text=text, conversation_id=p["graph_id"],
                    conversation_type="groupChat", asker_id=ID(who), asker_name=who.capitalize())


def members(world):
    return frozenset(sync_chat(world)["members"])


def voice_answer(world, tmp_path, meter, steps, inc=None, transcript=None, people=None, setup=None, **agent):
    brain = Brain(steps)
    answers = Answers(world["k"], LLM(brain, meter, ["main"]), limits(tmp_path, **agent))
    if setup:
        setup(answers)
    out = Out()
    inc = inc or question(world)
    vr = VoiceRun(transcript=transcript if transcript is not None else ["Prince: shall we ask Max?"],
                  call_people=people if people is not None else members(world))
    seen = {}

    async def go():
        line = await answers.answer_by_voice(inc, out, vr)
        seen["posted_when_returned"] = len(out.posted)
        await answers.wait()
        return line
    line = world["loop"].run_until_complete(go())
    run = rs.get(world["k"].conn, rs_id(world, inc))
    return {"line": line, "out": out, "brain": brain, "answers": answers, "run": run, "seen": seen,
            "trail": rs.trail(world["k"].conn, run["id"]) if run else []}


def rs_id(world, inc):
    r = world["k"].conn.execute("SELECT id FROM runs WHERE message_id = ?", (inc.id,)).fetchone()
    return r["id"] if r else None


def texts(out):
    """The chat texts without the "asked in the call" first line (checked on its own below)."""
    return [re.sub(r"^🎤 _.*? asked in the call: .*?_\n\n", "", a.text or "", flags=re.S) for a in out.posted]


# ---------------------------------------------------------------- the answer and the spoken line

def test_voice_run_posts_chat_answer_then_returns_spoken_line(world, tmp_path, meter):
    r = voice_answer(world, tmp_path, meter, [
        say("The launch is planned for Monday, after the final check.\n"
            "SPOKEN: The launch is planned for Monday. The details are in the chat.\nSTATUS: answered")])
    assert r["line"] == "The launch is planned for Monday. The details are in the chat."
    assert texts(r["out"]) == ["The launch is planned for Monday, after the final check."]
    first = r["out"].posted[0].text
    assert first.startswith("🎤 _") and " asked in the call: " in first          # people who didn't hear it can follow
    assert r["seen"]["posted_when_returned"] == 1                    # the chat answer was posted first
    run = r["run"]
    assert run["state"] == "done" and run["voice"] == 1 and run["answer_id"] == "m1"
    assert run["task_type"] == "answer"                              # marked by its own field, not the task type


def test_spoken_line_never_posted_to_chat(world, tmp_path, meter):
    from max.memory.threads import ThreadMemory

    secret = "Zebracorn whispers softly"

    def with_memory(answers):
        answers.memory = ThreadMemory(world["k"], None, answers.limits)

    r = voice_answer(world, tmp_path, meter, [say(f"Here is the plan.\nSPOKEN: {secret}.\nSTATUS: answered")],
                     setup=with_memory)
    assert r["line"] == f"{secret}."
    assert not any(secret in t for t in texts(r["out"]))
    conn = world["k"].conn
    assert secret not in json.dumps(r["run"], default=str)                          # the run row
    assert not any(secret in json.dumps(a, default=str) for a in r["trail"])         # the audit rows
    for table in ("runs", "audit", "threads", "cards"):                              # thread memory, cards
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone():
            rows = conn.execute(f"SELECT * FROM {table}").fetchall()
            assert not any(secret in json.dumps(dict(x), default=str) for x in rows), table


def test_spoken_number_not_in_checked_answer_falls_back_to_answer_is_in_the_chat(world, tmp_path, meter):
    inc = question(world, "Max, is the GPU budget 40,000 dollars?")
    r = voice_answer(world, tmp_path, meter, [
        say("Yes, the GPU budget is 40,000 dollars.\nSPOKEN: Yes, it is 45,000 dollars.\nSTATUS: answered")], inc=inc)
    assert texts(r["out"]) == ["Yes, the GPU budget is 40,000 dollars."] and r["line"] == FALLBACK
    assert checks.spoken_line("Yes, it is 40,000 dollars.", "Yes, the GPU budget is 40,000 dollars.", 35) == \
        "Yes, it is 40,000 dollars."
    assert checks.spoken_line("It is due on the 9th.", "Due Wed 9 Dec [1].", 35) == "It is due on the 9th."
    assert checks.spoken_line("Source 1 says so.", "It moved [1].", 35) == FALLBACK     # a citation is not a number
    doubtful = "It is 40,000. " + checks.NOT_SURE
    assert checks.spoken_line("It is 40,000.", doubtful, 35) == FALLBACK     # in doubt: never said out loud


def test_spoken_line_too_long_is_cut_or_falls_back():
    words = " ".join(["word"] * 12)
    three = f"First part {words}. Second part {words}. Third part {words}."      # 14 + 14 + 14 words
    assert checks.spoken_line(three, "x", 35) == f"First part {words}. Second part {words}."
    assert checks.spoken_line(" ".join(["long"] * 50) + ".", "x", 35) == FALLBACK
    assert checks.spoken_line("Short and **plain** [S2].", "x", 35) == "Short and plain."


def test_missing_spoken_line_falls_back(world, tmp_path, meter):
    r = voice_answer(world, tmp_path, meter, [say("The launch is on Monday.\nSTATUS: answered")])
    assert texts(r["out"]) == ["The launch is on Monday."] and r["line"] == FALLBACK
    assert checks.split_spoken("A\n**SPOKEN:** said\nB\nSTATUS: answered") == ("A\nB\nSTATUS: answered", "said")
    assert checks.split_spoken("No line here") == ("No line here", None)


def test_failed_voice_run_returns_none_and_posts_its_own_note(world, tmp_path, meter):
    from max.llm import BackendError

    r = voice_answer(world, tmp_path, meter, [BackendError("server", 500)] * 6)
    assert r["line"] is None and len(r["out"].posted) == 1 and r["run"]["state"] == "failed"


# ---------------------------------------------------------------- answer only

def test_voice_run_is_answer_only_no_cards_jobs_or_actions(world, tmp_path, meter):
    r = voice_answer(world, tmp_path, meter, [
        tool_call("schedule_job", what="call Brightcore", when="tomorrow 9:00"),
        say("I can't set reminders from a call; ask me in the chat.\nSPOKEN: Please ask me in the chat.\n"
            "STATUS: answered")],
        inc=question(world, "Max, remind me to call Brightcore tomorrow"), working_card_after_s=0)
    offered = set(r["brain"].offered[0])
    assert offered and offered <= service.VOICE_TOOLS
    for action in ("post_message", "schedule_job", "cancel_job", "record_decision", "offer_decision", "propose_tasks",
                   "update_task", "show_plan", "send_email", "propose_meeting", "move_meeting", "cancel_meeting",
                   "forget", "correct_fact", "update_checklist", "ask_for_more_steps", "show_memory", "task_reminders"):
        assert action not in offered, action
    assert not any(a["node"] == "tool" and a["tool"] == "schedule_job" for a in r["trail"])   # never ran
    assert cs.for_run(world["k"].conn, r["run"]["id"]) == []         # no Working card, no "Log it?", no approval
    assert world["k"].conn.execute("SELECT COUNT(*) FROM jobs WHERE run_id = ?", (r["run"]["id"],)).fetchone()[0] == 0 \
        if world["k"].conn.execute("SELECT 1 FROM pragma_table_info('jobs') WHERE name = 'run_id'").fetchone() else True
    assert len(r["out"].posted) == 1 and r["line"] == "Please ask me in the chat."


def test_voice_run_opens_no_followup_window(world, tmp_path, meter):
    told = []
    r = voice_answer(world, tmp_path, meter, [say("Monday.\nSPOKEN: Monday.\nSTATUS: answered")],
                     setup=lambda a: setattr(a, "on_answer", lambda inc, text: told.append(text)))
    assert r["line"] == "Monday." and told == []


def test_voice_run_never_says_queued(world, tmp_path, meter):
    """A second voice question in the same chat waits quietly (no "I'll answer after the current one")."""
    brain = Brain([say("One.\nSPOKEN: One.\nSTATUS: answered"), say("Two.\nSPOKEN: Two.\nSTATUS: answered")])
    answers = Answers(world["k"], LLM(brain, meter, ["main"]), limits(tmp_path))
    out = Out()
    vr = VoiceRun(transcript=[], call_people=members(world))

    async def go():
        import asyncio
        return await asyncio.gather(answers.answer_by_voice(question(world, "Max, one?"), out, vr),
                                    answers.answer_by_voice(question(world, "Max, two?"), out, vr))
    lines = world["loop"].run_until_complete(go())
    assert lines == ["One.", "Two."] and texts(out) == ["One.", "Two."]
    assert service.QUEUED_TEXT not in texts(out)


# ---------------------------------------------------------------- the prompt

def test_meeting_skill_only_in_voice_runs(world, tmp_path, meter):
    assert "SPOKEN:" in instructions(meeting=True) and "SPOKEN:" not in instructions()
    assert instructions() == instructions(False, True, meeting=False)
    r = voice_answer(world, tmp_path, meter, [say("Monday.\nSPOKEN: Monday.\nSTATUS: answered")])
    assert "SPOKEN:" in r["brain"].systems[0]


def test_transcript_in_its_own_prompt_block_and_not_saved(world, tmp_path, meter):
    p = sync_chat(world)
    seed_memory(world, p["key"], p["key"], [an_item(world, "decisions", "Launch moves to Mon 18 Jan", "d1")])
    from max.memory.threads import ThreadMemory
    said = ["Prince: I think Brightcore ships late", "Rachitaa: Quillfeather said so too"]
    r = voice_answer(world, tmp_path, meter, [say("Monday.\nSPOKEN: Monday.\nSTATUS: answered")], transcript=said,
                     setup=lambda a: setattr(a, "memory", ThreadMemory(world["k"], None, a.limits)))
    prompt = r["brain"].turns[0][0].text
    block = prompt.index("What was just said in the call")
    assert prompt.index(said[0]) > block and prompt.index(said[1]) > prompt.index(said[0])
    assert prompt.index("Launch moves to Mon 18 Jan") < block < prompt.index("The new message from")
    if "The conversation so far" in prompt:
        assert prompt.index("The conversation so far") < block       # after the chat history, which stays
    incoming = rs.incoming(world["k"].conn, r["run"]["id"])
    assert "transcript" not in incoming and "Quillfeather" not in json.dumps(incoming)
    assert "Quillfeather" not in json.dumps(r["run"], default=str)
    assert not any("Quillfeather" in json.dumps(a, default=str) for a in r["trail"])


def test_call_person_not_in_chat_means_no_chat_history_used(world, tmp_path, meter):
    """Someone in the call who isn't a member of the meeting chat: no chat history, no thread summary, no people
    facts (Step 11's late-joiner rule). The audience includes them, so tools only show what they may see too."""
    from max.memory.threads import ThreadMemory

    p = sync_chat(world)
    seed_memory(world, p["key"], p["key"], [an_item(world, "decisions", "Launch moves to Mon 18 Jan", "d1")])

    class Facts:
        calls = 0

        async def people_card(self, *a, **kw):
            Facts.calls += 1
            return "[S9] Praga handles the GPU suppliers"

    def setup(a):
        a.memory, a.facts = ThreadMemory(world["k"], None, a.limits), Facts()

    inside = voice_answer(world, tmp_path, meter, [say("ok\nSPOKEN: ok.\nSTATUS: answered")], setup=setup)
    prompt = inside["brain"].turns[0][0].text
    assert "Launch moves to Mon 18 Jan" in prompt and "Praga handles the GPU suppliers" in prompt
    assert "The conversation so far" in prompt                        # control: members only -> all used

    Facts.calls = 0
    outside = voice_answer(world, tmp_path, meter, [say("ok\nSPOKEN: ok.\nSTATUS: answered")], setup=setup,
                           people=members(world) | {"guest:1"})
    prompt = outside["brain"].turns[0][0].text
    assert "Launch moves to Mon 18 Jan" not in prompt and "What you remember" not in prompt
    assert "Praga handles the GPU suppliers" not in prompt and Facts.calls == 0
    assert "The conversation so far" not in prompt
    assert "guest:1" in outside["run"]["audience"]
    assert set(members(world)) <= set(outside["run"]["audience"])


def test_call_people_outside_an_unknown_audience_share_nothing(world, tmp_path, meter):
    """Teams can't say who is in the chat (empty audience = nothing may be shared): call people never widen it."""
    async def no_members(place_key):
        raise RuntimeError("Teams is down")

    def setup(a):
        a.knowledge = type("K", (), {"__getattr__": lambda s, n: getattr(world["k"], n),
                                     "live_members": staticmethod(no_members)})()

    r = voice_answer(world, tmp_path, meter, [say("ok\nSPOKEN: ok.\nSTATUS: answered")], setup=setup)
    assert r["run"]["audience"] == []


# ---------------------------------------------------------------- after a restart

def test_voice_run_after_restart_gets_short_chat_note(world, tmp_path, meter):
    conn = world["k"].conn
    rid = rs.new_run(conn, conversation=sync_chat(world)["graph_id"], asker=ID("praga"), asker_name="Praga",
                     message_id=f"call:c1:4:{uuid.uuid4().hex[:6]}", question="Max, when?", task_type="answer",
                     voice=True)["id"]
    rs.start(conn, rid)
    answers = Answers(world["k"], None, limits(tmp_path))
    out = Out()
    world["loop"].run_until_complete(answers.recover(lambda run: out))
    assert rs.get(conn, rid)["state"] == "failed"
    assert texts(out)[-1] == service.VOICE_RESTARTED_TEXT and service.RESTARTED_TEXT not in texts(out)
    assert "call" in service.VOICE_RESTARTED_TEXT


# ---------------------------------------------------------------- review fixes (12b)

def test_asker_outside_the_chat_gets_no_history_summary_or_facts(world, tmp_path, meter):
    """The one asking is in the call but not in the meeting chat: no chat history, no summary, no people facts."""
    from max.memory.threads import ThreadMemory

    p = sync_chat(world)
    seed_memory(world, p["key"], p["key"], [an_item(world, "decisions", "Launch moves to Mon 18 Jan", "d1")])
    everyone = {m for place in kn.places(world["k"].conn) for m in place["members"]}
    outsider = sorted(everyone - set(members(world)))[0]

    class Facts:
        calls = 0

        async def people_card(self, *a, **kw):
            Facts.calls += 1
            return "[S9] Praga handles the GPU suppliers"

    def setup(a):
        a.memory, a.facts = ThreadMemory(world["k"], None, a.limits), Facts()

    inc = question(world)
    inc.asker_id, inc.asker_name = outsider, "Visitor"
    r = voice_answer(world, tmp_path, meter, [say("ok\nSPOKEN: ok.\nSTATUS: answered")], inc=inc, setup=setup,
                     people=members(world) | {outsider})
    prompt = r["brain"].turns[0][0].text
    assert "Launch moves to Mon 18 Jan" not in prompt and "What you remember" not in prompt
    assert "The conversation so far" not in prompt and Facts.calls == 0
    assert outsider in r["run"]["audience"]


def test_rewritten_answer_is_never_spoken(world, tmp_path, meter):
    """The checks rewrote the answer (here: a made-up source marker -> the fixer changed the day): the spoken line
    may still say what was removed, so Max says only the fallback."""
    def helper(prompt):
        return "The launch is on Tuesday.\nSTATUS: answered" if "Rewrite the answer" in prompt else '{"ok": true}'

    brain = Brain([say("The launch is on Monday [S7].\nSPOKEN: The launch is on Monday.\nSTATUS: answered")], helper)
    answers = Answers(world["k"], LLM(brain, meter, ["main"]), limits(tmp_path))
    out = Out()
    line = world["loop"].run_until_complete(
        answers.answer_by_voice(question(world), out, VoiceRun(transcript=[], call_people=members(world))))
    assert texts(out) == ["The launch is on Tuesday."] and line == FALLBACK


def test_inline_spoken_is_split_and_never_posted(world, tmp_path, meter):
    assert checks.split_spoken("The launch is Monday. SPOKEN: Monday it is.\nSTATUS: answered") == \
        ("The launch is Monday.\nSTATUS: answered", "Monday it is.")
    assert checks.split_spoken("These words were spoken: twice.") == ("These words were spoken: twice.", None)
    r = voice_answer(world, tmp_path, meter, [say("The launch is Monday. **SPOKEN:** Monday it is.\n"
                                                  "STATUS: answered")])
    assert texts(r["out"]) == ["The launch is Monday."] and r["line"] == "Monday it is."
    assert "SPOKEN" not in r["out"].posted[0].text and "Monday it is" not in r["out"].posted[0].text
