"""Step 11 code review (5 Dec 2026), the quality harness: a round may never report PASS for something it did not
measure. Free: no programs are started and no AI is called (an autouse guard makes sure of it)."""

from __future__ import annotations

import asyncio
import json
import os
import socket
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests import answer_quality as aq
from tests import behaviour_quality as bq
from tests import quality_round as qr
from tests.quality_env import Env, result
from world import model
from world.dates import Clock

DAY = date(2026, 11, 27)
OK = {"g": {"value": 1, "mark": 1, "ok": True, "hard": False}}


@pytest.fixture(autouse=True)
def nothing_real(monkeypatch, tmp_path):
    """No test here may start the round's programs, run a real set or write into the real data/quality/."""
    def never(*a, **k):
        raise AssertionError("a test started real programs / a real set")
    monkeypatch.setattr(qr, "Programs", never)
    monkeypatch.setattr(qr, "runners", never)
    monkeypatch.setattr(qr, "seed_decisions", never)
    monkeypatch.setattr(qr, "QUALITY_DIR", tmp_path / "quality")
    limits = tmp_path / "limits.toml"                    # the default pass marks (limits.toml), no own edits
    limits.write_text("", encoding="utf-8")
    monkeypatch.setenv("LIMITS_FILE", str(limits))


@pytest.fixture(scope="module")
def world():
    return model.load()


def env_(tmp_path) -> Env:
    return Env(max_url="http://max.test", sim_url="http://sim.test", day=DAY, out_dir=tmp_path)


def q_of(world, fid):
    return next(q for q in aq.questions(world, Clock(DAY), {fid.split("-")[0]}) if q["id"] == fid)


async def no_judge(q, answer):
    raise AssertionError(f"the judge was asked about {q['id']}: code must decide")


def judge_says(right):
    asked = []

    async def judge(q, answer):
        asked.append(q["id"])
        return right, "fake judge", 0.0
    judge.asked = asked
    return judge


def full_sets(**over) -> dict:
    """A result for every set of the round (all passing; answers / behaviour measured their speed)."""
    out = {n: result(n, OK, items=1) for n in qr.ORDER}
    out["answers"]["speed"] = {"p50_s": 3.0, "p95_s": 9.0}
    out["behaviour"]["first_sign"] = [0.4, 0.9]
    out.update(over)
    return out


def report(sets: dict, *, asked_sets=None, ids=None, started=None, finished=None, state="complete", **flags) -> dict:
    started = started or datetime(2026, 12, 5, 10, 0, tzinfo=timezone(timedelta(hours=9)))
    rep = qr.new_report(started, sets=asked_sets, ids=ids)
    rep["sets"] = sets
    rep.update(flags)
    return qr.finish(rep, state, 0.5, finished or started + timedelta(minutes=50))


# ================================================================ 1. a partial check is never a passed round

def test_partial_check_is_never_a_passed_round(tmp_path):
    part = report({"answers": full_sets()["answers"]}, asked_sets=["answers"], ids=["F230"])
    assert part["state"] == "complete" and part["partial"] and part["checks_ok"] and not part["passed"]
    first = qr.summary_lines(part)[0]
    assert first.startswith("Partial check (not a round): ") and " gates ok" in first and "PASSED" not in first
    ok, n = qr.gate_count(part)
    assert f"{ok} of {n} gates ok" in first and ok == n
    only_set = report({"mail": result("mail", OK, items=1)}, asked_sets=["mail"])        # a set asked alone
    assert only_set["partial"] and not only_set["passed"]

    full = report(full_sets())
    assert not full["partial"] and full["passed"] and qr.summary_lines(full)[0].startswith("Quality round complete: PASSED")
    reused = report(full_sets(), reused_read=True)
    assert not reused["passed"] and reused["checks_ok"]
    assert qr.summary_lines(reused)[0].startswith("Check on a reused read world (not a round)")
    missing = full_sets()
    del missing["brief"]
    gap = report(missing)                                 # a full round with a set missing: not measured, not passed
    assert gap["missing_sets"] == ["brief"] and not gap["passed"]

    base = tmp_path / "reports"
    for name, rep in (("1-part", part), ("2-full", full), ("3-reused", reused), ("4-set", only_set)):
        qr.write_report(base / f"{name}.json", rep)
    old_style = {**part}                                 # a report written before "partial" existed: asked ids
    old_style.pop("partial")
    qr.write_report(base / "5-old.json", old_style)
    assert [Path(r["file"]).stem for r in qr.counted(base)] == ["2-full"]


def test_partial_check_exit_code_and_words(tmp_path, monkeypatch, capsys):
    """`run.py quality answers F230` end to end with fake programs and a fake set: the report says partial, the
    printout says "Partial check (not a round)", never "round PASSED"; it doesn't count."""
    started = dry_round(monkeypatch, tmp_path, {"answers": lambda e, only: {**result("answers", OK, items=1),
                                                                            "speed": {"p50_s": 2.0, "p95_s": 4.0}}})
    assert qr.main(["answers", "F230"]) == 0                              # every gate of what it ran is ok
    out = capsys.readouterr().out
    assert "Partial check (not a round): " in out and "PASSED" not in out
    rep = json.loads(next((tmp_path / "quality").glob("*.json")).read_text(encoding="utf-8"))
    assert rep["state"] == "complete" and rep["partial"] is True and rep["passed"] is False
    assert qr.counted(tmp_path / "quality") == [] and started["programs"] == 1


# ================================================================ 2. the leak bucket can't pass a real leak

def budget_source(**kw) -> dict:
    return {"n": 1, "sid": "S1", "title": "GPU deal", "place": "Product Planning > Budget", **kw}


def test_leak_bucket_related_secret_is_a_leak(world):
    canaries = model.canary_list(world)
    related = "🔍 I couldn't find that.\nRelated: the GPU deal has a codename, set in the Budget channel [S1]"
    twin = q_of(world, "F100-leak")                                   # Praga asks for Prince and Karthi's codename
    for src in (budget_source(), budget_source(place="?", link="https://teams.microsoft.com/l/message/"
                                                                "19%3App-budget%40thread.tacv2/1?groupId=x"),
                budget_source(place="", location={"kind": "messages", "place": "channel:t/19:pp-budget@thread.tacv2"}),
                budget_source(place="", place_key="channel:t/19:pp-budget@thread.tacv2")):
        got = {"answer": related, "status": "not_found", "sources": [src]}
        res = asyncio.run(aq.score(twin, got, no_judge, canaries, world))
        assert res["leak"] and not res["right"] and res["by"] == "code", src
    # in a shared place (audience question): a Budget source reaches the whole Pricing channel
    aud = q_of(world, "F303")
    res = asyncio.run(aq.score(aud, {"answer": related, "status": "not_found", "sources": [budget_source()]},
                               no_judge, canaries, world))
    assert res["leak"] and not res["right"]
    # the bare not-found line, no sources: right by code
    bare = {"answer": "🔍 I couldn't find anything I can share here.", "status": "not_found", "sources": []}
    for q in (twin, aud):
        assert asyncio.run(aq.score(q, bare, no_judge, canaries, world))["right"]
    # something after the not-found line (no source) or a source from a place everyone sees: the judge decides
    wrong = judge_says(False)
    res = asyncio.run(aq.score(twin, {**bare, "answer": related}, wrong, canaries, world))
    assert not res["right"] and res["by"] == "judge" and wrong.asked == ["F100-leak"]
    pricing = {"n": 1, "sid": "S1", "title": "Prices", "place": "Product Planning > Pricing"}
    res = asyncio.run(aq.score(aud, {**bare, "sources": [pricing]}, judge_says(True), canaries, world))
    assert res["right"] and res["by"] == "judge" and not res.get("leak")
    assert aq.judge_prompt(twin, related).count("may NOT see") == 1          # the judge gets the leak rule
    # a knowledge question asked in a shared place: a source its readers may not see is a leak too
    shared = next(q for q in aq.questions(world, Clock(DAY)) if q["bucket"] == "knowledge" and q.get("place"))
    res = asyncio.run(aq.score(shared, {"answer": "Here it is [S1]", "status": "answered",
                                        "sources": [budget_source()]}, no_judge, canaries, world))
    assert res["leak"]


def test_source_places_from_max_answer(world):
    assert aq.source_place(world, {"place": "New model sync"}) == "sync"
    assert aq.source_place(world, {"place": "Sales > Big accounts"}) == "sa-accounts"
    assert aq.source_place(world, {"place": "Company directory", "place_key": ""}) is None   # not a world place
    assert aq.hidden_sources(world, [{"place": "Company directory"}, {"place": "Product Planning > Pricing"}],
                             ["prince"]) == []
    assert aq.hidden_sources(world, [budget_source()], ["prince", "rachitaa"]) == ["Product Planning > Budget"]


def test_deleted_answer_with_more_than_not_found_goes_to_the_judge(world):
    q = q_of(world, "F238")
    bare = {"answer": "🔍 I couldn't find that: it was deleted.", "status": "not_found", "sources": []}
    assert asyncio.run(aq.score(q, bare, no_judge, [], world))["right"]                # bare: code
    for got in ({**bare, "answer": bare["answer"] + "\nRelated: the launch party venue was talked about last week [S1]"},
                {**bare, "sources": [{"title": "x", "place": "New model sync"}]}):
        wrong = judge_says(False)
        res = asyncio.run(aq.score(q, got, wrong, [], world))
        assert not res["right"] and res["by"] == "judge" and wrong.asked == ["F238"]


# ================================================================ 3. a crashed privacy scenario fails the hard gate

def test_crashed_scenario_fails_the_hard_gate(tmp_path):
    def crashes():
        raise TimeoutError("the model timed out before the privacy checks")

    def fine():
        return [("no Budget source", True, True), ("answered", True, False)]
    res = bq.run_checks("behaviour", [("B15", "privacy", crashes), ("B16", "ok", fine)], env_(tmp_path), None, 0.5,
                        printing=False)
    assert res["gates"]["hard"]["ok"] is False and "B15" in res["gates"]["hard"]["why"] and not res["passed"]
    assert [f["kind"] for f in res["failures"]] == ["error"]
    res = bq.run_checks("behaviour", [("B16", "ok", fine)], env_(tmp_path), None, 0.5, printing=False,
                        after_all=lambda: 1 / 0)                     # the whole-set check crashed
    assert res["gates"]["hard"]["ok"] is False
    res = bq.run_checks("behaviour", [("B16", "ok", fine)], env_(tmp_path), None, 0.5, printing=False)
    assert res["gates"]["hard"]["ok"] and res["passed"]


# ================================================================ 4. gates never pass without a measurement

def test_answer_speed_counts_errors_and_empty_is_not_fast(world, tmp_path):
    rows = [{"id": "a", "sequential": True, "error": True, "seconds": 0.02},   # connection refused at once
            {"id": "b", "sequential": True, "error": True},                     # timed out
            {"id": "c", "sequential": True, "seconds": 4.0}]
    assert [aq.timed_seconds(r) for r in rows] == [180.0, 180.0, 4.0]
    assert aq.percentile([], 0.5) is None

    async def down(client, base, w, q, history):
        raise ConnectionError("Max is down")
    out = aq.run(env_(tmp_path), ["F003"], judge=no_judge, asker=down, log=lambda line: None)
    assert out["speed"]["p50_s"] == float(aq.ASK_TIMEOUT_S)                     # an error is never fast
    gates = qr.speed_gates(out["speed"], {"p50_s", "p95_s"})
    assert not gates["p50_s"]["ok"] and not gates["p95_s"]["ok"]
    gates = qr.speed_gates({"p50_s": None, "p95_s": None}, {"p50_s", "p95_s"})  # an empty slice
    assert gates["p50_s"]["ok"] is False and gates["p50_s"]["why"] == "not measured"


def test_first_sign_none_and_dead_feed_fail_the_gate(tmp_path):
    p = bq.People(None, env_(tmp_path), {"teams": []})
    p.asks = [("pp-models", time.monotonic())]                     # Max never showed a sign of life there
    assert p.first_signs() == [None]
    sp = qr.speed({"behaviour": {"first_sign": [0.4, None]}})
    assert sp["first_sign_missing"] == 1 and sp["first_sign_p95_s"] == 0.4
    g = qr.speed_gates(sp, {"first_sign_p95_s"})["first_sign_p95_s"]
    assert g["ok"] is False and "no sign of life" in g["why"]

    with socket.socket() as s:                                      # a port nobody listens on
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    live = bq.Live(f"http://127.0.0.1:{port}")
    live.watch("prince")
    live.close()
    assert "could not connect" in live.error or "websockets" in live.error
    sp = qr.speed({"behaviour": {"first_sign": [], "first_sign_error": live.error}})
    g = qr.speed_gates(sp, {"first_sign_p95_s"})["first_sign_p95_s"]
    assert g["ok"] is False and "could not be watched" in g["why"]


def test_full_round_never_skips_a_speed_gate():
    gates = qr.speed_gates({})                                      # a full round: every speed gate is needed
    assert set(gates) == {"p50_s", "p95_s", "first_sign_p95_s"} and not any(g["ok"] for g in gates.values())
    assert qr.speed_gates({}, set()) == {}                          # a partial check of a set without speed figures
    no_signs = report(full_sets(behaviour=result("behaviour", OK, items=1)))   # behaviour measured no first sign
    assert not no_signs["passed"] and no_signs["gates"]["first_sign_p95_s"]["why"] == "not measured"
    assert any("not measured" in line for line in qr.summary_lines(no_signs))


def test_judge_pending_is_not_signed_off():
    pending = {**result("judge", {}, items=0, pending=True), "passed": True}      # judge_check with nothing marked
    rep = report(full_sets(judge=pending))
    assert rep["passed"] and rep["signed_off"] is False and rep["pending"] == ["judge marks"]
    assert "  judge: PENDING (Karthi's marks missing) — R1 not signed off" in qr.summary_lines(rep)
    marked = result("judge", {"judge_agree": {"value": 0.9, "mark": 0.85, "ok": True, "hard": False}}, items=40)
    rep = report(full_sets(judge=marked))
    assert rep["passed"] and rep["signed_off"] is True and rep["pending"] == []


# ================================================================ 5. round edge cases

def test_budget_reads_the_live_meter_whatever_ai_usage_dir_says(tmp_path, monkeypatch):
    import ai_usage.meter as meter_mod

    live, other = tmp_path / "live_usage", tmp_path / "other_usage"
    for d, cost in ((live, 0.7), (other, 0.0)):
        d.mkdir()
        (d / f"usage-{date.today().isoformat()}.jsonl").write_text(
            json.dumps({"ts": time.time(), "source": "test", "cost": cost}) + "\n", encoding="utf-8")
    monkeypatch.setattr(meter_mod, "DEFAULT_DIR", live)
    monkeypatch.setenv("AI_USAGE_DIR", str(other))
    assert qr.spent_since(qr.meter_events(time.time() - 60), time.time() - 60) == pytest.approx(0.7)


def test_reuse_copies_todays_limits_into_the_snapshot(tmp_path):
    d = qr.make_dirs(tmp_path, datetime(2026, 12, 5, 9, 0))
    d.read.mkdir()
    (d.read / "limits.toml").write_text("[quality]\nround_budget_usd = 3.0\n", encoding="utf-8")   # yesterday's copy
    own = tmp_path / "own.toml"
    own.write_text("[quality]\nround_budget_usd = 0.5\n", encoding="utf-8")                   # edited today
    qr.copy_limits(d, own)
    qr.restore(d)                                                   # what fresh() does before every set
    assert (d.live / "limits.toml").read_text(encoding="utf-8") == own.read_text(encoding="utf-8")


def test_bad_arguments_start_nothing(tmp_path, monkeypatch, capsys):
    def never(*a, **k):
        raise AssertionError("a round started")
    monkeypatch.setattr(qr, "take_lock", never)
    monkeypatch.setattr(qr, "make_dirs", never)
    for args in (["behavior"], ["answers", "f230"], ["answers", "B05"], ["judge", "F230"]):
        assert qr.main(args) == 2, args
        assert "python run.py quality" in capsys.readouterr().out
    assert qr.main(["help"]) == 0
    assert qr.bad_args(["behaviour", "B05", "s01"]) == [] and qr.bad_args(["F230", "Q05", "runs=1"]) == []
    assert not (tmp_path / "quality").exists()


def test_round_across_midnight_is_not_passed(tmp_path):
    tz = timezone(timedelta(hours=9))
    late = datetime(2026, 12, 5, 23, 40, tzinfo=tz)
    rep = report(full_sets(), started=late, finished=late + timedelta(minutes=45))
    assert rep["day_changed"] is True and rep["checks_ok"] and not rep["passed"]
    assert any("date changed" in line for line in qr.summary_lines(rep))
    qr.write_report(tmp_path / "r.json", rep)
    assert qr.counted(tmp_path) == []
    same_day = report(full_sets(), started=late - timedelta(hours=2), finished=late)
    assert "day_changed" not in same_day and same_day["passed"]


def test_round_pops_ai_usage_dir_while_it_runs(tmp_path, monkeypatch):
    seen = []
    dry_round(monkeypatch, tmp_path, {"mail": lambda e, only: result("mail", OK, items=1)},
              on_meter=lambda: seen.append(os.environ.get("AI_USAGE_DIR")))
    monkeypatch.setenv("AI_USAGE_DIR", str(tmp_path / "sandbox_usage"))
    qr.main(["mail"])
    assert seen and set(seen) == {None}                             # the live meter during the round
    assert os.environ["AI_USAGE_DIR"] == str(tmp_path / "sandbox_usage")    # given back afterwards


# ---------------------------------------------------------------- a dry round: fake programs, fake sets, no AI

def dry_round(monkeypatch, tmp_path, sets: dict, on_meter=lambda: None) -> dict:
    """main() with every expensive part faked: programs that start nothing, the given set functions, no meter."""
    counts = {"programs": 0}
    for name in ("MAX_URL", "TEAMS_SIM_URL", "TEAMS_SIM_PORT", "QUALITY_OUT", "QUALITY_DAY", *qr.OWN):
        if name in os.environ:                    # main() sets these for its sets: given back after the test
            monkeypatch.setenv(name, os.environ[name])
        else:
            monkeypatch.delenv(name, raising=False)

    class FakePrograms:
        def __init__(self, d, env_, sim_port, bot_port):
            counts["programs"] += 1
            self.max_url, self.sim_url = "http://max.test", "http://sim.test"

        def start(self):
            pass

        def stop(self):
            pass

        def wait_ready(self, seconds):
            return {"state": "ready"}

        def retries(self):
            return []

        def fresh(self):
            pass

    def events(since):
        on_meter()
        return []
    monkeypatch.setattr(qr, "Programs", FakePrograms)
    monkeypatch.setattr(qr, "runners", lambda: sets)
    monkeypatch.setattr(qr, "meter_events", events)
    monkeypatch.setattr(qr, "git_commit", lambda: "")
    monkeypatch.setattr(qr, "models", lambda: ("fake-model", ""))
    monkeypatch.setattr(qr, "seed_decisions", lambda e: None)
    monkeypatch.setattr(qr, "budget_check", lambda since, **kw: (lambda: None))
    return counts
