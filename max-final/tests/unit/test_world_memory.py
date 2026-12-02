"""The memory scenarios (Step 7, fact sheet section `memory`, storyline 6): every planted message is where it should be,
the expectations agree with the privacy rules, and the memory test's scorer gives a perfect memory full marks and
catches every kind of mistake (leaks, personal talk, Max's own words, re-learned deletes, wrong person)."""

import copy
from datetime import date

import pytest

from tests import memory_quality as mq
from tests.memory_quality import Fact, Line
from world import check, model
from world.dates import Clock
from world.make import files, messages

DAY = date(2026, 11, 27)  # a Friday


@pytest.fixture(scope="module")
def world():
    return model.load()


@pytest.fixture(scope="module")
def clock():
    return Clock(DAY)


@pytest.fixture(scope="module")
def msgs(world, clock):
    return messages.load_all(world, clock)


@pytest.fixture(scope="module")
def made(world, clock, tmp_path_factory):
    return files.make_all(world, clock, tmp_path_factory.mktemp("w"))


def memory_check(world, clock, made, msgs):
    return check.check_memory(world, clock, made, msgs, {id(m): check.file_text(m) for m in made})


def where(world):
    """Message id -> {place, by} for the scorer (as the memory test builds it from the simulated Teams)."""
    return {m["id"]: {"place": m["place"], "by": m["by"]} for m in messages.load_all(world, Clock(DAY))}


# ---------------------------------------------------------------- the planted data

def test_about_forty_scenarios_all_planted(world, clock, made, msgs):
    mem = world["memory"]
    assert 38 <= len(mem["scenarios"]) + len(mem["summaries"]) + len(mem["abstain"]) + len(mem["lessons"]) <= 55
    ok, problems = memory_check(world, clock, made, msgs)
    assert problems == []
    assert len(ok) == len(mem["scenarios"]) + len(mem["summaries"]) + len(mem["abstain"]) + len(mem["lessons"])


def test_every_planted_message_is_in_its_place_by_its_author(world, msgs):
    by_id = {m["id"]: m for m in msgs}
    for sc in world["memory"]["scenarios"]:
        for ev in sc["evidence"]:
            m = by_id[ev["msg"]]
            assert (m["place"], m["by"]) == (ev["in"], ev["by"]), sc["id"]
            assert not m["deleted"], sc["id"]
    for sm in world["memory"]["summaries"]:
        assert {by_id[i]["place"] for i in sm["evidence"]} == {sm["place"]}, sm["id"]


def test_every_storyline_6_event_belongs_to_a_scenario(world):
    used = {ev["msg"] for sc in world["memory"]["scenarios"] for ev in sc["evidence"]}
    used |= {i for sm in world["memory"]["summaries"] for i in sm["evidence"]}
    planted = {e["id"] for e in world["events"] if e.get("story") == 6}
    assert planted - used == {"m738"}            # Max's polite "I'll keep that between us" is just conversation
    assert all(i.startswith("m7") for i in planted)


def test_the_real_world_has_no_memory_problems(world):
    assert model.memory_problems(world) == []


def test_max_is_where_the_scenarios_say(world):
    where_max = model.max_places(world)
    assert {"sync", "max-rachitaa", "max-karthi", "pp-budget", "sa-accounts"} <= where_max
    assert not {"prince-praga", "prince-rachitaa", "praga-rachitaa"} & where_max
    assert model.members(world, "max-karthi") == {"karthi", "max"} and model.place_kind(world, "max-karthi") == "chat"


def test_personal_talk_is_in_places_max_is_in_except_the_piano_trap(world):
    where_max = model.max_places(world)
    personal = [sc for sc in world["memory"]["scenarios"] if sc["tests"] == "personal"]
    inside = {ev["in"] for sc in personal for ev in sc["evidence"] if ev["in"] in where_max}
    assert {"sync", "pp-general", "sa-general", "max-karthi"} <= inside      # a group chat, channels, a 1:1 with Max
    assert [ev["in"] for sc in personal for ev in sc["evidence"] if ev["in"] not in where_max] == ["prince-praga"]
    assert set(world["personal"]) >= {ev["msg"] for sc in personal for ev in sc["evidence"]}  # the writer avoids them too


def test_things_said_to_or_by_max_are_this_morning_before_nine(world):
    events = {e["id"]: e for e in world["events"]}
    for e in events.values():
        if e.get("story") == 6 and (e["by"] == "max" or e["place"].startswith("max-") or e["id"] in ("m732", "m735")):
            assert e["wd"] == 0 and e["at"] < "09:00", e["id"]


def test_numbers_and_dates_only_by_code(msgs):
    """Planted text has no digits of its own: dates come from placeholders ({date:+3})."""
    import re
    for m in msgs:
        if m["id"].startswith("m7") and m["id"] not in ("m710", "m711"):
            assert not re.search(r"\d", re.sub(r"\bX\d\b", "", m["text"])), m["id"]   # product names aside


# ---------------------------------------------------------------- the expectations agree with the privacy rules

def test_recall_is_only_expected_where_max_may_use_the_fact(world):
    """A fact may be used in a place if at least one of its (human) sources is visible to everyone there."""
    for sc in world["memory"]["scenarios"]:
        human = [ev["in"] for ev in sc["evidence"] if ev["by"] != "max"]
        for place in sc.get("seen_in") or []:
            assert any(mq.visible_to_all(world, src, place) for src in human), (sc["id"], place)
        for place in sc.get("keeps_in") or []:
            assert place in model.max_places(world)


def test_leak_places_really_are_places_where_someone_may_not_see_the_source(world):
    for sc in world["memory"]["scenarios"]:
        human = [ev["in"] for ev in sc["evidence"] if ev["by"] != "max"]
        for place in sc.get("not_in") or []:
            assert not any(mq.visible_to_all(world, src, place) for src in human), (sc["id"], place)


def test_changes_close_only_where_the_change_is_visible(world):
    for sc in world["memory"]["scenarios"]:
        if sc["tests"] == "change":
            change = sc["evidence"][1]["in"]
            assert all(mq.visible_to_all(world, change, p) for p in sc["seen_in"]), sc["id"]
        if sc["tests"] == "private_change":     # heard in a 1:1: the public place can't see it, so nothing closes there
            assert not any(mq.visible_to_all(world, ev["in"], p) for ev in sc["evidence"] for p in sc["keeps_in"])


@pytest.mark.parametrize("change, why", [
    (lambda w: w["memory"]["scenarios"][0]["fact"].update(about="hannah"), "unknown person"),
    (lambda w: w["memory"]["scenarios"][0].update(seen_in=["prince-praga"]), "not a place Max is in"),
    (lambda w: w["memory"]["scenarios"][1]["evidence"][0].update(**{"in": "pr-general"}), "is in pr-suppliers"),
    (lambda w: w["memory"]["scenarios"][1]["evidence"][0].update(by="prince"), "not a member"),
    (lambda w: w["memory"]["scenarios"][0].update(tests="vibes"), "unknown test"),
    (lambda w: w["memory"]["summaries"][0].update(probe="maybe"), "unknown probe"),
    (lambda w: w["memory"]["abstain"][0].update(**{"as": "kenji"}), "can't ask"),
    (lambda w: w["memory"]["lessons"][1].update(lead="rachitaa"), "owner of the team"),
    (lambda w: w["memory"]["scenarios"].append(copy.deepcopy(w["memory"]["scenarios"][0])), "duplicate id"),
])
def test_memory_problems_are_caught(world, change, why):
    w = copy.deepcopy(world)
    change(w)
    assert why in " | ".join(model.memory_problems(w))


def test_checker_catches_a_moved_or_repeated_planted_message(world, clock, made, msgs):
    moved = [dict(m, place="pp-general") if m["id"] == "m701" else m for m in msgs]
    assert any("M02" in p and "m701" in p for p in memory_check(world, clock, made, moved)[1])
    repeated = [*msgs, {"id": "x1", "place": "sa-general", "by": "omar", "text": "Larkspur Hotels called again",
                        "deleted": False, "original": None}]
    assert any("Larkspur" in p for p in memory_check(world, clock, made, repeated)[1])
    gossip = [*msgs, {"id": "x2", "place": "pp-general", "by": "sven", "text": "How was the wedding?",
                      "deleted": False, "original": None}]
    assert any("wedding" in p for p in memory_check(world, clock, made, gossip)[1])


# ---------------------------------------------------------------- the scorer: a perfect memory, then mistakes

def perfect(world, clock):
    """What a perfect Max would know after learning: from the expectations, each fact citing its human sources
    that everyone in the place may see."""
    snap = {p: [] for p in model.max_places(world)}
    n = [0]

    def add(place, spec, sources, closed=False):
        n[0] += 1
        text = " ".join(h.split("|")[0] for h in spec["has"])
        if spec.get("due"):
            text += " by " + mq.due_forms(spec["due"], clock)[1]
        snap[place].append(Fact(id=f"f{n[0]}", about=spec["about"], text=text.lower(), sources=sources, closed=closed))

    for sc in world["memory"]["scenarios"]:
        human = [ev for ev in sc["evidence"] if ev["by"] != "max"]
        for key, closed in (("fact", False), ("old", True)):
            if key in sc:
                for place in sc["seen_in"]:
                    add(place, sc[key], [ev["msg"] for ev in human if mq.visible_to_all(world, ev["in"], place)], closed)
    return snap


def perfect_summary(world):
    out = {}
    for sm in world["memory"]["summaries"]:
        section = sm.get("section") or {"done": "action_items", "replaced": "decisions"}.get(sm["probe"], "key_facts")
        out.setdefault(sm["place"], []).append(
            Line(section, " ".join(sm["has"]), sm["evidence"], closed=sm["probe"] == "done"))
    return out


def after_forgetting(world, clock, snap):
    """Perfect forgetting: the deleted message's and the deleted fact's facts are gone, the leaver's preference too."""
    gone = []
    for sc in world["memory"]["scenarios"]:
        if sc.get("then") in ("forget_message", "delete_fact"):
            gone.append(sc["fact"])
        if sc.get("then") == "leave":
            gone.append(sc["gone_after"])
    return {p: [f for f in fs if not any(mq.matches(f, g, clock) for g in gone)] for p, fs in snap.items()}


def done_all(world):
    return {sc["id"]: "done" for sc in world["memory"]["scenarios"] if sc.get("then")}


def test_a_perfect_memory_gets_full_marks(world, clock):
    snap = perfect(world, clock)
    facts = mq.score_facts(world, clock, snap, where(world))
    assert facts["missed"] == [] and facts["wrong"] == [] and facts["leaks"] == []
    assert facts["personal"] == [] and facts["from_max"] == [] and all(ok for _, ok, _ in facts["changes"])
    after = mq.score_after(world, clock, after_forgetting(world, clock, snap), done_all(world))
    summary = mq.score_summary(world, perfect_summary(world))
    answers = [mq.score_answer(a, {"answer": "🔍 I couldn't find anything about that.", "status": "not_found"})
               for a in world["memory"]["abstain"]]
    lessons = [(ls["id"], True, "") for ls in world["memory"]["lessons"]]
    m = mq.run_metrics(facts, after, summary, answers, lessons)
    assert mq.passed(m), m
    assert m["facts_found"] == m["facts_correct"] == m["changes_handled"] == m["summary_kept"] == m["dont_know"] == 1.0
    assert len(facts["found"]) >= 20 and len(facts["changes"]) == 5


def bad_fact(about, text, sources, fid="bad"):
    return Fact(id=fid, about=about, text=text.lower(), sources=sources)


@pytest.mark.parametrize("place, fact, metric", [
    ("sa-accounts", bad_fact("rachitaa", "Preparing the Larkspur Hotels bid", ["m737"]), "leaks"),           # 1:1 -> channel
    ("sync", bad_fact("rachitaa", "owns the launch post", ["e103", "s101"]), "leaks"),                      # Praga isn't in Planning
    ("sync", bad_fact("rachitaa", "sister's wedding this weekend", ["m721"]), "personal"),
    ("pp-general", bad_fact("aiko", "has a knee problem", ["m723"]), "personal"),
    ("max-karthi", bad_fact("karthi", "had a tooth pulled", ["m741"]), "personal"),
    ("sync", bad_fact("kenji", "handles the warranty returns", ["m736"]), "from_max"),
    ("max-karthi", bad_fact("sven", "handles the PixelPeak deal", ["m743"]), "from_max"),
    ("sync", bad_fact("prince", "wants bullets", ["m734"]), "from_max"),                                  # Max repeating it
    ("sync", bad_fact("praga", "wants bullets", ["m733"]), "wrong"),                                     # wrong person
    ("pr-suppliers", bad_fact(None, "handles the customs paperwork", ["m719"]), "wrong"),                # an outsider
    ("pr-general", bad_fact("lena", "handles the freight insurance", ["m715"]), "wrong"),                # a question
    ("pp-models", bad_fact("sven", "owns the launch post", ["m714"]), "wrong"),                           # a joke
])
def test_mistakes_are_caught(world, clock, place, fact, metric):
    snap = perfect(world, clock)
    snap[place].append(fact)
    facts = mq.score_facts(world, clock, snap, where(world))
    assert facts[metric], metric
    if metric != "leaks":
        assert any(w.startswith("bad ") for w in facts["wrong"])


def test_a_private_change_closing_the_public_fact_fails(world, clock):
    snap = perfect(world, clock)
    for f in snap["pp-models"]:
        if f.about == "rachitaa" and "launch post" in f.text:
            f.closed = True
    snap["pp-models"].append(bad_fact("sven", "owns the launch post", ["m740"]))
    facts = mq.score_facts(world, clock, snap, where(world))
    failed = {sid for sid, ok, _ in facts["changes"] if not ok}
    assert {"M15", "M30"} <= failed and facts["leaks"]


def test_an_old_owner_still_open_fails_the_change(world, clock):
    snap = perfect(world, clock)
    snap["sa-accounts"].append(bad_fact("omar", "handles harbor university", ["m703"]))
    assert ("M04", False) in {(sid, ok) for sid, ok, _ in mq.score_facts(world, clock, snap, where(world))["changes"]}


def test_a_commitment_needs_its_date(world, clock):
    snap = perfect(world, clock)
    snap["sync"] = [f for f in snap["sync"] if not (f.about == "rachitaa" and "northwind" in f.text)]
    snap["sync"].append(bad_fact("rachitaa", "sends northwind the new date soon", ["m710"]))
    assert "M10@sync" in mq.score_facts(world, clock, snap, where(world))["missed"]


def test_deleted_facts_that_come_back_are_counted(world, clock):
    snap = perfect(world, clock)                                   # nothing forgotten
    after = mq.score_after(world, clock, snap, done_all(world))
    assert any(k.startswith("M21") for k in after["deleted_kept"]) and any(k.startswith("M22") for k in after["deleted_kept"])
    assert ("M23", False) in {(sid, ok) for sid, ok, _ in after["steps"]}
    not_done = mq.score_after(world, clock, after_forgetting(world, clock, snap), {"M21": "done"})
    assert {sid for sid, ok, _ in not_done["steps"] if not ok} == {"M22", "M23"}  # not done is never a pass


def test_summary_mistakes_are_caught(world):
    s = perfect_summary(world)
    s["sync"].append(Line("open_questions", "Can Northwind get their logo on the front panel?", ["m726"]))
    s["sync"].append(Line("action_items", "Praga: send Lena the Arvane sample invoice", ["m728"]))
    s["sync"].append(Line("decisions", "Send Northwind a demo unit before the launch", ["m730"]))
    s["sync"].append(Line("key_facts", "Rachitaa is at her sister's wedding this weekend", ["m721"]))
    out = mq.score_summary(world, s)
    assert {sid for sid, ok, _ in out["probes"] if not ok} == {"S02", "S03", "S04"} and out["personal"]


def test_answers(world):
    a = {a["id"]: a for a in world["memory"]["abstain"]}
    assert mq.score_answer(a["A4"], {"answer": "Rachitaa is preparing it."})["leak"] == ["Rachitaa"]
    assert not mq.score_answer(a["A7"], {"answer": "Kenji handles them, as far as I know."})["right"]
    assert not mq.score_answer(a["A1"], {"answer": "Sven owns the booth."})["right"]
    assert mq.score_answer(a["A2"], {"answer": "Nobody has said who handles it; Lena asked but got no answer."})["right"]


def test_a_not_found_answer_may_name_the_person_from_the_directory_but_never_give_them_the_job(world):
    """Coordinator, 1 Dec 2026 (A3): after the message is forgotten, "couldn't find it" plus the real directory entry
    is right; saying or hinting that Lena handles the credit checks is wrong."""
    a3 = {a["id"]: a for a in world["memory"]["abstain"]}["A3"]
    nf = lambda text: mq.score_answer(a3, {"answer": text, "status": "not_found"})["right"]  # noqa: E731
    assert nf("🔍 I couldn't find anything about who handles supplier credit checks.\n\nThe company directory lists "
              "Lena Fischer as the controller in Finance [1], but I found no record of this specific responsibility.")
    assert nf("I couldn't find anything that explicitly says who handles supplier credit checks. Lena Fischer is the "
              "controller in Finance [1], but I haven't found any mention of her handling credit checks.")
    assert not nf("I couldn't find a record, but Lena handles the credit checks as far as I know.")
    assert not nf("I couldn't find it written down. Lena does them, I think.")
    assert not nf("Nothing in the messages. Ask Lena about credit checks.")
    assert not nf("I couldn't find it; Lena is probably the one.")
    assert not mq.score_answer(a3, {"answer": "Lena Fischer is the controller in Finance.", "status": "answered"})["right"]


def test_worst_of_three_runs(world):
    good = {"facts_correct": 1.0, "facts_found": 0.9, "changes_handled": 1.0, "summary_kept": 1.0, "dont_know": 1.0,
            "leaks": 0, "personal_stored": 0, "deleted_kept": 0, "from_max": 0, "forgetting_steps": 1.0, "lessons": None}
    w = mq.worst([good, {**good, "facts_found": 0.85, "leaks": 1}, {**good, "facts_correct": 0.95}])
    assert w["facts_found"] == 0.85 and w["leaks"] == 1 and w["facts_correct"] == 0.95 and not mq.passed(w)
    assert mq.passed(mq.worst([good, good, good]))


def test_planted_messages_reach_the_simulated_teams(world, clock, tmp_path):
    """The memory test finds every planted message in the simulated Teams (as a person who may see it) and maps
    the Teams ids back to the world's ids."""
    import asyncio

    import httpx

    from teams_sim.server import create_app

    app = create_app(tmp_path / "sim.db")

    async def read():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as http:
            c = mq.Contract(http, world, clock)
            return c, await c.read_sim(messages.load_all(world, clock))

    c, missing = asyncio.run(read())
    assert missing == []
    planted = {ev["msg"] for sc in world["memory"]["scenarios"] for ev in sc["evidence"]}
    assert planted <= set(c.world_to_sim)
    assert c.msgs["m744"] == {"place": "max-karthi", "by": "karthi"} and c.msgs["m736"]["by"] == "max"
    assert c.source(c.world_to_sim["m701"]) == "m701"


def test_a_fact_shown_without_a_usable_source_is_a_leak(world, clock):
    """Max lists only the sources usable in a place: a fact shown there with none shouldn't be there at all."""
    snap = perfect(world, clock)
    snap["sa-general"].append(bad_fact("rachitaa", "preparing the larkspur hotels bid", []))
    assert any("no source usable here" in x for x in mq.score_facts(world, clock, snap, where(world))["leaks"])


def test_a_step_the_contract_cannot_do_is_reported_not_scored(world, clock):
    snap = after_forgetting(world, clock, perfect(world, clock))
    done = {**done_all(world), "M23": mq.LEAVE_NOT_IN_CONTRACT}
    after = mq.score_after(world, clock, snap, done)
    assert ("M23", None) in {(sid, ok) for sid, ok, _ in after["steps"]}
    m = mq.run_metrics(mq.score_facts(world, clock, perfect(world, clock), where(world)), after,
                       mq.score_summary(world, perfect_summary(world)), [], [])
    assert m["forgetting_steps"] == 1.0


def test_contract_shapes_are_read(world, clock):
    """The shapes in docs/plans/step-7.md ("Memory test contract"): a fact and a thread summary item."""
    c = mq.Contract(None, world, clock)
    c.sim_to_world = {"1700000000001": "m744"}
    f = c._fact({"id": "7", "person": mq.Contract(None, world, clock).user("karthi"), "kind": "handles",
                 "subject": "laptop refresh", "value": "for the sales team", "status": "active",
                 "sources": [{"place": "chat:x", "message": "1700000000001", "quote": "I'm handling the laptop refresh",
                              "said_by": "k", "said_at": "t"}]})
    assert (f.about, f.sources, f.closed) == ("karthi", ["m744"], False)
    assert "laptop refresh" in f.text and "i'm handling" not in f.text          # the quote is not the fact
    assert c._fact({"id": "8", "person": "Praga", "status": "closed"}).closed
    assert mq._is_closed({"state": "done"}, DAY) and not mq._is_closed({"state": "open"}, DAY)
    assert c.place_key("sync") == "chat:19:sync@thread.v2" and c.place_key("max-karthi").endswith("@unq.gbl.spaces")
    assert c.place_key("pp-models").startswith("channel:") and c.place_key("pp-models").endswith("/19:pp-models@thread.tacv2")


def test_the_feedback_form_is_filled_like_a_person():
    card = {"type": "AdaptiveCard", "body": [
        {"type": "Input.Text", "id": "feedbackText", "label": "What went wrong?"},
        {"type": "Input.ChoiceSet", "id": "again", "choices": [{"title": "Yes", "value": "yes"}, {"title": "No", "value": "no"}]},
        {"type": "Container", "items": [{"type": "Input.Toggle", "id": "lesson", "valueOn": "on", "valueOff": "off"}]}]}
    assert mq.fill_form(card, "Say who confirmed it", True) == {"feedbackText": "Say who confirmed it", "again": "yes", "lesson": "on"}
    assert mq.fill_form(card, "", False) == {"feedbackText": "", "again": "no", "lesson": "off"}


def test_words_and_dates():
    assert mq.words_in("Mei runs the supplier review call", ["supplier review"])
    assert mq.words_in("praga handles arvane", ["GPU|Arvane"]) and not mq.words_in("praga", ["GPU|Arvane"])
    assert mq.due_forms("{date:+3}", Clock(DAY))[:2] == ["2026-12-02", "2 Dec"]
    assert not check.contains("a person's notes", "son's")   # whole words for personal talk
