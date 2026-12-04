"""End-to-end runs: the simulated Teams and Max as two real programs talking over HTTP (free ports, own database).

Their output goes to log files (never to an unread pipe: a full pipe freezes the program, found 27 Nov 2026).
"""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
RESET_S = 120          # rebuilding the world and telling Max can take a while on a busy PC (e2e 1 Dec 2026)


def pytest_configure(config):
    """Every temp file of this run (pytest's, Edge's profile, the two programs') goes to data/test-tmp/e2e/."""
    from tests import sandbox

    sandbox.use_test_folders("e2e")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_until_up(url: str, proc: subprocess.Popen, log: Path, seconds: float = 30) -> None:
    end = time.time() + seconds
    while time.time() < end:
        if proc.poll() is not None:
            raise RuntimeError(f"{url} exited early:\n{log.read_text(encoding='utf-8', errors='replace')[-3000:]}")
        try:
            if httpx.get(url, timeout=1).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"{url} did not start in {seconds} s")


@pytest.fixture(scope="session")
def running(tmp_path_factory):
    """Starts both programs once for the whole e2e run. Yields the simulator's base URL."""
    import run
    from teams_sim.cloud.bot_connector import guid
    from tests.e2e import fake_ai

    run.build_screens()  # always test the current screens, never an old build
    folder = tmp_path_factory.mktemp("run")
    sim_port, bot_port, ai_port = free_port(), free_port(), free_port()
    ai = fake_ai.start(ai_port)          # Max's AI model: scripted, free, the same every run
    env = {**os.environ, "PYTHONUTF8": "1", "TEAMS_SIM_PORT": str(sim_port), "BOT_PORT": str(bot_port),
           "TEAMS_MODE": "sim", "MAX_BOT_URL": f"http://127.0.0.1:{bot_port}/api/messages",
           "TEAMS_SIM_DB": str(folder / "teams_sim.db"),
           "TEAMS_SIM_TODAY": "2026-11-27", "WORLD_CACHE_DIR": str(folder / "world_cache"),  # a fixed day: fixed dates
           "MAX_DATA_DIR": str(folder / "max_data"), "LIMITS_FILE": str(folder / "limits.toml"),
           "GRAPH_URL": f"http://127.0.0.1:{sim_port}/graph/v1.0",
           "LLM_PROVIDER": "openai_compatible", "LLM_BASE_URL": f"http://127.0.0.1:{ai_port}/v1",
           "LLM_API_KEY": "fake", "LLM_MODEL": "fake", "LLM_FALLBACK_MODEL": "", "LLM_EMBED_MODEL": "",
           "AI_USAGE_DIR": str(folder / "ai_usage"), "SIM_CLOCK_FILE": str(folder / "sim_clock.json"),
           # Step 10: Max's home team (its owners set Max up) = Product Planning; Karthi is an extra admin
           "MAX_HOME_TEAM": guid("team", "planning"), "MAX_SETUP_ADMINS": guid("user", "karthi")}
    # free runs: Max reads everything but uses no AI for it (keyword search; pictures by OCR)
    (folder / "limits.toml").write_text("[knowledge]\nai_vision = false\nmeaning_search = false\n", encoding="utf-8")
    procs, logs = [], []
    for name, module in (("teams_sim", "teams_sim.server"), ("max", "max.app")):
        log = folder / f"{name}.log"
        out = open(log, "w", encoding="utf-8")
        procs.append(subprocess.Popen([sys.executable, "-m", module], cwd=ROOT, env=env, stdout=out,
                                      stderr=subprocess.STDOUT))
        logs.append((log, out))
    try:
        wait_until_up(f"http://127.0.0.1:{sim_port}/api/state?as=prince", procs[0], logs[0][0])
        wait_until_up(f"http://127.0.0.1:{bot_port}/health", procs[1], logs[1][0])
        yield f"http://127.0.0.1:{sim_port}"
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        for _, out in logs:
            out.close()
        ai.should_exit = True


@pytest.fixture
def sim(running):
    """A fresh start set for each test: the first reset builds it from the world, later ones restore it (the
    simulator keeps it; the day is pinned). Tests of the rebuild itself use /api/reset?fresh=1."""
    httpx.post(f"{running}/api/reset", json={}, timeout=RESET_S).raise_for_status()
    return running


# ---------------------------------------------------------------- browser (Edge already on the PC, via Playwright)
TIMEOUT = 15_000


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        # E2E_HEADED=1: watch the tests in a visible, slowed-down Edge window
        headed = os.environ.get("E2E_HEADED") == "1"
        b = p.chromium.launch(channel="msedge", headless=not headed, slow_mo=600 if headed else 0)
        yield b
        b.close()


def open_as(browser: Browser, sim: str, person: str, query: str) -> Page:
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    page.set_default_timeout(TIMEOUT)
    page.goto(f"{sim}/?as={person}&theme=light&{query}")
    return page


def messages(page: Page, author: str | None = None):
    sel = '[data-testid="msg"]' + (f'[data-author="{author}"]' if author else "")
    return page.locator(sel)
