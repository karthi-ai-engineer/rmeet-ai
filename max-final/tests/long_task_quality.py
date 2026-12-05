"""
Long tasks with the checklist + notes (Step 8; docs/research/step-8-long-tasks-notepad-plan.md section 7): about 10
long tasks and 6 short questions are asked to the running Max (the answer test route: a 1:1 chat, nothing posted),
and scored by code, never by an AI judge:

  long task right       every planted fact of the task is in the answer (numbers exact, as the answer test does)
  checklist used        long tasks with a checklist; short questions without one
  honest ticks          "done" steps that had at least one tool call while they were "doing"
  note ids              every note carries source ids (code refuses others while Max works)
  cost and clicks       $ per long task; Continue clicks per task (an answer test gets the long budget at once:
                        that counts as the one click a person would make)
  re-plan               the task with a planted missing file: a failed / skipped step or a "Changed" reason

The notepad can be ON (as set), OFF (notepad_max_tokens = 0: Max as before Step 8) or both (the on/off test). OFF and
both switch the setting in the own limits file for the run (Max reads it live) and put the file back afterwards.
Paid from the weekly TEST budget, never the team's daily one. Needs `python run.py start`.

  python run.py long-quality              notepad on   (16 runs, about $0.3)
  python run.py long-quality off          notepad off  (the same 16)
  python run.py long-quality both         on, then off, and the difference (about $0.6-1.0)
  python run.py long-quality L03 S02      only these scenarios (any mode)

Pass marks: the long_* lines in limits.toml [quality]; the notepad must also beat OFF in `both`. Where Max is:
tests/quality_env.py (MAX_URL). Not part of `run.py quality` (the notepad is off); `run()` is there for one-off use.
A run that fails (AI error, time-out) is a failure of kind "error", never a right answer.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import httpx

from limits import LimitsStore, default_user_file
from teams_sim.cloud.bot_connector import guid
from tests.answer_quality import same_number
from tests.quality_env import Env, RoundBudget, env, failure, gate, result
from tests.search_quality import place_of
from world import model
from world.dates import Clock, render

PARALLEL = 2
MAX = env().max_url         # quality_env.env(); run(e) / main() set it again
OUT = Path(__file__).resolve().parents[1] / "data" / "long_quality.json"

# id, the question (world placeholders are filled for the day), the planted facts it needs (their answers must all be
# in Max's answer), and keys that replace a fact's own answer when that is a sentence
LONG = [
    ("L01", "Catch me up on the Northwind deal: their order number, how many units they want, the discount we offered, "
            "when they want delivery, the net price per unit and what the whole order is worth.",
     ["F003", "F004", "F005", "F007", "F133", "F134"], {}),
    ("L02", "Compare Arvane and Brightcore as our GPU supplier: the price per GPU from each, both lead times, "
            "Brightcore's on-time delivery rate and its minimum order.",
     ["F037", "F038", "F024", "F147", "F153", "F130"], {}),
    ("L03", "Give me the {month@-10:0} prices for 16 GB, 32 GB and 64 GB memory modules and the 2 TB SSD, and how much "
            "the 32 GB price changed since {month@-10:-1} (in yen and percent).",
     ["F033", "F031", "F034", "F035", "F030"], {"F030": ["19.0", "14,200"]}),
    ("L04", "Where does the Raptor X9 launch stand? The current launch date, the size of the first batch, how long "
            "before launch the parts must arrive, Brightcore's lead time, and where the GPU supplier decision stands.",
     ["F080", "F002", "F020", "F024", "F082"], {"F080": ["{date:+35}"], "F020": ["3 weeks"], "F082": ["Brightcore"]}),
    ("L05", "Put together a short spec sheet for the Raptor X9: GPU, CPU, power supply, noise under full load, weight "
            "and the list price before the price change.",
     ["F011", "F012", "F013", "F014", "F081", "F015"], {}),
    ("L06", "Summarise the price change for me: by how much prices go up, from when, what the Raptor X9 will cost "
            "afterwards, when the price list is due now, and who from Finance was at the pricing review.",
     ["F009", "F010", "F138", "F083", "F161"], {}),
    ("L07", "Stock and sales check for the old models: Raptor X7 units in stock, how long that stock lasts, X7 sales "
            "per week, Raptor X5 units in stock, and X5 sales this quarter.",
     ["F017", "F018", "F137", "F136", "F149"], {}),
    ("L08", "Go through our Brightcore paperwork: how long the NDA is valid and who signed it for us, until when "
            "their quote is valid, the sea shipping cost on it, and how many GPUs it covers.",
     ["F021", "F055", "F022", "F023", "F057"], {}),
    ("L09", "Review the memory orders from {month@-10:-1}: the total memory spend, how many 32 GB modules we ordered, "
            "the biggest order by value, and how much the 16 GB price changed to {month@-10:0}.",
     ["F041", "F042", "F043", "F044"], {"F043": ["PO-7731"], "F044": ["16.7"]}),
    ("L10", "Check the Osaka regional order sheet for Northwind's units and compare it with the units and the total "
            "value in our Northwind order. If a file isn't there, use what you can find and tell me.",
     ["F004", "F134"], {}),
]
MISSING = {"L10": "osaka"}          # a planted missing file: the answer must say so, the checklist should re-plan

SHORT = [("S01", "F003"), ("S02", "F009"), ("S03", "F011"), ("S04", "F019"), ("S05", "F008"), ("S06", "F162")]


def person_for(world: dict, fact_ids: list[str]) -> str:
    """A playable person who may see every source of these facts."""
    facts = {f["id"]: f for f in world["facts"]}
    places = [p for fid in fact_ids for loc in facts[fid].get("at") or [] if "message" not in loc
              for p in [place_of(world, loc)] if p]
    playable = [p["id"] for p in world["people"] if p.get("playable")]
    return next((p for p in playable if all(p in model.members(world, pl) for pl in places)), "prince")


def scenarios(world: dict, clock: Clock, only: set[str] | None) -> list[dict]:
    facts = {f["id"]: f for f in world["facts"]}
    out = []
    for sid, q, fids, keys in LONG:
        need = [k for fid in fids for k in (keys.get(fid) or [str(facts[fid]["a"])])]
        out.append({"id": sid, "kind": "long", "question": render(q, clock), "facts": fids,
                    "keys": [render(k, clock) for k in need], "person": person_for(world, fids)})
    for sid, fid in SHORT:
        out.append({"id": sid, "kind": "short", "question": render(facts[fid]["q"], clock), "facts": [fid],
                    "keys": [render(str(facts[fid]["a"]), clock)], "person": person_for(world, [fid])})
    return [s for s in out if not only or s["id"] in only]


def has(answer: str, key: str) -> bool:
    """A key is in the answer: a key starting with a big number (3+ digits) or a decimal: that number exactly (as
    written or rounded the same way, units aside); else the words ("8%", "6 weeks", "RX-5080 Ultra")."""
    m = re.match(r"\s*[¥$]?([-+]?[\d,]+(?:\.\d+)?)", key)
    if m and (len(m.group(1).replace(",", "").replace(".", "").lstrip("+-")) >= 3 or "." in m.group(1)):
        return same_number(m.group(1), answer)
    norm = lambda s: " ".join(s.lower().replace("**", "").split())   # noqa: E731
    return re.search(r"(?<![\w.,])" + re.escape(norm(key)) + r"(?!\w)", norm(answer)) is not None   # 8% ≠ 18%


def score(s: dict, got: dict) -> dict:
    answer = got.get("answer") or ""
    cl = got.get("checklist") or {}
    steps, notes = cl.get("steps") or [], cl.get("notes") or []
    done = [x for x in steps if x.get("status") == "done"]
    missing = [k for k in s["keys"] if not has(answer, k)]
    trail = got.get("trail") or []
    r = {"id": s["id"], "kind": s["kind"], "person": s["person"], "question": s["question"], "answer": answer,
         "missing": missing, "right": not missing, "checklist": bool(steps), "steps": steps, "notes": len(notes),
         "done_steps": len(done), "honest_done": sum(1 for x in done if x.get("calls", 0) >= 1),
         "notes_ok": all(n.get("sources") and all(re.fullmatch(r"S\d+", x) for x in n["sources"]) for n in notes),
         "clicks": sum(1 for a in trail if "early continue" in (a.get("note") or "")),
         "cost": got.get("cost_usd") or 0.0, "seconds": got.get("seconds") or 0.0, "tool_calls": got.get("steps"),
         "state": got.get("state"), "error": got.get("error")}
    if s["id"] in MISSING:
        said = MISSING[s["id"]] in answer.lower()
        r["replanned"] = any(x.get("status") in ("failed", "skipped") for x in steps) or bool(cl.get("changed"))
        r["right"] = r["right"] and said
        if not said:
            r["missing"].append(f"(doesn't say the {MISSING[s['id']]} file is missing)")
    return r


async def ask(client: httpx.AsyncClient, world: dict, s: dict) -> dict:
    name = next(p["name"] for p in world["people"] if p["id"] == s["person"])
    r = await client.post(f"{MAX}/agent/ask", json={"question": s["question"], "user": guid("user", s["person"]),
                                                    "name": name}, timeout=400)
    r.raise_for_status()
    return r.json()


async def run_all(items: list[dict], world: dict, label: str) -> list[dict]:
    sem = asyncio.Semaphore(PARALLEL)
    results = []

    async def one(client, s):
        async with sem:
            try:
                got = await ask(client, world, s)
            except Exception as e:
                got = {"answer": f"(error: {type(e).__name__}: {e})", "state": "error"}
        r = score(s, got)
        if got.get("state") in ("error", "failed") or got.get("status") == "error":
            r["right"] = False                          # a failed run is never a right answer
        results.append(r)
        mark = "✓" if r["right"] else "✗"
        print(f"[{label}] {mark} {s['id']} {s['kind']:5} checklist={'yes' if r['checklist'] else 'no '} "
              f"{r['seconds']:5.1f}s ${r['cost']:.4f}  {('missing: ' + ', '.join(r['missing'])) if r['missing'] else ''}",
              flush=True)

    async with httpx.AsyncClient() as client:
        await asyncio.gather(*(one(client, s) for s in items))
    return sorted(results, key=lambda r: r["id"])


def summary(res: list[dict]) -> dict:
    long_, short = [r for r in res if r["kind"] == "long"], [r for r in res if r["kind"] == "short"]
    rate = lambda xs, f: sum(1 for r in xs if f(r)) / len(xs) if xs else 1.0   # noqa: E731
    done = sum(r["done_steps"] for r in long_ + short)
    return {"long_right": rate(long_, lambda r: r["right"]), "short_right": rate(short, lambda r: r["right"]),
            "long_checklist": rate(long_, lambda r: r["checklist"]),
            "short_no_checklist": rate(short, lambda r: not r["checklist"]),
            "honest_ticks": (sum(r["honest_done"] for r in long_ + short) / done) if done else 1.0,
            "notes_ok": all(r["notes_ok"] for r in res),
            "long_cost": sum(r["cost"] for r in long_) / max(1, len(long_)),
            "short_cost": sum(r["cost"] for r in short) / max(1, len(short)),
            "short_seconds": sum(r["seconds"] for r in short) / max(1, len(short)),
            "clicks": max([r["clicks"] for r in long_] or [0]),
            "replanned": [r["id"] for r in res if r.get("replanned")],
            "total_cost": sum(r["cost"] for r in res)}


def show(label: str, s: dict) -> None:
    print(f"\n== notepad {label} ==")
    print(f"Long tasks right: {s['long_right']:.0%} · short right: {s['short_right']:.0%}")
    print(f"Checklist on long tasks: {s['long_checklist']:.0%} · none on short ones: {s['short_no_checklist']:.0%}")
    print(f"Honest ticks: {s['honest_ticks']:.0%} · note ids valid: {'yes' if s['notes_ok'] else 'NO'} · "
          f"re-planned: {', '.join(s['replanned']) or 'none'}")
    print(f"Cost per long task ${s['long_cost']:.4f} · per short ${s['short_cost']:.4f} ({s['short_seconds']:.1f} s) · "
          f"most Continue clicks {s['clicks']} · total ${s['total_cost']:.2f}")


def passed(s: dict, q) -> bool:
    return (s["long_right"] >= q.long_task_success and s["long_checklist"] >= q.long_checklist_used
            and s["short_no_checklist"] >= q.short_no_checklist and s["honest_ticks"] >= q.long_honest_ticks
            and s["notes_ok"] and s["long_cost"] <= q.long_task_max_cost_usd and s["clicks"] <= q.long_task_max_clicks)


async def with_notepad_off(items, world):
    """The OFF run: notepad_max_tokens = 0 in the own limits file, then the file exactly as it was. Max reads it live,
    so while this runs EVERY question to this Max has the notepad off: don't use the simulated Teams meanwhile."""
    store, path = LimitsStore(), default_user_file()
    before = path.read_text(encoding="utf-8") if path.exists() else None
    store.update({"agent": {"notepad_max_tokens": 0}})
    try:
        return await run_all(items, world, "off")
    finally:
        if before is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(before, encoding="utf-8")


def run(e: Env, only: list[str] | None = None) -> dict:
    """Notepad as set (contract section 3): gates from the long_* marks. Not in the round."""
    global MAX, OUT
    MAX, OUT = e.max_url, e.out_dir / "long_quality.json"
    t0 = time.time()
    world, clock = model.load(), Clock(e.day)
    items = scenarios(world, clock, set(only) if only else None)
    try:
        e.budget()
    except RoundBudget:
        return result("long", {}, stopped="budget")
    res = asyncio.run(run_all(items, world, "on"))
    sm, q = summary(res), LimitsStore().get().quality
    gates = {"long_task_success": gate(sm["long_right"], q.long_task_success),
             "long_checklist_used": gate(sm["long_checklist"], q.long_checklist_used),
             "short_no_checklist": gate(sm["short_no_checklist"], q.short_no_checklist),
             "long_honest_ticks": gate(sm["honest_ticks"], q.long_honest_ticks),
             "notes_ok": gate(1.0 if sm["notes_ok"] else 0.0, 1.0),
             "long_task_max_cost_usd": gate(sm["long_cost"], q.long_task_max_cost_usd, higher_is_better=False),
             "long_task_max_clicks": gate(sm["clicks"], q.long_task_max_clicks, higher_is_better=False)}
    fails = [failure(r["id"], "error" if r["state"] in ("error", "failed") else "wrong", r["question"],
                     r.get("error") or ", ".join(r["missing"])) for r in res if not r["right"]]
    return result("long", gates, cost_usd=sm["total_cost"], seconds=time.time() - t0, items=len(res), failures=fails)


async def main_async(mode: str, only: set[str] | None, day: date) -> int:
    world, clock = model.load(), Clock(day)
    items = scenarios(world, clock, only)
    q = LimitsStore().get().quality
    report, ok, t0 = {"mode": mode, "day": str(day)}, True, time.time()
    if mode in ("on", "both"):
        if LimitsStore().get().agent.notepad_max_tokens <= 0:
            raise SystemExit("The notepad is off in the settings (notepad_max_tokens = 0): turn it on for this test.")
        on = await run_all(items, world, "on")
        report["on"] = {"summary": summary(on), "results": on}
        show("ON", report["on"]["summary"])
        ok = passed(report["on"]["summary"], q)
    if mode in ("off", "both"):
        off = await with_notepad_off(items, world)
        report["off"] = {"summary": summary(off), "results": off}
        show("OFF", report["off"]["summary"])
    if mode == "both":
        gain = report["on"]["summary"]["long_right"] - report["off"]["summary"]["long_right"]
        report["gain"] = gain
        print(f"\nOn/off: long tasks right {gain:+.0%} with the notepad "
              f"({'keep the notes' if gain > 0 else 'no gain: keep the checklist for the card and Continue, drop the notes'})")
        ok = ok and gain > 0
    OUT.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nDetails (every answer, checklist, missing fact): {OUT} · {(time.time() - t0) / 60:.1f} min")
    print("PASS" if ok else "NOT YET: below a pass mark in limits.toml [quality] (long_*)")
    return 0 if ok else 1


def main() -> None:
    global MAX
    MAX = env().max_url
    args = sys.argv[1:]
    mode = next((a for a in args if a in ("on", "off", "both")), "on")
    day = next((date.fromisoformat(a) for a in args if re.fullmatch(r"\d{4}-\d{2}-\d{2}", a)), date.today())
    only = {a for a in args if re.fullmatch(r"[LS]\d\d", a)} or None
    try:
        httpx.get(f"{MAX}/health", timeout=5).raise_for_status()
    except httpx.HTTPError:
        raise SystemExit("Max is not running: python run.py start")
    sys.exit(asyncio.run(main_async(mode, only, day)))


if __name__ == "__main__":
    main()
