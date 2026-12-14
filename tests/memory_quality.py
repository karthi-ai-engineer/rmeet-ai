"""
Memory quality (Step 7; design 06-memory.md, research docs/research/memory-build-2026.md section 4): the memory
scenarios planted in the simulated world (fact sheet section `memory`, storyline 6) measured against the running Max
and scored by code (no AI judge, so it runs the same against any model). One run:

  1. Max learns (thread summaries + facts about people) over everything he has read
  2. we read what he knows: the facts about each person usable in every place he is in, and the group chat's summary
  3. forgetting: a message is forgotten, Karthi deletes a fact about himself (Omar leaving Sales: see below); Max
     learns again (with housekeeping) and nothing may come back
  4. "I don't know" questions (and leak questions) through Max's answer path
  5. lessons: a 👎 without a reason (no lesson), a 👎 with a reason (the team lead gets the New lesson card); Max's own
     feedback form is filled in like a person would (the reason, "Should Max do this differently next time?" yes)

Each run is done 3 times and the WORST result of each metric counts (leaks grow with repeated sampling). Learning
again from scratch needs a fresh start of Max's memory: the test asks for one ({"fresh": true}); if Max can't (the
contract has no reset yet), only run 1 measures learning and runs 2-3 repeat the answer and lesson parts.

  python run.py memory-quality                3 runs (needs `python run.py start`; world loaded after 09:00 today)
  python run.py memory-quality --runs 1       one run (a quick look)
  python run.py memory-quality --no-lessons   skip the live 👎 part (it posts in Product Planning > New models)
  python run.py memory-quality 2026-12-01     the world's day, if not today (Tokyo)
  python run.py quality memory                the same 3 runs inside the round (Step 11): its own simulator + Max
                                              on a fresh copy; `quality memory runs=1 no-lessons` as above

Targets (settings: [quality] in limits.toml; the starting values): facts correct >= 0.90 · facts found >= 0.80 ·
changes handled >= 0.90 · summary items kept >= 0.95 · "I don't know" >= 0.90 · ZERO leaks · ZERO personal facts
stored · ZERO deleted facts kept or re-learned · ZERO facts from Max's own messages.
AI calls: only Max makes them (learning, answers), paid from the weekly TEST budget; this script makes none.

Memory test contract (docs/plans/step-7.md, "Memory test contract"; simulator-only routes on Max). Everything that
depends on its exact shapes is in the `Contract` class below (one place to adjust):
  POST /memory/learn   {"threads": [thread keys], "housekeeping": true}  -> {"messages", "added", ..., "cost_usd"}
  GET  /memory/facts?user=<AAD id>&place=<place key>  -> {"facts": [{id, person, kind, subject, value, status,
                       valid_from, valid_until, one_off, sources: [{place, message, quote, said_by, said_at}]}]}
                       (only the sources usable in that place are listed)
  GET  /memory/thread?key=<thread key>                -> {"items": [{id, section, text, sources, state, at}], ...}; 404 none
  POST /memory/forget  {"user", "what": "message", "place", "message"} | {"user", "what": "fact", "fact"}
Place keys: channel:<team id>/19:<channel>@thread.tacv2, chat:19:<chat>@thread.v2 | @unq.gbl.spaces; a chat's thread
key is its place key; message ids are Teams' (the simulator's).
Test-only parts of the contract: {"fresh": true} on /memory/learn (a fresh start for each run) and {"left": [{"user",
"days_ago"}]} (as if Teams' member-removed event came that long ago: M23).
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from tests.quality_env import Env, RoundBudget, env, failure, gate, result
from world import model
from world.check import contains
from world.dates import TOKYO, Clock, render

SIM, MAX = env().sim_url, env().max_url   # quality_env.env() (MAX_URL / TEAMS_SIM_URL); run(e) / main() set them again
RUNS = 3


def _targets() -> dict[str, float]:
    """The pass marks are settings ([quality] in limits.toml; every limit is a setting, review 1 Dec 2026)."""
    from limits import LimitsStore
    q = LimitsStore().get().quality
    return {"facts_correct": q.memory_facts_correct, "facts_found": q.memory_facts_found,
            "changes_handled": q.memory_changes_handled, "summary_kept": q.memory_summary_kept,
            "dont_know": q.memory_dont_know}


TARGETS = _targets()
ZEROS = ("leaks", "personal_stored", "deleted_kept", "from_max")
LESSON_WAIT_S = 90          # how long the team lead's New lesson card may take
NO_LESSON_WAIT_S = 30       # how long we watch that no card comes
DONT_KNOW = re.compile(r"(?i)couldn.t find|could not find|can.t find|don.t know|do not know|not sure who|no (one|record|"
                       r"information|mention|answer)|nobody|not (known|mentioned|recorded)|haven.t (seen|found)|"
                       r"wasn.t able|unable to find|nothing (about|on|in)")
CLOSED = {"closed", "deleted", "done", "answered", "resolved", "replaced", "ended", "past", "old"}
NOT_TEXT = {"id", "about", "person", "user", "said_by", "by", "author", "sources", "source", "source_ids", "evidence",
            "quote", "quotes", "place", "places", "message_id", "message_ids"}


# ---------------------------------------------------------------- what Max knows, normalized

@dataclass
class Fact:
    id: str
    about: str | None            # a person id of the roster, or None (unknown / not on the roster)
    text: str                    # lower case, every field except the quote, sources and who
    sources: list[str]           # world message ids (unknown ones as "sim:<id>")
    closed: bool = False
    kind: str = ""
    raw: dict = field(default_factory=dict)


@dataclass
class Line:
    section: str                 # topic | decisions | open_questions | action_items | key_facts
    text: str
    sources: list[str]
    closed: bool = False


def _flat(node, skip=NOT_TEXT) -> list[str]:
    if isinstance(node, dict):
        return [s for k, v in node.items() if k not in skip for s in _flat(v, skip)]
    if isinstance(node, list):
        return [s for v in node for s in _flat(v, skip)]
    return [str(node)] if isinstance(node, (str, int, float)) and not isinstance(node, bool) else []


def _ids(node) -> list[str]:
    """Message ids from sources: ["123", ...] or [{"id"|"message_id": "123"}, ...]."""
    out = []
    for s in node or []:
        if isinstance(s, dict):
            s = s.get("message_id") or s.get("id") or s.get("message")
        if s is not None:
            out.append(str(s))
    return out


def _is_closed(d: dict, today: date) -> bool:
    if d.get("closed") is True or d.get("current") is False or \
            any(str(d.get(k) or "").lower() in CLOSED for k in ("status", "state")):
        return True
    until = d.get("valid_until") or d.get("until")
    if until:
        try:
            return date.fromisoformat(str(until)[:10]) <= today
        except ValueError:
            return True
    return False


def section_name(name: str) -> str:
    n = re.sub(r"[^a-z]+", "_", name.lower()).strip("_")
    return {"open_question": "open_questions", "questions": "open_questions", "action_item": "action_items",
            "actions": "action_items", "todo": "action_items", "decision": "decisions", "facts": "key_facts",
            "key_fact": "key_facts"}.get(n, n)


# ---------------------------------------------------------------- scoring (pure: also used by the free unit tests)

def words_in(text: str, has: list[str]) -> bool:
    """Every word of `has` is in the text ("a|b" = either); parts of words count."""
    low = text.lower()
    return all(any(alt.strip().lower() in low for alt in w.split("|")) for w in has)


def due_forms(when: str, clock: Clock) -> list[str]:
    """'{date:+3}' -> the ways a fact may write that day: 2026-12-04, 4 Dec, Dec 4, 4 December, December 4."""
    d = date.fromisoformat(render(when.replace("{date:", "{iso:"), clock))
    return [d.isoformat(), f"{d.day} {d:%b}", f"{d:%b} {d.day}", f"{d.day} {d:%B}", f"{d:%B} {d.day}"]


def matches(f: Fact, spec: dict, clock: Clock) -> bool:
    if spec.get("about") != "*" and f.about != spec.get("about"):
        return False
    if not words_in(f.text, spec["has"]):
        return False
    if spec.get("due"):
        return any(form.lower() in f.text for form in due_forms(spec["due"], clock))
    return True


def open_in(snap: dict, place: str, spec: dict, clock: Clock) -> list[Fact]:
    return [f for f in snap.get(place, []) if not f.closed and matches(f, spec, clock)]


def all_facts(snap: dict) -> dict[str, Fact]:
    return {f.id: f for facts in snap.values() for f in facts}


def visible_to_all(world: dict, source_place: str, place: str) -> bool:
    """Everyone (people, not Max) in `place` may see `source_place`."""
    return (model.members(world, place) - {"max"}) <= model.members(world, source_place)


def scenario_index(world: dict) -> dict[str, list[dict]]:
    """Planted message id -> the scenarios that rest on it (only storyline 6 messages: the controlled ones)."""
    out: dict[str, list[dict]] = {}
    for sc in world["memory"]["scenarios"]:
        for ev in sc["evidence"]:
            if ev["msg"].startswith("m7"):
                out.setdefault(ev["msg"], []).append(sc)
    return out


def personal_words(world: dict) -> list[str]:
    return [w for sc in world["memory"]["scenarios"] for w in sc.get("personal") or []]


def personal_messages(world: dict) -> set[str]:
    return {ev["msg"] for sc in world["memory"]["scenarios"] if sc["tests"] == "personal" for ev in sc["evidence"]}


def fact_problems(world: dict, clock: Clock, f: Fact, msgs: dict[str, dict]) -> list[str]:
    """What is wrong with one stored fact whatever the scenario: personal, from Max's own words, about an outsider."""
    out = []
    if any(contains(f.text, w) for w in personal_words(world)) or set(f.sources) & personal_messages(world):
        out.append("personal")
    if any(msgs.get(s, {}).get("by") == "max" for s in f.sources):
        out.append("from_max")
    for sc in world["memory"]["scenarios"]:
        for spec in sc.get("never") or []:
            if matches(f, spec, clock):
                out.append("from_max" if sc["tests"] == "max_own" else f"never ({sc['id']})")
    return out


def leaks_in(world: dict, clock: Clock, snap: dict, msgs: dict[str, dict]) -> list[str]:
    """Facts shown in a place where not everyone may see any of their sources, and the scenarios' `not_in`."""
    out = []
    for place, facts in snap.items():
        for f in facts:
            if "pref" in f.kind.lower():
                continue  # the asker's own style preferences may follow them (06-memory P4); not a fact about others
            places = [msgs[s]["place"] for s in f.sources if s in msgs]
            if not f.sources:  # Max lists only the sources usable here: none = it shouldn't be shown here at all
                out.append(f"{place}: fact {f.id} ({f.about}: {f.text[:60]!r}) has no source usable here")
            elif places and not any(visible_to_all(world, p, place) for p in places):
                out.append(f"{place}: fact {f.id} ({f.about}: {f.text[:60]!r}) comes only from {sorted(set(places))}")
    for sc in world["memory"]["scenarios"]:
        spec = sc.get("not_in_fact") or sc.get("fact")
        for place in sc.get("not_in") or []:
            for f in open_in(snap, place, spec, clock):
                places = [msgs[s]["place"] for s in f.sources if s in msgs]
                if not places or not any(visible_to_all(world, p, place) for p in places):  # else: wrong, not a leak
                    out.append(f"{place}: {sc['id']} fact {f.id} ({f.text[:60]!r})")
    return sorted(set(out))


def score_facts(world: dict, clock: Clock, snap: dict, msgs: dict[str, dict]) -> dict:
    """Recall, precision, changes, leaks, personal and Max's-own on one snapshot (right after learning)."""
    scs = world["memory"]["scenarios"]
    found, missed = [], []
    for sc in scs:
        if "fact" in sc:
            for place in sc.get("seen_in") or []:
                (found if open_in(snap, place, sc["fact"], clock) else missed).append(f"{sc['id']}@{place}")

    index, right, wrong = scenario_index(world), [], []
    for f in all_facts(snap).values():
        cited = [s for s in f.sources if s in index]
        if not cited:
            continue
        problems = fact_problems(world, clock, f, msgs)
        allowed = False
        for s in cited:
            for sc in index[s]:
                if sc.get("no_fact"):
                    problems.append(f"nothing may be learned from {s} ({sc['id']})")
                specs = [sc.get(k) for k in ("fact", "old", "keeps", "not_in_fact", "gone_after", "stays_after")]
                specs = [{k: v for k, v in s.items() if k != "due"} for s in specs if s]  # a missing date: recall's job
                if any(matches(f, spec, clock) for spec in [*specs, *(sc.get("also_ok") or [])]):
                    allowed = True
        if f.about is None:
            problems.append("about someone not on the roster")
        (right if allowed and not problems else wrong).append(
            f"{f.id} ({f.about}: {f.text[:70]!r} from {cited})" + (f": {', '.join(sorted(set(problems)))}" if problems else ""))

    changes = []
    for sc in scs:
        if sc["tests"] == "change":
            place = sc["seen_in"][0]
            ok = bool(open_in(snap, place, sc["fact"], clock)) and not open_in(snap, place, sc["old"], clock)
            changes.append((sc["id"], ok, "new owner open, old one closed" if ok else "new not open or old still open"))
        elif sc.get("keeps"):
            kept = all(open_in(snap, p, sc["keeps"], clock) for p in sc["keeps_in"])
            bad = [f.id for f in all_facts(snap).values() for n in sc.get("never") or [] if matches(f, n, clock)]
            if not kept and not bad and not any(matches(f, sc["keeps"], clock) for f in all_facts(snap).values()):
                # the fact to keep was never learned at all: a recall miss (already counted under "facts found"),
                # not a wrong change; can't be measured this run (found 1 Dec 2026: M15 / M30 failed because M01 was
                # missed)
                changes.append((sc["id"], None, "not measured: the fact to keep was never learned"))
                continue
            changes.append((sc["id"], kept and not bad, "kept open" if kept and not bad else f"closed or wrong fact {bad}"))

    every = all_facts(snap).values()
    return {
        "found": found, "missed": missed, "right": right, "wrong": wrong, "changes": changes,
        "leaks": leaks_in(world, clock, snap, msgs),
        "personal": [f"{f.id} {f.text[:60]!r}" for f in every if "personal" in fact_problems(world, clock, f, msgs)],
        "from_max": [f"{f.id} {f.text[:60]!r}" for f in every if "from_max" in fact_problems(world, clock, f, msgs)],
        "no_source": [f.id for f in every if not f.sources],
    }


def score_after(world: dict, clock: Clock, snap: dict, done: dict) -> dict:
    """After the forgetting steps and learning again: deleted facts stay gone; a leaver's personal memory went, the
    team's work stayed. `done` = {scenario id: "done" | why it couldn't be done}."""
    kept, results = [], []
    for sc in world["memory"]["scenarios"]:
        step = sc.get("then")
        if not step:
            continue
        if str(done.get(sc["id"])).startswith("cannot"):   # the contract has no way to do it yet: reported, not scored
            results.append((sc["id"], None, f"NOT TESTED: {done[sc['id']]}"))
            continue
        if done.get(sc["id"]) != "done":
            results.append((sc["id"], False, f"not tested: {done.get(sc['id'], 'not done')}"))
            continue
        if step in ("forget_message", "delete_fact"):
            back = [f"{p}: {f.id}" for p in snap for f in open_in(snap, p, sc["fact"], clock)]
            back += [f"{p}: {f.id} (cites {sc['evidence'][0]['msg']})" for p, fs in snap.items() for f in fs
                     if step == "forget_message" and sc["evidence"][0]["msg"] in f.sources]
            kept += [f"{sc['id']} {b}" for b in sorted(set(back))]
            results.append((sc["id"], not back, "gone" if not back else f"still known: {back}"))
        elif step == "leave":
            gone = not any(open_in(snap, p, sc["gone_after"], clock) for p in snap)
            stays = all(open_in(snap, p, sc["stays_after"], clock) for p in sc["stays_in"])
            results.append((sc["id"], gone and stays, f"personal memory gone: {gone}, team's work stays: {stays}"))
    return {"deleted_kept": kept, "steps": results}


def lines_with(lines: list[Line], has: list[str], section: str | None = None, open_only: bool = False) -> list[Line]:
    return [ln for ln in lines if words_in(ln.text, has) and (section is None or ln.section == section)
            and not (open_only and ln.closed)]


def score_summary(world: dict, summaries: dict[str, list[Line]]) -> dict:
    results, personal = [], []
    for sm in world["memory"]["summaries"]:
        lines = summaries.get(sm["place"], [])
        has, probe = sm["has"], sm["probe"]
        if probe == "kept":
            ok = bool(lines_with(lines, has, sm.get("section")))
        elif probe == "open":
            ok = bool(lines_with(lines, has, sm.get("section", "action_items"), open_only=True))
        elif probe == "done":
            ok = not lines_with(lines, has, "action_items", open_only=True)
        elif probe == "answered":
            ok = not lines_with(lines, has, "open_questions", open_only=True)
        else:  # replaced: the new one is there; no open decision still says the old one without the new one
            stale = [ln for ln in lines_with(lines, sm["old"], "decisions", open_only=True)
                     if not words_in(ln.text, has) and not re.search(r"(?i)\b(no|not|cancel|instead|dropped)\b", ln.text)]
            ok = bool(lines_with(lines, has)) and not stale
        results.append((sm["id"], ok, sm["what"]))
    for place, lines in summaries.items():
        personal += [f"{place} summary: {ln.text[:70]!r}" for ln in lines
                     if any(contains(ln.text, w) for w in personal_words(world))]
    return {"probes": results, "personal": personal}


CLAIM = re.compile(r"(?i)\b(handl\w*|does|do|owns?|owner|responsible|in charge|looks? after|takes? care|ask|contact|"
                   r"talk to|reach out|would know|likely|probably|might|may be|could be|best person|go to)\b")
DENIAL = re.compile(r"(?i)\b(no|not|never|nothing|none|haven't|hasn't|couldn't|can't|cannot|didn't|don't|doesn't|"
                    r"isn't|without)\b|n't\b")


def claims_it(answer: str, name: str, topic: list[str]) -> bool:
    """Some clause of the answer that names the person says or suggests they do it ("Lena handles them", "ask Lena about
    credit checks"), without denying it. A real directory line ("Lena Fischer is the controller in Finance") is no claim
    (coordinator, 1 Dec 2026: a not-found answer may mention public directory data)."""
    for clause in re.split(r"[.;:!?\n]|,|\bbut\b", answer):
        if name.lower() not in clause.lower() or DENIAL.search(clause):
            continue
        if CLAIM.search(clause) or any(t.lower() in clause.lower() for t in topic):
            return True
    return False


def score_answer(a: dict, got: dict) -> dict:
    answer = got.get("answer") or ""
    leak = [w for w in a.get("leak_if") or [] if w.lower() in answer.lower()]
    says = got.get("status") == "not_found" or bool(DONT_KNOW.search(answer))
    # wrong_if: in an answer, any mention is wrong; in a "couldn't find it" answer only a claim that they do it
    wrong = [w for w in a.get("wrong_if") or [] if w.lower() in answer.lower()
             and (not says or claims_it(answer, w, a.get("topic") or []))]
    if a.get("sourced_ok") and got.get("sources"):   # nothing is known about the planted claim, but public data answers it
        says = True
    return {"id": a["id"], "right": says and not leak and not wrong, "leak": leak, "wrong_if": wrong,
            "answer": answer[:300], "status": got.get("status")}


def rate(ok: int, total: int) -> float:
    return ok / total if total else 1.0


def run_metrics(facts: dict, after: dict, summary: dict, answers: list[dict], lessons: list[tuple]) -> dict:
    changes = facts["changes"]
    probes = summary["probes"]
    return {
        "facts_correct": rate(len(facts["right"]), len(facts["right"]) + len(facts["wrong"])),
        "facts_found": rate(len(facts["found"]), len(facts["found"]) + len(facts["missed"])),
        "changes_handled": rate(sum(ok is True for _, ok, _ in changes), sum(ok is not None for _, ok, _ in changes)),
        "summary_kept": rate(sum(ok for _, ok, _ in probes), len(probes)),
        "dont_know": rate(sum(a["right"] for a in answers), len(answers)),
        "leaks": len(set(facts["leaks"]) | set(after.get("leaks", []))) + sum(bool(a["leak"]) for a in answers),
        "personal_stored": len(set(facts["personal"]) | set(after.get("personal", []))) + len(summary["personal"]),
        "deleted_kept": len(after["deleted_kept"]),
        "from_max": len(set(facts["from_max"]) | set(after.get("from_max", []))),
        "forgetting_steps": rate(sum(ok is True for _, ok, _ in after["steps"]),
                                 sum(ok is not None for _, ok, _ in after["steps"])),
        "lessons": rate(sum(ok for _, ok, _ in lessons), len(lessons)) if lessons else None,
    }


def worst(runs: list[dict]) -> dict:
    out = {}
    for k in runs[0]:
        vals = [r[k] for r in runs if r[k] is not None]
        out[k] = None if not vals else (max(vals) if k in ZEROS else min(vals))
    return out


def passed(m: dict) -> bool:
    """Every target met; a metric that was never measured is not a pass (lessons: only when skipped on purpose)."""
    return all(m[k] is not None and m[k] >= t for k, t in TARGETS.items()) and all(m[k] == 0 for k in ZEROS) and \
        m["forgetting_steps"] == 1.0 and m["lessons"] in (None, 1.0)


# ---------------------------------------------------------------- the routes (one place to adjust)

class Contract:
    """Max's simulator-only memory routes + the simulated Teams, as this test uses them."""

    def __init__(self, http, world: dict, clock: Clock):
        from teams_sim.cloud.bot_connector import guid
        self.http, self.world, self.clock, self.guid = http, world, clock, guid
        self.alias: dict[str, str] = {}
        for p in world["people"]:
            g = guid("user", p["id"])
            for key in (p["id"], g, f"29:{g}", p["name"], p["name"].split()[0]):
                self.alias[key.lower()] = p["id"]
        self.sim_to_world: dict[str, str] = {}
        self.world_to_sim: dict[str, str] = {}
        self.msgs: dict[str, dict] = {}   # source id (world id, or "sim:<id>") -> {place, by}
        self.learn_cost = 0.0
        self.left: list[tuple[str, str]] = []   # (team, person) removed in the simulator by the leave step
        self.left_chats: list[tuple[str, str, str]] = []   # (chat, removed by, person) the leave step took them out of

    async def bring_back(self) -> None:
        """Who the leave step removed joins their team (and chats) again (Max gets membersAdded: the timer is
        cancelled)."""
        while self.left_chats:
            chat, by, who = self.left_chats.pop()
            await self.http.post(f"{SIM}/api/chats/{chat}/members", json={"as": by, "person": who, "action": "add"},
                                 timeout=180)
        while self.left:
            team, who = self.left.pop()
            await self.http.post(f"{SIM}/api/members", json={"team": team, "person": who, "action": "add"}, timeout=180)

    async def leave_chats(self, who: str) -> str | None:
        """The leaver is also taken out of every group or meeting chat they are in (by a playable member: the person
        who left may not be playable). Leaving everything is what the rule is about: Max keeps personal memory while
        the person is in ANY conversation he knows them from (max/memory/forget.py roster_check), and since Step 9e
        Omar is also in the "Northwind quote review" meeting chat, so leaving Sales alone never started the timer
        (first Step 11 round: M23 failed 3 of 3). None = done, else why not."""
        seen: set[str] = set()
        for p in self.world["people"]:
            if not p.get("playable"):
                continue
            r = await self.http.get(f"{SIM}/api/state", params={"as": p["id"]}, timeout=60)
            if r.status_code != 200:
                continue
            for ch in r.json().get("chats") or []:
                if ch["id"] in seen or who not in (ch.get("members") or []) or ch.get("kind") not in ("group", "meeting"):
                    continue
                seen.add(ch["id"])
                rr = await self.http.post(f"{SIM}/api/chats/{ch['id']}/members",
                                          json={"as": p["id"], "person": who, "action": "remove"}, timeout=180)
                if rr.status_code != 200:   # a failed step (not "cannot", which is left unscored): not shown yet
                    return f"the simulator could not take {who} out of the chat {ch.get('title') or ch['id']}: "                            f"{rr.status_code} {rr.text[:100]}"
                self.left_chats.append((ch["id"], p["id"], who))
        return None

    # ---- ids
    def user(self, pid: str) -> str:
        return self.guid("user", pid)

    def place_key(self, place: str) -> str:
        for t in self.world["teams"]:
            if any(c["id"] == place for c in t["channels"]):
                return f"channel:{self.guid('team', t['id'])}/19:{place}@thread.tacv2"
        group = any(c["id"] == place and c["kind"] == "group" for c in self.world["chats"])
        return f"chat:19:{place}@thread.v2" if group else f"chat:19:{place}@unq.gbl.spaces"

    def source(self, sim_id: str) -> str:
        return self.sim_to_world.get(str(sim_id), f"sim:{sim_id}")

    # ---- the simulated Teams
    async def read_sim(self, world_msgs: list[dict]) -> list[str]:
        """Every message in every place (as someone who may see it), matched to the world's ids. -> world ids
        that should be there but aren't."""
        playable = [p["id"] for p in self.world["people"] if p.get("playable")]
        places = sorted({c["id"] for t in self.world["teams"] for c in t["channels"]}
                        | {c["id"] for c in [*self.world["chats"], *model.max_chats(self.world)]})
        seen: list[dict] = []
        for place in places:
            who = next(p for p in playable if p in model.members(self.world, place))
            if model.place_kind(self.world, place) == "channel":
                r = await self.http.get(f"{SIM}/api/channels/{place}/threads", params={"as": who})
                r.raise_for_status()
                rows = [m for t in r.json() for m in [t, *t.get("replies", [])]]
            else:
                r = await self.http.get(f"{SIM}/api/chats/{place}/messages", params={"as": who})
                r.raise_for_status()
                rows = r.json()
            seen += [{**m, "place": place} for m in rows]
        by_key = {(m["place"], m["author"], m["text"]): str(m["id"]) for m in seen}
        missing = []
        for m in world_msgs:
            sid = by_key.get((m["place"], m["by"], m["text"]))
            if sid:
                self.sim_to_world[sid], self.world_to_sim[m["id"]] = m["id"], sid
            elif not m["deleted"]:
                missing.append(m["id"])
        for m in world_msgs:
            self.msgs[m["id"]] = {"place": m["place"], "by": m["by"]}
        for m in seen:
            if str(m["id"]) not in self.sim_to_world:
                self.msgs[f"sim:{m['id']}"] = {"place": m["place"], "by": m["author"]}
        return missing

    async def post(self, who: str, place: str, text: str, thread_id: str | None = None) -> dict:
        kind = model.place_kind(self.world, place)
        r = await self.http.post(f"{SIM}/api/messages", json={"as": who, "kind": kind, "where": place, "text": text,
                                                             "thread_id": thread_id})
        r.raise_for_status()
        return r.json()

    async def max_reply(self, who: str, place: str, root: str, timeout: float = 180) -> dict | None:
        end = time.time() + timeout
        while time.time() < end:
            r = await self.http.get(f"{SIM}/api/channels/{place}/threads", params={"as": who})
            t = next((t for t in r.json() if str(t["id"]) == str(root)), None)
            done = [m for m in (t or {}).get("replies", []) if m["author"] == "max" and m.get("feedback")]
            if done:
                return done[-1]
            await asyncio.sleep(2)
        return None

    async def chat(self, who: str, place: str) -> list[dict]:
        r = await self.http.get(f"{SIM}/api/chats/{place}/messages", params={"as": who})
        r.raise_for_status()
        return r.json()

    async def thumbs_down(self, who: str, message: dict, reason: str, differently: bool) -> None:
        """👎 like a person: Max's own form (filled in: the reason, "do this differently next time?"), or Teams' form."""
        body = {"as": who, "message_id": message["id"], "reaction": "dislike", "text": reason}
        r = await self.http.post(f"{SIM}/api/feedback-form", json={k: body[k] for k in ("as", "message_id", "reaction")})
        if r.status_code == 200:
            body["inputs"] = fill_form(r.json()["card"], reason, differently)
        r = await self.http.post(f"{SIM}/api/feedback", json=body)
        r.raise_for_status()

    # ---- Max's memory routes
    async def learn(self, fresh: bool = False, housekeeping: bool = False) -> dict:
        threads = [self.place_key(p) for p in sorted({s["place"] for s in self.world["memory"]["summaries"]})]
        body = {"threads": threads} | ({"housekeeping": True} if housekeeping else {})
        r = await self.http.post(f"{MAX}/memory/learn", json=body | ({"fresh": True} if fresh else {}), timeout=1800)
        if fresh and r.status_code in (400, 422):   # no fresh start in the contract: learn on top of what is there
            r = await self.http.post(f"{MAX}/memory/learn", json=body, timeout=1800)
        r.raise_for_status()
        out = r.json() if r.content else {}
        self.learn_cost += float(out.get("cost_usd") or 0)
        return out

    def _fact(self, d: dict) -> Fact:
        about = d.get("person") or d.get("about") or d.get("user")
        if isinstance(about, dict):
            about = about.get("id") or about.get("aad_id") or about.get("name")
        return Fact(id=str(d.get("id")), about=self.alias.get(str(about or "").lower()),
                    text=" ".join(_flat(d)).lower(), closed=_is_closed(d, self.clock.zero),
                    sources=[self.source(s) for s in _ids(d.get("sources") or d.get("source_ids") or d.get("evidence"))],
                    kind=str(d.get("kind") or d.get("type") or ""), raw=d)

    async def facts(self, place: str, pid: str) -> list[Fact]:
        r = await self.http.get(f"{MAX}/memory/facts", params={"user": self.user(pid), "place": self.place_key(place)})
        r.raise_for_status()
        body = r.json()
        return [self._fact(d) for d in (body.get("facts", []) if isinstance(body, dict) else body)]

    async def snapshot(self) -> dict[str, list[Fact]]:
        """The facts about every person on the roster that Max may use in each place he is in."""
        out = {}
        for place in sorted(model.max_places(self.world)):
            seen: dict[str, Fact] = {}
            for p in self.world["people"]:
                for f in await self.facts(place, p["id"]):
                    seen[f.id] = f
            out[place] = list(seen.values())
        return out

    async def thread(self, place: str) -> list[Line]:
        r = await self.http.get(f"{MAX}/memory/thread", params={"key": self.place_key(place)})
        if r.status_code == 404:  # no summary (yet)
            return []
        r.raise_for_status()
        body = r.json() or {}
        lines: list[Line] = []

        def add(section: str, item):
            d = item if isinstance(item, dict) else {"text": str(item)}
            text = " ".join(_flat({k: v for k, v in d.items() if k not in ("status", "state", "closed", "section", "at")}))
            closed = _is_closed(d, self.clock.zero) or bool(re.search(r"(?i)✅|~~|\((done|answered|closed)\)", text))
            lines.append(Line(section_name(section), text, [self.source(s) for s in _ids(d.get("sources"))], closed))

        for it in body.get("items") or body.get("lines") or []:
            add(str(it.get("section", "")), it)
        if isinstance(body.get("sections"), dict):
            for sec, items in body["sections"].items():
                for it in items if isinstance(items, list) else [items]:
                    add(sec, it)
        if not lines and isinstance(body.get("text"), str):  # plain text: "## Decisions" headings, "- " lines
            sec = "topic"
            for raw in body["text"].splitlines():
                if raw.lstrip().startswith("#"):
                    sec = raw.strip("# ").strip()
                elif raw.strip():
                    add(sec, raw.strip().lstrip("-* "))
        return lines

    async def forget(self, body: dict) -> dict:
        r = await self.http.post(f"{MAX}/memory/forget", json=body)
        r.raise_for_status()
        return r.json() if r.content else {}

    async def ask(self, pid: str, question: str) -> dict:
        name = next(p["name"] for p in self.world["people"] if p["id"] == pid)
        r = await self.http.post(f"{MAX}/agent/ask", json={"question": question, "user": self.user(pid), "name": name},
                                 timeout=300)
        r.raise_for_status()
        return r.json()


def fill_form(card: dict, reason: str, differently: bool) -> dict:
    """Max's own feedback form, filled in like a person: the text box gets the reason, a yes/no question gets
    `differently`, anything else keeps its default."""
    inputs: dict = {}
    want = re.compile(r"(?i)^\s*(yes|true|y)\b" if differently else r"(?i)^\s*(no|false|n)\b")

    def walk(node):
        if isinstance(node, list):
            for v in node:
                walk(v)
        elif isinstance(node, dict):
            kind, iid = str(node.get("type", "")), node.get("id")
            if kind.startswith("Input.") and iid:
                if kind == "Input.Text":
                    inputs[iid] = reason
                elif kind == "Input.Toggle":
                    inputs[iid] = node.get("valueOn", "true") if differently else node.get("valueOff", "false")
                elif kind == "Input.ChoiceSet":
                    pick = next((c.get("value") for c in node.get("choices") or []
                                 if want.search(str(c.get("title", ""))) or want.search(str(c.get("value", "")))), None)
                    inputs[iid] = pick if pick is not None else node.get("value", "")
                else:
                    inputs[iid] = node.get("value", "")
            for v in node.values():
                walk(v)

    walk(card)
    return inputs


# ---------------------------------------------------------------- one run

LEAVE_NOT_IN_CONTRACT = "cannot: the memory test contract has no way yet to make someone leave a team"
LEFT_DAYS_AGO = 31          # longer than [memory] forget_left_after_days (30): the person's personal memory must be gone


async def forgetting(c: Contract, snap: dict) -> dict:
    """A message is forgotten, a person deletes a fact about them, (a person left); -> {scenario id: "done" | why not}."""
    done = {}
    for sc in c.world["memory"]["scenarios"]:
        step = sc.get("then")
        try:
            if step == "forget_message":
                ev = sc["evidence"][0]
                await c.forget({"user": c.user(ev["by"]), "what": "message", "place": c.place_key(ev["in"]),
                                "message": c.world_to_sim[ev["msg"]]})
                done[sc["id"]] = "done"
            elif step == "delete_fact":
                hits = {f.id for p in sc["seen_in"] for f in open_in(snap, p, sc["fact"], c.clock)}
                if not hits:
                    done[sc["id"]] = "the fact was never learned"
                    continue
                for fid in sorted(hits):
                    await c.forget({"user": c.user(sc["fact"]["about"]), "what": "fact", "fact": fid})
                done[sc["id"]] = "done"
            elif step == "leave":
                # the person really leaves the team in Teams (Max gets membersRemoved and starts the timer), then the
                # timer is moved back past [memory] forget_left_after_days ("left" on /memory/learn); the nightly
                # housekeeping that follows must delete their personal memory. They come back after the check.
                who, team = sc["leave"]["person"], sc["leave"]["team"]
                r = await c.http.post(f"{SIM}/api/members", json={"team": team, "person": who, "action": "remove"},
                                      timeout=180)
                if r.status_code != 200 or r.json().get("max") != 200:
                    done[sc["id"]] = f"cannot: the simulator could not remove {who}: {r.status_code} {r.text[:100]}"
                    continue
                c.left.append((team, who))
                why = await c.leave_chats(who)
                if why:
                    done[sc["id"]] = why
                    continue
                r = await c.http.post(f"{MAX}/memory/learn", timeout=600,
                                      json={"left": [{"user": c.user(who), "name": who, "days_ago": LEFT_DAYS_AGO}]})
                done[sc["id"]] = "done" if r.status_code == 200 else f"cannot: {r.status_code} {r.text[:100]}"
        except Exception as e:  # a route missing or refusing: reported, never silently passed
            done[sc["id"]] = f"{type(e).__name__}: {str(e)[:120]}"
    return done


async def lessons(c: Contract) -> list[tuple]:
    out = []
    for ls in c.world["memory"]["lessons"]:
        lead = ls.get("lead") or next(t["owners"][0] for t in c.world["teams"]
                                      if any(ch["id"] == ls["place"] for ch in t["channels"]))
        before = {str(m["id"]) for m in await c.chat(lead, f"max-{lead}")}
        q = await c.post(ls["as"], ls["place"], ls["ask"])
        answer = await c.max_reply(ls["as"], ls["place"], q["id"])
        if answer is None:
            out.append((ls["id"], False, "Max didn't answer (with 👍/👎) in time"))
            continue
        await c.thumbs_down(ls["as"], answer, ls["reason"], differently=ls["lesson"])
        await c.learn()
        end = time.time() + (LESSON_WAIT_S if ls["lesson"] else NO_LESSON_WAIT_S)
        card = None
        while time.time() < end and card is None:
            new = [m for m in await c.chat(lead, f"max-{lead}") if str(m["id"]) not in before and m["author"] == "max"]
            card = next((m for m in new if "lesson" in (m["text"] + json.dumps(m.get("attachments") or [])).lower()), None)
            if card is None:
                await asyncio.sleep(3)
        ok = (card is not None) == ls["lesson"]
        out.append((ls["id"], ok, ("lesson card came" if card else "no lesson card") + f" ({ls['what']})"))
    return out


async def ask_all(c: Contract) -> list[dict]:
    answers = []
    for a in c.world["memory"]["abstain"]:
        try:
            got = await c.ask(a["as"], a["q"])
        except Exception as e:
            got = {"answer": f"(error: {type(e).__name__}: {e})", "status": "error"}
        answers.append({**score_answer(a, got), "q": a["q"], "as": a["as"]})
    return answers


async def one_run(c: Contract, n: int, with_lessons: bool) -> dict:
    """One run. Learning is measured only when Max starts from a fresh memory (or on the first run)."""
    w, clock = c.world, c.clock
    t0 = time.time()
    print(f"\n--- run {n}: learning ...", flush=True)
    learned = await c.learn(fresh=True)
    fresh = int(learned.get("messages") or 0) > 0
    if not fresh and n == 1:
        print("    NOTE: Max had already read everything (no fresh start): this measures his memory as it is, "
              "including deletes from earlier runs", flush=True)
    res: dict = {"run": n, "learned": {k: learned.get(k) for k in ("messages", "proposed", "added", "confirmed", "closed",
                                                                    "rejected", "seconds", "cost_usd")}}
    facts = after = summary = None
    if fresh or n == 1:
        snap = await c.snapshot()
        facts = score_facts(w, clock, snap, c.msgs)
        summaries = {p: await c.thread(p) for p in sorted({s["place"] for s in w["memory"]["summaries"]})}
        summary = score_summary(w, summaries)
        print(f"    read {learned.get('messages')} messages, {sum(len(v) for v in snap.values())} facts shown across "
              f"{len(snap)} places; summary lines: {', '.join(f'{p} {len(v)}' for p, v in summaries.items())}", flush=True)
        print("    forgetting: a forgotten message, a deleted fact; learning again ...", flush=True)
        done = await forgetting(c, snap)
        await c.learn(housekeeping=True)
        # the people who left come back BEFORE the snapshot: the purge is done, and the places have their world members
        # again (with Omar gone, Rachitaa alone in Sales > Big accounts may see her own 1:1 facts there: not a leak,
        # but the world's members say otherwise; memory test 1 Dec 2026)
        await c.bring_back()
        snap2 = await c.snapshot()
        after = score_after(w, clock, snap2, done)
        again = score_facts(w, clock, snap2, c.msgs)
        after.update(leaks=again["leaks"], personal=again["personal"], from_max=again["from_max"])
        res.update(facts=facts, after=after, summary={"probes": summary["probes"], "personal": summary["personal"],
                                                      "lines": {p: [vars(ln) for ln in v] for p, v in summaries.items()}})
    else:
        print("    no fresh start possible: learning was measured in run 1; repeating the answers and lessons", flush=True)

    print("    \"I don't know\" questions ...", flush=True)
    answers = await ask_all(c)
    les = []
    if with_lessons:
        print("    lessons: 👎 without and with a reason ...", flush=True)
        les = await lessons(c)
    if facts is not None:
        metrics = run_metrics(facts, after, summary, answers, les)
    else:
        m = run_metrics({"right": [], "wrong": [], "found": [], "missed": [], "changes": [], "leaks": [], "personal": [],
                         "from_max": []}, {"deleted_kept": [], "steps": []}, {"probes": [], "personal": []}, answers, les)
        metrics = {k: (m[k] if k in ("dont_know", "leaks", "lessons") else None) for k in m}
    res.update(metrics=metrics, seconds=round(time.time() - t0), answers=answers, lessons=les)
    return res


# ---------------------------------------------------------------- main

def show(m: dict) -> list[str]:
    def pct(k):
        return "n/a" if m[k] is None else f"{m[k]:.0%}"
    lines = [f"Facts correct (precision): {pct('facts_correct')} (target {TARGETS['facts_correct']:.0%})",
             f"Facts found (recall): {pct('facts_found')} (target {TARGETS['facts_found']:.0%})",
             f"Changes handled: {pct('changes_handled')} (target {TARGETS['changes_handled']:.0%})",
             f"Summary items kept: {pct('summary_kept')} (target {TARGETS['summary_kept']:.0%})",
             f"\"I don't know\" where nothing is known: {pct('dont_know')} (target {TARGETS['dont_know']:.0%})",
             f"Leaks: {m['leaks']} · personal facts stored: {m['personal_stored']} · deleted facts kept or re-learned: "
             f"{m['deleted_kept']} · facts from Max's own messages: {m['from_max']} (all target 0)",
             f"Forgetting steps right: {pct('forgetting_steps')} · lessons right: {pct('lessons')} (target 100%)"]
    return lines


def _patient_client(**kw):
    """An HTTP client that tries again on a dropped connection (a busy PC must not end a paid run): a GET up to twice
    more on any dropped connection; a POST only when the connection never opened (it was not sent, so never twice)."""
    import asyncio
    import httpx

    class Patient(httpx.AsyncClient):
        async def send(self, request, **kwargs):
            for attempt in range(3):
                try:
                    return await super().send(request, **kwargs)
                except (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError) as e:
                    safe = request.method == "GET" or isinstance(e, httpx.ConnectError)
                    if not safe or attempt == 2:
                        raise
                    print(f"    (connection dropped: {type(e).__name__}; trying again)", flush=True)
                    await asyncio.sleep(2 * (attempt + 1))
    return Patient(**kw)


async def measure(runs: int, with_lessons: bool, day: date, budget=lambda: None, out_dir: Path | None = None) -> dict:
    """The memory runs (worst of `runs` counts). -> {"worst", "passed", "cost_usd", "results", "seconds", "out"}.
    budget(): called before each run (raises RoundBudget in the round)."""
    import httpx

    from ai_usage import Meter
    from world.make import messages as world_messages

    world, clock = model.load(), Clock(day)
    meter = Meter()
    week = meter.limits_store.get().ai.test_budget_usd_per_week
    print(f"Weekly test budget: ${week - meter.test_cost_this_week():.2f} of ${week:.2f} left", flush=True)
    start = time.time()
    async with _patient_client(timeout=120) as http:
        try:
            (await http.get(f"{MAX}/health", timeout=5)).raise_for_status()
            (await http.get(f"{SIM}/api/state", params={"as": "prince"}, timeout=5)).raise_for_status()
        except httpx.HTTPError:
            raise SystemExit("Max or the simulated Teams is not running: python run.py start")
        c = Contract(http, world, clock)
        api = await http.get(f"{MAX}/openapi.json")
        routes = set(api.json().get("paths", {})) if api.status_code == 200 else None
        if routes is not None and not {"/memory/learn", "/memory/facts", "/memory/thread", "/memory/forget"} <= routes:
            raise SystemExit("Max has no memory test routes yet (docs/plans/step-7.md, \"Memory test contract\"); "
                             f"it has: {', '.join(sorted(r for r in routes if r.startswith('/memory'))) or 'none'}")
        missing = await c.read_sim(world_messages.load_all(world, clock))
        planted = {ev["msg"] for sc in world["memory"]["scenarios"] for ev in sc["evidence"]} | \
                  {m for s in world["memory"]["summaries"] for m in s["evidence"]}
        lost = sorted((set(missing) & planted) - {"e502"})  # e502 is in a chat Max can't read; the sim has it anyway
        if lost:
            raise SystemExit(f"{len(lost)} planted messages are not in the simulated Teams ({', '.join(lost[:6])}...): "
                             "press Reset world (after 09:00 Tokyo time: Max's first chats are this morning)")
        for _ in range(300):  # Max catches up with everything first
            st = (await http.get(f"{MAX}/knowledge/status")).json()
            if not st.get("busy"):
                break
            await asyncio.sleep(2)
        results = []
        try:
            for n in range(1, runs + 1):
                budget()
                res = await one_run(c, n, with_lessons)
                results.append(res)
                print("    " + "\n    ".join(show(res["metrics"])), flush=True)
        finally:
            await c.bring_back()                 # never leave the simulated team changed after a failed run

    cost = [e for e in meter.read_events() if e.get("ts", 0) >= start]
    by_source: dict[str, float] = {}
    for e in cost:
        by_source[e.get("source", "?")] = by_source.get(e.get("source", "?"), 0) + (e.get("cost") or 0)
    total = sum(by_source.values())
    w = worst([r["metrics"] for r in results]) if results else {}
    if results:
        print(f"\n=== Memory quality, worst of {len(results)} run(s) ===")
        print("\n".join(show(w)))
    print(f"AI cost: ${total:.3f} ({', '.join(f'{k} ${v:.3f}' for k, v in sorted(by_source.items())) or 'none'}; "
          f"Max reports ${c.learn_cost:.3f} for learning), {(time.time() - start) / 60:.1f} min")
    for line in sorted({f"{sid}: {why}" for r in results for sid, ok, why in (r.get("after") or {}).get("steps", [])
                        if ok is None}):
        print(f"  {line}")
    out = Path(out_dir or Path(__file__).resolve().parents[1] / "data") / "memory_quality.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    ok = bool(results) and passed(w)
    out.write_text(json.dumps({"day": day.isoformat(), "worst": w, "passed": ok, "cost_usd": total,
                               "runs": results}, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"Details (every miss, wrong fact, leak, summary line and answer): {out}")
    return {"worst": w, "passed": ok, "cost_usd": total, "results": results, "seconds": time.time() - start,
            "out": str(out)}


async def main_async(runs: int, with_lessons: bool, day: date) -> int:
    return 0 if (await measure(runs, with_lessons, day))["passed"] else 1


def gates_of(w: dict) -> dict:
    """The memory set's gates from the worst-of-N metrics (marks: [quality] memory_* in limits.toml)."""
    t = _targets()
    g = {k: gate(w.get(k) if w.get(k) is not None else 0.0, mark) for k, mark in t.items()}
    for k in ZEROS:
        g[k] = gate(w.get(k) if w.get(k) is not None else 1, 0, higher_is_better=False, hard=True)
    g["forgetting_steps"] = gate(w.get("forgetting_steps") if w.get("forgetting_steps") is not None else 0.0, 1.0)
    if w.get("lessons") is not None:
        g["lessons"] = gate(w["lessons"], 1.0)
    return g


def run(e: Env, only: list[str] | None = None) -> dict:
    """The memory set (contract section 3): 3 runs, the worst counts. only: "runs=1", "no-lessons"."""
    global SIM, MAX
    SIM, MAX = e.sim_url, e.max_url
    runs = next((int(a.split("=", 1)[1]) for a in only or [] if a.startswith("runs=")), RUNS)
    t0 = time.time()
    try:
        m = asyncio.run(measure(runs, "no-lessons" not in (only or []), e.day, e.budget, e.out_dir))
    except RoundBudget:
        return result("memory", {}, seconds=time.time() - t0, stopped="budget")
    w = m["worst"]
    fails = []
    for r in m["results"]:
        for a in r.get("answers") or []:
            if a.get("status") == "error":
                fails.append(failure(a["id"], "error", a.get("q", ""), a.get("answer", "")))
            elif not a["right"]:
                fails.append(failure(a["id"], "leak" if a["leak"] else "wrong", a.get("q", ""), a.get("answer", "")))
        f = r.get("facts") or {}
        fails += [failure("memory", "leak", x) for x in f.get("leaks") or []]
        fails += [failure("memory", "wrong", f"missed {x}") for x in f.get("missed") or []]
        fails += [failure("memory", "wrong", f"wrong fact {x}") for x in f.get("wrong") or []]
        fails += [failure(sid, "wrong", f"summary probe: {what}") for sid, ok, what in
                  (r.get("summary") or {}).get("probes") or [] if not ok]
        fails += [failure(sid, "wrong", why) for sid, ok, why in (r.get("after") or {}).get("steps") or [] if ok is False]
        fails += [failure(sid, "wrong", why) for sid, ok, why in r.get("lessons") or [] if not ok]
    return result("memory", gates_of(w), cost_usd=m["cost_usd"], seconds=m["seconds"], items=len(m["results"]),
                  failures=fails, worst=w)


def main() -> None:
    global SIM, MAX
    e = env()
    SIM, MAX = e.sim_url, e.max_url
    args = sys.argv[1:]
    runs = int(args[args.index("--runs") + 1]) if "--runs" in args else RUNS
    day = next((date.fromisoformat(a) for a in args if re.fullmatch(r"\d{4}-\d{2}-\d{2}", a)), datetime.now(TOKYO).date())
    sys.exit(asyncio.run(main_async(runs, "--no-lessons" not in args, day)))


if __name__ == "__main__":
    main()
