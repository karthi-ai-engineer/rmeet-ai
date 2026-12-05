"""Step 8a: the job engine, reminders, working hours, the clock. Offline, a fake clock and a fake Teams; no AI."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest

from limits import LimitsStore
from max.agent import jobs as jobs_mod
from max.agent import reminder_cards, tools
from max.agent.jobs import Jobs, JobError
from max.clock import Clock, Hours, at_local, iso, next_local, parse
from max.store.db import connect
from max.teams.send import Blocked, NotInstalled, send_with_retry

TOKYO = ZoneInfo("Asia/Tokyo")
BERLIN = ZoneInfo("Europe/Berlin")


def tokyo(y, mo, d, h, mi=0) -> datetime:
    return datetime(y, mo, d, h, mi, tzinfo=TOKYO).astimezone(timezone.utc)


class FakeClock(Clock):
    def __init__(self, now: datetime):
        super().__init__()
        self.t = now

    def now(self) -> datetime:
        return self.t


class FakeSender:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []
        self.errors: list[Exception] = []      # raised in order, one per call

    def _text(self, activity) -> str:
        if getattr(activity, "attachments", None):
            body = activity.attachments[0].content["body"]
            return "\n".join(b.get("text", "") for b in body)
        return activity.text

    async def _go(self, where, activity):
        if self.errors:
            raise self.errors.pop(0)
        self.sent.append((where, self._text(activity)))
        return f"m{len(self.sent)}"

    async def to_person(self, person, activity, **kw):
        return await self._go(f"person:{person}", activity)

    async def to_conversation(self, job, activity):
        return await self._go(f"conv:{job['conversation']}", activity)


class HttpErr(Exception):
    def __init__(self, status, text=""):
        super().__init__(f"{status}")
        self.response = httpx.Response(status, text=text)


async def no_sleep(s):
    no_sleep.waits.append(s)


no_sleep.waits = []


@pytest.fixture
def eng(tmp_path):
    conn = connect(tmp_path / "max.db")
    clock = FakeClock(tokyo(2026, 12, 2, 8, 0))         # a Wednesday
    e = Jobs(conn, LimitsStore(), clock=clock, sender=FakeSender(), sleep=no_sleep)
    yield e
    conn.close()


def run(coro):
    return asyncio.run(coro)


def tick(e, at):
    e.clock.t = at
    return run(e.tick(at))


def remind(e, due, *, owner="karthi", person="karthi", text="call Northwind", **kw):
    return e.add("reminder", due_at=due, tz="Asia/Tokyo", owner=owner, owner_name=owner.title(), person=person,
                 person_name=person.title(), text=text, **kw)


# ---------------------------------------------------------------- time maths

def test_seconds_until_is_right_across_a_daylight_saving_change():
    from max.knowledge.sync import seconds_until
    now = datetime(2026, 3, 28, 12, 0, tzinfo=BERLIN)            # the day before summer time starts
    assert seconds_until("09:00", now) == 20 * 3600               # the old code said 21 h (75,600 s)
    assert seconds_until("02:00", datetime(2026, 11, 30, 1, 0, tzinfo=TOKYO)) == 3600


def test_a_time_that_does_not_exist_moves_forward_and_a_doubled_one_is_the_first():
    spring = at_local(datetime(2026, 3, 29).date(), "02:30", BERLIN)
    assert spring.astimezone(BERLIN).strftime("%H:%M") == "03:30"
    autumn = at_local(datetime(2026, 10, 25).date(), "02:30", BERLIN)
    assert autumn == datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc)        # 02:30 CEST, the first one
    assert next_local("09:00", tokyo(2026, 12, 2, 10), TOKYO) == tokyo(2026, 12, 3, 9)


def test_working_hours_and_days():
    h = Hours(LimitsStore().get().time)
    assert not h.inside(tokyo(2026, 12, 2, 8, 59)) and h.inside(tokyo(2026, 12, 2, 9, 0))
    assert not h.inside(tokyo(2026, 12, 2, 18, 1))
    assert h.next_start(tokyo(2026, 12, 2, 18, 1)) == tokyo(2026, 12, 3, 9)
    assert h.next_start(tokyo(2026, 12, 4, 18, 1)) == tokyo(2026, 12, 7, 9)            # Friday evening -> Monday
    assert not h.inside(tokyo(2026, 12, 5, 10))                                         # Saturday


def test_the_time_settings_are_checked(tmp_path):
    own = tmp_path / "own.toml"
    own.write_text('[time]\nteam_timezone = "Mars/Olympus"\n', encoding="utf-8")
    store = LimitsStore(user_file=own)
    assert store.get().time.team_timezone == "Asia/Tokyo" and "unknown time zone" in store.problem
    own.write_text('[time]\nwork_start = "18:00"\nwork_end = "09:00"\n', encoding="utf-8")
    store.get()
    assert "work_end must be after work_start" in store.problem


def test_the_sim_clock_offset_is_shared_through_a_file(tmp_path, monkeypatch):
    from teams_sim.cloud import clock as sim_clock
    f = tmp_path / "c.json"
    monkeypatch.setenv("SIM_CLOCK_FILE", str(f))
    max_clock = Clock(offset_file=f)
    assert sim_clock.set_offset(0) == 0 and not f.exists()          # nothing written until someone travels
    sim_clock.jump("hour")
    assert 3590 < max_clock.offset_s() < 3610
    assert abs((max_clock.now() - sim_clock.now()).total_seconds()) < 2
    sim_clock.jump("back")
    assert max_clock.offset_s() == 0


# ---------------------------------------------------------------- reminders: once, missed, repeats

def test_a_reminder_is_sent_at_its_time_and_only_once(eng):
    remind(eng, tokyo(2026, 12, 2, 9))
    assert tick(eng, tokyo(2026, 12, 2, 8, 59))["sent"] == 0
    assert tick(eng, tokyo(2026, 12, 2, 9, 0))["sent"] == 1
    assert tick(eng, tokyo(2026, 12, 2, 9, 1))["sent"] == 0
    assert eng.sender.sent == [("person:karthi", "⏰ Reminder: call Northwind")]


def test_a_reminder_missed_while_max_was_off_is_still_sent_marked_late(eng):
    remind(eng, tokyo(2026, 12, 2, 3))                  # "at 3 AM": a time the person picked is kept
    tick(eng, tokyo(2026, 12, 2, 9, 0))
    assert eng.sender.sent[0][1] == "⏰ Reminder: call Northwind\n(late: you asked for 03:00, I was offline)"


def test_a_few_minutes_late_is_not_called_late(eng):
    remind(eng, tokyo(2026, 12, 2, 9))
    tick(eng, tokyo(2026, 12, 2, 9, 3))
    assert "late" not in eng.sender.sent[0][1]


def test_a_missed_repeat_sends_once_for_the_newest_time_then_goes_on_normally(eng):
    job = remind(eng, tokyo(2026, 11, 28, 9), repeat={"freq": "daily", "every": 1, "at": "09:00"})
    tick(eng, tokyo(2026, 12, 2, 10, 0))                # 5 missed days
    assert len(eng.sender.sent) == 1 and "you asked for 09:00" in eng.sender.sent[0][1]
    assert parse(eng.get(job["id"])["due_at"]) == tokyo(2026, 12, 3, 9)
    tick(eng, tokyo(2026, 12, 3, 9, 0))
    assert len(eng.sender.sent) == 2 and "late" not in eng.sender.sent[1][1]


def test_a_daily_repeat_keeps_its_local_time_across_daylight_saving(eng):
    job = eng.add("reminder", due_at=datetime(2026, 3, 28, 9, tzinfo=BERLIN), tz="Europe/Berlin", owner="k",
                  person="k", text="stand-up", repeat={"freq": "daily", "every": 1, "at": "09:00"})
    tick(eng, datetime(2026, 3, 28, 9, tzinfo=BERLIN))
    nxt = parse(eng.get(job["id"])["due_at"])
    assert nxt.astimezone(BERLIN).strftime("%d %H:%M") == "29 09:00"
    assert nxt == datetime(2026, 3, 29, 7, tzinfo=timezone.utc)        # 09:00 CEST, not 08:00


def test_weekly_and_minute_repeats_and_until():
    rep = jobs_mod.check_repeat({"freq": "weekly", "days": ["Mon", "Thu"], "at": "09:00",
                                 "start": iso(tokyo(2026, 12, 3, 9)), "until": "2026-12-10"}, 15)
    assert jobs_mod.next_time(rep, TOKYO, tokyo(2026, 12, 3, 9)) == tokyo(2026, 12, 7, 9)
    assert jobs_mod.next_time(rep, TOKYO, tokyo(2026, 12, 7, 9)) == tokyo(2026, 12, 10, 9)
    assert jobs_mod.next_time(rep, TOKYO, tokyo(2026, 12, 10, 9)) is None                 # past 'until'
    m = jobs_mod.check_repeat({"freq": "minutes", "every": 30, "start": iso(tokyo(2026, 12, 2, 9))}, 15)
    assert jobs_mod.next_time(m, TOKYO, tokyo(2026, 12, 2, 9, 10)) == tokyo(2026, 12, 2, 9, 30)


def test_the_loop_wakes_at_once_when_a_job_is_added(eng):
    async def go():
        eng.clock.t = tokyo(2026, 12, 2, 9)
        task = asyncio.create_task(eng.loop())            # polls every 30 s (a setting) ...
        await asyncio.sleep(0.05)
        remind(eng, tokyo(2026, 12, 2, 9))                 # ... but a new job wakes it
        for _ in range(100):
            if eng.sender.sent:
                break
            await asyncio.sleep(0.01)
        task.cancel()
    run(go())
    assert len(eng.sender.sent) == 1


# ---------------------------------------------------------------- safety: claims, leases, restarts, failures

def test_a_job_is_claimed_once_and_a_crashed_one_is_taken_again_after_its_lease(eng):
    job = remind(eng, tokyo(2026, 12, 2, 9))
    now = tokyo(2026, 12, 2, 9)
    assert eng._claim(job["id"], now) is not None
    assert eng._claim(job["id"], now) is None                             # another copy of Max: no
    later = now + timedelta(seconds=LimitsStore().get().jobs.lease_s + 1)
    tick(eng, later)                                                       # the lease ran out: sent now
    assert len(eng.sender.sent) == 1


def test_after_a_crash_between_sending_and_finishing_it_is_never_sent_twice(eng):
    job = remind(eng, tokyo(2026, 12, 2, 9))
    now = tokyo(2026, 12, 2, 9)
    claimed = eng._claim(job["id"], now)
    eng._record(eng._due(claimed, now), claimed, "m1", "sent")             # sent, then Max died
    tick(eng, now + timedelta(hours=1))
    assert eng.sender.sent == [] and eng.get(job["id"])["status"] == "done"


def test_a_new_max_after_a_restart_finds_the_waiting_jobs(eng, tmp_path):
    remind(eng, tokyo(2026, 12, 2, 9))
    again = Jobs(connect(tmp_path / "max.db"), LimitsStore(), clock=FakeClock(tokyo(2026, 12, 2, 9)),
                 sender=FakeSender(), sleep=no_sleep)
    run(again.tick(tokyo(2026, 12, 2, 9)))
    assert len(again.sender.sent) == 1


def test_a_job_that_keeps_failing_is_paused_and_its_owner_told(eng):
    job = remind(eng, tokyo(2026, 12, 2, 9), owner="prince", person="karthi")
    for i in range(3):
        eng.sender.errors.append(RuntimeError("Teams is down"))
        tick(eng, tokyo(2026, 12, 2, 9, i))
    assert eng.get(job["id"])["status"] == "paused"
    assert eng.sender.sent[-1][0] == "person:prince" and "paused" in eng.sender.sent[-1][1]


def test_teams_rate_limits_are_retried_with_jitter():
    calls = []

    async def send():
        calls.append(1)
        if len(calls) < 3:
            raise HttpErr(429)
        return "m1"
    waits = []

    async def sleep(s):
        waits.append(s)
    assert run(send_with_retry(send, sleep=sleep, rand=lambda: 0.5)) == "m1"
    assert waits == [1.5, 3.0]
    with pytest.raises(Blocked):
        run(send_with_retry(lambda: (_ for _ in ()).throw(HttpErr(403, '{"code":"MessageWritesBlocked"}')),
                            sleep=sleep))


def test_a_person_who_blocked_max_gets_nothing_more_and_the_owner_is_told(eng):
    remind(eng, tokyo(2026, 12, 2, 9), owner="prince", person="karthi")
    eng.sender.errors.append(HttpErr(403, '{"error":{"code":"MessageWritesBlocked"}}'))
    tick(eng, tokyo(2026, 12, 2, 9))
    assert eng.blocked("karthi")
    assert eng.sender.sent == [("person:prince", eng.sender.sent[0][1])] and "turned off" in eng.sender.sent[0][1]
    remind(eng, tokyo(2026, 12, 2, 10), owner="karthi", person="karthi")
    tick(eng, tokyo(2026, 12, 2, 10))
    assert len(eng.sender.sent) == 1                                       # nothing more to them
    eng.unblock("karthi")                                                  # they wrote to Max again
    remind(eng, tokyo(2026, 12, 2, 11), owner="karthi", person="karthi")
    tick(eng, tokyo(2026, 12, 2, 11))
    assert eng.sender.sent[-1][0] == "person:karthi"


def test_max_not_installed_for_the_person_tells_the_owner(eng):
    remind(eng, tokyo(2026, 12, 2, 9), owner="prince", person="praga")
    eng.sender.errors.append(NotInstalled("no chat"))
    tick(eng, tokyo(2026, 12, 2, 9))
    assert eng.sender.sent[0][0] == "person:prince" and "not installed" in eng.sender.sent[0][1]
    assert not eng.blocked("praga")


# ---------------------------------------------------------------- limits

def test_active_jobs_per_person_and_repeat_frequency_are_limits(eng, tmp_path, monkeypatch):
    own = tmp_path / "limits.toml"
    own.write_text("[jobs]\nactive_per_person = 2\nmin_repeat_min = 30\n", encoding="utf-8")
    eng.limits = LimitsStore(user_file=own)
    remind(eng, tokyo(2026, 12, 2, 9))
    remind(eng, tokyo(2026, 12, 2, 10))
    with pytest.raises(JobError, match="2 active"):
        remind(eng, tokyo(2026, 12, 2, 11))
    with pytest.raises(JobError, match="30 minutes"):
        remind(eng, tokyo(2026, 12, 2, 11), owner="rachitaa", repeat={"freq": "minutes", "every": 15})


def test_reminders_from_others_count_toward_the_daily_private_limit_and_wait_for_the_next_work_day(eng):
    for i in range(4):
        remind(eng, tokyo(2026, 12, 2, 10, i), owner="prince", person="karthi", text=f"r{i}")
    remind(eng, tokyo(2026, 12, 2, 10, 5), owner="karthi", person="karthi", text="own")   # own: never limited
    tick(eng, tokyo(2026, 12, 2, 10, 10))
    assert [t.split(": ", 1)[1].split("\n")[0] for _, t in eng.sender.sent] == ["r0", "r1", "r2", "own"]
    tick(eng, tokyo(2026, 12, 3, 9, 0))                                    # waited, never dropped
    assert "r3" in eng.sender.sent[-1][1] and "this was for Yesterday" not in eng.sender.sent[-1][1]
    assert "(this was for" in eng.sender.sent[-1][1]


@jobs_mod.kind("test_sweep", system=True)
async def _sweep(engine, job, due):
    await engine.send(job, __import__("max.teams.answer", fromlist=["plain_activity"]).plain_activity("sweep"))
    return ""


def test_system_jobs_stay_in_working_hours_and_run_late_only_on_the_same_work_day(eng):
    job = eng.ensure_system("test_sweep", at="09:00")
    eng.conn.execute("UPDATE jobs SET conversation = 'c1' WHERE id = ?", (job["id"],))
    assert parse(job["due_at"]) == tokyo(2026, 12, 2, 9)
    tick(eng, tokyo(2026, 12, 2, 11))                                     # 2 h late, same work day: runs
    assert eng.sender.sent == [("conv:c1", "sweep")]
    tick(eng, tokyo(2026, 12, 4, 19))                                     # Thursday's + Friday's missed: skipped
    assert len(eng.sender.sent) == 1
    assert parse(eng.get(job["id"])["due_at"]) == tokyo(2026, 12, 7, 9)  # next: Monday 09:00
    assert eng.ensure_system("test_sweep", at="09:00")["id"] == job["id"]   # once only


def test_undone_time_travel_is_forgotten_so_the_same_day_runs_again(eng):
    """Bug (Step 10 browser round): one browser test travelled to Monday 09:44, the sweep ran there (nothing to do) and
    moved on to Tuesday; Reset world put the clock back, but Max kept "Monday done" and "next: Tuesday", so the next
    test's trip to Monday 09:00 never ran it. Back in the simulator = that future is forgotten."""
    from max.store import plans as ps
    job = eng.ensure_system("test_sweep", at="09:00")
    eng.conn.execute("UPDATE jobs SET conversation = 'c1' WHERE id = ?", (job["id"],))
    wait = remind(eng, tokyo(2026, 12, 2, 7))                             # a real wait: never moved
    eng.conn.execute("UPDATE jobs SET data = ? WHERE id = ?",
                     ('{"first_due": "2026-12-01T22:00:00Z"}', wait["id"]))
    later = remind(eng, tokyo(2026, 12, 20, 9))                           # a one-off in the future: never moved
    tick(eng, tokyo(2026, 12, 7, 9, 44))                                  # travel: Monday's run
    assert eng.sender.sent[-1] == ("conv:c1", "sweep")
    eng.count_private("rachitaa", "chase", tokyo(2026, 12, 7, 9, 44))
    ps.set_chase(eng.conn, task_id=1, stage="before", due="2026-12-08", person="rachitaa", state="sent",
                 day="2026-12-07", at=iso(tokyo(2026, 12, 7, 9, 44)))
    eng.count_private("rachitaa", "chase", tokyo(2026, 12, 1, 9))          # the real past stays
    assert parse(eng.get(job["id"])["due_at"]) == tokyo(2026, 12, 8, 9)

    eng.clock.t = tokyo(2026, 12, 2, 8)                                    # back to the real time
    report = eng.rewind()
    assert report["job_runs"] >= 1 and report["moved"] == 1
    assert parse(eng.get(job["id"])["due_at"]) == tokyo(2026, 12, 2, 9)   # the next real one
    assert eng.private_today("rachitaa", tokyo(2026, 12, 7, 10)) == 0
    assert eng.private_today("rachitaa", tokyo(2026, 12, 1, 10)) == 1
    assert ps.chase_rows(eng.conn, 1, "2026-12-08") == {}
    assert eng.get(wait["id"])["due_at"] == iso(tokyo(2026, 12, 2, 7))
    assert eng.get(later["id"])["due_at"] == iso(tokyo(2026, 12, 20, 9))
    assert eng.rewind()["moved"] == 0                                      # twice: nothing more

    n = len(eng.sender.sent)
    tick(eng, tokyo(2026, 12, 7, 9))                                       # the same Monday again: runs again
    assert eng.sender.sent[n:].count(("conv:c1", "sweep")) == 1


def test_going_forward_never_rewinds_anything(eng):
    job = eng.ensure_system("test_sweep", at="09:00")
    eng.conn.execute("UPDATE jobs SET conversation = 'c1' WHERE id = ?", (job["id"],))
    tick(eng, tokyo(2026, 12, 2, 9))
    assert eng.rewind() == {"job_runs": 0, "private_sent": 0, "chases": 0, "moved": 0}
    assert parse(eng.get(job["id"])["due_at"]) == tokyo(2026, 12, 3, 9)


def test_a_system_job_due_outside_working_hours_waits_for_the_start(eng):
    job = eng.add("test_sweep", due_at=tokyo(2026, 12, 2, 7), conversation="c1")
    tick(eng, tokyo(2026, 12, 2, 7, 1))
    assert eng.sender.sent == [] and parse(eng.get(job["id"])["due_at"]) == tokyo(2026, 12, 2, 9)
    tick(eng, tokyo(2026, 12, 2, 9))
    assert eng.sender.sent == [("conv:c1", "sweep")]


# ---------------------------------------------------------------- the Later button

def test_later_moves_a_reminder_once(eng):
    from max.store import cards as cs
    job = remind(eng, tokyo(2026, 12, 2, 9))
    card = cs.new(eng.conn, run_id=None, kind="reminder", conversation="a:1", allowed=["karthi"], allowed_mri=[],
                  data={"job": job["id"], "text": "⏰ Reminder: call Northwind", "asker": "Karthi"})
    eng.clock.t = tokyo(2026, 12, 2, 9, 0)
    view = reminder_cards.view(card, eng)
    later = view["actions"][0]
    assert later["title"] == "Later" and [a["verb"] for a in later["card"]["actions"]] == ["later_hour",
                                                                                          "later_tomorrow"]
    kind, out = reminder_cards.action(eng.conn, card, "later_hour", "karthi", "Karthi", eng)
    assert kind == "card" and "Moved to Today 10:00 (Tokyo)" in str(out)
    kind, out = reminder_cards.action(eng.conn, cs.get(eng.conn, card["id"]), "later_tomorrow", "karthi", "Karthi", eng)
    assert len(eng.mine("karthi")) == 2                                   # the first click only
    new = eng.later(job["id"], "tomorrow")
    assert parse(new["due_at"]) == tokyo(2026, 12, 3, 9)


# ---------------------------------------------------------------- the tools

class Dir:
    conn = None

    async def directory(self):
        return [{"id": "prince", "displayName": "Prince Kumar"}, {"id": "praga", "displayName": "Praga S"},
                {"id": "pragathi", "displayName": "Pragathi R"}]

    async def team_owners(self, place):
        return ["lead"]


def tool_run(eng, *, asker="karthi", shared=False):
    return tools.Run(knowledge=Dir(), audience=frozenset({asker}), allowed=set(), tz=TOKYO, asker=asker,
                     asker_name=asker.title(), jobs=eng, conversation="19:chan;messageid=1", place_key="channel:t/c",
                     place_name="Sales > General", shared=shared)


def call(eng, name, args, **kw):
    return run(tools.call(tool_run(eng, **kw), name, args))


def test_tool_levels():
    assert tools.TOOLS["schedule_job"].level == "L2" and tools.TOOLS["cancel_job"].level == "L2"
    assert tools.TOOLS["list_jobs"].level == "L1"
    assert {"schedule_job", "list_jobs", "cancel_job"} <= {t.name for t in tools.for_task("answer")}


def test_schedule_reads_back_the_exact_time_with_the_time_zone(eng):
    eng.clock.t = tokyo(2026, 12, 2, 15, 0)
    r = call(eng, "schedule_job", {"text": "call Northwind", "in_minutes": 60})
    assert r.ok and "Today 16:00 (Tokyo)" in r.text and "1:1 chat" in r.text
    r = call(eng, "schedule_job", {"text": "send the deck", "day": "2026-12-04"})
    assert "Fri 4 Dec 09:00 (Tokyo)" in r.text                            # a day without a time: 09:00
    r = call(eng, "schedule_job", {"text": "x", "time": "10:00"})
    assert not r.ok and "already passed" in r.text
    r = call(eng, "schedule_job", {"text": "stand-up", "time": "09:30", "repeat": "weekdays"})
    assert "Tomorrow 09:30 (Tokyo)" in r.text and "every weekday at 09:30" in r.text
    r = call(eng, "schedule_job", {"text": "x", "repeat": "every_n_minutes", "every_minutes": 5})
    assert not r.ok and "15 minutes" in r.text


def test_schedule_for_this_chat_and_for_another_person(eng):
    eng.clock.t = tokyo(2026, 12, 2, 15, 0)
    call(eng, "schedule_job", {"text": "demo", "in_minutes": 5, "who": "this chat"})
    r = call(eng, "schedule_job", {"text": "send the forecast", "in_minutes": 5, "who": "Prince"})
    assert "to Prince Kumar, privately" in r.text
    assert not call(eng, "schedule_job", {"text": "x", "in_minutes": 5, "who": "Prag"}).ok      # two people match
    tick(eng, tokyo(2026, 12, 2, 15, 5))
    assert ("conv:19:chan;messageid=1", "⏰ Reminder: demo (set by Karthi)") in eng.sender.sent
    assert ("person:prince", "⏰ Karthi asked me to remind you: send the forecast") in eng.sender.sent


def test_remind_me_stays_private_whatever_the_model_picks(eng):
    """Step 11 final round (B01): "@Max remind me at 4pm to call Northwind" in Pricing; the model sometimes chose
    who='this chat' and the reminder went to the channel. "Remind me" with no shared place in the words is private;
    "remind us" / "remind everyone here" may still post in the chat."""
    def ask(text, who):
        r = tools.Run(knowledge=Dir(), audience=frozenset({"karthi"}), allowed=set(), tz=TOKYO, asker="karthi",
                      asker_name="Karthi", jobs=eng, conversation="19:chan;messageid=1", place_key="channel:t/c",
                      place_name="Sales > General", context=text + "\nPrince: earlier message for everyone here")
        return run(tools.call(r, "schedule_job", {"text": "call Northwind", "in_minutes": 60, "who": who}))

    eng.clock.t = tokyo(2026, 12, 2, 15, 0)
    assert "1:1 chat" in ask("@Max remind me at 4pm to call Northwind", "this chat").text
    assert "1:1 chat" in ask("remind me in an hour to call Northwind", "here").text
    assert ", here:" in ask("@Max remind us at 4pm to call Northwind", "this chat").text
    assert ", here:" in ask("remind me and everyone in this channel at 4pm", "this chat").text
    assert ", here:" in ask("yes, post it here", "this chat").text          # Max offered it (a blocked person)
    mine = [j for j in eng.mine("karthi") if j["person"] == "karthi"]
    assert len(mine) == 2


def test_list_and_cancel_keep_private_reminders_private_and_check_who_may_cancel(eng):
    eng.clock.t = tokyo(2026, 12, 2, 15, 0)
    call(eng, "schedule_job", {"text": "secret thing", "in_minutes": 60})
    call(eng, "schedule_job", {"text": "team demo", "in_minutes": 60, "who": "this chat"})
    shared = call(eng, "list_jobs", {}, shared=True).text
    assert "team demo" in shared and "secret thing" not in shared and "1 private reminder" in shared
    assert "secret thing" in call(eng, "list_jobs", {}).text
    r = call(eng, "cancel_job", {"job": 1}, asker="praga")
    assert not r.ok and "no reminder #1 you can cancel" in r.text and "Karthi" not in r.text
    r = call(eng, "cancel_job", {"job": 1}, asker="lead")                  # a lead: never someone's private one
    assert not r.ok
    r = call(eng, "cancel_job", {"job": 2}, asker="lead", shared=True)      # ... but one posted here, yes
    assert r.ok and "team demo" not in r.text
    assert call(eng, "cancel_job", {"job": 1}).ok
    assert eng.mine("karthi") == [] and eng.mine("") == []
    assert not eng.cancel(1, by="")[0]


def test_a_repeats_first_time_follows_its_days_and_until(eng):
    eng.clock.t = tokyo(2026, 12, 2, 8, 0)                                  # a Wednesday morning
    r = call(eng, "schedule_job", {"text": "plan", "time": "10:00", "repeat": "weekly", "repeat_days": ["Mon"]})
    assert "Mon 7 Dec 10:00 (Tokyo)" in r.text
    eng.clock.t = tokyo(2026, 12, 5, 8, 0)                                  # a Saturday
    r = call(eng, "schedule_job", {"text": "stand-up", "time": "10:00", "repeat": "weekdays"})
    assert "Mon 7 Dec 10:00 (Tokyo)" in r.text
    r = call(eng, "schedule_job", {"text": "x", "time": "10:00", "repeat": "daily", "until": "2026-12-01"})
    assert not r.ok and "ended" in r.text


def test_no_private_reminder_for_someone_who_blocked_max(eng):
    eng.clock.t = tokyo(2026, 12, 2, 15, 0)
    eng.block("karthi", eng.clock.t)
    r = call(eng, "schedule_job", {"text": "x", "in_minutes": 5})
    assert not r.ok and "this chat" in r.text


def test_later_at_the_limit_keeps_the_button(eng, tmp_path):
    from max.store import cards as cs
    own = tmp_path / "limits.toml"
    own.write_text("[jobs]\nactive_per_person = 1\n", encoding="utf-8")
    eng.limits = LimitsStore(user_file=own)
    job = remind(eng, tokyo(2026, 12, 2, 9))
    card = cs.new(eng.conn, run_id=None, kind="reminder", conversation="a:1", allowed=["karthi"], allowed_mri=[],
                  data={"job": job["id"], "text": "⏰ Reminder: x", "asker": "Karthi"})
    kind, out = reminder_cards.action(eng.conn, card, "later_hour", "karthi", "Karthi", eng)
    assert kind == "message" and "limit" in out
    assert cs.get(eng.conn, card["id"])["state"] == "open"


def test_a_long_downtime_finds_the_newest_missed_minute_repeat():
    rep = jobs_mod.check_repeat({"freq": "minutes", "every": 15, "start": iso(tokyo(2026, 1, 1, 9))}, 15)
    now = tokyo(2026, 12, 2, 9, 7)
    assert jobs_mod.newest_missed(rep, TOKYO, tokyo(2026, 1, 1, 9), now) == tokyo(2026, 12, 2, 9, 0)


def test_reminder_tools_are_not_offered_to_answer_tests():
    import inspect
    from max.agent import service
    src = inspect.getsource(service.Answers._run)
    assert '"schedule_job"' in src and '"cancel_job"' in src


def test_a_reminders_confirmation_reaches_the_fact_check_even_after_a_long_summary():
    """Browser check 2 Dec 2026: in a long 1:1 chat the thread summary filled the fact-check's evidence, the
    reminder's confirmation was cut off, and a true "Reminder set" was "fixed" into "I couldn't confirm"."""
    from types import SimpleNamespace
    from max.agent import checks
    summary = "\n".join(f"[S{i}] Decision: something long that was decided in this chat, number {i}" for i in range(400))
    confirm = "Reminder #7 set: Today 16:00 (Tokyo), here: “Call Northwind about the X9 quote”"
    run = SimpleNamespace(evidence=[summary, confirm])
    seen = checks.evidence_for_ai(run, "⏰ Reminder set for today at 16:00 (Tokyo): call Northwind about the X9 quote.")
    assert len(summary) > checks.EVIDENCE_CHARS and confirm in seen
