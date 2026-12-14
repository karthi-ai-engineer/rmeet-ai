"""Step 11 fix B: the round's report. (1) The scenario sets (mail, meeting, plan, behaviour) never see a run's cost,
so the first round showed $0.000 for them (of $1.52): each set now gets the live meter's figure for its time.
(2) A failed check carries what Max said (its detail), so a report can be read without the round's logs. Free."""

from datetime import date, datetime

from tests import quality_round as qr
from tests.behaviour_quality import run_checks
from tests.quality_env import Env, result


def env_(tmp_path) -> Env:
    return Env(max_url="http://127.0.0.1:1", sim_url="http://127.0.0.1:2", day=date(2026, 12, 5), out_dir=tmp_path,
               budget=lambda: None)


def test_a_set_without_its_own_cost_gets_the_meters_figure(tmp_path):
    ok = {"g": {"value": 1, "mark": 1, "ok": True, "hard": False}}
    sets = {"plan": lambda e, only: result("plan", ok, items=1),                       # counts no cost of its own
            "answers": lambda e, only: result("answers", ok, items=1, cost_usd=0.5)}   # counts its runs' cost
    rep = qr.new_report(datetime.now().astimezone())
    qr.run_sets(["answers", "plan"], sets, env_(tmp_path), rep, spent=lambda since: 0.0731)
    assert rep["sets"]["plan"]["cost_usd"] == 0.0731 and rep["sets"]["plan"]["metered_usd"] == 0.0731
    assert rep["sets"]["answers"]["cost_usd"] == 0.5 and rep["sets"]["answers"]["metered_usd"] == 0.0731

    def broken(since):
        raise OSError("meter file locked")
    rep = qr.new_report(datetime.now().astimezone())
    qr.run_sets(["plan"], sets, env_(tmp_path), rep, spent=broken)                     # never breaks the round
    assert rep["sets"]["plan"]["cost_usd"] == 0.0 and "metered_usd" not in rep["sets"]["plan"]


def test_a_failed_check_keeps_what_max_said(tmp_path):
    def scenario():
        return [("read back 16:00 (Tokyo)", False, False, "Reminder set for 4pm JST"), ("fine", True, False, "x"),
                ("two-tuple", False)]
    res = run_checks("behaviour", [("B01", "reminder", scenario)], env_(tmp_path), None, 0.5, printing=False)
    fails = {f["what"]: f["detail"] for f in res["failures"]}
    assert fails == {"reminder: read back 16:00 (Tokyo)": "Reminder set for 4pm JST", "reminder: two-tuple": ""}
    assert res["gates"]["behaviour"]["value"] == round(1 / 3, 4)
