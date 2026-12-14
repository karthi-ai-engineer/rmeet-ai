"""Step 8 round 2: the chase sweep, "Stop these", the weekly digest, silence = OK on every tick, and lane A's open
review items. Offline and free: an injected clock, the real simulated world, a fake Teams; no AI."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from limits import LimitsStore
from max.agent import sweeps
from max.agent.jobs import AppSender, Jobs
from max.clock import parse
from max.knowledge.service import Knowledge
from max.plans import chases as ch
from max.plans import digest as dg
from max.store import cards as cs
from max.store import plans as ps
from max.teams.send import NotInstalled
from tests.unit.test_agent import ID, json_text, place
from tests.unit.test_agent import world  # noqa: F401 (the fixture)
from tests.unit.test_jobs import FakeClock, HttpErr, eng, no_sleep, remind, tick, tokyo  # noqa: F401 (eng: fixture)
from tests.unit.test_plans import fresh, make

WORK = {0, 1, 2, 3, 4}
CHANNEL = "Product Planning > New models"


# ---------------------------------------------------------------- the stages (pure)

def task(due, status="open", owner="r"):
    return {"status": status, "due": due, "owner": owner}


def test_the_stages_day_before_morning_after_and_two_working_days_late():
    wed = date(2026, 12, 2)
    assert ch.stage_of(task("2026-12-03"), wed, WORK) == "before"                  # due Thu: Wednesday
    assert ch.stage_of(task("2026-12-04"), wed, WORK) is None                      # due Fri: not yet
    assert ch.stage_of(task("2026-12-07"), date(2026, 12, 4), WORK) == "before"    # due Mon: on Friday
    assert ch.stage_of(task("2026-12-02"), wed, WORK) is None                      # due today: nothing more
    assert ch.stage_of(task("2026-12-02"), date(2026, 12, 3), WORK) == "after"     # the morning after
    assert ch.stage_of(task("2026-12-04"), date(2026, 12, 7), WORK) == "after"     # Fri due: Monday, 1 work day
    assert ch.stage_of(task("2026-12-04"), date(2026, 12, 8), WORK) == "owner_note"
    assert ch.stage_of(task("2026-12-03", status="done"), wed, WORK) is None
    assert ch.stage_of(task("2026-12-03", status="blocked"), wed, WORK) is None
    assert ch.stage_of(task("2026-12-03", owner=""), wed, WORK) is None            # no owner: nobody to remind
    assert ch.stage_of(task("2026-12-01", owner=""), date(2026, 12, 3), WORK) == "owner_note"


def test_the_words_are_kind_say_why_first_and_never_blame():
    why = ch.owner_why(2)
    assert why.startswith("You're getting this because") and "no pressure" in why
    words = " ".join([why, ch.OWNER_HELP, ch.plan_owner_why(1), ch.PLAN_OWNER_HELP]).lower()
    assert not any(w in words for w in ("overdue", "failed", "missed", "you forgot", "urgent"))


# ---------------------------------------------------------------- the sweep over the real world

class Sent:
    """Everything Max posted proactively: (conversation, activity), and message updates."""

    def __init__(self):
        self.log, self.updates = [], []

    @property
    def posted(self):
        return [a for _, a in self.log]

    @property
    def where(self):
        return [c for c, _ in self.log]


class To:
    def __init__(self, conversation, sent):
        self.conversation, self.sent = conversation, sent

    async def post(self, activity):
        self.sent.log.append((self.conversation, activity))
        return f"m{len(self.sent.log)}"

    async def update(self, message_id, activity):
        self.sent.updates.append((message_id, activity))

    async def members(self):
        return []

    async def typing(self):
        return None


def setup(world, tmp_path, meter, extra: str = ""):
    fresh(world)
    k = world["k"]
    for table in ("chases", "stopped_messages", "jobs", "job_runs", "private_sent", "blocked_people"):
        k.conn.execute(f"DELETE FROM {table}")
    k.conn.execute("DELETE FROM cards WHERE kind IN ('chase', 'reminder')")
    answers, _, _ = make(world, tmp_path, meter, [])
    private = Sent()
    answers.out_to = lambda run, conversation: To(conversation, private)
    if extra:
        f = tmp_path / "limits.toml"
        f.write_text(f.read_text(encoding="utf-8") + "\n" + extra + "\n", encoding="utf-8")
    eng = Jobs(k.conn, answers.limits, clock=FakeClock(tokyo(2026, 12, 2, 9)), sender=AppSender(answers),
               sleep=no_sleep)
    answers.jobs = eng
    sweeps.setup(eng, answers)
    return answers, eng, private


def plan_with(k, tasks: dict, owner="prince", where=CHANNEL) -> tuple[int, dict]:
    p = place(k, where)
    pid = ps.new_plan(k.conn, title="Launch plan", place_key=p["key"], conversation=f"{p['graph_id']};messageid=r1",
                      owner=ID(owner), owner_name=owner.capitalize())
    ids = {title: ps.add_task(k.conn, plan_id=pid, title=title, owner=ID(o) if o else "",
                              owner_name=o.capitalize() if o else "", due=due, confirmed=True, confirm_by=None,
                              offered=False) for title, (o, due) in tasks.items()}
    return pid, ids


def sweep_at(world, eng, at):
    eng.clock.t = at
    return world["loop"].run_until_complete(sweeps.sweep(eng, eng.answers, at))


def wtick(world, eng, at):
    eng.clock.t = at
    return world["loop"].run_until_complete(eng.tick(at))


def sent_to(private, person) -> list[str]:
    return [json_text(a.attachments[0].content) for c, a in private.log if c == f"a:{ID(person)}" and a.attachments]


def card_click(world, answers, card_id, verb, who, out, inputs=None):
    return world["loop"].run_until_complete(answers.card_action(card_id, verb, ID(who), who.capitalize(), out,
                                                                inputs or {}))


def test_day_before_morning_after_plan_owner_note_then_max_stops(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    plan_with(k, {"Launch post": ("rachitaa", "2026-12-03")})
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    got = sent_to(private, "rachitaa")
    assert len(got) == 1 and "You're getting this because" in got[0] and "due tomorrow (Thu 3 Dec)" in got[0]
    assert "Stop these" in got[0] and '"verb": "done"' in got[0]
    sweep_at(world, eng, tokyo(2026, 12, 2, 15))                    # the same day again: once only
    sweep_at(world, eng, tokyo(2026, 12, 3, 9))                     # the due day: nothing
    assert len(sent_to(private, "rachitaa")) == 1
    sweep_at(world, eng, tokyo(2026, 12, 4, 9))                     # the morning after
    assert "was due Thu 3 Dec" in sent_to(private, "rachitaa")[-1]
    sweep_at(world, eng, tokyo(2026, 12, 7, 9))                     # 2 working days late (Fri, Mon)
    note = sent_to(private, "prince")
    assert len(note) == 1 and "you own the plan" in note[0] and "Rachitaa's task" in note[0]
    assert '"verb": "done"' not in note[0]                          # not his task: no buttons for it
    sweep_at(world, eng, tokyo(2026, 12, 8, 9))
    sweep_at(world, eng, tokyo(2026, 12, 15, 9))
    assert len(sent_to(private, "rachitaa")) == 2 and len(sent_to(private, "prince")) == 1    # then Max stops
    assert eng.private_today(ID("rachitaa"), tokyo(2026, 12, 4, 10)) == 1      # counted toward the daily limit


def test_several_tasks_for_one_person_go_in_one_message(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    plan_with(world["k"], {"Launch post": ("rachitaa", "2026-12-03"), "Banner": ("rachitaa", "2026-12-03"),
                           "Price list": ("praga", "2026-12-03")})
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    mine = sent_to(private, "rachitaa")
    assert len(mine) == 1 and "Launch post" in mine[0] and "Banner" in mine[0] and "Price list" not in mine[0]
    assert "these tasks" in mine[0]
    assert len(sent_to(private, "praga")) == 1


def test_over_the_daily_limit_the_chase_waits_for_the_next_working_day(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter, "[messages]\nprivate_per_person_per_day = 1")
    plan_with(world["k"], {"Launch post": ("rachitaa", "2026-12-07")})          # due Monday
    eng.count_private(ID("rachitaa"), "reminder", tokyo(2026, 12, 4, 8))      # Friday: already one message
    sweep_at(world, eng, tokyo(2026, 12, 4, 9))
    assert sent_to(private, "rachitaa") == []
    sweep_at(world, eng, tokyo(2026, 12, 7, 9))                              # Monday: the waiting one goes
    got = sent_to(private, "rachitaa")
    assert len(got) == 1 and "due today" in got[0]


def test_stop_these_is_remembered_per_person_and_kind_and_can_be_turned_back_on(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    plan_with(k, {"Launch post": ("rachitaa", "2026-12-03"), "Price list": ("praga", "2026-12-03")})
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    card = next(c for c in cs.of_kind(k.conn, "chase") if c["data"]["person"] == ID("rachitaa"))
    assert card_click(world, answers, card["id"], "stop_chases", "praga", private)[0] == "message"   # not hers
    kind, view = card_click(world, answers, card["id"], "stop_chases", "rachitaa", private)
    assert "Turn back on" in json_text(view) and ps.stopped(k.conn, ID("rachitaa"), "chases")
    sweep_at(world, eng, tokyo(2026, 12, 4, 9))                              # the morning after: not to her
    assert len(sent_to(private, "rachitaa")) == 1 and len(sent_to(private, "praga")) == 2   # others still get theirs
    card_click(world, answers, card["id"], "start_chases", "rachitaa", private)
    assert not ps.stopped(k.conn, ID("rachitaa"), "chases")


def test_blocked_people_and_finished_tasks_get_nothing(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    _, ids = plan_with(k, {"Launch post": ("rachitaa", "2026-12-03"), "Price list": ("praga", "2026-12-03")})
    eng.block(ID("rachitaa"), tokyo(2026, 12, 2, 8))
    ps.update_task(k.conn, ids["Price list"], status="done")
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    assert private.posted == []
    assert world["loop"].run_until_complete(answers._personal_out(ID("rachitaa"))) == (None, None)   # lane A (a)
    eng.unblock(ID("rachitaa"))                                              # she wrote to Max again
    sweep_at(world, eng, tokyo(2026, 12, 2, 10))
    assert len(sent_to(private, "rachitaa")) == 1


def test_done_on_the_chase_updates_the_task_and_the_card(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    _, ids = plan_with(k, {"Launch post": ("rachitaa", "2026-12-03")})
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    card = cs.of_kind(k.conn, "chase")[0]
    t = ps.task(k.conn, ids["Launch post"])
    kind, view = card_click(world, answers, card["id"], "done", "rachitaa", private, {"task": t["id"], "rev": t["rev"]})
    assert ps.task(k.conn, t["id"])["status"] == "done" and "done, thanks!" in json_text(view)
    t = ps.task(k.conn, t["id"])
    assert card_click(world, answers, card["id"], "new_date", "praga", private, {"task": t["id"], "rev": t["rev"]}) \
        == ("message", "This reminder is for someone else.")


def test_a_new_date_starts_a_new_round(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    _, ids = plan_with(k, {"Launch post": ("rachitaa", "2026-12-03")})
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    ps.update_task(k.conn, ids["Launch post"], due="2026-12-08")
    sweep_at(world, eng, tokyo(2026, 12, 7, 9))
    assert len(sent_to(private, "rachitaa")) == 2 and "due tomorrow (Tue 8 Dec)" in sent_to(private, "rachitaa")[-1]


def test_a_failed_send_leaves_no_card_row(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    plan_with(world["k"], {"Launch post": ("rachitaa", "2026-12-03")})

    async def broken(*a, **kw):
        raise HttpErr(500)
    eng.sender.to_person = broken
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    assert cs.of_kind(world["k"].conn, "chase") == []


# ---------------------------------------------------------------- the weekly digest

def test_the_digest_sections_caps_sources_and_no_names(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter, "[digest]\nitems_per_section = 2")
    k = world["k"]
    p = place(k, CHANNEL)
    for n in range(3):
        ps.add_decision(k.conn, place_key=p["key"], thread_root="r1", topic=f"t{n}", what=f"Decision {n}", quote="q",
                        message_id=f"m{n}", decided_by=ID("prince"), decided_by_name="Prince",
                        decided_at=f"2026-12-0{n + 1}T01:00:00+00:00", logged_by=ID("prince"), logged_by_name="Prince")
    ps.add_decision(k.conn, place_key=p["key"], thread_root=None, topic="old", what="Old decision", quote="q",
                    message_id="m9", decided_by=ID("prince"), decided_by_name="Prince",
                    decided_at="2026-11-01T01:00:00+00:00", logged_by=ID("prince"), logged_by_name="Prince")
    budget = place(k, "Product Planning > Budget")                           # a private channel: fewer people
    ps.add_decision(k.conn, place_key=budget["key"], thread_root=None, topic="gpu", what="GPU budget frozen",
                    quote="q", message_id="mb", decided_by=ID("prince"), decided_by_name="Prince",
                    decided_at="2026-12-04T01:00:00+00:00", logged_by=ID("prince"), logged_by_name="Prince")
    _, ids = plan_with(k, {"Launch post": ("rachitaa", "2026-12-01"), "Banner": ("rachitaa", "2026-12-09"),
                           "Price list": ("praga", "2026-12-20")})
    ps.update_task(k.conn, ids["Price list"], status="done")
    world["loop"].run_until_complete(sweeps.post_digests(eng, answers, tokyo(2026, 12, 7, 9)))
    posted = [json_text(a.attachments[0].content) for a in private.posted if a.attachments]
    assert len(posted) == 1 and private.where[-1] == p["graph_id"]          # in the plan's channel
    text = posted[0]
    assert "3 decided · 1 done · 1 late · 1 coming up" in text
    assert "Decision 2" in text and "Decision 1" in text and "Decision 0" not in text and "+1 more" in text
    assert "Old decision" not in text and "GPU budget frozen" not in text  # last week only; privacy
    assert "Launch post" in text and "was due Tue 1 Dec" in text and "Rachitaa" not in text   # task, never the person
    assert "https://teams.microsoft.com/l/message/" in text                # source links


def test_a_quiet_week_is_one_line_and_no_plans_no_digest(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    assert world["loop"].run_until_complete(sweeps.post_digests(eng, answers, tokyo(2026, 12, 7, 9))) == \
        "0 digest(s)"                                                         # no plans, no decisions: none
    plan_with(world["k"], {"Launch post": ("rachitaa", "2026-12-31")})
    world["loop"].run_until_complete(sweeps.post_digests(eng, answers, tokyo(2026, 12, 7, 9)))
    card = private.posted[-1].attachments[0].content
    assert len(card["body"]) == 2 and "A quiet week" in json_text(card)


def test_digest_sections_pure():
    today = date(2026, 12, 7)
    tasks = [{"status": "open", "due": "2026-12-14", "title": "x", "plan_title": "P", "updated_at": ""},
             {"status": "open", "due": "2026-12-15", "title": "y", "plan_title": "P", "updated_at": ""},
             {"status": "blocked", "due": "2026-12-08", "title": "z", "plan_title": "P", "updated_at": ""}]
    s = dg.sections([], tasks, today=today, since="2026-11-30T00:00:00+00:00", coming_days=7)
    assert [t["title"] for t in s["coming"]] == ["z", "x"] and s["late"] == []
    assert "blocked" in dg.task_line("coming", tasks[2], today)


def test_the_digest_runs_monday_at_9_across_a_daylight_saving_change(eng, tmp_path):
    own = tmp_path / "own.toml"
    own.write_text('[time]\nteam_timezone = "Europe/Berlin"\n', encoding="utf-8")
    eng.limits = LimitsStore(user_file=own)
    berlin = ZoneInfo("Europe/Berlin")
    eng.clock.t = datetime(2027, 3, 22, 10, 0, tzinfo=berlin)                # Monday, after this week's digest
    sweeps.ensure(eng)
    job = next(j for j in map(dict, eng.conn.execute("SELECT * FROM jobs WHERE kind = 'digest'")))
    assert parse(job["due_at"]) == datetime(2027, 3, 29, 7, 0, tzinfo=timezone.utc)   # 09:00 summer time
    sweeps.ensure(eng)
    assert eng.conn.execute("SELECT COUNT(*) FROM jobs WHERE kind = 'digest'").fetchone()[0] == 1


# ---------------------------------------------------------------- silence = OK on every tick

def test_confirm_due_runs_on_every_tick(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    _, ids = plan_with(k, {"Launch post": ("rachitaa", "2026-12-20")})
    ps.update_task(k.conn, ids["Launch post"], confirmed=0, confirm_by="2026-12-03T00:00:00+00:00")
    wtick(world, eng, tokyo(2026, 12, 2, 8))
    assert ps.task(k.conn, ids["Launch post"])["confirmed"] == 0
    wtick(world, eng, tokyo(2026, 12, 3, 10))
    assert ps.task(k.conn, ids["Launch post"])["confirmed"] == 1


# ---------------------------------------------------------------- lane A's open review items

def test_owner_notices_wait_for_working_hours_and_count_toward_the_limit(eng):
    remind(eng, tokyo(2026, 12, 2, 20), owner="prince", person="praga")     # a time a person picked: kept
    eng.sender.errors.append(NotInstalled("no chat"))
    tick(eng, tokyo(2026, 12, 2, 20))
    assert eng.sender.sent == []                                            # the notice waits for the morning
    tick(eng, tokyo(2026, 12, 3, 9))
    assert eng.sender.sent[0][0] == "person:prince" and "not installed" in eng.sender.sent[0][1]
    assert eng.private_today("prince", tokyo(2026, 12, 3, 9)) == 1


def test_an_owner_notice_over_the_limit_waits_for_the_next_working_day(eng):
    for i in range(3):
        eng.count_private("prince", "chase", tokyo(2026, 12, 2, 9))
    remind(eng, tokyo(2026, 12, 2, 10), owner="prince", person="praga")
    eng.sender.errors.append(NotInstalled("no chat"))
    tick(eng, tokyo(2026, 12, 2, 10))
    tick(eng, tokyo(2026, 12, 2, 11))
    assert eng.sender.sent == []
    tick(eng, tokyo(2026, 12, 3, 9))
    assert "not installed" in eng.sender.sent[0][1]


def test_a_refused_channel_reminder_gets_channel_words(eng):
    eng.add("reminder", due_at=tokyo(2026, 12, 2, 10), owner="prince", owner_name="Prince", conversation="c1",
            place_name="Sales > General", text="stand-up")
    eng.sender.errors.append(HttpErr(404, "not found"))
    tick(eng, tokyo(2026, 12, 2, 10))
    assert "post your reminder in Sales > General" in eng.sender.sent[0][1]
    assert "installed for them" not in eng.sender.sent[0][1]


def test_knowledge_reads_the_time_zone_live(tmp_path):
    own = tmp_path / "own.toml"
    store = LimitsStore(user_file=own)
    k = SimpleNamespace(limits=store)
    assert Knowledge.tz.fget(k).key == "Asia/Tokyo"
    own.write_text('[time]\nteam_timezone = "Europe/Berlin"\n', encoding="utf-8")
    assert Knowledge.tz.fget(k).key == "Europe/Berlin"


def test_the_simulators_tomorrow_uses_the_time_settings(tmp_path, monkeypatch):
    from teams_sim.cloud import clock as sim_clock
    own = tmp_path / "own.toml"
    own.write_text('[time]\nteam_timezone = "Europe/Berlin"\nwork_start = "08:30"\n', encoding="utf-8")
    monkeypatch.setenv("LIMITS_FILE", str(own))
    monkeypatch.setenv("SIM_CLOCK_FILE", str(tmp_path / "c.json"))
    monkeypatch.setitem(sim_clock._cache, "limits", None)
    sim_clock.jump("tomorrow_9")
    local = sim_clock.now().astimezone(ZoneInfo("Europe/Berlin"))
    assert f"{local:%H:%M}" in ("08:30", "08:31")
    monkeypatch.setitem(sim_clock._cache, "limits", None)


def test_housekeeping_purges_what_jobs_leave_behind(eng):
    old = remind(eng, tokyo(2026, 9, 1, 10))
    tick(eng, tokyo(2026, 9, 1, 10))
    keep = remind(eng, tokyo(2027, 1, 5, 10))
    cs.new(eng.conn, run_id=None, kind="reminder", conversation="c", allowed=[], allowed_mri=[], data={})
    eng.conn.execute("UPDATE cards SET created_at = '2026-09-01T01:00:00+00:00'")
    report = eng.purge(tokyo(2026, 12, 2, 3))
    assert report["jobs"] == 1 and report["job_runs"] == 1 and report["job_cards"] == 1
    assert eng.get(old["id"]) is None and eng.get(keep["id"]) is not None


def test_a_reminder_send_retry_makes_no_new_card_row(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    from max.agent import reminder_cards
    eng.cards = lambda job, due, text: reminder_cards.build(answers, job, due, text)
    eng.clock.t = tokyo(2026, 12, 2, 9)
    job = eng.add("reminder", due_at=tokyo(2026, 12, 2, 9), tz="Asia/Tokyo", owner=ID("karthi"),
                  owner_name="Karthi", person=ID("karthi"), person_name="Karthi", text="call Northwind")
    real = eng.sender.to_person
    calls = []

    async def flaky(*a, **kw):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("Teams is down")
        return await real(*a, **kw)
    eng.sender.to_person = flaky
    wtick(world, eng, tokyo(2026, 12, 2, 9))
    wtick(world, eng, tokyo(2026, 12, 2, 9, 1))
    assert eng.get(job["id"])["status"] == "done"
    assert len([c for c in cs.of_kind(world["k"].conn, "reminder") if c["data"].get("job") == job["id"]]) == 1
    assert json.loads(json.dumps(private.posted[-1].attachments[0].content))


def test_asking_max_turns_task_reminders_back_on(world, tmp_path, meter):
    from max.agent import tools
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    assert tools.TOOLS["task_reminders"].level == "L2"
    ps.set_stopped(k.conn, ID("rachitaa"), "chases", True)
    run = tools.Run(knowledge=k, audience=frozenset({ID("rachitaa")}), allowed=set(), tz=k.tz, asker=ID("rachitaa"),
                    asker_name="Rachitaa")
    got = world["loop"].run_until_complete(tools.call(run, "task_reminders", {"on": True}))
    assert got.ok and "back on" in got.text and not ps.stopped(k.conn, ID("rachitaa"), "chases")


# ---------------------------------------------------------------- review fixes

def test_a_failed_send_is_tried_again_at_the_next_sweep(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    plan_with(world["k"], {"Launch post": ("rachitaa", "2026-12-03")})
    real = eng.sender.to_person

    async def broken(*a, **kw):
        raise HttpErr(500)
    eng.sender.to_person = broken
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    eng.sender.to_person = real
    sweep_at(world, eng, tokyo(2026, 12, 3, 9))                     # the due day: the waiting one goes
    got = sent_to(private, "rachitaa")
    assert len(got) == 1 and "due today" in got[0]


def test_the_owner_hears_before_the_plan_owner_even_after_a_wait(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter, "[messages]\nprivate_per_person_per_day = 1")
    plan_with(world["k"], {"Launch post": ("rachitaa", "2026-12-03")})
    eng.count_private(ID("rachitaa"), "reminder", tokyo(2026, 12, 4, 8))      # Friday: her limit is used up
    sweep_at(world, eng, tokyo(2026, 12, 4, 9))                              # "after" waits
    sweep_at(world, eng, tokyo(2026, 12, 7, 9))                              # Monday: hers first, not the note
    assert "was due Thu 3 Dec" in sent_to(private, "rachitaa")[-1] and sent_to(private, "prince") == []
    sweep_at(world, eng, tokyo(2026, 12, 8, 9))
    assert len(sent_to(private, "prince")) == 1


def test_long_late_tasks_are_never_chased(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    plan_with(world["k"], {"Old task": ("rachitaa", "2026-10-01")})
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    assert private.posted == []


def test_a_task_given_to_someone_else_hides_its_new_details_from_the_old_owner(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    k = world["k"]
    _, ids = plan_with(k, {"Launch post": ("rachitaa", "2026-12-03")})
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    ps.update_task(k.conn, ids["Launch post"], owner=ID("praga"), owner_name="Praga", status="blocked",
                   note="secret supplier issue")
    view = json_text(answers.view(cs.of_kind(k.conn, "chase")[0]))
    assert "not yours any more" in view and "secret supplier issue" not in view


def test_notices_are_not_in_the_persons_reminder_list(eng):
    eng.add("notice", due_at=tokyo(2026, 12, 3, 9), person="prince", person_name="Prince", text="x")
    assert eng.mine("prince") == []


def test_a_blocked_late_task_stays_in_the_digest():
    t = {"status": "blocked", "due": "2026-12-01", "title": "z", "plan_title": "P", "updated_at": ""}
    s = dg.sections([], [t], today=date(2026, 12, 7), since="2026-11-30", coming_days=7)
    assert s["late"] == [t] and "blocked" in dg.task_line("late", t, date(2026, 12, 7))
