"""
Search quality on the planted facts (07-rag.md Decision 4): for every fact, its question is asked by a person who may
see the answer, and we check the right piece is among the best 8 (target >= 90%).

  python run.py search-quality          against the running Max (meaning search on): the real measure
  score(world, clock, ask)              the scorer; also used by the free keyword-only unit test

A hit = one of the top pieces is from the fact's place (message place, or file + sheet / rows / slide / page) AND says
the fact's text. Deleted and "older than the window" facts must NOT be found; other "not in the data" facts and
follow-ups (they need the conversation: Step 5) are skipped.
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections import Counter
from datetime import date

from world import model
from world.check import contains
from world.dates import Clock, render

TOP = 8


def asker(world: dict, fact: dict, place: str) -> str:
    """A playable person allowed to see the answer (private facts: the first allowed one)."""
    if fact.get("only"):
        return fact["only"][0]
    playable = [p["id"] for p in world["people"] if p.get("playable")]
    members = model.members(world, place)
    return next(p for p in playable if p in members)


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


async def score(world: dict, clock: Clock, ask) -> dict:
    """ask(question, person) -> list of hits [{piece: {...}}] best first."""
    found, missed, old_ok, old_bad, by_type = [], [], 0, [], Counter()
    for fact in world["facts"]:
        if fact["type"] == "not_in_data" and model.OLD_MARK not in fact["a"]:
            continue
        if fact["type"] == "follow_up":  # only makes sense inside a conversation: tested with answering (Step 5)
            continue
        must_not = model.OLD_MARK in fact["a"] or fact["type"] == "deleted"
        locs = [loc for loc in fact.get("at", []) if "message" not in loc]
        if not locs:
            continue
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


def main() -> None:
    """Against the running simulator + Max: python run.py search-quality."""
    import httpx

    base = "http://127.0.0.1:5100"
    world = model.load()
    clock = Clock(date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today())

    async def ask(question, person):
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.get(f"{base}/api/max/search", params={"q": question, "as": person, "top": TOP})
        r.raise_for_status()
        return r.json()["hits"]

    status = httpx.get(f"{base}/api/max/status", timeout=30).json()
    print(f"Max: {status['state']}, {status['stats']['pieces']} pieces, meaning search "
          f"{'on' if status['meaning_search'] else 'OFF'}, AI vision {'on' if status['ai_vision'] else 'OFF'}")
    result = asyncio.run(score(world, clock, ask))
    print(f"Right piece in the top {TOP}: {result['found']}/{result['total']} = {result['rate']:.0%} (target 90%)")
    print("By type:", json.dumps(result["by_type"]))
    print(f"Deleted / older than the window, correctly not found: {result['old_not_found']}; "
          f"found wrongly: {result['old_found_wrongly']}")
    if result["missed"]:
        print("Missed:", ", ".join(result["missed"]))
    sys.exit(0 if result["rate"] >= 0.9 and not result["old_found_wrongly"] else 1)


if __name__ == "__main__":
    main()
