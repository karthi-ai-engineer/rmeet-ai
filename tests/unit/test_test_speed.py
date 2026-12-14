"""The test speed plan's edge cases (docs/plans/test-speed.md): masters built once and copied, remembered OCR, the
simulator's snapshot reset, limited test processes, and tests that never touch the real data/ folder.
All fast (a tiny fake builder), except test_master_a_equals_a_fresh_build (one real build)."""

import json
import logging
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import run
from tests import sandbox, world_copy

ROOT = Path(__file__).resolve().parents[2]


def fake_build(folder):
    (folder / "data.txt").write_text("ready")


# ---------------------------------------------------------------- 1. fingerprint

def test_fingerprint_changes_with_its_inputs(tmp_path):
    files = {"max/a.py": "x = 1", "world/facts.yaml": "a: 1", "limits.toml": "[ai]", "requirements.txt": "httpx",
             "tests/world_copy.py": "# builder", "tests/unit/test_x.py": "def test(): pass", "data/x.py": "",
             ".venv/lib.py": "", "teams_sim/web/node_modules/m.toml": ""}
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    fp = lambda **kw: world_copy.fingerprint(tmp_path, **{"today": "2026-12-04", **kw})  # noqa: E731
    base = fp()
    assert base == fp()                                                    # the same inputs: the same master
    assert fp(today="2026-12-05") != base and fp(day="2026-11-28") != base  # today's date, the pinned day
    for changed in ("max/a.py", "world/facts.yaml", "limits.toml", "requirements.txt", "tests/world_copy.py"):
        old = (tmp_path / changed).read_text()
        (tmp_path / changed).write_text(old + "\n# changed")
        assert fp() != base, changed
        (tmp_path / changed).write_text(old)
    for ignored in ("tests/unit/test_x.py", "data/x.py", ".venv/lib.py", "teams_sim/web/node_modules/m.toml"):
        (tmp_path / ignored).write_text("# changed")
        assert fp() == base, ignored
    (tmp_path / "max/new.py").write_text("")
    assert fp() != base                                                    # a new code file


# ---------------------------------------------------------------- 2-4. building a master: once, safely

TWO_WORKERS = r"""
import sys, time
from pathlib import Path
from tests import world_copy
cache = Path(sys.argv[1])
def build(folder):
    with open(cache / "builds.log", "a") as f:
        f.write("built\n")
    time.sleep(1.5)
    (folder / "data.txt").write_text("ready")
print(world_copy.master("fake", build, cache=cache, key="k1"))
"""


def test_two_workers_build_the_master_once(tmp_path):
    procs = [subprocess.Popen([sys.executable, "-c", TWO_WORKERS, str(tmp_path)], cwd=ROOT, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) for _ in range(2)]
    outs = [p.communicate(timeout=60) for p in procs]
    assert all(p.returncode == 0 for p in procs), outs
    paths = {out.strip() for out, _ in outs}
    assert paths == {str(tmp_path / "fake-k1")}                            # both use the same master
    assert (tmp_path / "builds.log").read_text().count("built") == 1      # built once: the other waited
    assert (tmp_path / "fake-k1" / "data.txt").read_text() == "ready" and not (tmp_path / "fake.lock").exists()


def test_a_half_built_master_is_never_used(tmp_path):
    half = tmp_path / "fake-k1.tmp"                                        # left by a crash in an earlier run
    half.mkdir()
    (half / "data.txt").write_text("half")

    def crash(folder):
        (folder / "data.txt").write_text("half")
        raise RuntimeError("the worker was killed")
    with pytest.raises(RuntimeError):
        world_copy.master("fake", crash, cache=tmp_path, key="k2")
    assert not (tmp_path / "fake-k2").exists() and not (tmp_path / "fake.lock").exists()
    built = world_copy.master("fake", fake_build, cache=tmp_path, key="k1")
    assert (built / "data.txt").read_text() == "ready" and not half.exists()
    newer = world_copy.master("fake", fake_build, cache=tmp_path, key="k2")   # its own crash leftover: built again
    assert (newer / "data.txt").read_text() == "ready"
    # today's older master stays (another test process of this run may still be copying it) ...
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fake-k1", "fake-k2"]
    yesterday = time.time() - 86400
    os.utime(tmp_path / "fake-k1", (yesterday, yesterday))
    os.utime(tmp_path / "fake-k2", (yesterday, yesterday))
    world_copy.master("fake", fake_build, cache=tmp_path, key="k3")    # ... masters from an earlier day go
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fake-k3"]


def test_a_stale_lock_is_taken_over(tmp_path):
    gone = int(subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True,
                              text=True).stdout)
    lock = tmp_path / "fake.lock"
    lock.write_text(f"{gone} {time.time()}")                               # its builder is gone
    t0 = time.monotonic()
    assert (world_copy.master("fake", fake_build, cache=tmp_path, key="k1") / "data.txt").exists()
    assert time.monotonic() - t0 < 5 and not lock.exists()
    lock.write_text(f"{os.getpid()} {time.time() - world_copy.STALE_S - 1}")   # alive and slow: still waited for
    with pytest.raises(TimeoutError):
        with world_copy.locked(tmp_path, "fake", wait_s=0.6):
            pass
    lock.unlink()
    lock.write_text(f"{os.getpid()} {time.time()}")                        # a live builder is waited for
    with pytest.raises(TimeoutError):
        with world_copy.locked(tmp_path, "fake", wait_s=0.6):
            pass
    assert lock.exists()


# ---------------------------------------------------------------- 5-7. copies

def two_databases(outside: Path):
    """A tiny master like the real one: Max's database stores paths into the master, the simulator's into the
    shared world cache (here: `outside`)."""
    def build(folder):
        f = folder / "max" / "files" / "f1" / "1.0" / "Plan.xlsx"
        f.parent.mkdir(parents=True)
        f.write_bytes(b"x" * 100)
        os.utime(f, (1_700_000_000, 1_700_000_000))
        w = outside / "Plan.xlsx"
        w.write_bytes(b"w")
        for db, rows in ((folder / "max" / "max.db", [("f1", str(f))]), (folder / "sim.db", [("f1", str(w))])):
            conn = sqlite3.connect(db)
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("CREATE TABLE file_versions (item_id TEXT, path TEXT)")
            conn.executemany("INSERT INTO file_versions VALUES (?, ?)", rows)
            conn.execute("CREATE TABLE extractions (item_id TEXT, made_at TEXT)")
            conn.execute("INSERT INTO extractions VALUES ('f1', '2023-11-15T00:00:00+00:00')")  # after the file
            conn.commit()
            conn.close()
    return build


def paths(db: Path) -> list[str]:
    conn = sqlite3.connect(db)
    try:
        return [r[0] for r in conn.execute("SELECT path FROM file_versions")]
    finally:
        conn.close()


@pytest.fixture
def tiny(tmp_path):
    outside = tmp_path / "world_cache"
    outside.mkdir()
    m = world_copy.master("tiny", two_databases(outside), cache=tmp_path / "cache", key="k1")
    return {"master": m, "outside": outside, "tmp": tmp_path}


def test_every_path_in_a_copy_exists(tiny):
    m = tiny["master"]
    assert not [p for p in m.rglob("*") if p.name.endswith(("-wal", "-shm"))]   # checkpointed and closed
    dest = world_copy.copy(m, tiny["tmp"] / "copy")
    [mine] = paths(dest / "max" / "max.db")
    assert Path(mine).exists() and Path(mine).is_relative_to(dest)          # Max's files: inside the copy
    [shared] = paths(dest / "sim.db")
    assert Path(shared).exists() and Path(shared).is_relative_to(tiny["outside"])   # world files: shared cache


def test_a_copy_needs_no_reread(tiny):
    from max.knowledge import index

    dest = world_copy.copy(tiny["master"], tiny["tmp"] / "copy")
    [mine] = paths(dest / "max" / "max.db")
    original = tiny["master"] / "max" / "files" / "f1" / "1.0" / "Plan.xlsx"
    assert os.path.getmtime(mine) == os.path.getmtime(original) == 1_700_000_000   # file times kept
    reading = {"made_at": "2023-11-15T00:00:00+00:00"}
    assert not index._older_than_file(reading, mine)                         # Max keeps its reading
    plain = tiny["tmp"] / "plain.xlsx"
    shutil.copy(original, plain)                                             # a copy without its time ...
    assert index._older_than_file(reading, str(plain))                       # ... would be read (and OCR'd) again


def test_copies_are_independent(tiny):
    one = world_copy.copy(tiny["master"], tiny["tmp"] / "one")
    two = world_copy.copy(tiny["master"], tiny["tmp"] / "two")
    conn = sqlite3.connect(one / "max" / "max.db")
    conn.execute("UPDATE file_versions SET item_id = 'changed'")
    conn.commit()
    conn.close()
    (one / "max" / "files" / "f1" / "1.0" / "Plan.xlsx").write_bytes(b"changed")
    for other in (two, tiny["master"]):
        conn = sqlite3.connect(other / "max" / "max.db")
        assert [r[0] for r in conn.execute("SELECT item_id FROM file_versions")] == ["f1"]
        conn.close()
        assert (other / "max" / "files" / "f1" / "1.0" / "Plan.xlsx").read_bytes() == b"x" * 100


# ---------------------------------------------------------------- 8. the real master A (the one slow test)

def rows(db: Path, sql: str) -> list:
    conn = sqlite3.connect(db)
    try:
        return sorted(tuple(r) for r in conn.execute(sql))
    finally:
        conn.close()


def test_master_a_equals_a_fresh_build(tmp_path):
    copied = world_copy.copy(world_copy.master_a(), tmp_path / "copy")
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    world_copy.build_a(fresh)
    for name, sql in {
        "places": "SELECT key, kind, team_id, graph_id, name, private, members FROM places",
        "messages": "SELECT kind, item_id, content_hash, deleted, source FROM raw_items",
        "pieces": "SELECT item_key, place_key, source, title, location, text, author, modified, tokens FROM pieces",
        "files": "SELECT item_id, version, place_key, name, modified, by_name, size, current FROM file_versions",
        "readings": "SELECT item_id, version, method, quality, note, sections FROM extractions",
    }.items():
        a, b = rows(copied / "max" / "max.db", sql), rows(fresh / "max" / "max.db", sql)
        assert a and a == b, name
    for folder in (copied, fresh):                                           # every file Max kept, in its own folder
        assert all(Path(p).is_relative_to(folder) and Path(p).exists()
                   for (p,) in rows(folder / "max" / "max.db", "SELECT path FROM file_versions"))
    from teams_sim.cloud.store import TABLES
    for t in TABLES:
        assert rows(copied / "sim.db", f"SELECT * FROM {t}") == rows(fresh / "sim.db", f"SELECT * FROM {t}"), t
    assert json.loads((copied / "state.json").read_text())["read"] == json.loads((fresh / "state.json").read_text())["read"]


# ---------------------------------------------------------------- 9. remembered OCR

def test_ocr_is_remembered_by_content(tmp_path):
    from max.knowledge import extract

    assert getattr(extract.ocr_picture, "remembered", False)                 # the tests' OCR (conftest)
    calls = []

    def engine(data):
        calls.append(data)
        return f"text of {data.decode()}"
    ocr = sandbox.remembered(engine, tmp_path)
    assert ocr(b"chart") == "text of chart" and calls == [b"chart"]
    assert ocr(b"chart") == "text of chart" and calls == [b"chart"]         # saved text; the engine never asked
    assert sandbox.remembered(engine, tmp_path)(b"chart") == "text of chart" and len(calls) == 1   # another run
    assert ocr(b"chart v2") == "text of chart v2" and calls == [b"chart", b"chart v2"]   # changed: read again


# ---------------------------------------------------------------- 10-11. the simulator's reset

def sim_rows(conn) -> dict:
    from teams_sim.cloud.store import TABLES
    return {t: sorted(tuple(r) for r in conn.execute(f"SELECT * FROM {t}")) for t in TABLES}


@pytest.fixture(scope="module")
def reset_sim(tmp_path_factory):
    """One simulator for both reset tests; its first reset is a full one (and saves the snapshot)."""
    from teams_sim.server import create_app

    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TEAMS_SIM_TODAY", world_copy.DAY)
        mp.setenv("SIM_CLOCK_FILE", str(tmp_path_factory.mktemp("clock") / "sim_clock.json"))
        app = create_app(db_path=world_copy.copy_sim(tmp_path_factory.mktemp("reset") / "sim.db"), bot_url=None)
        client = TestClient(app)
        client.post("/api/reset", json={}).raise_for_status()
        yield {"app": app, "client": client, "start": sim_rows(app.state.conn)}


def test_reset_restores_the_snapshot(reset_sim, monkeypatch):
    from teams_sim.cloud import clock, store

    monkeypatch.setenv("TEAMS_SIM_TODAY", world_copy.DAY)
    client, conn = reset_sim["client"], reset_sim["app"].state.conn
    rebuilt = []
    monkeypatch.setattr(store, "reset", lambda c: rebuilt.append(c))
    client.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models", "text": "temp"})
    conn.execute("BEGIN")
    store.add_mail(conn, sender="prince@thirdwave.example", sender_name="Prince", subject="Sent in a test", body="x",
                   to=[{"address": "praga@thirdwave.example"}, {"address": "someone@outside.example"}])  # + logged
    store.add_event(conn, eid="booked-in-a-test", subject="Booked", body="", start="2026-11-28T01:00:00Z",
                    end="2026-11-28T02:00:00Z", organizer="prince",
                    attendees=[{"address": "praga@thirdwave.example"}])
    conn.execute("COMMIT")
    client.post("/api/clock", json={"to": "hour"}).raise_for_status()
    assert clock.offset_s() > 0 and sim_rows(conn) != reset_sim["start"] and store.outbound(conn)
    client.post("/api/reset", json={}).raise_for_status()
    assert rebuilt == []                                                     # restored, not rebuilt
    assert sim_rows(conn) == reset_sim["start"] and store.outbound(conn) == []
    assert clock.offset_s() == 0
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"        # the same open database, still WAL
    assert client.get("/api/channels/pp-models/threads", params={"as": "prince"}).status_code == 200


def test_fresh_reset_rebuilds(reset_sim, monkeypatch):
    from teams_sim.cloud import store

    monkeypatch.setenv("TEAMS_SIM_TODAY", world_copy.DAY)
    real, rebuilt = store.reset, []

    def counted(conn):
        rebuilt.append(1)
        real(conn)
    monkeypatch.setattr(store, "reset", counted)
    conn = reset_sim["app"].state.conn
    conn.execute("DELETE FROM messages WHERE where_id = 'pp-models'")
    reset_sim["client"].post("/api/reset?fresh=1", json={}).raise_for_status()
    assert rebuilt == [1] and sim_rows(conn) == reset_sim["start"]          # built again from the world


def test_without_a_pinned_day_every_reset_rebuilds(tmp_path, monkeypatch):
    """The live simulator (real time) never restores a snapshot: its start set changes with the time."""
    from teams_sim.cloud import store
    from teams_sim.server import create_app

    app = create_app(db_path=world_copy.copy_sim(tmp_path / "sim.db"), bot_url=None)
    rebuilt = []
    monkeypatch.setattr(store, "reset", lambda c: rebuilt.append(1))
    monkeypatch.delenv("TEAMS_SIM_TODAY")
    client = TestClient(app)
    client.post("/api/reset", json={}).raise_for_status()
    client.post("/api/reset", json={}).raise_for_status()
    assert rebuilt == [1, 1]


# ---------------------------------------------------------------- 12, 14. run.py

CHILD = r"""
import json, os, sys
info = {"omp": os.environ.get("OMP_NUM_THREADS"), "temp": os.environ.get("TEMP")}
if os.name == "nt":
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.GetCurrentProcess())
    mask, system = ctypes.c_size_t(), ctypes.c_size_t()
    k.GetProcessAffinityMask(h, ctypes.byref(mask), ctypes.byref(system))
    info |= {"low": k.GetPriorityClass(h) == 0x4000, "cpus": bin(mask.value).count("1")}
else:
    info |= {"low": os.nice(0) >= 10, "cpus": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else 4}
print(json.dumps(info))
"""


def test_children_are_limited():
    parent = ("import run, subprocess, sys; run.limit_this_process(); "
              f"sys.exit(subprocess.run([sys.executable, '-c', {CHILD!r}]).returncode)")
    out = subprocess.run([sys.executable, "-c", parent], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    info = json.loads(out.stdout.strip().splitlines()[-1])
    assert info["low"] and info["cpus"] == min(run.TEST_CPUS, os.cpu_count()) and info["omp"] == "1"


def test_run_py_builds_the_right_pytest_command():
    one = ["-m", "pytest"]
    assert run.pytest_args("unit", []) == [*one, "-n", "4", "--dist", "loadfile"]
    assert run.pytest_args("unit", ["--workers", "2"]) == [*one, "-n", "2", "--dist", "loadfile"]
    assert run.pytest_args("unit", ["--workers=1"]) == one                  # one process, as before
    assert run.pytest_args("unit", ["--workers", "1", "-x"]) == [*one, "-x"]
    f = "tests/unit/test_agent.py"
    assert run.pytest_args("unit", [f]) == [*one, f]                        # one file: one process
    assert run.pytest_args("unit", [f"{f}::test_x", "-q"]) == [*one, f"{f}::test_x", "-q"]
    two = [f, "tests/unit/test_sync.py"]
    assert run.pytest_args("unit", two) == [*one, "-n", "4", "--dist", "loadfile", *two]
    assert run.pytest_args("unit", ["tests/unit"])[2:4] == ["-n", "4"]       # a folder is many files
    assert run.pytest_args("unit", ["-k", "agent"])[2:4] == ["-n", "4"]
    assert run.pytest_args("unit", ["-n", "2"]) == [*one, "-n", "2"]         # your own -n wins
    assert run.pytest_args("e2e", []) == [*one, "tests/e2e"]                 # browser tests: always one process
    assert run.pytest_args("e2e", ["-x"]) == [*one, "tests/e2e", "-x"]
    w = ["-W", "ignore::DeprecationWarning"]                                    # an option value, not a test
    assert run.pytest_args("e2e", w) == [*one, "tests/e2e", *w]
    assert run.pytest_args("unit", w)[2:4] == ["-n", "4"]
    assert run.pytest_args("e2e", ["tests/e2e/test_hello_e2e.py"]) == [*one, "tests/e2e/test_hello_e2e.py"]
    with pytest.raises(SystemExit):
        run.pytest_args("unit", ["--workers", "0"])


# ---------------------------------------------------------------- 13, 15. the real data/ is never touched

def real_data() -> set[str]:
    data = sandbox.DATA
    if not data.exists():
        return set()
    own = (sandbox.CACHE, sandbox.TMP)
    return {str(p.relative_to(data)) for p in data.rglob("*")
            if not any(p == o or p.is_relative_to(o) for o in own)}


@pytest.fixture(scope="module")
def module_scoped_writes():
    """What a module-scoped world sees (it is set up before any function-scoped fixture): it writes the clock, the
    limits, the AI usage and Max's log where the session settings point."""
    from ai_usage import Meter
    from limits import LimitsStore
    from max import app as max_app
    from max.log import setup_logging
    from teams_sim.cloud import clock

    before = real_data()
    where = {"world": os.environ.get("WORLD_CACHE_DIR"), "clock": str(clock.path()),
             "limits": str(LimitsStore().user_file), "usage": str(Meter().dir), "max": str(max_app.data_dir()),
             "temp": tempfile.gettempdir()}
    clock.set_offset(60)
    clock.set_offset(0)
    own = LimitsStore().user_file
    kept = own.read_bytes() if own.exists() else None
    LimitsStore().update({"ai": {"daily_requests": 123}})
    own.write_bytes(kept) if kept is not None else own.unlink()   # later test files on this worker never see 123
    level = logging.getLogger().level
    setup_logging("max", max_app.data_dir(), console_level="CRITICAL").info("a test line")
    for h in [h for h in logging.getLogger().handlers if getattr(h, "_max_handler", False)]:
        logging.getLogger().removeHandler(h)
        h.close()
    logging.getLogger().setLevel(level)
    return {"before": before, "after": real_data(), "where": where}


def test_tests_never_touch_real_data(module_scoped_writes, monkeypatch):
    w = module_scoped_writes
    assert w["after"] == w["before"]
    for name, path in w["where"].items():
        p = Path(path).resolve()
        assert p.is_relative_to(sandbox.CACHE) or p.is_relative_to(sandbox.TMP), (name, path)
    assert Path(w["where"]["temp"]).resolve().is_relative_to(sandbox.tmp_for("unit"))
    assert not sandbox.tmp_for("e2e").is_relative_to(sandbox.tmp_for("unit"))   # 15: a unit run never cleans e2e's
    assert not sandbox.tmp_for("unit").is_relative_to(sandbox.tmp_for("e2e"))
    # Max's own log follows MAX_DATA_DIR (it used to go to data/logs whatever the setting)
    from max import app as max_app

    async def no_server(settings):
        return None
    monkeypatch.setattr(max_app, "serve", no_server)
    monkeypatch.setenv("MAX_DATA_DIR", str(Path(tempfile.gettempdir()) / "max-main"))
    root, level = logging.getLogger(), logging.getLogger().level
    try:
        max_app.main()
    finally:
        for h in [h for h in root.handlers if getattr(h, "_max_handler", False)]:
            root.removeHandler(h)
            h.close()
        root.setLevel(level)
    assert (Path(tempfile.gettempdir()) / "max-main" / "logs" / "max.log").exists()
    assert real_data() == w["before"]
