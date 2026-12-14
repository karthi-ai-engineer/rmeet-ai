"""
AI usage meter. Every AI call in the project goes through here, whichever provider is used.

  meter = Meter()                 one usage folder for the whole project (budgets are per account, not per program)
  meter.check(model, source)      before a call: raises Blocked if paused or over a daily limit
  meter.record(model, kind, ...)  after a call: one JSON line in usage-YYYY-MM-DD-p<pid>.jsonl
  meter.read_events(day)          the logged calls (all days, or one 'YYYY-MM-DD')

Each process writes its own file, because appends from several processes to one file lose lines
on Windows. Readers merge all files of a day.
Limits come from the one limits file (limits.toml + data/limits.toml, see limits.py): ai.daily_budget_usd and
ai.daily_requests (0 = no limit). Pause switch: the file `paused` in the usage folder.
Quality tests (source "test", e.g. the answer test) have their OWN budget, ai.test_budget_usd_per_week over the last
7 days (07-rag.md Decision 4): they never use up the team's daily budget, and the daily limits don't count them.
AI calls made in Teams calls (source "calls": hearing, "was Max called?") have their own daily budget too,
calls.daily_budget_usd (0 = no cap), so a long meeting never stops chat Max. Audio billed by time (usage audio_s) is
priced with calls.transcribe_usd_per_min.
Today's totals are kept up to date by reading only the new lines of each usage file (an offset per file), so a
check stays cheap and other programs' calls still count.
Folder: AI_USAGE_DIR if set, else <repo>/data/ai_usage (the old data/gemini_cost folder is moved there once).
This module must not import max/ or teams_sim/: both use it.
"""

from __future__ import annotations

import json
import logging
import math
import os
import shutil
import threading
import time
from pathlib import Path

from limits import LimitsStore, default_user_file

from . import prices

REPO = Path(__file__).resolve().parent.parent
DEFAULT_DIR = REPO / "data" / "ai_usage"
OLD_DIR = REPO / "data" / "gemini_cost"          # Step 0 name, moved once


TEST_SOURCE = "test"      # AI calls made by quality tests: counted against the weekly test budget only
CALLS_SOURCE = "calls"    # AI calls made in Teams calls: counted against calls.daily_budget_usd only


class Blocked(Exception):
    """The meter refused an AI call (paused, or a daily limit reached)."""


def day_of(ts: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def _move_old_folder(old: Path, new: Path, user_limits: Path) -> None:
    """One-time move of Step 0's data/gemini_cost (usage logs + daily cap) to the new names."""
    if new.exists() or not old.exists():
        return
    try:
        old.rename(new)
    except OSError:
        # Windows: a file inside may be in use. Move what we can, one file at a time, and say so.
        new.mkdir(parents=True, exist_ok=True)
        stuck = []
        for f in old.iterdir():
            try:
                shutil.move(str(f), str(new / f.name))
            except OSError:
                stuck.append(f.name)
        if stuck:
            logging.getLogger("ai_usage").warning("could not move %s from %s; move them by hand", ", ".join(stuck), old)
    legacy = new / "limits.json"
    if legacy.exists() and not user_limits.exists():
        try:
            saved = json.loads(legacy.read_text(encoding="utf-8"))
            ai = {}
            if "daily_usd" in saved:
                ai["daily_budget_usd"] = float(saved["daily_usd"])
            if "daily_requests" in saved:
                ai["daily_requests"] = int(saved["daily_requests"])
            if ai:
                LimitsStore(user_file=user_limits).update({"ai": ai})
        except (OSError, ValueError, TypeError):
            pass


class Meter:
    def __init__(self, data_dir: Path | str | None = None, limits: LimitsStore | None = None):
        env_dir = os.environ.get("AI_USAGE_DIR")
        self.dir = Path(data_dir or env_dir or DEFAULT_DIR)
        # the ONE limits file (data/limits.toml or LIMITS_FILE), whatever the usage folder is
        self.limits_store = limits or LimitsStore()
        if not (data_dir or env_dir):
            _move_old_folder(OLD_DIR, DEFAULT_DIR, default_user_file())
        self._lock = threading.Lock()
        self._day = ""                                   # today's running totals (see _refresh)
        self._offsets: dict[str, int] = {}               # usage file -> bytes already counted
        self._sums: dict[str, list] = {}                 # chat | test | calls -> [requests, cost]

    # ---------------------------------------------------------------- settings
    def limits(self) -> dict:
        """The two daily limits the meter enforces (from the limits file)."""
        ai = self.limits_store.get().ai
        return {"daily_usd": float(ai.daily_budget_usd), "daily_requests": float(ai.daily_requests)}

    def set_limits(self, **values: float) -> dict:
        """Change the daily limits (dashboard). Raises ValueError for bad values."""
        names = {"daily_usd": "daily_budget_usd", "daily_requests": "daily_requests"}
        ai = {}
        for k, v in values.items():
            if k in names:
                v = float(v)
                if not math.isfinite(v):
                    raise ValueError(f"{k} must be a finite number")
                ai[names[k]] = int(v) if k == "daily_requests" else v
        if ai:
            self.limits_store.update({"ai": ai})
        return self.limits()

    def paused(self) -> bool:
        return (self.dir / "paused").exists()

    def set_paused(self, on: bool) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        flag = self.dir / "paused"
        if on:
            flag.write_text("paused from the dashboard", encoding="utf-8")
        else:
            flag.unlink(missing_ok=True)

    # ---------------------------------------------------------------- log
    def read_events(self, day: str | None = None) -> list[dict]:
        files = sorted(self.dir.glob(f"usage-{day}*.jsonl" if day else "usage-*.jsonl"))
        out: list[dict] = []
        for f in files:
            try:
                lines = f.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            for line in lines:
                if line.strip():
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass  # a half-written line (crash mid-write): skip it
        out.sort(key=lambda e: e.get("ts", 0))
        return out

    def today_totals(self) -> dict:
        """Today's calls for chat Max's daily limits (quality tests and calls left out: they have their own budget)."""
        return self._today("chat")

    def calls_today(self) -> dict:
        """Today's AI calls made in Teams calls (their own daily budget)."""
        return self._today("calls")

    def _today(self, bucket: str) -> dict:
        with self._lock:
            self._refresh()
            requests, cost = self._sums.get(bucket, [0, 0])
            return {"requests": requests, "cost": cost}

    def _refresh(self) -> None:
        """Count the lines added to today's usage files since the last look (complete lines only; a half-written
        line is counted once it is finished). A file that shrank or went away: count the day again."""
        day = day_of()
        files = {str(f): f for f in self.dir.glob(f"usage-{day}*.jsonl")}
        if day != self._day or any(k not in files for k in self._offsets):
            self._day, self._offsets, self._sums = day, {}, {}
        for key, f in sorted(files.items()):
            done = self._offsets.get(key, 0)
            try:
                size = f.stat().st_size
                if size < done:
                    self._day = ""
                    return self._refresh()
                if size == done:
                    continue
                with open(f, "rb") as fh:
                    fh.seek(done)
                    chunk = fh.read(size - done)
            except OSError:
                continue
            end = chunk.rfind(b"\n")
            if end < 0:
                continue
            for line in chunk[:end + 1].splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue                             # a broken line (crash mid-write): skip it
                source = e.get("source") if isinstance(e, dict) else None
                bucket = "test" if source == TEST_SOURCE else "calls" if source == CALLS_SOURCE else "chat"
                sums = self._sums.setdefault(bucket, [0, 0])
                sums[0] += 1
                sums[1] += e.get("cost") or 0
            self._offsets[key] = done + end + 1

    def test_cost_this_week(self, now: float | None = None) -> float:
        """What quality tests spent in the last 7 days."""
        now = now or time.time()
        total = 0.0
        for d in range(7):
            for e in self.read_events(day_of(now - d * 86400)):
                if e.get("source") == TEST_SOURCE and e.get("ts", 0) >= now - 7 * 86400:
                    total += e.get("cost") or 0
        return total

    def record(self, model: str, kind: str, source: str, status: int, ms: int,
               usage: dict | None = None, note: str = "") -> dict:
        """Log one call. usage keys: in, out, think, cached, audio_in (token counts); audio_s (seconds of audio, for
        services that bill hearing by time)."""
        u = usage or {}
        e = {"ts": round(time.time(), 3), "model": model, "kind": kind, "source": source,
             "status": status, "ms": ms,
             "in": int(u.get("in") or 0), "out": int(u.get("out") or 0), "think": int(u.get("think") or 0),
             "cached": int(u.get("cached") or 0), "audio_in": int(u.get("audio_in") or 0)}
        if note:
            e["note"] = note[:200]
        table = prices.table(self.limits_store)          # the [prices] settings in use right now
        if prices.price_for(model, table) is None and any(e[k] for k in ("in", "out", "think", "cached", "audio_in")):
            e["price_estimated"] = True  # unknown model: counted at the highest known price, so the budget still works
        e["cost"] = prices.cost_usd(e, worst_case=True, prices=table)
        audio_s = float(u.get("audio_s") or 0)
        if audio_s > 0:
            e["audio_s"] = round(audio_s, 2)
            if status == 200:
                e["cost"] += audio_s / 60 * float(self.limits_store.get().calls.transcribe_usd_per_min)
        line = json.dumps(e) + "\n"
        with self._lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            with open(self.dir / f"usage-{day_of(e['ts'])}-p{os.getpid()}.jsonl", "a", encoding="utf-8") as f:
                f.write(line)
        return e

    # ---------------------------------------------------------------- guard
    def check(self, model: str, source: str) -> None:
        if self.paused():
            raise Blocked("AI calls are paused on the usage dashboard")
        if source == TEST_SOURCE:
            week = float(self.limits_store.get().ai.test_budget_usd_per_week)
            spent = self.test_cost_this_week()
            if week and spent >= week:
                raise Blocked(f"weekly test budget reached (${spent:.4f} of ${week:.2f})")
            return
        if source == CALLS_SOURCE:
            cap = float(self.limits_store.get().calls.daily_budget_usd)
            spent = self.calls_today()["cost"]
            if cap and spent >= cap:
                raise Blocked(f"daily budget for calls reached (${spent:.4f} of ${cap:.2f})")
            return
        lim, t = self.limits(), self.today_totals()
        if lim["daily_requests"] and t["requests"] >= lim["daily_requests"]:
            raise Blocked(f"daily request limit reached ({t['requests']}/{lim['daily_requests']:.0f})")
        if lim["daily_usd"] and t["cost"] >= lim["daily_usd"]:
            raise Blocked(f"daily budget reached (${t['cost']:.4f} of ${lim['daily_usd']:.2f})")
