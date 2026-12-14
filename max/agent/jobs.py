"""
Max's jobs (04-agent-design.md §7, 05-tools.md Part 4): reminders now; the chase sweep and the weekly digest plug in
later as SYSTEM jobs. Our own small engine on Max's SQLite (no scheduler library). Framework-free.

  jobs = Jobs(conn, limits, clock=Clock(), sender=AppSender(answers))
  job = jobs.add("reminder", due_at=..., tz="Asia/Tokyo", owner=aad, person=aad, text="call Northwind")
  await jobs.tick(now)        # everything due at `now`: claimed, sent once, the next time worked out
  await jobs.loop()           # tick every [jobs] check_every_s, and at once when a job is added (wake)

How it stays safe:
- times are stored in UTC; repeats are worked out in the job's own time zone (dateutil rrule), so 09:00 stays 09:00
  across a daylight-saving change;
- a job is CLAIMED with one UPDATE ... RETURNING and a lease ([jobs] lease_s): two copies of Max never take the same
  job, and a job whose sender crashed is taken again when its lease runs out;
- each time a job runs has one "done once" key (job:<id>:<due time>) in job_runs, written right after sending: a
  restart never sends it twice (a crash in the split second between sending and writing can give one duplicate:
  better than a lost reminder);
- missed while Max was off, one rule per kind (04 §7): a person's one-off reminder is always sent, marked late; a
  repeating one once, for the newest missed time; a system job only on the same working day, else skipped;
- Max's own (system) messages only inside working hours; a time a person picked is kept;
- a job that fails [jobs] fail_pause_after times in a row is paused and its owner told.

Registering a system job kind (round 2: chase sweep, digest):

  @jobs.kind("chase_sweep", system=True)
  async def chase_sweep(engine: Jobs, job: dict, run: Due) -> str: ...      # returns a short note for job_runs
  engine.ensure_system("chase_sweep", at="09:00")                             # once at start: every work day 09:00
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Awaitable, Callable, Protocol
from zoneinfo import ZoneInfo

from dateutil import rrule

from max.clock import Clock, Hours, at_local, iso, parse, utc
from max.teams.send import Blocked, NotInstalled, send_with_retry

log = logging.getLogger("max.jobs")

ACTIVE = ("pending", "running", "paused")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class JobError(ValueError):
    """A job that may not be set (a limit, a time in the past): the message is safe to show."""


@dataclass
class Due:
    """One time a job runs."""
    at: datetime          # the time it was due (the newest missed one, after downtime)
    late_min: float       # how late it runs (minutes)
    late: bool            # late enough to say so ([jobs] late_note_after_min)
    key: str              # the "done once" key


@dataclass
class Kind:
    name: str
    run: Callable[["Jobs", dict, Due], Awaitable[str]]
    system: bool          # Max's own job: working hours only; missed -> only the same working day
    keep_missed: bool = False   # a system message that still matters later (a notice): sent late, never skipped


KINDS: dict[str, Kind] = {}


def kind(name: str, *, system: bool, keep_missed: bool = False):
    """Register what a job kind does when it is due (the hook for the chase sweep and the digest)."""
    def register(fn):
        KINDS[name] = Kind(name, fn, system, keep_missed)
        return fn
    return register


class Sender(Protocol):
    """How jobs reach Teams (max/app.py: AppSender; tests: a fake). Both return the message id or raise."""
    async def to_person(self, person: str, activity, service_url: str = "", bot_id: str = "") -> str | None: ...
    async def to_conversation(self, job: dict, activity) -> str | None: ...


# ---------------------------------------------------------------- repeats

def check_repeat(repeat: dict | None, min_repeat_min: float) -> dict | None:
    """A repeat as stored: {"freq": "minutes"|"daily"|"weekly", "every": n, "days": [...], "at": "HH:MM",
    "start": first time (UTC iso), "until": "YYYY-MM-DD" or ""}. Raises JobError for one that isn't allowed."""
    if not repeat:
        return None
    freq = repeat.get("freq")
    every = int(repeat.get("every") or 1)
    if every < 1:
        raise JobError("A repeat needs a positive number.")
    if freq == "minutes" and every < min_repeat_min:
        raise JobError(f"Repeats can't be more often than every {min_repeat_min:g} minutes.")
    if freq not in ("minutes", "daily", "weekly"):
        raise JobError(f"Unknown repeat {freq!r}.")
    days = [d for d in (repeat.get("days") or []) if d in DAYS]
    if freq == "weekly" and not days:
        raise JobError("A weekly repeat needs its days (Mon … Sun).")
    return {"freq": freq, "every": every, "days": days, "at": repeat.get("at") or "",
            "start": repeat["start"], "until": repeat.get("until") or ""}


def next_time(repeat: dict, tz, after: datetime) -> datetime | None:
    """The first time of a repeat strictly after `after` (UTC), or None when it has ended ('until')."""
    start = parse(repeat["start"])
    if repeat["freq"] == "minutes":
        step = timedelta(minutes=repeat["every"])
        n = max(0, math.floor((after - start) / step) + 1)
        t = start + n * step
    else:
        anchor = start.astimezone(tz).replace(tzinfo=None, second=0, microsecond=0)
        days = [DAYS.index(d) for d in repeat.get("days") or []] or None
        rule = rrule.rrule(rrule.WEEKLY if repeat["freq"] == "weekly" else rrule.DAILY, interval=repeat["every"],
                           byweekday=days, dtstart=anchor)
        t = None
        look_from = after.astimezone(tz).replace(tzinfo=None) - timedelta(days=1)
        for cand in rule.xafter(max(look_from, anchor), count=800, inc=True):
            at = at_local(cand.date(), repeat["at"] or f"{anchor:%H:%M}", tz)
            if at > after:
                t = at
                break
        if t is None:
            return None
    until = repeat.get("until")
    if until and t.astimezone(tz).date() > date.fromisoformat(until):
        return None
    return t


def newest_missed(repeat: dict, tz, due: datetime, now: datetime) -> datetime:
    """The newest repeat time at or before `now` (from `due` on): after downtime only that one is sent."""
    if repeat["freq"] == "minutes":             # direct (a long downtime must not mean thousands of steps)
        step = timedelta(minutes=repeat["every"])
        start = parse(repeat["start"])
        t = start + math.floor((now - start) / step) * step
        until = repeat.get("until")
        if t < due or (until and t.astimezone(tz).date() > date.fromisoformat(until)):
            return due
        return t
    newest, t = due, due
    for _ in range(10000):
        t = next_time(repeat, tz, t)
        if t is None or t > now:
            break
        newest = t
    return newest


# ---------------------------------------------------------------- time words (code, no AI)

def city(tz_name: str) -> str:
    return tz_name.split("/")[-1].replace("_", " ")


def when_text(t: datetime, tz_name: str, now: datetime) -> str:
    """"Today 16:00 (Tokyo)", "Tomorrow 09:00 (Tokyo)", "Mon 7 Dec 09:00 (Tokyo)"."""
    tz = ZoneInfo(tz_name)
    local, today = t.astimezone(tz), now.astimezone(tz).date()
    if local.date() == today:
        day = "Today"
    elif local.date() == today + timedelta(days=1):
        day = "Tomorrow"
    else:
        day = f"{local:%a} {local.day} {local:%b}" + (f" {local.year}" if local.year != today.year else "")
    return f"{day} {local:%H:%M} ({city(tz_name)})"


def repeat_text(repeat: dict | None) -> str:
    if not repeat:
        return ""
    if repeat["freq"] == "minutes":
        n = repeat["every"]
        return f"every {n // 60} hours" if n % 60 == 0 and n >= 120 else ("every hour" if n == 60 else
                                                                         f"every {n} minutes")
    at = f" at {repeat['at']}" if repeat.get("at") else ""
    if repeat["freq"] == "daily":
        return ("every day" if repeat["every"] == 1 else f"every {repeat['every']} days") + at
    days = repeat["days"]
    names = "weekday" if days == list(DAYS[:5]) else "/".join(days)
    return ("every " if repeat["every"] == 1 else f"every {repeat['every']} weeks on ") + names + at


# ---------------------------------------------------------------- the engine

class Jobs:
    def __init__(self, conn, limits, *, clock: Clock | None = None, sender: Sender | None = None,
                 sleep=asyncio.sleep):
        self.conn, self.limits = conn, limits
        self.clock = clock or Clock()
        self.sender = sender
        self.sleep = sleep                      # the retry waits (tests: instant)
        self.wake = asyncio.Event()
        self._ticking = asyncio.Lock()
        self.cards = None                       # async (job, due, late) -> activity: the reminder card (set by app)
        self.answers = None                     # Max's Answers (the chase sweep and digest use it; max/agent/sweeps)
        self.every_tick: list[Callable[[datetime], Awaitable]] = []   # cheap checks on every tick (silence = OK)
        self.health = {"last_tick": None, "sent": 0, "failed": 0, "problem": None}

    # ------------------------------------------------ settings
    def hours(self) -> Hours:
        return Hours(self.limits.get().time)

    def team_tz(self) -> str:
        return self.limits.get().time.team_timezone

    # ------------------------------------------------ adding, listing, cancelling
    def add(self, kind_name: str, *, due_at: datetime, tz: str | None = None, owner: str = "", owner_name: str = "",
            person: str = "", person_name: str = "", conversation: str = "", service_url: str = "",
            bot_id: str = "", place_name: str = "", text: str = "", repeat: dict | None = None,
            data: dict | None = None) -> dict:
        lim = self.limits.get().jobs
        if kind_name not in KINDS:
            raise JobError(f"Unknown job kind {kind_name!r}.")
        if not person and not conversation and not KINDS[kind_name].system:
            raise JobError("A job needs a person or a conversation to go to.")
        if owner and self.active_count(owner) >= lim.active_per_person:
            raise JobError(f"You already have {lim.active_per_person} active reminders and jobs (the limit). "
                           "Cancel one first.")
        tz = tz or self.team_tz()
        if repeat:
            repeat = check_repeat({**repeat, "start": repeat.get("start") or iso(due_at)}, lim.min_repeat_min)
        now = iso(self.clock.now())
        cur = self.conn.execute(
            """INSERT INTO jobs (kind, owner, owner_name, person, person_name, conversation, service_url, bot_id,
                                 place_name, text, data, due_at, tz, repeat, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)""",
            (kind_name, owner, owner_name, person, person_name, conversation, service_url, bot_id, place_name, text,
             json.dumps(data or {}, ensure_ascii=False), iso(due_at), tz,
             json.dumps(repeat) if repeat else "", now, now))
        self.wake.set()                          # "in 1 minute" works: the loop looks at once
        return self.get(cur.lastrowid)

    def ensure_system(self, kind_name: str, *, at: str, days: list[str] | None = None, data: dict | None = None) -> dict:
        """A system job (chase sweep, digest) once: every work day (or these days) at `at`, team time. Changes of
        `at` / days in the settings: call again, the job follows."""
        tz = ZoneInfo(self.team_tz())
        days = days or [DAYS[d] for d in sorted(self.limits.get().time.days)]
        now = self.clock.now()
        start = at_local(now.astimezone(tz).date(), at, tz)
        repeat = {"freq": "weekly", "every": 1, "days": days, "at": at, "start": iso(start - timedelta(days=7)),
                  "until": ""}
        first = next_time(repeat, tz, now)
        row = self.conn.execute("SELECT * FROM jobs WHERE kind = ? AND owner = '' AND status IN "
                                "('pending', 'running', 'paused')", (kind_name,)).fetchone()
        if row is not None:
            old = json.loads(row["repeat"] or "{}")
            if old.get("at") != at or old.get("days") != days or row["tz"] != self.team_tz():
                self.conn.execute("UPDATE jobs SET repeat = ?, due_at = ?, tz = ?, updated_at = ? WHERE id = ?",
                                  (json.dumps(repeat), iso(first), self.team_tz(), iso(now), row["id"]))
            return self.get(row["id"])
        return self.add(kind_name, due_at=first, tz=self.team_tz(), repeat=repeat, data=data)

    def get(self, job_id: int) -> dict | None:
        r = self.conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return _row(r)

    def active_count(self, owner: str) -> int:
        return self.conn.execute(f"SELECT COUNT(*) FROM jobs WHERE owner = ? AND status IN {ACTIVE}",
                                 (owner,)).fetchone()[0]

    def mine(self, person: str) -> list[dict]:
        """Active jobs a person set, or that go to them, soonest first."""
        if not person:
            return []                            # never Max's own system jobs
        return [_row(r) for r in self.conn.execute(
            f"SELECT * FROM jobs WHERE (owner = ? OR person = ?) AND status IN {ACTIVE} AND kind != 'notice' "
            "ORDER BY due_at, id",
            (person, person))]

    def cancel(self, job_id: int, *, by: str, lead: bool = False) -> tuple[bool, str]:
        """Who may cancel (05-tools.md Part 4): who set it, the person it is for (their own reminders), or the team
        lead. Returns (done, words for the model)."""
        job = self.get(job_id)
        if job is None or job["status"] not in ACTIVE or not by:
            return False, f"There is no active job {job_id}."
        if by not in (job["owner"], job["person"]) and not lead:
            who = job["owner_name"] or "the person who set it"
            return False, f"Only {who} (who set it) or the team lead can cancel job {job_id}. Ask them."
        self.conn.execute("UPDATE jobs SET status = 'cancelled', lease_until = NULL, updated_at = ? WHERE id = ?",
                          (iso(self.clock.now()), job_id))
        return True, f"Cancelled: {job['text'] or job['kind']}."

    # ------------------------------------------------ the loop
    async def loop(self) -> None:
        while True:
            self.wake.clear()                    # before the tick: a job added during it wakes the next round
            try:
                await self.tick(self.clock.now())
            except Exception as e:
                log.exception("jobs tick failed")
                self.health["problem"] = f"{type(e).__name__}: {str(e)[:150]}"
            try:
                await asyncio.wait_for(self.wake.wait(), self.limits.get().jobs.check_every_s)
            except asyncio.TimeoutError:
                pass

    async def tick(self, now: datetime | None = None) -> dict:
        """Everything due at `now`: each job claimed, its rule applied, sent once. One tick at a time in this
        program (the loop and the simulator's time travel may both ask)."""
        async with self._ticking:
            return await self._tick(utc(now or self.clock.now()))

    async def _tick(self, now: datetime) -> dict:
        self.health["last_tick"] = iso(now)
        report = {"sent": 0, "skipped": 0, "waiting": 0, "failed": 0}
        rows = self.conn.execute(
            "SELECT id FROM jobs WHERE (status = 'pending' AND due_at <= ?) OR "
            "(status = 'running' AND lease_until <= ?) ORDER BY due_at, id", (iso(now), iso(now))).fetchall()
        for (job_id,) in rows:
            job = self._claim(job_id, now)
            if job is None:
                continue                                       # another copy of Max took it
            try:
                report[await self._one(job, now)] += 1
            except Exception as e:                             # never stops the other jobs
                log.exception("job %s failed", job_id)
                report["failed"] += 1
                await self._failed(job, f"{type(e).__name__}: {str(e)[:150]}", now)
        for check in self.every_tick:
            try:
                await check(now)
            except Exception as e:
                log.exception("a tick check failed")
                self.health["problem"] = f"{type(e).__name__}: {str(e)[:150]}"
        return report

    def _claim(self, job_id: int, now: datetime) -> dict | None:
        """The lease counts from the claim itself (the clock), not from the start of a long tick (review)."""
        lease = iso(max(now, utc(self.clock.now())) + timedelta(seconds=self.limits.get().jobs.lease_s))
        r = self.conn.execute(
            """UPDATE jobs SET status = 'running', lease_until = ?, updated_at = ?
               WHERE id = ? AND ((status = 'pending' AND due_at <= ?) OR (status = 'running' AND lease_until <= ?))
               RETURNING *""", (lease, iso(now), job_id, iso(now), iso(now))).fetchone()
        return _row(r)

    def _due(self, job: dict, now: datetime) -> Due:
        due = parse(job["due_at"])
        if job["repeat"] and due < now:
            due = newest_missed(job["repeat"], ZoneInfo(job["tz"]), due, now)
        late_min = max(0.0, (now - due).total_seconds() / 60)
        return Due(at=due, late_min=late_min, late=late_min > self.limits.get().jobs.late_note_after_min,
                   key=f"job:{job['id']}:{iso(due)}")

    async def _one(self, job: dict, now: datetime) -> str:
        """One claimed job: the rules, then send. Returns what happened (sent / skipped / waiting)."""
        k = KINDS.get(job["kind"])
        due = self._due(job, now)
        if self.conn.execute("SELECT 1 FROM job_runs WHERE key = ?", (due.key,)).fetchone():
            self._advance(job, due, now)                       # sent before a crash: never twice
            return "skipped"
        if k is None:
            await self._failed(job, f"no runner for kind {job['kind']!r}", now)
            return "failed"
        hours = self.hours()
        if k.system:
            if not hours.same_work_day(due.at, now) and due.late and not k.keep_missed:
                self._record(due, job, "", "skipped: missed, not the same working day")
                self._advance(job, due, now)                    # the next sweep / week covers it
                return "skipped"
            if not hours.inside(now):
                self._wait(job, hours.send_time(now), now)
                return "waiting"
        if job["person"] and self.blocked(job["person"]):
            self._record(due, job, "", "not sent: they blocked Max")
            self._advance(job, due, now)
            return "skipped"
        if job["person"] and job["owner"] != job["person"] and not self._may_send_private(job["person"], now):
            self._wait(job, hours.next_start(now, after_today=True), now)   # over their limit: next work day
            return "waiting"
        try:
            note = await k.run(self, job, due)
        except (Blocked, NotInstalled) as e:
            if not job["person"]:                       # a channel or chat: Teams refused the post (403 / 404)
                self._record(due, job, "", "not sent: Teams refused the post there")
                self._advance(job, due, now)
                await self._tell_owner(job, f"I couldn't post your reminder in {job['place_name'] or 'that chat'}: "
                                            "I'm not in that channel or chat any more, or Teams didn't let me post "
                                            "there. Ask me to set it again somewhere else.")
                return "skipped"
            if isinstance(e, Blocked):
                self.block(job["person"], now)
                self._record(due, job, "", "not sent: they blocked Max")
                self._advance(job, due, now)
                await self._tell_owner(job, f"I couldn't send your reminder to {job['person_name'] or 'them'}: they "
                                            "turned off messages from me in Teams.")
                return "skipped"
            self._record(due, job, "", "not sent: Max isn't installed for them")
            self._advance(job, due, now)
            await self._tell_owner(job, f"I couldn't send your reminder to {job['person_name'] or 'them'}: I'm not "
                                        "installed for them in Teams yet. Ask them to add me.")
            return "skipped"
        if job["person"] and job["owner"] != job["person"]:
            self.count_private(job["person"], job["kind"], now)
        self._record(due, job, note or "", "sent")
        self.health["sent"] += 1
        self._advance(job, due, now)
        return "sent"

    def _record(self, due: Due, job: dict, message_id: str, note: str) -> None:
        self.conn.execute("INSERT OR IGNORE INTO job_runs (key, job_id, due_at, sent_at, message_id, note) "
                          "VALUES (?, ?, ?, ?, ?, ?)", (due.key, job["id"], iso(due.at), iso(self.clock.now()),
                                                        message_id or "", note))

    def _advance(self, job: dict, due: Due, now: datetime) -> None:
        """After a run: the next time of a repeat (never one in the past: no burst after downtime), else done."""
        nxt = next_time(job["repeat"], ZoneInfo(job["tz"]), max(due.at, now)) if job["repeat"] else None
        data = json.dumps({k: v for k, v in job["data"].items() if k != "first_due"}, ensure_ascii=False)
        if nxt is None:
            self.conn.execute("UPDATE jobs SET status = 'done', lease_until = NULL, fails = 0, data = ?, "
                              "updated_at = ? WHERE id = ?", (data, iso(now), job["id"]))
        else:
            self.conn.execute("UPDATE jobs SET status = 'pending', due_at = ?, lease_until = NULL, fails = 0, "
                              "data = ?, updated_at = ? WHERE id = ?", (iso(nxt), data, iso(now), job["id"]))

    def _wait(self, job: dict, until: datetime, now: datetime) -> None:
        """Not now (outside working hours, over a limit): the same run later, never dropped. The original due time
        stays in data so the message can still say when it was for."""
        data = {**job["data"], "first_due": job["data"].get("first_due") or job["due_at"]}
        self.conn.execute("UPDATE jobs SET status = 'pending', due_at = ?, lease_until = NULL, data = ?, "
                          "updated_at = ? WHERE id = ?", (iso(until), json.dumps(data, ensure_ascii=False), iso(now),
                                                          job["id"]))

    async def _failed(self, job: dict, error: str, now: datetime) -> None:
        """Tried again at the next check; after [jobs] fail_pause_after failures in a row: paused, owner told."""
        self.health["failed"] += 1
        self.health["problem"] = f"job {job['id']}: {error}"
        fails = job["fails"] + 1
        pause = fails >= self.limits.get().jobs.fail_pause_after
        self.conn.execute("UPDATE jobs SET status = ?, fails = ?, last_error = ?, lease_until = NULL, updated_at = ? "
                          "WHERE id = ?", ("paused" if pause else "pending", fails, error, iso(now), job["id"]))
        if pause:
            await self._tell_owner(job, f"I paused your {('reminder “' + job['text'] + '”') if job['text'] else 'job'}"
                                        f": it failed {fails} times. Ask me to set it again when you want.")

    async def _tell_owner(self, job: dict, text: str) -> None:
        """A short private note to whoever set the job (never to the recipient; system jobs: the log only). One of
        Max's own messages: inside working hours and within the owner's daily private limit, else it waits (a
        "notice" job) for the next possible time."""
        if not job["owner"] or self.sender is None or self.blocked(job["owner"]):
            log.warning("job %s: %s", job["id"], text)
            return
        now = utc(self.clock.now())
        hours = self.hours()
        if not hours.inside(now) or not self._may_send_private(job["owner"], now):
            when = hours.next_start(now, after_today=hours.inside(now))
            self.add("notice", due_at=when, person=job["owner"], person_name=job["owner_name"], text=text,
                     service_url=job["service_url"], bot_id=job["bot_id"])
            return
        from max.teams.answer import plain_activity
        try:
            await send_with_retry(lambda: self.sender.to_person(job["owner"], plain_activity(text)), sleep=self.sleep)
            self.count_private(job["owner"], "notice", now)
        except Blocked:
            self.block(job["owner"], now)
        except Exception as e:
            log.warning("could not tell %s about job %s: %s", job["owner_name"], job["id"], e)

    # ------------------------------------------------ private-message limit and blocked people
    def _day(self, now: datetime) -> str:
        return f"{now.astimezone(ZoneInfo(self.team_tz())):%Y-%m-%d}"

    def private_today(self, person: str, now: datetime) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM private_sent WHERE person = ? AND day = ?",
                                 (person, self._day(now))).fetchone()[0]

    def _may_send_private(self, person: str, now: datetime) -> bool:
        cap = self.limits.get().messages.private_per_person_per_day
        return cap == 0 or self.private_today(person, now) < cap

    def count_private(self, person: str, kind_name: str, now: datetime) -> None:
        """A private message Max started himself (chases, briefs, notices, a reminder someone else set)."""
        self.conn.execute("INSERT INTO private_sent (person, day, kind, at) VALUES (?, ?, ?, ?)",
                          (person, self._day(now), kind_name, iso(now)))

    def blocked(self, person: str) -> bool:
        return self.conn.execute("SELECT 1 FROM blocked_people WHERE person = ?", (person,)).fetchone() is not None

    def block(self, person: str, now: datetime) -> None:
        """Teams said 403 MessageWritesBlocked: no proactive messages to them any more (until they write to Max)."""
        if person:
            self.conn.execute("INSERT OR REPLACE INTO blocked_people VALUES (?, 'blocked', ?)", (person, iso(now)))

    def unblock(self, person: str) -> None:
        """They wrote to Max again: messages may go to them again."""
        self.conn.execute("DELETE FROM blocked_people WHERE person = ?", (person,))

    # ------------------------------------------------ sending (used by the kinds)
    async def send(self, job: dict, activity) -> str | None:
        if self.sender is None:
            raise RuntimeError("no way to send (Teams not connected)")
        if job["person"]:
            return await send_with_retry(lambda: self.sender.to_person(
                job["person"], activity, service_url=job["service_url"], bot_id=job["bot_id"]), sleep=self.sleep)
        return await send_with_retry(lambda: self.sender.to_conversation(job, activity), sleep=self.sleep)

    # ------------------------------------------------ nightly housekeeping
    def purge(self, now: datetime | None = None) -> dict:
        """What jobs leave behind, after [memory] run_cards_days (like run cards): finished jobs, their "done once"
        keys, chase records of finished tasks, reminder and chase cards. Active jobs and open tasks' chase records
        stay (they stop things being sent twice)."""
        from max.store import cards as cs
        from max.store import plans as ps
        now = utc(now or self.clock.now())
        cut = iso(now - timedelta(days=self.limits.get().memory.run_cards_days))
        cut_cards = (now - timedelta(days=self.limits.get().memory.run_cards_days)).isoformat(timespec="seconds")
        jobs = self.conn.execute("DELETE FROM jobs WHERE status IN ('done', 'cancelled') AND updated_at < ?",
                                 (cut,)).rowcount
        runs = self.conn.execute("DELETE FROM job_runs WHERE sent_at < ? AND job_id NOT IN (SELECT id FROM jobs "
                                 f"WHERE status IN {ACTIVE})", (cut,)).rowcount
        sent = self.conn.execute("DELETE FROM private_sent WHERE at < ?", (cut,)).rowcount
        return {"jobs": jobs, "job_runs": runs, "private_sent": sent, "chases": ps.purge_chases(self.conn, cut),
                "job_cards": cs.purge_job_cards(self.conn, cut_cards)}

    # ------------------------------------------------ simulator only: the clock went back
    def rewind(self, now: datetime | None = None) -> dict:
        """The simulator's time travel was undone (Back, Reset world): what Max did in that travelled future is
        forgotten (its "done once" keys, private-message counts, chase records) and repeating jobs go back to their
        next real time, so the same day can be travelled to again. A real wait (outside hours, over a limit) and
        one-off jobs stay. Real time never goes back: only the simulator calls this."""
        now = utc(now or self.clock.now())
        cut = iso(now)
        report = {"job_runs": self.conn.execute("DELETE FROM job_runs WHERE due_at > ?", (cut,)).rowcount,
                  "private_sent": self.conn.execute("DELETE FROM private_sent WHERE at > ?", (cut,)).rowcount,
                  "chases": self.conn.execute("DELETE FROM chases WHERE at > ?", (cut,)).rowcount, "moved": 0}
        rows = self.conn.execute("SELECT * FROM jobs WHERE status IN ('pending', 'paused') AND repeat != '' "
                                 "AND due_at > ?", (cut,)).fetchall()
        for r in rows:
            job = _row(r)
            first = job["data"].get("first_due")
            if first and first <= cut:
                continue                                    # a real wait: it keeps its time
            last = self.conn.execute("SELECT MAX(due_at) FROM job_runs WHERE job_id = ?", (job["id"],)).fetchone()[0]
            after = max(now - timedelta(seconds=1), parse(last)) if last else now - timedelta(seconds=1)
            back = next_time(job["repeat"], ZoneInfo(job["tz"]), after)   # never one that already ran
            if back is not None and back < parse(job["due_at"]):
                data = json.dumps({k: v for k, v in job["data"].items() if k != "first_due"}, ensure_ascii=False)
                self.conn.execute("UPDATE jobs SET due_at = ?, data = ?, updated_at = ? WHERE id = ?",
                                  (iso(back), data, cut, job["id"]))
                report["moved"] += 1
        if any(report.values()):
            log.info("time travel undone: %s", report)
        return report

    # ------------------------------------------------ the "Later" button
    def later(self, job_id: int, choice: str, now: datetime | None = None) -> dict:
        """Later on a reminder: 'hour' ([jobs] later_min) or 'tomorrow' (the next work day's start). A new one-off
        reminder with the same text and place (a repeating one keeps its own times)."""
        job = self.get(job_id)
        if job is None:
            raise JobError("That reminder is gone.")
        now = utc(now or self.clock.now())
        if choice == "tomorrow":
            when = self.hours().next_start(now, after_today=True)
        else:
            when = now + timedelta(minutes=self.limits.get().jobs.later_min)
        return self.add("reminder", due_at=when, tz=job["tz"], owner=job["owner"], owner_name=job["owner_name"],
                        person=job["person"], person_name=job["person_name"], conversation=job["conversation"],
                        service_url=job["service_url"], bot_id=job["bot_id"], place_name=job["place_name"],
                        text=job["text"], data={"later_of": job_id})


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    d["data"] = json.loads(d.get("data") or "{}")
    d["repeat"] = json.loads(d["repeat"]) if d.get("repeat") else None
    return d


# ---------------------------------------------------------------- reminders (a person's own job kind)

def reminder_text(job: dict, due: Due, now: datetime) -> str:
    """The reminder, by code template (no AI at send time)."""
    lines = [f"⏰ Reminder: {job['text']}"]
    if job["owner"] and job["person"] and job["owner"] != job["person"]:
        lines[0] = f"⏰ {job['owner_name'] or 'A teammate'} asked me to remind you: {job['text']}"
    elif job["owner"] and not job["person"] and job["owner_name"]:
        lines[0] += f" (set by {job['owner_name']})"
    tz = ZoneInfo(job["tz"])
    if job["data"].get("first_due"):                  # it waited (a daily message limit): say when it was for
        lines.append(f"(this was for {when_text(parse(job['data']['first_due']), job['tz'], now)})")
    elif due.late:
        lines.append(f"(late: you asked for {due.at.astimezone(tz):%H:%M}, I was offline)")
    if job["repeat"]:
        lines.append(f"Repeats {repeat_text(job['repeat'])}.")
    return "\n".join(lines)


@kind("reminder", system=False)
async def send_reminder(engine: Jobs, job: dict, due: Due) -> str:
    now = engine.clock.now()
    text = reminder_text(job, due, now)
    activity = await engine.cards(job, due, text) if engine.cards is not None else None
    if activity is None:
        from max.teams.answer import plain_activity
        activity = plain_activity(text)
    message_id = await engine.send(job, activity)
    return message_id or ""


@kind("notice", system=True, keep_missed=True)
async def send_notice(engine: Jobs, job: dict, due: Due) -> str:
    """A note about someone's job (paused, couldn't be sent) that had to wait for working hours or their limit."""
    from max.teams.answer import plain_activity
    return await engine.send(job, plain_activity(job["text"])) or ""


# ---------------------------------------------------------------- Teams, for the app

class AppSender:
    """Sends through Max's Teams connection (max/app.py): a person's 1:1 chat (opened by Max if needed), or a
    conversation the job was set in."""

    def __init__(self, answers):
        self.answers = answers

    async def to_person(self, person: str, activity, service_url: str = "", bot_id: str = "") -> str | None:
        out, _ = await self.answers._personal_out(person, service_url, bot_id)
        if out is None:
            raise NotInstalled("no 1:1 chat with this person")
        return await self._post(out, activity)

    async def to_conversation(self, job: dict, activity) -> str | None:
        if self.answers.out_to is None:
            raise RuntimeError("Teams not connected")
        out = self.answers.out_to({"service_url": job["service_url"], "bot_id": job["bot_id"]}, job["conversation"])
        return await self._post(out, activity)

    async def _post(self, out, activity) -> str | None:
        sent = await out.post(self.answers._styled(activity))  # errors go up: the retry helper sorts them
        sync = getattr(self.answers.knowledge, "sync", None)
        if sent and sync is not None:
            sync.expect_echo(sent)                              # must come back as a change note (echo test)
        return sent


def personal_note(job: dict, now: datetime) -> str:
    """For the list: when, what, where."""
    where = f" (to {job['person_name']})" if job["person"] and job["owner"] != job["person"] else \
        ("" if job["person"] else f" (in {job['place_name'] or 'a chat'})")
    rep = f", repeats {repeat_text(job['repeat'])}" if job["repeat"] else ""
    paused = " [paused]" if job["status"] == "paused" else ""
    return f"#{job['id']} {when_text(parse(job['due_at']), job['tz'], now)}: {job['text']}{where}{rep}{paused}"
