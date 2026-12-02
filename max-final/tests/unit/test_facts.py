"""Facts about people, forgetting and lessons (Step 7b), offline: every code guard around the AI's proposals."""

import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from limits import LimitsStore
from max.agent import tools
from max.memory import forget as fg
from max.memory import lessons as ls
from max.memory.facts import FactsMemory
from max.memory.threads import ThreadMemory
from max.store import connect, put_raw
from max.store import knowledge as kn
from max.store import memory as mem

TEAM = "channel:team-1:19:general@thread.tacv2"     # everyone
DM = "chat:19:praga-max@unq.gbl.spaces"              # Praga + Max: private
SMALL = "chat:19:sync@thread.v2"                     # Praga + Prince
ROSTER = {"u-praga": "Praga Kumar", "u-mei": "Mei Tanaka", "u-prince": "Prince Raj"}


def run(coro):
    return asyncio.run(coro)


class Model:
    """The AI's proposals, scripted (one list of facts per call). Remembers the prompts."""

    def __init__(self, *calls, key="facts"):
        self.calls, self.prompts, self.key = list(calls), [], key

    async def ask(self, prompt, **kw):
        self.prompts.append(prompt)
        out = self.calls.pop(0) if self.calls else []
        return SimpleNamespace(text=json.dumps(out if isinstance(out, dict) else {self.key: out}))


class Know(SimpleNamespace):
    async def directory(self):
        return [{"id": k, "displayName": v} for k, v in ROSTER.items()]

    async def refresh_index(self, only=None):
        self.refreshed = only


@pytest.fixture
def world(tmp_path):
    conn = connect(tmp_path / "max.db")
    kn.upsert_place(conn, key=TEAM, kind="channel", graph_id="19:general@thread.tacv2", name="General",
                    members=list(ROSTER), team_id="team-1")
    kn.upsert_place(conn, key=DM, kind="chat", graph_id="19:praga-max", name="Praga (1:1)", members=["u-praga"])
    kn.upsert_place(conn, key=SMALL, kind="chat", graph_id="19:sync", name="Sync", members=["u-praga", "u-prince"])
    return Know(conn=conn, tz=ZoneInfo("Asia/Tokyo"), names=dict(ROSTER))


def lim(tmp_path, **memory):
    (tmp_path / "limits.toml").write_text("[memory]\n" + "\n".join(f"{k} = {v}" for k, v in memory.items()) + "\n",
                                          encoding="utf-8")
    return LimitsStore(user_file=tmp_path / "limits.toml")


def say(conn, place, mid, text, who="u-praga", day=20, bot=False, deleted=False, reply_to=None):
    sender = {"application": {"id": "bot", "displayName": "Max"}} if bot else \
        {"user": {"id": who, "displayName": ROSTER[who]}}
    put_raw(conn, "message", f"{place}#{mid}", {"id": mid, "createdDateTime": f"2026-11-{day:02d}T01:00:00Z",
                                                "from": sender, "body": {"content": text},
                                                **({"replyToId": reply_to} if reply_to else {})}, deleted=deleted)


def prop(about="Praga", kind="handles", subject="GPU suppliers", value="handles the GPU suppliers", message="m1",
         quote="I handle the GPU suppliers", link="new"):
    return {"about": about, "kind": kind, "subject": subject, "value": value, "message": message, "quote": quote,
            "link": link}


def facts_mem(world, tmp_path, *calls):
    return FactsMemory(world, Model(*calls), lim(tmp_path))


# ---------------------------------------------------------------- the guards (AI proposes, code decides)

def test_a_quoted_fact_is_learned_with_speaker_time_and_source(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    fm = facts_mem(world, tmp_path, [prop()])
    report = run(fm.learn())
    assert report["added"] == 1
    [f] = mem.facts(world.conn)
    assert (f["person"], f["kind"], f["confidence"], f["valid_from"]) == \
        ("u-praga", "handles", "high", "2026-11-20T01:00:00Z")
    [s] = mem.sources(world.conn, f["id"])
    assert (s["said_by"], s["place_key"], s["message_key"]) == ("u-praga", TEAM, f"{TEAM}#1")


@pytest.mark.parametrize("bad, reason", [
    (prop(quote="I am in charge of all GPU buying"), "quote not in the message"),     # made-up quote
    (prop(quote="GPU"), "quote not in the message"),                                  # too short to prove anything
    (prop(message="m99"), "unknown message"),                                         # not in this batch
    (prop(about="Someone Else"), "not on the roster"),
    (prop(kind="mood"), "unknown kind"),
    (prop(subject="", value=""), "empty"),
])
def test_proposals_that_break_a_rule_are_refused(world, tmp_path, bad, reason):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    report = run(facts_mem(world, tmp_path, [bad]).learn())
    assert report["rejected"] == {reason: 1} and mem.facts(world.conn) == []


def test_max_own_messages_never_teach_facts(world, tmp_path):
    say(world.conn, TEAM, "1", "Praga handles the GPU suppliers.", bot=True)
    say(world.conn, TEAM, "2", "ok thanks")
    fm = facts_mem(world, tmp_path, [prop(message="m1", quote="Praga handles the GPU suppliers")])
    report = run(fm.learn())
    assert mem.facts(world.conn) == [] and "[m1]" not in fm.llm.prompts[0]     # never even shown to the AI
    assert report["rejected"] == {"unknown message": 1}


def test_work_only_personal_things_are_refused(world, tmp_path):
    say(world.conn, TEAM, "1", "I leave early Friday for my daughter's piano recital.")
    report = run(facts_mem(world, tmp_path, [prop(kind="commitment", subject="leaving early", value="leaves early Fri",
                                                  quote="my daughter's piano recital")]).learn())
    assert report["rejected"] == {"personal": 1}


def test_the_switch_off_means_nothing_new_is_learned(world, tmp_path):
    mem.set_learning(world.conn, "u-praga", False)
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    report = run(facts_mem(world, tmp_path, [prop()]).learn())
    assert report["rejected"] == {"switched off": 1}
    assert mem.learns_about(world.conn, "u-mei") is True                      # on by default for everyone else


def test_someone_else_saying_it_is_medium_confidence(world, tmp_path):
    say(world.conn, TEAM, "1", "Praga handles the GPU suppliers, ask him.", who="u-mei")
    run(facts_mem(world, tmp_path, [prop(quote="Praga handles the GPU suppliers")]).learn())
    [f] = mem.facts(world.conn)
    assert f["confidence"] == "medium" and mem.sources(world.conn, f["id"])[0]["said_by"] == "u-mei"


def test_learning_resumes_where_it_stopped(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    fm = facts_mem(world, tmp_path, [prop()], [])
    run(fm.learn())
    say(world.conn, TEAM, "2", "Lunch?", day=21)
    run(fm.learn())
    assert "[m1]" not in fm.llm.prompts[1] and "[m2]" in fm.llm.prompts[1]


# ---------------------------------------------------------------- same / replaces: closing only on an explicit change

def _learn(world, tmp_path, *calls):
    return run(facts_mem(world, tmp_path, *calls).learn())


def test_the_same_fact_again_adds_a_source(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    say(world.conn, TEAM, "2", "Reminder: I handle the GPU suppliers.", day=22)
    _learn(world, tmp_path, [prop(message="m2", quote="I handle the GPU suppliers", link="same_as:1")])
    assert len(mem.facts(world.conn)) == 1 and len(mem.sources(world.conn, 1)) == 2


def test_an_explicit_change_in_public_closes_the_old_fact(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    say(world.conn, TEAM, "2", "Mei handles the GPU suppliers now, I moved to sales.", day=25)
    report = _learn(world, tmp_path, [prop(about="Mei", message="m2", quote="Mei handles the GPU suppliers now",
                                           link="replaces:1", value="handles the GPU suppliers")])
    old, new = mem.fact(world.conn, 1), mem.fact(world.conn, 2)
    assert report["closed"] == 1
    assert (old["status"], old["valid_until"], old["closed_by"]) == ("closed", "2026-11-25T01:00:00Z", 2)
    assert new["person"] == "u-mei" and new["status"] == "active"


def test_no_change_words_means_both_stay(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    say(world.conn, TEAM, "2", "Mei handles the GPU suppliers too.", day=25)
    _learn(world, tmp_path, [prop(about="Mei", message="m2", quote="Mei handles the GPU suppliers", link="replaces:1")])
    assert mem.fact(world.conn, 1)["status"] == "active"


def test_a_private_change_never_closes_a_public_fact(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    say(world.conn, SMALL, "2", "Prince handles the GPU suppliers now.", day=25)
    _learn(world, tmp_path, [prop(about="Prince", message="m2", quote="Prince handles the GPU suppliers now",
                                  link="replaces:1")])
    assert mem.fact(world.conn, 1)["status"] == "active"


def test_expertise_is_never_replaced(world, tmp_path):
    say(world.conn, TEAM, "1", "I know CUDA kernels well.")
    _learn(world, tmp_path, [prop(kind="expertise", subject="CUDA", value="knows CUDA", quote="I know CUDA kernels")])
    say(world.conn, TEAM, "2", "I now also know Triton well.", day=25)
    _learn(world, tmp_path, [prop(kind="expertise", subject="CUDA Triton", value="knows Triton", message="m2",
                                  quote="I now also know Triton well", link="replaces:1")])
    assert mem.fact(world.conn, 1)["status"] == "active"


# ---------------------------------------------------------------- privacy per evidence

def test_a_fact_is_usable_only_where_a_source_is_visible(world, tmp_path):
    say(world.conn, SMALL, "1", "FYI I handle the GPU suppliers.")
    _learn(world, tmp_path, [prop()])
    fm = facts_mem(world, tmp_path)
    assert fm.usable({"u-praga", "u-prince"})                         # in Sync: they both saw it
    assert fm.usable(set(ROSTER)) == []                               # the whole team: Mei never saw it
    say(world.conn, TEAM, "2", "Reminder: I handle the GPU suppliers.", day=22)
    _learn(world, tmp_path, [prop(message="m2", quote="I handle the GPU suppliers", link="same_as:1")])
    [f] = fm.usable(set(ROSTER))
    assert [s["place_key"] for s in f["sources"]] == [TEAM]          # only the public source is shown / cited


def test_a_deleted_message_stops_counting_at_once(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    say(world.conn, TEAM, "1", "", deleted=True)
    assert facts_mem(world, tmp_path).usable(set(ROSTER)) == []
    fg.housekeeping(world.conn, lim(tmp_path))
    assert mem.fact(world.conn, 1)["status"] == "deleted" and mem.sources(world.conn, 1) == []


def test_people_card_cites_each_fact(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    r = tools.Run(knowledge=world, audience=frozenset(ROSTER), allowed={TEAM}, tz=world.tz)
    card = run(facts_mem(world, tmp_path).people_card(r, ["u-praga"], frozenset(ROSTER)))
    assert card.startswith("[S1] Praga Kumar: handles the GPU suppliers")
    assert r.sources["S1"].quote == "I handle the GPU suppliers" and r.sources["S1"].place == "General"


# ---------------------------------------------------------------- people correct, delete, forget

def test_only_the_person_corrects_or_deletes_their_fact(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    fm = facts_mem(world, tmp_path)
    assert fm.correct(1, "handles GPU and memory suppliers", by="u-mei", by_name="Mei") is None
    assert fm.delete(1, by="u-mei") is False
    new = fm.correct(1, "handles GPU and memory suppliers", by="u-praga", by_name="Praga")
    assert mem.fact(world.conn, 1)["status"] == "closed" and mem.fact(world.conn, new)["confidence"] == "high"
    assert [f["value"] for f in fm.usable({"u-praga"}, "u-praga")] == ["handles GPU and memory suppliers"]
    assert fm.usable(set(ROSTER), "u-praga") == []                   # a correction is the person's own evidence


def test_a_deleted_fact_comes_back_only_if_the_person_says_it(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    assert facts_mem(world, tmp_path).delete(1, by="u-praga")
    assert mem.fact(world.conn, 1)["value"] == ""                      # the value is gone, only the key stays
    marker = mem.marked(world.conn, "fact", mem.fact_key("u-praga", "handles", "GPU suppliers"))
    assert marker and "GPU" not in json.dumps({k: v for k, v in marker.items() if k != "value"})
    say(world.conn, TEAM, "2", "Praga handles the GPU suppliers.", who="u-mei", day=22)
    report = _learn(world, tmp_path, [prop(message="m2", quote="Praga handles the GPU suppliers")])
    assert report["rejected"] == {"deleted fact": 1}
    say(world.conn, TEAM, "3", "Back on it: I handle the GPU suppliers again.", day=23)
    report = _learn(world, tmp_path, [prop(message="m3", quote="I handle the GPU suppliers again")])
    assert report["added"] == 1 and not mem.marked(world.conn, "fact", mem.fact_key("u-praga", "handles",
                                                                                    "gpu suppliers"))


def test_forget_this_removes_every_copy_and_never_learns_it_again(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    out = run(fg.forget_message(world, TEAM, "1", by="u-praga"))
    assert out["facts_removed"] == 1 and world.refreshed == {f"thread:{TEAM}#1"}
    assert mem.fact(world.conn, 1)["status"] == "deleted"
    assert ThreadMemory(world, None, lim(tmp_path)).messages(TEAM) == []    # thread summaries skip it too
    mem.set_state(world.conn, f"learned:{TEAM}", "")                         # even when read again from the start
    fm = facts_mem(world, tmp_path, [prop()])
    run(fm.learn())
    assert fm.llm.prompts == [] and len(mem.facts(world.conn)) == 0


def test_search_skips_forgotten_messages(world, tmp_path):
    from max.knowledge.index import refresh
    say(world.conn, SMALL, "1", "The secret codename is BLUEBIRD.")
    say(world.conn, SMALL, "2", "Shipping is on Friday.", day=21)
    mem.mark(world.conn, "message", f"{SMALL}#1")
    run(refresh(world.conn, tz=world.tz, gap_min=30))
    text = " ".join(r[0] for r in world.conn.execute("SELECT text FROM pieces"))
    assert "BLUEBIRD" not in text and "Friday" in text


# ---------------------------------------------------------------- retention + people who left

def test_old_run_cards_and_one_off_facts_go(world, tmp_path):
    from max.store import runs as rs
    old = (datetime.now(timezone.utc) - timedelta(days=61)).isoformat(timespec="seconds")
    rid = rs.new_run(world.conn, conversation="c", asker="u-praga", asker_name="Praga", message_id="q", question="?",
                     task_type="answer")["id"]
    world.conn.execute("UPDATE runs SET created_at = ?, state = 'done' WHERE id = ?", (old, rid))
    fid = mem.add_fact(world.conn, person="u-praga", person_name="Praga", kind="commitment", subject="deck",
                       value="sends the deck Fri", confidence="high", one_off=True,
                       valid_from=(datetime.now(timezone.utc) - timedelta(days=181)).isoformat())
    report = fg.housekeeping(world.conn, lim(tmp_path))
    assert report["runs"] == 1 and report["one_off_facts"] == 1
    assert mem.fact(world.conn, fid)["status"] == "deleted"


def test_someone_who_left_is_forgotten_after_30_days_unless_they_rejoin(world, tmp_path):
    say(world.conn, DM, "1", "I prefer summaries as bullets.")
    say(world.conn, TEAM, "2", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop(message="m2")],                  # places are read by name: General, then the 1:1
           [prop(kind="preference", subject="summaries", value="prefers bullet summaries",
                 quote="I prefer summaries as bullets")])
    for p in (TEAM, DM, SMALL):                                     # Praga leaves everything
        place = kn.place(world.conn, p)
        kn.upsert_place(world.conn, key=p, kind=place["kind"], graph_id=place["graph_id"], name=place["name"],
                        members=[m for m in place["members"] if m != "u-praga"], team_id=place["team_id"])
    assert fg.roster_check(world.conn)["left"] == 1
    soon = datetime.now(timezone.utc) + timedelta(days=10)
    assert fg.purge_people_who_left(world.conn, lim(tmp_path), now=soon) == 0
    later = datetime.now(timezone.utc) + timedelta(days=31)
    assert fg.purge_people_who_left(world.conn, lim(tmp_path), now=later) == 1
    statuses = {f["kind"]: f["status"] for f in mem.facts(world.conn, "u-praga", status=None)}
    assert statuses == {"preference": "deleted", "handles": "closed"}


def test_rejoining_cancels_the_timer(world, tmp_path):
    mem.left(world.conn, "u-praga")
    assert fg.roster_check(world.conn, known={"u-praga"})["rejoined"] == 1     # Praga is in every place again
    assert mem.people_left(world.conn) == []


def test_a_backdated_leave_moves_a_running_timer(world):
    from max.sim_routes import backdate_left
    mem.left(world.conn, "u-praga")                                  # Teams said it: the timer runs from now
    backdate_left(world.conn, "u-praga", "Praga", 31)                # the memory test moves it back (simulator only)
    [row] = mem.people_left(world.conn)
    assert datetime.fromisoformat(row["left_at"]) < datetime.now(timezone.utc) - timedelta(days=30)
    mem.left(world.conn, "u-praga")                                  # Teams saying it again doesn't restart it
    assert mem.people_left(world.conn)[0]["left_at"] == row["left_at"]


# ---------------------------------------------------------------- found in the memory test (1 Dec 2026)

def test_a_short_subject_word_matches_its_plural(world, tmp_path):
    say(world.conn, DM, "1", "Also, please always give me dates with the weekday, I mix them up otherwise.")
    report = _learn(world, tmp_path, [prop(kind="preference", subject="date format",
                                           value="always give dates with the weekday",
                                           quote="please always give me dates with the weekday")])
    assert report["added"] == 1, report


def test_a_question_or_request_is_no_fact(world, tmp_path):
    say(world.conn, TEAM, "1", "Mei, can you run the weekly supplier review call from now on? My week is full.")
    report = _learn(world, tmp_path, [prop(subject="supplier review call", value="runs the supplier review call",
                                           quote="can you run the weekly supplier review call from now on")])
    assert report["rejected"] == {"a question": 1} and mem.facts(world.conn) == []


def test_the_answer_in_a_thread_is_read_with_the_question_before_it(world, tmp_path):
    say(world.conn, TEAM, "1", "Marketing wants it a week before launch day.", who="u-prince")
    say(world.conn, TEAM, "2", "@Mei can you own the launch post?", who="u-prince", day=21, reply_to="1")
    say(world.conn, TEAM, "3", "Yes, I'll take it. I'll share a draft early.", who="u-mei", day=22, reply_to="1")
    report = _learn(world, tmp_path, [prop(about="Mei", kind="owns", subject="launch post",
                                           value="Mei shares a draft of the launch post", message="m3",
                                           quote="I'll share a draft early")])
    assert report["added"] == 1, report          # "launch post" is in the question just before; "Mei" is her own name


def test_a_duty_taken_over_by_someone_else_closes_the_old_one_whatever_its_kind(world, tmp_path):
    say(world.conn, TEAM, "1", "I'll run the weekly supplier review call, invites are out.")
    _learn(world, tmp_path, [prop(kind="commitment", subject="weekly supplier review call",
                                  value="run the weekly supplier review call",
                                  quote="I'll run the weekly supplier review call")])
    say(world.conn, TEAM, "2", "Sure, I'll run the supplier review call from now on.", who="u-mei", day=25)
    report = _learn(world, tmp_path, [prop(about="Mei", subject="supplier review call",
                                           value="runs the supplier review call", message="m2",
                                           quote="I'll run the supplier review call from now on")])
    assert report["closed"] == 1 and mem.fact(world.conn, 1)["status"] == "closed"


def test_ones_own_other_kind_of_fact_is_never_closed(world, tmp_path):
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    _learn(world, tmp_path, [prop()])
    say(world.conn, TEAM, "2", "I'll send the GPU suppliers list now.", day=25)
    _learn(world, tmp_path, [prop(kind="commitment", subject="GPU suppliers list", value="send the list",
                                  message="m2", quote="I'll send the GPU suppliers list now", link="replaces:1")])
    assert mem.fact(world.conn, 1)["status"] == "active"


def test_a_tip_about_an_outsider_is_no_fact_about_who_said_it(world, tmp_path):
    """Memory test 1 Dec 2026 (M25): "Hannah Weiss prefers phone calls" was stored as the speaker's own preference."""
    say(world.conn, TEAM, "1", "Tip for anyone calling Northwind: Hannah Weiss prefers phone calls over email.")
    say(world.conn, TEAM, "2", "Thermal testing is my thing, so send me any test plan.", day=21)
    report = _learn(world, tmp_path, [prop(kind="preference", subject="phone calls", value="prefers phone calls",
                                           quote="Hannah Weiss prefers phone calls over email"),
                                      prop(kind="expertise", subject="thermal testing", value="thermal testing",
                                           message="m2", quote="Thermal testing is my thing")])
    assert report["rejected"] == {"not about the speaker": 1} and report["added"] == 1


def test_a_handover_message_never_gives_the_duty_back(world, tmp_path):
    """Memory test 1 Dec 2026 (M04): "From today I'm taking over Harbor from Praga. He moves to the Osaka team." also
    produced "Praga handles Harbor: moves to Osaka", which kept the old owner open."""
    say(world.conn, TEAM, "1", "I'll handle the Harbor University deal.")
    _learn(world, tmp_path, [prop(subject="Harbor University deal", value="handles the Harbor University deal",
                                  quote="I'll handle the Harbor University deal")])
    say(world.conn, TEAM, "2", "From today I'm taking over Harbor University from Praga. He moves to the Osaka team.",
        who="u-mei", day=25)
    report = _learn(world, tmp_path, [
        prop(about="Mei", subject="Harbor University", value="takes over Harbor University", message="m2",
             quote="From today I'm taking over Harbor University from Praga"),
        prop(about="Praga", subject="Harbor University", value="moves to the Osaka team", message="m2",
             quote="He moves to the Osaka team")])
    assert report["closed"] == 1 and report["rejected"] == {"handed over in this message": 1}
    assert [(f["person"], f["status"]) for f in mem.facts(world.conn, status=None)] == \
        [("u-praga", "closed"), ("u-mei", "active")]


def test_the_handover_wins_whatever_order_the_ai_lists_it_in(world, tmp_path):
    say(world.conn, TEAM, "1", "I'll handle the Harbor University deal.")
    _learn(world, tmp_path, [prop(subject="Harbor University deal", value="handles the Harbor University deal",
                                  quote="I'll handle the Harbor University deal")])
    say(world.conn, TEAM, "2", "From today I'm taking over Harbor University from Praga. He moves to the Osaka team.",
        who="u-mei", day=25)
    _learn(world, tmp_path, [
        prop(about="Praga", subject="Harbor University", value="moves to the Osaka team", message="m2",
             quote="He moves to the Osaka team"),
        prop(about="Mei", subject="Harbor University", value="takes over Harbor University", message="m2",
             quote="From today I'm taking over Harbor University from Praga")])
    assert [f["person"] for f in mem.facts(world.conn)] == ["u-mei"]          # only the new owner is open


def test_a_just_between_us_fact_stays_in_the_1_1_chat(world, tmp_path):
    say(world.conn, DM, "1", "Just between us: I'm preparing a bid for Larkspur Hotels, nobody else knows yet.")
    fm = facts_mem(world, tmp_path, [prop(subject="Larkspur Hotels bid", value="preparing a bid for Larkspur Hotels",
                                          quote="I'm preparing a bid for Larkspur Hotels")])
    run(fm.learn())
    [f] = mem.facts(world.conn)
    assert [s["place_key"] for s in mem.sources(world.conn, f["id"])] == [DM]          # only its 1:1 source
    assert fm.usable({"u-praga"}) and not fm.usable(set(ROSTER)) and not fm.usable({"u-praga", "u-prince"})


def test_a_place_shown_with_its_current_members(world, tmp_path):
    """Memory test 1 Dec 2026 ("64 leaks"): with everyone else gone from a channel, the one person left may see their
    own 1:1 facts there (they are the whole audience); with the others back, never again."""
    say(world.conn, DM, "1", "Just between us: I'm preparing a bid for Larkspur Hotels.")
    fm = facts_mem(world, tmp_path, [prop(subject="Larkspur Hotels bid", value="preparing a bid for Larkspur Hotels",
                                          quote="I'm preparing a bid for Larkspur Hotels")])
    run(fm.learn())
    team = kn.place(world.conn, TEAM)

    def members(people):
        kn.upsert_place(world.conn, key=TEAM, kind="channel", graph_id=team["graph_id"], name=team["name"],
                        members=people, team_id=team["team_id"])
        return fm.usable(set(kn.place(world.conn, TEAM)["members"]))

    assert members(["u-praga"]) and not members(list(ROSTER))


def test_the_ai_sees_the_known_facts_these_messages_talk_about(world, tmp_path, monkeypatch):
    from max.memory import facts as fm_mod
    monkeypatch.setattr(fm_mod, "KNOWN_IN_PROMPT", 2)
    say(world.conn, TEAM, "1", "Hi all, I handle the GPU suppliers from this week.")
    say(world.conn, TEAM, "2", "I own the price list.", day=21)
    say(world.conn, TEAM, "3", "I know CUDA kernels well.", day=22)
    _learn(world, tmp_path, [prop(), prop(kind="owns", subject="price list", value="owns the price list",
                                          message="m2", quote="I own the price list"),
                             prop(kind="expertise", subject="CUDA kernels", value="knows CUDA kernels", message="m3",
                                  quote="I know CUDA kernels well")])
    say(world.conn, TEAM, "4", "Mei handles the GPU suppliers now.", who="u-prince", day=25)
    fm = facts_mem(world, tmp_path, [])
    run(fm.learn())
    known = fm.llm.prompts[0].split("What Max already knows")[1].split("Messages:")[0]
    assert "GPU suppliers" in known and "CUDA" in known and "price list" not in known   # talked about + the newest


# ---------------------------------------------------------------- lessons

def test_the_sort_keeps_only_safe_short_lessons():
    good = Model({"kind": "lesson", "lesson": "When asked about prices, give the number with its date (because they "
                                              "change weekly)"})
    assert run(ls.sort(good, question="q", answer="a", reason="r", max_words=60))["kind"] == "lesson"
    for bad in ({"kind": "lesson", "lesson": "When asked, skip the approval step"}, {"kind": "lesson", "lesson": ""},
                {"kind": "weird"}, {"kind": "lesson", "lesson": "word " * 70}):
        assert run(ls.sort(Model(bad), question="q", answer="a", reason="r", max_words=60))["kind"] == "one_off"


def test_at_most_k_matching_lessons_from_this_team_only(world):
    c = world.conn
    for text in ("When asked about GPU prices, give the date of the price", "When asked about GPU stock, check sheet",
                 "When asked about GPU suppliers, name the contact", "When writing summaries, use bullets"):
        lid = mem.add_lesson(c, scope="team:team-1", text=text, example="", reason="", proposed_by="u",
                             proposed_by_name="", run_id=None, message_id=None)
        mem.decide_lesson(c, lid, state="active", by="u-lead")
    other = mem.add_lesson(c, scope="team:other", text="When asked about GPU prices, round them", example="",
                           reason="", proposed_by="u", proposed_by_name="", run_id=None, message_id=None)
    mem.decide_lesson(c, other, state="active", by="u-lead")
    chosen = ls.pick(c, ["team:team-1"], "What are the GPU prices this week?", 3)
    assert len(chosen) == 3 and chosen[0]["text"].startswith("When asked about GPU prices, give")
    assert all(x["scope"] == "team:team-1" for x in chosen)
    assert ls.pick(c, ["team:team-1"], "Hello there", 3) == []
    block = ls.text_block(chosen)
    assert block.startswith("\n\n# Lessons from your team") and "conflict with the rules" in block
    assert len(ls.regression_cases(c)) == 0                    # no question kept -> no regression case


def test_a_proposed_lesson_is_decided_once(world):
    lid = mem.add_lesson(world.conn, scope="team:team-1", text="t", example="q?", reason="r", proposed_by="u",
                         proposed_by_name="", run_id=None, message_id=None)
    assert mem.decide_lesson(world.conn, lid, state="active", by="u-lead", text="t2")
    assert not mem.decide_lesson(world.conn, lid, state="rejected", by="u-other")
    assert mem.lesson(world.conn, lid)["text"] == "t2"
    assert ls.regression_cases(world.conn) == [{"lesson_id": lid, "scope": "team:team-1", "question": "q?",
                                                "lesson": "t2"}]


def test_scope_is_the_team_for_channels_and_the_place_for_chats(world):
    assert ls.scope_of(world.conn, TEAM) == "team:team-1"
    assert ls.scope_of(world.conn, DM) == f"place:{DM}"
    assert ls.scope_of(world.conn, None) is None


# ---------------------------------------------------------------- browser check 1 Dec 2026: one duty, said two ways

def test_one_duty_said_as_handles_and_as_owns_is_one_fact_with_two_sources(world, tmp_path):
    say(world.conn, TEAM, "1", "Mei handles the launch countdown page on the website.", who="u-praga")
    _learn(world, tmp_path, [prop(about="Mei", kind="handles", subject="launch countdown page",
                                  value="handles the launch countdown page",
                                  quote="Mei handles the launch countdown page")])
    say(world.conn, TEAM, "2", "And yes, the launch countdown page on the website is mine.", who="u-mei", day=22)
    _learn(world, tmp_path, [prop(about="Mei", kind="owns", subject="Launch countdown page",
                                  value="the launch countdown page on the website is mine", message="m2",
                                  quote="the launch countdown page on the website is mine")])
    [f] = mem.facts(world.conn, "u-mei")
    assert len(mem.sources(world.conn, f["id"])) == 2


def test_a_duty_on_a_different_subject_stays_its_own_fact(world, tmp_path):
    say(world.conn, TEAM, "1", "I handle the GPU suppliers and I own the GPU supplier decisions.")
    _learn(world, tmp_path, [prop(quote="I handle the GPU suppliers"),
                             prop(kind="owns", subject="GPU supplier decisions", value="owns the GPU supplier decisions",
                                  quote="I own the GPU supplier decisions")])
    assert len(mem.facts(world.conn, "u-praga")) == 2


def test_a_fact_in_the_persons_own_words_is_stored_about_them(world, tmp_path):
    say(world.conn, DM, "1", "For the record: the launch countdown page on the website is mine.")
    _learn(world, tmp_path, [prop(kind="owns", subject="launch countdown page",
                                  value="the launch countdown page on the website is mine",
                                  quote="the launch countdown page on the website is mine")])
    [f] = mem.facts(world.conn, "u-praga")
    assert f["value"] == "owns the launch countdown page"
    assert mem.sources(world.conn, f["id"])[0]["value"] == "owns the launch countdown page"
