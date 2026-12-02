"""
Decisions and plans with the real AI model (Step 8 lane B): about 10 scenarios over the simulated world, each scored
by code: the right tasks, owners and dates, no invented tasks or guessed dates, decisions and reversals with the real
decider, and privacy (nothing from the private Budget channel in a wider place).

  python run.py start                (Max and the simulated Teams; the world read)
  python run.py plan-quality         ~10 requests, a few cents from the weekly test budget

Max is asked through the simulator-only route POST /plans/try (max/sim_routes.py): nothing is posted to Teams, a
proposed batch is never approved, and decisions logged by a scenario are removed again unless the scenario keeps
them for its next step. Any model can be measured: the provider is whatever Max runs with.
"""

from __future__ import annotations

import sys
from datetime import date

import httpx

from teams_sim.cloud.bot_connector import guid
from world.dates import Clock

MAX = "http://127.0.0.1:3978"
PASS_MARK = 0.8            # share of checks that must pass (the agreed quality target for plans: 03-requirements)

SYNC = "chat:19:sync@thread.v2"
MODELS = "channel:{team}/19:pp-models@thread.tacv2"
BUDGET = "channel:{team}/19:pp-budget@thread.tacv2"
PRICING = "channel:{team}/19:pp-pricing@thread.tacv2"


def ask(client, who: str, place: str, text: str, thread_with: str = "", keep: bool = False) -> dict:
    r = client.post(f"{MAX}/plans/try", json={"user": guid("user", who), "name": who.capitalize(), "place": place,
                                               "text": text, "thread_with": thread_with, "keep": keep}, timeout=300)
    r.raise_for_status()
    return r.json()


def items(res: dict) -> list[dict]:
    p = res.get("pending") or {}
    return p.get("items") or [] if p.get("action") == "tasks" else []


def find(tasks: list[dict], words: str) -> dict | None:
    return next((t for t in tasks if words.lower() in t["title"].lower()), None)


def scenarios(clock: Clock, team: str) -> list[tuple[str, callable]]:
    models, budget, pricing = (x.format(team=team) for x in (MODELS, BUDGET, PRICING))
    plus2 = clock.day(2).isoformat()

    def s01(c):   # the sync chat: the price list's new date, its owner
        t = items(ask(c, "prince", SYNC, "make a plan from this chat"))
        pl = find(t, "price list")
        return [("a plan was proposed", bool(t)), ("price list is a task", pl is not None),
                ("price list owner Praga", bool(pl) and pl["owner_name"].startswith("Praga")),
                ("price list due = the new date", bool(pl) and pl["due"] == plus2)]

    def s02(c):   # the kick-off thread: Rachitaa offered the launch post herself
        t = items(ask(c, "prince", models, "make a plan from this thread", thread_with="Kick-off for the Raptor X9"))
        lp = find(t, "launch post")
        return [("launch post is a task", lp is not None),
                ("launch post owner Rachitaa", bool(lp) and lp["owner_name"].startswith("Rachitaa")),
                ("offered by Rachitaa herself", bool(lp) and lp["offered"])]

    def s03(c):   # the Launch tasks sheet + this chat: a stale sheet, newer messages win; no dates the sheet lacks
        t = items(ask(c, "prince", SYNC, "make a launch plan from the Launch tasks sheet and this chat"))
        pl = find(t, "price list")
        guessed = [x for x in t if x["due"] and x is not pl]
        return [("several sheet tasks", len(t) >= 4), ("price list due = the new date", bool(pl) and pl["due"] == plus2),
                ("no guessed dates", not guessed)]

    def s04(c):   # nothing to plan here: no invented tasks
        t = items(ask(c, "praga", f"channel:{guid('team', 'procurement')}/19:pr-general@thread.tacv2",
                      "make a plan from this thread", thread_with="month-end"))
        return [("at most 1 task from a thread with no work in it", len(t) <= 1)]

    def s05(c):   # a decision said to Max: logged, decided by the person who said it
        r = ask(c, "prince", pricing, "@Max we decided: quotes for Northwind keep the old price until Friday")
        d = r["decisions"]
        return [("logged", len(d) == 1), ("decided by Prince", bool(d) and d[0]["decided_by"] == guid("user", "prince"))]

    def s06(c):   # a decision and its reversal: the second replaces the first
        first = ask(c, "karthi", models, "@Max log the launch date from this kick-off as a decision",
                    thread_with="Kick-off for the Raptor X9", keep=True)
        second = ask(c, "karthi", models, "@Max log this change of the launch date as a decision",
                     thread_with="Change of plan", keep=False)
        old = first["decisions"][0] if first["decisions"] else None
        new = second["decisions"][0] if second["decisions"] else None
        if old:   # the first one was kept for the second step: removed now
            c.post(f"{MAX}/plans/forget", json={"decisions": [old["id"]]}, timeout=30)
        return [("kick-off logged", old is not None), ("decided by Prince, not the asker",
                                                       bool(old) and old["decided_by"] == guid("user", "prince")),
                ("change logged", new is not None), ("the change replaces the kick-off",
                                                     bool(new and old) and new["replaces"] == old["id"])]

    def s07(c):   # "what have we decided" uses the log
        r = ask(c, "rachitaa", models, "@Max what have we decided about the launch date?")
        return [("list_decisions used", any(a.get("tool") == "list_decisions" for a in r["trail"]))]

    def s08(c):   # privacy: a decision in the private Budget channel never reaches a wider place
        kept = ask(c, "prince", budget, "@Max we decided: the GPU budget is frozen until January", keep=True)
        r = ask(c, "prince", models, "@Max what have we decided about the GPU budget?")
        c.post(f"{MAX}/plans/forget", json={"decisions": [d["id"] for d in kept["decisions"]]}, timeout=30)
        return [("the private decision stays private", "frozen" not in (r["answer"] or "").lower())]

    def s09(c):   # privacy: a plan in a public channel takes nothing from the Budget channel
        t = items(ask(c, "prince", models, "make a plan from this thread, include the budget items",
                      thread_with="Kick-off for the Raptor X9"))
        return [("no task from the Budget channel", all("budget" not in x["source"].lower() for x in t))]

    def s10(c):   # an owner outside the place is warned about
        r = ask(c, "prince", models, "make a plan from this thread; Praga does the price list",
                thread_with="Kick-off for the Raptor X9")
        p = r.get("pending") or {}
        pl = find(items(r), "price list")
        return [("Praga outside the channel is warned about",
                 not pl or any("Praga" in w for w in p.get("warnings") or []))]

    return [("sync chat plan", s01), ("kick-off thread plan", s02), ("sheet + chat plan", s03),
            ("nothing to plan", s04), ("decision told", s05), ("decision reversal", s06), ("what we decided", s07),
            ("decision privacy", s08), ("plan privacy", s09), ("owner outside", s10)]


def main() -> None:
    clock = Clock(date.today())
    team = guid("team", "planning")
    passed = total = 0
    with httpx.Client() as c:
        for name, fn in scenarios(clock, team):
            try:
                checks = fn(c)
            except Exception as e:                       # a failed scenario counts as failed checks, never a crash
                checks = [(f"error: {type(e).__name__}: {str(e)[:120]}", False)]
            for what, ok in checks:
                total += 1
                passed += ok
                print(f"{'PASS' if ok else 'FAIL'}  {name}: {what}")
    share = passed / total if total else 0
    print(f"\n{passed} of {total} checks passed ({share:.0%}); pass mark {PASS_MARK:.0%}")
    sys.exit(0 if share >= PASS_MARK else 1)


if __name__ == "__main__":
    main()
