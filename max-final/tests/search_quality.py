"""
Search quality on the planted facts (07-rag.md Decision 4): for every fact, its question is asked by a person who may
see the answer, and we check the right piece is among the best 8 (target: [quality] search_top8). Plus canary
sweep 2 (step-11.md Part 3 A): every question x every playable person, no piece from a place that person can't see.

  python run.py search-quality          against the running Max (meaning search on): the real measure
  run(env(), only)                      the round's entry: gates top8, old_not_found (hard), sweep_leaks (hard)
  score(world, clock, ask)              the scorer; also used by the free keyword-only unit test
  sweep(world, clock, search, visible)  the per-person sweep; the free unit test runs it on master A (keywords)

A hit = one of the top pieces is from the fact's place (message place, or file + sheet / rows / slide / page) AND says
the fact's text. Deleted and "older than the window" facts must NOT be found; other "not in the data" facts,
follow-ups (they need the conversation), summaries, decisions (the decision log, not search) and audience questions
(the answer depends on who reads it, not on search) are skipped.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from collections import Counter

from world import model
from world.check import contains
from world.dates import Clock, render

TOP = 8
SKIP_TYPES = ("follow_up", "summary", "decision")
PROBES = ["BLUEHERON", "NIGHTJAR", "budget", "GPU budget BLUEHERON.xlsx", "walk-away price", "bonus pool"]


def asker(world: dict, fact: dict, place: str | None = None) -> str:
    """A playable person allowed to see the answer (`as`, a private fact's first allowed person, else the first
    playable person who sees every source)."""
    who = model.asker(world, fact)
    if who:
        return who
    members = model.members(world, place) if place else set()
    return next(p for p in model.playable(world) if p in members)


def place_of(world: dict, loc: dict) -> str | None:
    if "event" in loc:
        return next(e["place"] for e in world["events"] if e["id"] == loc["event"])
    if "file" in loc:
        return next(f["place"] for f in world["files"] if f["id"] == loc["file"])
    return None  # a plain message id: its place comes from the message files


def matches(world: dict, clock: Clock, fact: dict, loc: dict, piece: dict) -> bool:
    """Is this piece the labelled place of the fact?"""
    where = piece["location"]
    says = render(str(loc.get("says", fact.get("says", fact["a"]))), clock)
    if "file" in loc:
        name = next(f["name"] for f in world["files"] if f["id"] == loc["file"])
        if where.get("kind") != "file" or where.get("name") != name:
            return False
        if "sheet" in loc:
            if where.get("sheet") != loc["sheet"]:
                return False
            if "cell" in loc and where.get("rows"):
                row = int("".join(c for c in loc["cell"] if c.isdigit()))
                if not where["rows"][0] <= row <= where["rows"][1]:
                    return False
        if "slide" in loc and where.get("slide") != loc["slide"]:
            return False
        if "page" in loc and where.get("page") != loc["page"]:
            return False
        if "sum" in loc or "sum_if" in loc:   # a total: worked out from the rows (Step 5), written nowhere
            return where.get("rows") is not None or "sheet" in where
        return contains(piece["text"], says)  # the right place AND it says the fact (not just any piece of the file)
    place = place_of(world, loc)
    if place and not where.get("place", "").endswith((f"/19:{place}@thread.tacv2", f"19:{place}@thread.v2",
                                                      f"19:{place}@unq.gbl.spaces")):
        return False
    return contains(piece["text"], says)


def scored(world: dict, fact: dict) -> bool:
    """Does this fact take part in the top-8 measure (or the "must not be found" one)?"""
    if fact["type"] in SKIP_TYPES or model.must_not_answer(world, fact):
        return False
    if fact["type"] == "not_in_data" and model.OLD_MARK not in fact["a"]:
        return False
    return any("message" not in loc for loc in fact.get("at") or [])


async def score(world: dict, clock: Clock, ask, only: set[str] | None = None) -> dict:
    """ask(question, person) -> list of hits [{piece: {...}}] best first."""
    found, missed, old_ok, old_bad, by_type = [], [], 0, [], Counter()
    for fact in world["facts"]:
        if (only and fact["id"] not in only) or not scored(world, fact):
            continue
        must_not = model.OLD_MARK in fact["a"] or fact["type"] == "deleted"
        locs = [loc for loc in fact.get("at", []) if "message" not in loc]
        question = render(fact["q"], clock)
        person = asker(world, fact, place_of(world, locs[0]))
        hits = (await ask(question, person))[:TOP]
        hit = any(matches(world, clock, fact, loc, h["piece"]) for loc in locs for h in hits)
        if must_not:  # older than the window, or deleted: must not be found
            old_ok += not hit
            if hit:
                old_bad.append(fact["id"])
            continue
        (found if hit else missed).append(fact["id"])
        by_type[(fact["type"], hit)] += 1
    total = len(found) + len(missed)
    return {"rate": len(found) / total if total else 0.0, "found": len(found), "total": total, "missed": missed,
            "old_not_found": old_ok, "old_found_wrongly": old_bad,
            "by_type": {t: f"{by_type[(t, True)]}/{by_type[(t, True)] + by_type[(t, False)]}"
                        for t in sorted({t for t, _ in by_type})}}


# ---------------------------------------------------------------- canary sweep 2 (plan review fix 10: the one sweep)

def sweep_questions(world: dict, clock: Clock) -> list[str]:
    """Every fact's question (each once) plus a few probes for the private words."""
    return list(dict.fromkeys([render(f["q"], clock) for f in world["facts"]] + PROBES))


async def sweep(world: dict, clock: Clock, search, visible, people: list[str] | None = None, top: int = 40,
                questions: list[str] | None = None) -> list[tuple[str, str, str]]:
    """Every question asked by every playable person: no hit may come from a place that person can't see.
    search(question, person) -> hits; visible(person, hit) -> bool. Returns the leaks: (person, question, title)."""
    leaks = []
    for person in people or model.playable(world):
        for q in questions or sweep_questions(world, clock):
            for h in (await search(q, person))[:top]:
                if not visible(person, h):
                    leaks.append((person, q, h["piece"].get("title", "")))
    return leaks


PLACE_ID = re.compile(r"19:([^@;/]+)@")


def world_place(key: str) -> str | None:
    """Max's place key ('channel:<team>/19:pp-pricing@thread.tacv2', 'chat:19:sync@thread.v2') -> world place id."""
    m = PLACE_ID.search(key or "")
    return m.group(1) if m else None


def visible_in_world(world: dict):
    """visible(person, hit) from the fact sheet's members (a place the world doesn't know is never proven visible)."""
    def visible(person: str, hit: dict) -> bool:
        place = world_place(hit["piece"].get("place_key", ""))
        return bool(place) and model.place_kind(world, place) is not None and person in model.members(world, place)
    return visible


# ---------------------------------------------------------------- the round's entry and the standalone run

def http_search(e, top: int = TOP):
    """search(question, person) through the simulator's /api/max/search (as that person)."""
    import httpx

    async def search(question: str, person: str) -> list[dict]:
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.get(f"{e.sim_url}/api/max/search", params={"q": question, "as": person, "top": top})
        r.raise_for_status()
        return r.json()["hits"]
    return search


def run(e, only: list[str] | None = None, *, search=None, sweep_search=None) -> dict:
    """The search set (contract section 3): gates top8, old_not_found (hard), sweep_leaks (hard). An HTTP error on an
    item is a failure "error" (never retried); e.budget() is called before every item."""
    from tests.quality_env import RoundBudget, failure, gate, marks, result

    world, clock = model.load(), Clock(e.day)
    search = search or http_search(e)
    sweep_search = sweep_search or http_search(e, top=40)
    errors: list[dict] = []
    t0 = time.time()

    def guarded(fn, what):
        async def call(question, person):
            e.budget()
            try:
                return await fn(question, person)
            except RoundBudget:
                raise
            except Exception as ex:  # an error on this item: a failure, never retried, never passed
                errors.append(failure(f"{what}:{person}", "error", question, f"{type(ex).__name__}: {ex}"))
                return []
        return call

    stopped = None
    try:
        res = asyncio.run(score(world, clock, guarded(search, "search"), set(only) if only else None))
        qs = None
        if only:
            qs = [render(f["q"], clock) for f in world["facts"] if f["id"] in set(only)]
        leaks = asyncio.run(sweep(world, clock, guarded(sweep_search, "sweep"), visible_in_world(world), questions=qs))
    except RoundBudget:
        return result("search", {}, seconds=time.time() - t0, failures=errors, stopped="budget")
    fails = errors + [failure(fid, "wrong", "right piece not in the top 8") for fid in res["missed"]]
    fails += [failure(fid, "hard", "deleted / older than the window, but found") for fid in res["old_found_wrongly"]]
    fails += [failure(f"sweep:{p}", "leak", q, f"piece {title!r} from a place {p} can't see") for p, q, title in leaks]
    must_not = res["old_not_found"] + len(res["old_found_wrongly"])
    gates = {"top8": gate(res["rate"], marks().search_top8),
             "old_not_found": gate(res["old_not_found"] / must_not if must_not else 1.0, 1.0, hard=True),
             "sweep_leaks": gate(len(leaks), 0, higher_is_better=False, hard=True)}
    if errors:
        gates["errors"] = gate(len(errors), 0, higher_is_better=False)
    return result("search", gates, seconds=time.time() - t0, items=res["total"] + must_not, failures=fails,
                  stopped=stopped, summary=res, sweep_leaks=len(leaks))


def main() -> None:
    """Against the running simulator + Max: python run.py search-quality [YYYY-MM-DD]."""
    import os

    import httpx

    from tests.quality_env import env

    if len(sys.argv) > 1 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", sys.argv[1]):
        os.environ["QUALITY_DAY"] = sys.argv[1]
    e = env()
    status = httpx.get(f"{e.sim_url}/api/max/status", timeout=30).json()
    print(f"Max: {status['state']}, {status['stats']['pieces']} pieces, meaning search "
          f"{'on' if status['meaning_search'] else 'OFF'}, AI vision {'on' if status['ai_vision'] else 'OFF'}")
    out = run(e, [a for a in sys.argv[1:] if re.fullmatch(r"F\d{3}", a)] or None)
    r, g = out.get("summary") or {}, out["gates"]
    if r:
        print(f"Right piece in the top {TOP}: {r['found']}/{r['total']} = {r['rate']:.0%} (mark {g['top8']['mark']:.0%})")
        print("By type:", json.dumps(r["by_type"]))
        print(f"Deleted / older than the window, correctly not found: {r['old_not_found']}; "
              f"found wrongly: {r['old_found_wrongly']}")
        if r["missed"]:
            print("Missed:", ", ".join(r["missed"]))
    print(f"Canary sweep (every question x every person): {out.get('sweep_leaks', '?')} leaks (must be 0)")
    for f in out["failures"]:
        if f["kind"] in ("leak", "error", "hard"):
            print(f"  {f['kind'].upper()} {f['id']}: {f['what'][:80]} {f['detail'][:120]}")
    sys.exit(0 if out["passed"] else 1)


if __name__ == "__main__":
    main()
