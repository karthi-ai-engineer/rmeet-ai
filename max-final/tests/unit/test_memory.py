"""Thread memory and working-memory compaction (Step 7a), offline: the code rules around the AI's proposals."""

import asyncio
import json
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from limits import LimitsStore
from max.agent import compact
from max.llm import ToolCall, Turn
from max.memory.threads import ThreadMemory, merge
from max.store import connect, put_raw
from max.store import knowledge as kn
from max.store import memory as mem

PLACE = "chat:19:sync@thread.v2"


def limits(tmp_path, **memory):
    m = {"summary_every_messages": 2, "summary_rebuild_every": 20, "summary_max_tokens": 1000, **memory}
    (tmp_path / "limits.toml").write_text("[memory]\n" + "\n".join(f"{k} = {v}" for k, v in m.items()) + "\n",
                                          encoding="utf-8")
    return LimitsStore(user_file=tmp_path / "limits.toml")


class Model:
    """The AI's proposals, scripted: a list of edit lists (one per call). Remembers the prompts."""

    def __init__(self, *calls):
        self.calls, self.prompts = list(calls), []

    async def ask(self, prompt, **kw):
        self.prompts.append(prompt)
        edits = self.calls.pop(0) if self.calls else []
        return SimpleNamespace(text=json.dumps({"edits": edits}))


def say(conn, mid, text, who="Praga", user_id="u-praga", minute=0, deleted=False, bot=False):
    sender = {"application": {"id": "bot", "displayName": "Max"}} if bot else {"user": {"id": user_id, "displayName": who}}
    put_raw(conn, "message", f"{PLACE}#{mid}", {"id": mid, "createdDateTime": f"2026-11-20T01:{minute:02d}:00Z",
                                                "from": sender, "body": {"content": text}}, deleted=deleted)


@pytest.fixture
def world(tmp_path):
    conn = connect(tmp_path / "max.db")
    kn.upsert_place(conn, key=PLACE, kind="chat", graph_id="19:sync@thread.v2", name="New model sync",
                    members=["u-praga", "u-prince"])
    k = SimpleNamespace(conn=conn, tz=ZoneInfo("Asia/Tokyo"))
    return k


def make(world, tmp_path, model, **lim):
    tm = ThreadMemory(world, model, limits(tmp_path, **lim))
    key = tm.activate(PLACE, None)
    return tm, key


def run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------- the code rules for the AI's edits

def test_merge_keeps_only_valid_edits():
    items = merge([], [
        {"op": "add", "section": "decisions", "text": "Launch moves to Mon 18 Jan", "sources": ["m1"]},
        {"op": "add", "section": "gossip", "text": "x", "sources": ["m1"]},            # unknown section
        {"op": "add", "section": "key_facts", "text": "made up", "sources": ["m99"]},   # not a message of the batch
        {"op": "add", "section": "key_facts", "text": "no source", "sources": []},
        {"op": "update", "id": "d77", "text": "x", "sources": ["m1"]},                 # unknown item
    ], batch_ids={"1", "2"}, removed=set(), when={"1": "2026-11-19T01:00:00Z"})
    assert [(i["id"], i["section"], i["text"], i["sources"], i["at"]) for i in items] == \
        [("d1", "decisions", "Launch moves to Mon 18 Jan", ["1"], "19 Nov")]


def test_an_action_item_done_in_the_same_batch_is_added_closed():
    """Memory test 1 Dec 2026 (S03): "Action for Praga: send the invoice" and "Done: it is with Lena" in one batch; the
    new item has no id yet to close, so it is added already done. Only questions and action items can be."""
    items = merge([], [{"op": "add", "section": "action_items", "text": "Praga sends Lena the sample invoice",
                        "sources": ["1", "2"], "closed": True},
                       {"op": "add", "section": "decisions", "text": "Black only first", "sources": ["2"], "closed": True},
                       {"op": "add", "section": "action_items", "text": "Praga sends the price list", "sources": ["2"],
                        "closed": "yes"}],
                  batch_ids={"1", "2"}, removed=set(), when={})
    assert [(i["section"], i["state"]) for i in items] ==         [("action_items", "closed"), ("decisions", "open"), ("action_items", "open")]


def test_topic_is_one_line_and_close_and_update_work():
    items = merge([], [{"op": "add", "section": "topic", "text": "GPU supplier", "sources": ["1"]},
                       {"op": "add", "section": "open_questions", "text": "Brightcore date?", "sources": ["1"]}],
                  batch_ids={"1"}, removed=set(), when={})
    items = merge(items, [{"op": "add", "section": "topic", "text": "GPU supplier choice", "sources": ["2"]},
                          {"op": "close", "id": "q2", "sources": ["2"]},
                          {"op": "update", "id": "t1", "text": "ignored? no: t1 is the old topic", "sources": ["2"]}],
                  batch_ids={"2"}, removed=set(), when={})
    open_topics = [i["text"] for i in items if i["section"] == "topic" and i["state"] == "open"]
    assert open_topics == ["GPU supplier choice"]
    assert next(i for i in items if i["id"] == "q2")["state"] == "closed"


def test_removed_messages_are_never_used_again():
    items = merge([], [{"op": "add", "section": "key_facts", "text": "wrong", "sources": ["5"]}],
                  batch_ids={"5"}, removed={"5"}, when={})
    assert items == []


# ---------------------------------------------------------------- updating a thread

def test_people_messages_are_summarised_with_their_sources(world, tmp_path):
    say(world.conn, "1", "Brightcore is 6% cheaper but ships 2 weeks later")
    say(world.conn, "2", "Here is what I found [1]", bot=True, minute=1)                # Max's own: never used
    say(world.conn, "3", "That breaks the launch date", who="Prince", user_id="u-prince", minute=2)
    model = Model([{"op": "add", "section": "key_facts", "text": "Brightcore: 6% cheaper, 2 weeks later",
                    "sources": ["m1"]},
                   {"op": "add", "section": "open_questions", "text": "Does Brightcore break the launch?",
                    "sources": ["m3"]}])
    tm, key = make(world, tmp_path, model)
    got = run(tm.update(key))
    assert got["updated"] and "[m2]" not in model.prompts[0] and "[m1] Praga" in model.prompts[0]
    text = tm.render(key)
    assert "Key facts:\n- Brightcore: 6% cheaper, 2 weeks later (20 Nov)" in text and "Open questions:" in text
    assert run(tm.update(key)) == {"new": 0, "updated": False}                         # nothing new: no AI call
    assert len(model.prompts) == 1


def test_not_enough_new_messages_waits(world, tmp_path):
    say(world.conn, "1", "one")
    tm, key = make(world, tmp_path, Model(), summary_every_messages=5)
    assert run(tm.update(key)) == {"new": 1, "updated": False}


def test_a_deleted_message_takes_its_lines_with_it(world, tmp_path):
    say(world.conn, "1", "We decided: ship on Thursday")
    say(world.conn, "2", "and the box is blue", minute=1)
    tm, key = make(world, tmp_path, Model([{"op": "add", "section": "decisions", "text": "Ship on Thursday",
                                            "sources": ["m1"]}]))
    run(tm.update(key))
    assert "Ship on Thursday" in tm.render(key)
    say(world.conn, "1", "We decided: ship on Thursday", deleted=True)                 # deleted in Teams
    assert tm.render(key) == ""


def test_a_removed_item_never_comes_back(world, tmp_path):
    say(world.conn, "1", "Budget is 5M")
    say(world.conn, "2", "ok", minute=1)
    again = {"op": "add", "section": "key_facts", "text": "Budget is 5M", "sources": ["m1"]}
    tm, key = make(world, tmp_path, Model([again], [again]))
    run(tm.update(key))
    item = mem.thread(world.conn, key)["items"][0]
    mem.remove_item(world.conn, key, item["id"])
    say(world.conn, "3", "yes", minute=2)
    say(world.conn, "4", "fine", minute=3)
    run(tm.update(key, force=True))
    assert "Budget" not in tm.render(key)


def test_the_size_cap_archives_the_oldest_key_facts(world, tmp_path):
    for n in range(1, 9):
        say(world.conn, str(n), f"fact number {n}", minute=n)
    edits = [{"op": "add", "section": "key_facts", "text": f"Fact {n}: " + "x" * 120, "sources": [f"m{n}"]}
             for n in range(1, 9)] + [{"op": "add", "section": "decisions", "text": "Keep me", "sources": ["m8"]}]
    tm, key = make(world, tmp_path, Model(edits), summary_max_tokens=150)
    run(tm.update(key))
    text = tm.render(key)
    assert "Keep me" in text and "Fact 8" in text and "Fact 1:" not in text


def test_rebuild_counts_what_it_dropped(world, tmp_path):
    for n in range(1, 4):
        say(world.conn, str(n), f"message {n}", minute=n)
    tm, key = make(world, tmp_path, Model(
        [{"op": "add", "section": "decisions", "text": "A", "sources": ["m1"]},
         {"op": "add", "section": "decisions", "text": "B", "sources": ["m2"]}],
        [{"op": "add", "section": "decisions", "text": "A again", "sources": ["m1"]}]), summary_rebuild_every=2)
    run(tm.update(key))
    say(world.conn, "4", "more", minute=4)
    say(world.conn, "5", "more", minute=5)
    got = run(tm.update(key))
    assert got["rebuilt"] and got["drift"] == 1 and mem.thread(world.conn, key)["drift"] == 1
    assert "A again" in tm.render(key) and "\n- B" not in tm.render(key)


# ---------------------------------------------------------------- compaction inside a run

def big_run(n_tools=6, size=40000):
    turns = [Turn("user", "the question")]
    for i in range(n_tools):
        turns.append(Turn("assistant", "", [ToolCall(f"c{i}", "search_knowledge", {"query": str(i)})]))
        turns.append(Turn("tool", f"[S{i + 1}] result {i} " + "x" * size, tool_call_id=f"c{i}", name="search_knowledge"))
    return turns


def test_small_runs_are_left_alone():
    turns = big_run(2, 100)
    assert run(compact.compact(turns, clear_at=40000, summarize_at=120000, continue_at=200000)) == turns


def test_near_the_limit_the_model_is_warned():
    turns = big_run(1, 37 * 4 * 1000)             # ~37k tokens
    out = run(compact.compact(turns, clear_at=40000, summarize_at=120000, continue_at=200000))
    assert out[-1].text == compact.WARNING


def test_old_tool_results_become_stubs_and_the_last_3_stay():
    turns = big_run(6, 30000)                     # ~45k tokens
    out = run(compact.compact(turns, clear_at=40000, summarize_at=120000, continue_at=200000))
    tools = [t for t in out if t.role == "tool"]
    assert all(t.text.startswith("[search_knowledge result shortened") for t in tools[:-3])
    assert all(t.text.startswith("[S") for t in tools[-3:])
    assert compact.tokens(out) < 40000 and len(out) == len(turns)


def test_far_too_long_asks_to_continue():
    turns = big_run(3, 300000)                    # the last 3 alone are too much
    with pytest.raises(compact.TooLong):
        run(compact.compact(turns, clear_at=40000, summarize_at=120000, continue_at=200000))


def test_very_long_older_steps_are_summarised():
    class Summary:
        async def ask(self, prompt, **kw):
            return SimpleNamespace(text="Searched 0-5; found the launch date [S2].")
    turns = big_run(8, 200000)                    # the last 3 alone are ~150k: stubs can't get below 120k
    out = run(compact.compact(turns, clear_at=40000, summarize_at=120000, continue_at=900000, llm=Summary()))
    assert out[0].text == "the question" and "Summary of your earlier steps" in out[1].text
    assert sum(1 for t in out if t.role == "tool") == 3
