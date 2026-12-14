"""
The fake company built once, then copied (test speed plan, Part 2, 4 Dec 2026). Building the simulated Teams and Max's
first full read takes ~30 s; a test now starts from a copy of a ready-made "master" instead.

  w = open_a(folder)       a copy of master A, opened: {"sim", "k", "loop"} (the simulator app, Max's knowledge)
  copy_sim(db_path)        only master A's simulator database (the start set; Max has read nothing)
  w = open_b(folder)       a copy of master B (test_knowledge): {"sim", "graph", "conn", "report", "built", "tmp"}
  world_files()            the pinned day's world files in data/test-cache/world_cache (made once, under a lock)

  master(name, build)      the master for today: data/test-cache/<name>-<fingerprint>/, built once by build(folder)
  copy(master, dest)       a test's own copy: file times kept (no re-read, no re-OCR), stored file paths moved to dest

How a master is made: built into <name>-<fingerprint>.tmp/ under a lock (<name>.lock: the builder's PID and start
time; a lock whose builder is gone or older than 10 min is taken over), every database checkpointed and closed (no
-wal / -shm left), then renamed (retried while Windows or the virus scanner holds a file). A .tmp folder is never
used: a crash while building just means the next run builds again. Old masters are removed when a new one is made.

The fingerprint covers every non-test .py / .yaml / .toml file, requirements.txt, this file, the pinned day and
today's real date (Max's reading window counts back from the real now), so a master lives at most one day and any
code change makes a new one.

Master A: the simulator on the pinned day + Max's full read (Knowledge.update, quick PDF/Word readers), as
test_agent's `world`, test_sync's `synced` and test_mail_tools' `mailworld` used to build it. Master B: test_knowledge's
read (its own NOW, gap_min=45) with its read report.
"""

from __future__ import annotations

import gc
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
from contextlib import contextmanager, suppress
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "test-cache"
WORLD_CACHE = CACHE / "world_cache"
DAY = "2026-11-27"                  # the simulator's pinned day in the unit tests
STALE_S = 600                       # a lock older than this is taken over (its builder hung)
WAIT_S = 1800                       # give up waiting for another builder after this long
MASTER_JSON = "master.json"         # inside a master: the folder it was built in (to move stored paths)
SKIP_DIRS = {".venv", "venv", "node_modules", "dist", ".git", "__pycache__", ".pytest_cache"}
SKIP_TOP = {"data", "tests"}         # runtime data; the tests themselves (except this file)


# ---------------------------------------------------------------- fingerprint

def fingerprint(root: Path = ROOT, day: str = DAY, today: str | None = None) -> str:
    """Changes when any input of a master changes: code, world, settings, libraries, this file, the day, today."""
    root = Path(root)
    h = hashlib.sha256(f"{day}|{today or os.environ.get('TEST_TODAY') or date.today().isoformat()}".encode())
    found = []
    for folder, dirs, files in os.walk(root):
        rel = Path(folder).relative_to(root)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (rel == Path(".") and d in SKIP_TOP))
        found += [Path(folder) / f for f in files if f.endswith((".py", ".yaml", ".yml", ".toml"))]
    found += [root / "requirements.txt", root / "tests" / "world_copy.py", root / "tests" / "unit" / "conftest.py"]
    for p in sorted(set(found)):
        if p.is_file():
            h.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:12]


# ---------------------------------------------------------------- the lock

def _alive(pid: int) -> bool:
    if pid == os.getpid():
        return True
    if os.name == "nt":
        import ctypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = ctypes.c_void_p
        handle = k32.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5                 # access denied: it exists
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(ctypes.c_void_p(handle), ctypes.byref(code))
        k32.CloseHandle(ctypes.c_void_p(handle))
        return bool(ok) and code.value == 259                   # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _holder(lock: Path) -> tuple[int | None, float] | None:
    """(pid, start time) of a lock; None when there is none. A lock being written right now has no pid yet."""
    try:
        text = lock.read_text(encoding="utf-8").split()
        started = lock.stat().st_mtime
    except (FileNotFoundError, PermissionError):
        return None
    try:
        return int(text[0]), float(text[1])
    except (IndexError, ValueError):
        return None, started


def _stale(held: tuple[int | None, float], stale_s: float) -> bool:
    pid, started = held
    age = time.time() - started
    if pid is None:
        return age > 5                  # created but never written: its builder died at once
    return not _alive(pid)              # a live builder is never taken over, however long it takes


@contextmanager
def locked(cache: Path, name: str, stale_s: float = STALE_S, wait_s: float = WAIT_S):
    """Only one builder per name at a time, across test processes."""
    lock = Path(cache) / f"{name}.lock"
    me = f"{os.getpid()} {time.time():.3f}"
    end = time.monotonic() + wait_s
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            held = _holder(lock)
            if held is not None and _stale(held, stale_s) and _holder(lock) == held:
                gone = lock.with_name(f"{lock.name}.{os.getpid()}.stale")
                with suppress(OSError):     # only one waiter wins the move: its builder is gone, take over
                    os.replace(lock, gone)
                    gone.unlink()
                continue
            if time.monotonic() > end:
                raise TimeoutError(f"{lock} is held by {held}")
            time.sleep(0.2)
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(me)
        break
    try:
        yield
    finally:
        for _ in range(40):               # another process may be reading it this very moment (Windows)
            try:
                if lock.read_text(encoding="utf-8") == me:
                    lock.unlink()
                break
            except FileNotFoundError:
                break
            except PermissionError:
                time.sleep(0.05)


# ---------------------------------------------------------------- master and copy

def _settle(folder: Path) -> None:
    """Every database written out completely: checkpointed, closed, no -wal / -shm beside it. Files the builder left
    open are closed first (found 4 Dec 2026: Max's Excel reader keeps a read-only workbook open until garbage
    collection, and Windows can't rename a folder with an open file in it)."""
    gc.collect()
    for db in folder.rglob("*.db"):
        conn = sqlite3.connect(db)
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            conn.close()
    left = [p.name for p in folder.rglob("*") if p.name.endswith(("-wal", "-shm"))]
    if left:
        raise RuntimeError(f"a database is still open in {folder}: {left}")


def _rename(src: Path, dst: Path, tries: int = 40) -> None:
    for attempt in range(tries):
        try:
            src.rename(dst)
            return
        except PermissionError:          # Windows or the virus scanner still holds a file in it
            if attempt == tries - 1:
                raise
            time.sleep(0.25)


def master(name: str, build, *, cache: Path = CACHE, key: str | None = None, stale_s: float = STALE_S) -> Path:
    """The ready master `name` for this fingerprint (`key`); built once by build(folder) if there is none."""
    cache = Path(cache)
    key = key or os.environ.get("TEST_FINGERPRINT") or fingerprint()   # one key per run (set in pytest_configure)
    final = cache / f"{name}-{key}"
    if final.is_dir():
        return final
    cache.mkdir(parents=True, exist_ok=True)
    with locked(cache, name, stale_s):
        if final.is_dir():               # another test process built it while we waited
            return final
        tmp = cache / f"{name}-{key}.tmp"
        shutil.rmtree(tmp, ignore_errors=True)   # half built (a crash): never used, built again
        tmp.mkdir()
        build(tmp)
        _settle(tmp)
        (tmp / MASTER_JSON).write_text(json.dumps({"built_in": str(tmp), "key": key}), encoding="utf-8")
        _rename(tmp, final)
        for old in cache.glob(f"{name}-*"):
            # never one of today's: another test process of this run may still be copying it
            if old != final and old.is_dir() and date.fromtimestamp(old.stat().st_mtime) < date.today():
                shutil.rmtree(old, ignore_errors=True)
    return final


def _move_paths(db: Path, old: str, new: str) -> None:
    """Stored file paths (any `path` column) that pointed into the master now point into the copy."""
    conn = sqlite3.connect(db)
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        for t in tables:
            if "path" in [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')]:
                conn.execute(f'UPDATE "{t}" SET path = ? || substr(path, ?) WHERE substr(path, 1, ?) = ?',
                             (new, len(old) + 1, len(old), old))
        conn.commit()
    finally:
        conn.close()


def copy(master_dir: Path, dest: Path) -> Path:
    """A copy of a master in `dest` (may exist): copy2 keeps file times, so Max sees nothing new to read."""
    master_dir, dest = Path(master_dir), Path(dest)
    built_in = json.loads((master_dir / MASTER_JSON).read_text(encoding="utf-8"))["built_in"]
    shutil.copytree(master_dir, dest, copy_function=shutil.copy2, dirs_exist_ok=True)
    for db in dest.rglob("*.db"):
        _move_paths(db, built_in, str(dest))
    return dest


# ---------------------------------------------------------------- the real masters

def quick_readers(mp) -> None:
    """Word and PDF read with python-docx / pypdf (fast); the real Docling runs are tested in tests/e2e."""
    from docx import Document
    from pypdf import PdfReader

    from max.knowledge import extract

    mp.setattr(extract, "read_docx", lambda p: [
        {"title": "text", "where": {"section": ""}, "text": "\n".join(x.text for x in Document(p).paragraphs)}])

    async def pdf(p, name, see):
        pages = [pg.extract_text() or "" for pg in PdfReader(p).pages]
        return [{"title": f"page {n}", "where": {"page": n}, "text": t} for n, t in enumerate(pages, 1) if t.strip()], "ok", "", 0
    mp.setattr(extract, "read_pdf", pdf)


@contextmanager
def _pinned(folder: Path):
    """The settings every master is built with: the pinned day, the shared world files, a fresh clock and limits."""
    import pytest

    with pytest.MonkeyPatch.context() as mp, tempfile.TemporaryDirectory() as own:
        mp.setenv("TEAMS_SIM_TODAY", DAY)
        mp.setenv("WORLD_CACHE_DIR", str(WORLD_CACHE))
        mp.setenv("LIMITS_FILE", str(Path(own) / "limits.toml"))
        mp.setenv("SIM_CLOCK_FILE", str(Path(own) / "sim_clock.json"))
        quick_readers(mp)
        yield mp


def world_files() -> Path:
    """The pinned day's world files, made once in the shared, persistent world cache (both databases store their
    absolute paths, so they never live in a per-run temp folder). Under a lock: test processes never write them at
    the same time."""
    from teams_sim.cloud import world
    from world import model
    from world.dates import Clock

    WORLD_CACHE.mkdir(parents=True, exist_ok=True)
    with locked(CACHE, "world_cache"), _pinned(WORLD_CACHE):
        world.made_files(model.load(), Clock(date.fromisoformat(DAY)))
    return WORLD_CACHE


def build_a(folder: Path) -> None:
    """The simulator + Max's first full read, exactly as the tests built it before (Knowledge.update)."""
    import asyncio

    import httpx

    from limits import LimitsStore
    from max.config import load_teams_settings
    from max.knowledge.service import Knowledge
    from teams_sim.server import create_app

    world_files()
    with _pinned(folder):
        sim = create_app(db_path=folder / "sim.db", bot_url=None)
        k = Knowledge(load_teams_settings(_env_file=None, teams_mode="sim"), folder / "max", LimitsStore(),
                      transport=httpx.ASGITransport(app=sim))
        k.graph.base = "http://sim/graph/v1.0"
        loop = asyncio.new_event_loop()
        try:
            state = loop.run_until_complete(k.update())
        finally:
            loop.close()
            k.conn.close()
            sim.state.conn.close()
    if state["state"] != "ready" or state["error"]:
        raise RuntimeError(f"master A: Max's read failed: {state['error']}")
    (folder / "state.json").write_text(json.dumps(state), encoding="utf-8")


B_NOW = "2026-11-27T09:30:00+00:00"   # test_knowledge's NOW: the pinned day, afternoon in Tokyo


def build_b(folder: Path) -> None:
    """test_knowledge's world: read.read_all(window 30 days, its own NOW) + index.refresh(gap_min=45)."""
    import asyncio
    from datetime import datetime
    from zoneinfo import ZoneInfo

    import httpx

    from max.graph.client import Graph
    from max.knowledge import index, read
    from max.store import connect
    from teams_sim.server import create_app

    world_files()
    with _pinned(folder):
        sim = create_app(db_path=folder / "sim.db", bot_url=None)
        graph = Graph("http://sim/graph/v1.0", transport=httpx.ASGITransport(app=sim))
        conn = connect(folder / "max.db")

        async def go():
            report = await read.read_all(graph, conn, folder / "files", window_days=30,
                                         now=datetime.fromisoformat(B_NOW))
            return report, await index.refresh(conn, tz=ZoneInfo("Asia/Tokyo"), gap_min=45)
        try:
            report, built = asyncio.run(go())
        finally:
            conn.close()
            sim.state.conn.close()
    (folder / "report.json").write_text(json.dumps({"report": report, "built": built}), encoding="utf-8")


def master_a() -> Path:
    return master("A", build_a)


def master_b() -> Path:
    return master("B", build_b)


def open_a(folder: Path) -> dict:
    """A copy of master A in `folder`, opened like the tests used to build it: {"sim", "k", "loop"}."""
    import asyncio

    import httpx

    from limits import LimitsStore
    from max.config import load_teams_settings
    from max.knowledge.service import Knowledge
    from teams_sim.server import create_app

    copy(master_a(), folder)
    sim = create_app(db_path=folder / "sim.db", bot_url=None)
    k = Knowledge(load_teams_settings(_env_file=None, teams_mode="sim"), folder / "max", LimitsStore(),
                  transport=httpx.ASGITransport(app=sim))
    k.graph.base = "http://sim/graph/v1.0"
    k.state.update(json.loads((folder / "state.json").read_text(encoding="utf-8")))  # as after its update()
    return {"sim": sim, "k": k, "loop": asyncio.new_event_loop()}


def copy_sim(db_path: Path) -> Path:
    """Master A's simulator database (the start set: reading through Graph changes nothing in it) at `db_path`."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_a() / "sim.db", db_path)
    return db_path


def open_b(folder: Path) -> dict:
    """A copy of master B in `folder`: {"sim", "graph", "conn", "report", "built", "tmp"} (test_knowledge's world)."""
    import httpx

    from max.graph.client import Graph
    from max.store import connect
    from teams_sim.server import create_app

    copy(master_b(), folder)
    sim = create_app(db_path=folder / "sim.db", bot_url=None)
    graph = Graph("http://sim/graph/v1.0", transport=httpx.ASGITransport(app=sim))
    saved = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    return {"sim": sim, "graph": graph, "conn": connect(folder / "max.db"), "report": saved["report"],
            "built": saved["built"], "tmp": folder}
