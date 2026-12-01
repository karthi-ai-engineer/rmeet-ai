"""
Follow-ups without @Max, measured with the real AI model (08-personality.md Part 2, A-5): after Max answered someone,
is their next message (no @Max) for Max? Target: Max is QUIET on >= 98% of messages not meant for him; follow-ups
meant for him are answered as often as possible (being quiet by mistake costs only one "@Max").

  python run.py followup-quality        ~70 messages, ~$0.02 from the weekly test budget, under a minute

The fixed rules (another person writes, someone else is @mentioned, "thanks", "not you, Max") are code and tested for
free in tests/unit/test_followups.py; this measures the AI check for the rest.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time

from limits import LimitsStore
from max.config import load_settings
from max.llm import LLM
from max.teams.followups import FollowUps

LAUNCH = "The launch of the Raptor X9 is on **Mon 18 Jan** [1]. It moved from Mon 11 Jan because the GPU samples slipped."
PRICE = "Desktop prices go up **5%** from **Mon 28 Dec** [1]. Quotes sent before Wed 2 Dec keep the old price [2]."
ORDER = "Northwind's order is **NW-26-0418**: 300 Raptor X9 units, delivery by Fri 22 Jan [1]."
MEMORY = "32 GB DDR5 went from ¥14,200 in October to ¥16,900 in November: **+¥2,700 (+19.0%)** [1]."

# (Max's last answer, the person's next message, is it for Max?)
CASES = [
    # ---- follow-ups for Max
    (LAUNCH, "who moved it?", True), (LAUNCH, "and why exactly?", True), (LAUNCH, "is that confirmed by production?", True),
    (LAUNCH, "what about the old date, was it announced?", True), (LAUNCH, "can you check if Northwind knows?", True),
    (PRICE, "and for laptops?", True), (PRICE, "does that apply to the X7 too?", True),
    (PRICE, "who decided that?", True), (PRICE, "what was the reason again?", True),
    (ORDER, "and the discount?", True), (ORDER, "who is the buyer there?", True), (ORDER, "how much is that in total?", True),
    (ORDER, "can you also find the delivery address?", True), (ORDER, "when did they sign?", True),
    (MEMORY, "and the 16 GB one?", True), (MEMORY, "what about 64 GB?", True), (MEMORY, "which supplier is that?", True),
    (MEMORY, "show me the same for SSDs", True), (MEMORY, "is that in the price sheet?", True),
    (LAUNCH, "Max, and the spec sheet version?", True),
    # ---- not for Max: talking to colleagues, reactions, statements, plans
    (LAUNCH, "ok so we need to tell sales today", False), (LAUNCH, "that's annoying", False),
    (LAUNCH, "Rachitaa can you let Northwind know?", False), (LAUNCH, "I'll update the slide", False),
    (LAUNCH, "great", False), (LAUNCH, "hmm", False), (LAUNCH, "let's discuss it in the sync tomorrow", False),
    (LAUNCH, "Prince, are you joining the call?", False), (LAUNCH, "I knew it would slip", False),
    (LAUNCH, "lunch anyone?", False),
    (PRICE, "ok makes sense", False), (PRICE, "I'll send the quote before Wednesday then", False),
    (PRICE, "Praga can you check the memory invoice?", False), (PRICE, "good, that's what I told the client", False),
    (PRICE, "let me ask Lena about the budget", False), (PRICE, "we should have done this earlier", False),
    (PRICE, "👍", False), (PRICE, "noted", False), (PRICE, "can someone share the new price list when it's ready?", False),
    (PRICE, "I'm out tomorrow btw", False),
    (ORDER, "perfect, I'll put it in the CRM", False), (ORDER, "Omar, did you call them back?", False),
    (ORDER, "nice", False), (ORDER, "they always order late", False), (ORDER, "I'll handle the paperwork", False),
    (ORDER, "anyone free at 3?", False), (ORDER, "sounds right", False), (ORDER, "let's celebrate when it ships 🎉", False),
    (ORDER, "Rachitaa, you own this one right?", False), (ORDER, "brb", False),
    (MEMORY, "ouch", False), (MEMORY, "that's why we raised prices", False), (MEMORY, "Mei, can you renegotiate?", False),
    (MEMORY, "I'll tell finance", False), (MEMORY, "makes sense with the shortage", False),
    (MEMORY, "ok", False), (MEMORY, "let's talk about it later", False), (MEMORY, "who's got the meeting room?", False),
    (MEMORY, "I need coffee", False), (MEMORY, "Prince, should we switch supplier?", False),
]


async def run() -> dict:
    llm = LLM.from_settings(load_settings(), source="test")       # paid from the weekly test budget
    limits = LimitsStore()
    results = []

    async def one(i: int, answer: str, text: str, for_max: bool):
        f = FollowUps(llm, limits)
        conv = f"test:{i}"
        f.windows[conv] = __import__("max.teams.followups", fromlist=["Window"]).Window(
            "p", "Praga", time.monotonic() + 600, answer)           # Max just answered Praga
        ok, why = await f.decide(conversation=conv, kind="groupChat", sender="p", text=text, mentioned=False,
                                 mentions_others=False, quotes_max=False)
        results.append({"text": text, "for_max": for_max, "answered": ok, "why": why})

    sem = asyncio.Semaphore(6)

    async def guarded(*a):
        async with sem:
            await one(*a)

    await asyncio.gather(*(guarded(i, a, t, f) for i, (a, t, f) in enumerate(CASES)))
    not_for = [r for r in results if not r["for_max"]]
    for_max = [r for r in results if r["for_max"]]
    return {"quiet": sum(not r["answered"] for r in not_for) / len(not_for), "quiet_n": f"{sum(not r['answered'] for r in not_for)}/{len(not_for)}",
            "answered": sum(r["answered"] for r in for_max) / len(for_max), "answered_n": f"{sum(r['answered'] for r in for_max)}/{len(for_max)}",
            "wrong": [r for r in results if r["answered"] != r["for_max"]]}


def main() -> None:
    s = asyncio.run(run())
    print(f"Quiet on messages not for Max: {s['quiet_n']} = {s['quiet']:.1%} (target 98%)")
    print(f"Follow-ups answered without @Max: {s['answered_n']} = {s['answered']:.1%}")
    for w in s["wrong"]:
        print(f"  {'SPOKE' if w['answered'] else 'quiet'}: {w['text']!r} ({w['why']})")
    print(json.dumps({k: s[k] for k in ("quiet", "answered")}))
    sys.exit(0 if s["quiet"] >= 0.98 else 1)


if __name__ == "__main__":
    main()
