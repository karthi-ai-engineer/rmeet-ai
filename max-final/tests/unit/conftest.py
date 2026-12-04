"""Shared test helpers: a fake model backend, a fake clock, a throwaway usage meter. No network, no cost."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from ai_usage import Meter
from max.llm import LLM, BackendError, Result
from tests import sandbox, world_copy


def pytest_configure(config):
    """Before any fixture runs (module-scoped worlds included): every place a test could write is a test folder,
    never the real data/ (world cache, clock, limits, AI usage, Max's data and logs, TEMP/TMP)."""
    sandbox.use_test_folders("unit")


@pytest.fixture(scope="session", autouse=True)
def remembered_ocr():
    """OCR results remembered by the picture's content in data/test-cache/ocr/: a picture is read once by the real
    engine, then never again (test_extract's own OCR tests swap in their own reader)."""
    from max.knowledge import extract

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(extract, "ocr_picture", sandbox.remembered(extract.ocr_picture, sandbox.CACHE / "ocr"))
        yield


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    slept: list


class FakeBackend:
    """Plays a script per model. Each step: a str (answer), a BackendError (raised), or ('slow', seconds)."""

    def __init__(self, clock: FakeClock, script: dict[str, list]):
        self.clock, self.script = clock, {m: list(steps) for m, steps in script.items()}
        self.calls: list[str] = []
        self.seen = []

    async def generate(self, model, prompt, system, max_output_tokens, timeout_s):
        self.calls.append(model)
        steps = self.script.get(model) or [BackendError("not_found", 404)]
        step = steps.pop(0) if len(steps) > 1 else steps[0]
        if isinstance(step, tuple) and step[0] == "slow":
            import asyncio
            await asyncio.sleep(step[1])          # real (short) delay so asyncio.wait_for can time out
            return Result("late answer", {"in": 10, "out": 2})
        if isinstance(step, BackendError):
            self.clock.now += 0.2
            raise step
        self.clock.now += 0.5
        return step if isinstance(step, Result) else Result(step, {"in": 100, "out": 20})

    async def chat(self, model, turns, system, tools, max_output_tokens, timeout_s, effort=None, no_calls=False):
        """Same script; a step may also be a Result with tool_calls. Remembers what the model was shown."""
        self.seen.append({"model": model, "turns": list(turns), "system": system, "tools": [t.name for t in tools], "no_calls": no_calls})
        return await self.generate(model, "", system, max_output_tokens, timeout_s)

    seen: list = []


@pytest.fixture(autouse=True)
def own_limits_file(tmp_path, monkeypatch):
    """Tests never read or change the real data/limits.toml."""
    monkeypatch.setenv("LIMITS_FILE", str(tmp_path / "limits.toml"))
    monkeypatch.setenv("SIM_CLOCK_FILE", str(tmp_path / "sim_clock.json"))   # time travel never leaks between tests
    monkeypatch.setenv("AI_USAGE_DIR", str(tmp_path / "ai_usage"))          # never the real usage meter


@pytest.fixture
def clock():
    c = FakeClock()
    c.slept = []
    return c


@pytest.fixture
def meter(tmp_path):
    return Meter(tmp_path / "ai_usage")


@pytest.fixture
def make_llm(clock, meter):
    def make(script: dict, models=("main", "backup"), **kw):
        backend = FakeBackend(clock, script)
        llm = LLM(backend, meter, list(models), sleep=clock.sleep, clock=clock, **kw)
        return llm, backend
    return make


@pytest.fixture(scope="session")
def world_cache():
    """The world's files for the pinned day, kept in data/test-cache/world_cache (made once, shared by every test
    process: both databases store their absolute paths)."""
    return world_copy.world_files()


@pytest.fixture(autouse=True)
def fixed_world_day(world_cache, monkeypatch):
    """The simulated Teams' world always for the same day in tests; its files made once per test run."""
    monkeypatch.setenv("TEAMS_SIM_TODAY", "2026-11-27")
    monkeypatch.setenv("WORLD_CACHE_DIR", str(world_cache))


_SIM_TEMPLATES: dict = {}


@pytest.fixture(autouse=True)
def prefilled_sim(fixed_world_day, monkeypatch, tmp_path_factory):
    """Speed (Step 8): filling a new simulated Teams with the world (~1,300 messages, 40 files) took ~10 s per test.
    It is filled ONCE per pinned day and copied into each test's new database: the same start state, just faster.
    Only for a pinned day (TEAMS_SIM_TODAY); an existing database is never touched."""
    from teams_sim.cloud import store

    real = store.connect

    def connect(path):
        p, day = Path(path), os.environ.get("TEAMS_SIM_TODAY")
        if day and str(path) != ":memory:" and not p.exists():
            key = (day, os.environ.get("WORLD_CACHE_DIR"))
            if key not in _SIM_TEMPLATES:
                template = tmp_path_factory.mktemp("sim_world") / "sim.db"
                conn = real(template)
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                conn.close()
                _SIM_TEMPLATES[key] = template
            p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(_SIM_TEMPLATES[key], p)
        return real(p)

    monkeypatch.setattr(store, "connect", connect)
