"""
Where tests may write (test speed plan, 4 Dec 2026). Tests never touch the real data/ folder (Max's database, logs,
the simulator's clock, the limits file, the AI usage meter): only these two folders, both outside git.

  data/test-cache/    kept between runs: the world's files, the masters (world_copy.py), remembered OCR
  data/test-tmp/unit  per run: TEMP/TMP of the unit tests (pytest's own temp folders too)
  data/test-tmp/e2e   per run: the same for the browser tests (separate, so a unit run never wipes a running e2e run)

One folder, data/test-tmp/, can be excluded from the virus scanner (Karthi's or IT's choice).

  use_test_folders("unit")   from pytest_configure: before any fixture runs, so module-scoped worlds use them too
  remembered(ocr, folder)    OCR results remembered by the picture's content (the real engine reads a new picture once)
"""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CACHE = DATA / "test-cache"
TMP = DATA / "test-tmp"


def tmp_for(kind: str) -> Path:
    """The per-run temp folder of one kind of test run ("unit" or "e2e")."""
    return TMP / kind


def use_test_folders(kind: str) -> dict[str, str]:
    """Point this test process (and every child it starts) at the test folders. Unit tests also get their own
    world cache, clock file, limits file, AI usage folder and Max data folder (one set per xdist worker, emptied at
    start). Returns what was set."""
    tmp = tmp_for(kind)
    tmp.mkdir(parents=True, exist_ok=True)
    env = {"TEMP": str(tmp), "TMP": str(tmp)}
    if kind == "unit":
        own = tmp / "settings" / os.environ.get("PYTEST_XDIST_WORKER", "main")
        shutil.rmtree(own, ignore_errors=True)   # this worker's own: never a clock or limits left by an earlier run
        own.mkdir(parents=True, exist_ok=True)
        env |= {"WORLD_CACHE_DIR": str(CACHE / "world_cache"), "SIM_CLOCK_FILE": str(own / "sim_clock.json"),
                "LIMITS_FILE": str(own / "limits.toml"), "AI_USAGE_DIR": str(own / "ai_usage"),
                "MAX_DATA_DIR": str(own / "max_data")}
    os.environ.update(env)
    os.environ.setdefault("TEST_TODAY", date.today().isoformat())  # one date for the whole run (workers inherit it)
    tempfile.tempdir = None                                         # tempfile asks TEMP again
    return env


def remembered(ocr, folder: Path):
    """OCR that remembers: the same picture (by content) gives the saved text without loading the engine; a new or
    changed picture is read once by `ocr`. Safe with several test processes (each result is written whole)."""
    def read(data: bytes) -> str:
        saved = Path(folder) / f"{hashlib.sha256(data).hexdigest()}.txt"
        try:
            return saved.read_text(encoding="utf-8")
        except FileNotFoundError:
            pass
        text = ocr(data)
        saved.parent.mkdir(parents=True, exist_ok=True)
        part = saved.with_suffix(f".{os.getpid()}.partial")
        part.write_text(text, encoding="utf-8")
        try:
            os.replace(part, saved)
        except PermissionError:          # another test process is saving the same picture right now
            part.unlink(missing_ok=True)
        return text

    read.remembered = True
    return read
