"""Step 11 fix B (first real-AI round, B07 / B08 / B09): a chase or a digest for a plan kept without a Teams service
URL (made by a route, or a person who never wrote to Max) went to the Teams SDK's default service (real Teams: 401 in
the simulator), so no chase and no digest ever arrived. Now Max uses the service he knows (the app's own in simulator
mode, else the latest one a Teams message came with). Offline and free: the real simulated world, a fake Teams."""

from __future__ import annotations

from max.agent import sweeps
from max.store import runs as rs
from tests.unit.test_agent import ID, place
from tests.unit.test_agent import world  # noqa: F401 (the fixture)
from tests.unit.test_chases import CHANNEL, To, plan_with, setup, sweep_at
from tests.unit.test_jobs import tokyo

SIM = "http://127.0.0.1:5100/"


def watch(answers, private):
    """Record where Max opens a 1:1 chat and which service each proactive message goes to."""
    opened, runs = [], []

    async def open_personal(person, service_url=""):
        opened.append(service_url)
        return f"a:{person}"

    def out_to(run, conversation):
        runs.append(run.get("service_url"))
        return To(conversation, private)
    answers.open_personal, answers.out_to = open_personal, out_to
    return opened, runs


def test_a_chase_for_a_plan_without_a_service_url_uses_the_known_one(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    answers.service_url = SIM                                # max/app.py sets it in simulator mode
    opened, runs = watch(answers, private)
    plan_with(world["k"], {"Launch post": ("rachitaa", "2026-12-03")})     # plans.service_url = "" (as a route makes)
    sweep_at(world, eng, tokyo(2026, 12, 2, 9))
    assert opened == [SIM]                                   # her 1:1 chat opened at the known service
    assert runs and set(runs) == {SIM}                       # and the chase posted there, never the SDK default
    row = world["k"].conn.execute("SELECT service_url FROM personal_chats WHERE person = ?",
                                  (ID("rachitaa"),)).fetchone()
    assert row[0] == SIM                                     # remembered with it for the next time


def test_the_digest_for_a_plan_without_a_service_url_uses_the_known_one(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    answers.service_url = SIM
    _, runs = watch(answers, private)
    plan_with(world["k"], {"Launch post": ("rachitaa", "2026-12-31")})
    world["loop"].run_until_complete(sweeps.post_digests(eng, answers, tokyo(2026, 12, 7, 9)))
    assert private.where[-1] == place(world["k"], CHANNEL)["graph_id"] and runs[-1] == SIM


def test_without_the_apps_own_the_latest_teams_service_is_used(world, tmp_path, meter):
    answers, eng, private = setup(world, tmp_path, meter)
    answers.service_url = ""                                 # real Teams: the app knows none of its own
    conn = world["k"].conn
    assert answers.known_service_url("https://given/") == "https://given/"
    rs.new_run(conn, conversation="c1", asker=ID("prince"), asker_name="Prince", message_id="fix-b-svc-1",
               question="q", task_type="answer", service_url="https://smba.example/apac/")
    assert answers.known_service_url() == "https://smba.example/apac/"
