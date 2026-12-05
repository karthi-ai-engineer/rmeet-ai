"""Step 11: the quality round's parts, free (no programs started, no AI): its own copy, one round at a time, a killed
round never counts, AI errors are failures, the budget stops it, pass marks are settings."""

import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from tests import quality_round as qr
from tests.behaviour_quality import MaxError, check_run, run_checks
from tests.quality_env import ROOT, Env, RoundBudget, marks, result


def env_(tmp_path, budget=None) -> Env:
    return Env(max_url="http://127.0.0.1:1", sim_url="http://127.0.0.1:2", day=date(2026, 12, 4), out_dir=tmp_path,
               budget=budget or (lambda: None))


def dead_pid() -> int:
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def test_quality_round_uses_a_fresh_copy(tmp_path):
    d = qr.make_dirs(tmp_path / "quality", datetime(2026, 12, 4, 10, 30))
    assert d.folder.name == "run-20261204-1030" and d.live.is_dir() and d.logs.is_dir()
    own = tmp_path / "own_limits.toml"
    own.write_text("[ai]\ntest_budget_usd_per_week = 12.0\n", encoding="utf-8")
    assert qr.copy_limits(d, own).read_text(encoding="utf-8") == own.read_text(encoding="utf-8")
    assert qr.copy_limits(d, tmp_path / "none.toml").read_text(encoding="utf-8") == ""   # no own file: empty

    base = {"AI_USAGE_DIR": str(tmp_path / "x"), "TEAMS_SIM_TODAY": "2026-11-27", "PATH": "p",
            "TEAMS_SIM_DB": str(ROOT / "data" / "teams_sim.db"), "MAX_DATA_DIR": str(ROOT / "data")}
    e = qr.child_env(d, 50001, 50002, base, dotenv="MAX_HOME_TEAM=abc\n")
    for name in qr.OWN:                                    # every file of the programs is in the round's folder
        assert Path(e[name]).resolve().is_relative_to(d.live.resolve()), name
        assert not Path(e[name]).resolve().is_relative_to((ROOT / "data").resolve()) or \
            Path(e[name]).resolve().is_relative_to(d.folder.resolve())
    assert "AI_USAGE_DIR" not in e and "TEAMS_SIM_TODAY" not in e      # the live meter; today's real date
    assert e["MAX_AI_SOURCE"] == "test" and e["TEAMS_MODE"] == "sim"
    assert e["TEAMS_SIM_PORT"] == "50001" and e["BOT_PORT"] == "50002"
    assert "50001" in e["GRAPH_URL"] and "50002" in e["MAX_BOT_URL"] and "50002" in e["NOTIFY_URL"]
    assert "MAX_HOME_TEAM" not in e and e["MAX_SETUP_ADMINS"]           # your own .env wins, as run.py start

    (d.live / "max_data").mkdir()
    (d.live / "max_data" / "max.db").write_text("read", encoding="utf-8")
    qr.snapshot(d)
    (d.live / "max_data" / "max.db").write_text("changed by a scenario", encoding="utf-8")
    (d.live / "extra.txt").write_text("left over", encoding="utf-8")
    qr.restore(d)
    assert (d.live / "max_data" / "max.db").read_text(encoding="utf-8") == "read"
    assert not (d.live / "extra.txt").exists()

    order, calls = [], []                                  # every set starts from a fresh copy
    fns = {n: (lambda e, only, *a, n=n: order.append(n) or result(n, {"x": {"value": 1, "mark": 1, "ok": True,
                                                                           "hard": False}}, items=1))
           for n in qr.ORDER}
    rep = qr.new_report(datetime.now().astimezone())
    assert qr.run_sets(qr.ORDER, fns, env_(tmp_path), rep, fresh=lambda: calls.append(1)) == "complete"
    assert order == qr.ORDER and len(calls) == len(qr.ORDER)


def test_one_quality_round_at_a_time(tmp_path, monkeypatch):
    def never(*a, **k):                                    # this test must never start programs or spend anything
        raise AssertionError("a second round started its programs")
    monkeypatch.setattr(qr.Programs, "start", never)
    monkeypatch.setattr(qr, "make_dirs", never)
    lock = tmp_path / "round.lock"
    first = os.getppid()                                   # a live process that isn't this one holds the lock
    assert qr.pid_alive(first)
    qr.take_lock(lock, pid=first)
    with pytest.raises(qr.RoundRunning):
        qr.take_lock(lock, pid=os.getpid())                # a second round while the first one's process lives
    monkeypatch.setattr(qr, "QUALITY_DIR", tmp_path)
    assert qr.main(["mail"]) == 2                          # run.py quality: "a round is running", exit 2
    assert not list(tmp_path.glob("run-*")) and not list(tmp_path.glob("*.json"))   # ... and it touched nothing
    qr.release_lock(lock, pid=os.getpid())                 # only the holder may release it
    assert lock.exists()
    qr.release_lock(lock, pid=first)
    assert not lock.exists()
    qr.take_lock(lock, pid=os.getpid())
    assert json.loads(lock.read_text(encoding="utf-8"))["pid"] == os.getpid()


def test_killed_round_is_never_counted(tmp_path):
    started = datetime.now().astimezone()
    killed = qr.new_report(started - timedelta(hours=2))
    killed["sets"]["mail"] = result("mail", {"mail": {"value": 1.0, "mark": 0.9, "ok": True, "hard": False}})
    qr.write_report(tmp_path / "2026-12-04-0800.json", killed)             # written at the start, never finished
    done = qr.new_report(started)                           # a full round: every set, every speed figure measured
    for name in qr.ORDER:
        done["sets"][name] = result(name, {name: {"value": 1.0, "mark": 0.9, "ok": True, "hard": False}})
    done["sets"]["answers"]["speed"] = {"p50_s": 3.0, "p95_s": 9.0}
    done["sets"]["behaviour"]["first_sign"] = [0.5]
    qr.write_report(tmp_path / "2026-12-04-1000.json", qr.finish(done, "complete", 0.5, started + timedelta(minutes=5)))
    stopped = qr.finish(qr.new_report(started), "stopped_budget", 3.1, started + timedelta(minutes=50))
    qr.write_report(tmp_path / "2026-12-04-1100.json", stopped)
    got = qr.counted(tmp_path)
    assert [r["state"] for r in got] == ["complete"] and got[0]["passed"]
    assert killed["state"] == "incomplete" and not killed["passed"] and not stopped["passed"]

    lock = tmp_path / "round.lock"                          # the killed round's lock: its process is gone
    lock.write_text(json.dumps({"pid": dead_pid(), "started": "2026-12-04T08:00:00+09:00"}), encoding="utf-8")
    assert qr.take_lock(lock, pid=os.getpid())["pid"] == os.getpid()       # the next round starts clean


def test_ai_errors_count_as_failures(tmp_path):
    def broken():
        check_run({"state": "failed", "error": "503 from the model"})       # Max's run failed
    def ok():
        return [("fine", True, False)]
    res = run_checks("behaviour", [("B01", "a", broken), ("B02", "b", ok)], env_(tmp_path), None, 0.5,
                     printing=False)
    assert [f["kind"] for f in res["failures"]] == ["error"] and res["failures"][0]["id"] == "B01"
    assert res["gates"]["behaviour"]["value"] == 0.5        # the error is a failed check, never passed or skipped
    with pytest.raises(MaxError):
        check_run({"status": "error", "answer": "x"})
    assert check_run({"state": "done", "status": "answered"})["status"] == "answered"

    def crashes(e, only):
        raise TimeoutError("the model timed out")
    rep = qr.new_report(datetime.now().astimezone())
    assert qr.run_sets(["mail", "plan"], {"mail": crashes, "plan": lambda e, only: result(
        "plan", {"plan": {"value": 1, "mark": 0.8, "ok": True, "hard": False}}, items=1)}, env_(tmp_path), rep) == \
        "complete"
    assert rep["sets"]["mail"]["failures"][0]["kind"] == "error" and not rep["sets"]["mail"]["passed"]
    assert not qr.finish(rep, "complete", 0.1, datetime.now().astimezone())["passed"]


def test_round_stops_at_its_budget(tmp_path):
    since = 1_000_000.0
    events = [{"source": "test", "ts": since + 1, "cost": 0.6}, {"source": "max", "ts": since + 2, "cost": 9.0},
              {"source": "test", "ts": since - 60, "cost": 9.0}]          # Karthi's live Max, an earlier run
    check = qr.budget_check(since, limit=lambda: 1.0, events=lambda s: events)
    check()                                                               # $0.60 of $1.00: fine
    assert qr.spent_since(events, since) == pytest.approx(0.6)
    events.append({"source": "test", "ts": since + 3, "cost": 0.5})
    with pytest.raises(RoundBudget):
        check()

    ran = []

    def spends(name):
        def fn(e, only, *a):
            ran.append(name)
            e.budget()                                                     # before every item
            return result(name, {"g": {"value": 1, "mark": 1, "ok": True, "hard": False}}, items=1)
        return fn
    events.pop()
    e = env_(tmp_path, budget=qr.budget_check(since, limit=lambda: 1.0, events=lambda s: events))
    rep = qr.new_report(datetime.now().astimezone())

    def answers(e, only):
        events.append({"source": "test", "ts": since + 5, "cost": 0.5})   # this set spends over the budget
        try:
            e.budget()
        except RoundBudget:
            return result("answers", {}, stopped="budget", items=3)
        return result("answers", {}, items=3)
    state = qr.run_sets(["search", "answers", "mail"], {"search": spends("search"), "answers": answers,
                                                         "mail": spends("mail")}, e, rep)
    assert state == "stopped_budget" and ran == ["search"] and "mail" not in rep["sets"]
    assert rep["sets"]["answers"]["stopped"] == "budget"
    final = qr.finish(rep, state, 1.1, datetime.now().astimezone())
    assert final["state"] == "stopped_budget" and not final["passed"] and final["sets"]["search"]["passed"]


def test_quality_marks_are_settings(tmp_path, monkeypatch):
    own = tmp_path / "limits.toml"
    own.write_text("[quality]\nbehaviour = 0.5\nround_budget_usd = 0.25\nplan = 0.3\nfirst_sign_s = 9.0\n",
                   encoding="utf-8")
    monkeypatch.setenv("LIMITS_FILE", str(own))
    assert (marks().behaviour, marks().plan, marks().round_budget_usd) == (0.5, 0.3, 0.25)
    res = run_checks("behaviour", [("B01", "a", lambda: [("x", True, False), ("y", False, False)])],
                     env_(tmp_path), None, marks().behaviour, printing=False)
    assert res["gates"]["behaviour"] == {"value": 0.5, "mark": 0.5, "ok": True, "hard": False} and res["passed"]
    events = [{"source": "test", "ts": 10.0, "cost": 0.3}]
    with pytest.raises(RoundBudget):
        qr.budget_check(1.0, events=lambda s: events)()          # round_budget_usd from the settings: 0.25
    own.write_text("[quality]\nround_budget_usd = 1.0\nfirst_sign_s = 0.5\n", encoding="utf-8")
    qr.budget_check(1.0, events=lambda s: events)()              # a changed value is used at once
    assert qr.speed_gates({"first_sign_p95_s": 0.9})["first_sign_p95_s"]["ok"] is False
    for name in ("mail_quality", "meeting_quality", "plan_quality", "brief_quality", "followup_quality",
                 "behaviour_quality"):                            # no pass marks fixed in the sets' code
        text = (ROOT / "tests" / f"{name}.py").read_text(encoding="utf-8")
        assert "PASS_MARK" not in text and "MUST_MARK" not in text, name


def test_reuse_takes_todays_newest_read_world_and_never_counts(tmp_path):
    """--reuse (fix phase): the newest folder of TODAY with a saved read/ world; none -> None; such a report never
    counts as a round."""
    import json
    from datetime import date

    from tests import quality_round as qr

    today = date(2026, 12, 5)
    assert qr.reuse_folder(tmp_path, today) is None
    (tmp_path / "run-20261204-0900" / "read").mkdir(parents=True)          # yesterday's: the world slid since
    assert qr.reuse_folder(tmp_path, today) is None
    (tmp_path / "run-20261205-0103" / "read").mkdir(parents=True)
    (tmp_path / "run-20261205-0900").mkdir()                                # no read/: refused or killed early
    d = qr.reuse_folder(tmp_path, today)
    assert d is not None and d.folder.name == "run-20261205-0103" and d.logs.is_dir()
    (tmp_path / "2026-12-05-1000.json").write_text(json.dumps({"state": "complete", "reused_read": True}))
    (tmp_path / "2026-12-05-1100.json").write_text(json.dumps({"state": "complete"}))
    assert [r["file"].endswith("1100.json") for r in qr.counted(tmp_path)] == [True]
    assert qr.parse_args(["--reuse", "answers", "F027"]) == (["answers"], ["F027"])
