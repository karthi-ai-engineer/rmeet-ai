"""Step 14 Track C: a call summary's next steps become tasks in the meeting's quiet plan (one private card per owner,
never OK'd by silence, not chased until the owner says OK); "Forget a part" removes one call line everywhere it was
copied; the summaries' rows go with the transcripts (age, a forgotten meeting chat). Offline and free; no AI."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from max.clock import iso
from max.memory import forget as fg
from max.store import calls as cstore
from max.store import cards as cs
from max.store import plans as ps
from max.store import summaries
from max.teams import plan_cards as pj
from tests.unit.test_agent import ID, json_text, place
from tests.unit.test_agent import world  # noqa: F401 (the fixture)
from tests.unit.test_calls_fakes import CallLimits, meeting_db
from tests.unit.test_calls_pause import CHAT
from tests.unit.test_calls_store import a_call
from tests.unit.test_chases import To, card_click, sent_to, setup, sweep_at
from tests.unit.test_jobs import tokyo

SYNC = "New model sync"                     # a group chat of the simulated world: the meeting chat here


def call_in(k, cid="c-sum"):
    """A stored call in the meeting chat with three lines."""
    p = place(k, SYNC)
    k.conn.execute("DELETE FROM call_lines WHERE call_id = ?", (cid,))
    k.conn.execute("DELETE FROM calls WHERE id = ?", (cid,))
    a_call(k.conn, cid, chat=p["graph_id"], ended_utc="2026-12-07T01:30:00Z",
           lines=[("aad-prince", "Prince", "Let's start."), ("aad-praga", "Praga", "I will send the price list."),
                  ("aad-rachitaa", "Rachitaa", "I can write the launch post.")])
    assert p["key"] == f"chat:{p['graph_id']}"
    return p


def steps(cid="c-sum", due="2026-12-03"):
    return [{"text": "Send the price list", "owner": ID("praga"), "owner_name": "Praga", "due": due,
             "cites": [(cid, 2)], "utc": "2026-12-07T01:00:00Z"},
            {"text": "Check the specs", "owner": ID("praga"), "owner_name": "Praga", "due": None,
             "cites": [[cid, 2]], "utc": "2026-12-07T01:00:00Z"},                 # as it comes back from JSON
            {"text": "Write the launch post", "owner": ID("rachitaa"), "owner_name": "Rachitaa", "due": None,
             "cites": [(cid, 3)], "utc": "2026-12-07T01:00:00Z"},
            {"text": "Book a room", "owner": "", "owner_name": "", "due": None, "cites": [(cid, 1)],
             "utc": "2026-12-07T01:00:00Z"}]                                     # "not clear": no task


def from_call(world, answers, p, organizer="prince", step_list=None):
    return world["loop"].run_until_complete(answers.tasks_from_call(
        chat_id=p["graph_id"], subject="Launch sync", day="2026-12-07", organizer=ID(organizer) if organizer else "",
        organizer_name=organizer.capitalize(), service_url="https://smba.example/", summary_id="sum-1",
        steps=step_list if step_list is not None else steps()))


def my_card(k, pid, who):
    return next(c for c in cs.open_of_kind(k.conn, "my_tasks") if c["data"]["plan_id"] == pid
                and c["data"]["owner"] == ID(who))


def test_tasks_from_call_one_card_per_owner_not_clear_skipped(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    p = call_in(k)
    pid, sent = from_call(world, answers, p)
    plan = ps.plan(k.conn, pid)
    assert plan["title"] == "Launch sync · 2026-12-07" and plan["place_key"] == p["key"]
    assert plan["owner"] == ID("prince") and plan["conversation"] == p["graph_id"] and not plan["card_id"]
    assert plan["service_url"] == "https://smba.example/"
    tasks = {t["title"]: t for t in ps.tasks_of(k.conn, pid)}
    assert set(tasks) == {"Send the price list", "Check the specs", "Write the launch post"}   # "not clear" skipped
    price = tasks["Send the price list"]
    assert price["source_message"] == "call:c-sum:2" and price["source_quote"] == "I will send the price list."
    assert price["due"] == "2026-12-03" and not price["confirmed"] and price["confirm_by"] is None
    assert sent == 2 and sorted(private.where) == sorted([f"a:{ID('praga')}", f"a:{ID('rachitaa')}"])
    assert len(my_card(k, pid, "praga")["data"]["tasks"]) == 2                         # one card, both tasks
    assert not [c for c in cs.of_kind(k.conn, "plan") if c["data"]["plan_id"] == pid]  # no plan card
    again = from_call(world, answers, p)                                               # the same steps again
    assert again == (pid, 0) and len(ps.tasks_of(k.conn, pid)) == 3


def test_call_tasks_never_confirmed_by_silence_and_not_chased(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    pid, _ = from_call(world, answers, call_in(k))
    later = datetime(2030, 1, 1, tzinfo=timezone.utc)
    assert world["loop"].run_until_complete(answers.confirm_due(later)) == 0           # silence is not OK
    assert not any(t["confirmed"] for t in ps.tasks_of(k.conn, pid))
    before = len(sent_to(private, "praga"))
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))                                        # due Thu 3 Dec: day before
    assert len(sent_to(private, "praga")) == before                                    # not chased yet
    card = my_card(k, pid, "praga")
    card_click(world, answers, card["id"], "ok", "praga", To(card["conversation"], private))   # she takes them
    assert all(t["confirmed"] for t in ps.tasks_of(k.conn, pid) if t["owner"] == ID("praga"))
    sweep_at(world, eng, tokyo(2026, 12, 2, 15))
    assert "You're getting this because" in sent_to(private, "praga")[-1]              # now chased like any task


def test_call_task_card_says_no_silence_ok(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    pid, _ = from_call(world, answers, call_in(k))
    view = json_text(answers.view(my_card(k, pid, "praga")))
    assert "Please confirm or change the date." in view and "counts as OK" not in view
    assert "Prince's plan" in view
    t = {**ps.tasks_of(k.conn, pid)[0], "confirm_by": "2026-12-08T00:00:00+00:00"}      # a task from a chat plan
    normal = json_text(pj.my_tasks("c1", title="Plan", place="here", tasks=[t], today=tokyo(2026, 12, 2, 9).date(),
                                   personal=True, plan_owner_name="Prince"))
    assert "No answer by the next working day counts as OK." in normal


def test_not_mine_tells_organizer(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    p = call_in(k)
    pid, _ = from_call(world, answers, p)
    card = my_card(k, pid, "rachitaa")
    t = ps.task(k.conn, card["data"]["tasks"][0])
    here = To(card["conversation"], private)
    card_click(world, answers, card["id"], "not_mine", "rachitaa", here, {"task": t["id"], "rev": t["rev"]})
    assert ps.task(k.conn, t["id"])["owner"] == ""
    told = [(c, a.text) for c, a in private.log if a.text and "isn't theirs" in a.text]
    assert told == [(f"a:{ID('prince')}", told[0][1])] and "Write the launch post" in told[0][1]
    # no organizer known (a call closed at start-up): "Not mine" still works and tells nobody
    k.conn.execute("DELETE FROM tasks")
    k.conn.execute("DELETE FROM plans")
    pid, _ = from_call(world, answers, p, organizer="")
    assert ps.plan(k.conn, pid)["owner"] == ""
    card = my_card(k, pid, "rachitaa")
    t = ps.task(k.conn, card["data"]["tasks"][0])
    n = len(private.log)
    card_click(world, answers, card["id"], "not_mine", "rachitaa", To(card["conversation"], private),
               {"task": t["id"], "rev": t["rev"]})
    assert ps.task(k.conn, t["id"])["owner"] == "" and not [c for c, a in private.log[n:] if a.text]
    assert "The meeting's plan" in json_text(answers.view(cs.get(k.conn, card["id"])))


def test_forget_call_line_everywhere_keeps_decision():
    conn = meeting_db()
    a_call(conn, "c1", ended_utc="2026-12-07T01:30:00Z",
           lines=[("aad-prince", "Prince", "Hello all."), ("aad-praga", "Praga", "We keep the price at 999.")])
    did = ps.add_decision(conn, place_key=f"chat:{CHAT}", thread_root=None, topic="Launch sync",
                          what="Price stays 999", quote="We keep the price at 999.", message_id="call:c1:2",
                          decided_by="aad-praga", decided_by_name="Praga", decided_at="2026-12-07T01:00:00Z",
                          logged_by="aad-prince", logged_by_name="Prince", source="call", call_id="c1", line_n=2,
                          call_subject="Launch sync")
    pid = ps.new_plan(conn, title="Launch sync · 2026-12-07", place_key=f"chat:{CHAT}", conversation=CHAT,
                      owner="aad-prince", owner_name="Prince")
    tid = ps.add_task(conn, plan_id=pid, title="Send the list", owner="aad-praga", owner_name="Praga", due=None,
                      confirmed=False, confirm_by=None, offered=False, source_message="call:c1:2",
                      source_quote="We keep the price at 999.")
    other = ps.add_task(conn, plan_id=pid, title="Say hello", owner="aad-praga", owner_name="Praga", due=None,
                        confirmed=False, confirm_by=None, offered=False, source_message="call:c1:1",
                        source_quote="Hello all.")

    def note(n, quote):
        return cs.new(conn, run_id=None, kind="call_note", conversation=CHAT, allowed=["aad-praga"], allowed_mri=[],
                      data={"quote": quote, "what": quote, "speaker_id": "aad-praga", "call_id": "c1", "line_n": n,
                            "chat_id": CHAT})["id"]
    open_note, other_note = note(2, "We keep the price at 999."), note(1, "Hello all.")
    gone = fg.forget_call_line(conn, "c1", 2)
    assert gone["text"] == "We keep the price at 999." and gone["n"] == 2
    assert [l["text"] for l in cstore.lines(conn, "c1")] == ["Hello all."]
    d = ps.decision(conn, did)
    assert d["state"] == "active" and d["what"] == "Price stays 999" and d["quote"] == ""      # kept, quote emptied
    assert ps.task(conn, tid)["source_quote"] == "" and ps.task(conn, other)["source_quote"] == "Hello all."
    card = cs.get(conn, open_note)
    assert card["state"] == "done" and card["done_verb"] == "dismiss" and card["data"]["quote"] == ""
    assert cs.get(conn, other_note)["state"] == "open" and cs.get(conn, other_note)["data"]["quote"] == "Hello all."
    assert fg.forget_call_line(conn, "c1", 2) is None                                  # already gone


def test_purge_and_forget_chat_remove_summaries():
    conn = meeting_db()
    now = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)
    a_call(conn, "c-old", ended_utc=iso(now - timedelta(days=31)), started_utc=iso(now - timedelta(days=31)))
    a_call(conn, "c-new", ended_utc=iso(now - timedelta(hours=2)), started_utc=iso(now - timedelta(hours=3)))
    old = summaries.closed(conn, row=cstore.get(conn, "c-old"), team_day="2026-11-06", due_utc=iso(now))
    new = summaries.closed(conn, row=cstore.get(conn, "c-new"), team_day="2026-12-07", due_utc=iso(now))
    summaries.set_state(conn, old, "posted", card_id="card-old")
    summaries.set_state(conn, new, "posted", card_id="card-new")
    conn.execute("UPDATE call_summaries SET created_utc = ? WHERE id = ?", (iso(now - timedelta(days=31)), old))
    conn.execute("UPDATE call_summaries SET created_utc = ? WHERE id = ?", (iso(now - timedelta(hours=1)), new))
    card = cs.new(conn, run_id=None, kind="call_summary", conversation=CHAT, allowed=[], allowed_mri=[],
                  data={"summary_id": new, "chat_id": CHAT})
    report = fg.housekeeping(conn, CallLimits(), now=now)                              # transcript_days = 30
    assert report["call_summaries"] == 1 and summaries.get(conn, old) is None and summaries.get(conn, new)
    assert fg.forget_meeting_chat(conn, CHAT) == 1
    assert summaries.get(conn, new) is None and cs.get(conn, card["id"]) is not None   # the posted card stays
