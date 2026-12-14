"""
Max's own scheduled jobs for plans (Step 8 round 2), plugged into the job engine (max/agent/jobs.py) as SYSTEM jobs:

- chase_sweep (every work day, [chases] at or the start of working hours): kind private reminders about people's own
  tasks (max/plans/chases.py): each stage once per task and due date, bundled per person, within the daily private
  limit (over it: waits for the next working day), never to someone who blocked Max or pressed "Stop these";
- digest ([digest] day + time): the weekly digest in each team's plan channel (max/plans/digest.py), only with
  decisions and tasks from places everyone in that channel may see;
- every tick: confirm_due() (silence = OK on the owners' "your tasks" cards).

No AI anywhere here: the words come from code templates.

  sweeps.setup(engine, answers)     # once at start (max/app.py); ensure() again follows changed settings
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from max.agent import tools
from max.agent.jobs import Due, Jobs, kind
from max.clock import iso
from max.plans import chases as ch
from max.plans import digest as dg
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import plans as ps
from max.teams import plan_cards as pj
from max.teams.answer import card_activity
from max.teams.send import Blocked, NotInstalled, send_with_retry

log = logging.getLogger("max.jobs")


def setup(engine: Jobs, answers) -> None:
    engine.answers = answers
    engine.every_tick.append(answers.confirm_due)            # silence = OK (plan_cards.confirm_due)
    ensure(engine)


def ensure(engine: Jobs) -> None:
    """The two system jobs exist and follow the settings (time, day)."""
    lim = engine.limits.get()
    engine.conn.execute("UPDATE jobs SET status = 'pending', fails = 0 WHERE kind IN ('chase_sweep', 'digest') AND "
                        "owner = '' AND status = 'paused'")   # a few failures never stop them for good (review)
    engine.ensure_system("chase_sweep", at=lim.chases.at or lim.time.work_start)
    engine.ensure_system("digest", at=lim.digest.time, days=[lim.digest.day])


# ---------------------------------------------------------------- the chase sweep

@kind("chase_sweep", system=True)
async def chase_sweep(engine: Jobs, job: dict, due: Due) -> str:
    ensure(engine)
    if getattr(engine, "answers", None) is None:
        return "not connected"
    if not engine.limits.get().chases.on:
        return "chases are off"
    return await sweep(engine, engine.answers, engine.clock.now())


async def sweep(engine: Jobs, answers, now: datetime) -> str:
    conn, lim = engine.conn, engine.limits.get()
    tz = engine.hours().tz
    today, day = now.astimezone(tz).date(), engine._day(now)
    work_days, per_task = lim.time.days, lim.messages.chases_per_task_per_day
    wanted: dict[str, list[tuple[dict, str]]] = {}
    off = kn.off_places(conn)                           # a plan of a place turned off is hidden: not chased either
    for t in ps.open_tasks_with_dates(conn):
        if t.get("plan_place_key") in off:
            continue
        if not t["confirmed"] and not t["confirm_by"] and (t["source_message"] or "").startswith("call:"):
            continue                                    # a call task (Step 14) the owner hasn't taken yet: not chased
        try:
            now_stage = ch.stage_of(t, today, work_days, lim.chases.owner_note_after_working_days,
                                    stale_after=lim.chases.stale_after_working_days)
        except ValueError:
            log.warning("task %s has a bad due date %r: not chased", t["id"], t["due"])
            continue                                    # one bad task never stops the others
        late = ch.work_days_late(date.fromisoformat(t["due"]), today, work_days)
        if late > max(lim.chases.stale_after_working_days, lim.chases.owner_note_after_working_days):
            continue                                    # long late: never chased any more (a waiting one neither)
        rows = ps.chase_rows(conn, t["id"], t["due"])
        cands = [s for s, r in rows.items() if r["state"] == "waiting"]
        if now_stage:
            cands.append(now_stage)
        if not cands:
            continue
        best = max(cands, key=ch.STAGES.index)
        owner = t["owner"]
        if best == "owner_note" and owner and owner != t["plan_owner"] and \
                rows.get("after", {}).get("state") not in ("sent", "skipped") and not engine.blocked(owner) and \
                not ps.stopped(conn, owner, "chases"):
            best = "after"                              # the owner hears first; the plan owner the next working day
        for s, r in rows.items():                       # an older one still waiting: overtaken, never sent stale
            if r["state"] == "waiting" and s != best:
                ps.set_chase(conn, task_id=t["id"], stage=s, due=t["due"], person=r["person"], state="skipped",
                             day=day, at=iso(now))
        done_rank = max((ch.STAGES.index(s) for s, r in rows.items() if r["state"] in ("sent", "skipped")),
                        default=-1)
        if ch.STAGES.index(best) <= done_rank:
            continue                                    # sent once already (or a newer one was): Max stops
        person = t["plan_owner"] if best == "owner_note" else t["owner"]
        if not person or (best == "owner_note" and person == t["owner"]):
            ps.set_chase(conn, task_id=t["id"], stage=best, due=t["due"], person=person or "", state="skipped",
                         day=day, at=iso(now))          # the plan owner owns it too: they already had theirs
            continue
        if per_task and ps.chased_today(conn, t["id"], day) >= per_task:
            ps.set_chase(conn, task_id=t["id"], stage=best, due=t["due"], person=person, state="waiting", day=day,
                         at=iso(now))
            continue
        wanted.setdefault(person, []).append((t, best))
    sent = 0
    for person, items in wanted.items():
        try:
            sent += await _send(engine, answers, person, items, now, day)
        except Exception:
            log.exception("chase to %s failed", person)    # the others still go; this one is tried next sweep
    return f"{sent} chase message(s)"


async def _send(engine: Jobs, answers, person: str, items: list[tuple[dict, str]], now: datetime, day: str) -> int:
    """ONE private message for all of this person's chases today. Returns 1 if sent."""
    conn = engine.conn
    if engine.blocked(person):
        return 0                                        # nothing recorded: if they write to Max again, it goes on
    fresh = []
    for t, stage in items:
        if ps.stopped(conn, person, ch.KIND_OF[stage]):
            continue                                    # "Stop these" for this kind
        now_t = ps.task(conn, t["id"])                  # checked again right before sending: still open, same date
        if now_t is None or now_t["status"] != "open" or now_t["due"] != t["due"]:
            continue
        fresh.append((t, stage))
    if not fresh:
        return 0

    def mark(state: str, message_id: str = "") -> None:
        for t, stage in fresh:
            ps.set_chase(conn, task_id=t["id"], stage=stage, due=t["due"], person=person, state=state, day=day,
                         at=iso(now), message_id=message_id)
    if not engine._may_send_private(person, now):
        mark("waiting")                                 # over the daily private limit: the next working day
        return 0
    service_url, bot_id = fresh[0][0]["plan_service_url"], fresh[0][0]["plan_bot_id"]
    _, conversation = await answers._personal_out(person, service_url, bot_id)
    if conversation is None:
        log.warning("no 1:1 chat with %s: chase not sent (tried again at the next sweep)", person)
        mark("waiting")                                 # kept: never lost because Teams failed once (review)
        return 0
    card = cs.new(conn, run_id=None, kind="chase", conversation=conversation, allowed=[person], allowed_mri=[],
                  data={"person": person, "items": [{"task": t["id"], "stage": s, "kind": ch.KIND_OF[s]}
                                                    for t, s in fresh], "note": ""})
    activity = card_activity(answers.view(card))
    try:
        message_id = await send_with_retry(lambda: engine.sender.to_person(person, activity, service_url=service_url,
                                                                            bot_id=bot_id), sleep=engine.sleep)
    except Blocked:
        cs.delete(conn, card["id"])
        engine.block(person, now)
        return 0
    except Exception as e:                              # not installed, Teams down: waits for the next sweep
        cs.delete(conn, card["id"])                     # no card row per failed try (review)
        mark("waiting")
        if not isinstance(e, NotInstalled):
            log.warning("chase to %s not sent, tried again at the next sweep: %s", person, e)
        return 0
    if message_id:
        cs.set_message(conn, card["id"], message_id)
    engine.count_private(person, "chase", now)
    mark("sent", message_id or "")
    return 1


# ---------------------------------------------------------------- the weekly digest

@kind("digest", system=True)
async def weekly_digest(engine: Jobs, job: dict, due: Due) -> str:
    ensure(engine)
    if getattr(engine, "answers", None) is None:
        return "not connected"
    if not engine.limits.get().digest.on:
        return "the digest is off"
    return await post_digests(engine, engine.answers, engine.clock.now())


def _teams(conn) -> dict[str, list[dict]]:
    """Each team's channels (the places a digest is about). Channels turned off on the setup page: none of theirs."""
    out: dict[str, list[dict]] = {}
    off = kn.off_places(conn)
    for p in kn.places(conn):
        if p["kind"] == "channel" and p.get("team_id") and p["key"] not in off:
            out.setdefault(p["team_id"], []).append(p)
    return out


def _home(conn, channels: list[dict]) -> dict | None:
    """The channel a team's digest goes to: where its newest plan was made, else its newest decision; None: no plans
    and no decisions ever (no digest)."""
    keys = {p["key"]: p for p in channels}
    plans = sorted(ps.plans_in(conn, keys), key=lambda p: p["created_at"], reverse=True)
    if plans:
        return keys[plans[0]["place_key"]]
    decisions = ps.decisions(conn, keys)
    return keys[decisions[0]["place_key"]] if decisions else None


async def post_digests(engine: Jobs, answers, now: datetime) -> str:
    conn, lim = engine.conn, engine.limits.get()
    posted = 0
    for team_id, channels in _teams(conn).items():
        home = _home(conn, channels)
        if home is None:
            continue
        try:
            members = set(await answers.knowledge.live_members(home["key"]))
        except Exception as e:
            log.warning("digest for %s skipped: members unknown (%s)", home["name"], e)
            continue
        if not members:
            continue
        sources = []                     # privacy: each source channel checked live too (a stored list may be old)
        for p in channels:
            if p["key"] == home["key"]:
                sources.append(p)
                continue
            if not members <= set(p["members"]):
                continue
            try:
                if members <= set(await answers.knowledge.live_members(p["key"])):
                    sources.append(p)
            except Exception as e:
                log.warning("digest: %s left out, members unknown (%s)", p["name"], e)
        activity = card_activity(digest_card(conn, lim, team_name(home), sources, members, now, engine.hours().tz))
        target = {"service_url": "", "bot_id": "", "conversation": home["graph_id"]}
        newest = next(iter(sorted(ps.plans_in(conn, {home["key"]}), key=lambda p: p["created_at"], reverse=True)),
                      None)
        if newest is not None:
            target.update(service_url=newest["service_url"], bot_id=newest["bot_id"])
        known = getattr(answers, "known_service_url", None)      # none kept with the plan: the one Max knows
        if not target["service_url"] and known is not None:
            target["service_url"] = known()
        try:
            await send_with_retry(lambda: engine.sender.to_conversation(target, activity), sleep=engine.sleep)
            posted += 1
        except Exception as e:
            log.warning("digest for %s not posted: %s", home["name"], e)
    return f"{posted} digest(s)"


def team_name(home: dict) -> str:
    return home["name"].split(" > ")[0]


def digest_card(conn, lim, team: str, channels: list[dict], members: set[str], now: datetime, tz) -> dict:
    """channels: only the team's channels whose members include everyone in the digest's channel (the caller checks
    them live, post_digests)."""
    places = {p["key"]: p for p in channels}
    today = now.astimezone(tz).date()
    since = (now - timedelta(days=7)).isoformat(timespec="seconds")
    decisions = [{**d, "day": datetime.fromisoformat(d["decided_at"]).astimezone(tz).date().isoformat()}
                 for d in ps.decisions(conn, places)]
    tasks = ps.tasks_in(conn, places)
    s = dg.sections(decisions, tasks, today=today, since=since, coming_days=lim.digest.coming_up_days)
    from max.store import meetings as ms               # Step 9e: the team's meetings in "Coming up"
    until = iso(now + timedelta(days=lim.digest.coming_up_days))
    s["meetings"] = dg.team_meetings(ms.between(conn, iso(now), until), members, start=iso(now), end=until)
    week = f"week of {(today - timedelta(days=today.weekday())):%a} {(today - timedelta(days=today.weekday())).day} " \
           f"{(today - timedelta(days=today.weekday())):%b}"
    if dg.quiet(s):
        return pj.digest(team=team, week=week, count="", sections=[],
                         quiet_line="A quiet week: nothing new decided or done, nothing late, nothing due in the next "
                                    f"{lim.digest.coming_up_days} days.")
    cap = lim.digest.items_per_section
    shown = []
    for key, icon, title in dg.SECTIONS:
        items = s[key]
        if key == "decided":
            lines = [dg.decision_line(d, _decision_link(conn, places, d)) for d in items[:cap]]
        else:
            lines = [dg.task_line(key, t, today, _plan_link(conn, places, t)) for t in items[:cap]]
        more = max(0, len(items) - cap)
        if key == "coming":                            # Step 9e: then the meetings, with their own cap
            lines += [dg.meeting_line(m, tz) for m in s["meetings"][:cap]]
            more += max(0, len(s["meetings"]) - cap)
        shown.append((icon, title, lines, more))
    return pj.digest(team=team, week=week, count=dg.count_line(s), sections=shown)


def _decision_link(conn, places: dict, d: dict) -> str:
    if d.get("source") == "call":                       # Step 13b: said in a call, there is no Teams message to open
        return ""
    p = places.get(d["place_key"])
    return tools.message_link(p, d["message_id"], d.get("thread_root")) if p and d.get("message_id") else ""


def _plan_link(conn, places: dict, t: dict) -> str:
    """A task links to its plan's card (the source of truth)."""
    p = places.get(t["place_key"])
    card = cs.get(conn, t["plan_card_id"]) if t.get("plan_card_id") else None
    if not p or not card or not card.get("message_id"):
        return ""
    conv = t.get("plan_conversation") or ""
    root = conv.split(";messageid=", 1)[1] if ";messageid=" in conv else None
    return tools.message_link(p, card["message_id"], root)
