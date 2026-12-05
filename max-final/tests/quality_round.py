"""
The full R1 quality round with the real AI (Step 11; docs/plans/step-11-contract.md section 5).

  python run.py quality                       every set, in order, one report
  python run.py quality answers F230 F231     one set (or several), only these items; always on a fresh copy
  python run.py quality behaviour B05         behaviour = mail, meeting, plan + the 25 new scenarios (B01-B25)

How a round runs:
  1. one at a time: data/quality/round.lock (pid + start); a live holder -> "a round is running", exit 2
  2. its own folder data/quality/run-<YYYYMMDD-HHMM>/: the simulated Teams + Max on free ports, with their own
     database, data folder, world files, clock file and a copy of data/limits.toml (live/), the real AI from .env,
     every AI call of this Max logged as "test" (MAX_AI_SOURCE=test), the live usage meter (the dashboard counts it)
  3. Max reads the world (waits for /knowledge/status = ready; refuses to go on while a file part is still "will try
     again"), both stop, live/ is saved as read/ (the snapshot)
  4. the sets, in this order, each from a fresh copy of read/ (both programs restarted): search -> answers (the
     decision log seeded first) -> mail -> meeting -> plan -> behaviour (each scenario that changes something from a
     fresh copy too) -> followups -> memory (3 runs, the worst counts) -> brief -> judge
  5. budget: what test calls cost since the round started; over [quality] round_budget_usd -> the round stops
     ("stopped_budget", not passed)
  6. report data/quality/<YYYY-MM-DD-HHMM>.json: written as "incomplete" at the start, rewritten at the end; only
     "complete" counts. A killed round stays "incomplete"; the next one starts clean (a stale lock is taken over).

A round never reports PASS for something it did not measure (code review, 5 Dec 2026): only a FULL round (every set,
no ids), on a FRESH read (not --reuse), complete, on one date (not across midnight: relative dates shift), with every
set present and every speed gate measured can be "passed". `run.py quality answers F230` is a partial check
("partial": true, "Partial check (not a round): N of M gates ok"), never counted. While Karthi hasn't marked the
judge's answers, a passed round still carries "signed_off": false, "pending": ["judge marks"].

The programs' output goes to log files in the round's folder (logs/), never to an unread pipe. The round runs at low
priority on a few CPUs (run.py limits this process; the programs inherit it). Exit code 0 only when passed (a full
round), or for a partial check / --reuse check when every gate of what it ran is ok; 2 = bad arguments or a round is
running (nothing started).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

import httpx

from tests.quality_env import ROOT, Env, RoundBudget, env, failure, gate, marks, result

QUALITY_DIR = ROOT / "data" / "quality"
ORDER = ["search", "answers", "mail", "meeting", "plan", "behaviour", "followups", "memory", "brief", "judge"]
GROUPS = {"behaviour": ["mail", "meeting", "plan", "behaviour"], "followup": ["followups"], "answer": ["answers"],
          "all": ORDER}
# which ids belong to which set (a set none of the asked ids belong to is not run: no restart wasted)
ID_FORMS = {"search": r"F\d+", "answers": r"F\d+", "mail": r"s\d\d", "meeting": r"s\d\d", "plan": r"s\d\d",
            "behaviour": r"B\d\d", "followups": r"Q\d\d", "memory": r"runs=\d|no-lessons", "brief": r"k\d+|long\d",
            "judge": r"(?!)"}
USAGE = """python run.py quality [--reuse] [set ...] [ids ...]   (real AI: costs from the weekly test budget)
  sets: search answers mail meeting plan behaviour followups memory brief judge  (behaviour = mail, meeting, plan + B01-B25)
  ids:  F230 (questions), s01 (mail/meeting/plan), B10 (scenarios), Q05 (follow-ups), runs=1 (memory)
  --reuse  start from today's last saved read world (no new read; a quick check while fixing; never counts)"""
READ_S = 45 * 60           # the first read of the world (vision, meaning search) on a slow PC
RESTART_S = 15 * 60         # a restart from the snapshot: Max catches up
OWN = ("TEAMS_SIM_DB", "MAX_DATA_DIR", "WORLD_CACHE_DIR", "SIM_CLOCK_FILE", "LIMITS_FILE")


class RoundRunning(Exception):
    """Another round holds the lock (its process is alive)."""


class Refused(Exception):
    """The round can't start its sets (Max didn't finish reading, a file is still "will try again")."""


# ================================================================ arguments

def parse_args(args: list[str]) -> tuple[list[str], list[str] | None]:
    """[set ...] [ids ...] -> (sets in round order, ids or None). No set named = every set. (--reuse is taken out
    before: see reuse_folder.)"""
    chosen, ids = [], []
    for a in args:
        low = a.lower()
        if low == "--reuse":
            continue
        if low in GROUPS:                 # "behaviour" = mail, meeting, plan + the 25 new scenarios
            chosen += GROUPS[low]
        elif low in ORDER:
            chosen.append(low)
        else:
            ids.append(a)
    return [s for s in ORDER if s in set(chosen or ORDER)], ids or None


def bad_args(args: list[str]) -> list[str]:
    """The arguments that are neither a set nor an id of one of the asked sets ("behavior", "f230", "B05" with only
    `answers` asked): such a command would pay for a read and then measure nothing."""
    sets, ids = parse_args(args)
    return [i for i in ids or [] if not any(re.fullmatch(ID_FORMS[s], i) for s in sets)]


# ================================================================ one round at a time

def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = ctypes.c_void_p
        h = k32.OpenProcess(0x1000, False, pid)                  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 5                   # access denied: it exists
        try:
            code = ctypes.c_ulong()
            ok = k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
            return bool(ok) and code.value == 259                 # STILL_ACTIVE
        finally:
            k32.CloseHandle(ctypes.c_void_p(h))
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def take_lock(path: Path, pid: int | None = None) -> dict:
    """The round's lock: {"pid", "started"}. A live holder -> RoundRunning; a dead one's lock is taken over."""
    path.parent.mkdir(parents=True, exist_ok=True)
    me = {"pid": pid or os.getpid(), "started": datetime.now().astimezone().isoformat(timespec="seconds")}
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                holder = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                holder = {}
            if pid_alive(int(holder.get("pid") or 0)) and int(holder.get("pid") or 0) != me["pid"]:
                raise RoundRunning(f"a round is running (pid {holder.get('pid')}, since {holder.get('started')})")
            path.unlink(missing_ok=True)                          # stale: its round was killed
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(me, f)
        return me
    raise RoundRunning("could not take the round lock")


def release_lock(path: Path, pid: int | None = None) -> None:
    try:
        holder = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if int(holder.get("pid") or 0) == (pid or os.getpid()):
        path.unlink(missing_ok=True)


# ================================================================ the round's own folder

@dataclass
class Dirs:
    folder: Path            # data/quality/run-<stamp>/
    live: Path              # what the two programs use now
    read: Path              # the snapshot after the read
    logs: Path

    def own_paths(self) -> dict[str, Path]:
        return {"TEAMS_SIM_DB": self.live / "teams_sim.db", "MAX_DATA_DIR": self.live / "max_data",
                "WORLD_CACHE_DIR": self.live / "world_cache", "SIM_CLOCK_FILE": self.live / "sim_clock.json",
                "LIMITS_FILE": self.live / "limits.toml"}


def make_dirs(base: Path, started: datetime) -> Dirs:
    stamp = f"run-{started:%Y%m%d-%H%M}"
    folder, n = base / stamp, 1
    while folder.exists():
        n += 1
        folder = base / f"{stamp}-{n}"
    d = Dirs(folder, folder / "live", folder / "read", folder / "logs")
    for p in (d.live, d.logs):
        p.mkdir(parents=True, exist_ok=True)
    return d


def reuse_folder(base: Path, today: date) -> Dirs | None:
    """`run.py quality --reuse ...` (Step 11 fix phase): the newest round folder of TODAY whose read world was saved
    (read/), used again in place: no new read (~3 min, ~$0.05-0.10 of vision and meaning search saved per check).
    Same day only: the simulated world slides with the real date. Its programs start from that snapshot, so a code
    change in how Max ANSWERS is used; a change in how Max READS needs a fresh round. Such a round never counts."""
    stamp = f"run-{today:%Y%m%d}-"
    found = sorted((p for p in base.glob(f"{stamp}*") if (p / "read").is_dir()), key=lambda p: p.stat().st_mtime)
    if not found:
        return None
    f = found[-1]
    d = Dirs(f, f / "live", f / "read", f / "logs")
    d.logs.mkdir(parents=True, exist_ok=True)
    return d


def copy_limits(d: Dirs, user_file: Path) -> Path:
    """LIMITS_FILE = a copy of data/limits.toml (Karthi's own edits, e.g. the test budget), or an empty file. Also into
    an existing read/ (--reuse): fresh() copies read/ over live/ before every set, so today's edits must be there."""
    target = d.own_paths()["LIMITS_FILE"]
    text = user_file.read_text(encoding="utf-8") if user_file.exists() else ""
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    if d.read.is_dir():
        (d.read / target.name).write_text(text, encoding="utf-8")
    return target


def dotenv_has(text: str, name: str) -> bool:
    return re.search(rf"^\s*{name}\s*=\s*\S", text, re.M) is not None


def child_env(d: Dirs, sim_port: int, bot_port: int, base: dict, dotenv: str = "") -> dict:
    """The environment of the round's simulator + Max: own ports and files, real AI from .env, every AI call a
    test call, the live usage meter (AI_USAGE_DIR unset)."""
    from teams_sim.cloud.bot_connector import guid

    env_ = {k: v for k, v in base.items() if k not in ("AI_USAGE_DIR", "TEAMS_SIM_TODAY", "MAX_URL", "TEAMS_SIM_URL")}
    env_.update({k: str(v) for k, v in d.own_paths().items()})
    env_.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "TEAMS_MODE": "sim",
                 "TEAMS_SIM_PORT": str(sim_port), "BOT_PORT": str(bot_port),
                 "MAX_BOT_URL": f"http://127.0.0.1:{bot_port}/api/messages",
                 "GRAPH_URL": f"http://127.0.0.1:{sim_port}/graph/v1.0",
                 "NOTIFY_URL": f"http://127.0.0.1:{bot_port}/graph/notify", "MAX_AI_SOURCE": "test"})
    for name, value in (("MAX_HOME_TEAM", guid("team", "planning")), ("MAX_SETUP_ADMINS", guid("user", "karthi"))):
        if not dotenv_has(dotenv, name):                         # as `run.py start`: your own .env wins
            env_.setdefault(name, value)
    return env_


def _rmtree(path: Path) -> None:
    for i in range(20):                       # Windows: a file of a program that just ended may still be held
        try:
            shutil.rmtree(path)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.5 * (i + 1))
    shutil.rmtree(path)


def snapshot(d: Dirs) -> None:
    """live/ -> read/ (both programs stopped)."""
    if d.read.exists():
        _rmtree(d.read)
    shutil.copytree(d.live, d.read)


def restore(d: Dirs) -> None:
    """read/ -> live/ (both programs stopped): every set starts from the same read world."""
    if d.live.exists():
        _rmtree(d.live)
    shutil.copytree(d.read, d.live)


# ================================================================ the two programs

class Programs:
    """The round's simulated Teams + Max, started on fixed free ports for the whole round (Graph subscriptions in the
    snapshot point at them). Output to logs/<name>.log (appended across restarts)."""

    def __init__(self, d: Dirs, env_: dict, sim_port: int, bot_port: int):
        self.d, self.env, self.sim_port, self.bot_port = d, env_, sim_port, bot_port
        self.procs: list[subprocess.Popen] = []
        self.files: list = []
        self.sim_url, self.max_url = f"http://127.0.0.1:{sim_port}", f"http://127.0.0.1:{bot_port}"

    def start(self) -> None:
        for name, module in (("teams_sim", "teams_sim.server"), ("max", "max.app")):
            out = open(self.d.logs / f"{name}.log", "a", encoding="utf-8")
            out.write(f"\n===== start {datetime.now():%H:%M:%S} =====\n")
            out.flush()
            self.files.append(out)
            self.procs.append(subprocess.Popen([sys.executable, "-m", module], cwd=ROOT, env=self.env, stdout=out,
                                               stderr=subprocess.STDOUT))
        for url, proc, name in ((f"{self.sim_url}/api/state?as=prince", self.procs[0], "teams_sim"),
                                (f"{self.max_url}/health", self.procs[1], "max")):
            end = time.time() + 120
            while True:
                if proc.poll() is not None:
                    raise Refused(f"{name} exited at start: see {self.d.logs / (name + '.log')}")
                try:
                    if httpx.get(url, timeout=2).status_code < 500:
                        break
                except httpx.HTTPError:
                    pass
                if time.time() > end:
                    raise Refused(f"{name} did not start: see {self.d.logs / (name + '.log')}")
                time.sleep(0.3)

    def stop(self) -> None:
        for p in self.procs:
            if p.poll() is None:
                p.terminate()
        for p in self.procs:
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(10)
        for f in self.files:
            f.close()
        self.procs, self.files = [], []

    def status(self) -> dict:
        try:
            return httpx.get(f"{self.max_url}/knowledge/status", timeout=30).json()
        except (httpx.HTTPError, ValueError):
            return {}

    def wait_ready(self, seconds: float) -> dict:
        """Max has read everything (state ready, not busy) twice in a row, a few seconds apart."""
        end, calm = time.time() + seconds, 0
        while time.time() < end:
            s = self.status()
            calm = calm + 1 if s.get("state") == "ready" and not s.get("busy") else 0
            if calm >= 3:
                return s
            if s.get("state") == "error":
                raise Refused(f"Max could not read the world: {s.get('error')}")
            time.sleep(3)
        raise Refused(f"Max did not finish reading in {seconds / 60:.0f} min")

    def retries(self) -> list[str]:
        """File parts Max will read again later ("will try again": AI vision failed, models missing)."""
        from teams_sim.cloud.bot_connector import guid
        from world import model
        out = set()
        for p in model.load()["people"]:
            if not p.get("playable"):
                continue
            try:
                s = httpx.get(f"{self.max_url}/knowledge/status", params={"user": guid("user", p["id"])},
                              timeout=30).json()
            except (httpx.HTTPError, ValueError):
                continue
            out |= {f"{f['name']} ({f.get('note') or 'retry'})" for f in s.get("files") or []
                    if f.get("quality") == "retry"}
        return sorted(out)

    def fresh(self) -> None:
        """Stop both, back to the snapshot, start both, wait until Max has caught up (~10-30 s)."""
        self.stop()
        restore(self.d)
        self.start()
        self.wait_ready(RESTART_S)


# ================================================================ budget

def spent_since(events: list[dict], since: float) -> float:
    """What test calls cost since the round started (the live meter's events)."""
    return sum(e.get("cost") or 0 for e in events if e.get("source") == "test" and e.get("ts", 0) >= since)


def meter_events(since: float) -> list[dict]:
    """The LIVE meter's events since then (data/ai_usage, whatever AI_USAGE_DIR says: the round's programs always log
    there, so the round budget is always counted on what they really spent)."""
    from ai_usage import Meter
    from ai_usage.meter import DEFAULT_DIR
    m, out, day = Meter(DEFAULT_DIR), [], datetime.fromtimestamp(since).date()
    while day <= datetime.now().date():
        out += m.read_events(day.isoformat())
        day += timedelta(days=1)
    return out


def budget_check(since: float, limit: Callable[[], float] | None = None,
                 events: Callable[[float], list[dict]] = meter_events) -> Callable[[], None]:
    """e.budget(): raises RoundBudget once the round spent [quality] round_budget_usd (read each time: a setting)."""
    limit = limit or (lambda: float(marks().round_budget_usd))

    def check() -> None:
        cap = limit()
        spent = spent_since(events(since), since)
        if cap and spent >= cap:
            raise RoundBudget(f"the round spent ${spent:.2f} of its ${cap:.2f} budget")
    return check


# ================================================================ report

def report_path(base: Path, started: datetime) -> Path:
    path, n = base / f"{started:%Y-%m-%d-%H%M}.json", 1
    while path.exists():
        n += 1
        path = base / f"{started:%Y-%m-%d-%H%M}-{n}.json"
    return path


def git_commit() -> str:
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                             timeout=20).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True,
                               timeout=20).stdout.strip()
        return sha + ("-dirty" if dirty else "") if sha else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def models() -> tuple[str, str]:
    try:
        from max.config import load_settings
        s = load_settings()
        return getattr(s, "llm_model", "") or "", getattr(s, "llm_fallback_model", "") or ""
    except Exception:
        return "", ""


def new_report(started: datetime, *, commit: str = "", model: str = "", fallback: str = "",
               sets: list[str] | None = None, ids: list[str] | None = None, folder: str = "") -> dict:
    return {"state": "incomplete", "started": started.isoformat(timespec="seconds"), "finished": None,
            "commit": commit, "model": model, "fallback": fallback, "cost_usd": 0.0, "minutes": 0.0, "passed": False,
            "asked": {"sets": sets or ORDER, "ids": ids}, "folder": folder, "sets": {}, "speed": {}, "gates": {}}


def write_report(path: Path, rep: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rep, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    os.replace(tmp, path)


def p95(values: list[float]) -> float | None:
    if not values:
        return None
    v = sorted(values)
    return v[min(len(v) - 1, max(0, int(round(0.95 * len(v) + 0.5)) - 1))]


def speed(sets: dict) -> dict:
    """p50 / p95 of the answers' speed slice; p95 of the first signs of life. An ask with no sign at all (None) and a
    live feed that could not be watched are kept ("first_sign_missing", "first_sign_error"): the gate fails on them."""
    a = (sets.get("answers") or {}).get("speed") or {}
    signs = [x for r in sets.values() for x in r.get("first_sign") or []]
    measured = [x for x in signs if x is not None]
    errors = [r["first_sign_error"] for r in sets.values() if r.get("first_sign_error")]
    out = {"p50_s": a.get("p50_s"), "p95_s": a.get("p95_s"), "first_sign_p95_s": p95(measured),
           "first_sign_n": len(signs), "first_sign_missing": len(signs) - len(measured)}
    if errors:
        out["first_sign_error"] = "; ".join(errors)[:300]
    return out


SPEED_KEYS = ("p50_s", "p95_s", "first_sign_p95_s")


def needed_speed(sets_run, full: bool) -> set[str]:
    """The speed gates a report must have measured: all of them in a full round; in a partial check those of the sets
    it ran (answers -> p50 / p95, behaviour -> first sign)."""
    if full:
        return set(SPEED_KEYS)
    out = set()
    if "answers" in sets_run:
        out |= {"p50_s", "p95_s"}
    if "behaviour" in sets_run:
        out.add("first_sign_p95_s")
    return out


def speed_gates(sp: dict, need=SPEED_KEYS) -> dict:
    """One gate per speed figure. A needed figure that wasn't measured (None / missing) is a FAILED gate with its
    reason, never skipped; so is a first-sign figure with asks that got no sign or a live feed that couldn't connect."""
    q = marks()
    out = {}
    for key, mark in (("p50_s", q.answer_p50_s), ("p95_s", q.answer_p95_s), ("first_sign_p95_s", q.first_sign_s)):
        value = sp.get(key)
        if value is not None:
            out[key] = gate(value, mark, higher_is_better=False)
        elif key in need:
            out[key] = {**gate(0, mark), "value": None, "ok": False, "why": "not measured"}
        else:
            continue
        if key == "first_sign_p95_s":
            if sp.get("first_sign_error"):
                out[key].update(ok=False, why=f"the live events could not be watched: {sp['first_sign_error']}")
            elif sp.get("first_sign_missing"):
                out[key].update(ok=False, why=f"{sp['first_sign_missing']} of {sp.get('first_sign_n')} asks got no "
                                              "sign of life at all")
    return out


def is_full(rep: dict) -> bool:
    """Every set of the round asked, no ids: a full round (anything else is a partial check)."""
    asked = rep.get("asked") or {}
    return not asked.get("ids") and list(asked.get("sets") or ORDER) == ORDER


def gate_count(rep: dict) -> tuple[int, int]:
    """(gates ok, gates) over every set and the speed gates."""
    gates = [g for s in rep["sets"].values() for g in (s.get("gates") or {}).values()] + list(rep["gates"].values())
    return sum(bool(g.get("ok")) for g in gates), len(gates)


def finish(rep: dict, state: str, cost: float, finished: datetime) -> dict:
    """The final report. "checks_ok": every set that ran passed and every needed speed gate was measured and ok.
    "passed" only for a full, fresh round that completed on one date with every set present and checks_ok; a partial
    check ("partial": true), a --reuse check or a round across midnight ("day_changed") is never passed. A passed
    round whose judge marks are still missing is not signed off ("pending": ["judge marks"])."""
    started = datetime.fromisoformat(rep["started"])
    rep["state"] = state
    rep["finished"] = finished.isoformat(timespec="seconds")
    rep["cost_usd"] = round(cost, 4)
    rep["minutes"] = round((finished - started).total_seconds() / 60, 1)
    full = is_full(rep)
    rep["partial"] = not full
    if finished.astimezone(started.tzinfo).date() != started.date():
        rep["day_changed"] = True          # the simulated world's relative dates moved during the round
    rep["speed"] = speed(rep["sets"])
    rep["gates"] = speed_gates(rep["speed"], needed_speed(rep["sets"], full))
    rep["checks_ok"] = (state == "complete" and bool(rep["sets"])
                        and all(s.get("passed") for s in rep["sets"].values())
                        and all(g["ok"] for g in rep["gates"].values()))
    rep["missing_sets"] = [s for s in ORDER if s not in rep["sets"]] if full else []
    rep["passed"] = (rep["checks_ok"] and full and not rep["missing_sets"] and not rep.get("reused_read")
                     and not rep.get("day_changed"))
    rep["pending"] = ["judge marks"] if (rep["sets"].get("judge") or {}).get("pending") else []
    rep["signed_off"] = rep["passed"] and not rep["pending"]
    return rep


def counted(base: Path = QUALITY_DIR) -> list[dict]:
    """The reports that count: complete FULL rounds on a fresh read, on one date, oldest first (a killed or stopped
    round, a partial check, a --reuse check and a round across midnight never count)."""
    out = []
    for f in sorted(base.glob("*.json")):
        try:
            rep = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (isinstance(rep, dict) and rep.get("state") == "complete" and not rep.get("reused_read")
                and not rep.get("partial") and is_full(rep) and not rep.get("day_changed")):
            out.append({**rep, "file": str(f)})
    return out


# ================================================================ the sets

def runners() -> dict[str, Callable]:
    """Each set's run(e, only) (the behaviour set also takes fresh). A set whose module or function is missing is
    reported as an error, never skipped silently."""
    import importlib

    where = {"search": ("tests.search_quality", "run"), "answers": ("tests.answer_quality", "run"),
             "mail": ("tests.mail_quality", "run"), "meeting": ("tests.meeting_quality", "run"),
             "plan": ("tests.plan_quality", "run"), "behaviour": ("tests.behaviour_quality", "run"),
             "followups": ("tests.followup_quality", "run"), "memory": ("tests.memory_quality", "run"),
             "brief": ("tests.brief_quality", "run"), "judge": ("tests.answer_quality", "judge_check")}
    out = {}
    for name, (module, fn) in where.items():
        def call(e, only, fresh=None, _m=module, _f=fn, _n=name):
            f = getattr(importlib.import_module(_m), _f, None)
            if f is None:
                raise RuntimeError(f"{_m}.{_f} is missing")
            if _n == "judge":
                return f(e)
            if _n == "behaviour":
                return f(e, only, fresh=fresh)
            return f(e, only)
        out[name] = call
    return out


def run_sets(order: list[str], run_fns: dict[str, Callable], e: Env, rep: dict, *, only: list[str] | None = None,
             fresh: Callable[[], None] = lambda: None, before_set: Callable[[str], None] = lambda name: None,
             save: Callable[[dict], None] = lambda rep: None,
             spent: Callable[[float], float] | None = None) -> str:
    """Every set in order, each from a fresh copy; -> the round's state: complete | stopped_budget. An exception in a
    set = that set failed with kind "error" (the round goes on); RoundBudget stops the round. spent(since): what test
    calls cost since then (the live meter): a set that doesn't count its own cost (the scenario sets: mail, meeting,
    plan, behaviour talk to Max through the simulator, so they never see a run's cost) gets the meter's figure for
    its time; every set also carries it as "metered_usd" (first round: those sets showed $0.000 of a $1.52 round)."""
    for name in order:
        if only and name in ID_FORMS and not any(re.fullmatch(ID_FORMS[name], i) for i in only):
            continue
        t0 = time.time()
        try:
            e.budget()
            fresh()
            before_set(name)
            res = run_fns[name](e, only, fresh) if name == "behaviour" else run_fns[name](e, only)
        except RoundBudget as ex:
            res = result(name, {}, seconds=time.time() - t0, stopped="budget", failures=[failure(name, "error",
                                                                                               str(ex))])
        except Exception as ex:
            res = result(name, {}, seconds=time.time() - t0,
                         failures=[failure(name, "error", f"the set could not run: {type(ex).__name__}", str(ex))])
        if only and not res.get("items") and not res.get("stopped") and not res.get("failures"):
            continue                                   # none of the asked ids belong to this set
        if spent is not None:
            try:
                metered = round(spent(t0), 4)
            except Exception:                          # the meter can't be read: the set's own figure stays
                metered = None
            if metered is not None:
                res["metered_usd"] = metered
                if not res.get("cost_usd"):
                    res["cost_usd"] = metered
        rep["sets"][name] = res
        save(rep)
        if res.get("stopped") == "budget":
            return "stopped_budget"
    return "complete"


def summary_lines(rep: dict) -> list[str]:
    ok, n = gate_count(rep)
    tail = f" · ${rep['cost_usd']:.2f} · {rep['minutes']:.0f} min · model {rep['model'] or '?'}"
    if rep.get("partial"):
        head = f"Partial check (not a round): {ok} of {n} gates ok ({rep['state']})"
    elif rep.get("reused_read"):
        head = f"Check on a reused read world (not a round): {ok} of {n} gates ok ({rep['state']})"
    else:
        head = f"Quality round {rep['state']}: {'PASSED' if rep['passed'] else 'NOT PASSED'}"
    out = [head + tail]
    if rep.get("day_changed"):
        out.append("  the date changed during the round (relative dates shifted): not counted, run it again")
    if rep.get("missing_sets"):
        out.append(f"  sets missing from the report: {', '.join(rep['missing_sets'])}")
    for name, s in rep["sets"].items():
        if name == "judge" and s.get("pending"):
            out.append("  judge: PENDING (Karthi's marks missing) — R1 not signed off")
            continue
        out.append(f"  {name:10} {'pass' if s.get('passed') else 'FAIL'}"
                   f"{' (stopped: ' + s['stopped'] + ')' if s.get('stopped') else ''}  ${s.get('cost_usd', 0):.3f}  "
                   f"{s.get('items', 0)} items")
        for g, v in (s.get("gates") or {}).items():
            out.append(f"      {'ok  ' if v['ok'] else 'FAIL'} {g}: {v['value']} (mark {v['mark']}"
                       f"{', must pass' if v.get('hard') else ''})")
        errors = sum(f.get("kind") == "error" for f in s.get("failures") or [])
        if errors:
            out.append(f"      {errors} item(s) failed with an error (AI / HTTP / time-out)")
    for g, v in (rep.get("gates") or {}).items():
        out.append(f"  speed {g}: {v['value']} (at most {v['mark']}) {'ok' if v['ok'] else 'FAIL'}"
                   f"{' (' + v['why'] + ')' if v.get('why') else ''}")
    return out


# ================================================================ main

def seed_decisions(e: Env) -> None:
    """The answer set's decision questions: the world's decision log, seeded through /briefs/seed (if facts.yaml has a
    `decisions:` section)."""
    from tests.brief_quality import decisions_seed
    from world import model
    body = decisions_seed(model.load())
    if body:
        httpx.post(f"{e.max_url}/briefs/seed", json=body, timeout=120).raise_for_status()


def main(args: list[str] | None = None) -> int:
    import run as launcher

    argv = sys.argv[1:] if args is None else args
    unknown = [a for a in argv if (a.startswith("-") and a.lower() != "--reuse") or a.lower() == "help"]
    if unknown:              # never start a paid round by accident (a "--help" once started one, 5 Dec 2026)
        print(USAGE, flush=True)
        return 0 if set(unknown) <= {"-h", "--help", "help"} else 2
    bad = bad_args(argv)
    if bad:                  # checked before the lock and the paid read: nothing started
        print(f"[quality] not a set, or not an id of the asked sets: {' '.join(bad)}", flush=True)
        print(USAGE, flush=True)
        return 2
    reuse = any(a.lower() == "--reuse" for a in argv)
    sets, ids = parse_args(argv)
    lock = QUALITY_DIR / "round.lock"
    try:
        take_lock(lock)
    except RoundRunning as ex:
        print(f"[quality] {ex}: wait for it to finish (or stop it)", flush=True)
        return 2
    started = datetime.now().astimezone()
    since = time.time()
    dirs = reuse_folder(QUALITY_DIR, started.date()) if reuse else None
    if reuse and dirs is None:
        print("[quality] --reuse: no round of today with a saved read world: run without --reuse", flush=True)
        release_lock(lock)
        return 2
    dirs = dirs or make_dirs(QUALITY_DIR, started)
    path = report_path(QUALITY_DIR, started)
    model, fallback = models()
    rep = new_report(started, commit=git_commit(), model=model, fallback=fallback, sets=sets, ids=ids,
                     folder=str(dirs.folder))
    if reuse:
        rep["reused_read"] = True          # a quick check while fixing: never counts as a round
    write_report(path, rep)
    programs = None
    state = None
    usage_dir = os.environ.pop("AI_USAGE_DIR", None)   # this process's AI calls (the judge) go to the live meter too
    try:
        copy_limits(dirs, Path(os.environ.get("LIMITS_FILE") or ROOT / "data" / "limits.toml"))
        dotenv = (ROOT / ".env").read_text(encoding="utf-8") if (ROOT / ".env").exists() else ""
        sim_port, bot_port = launcher.free_port(), launcher.free_port()
        cenv = child_env(dirs, sim_port, bot_port, dict(os.environ), dotenv)
        programs = Programs(dirs, cenv, sim_port, bot_port)
        print(f"[quality] round folder {dirs.folder}; report {path}", flush=True)
        if reuse:               # every set starts from read/ anyway (fresh() before each set)
            print("[quality] --reuse: every set starts from this folder's saved read world", flush=True)
        else:
            print("[quality] Max reads the world (~3 min) ...", flush=True)
            programs.start()
            programs.wait_ready(READ_S)
            stuck = programs.retries()
            if stuck:
                raise Refused("a file part is still \"will try again\" (AI vision): " + "; ".join(stuck[:5]))
            programs.stop()
            snapshot(dirs)
        # the sets (in this process) find this round's programs and files through the environment
        os.environ.update({"MAX_URL": programs.max_url, "TEAMS_SIM_URL": programs.sim_url,
                           "TEAMS_SIM_PORT": str(sim_port), "QUALITY_OUT": str(dirs.folder)})
        os.environ.update({k: str(v) for k, v in dirs.own_paths().items()})
        os.environ.pop("QUALITY_DAY", None)
        e = env(budget=budget_check(since))
        state = run_sets(sets, runners(), e, rep, only=ids, fresh=programs.fresh,
                         before_set=lambda name: seed_decisions(e) if name == "answers" else None,
                         save=lambda r: write_report(path, r),
                         spent=lambda t: spent_since(meter_events(t), t))
    except Refused as ex:
        rep["error"] = str(ex)
        print(f"[quality] refused: {ex}", flush=True)
    finally:
        if programs is not None:
            programs.stop()
        if state is not None:
            finish(rep, state, spent_since(meter_events(since), since), datetime.now().astimezone())
        else:                                  # refused or killed: stays "incomplete", never counted
            rep["finished"] = datetime.now().astimezone().isoformat(timespec="seconds")
            rep["cost_usd"] = round(spent_since(meter_events(since), since), 4)
        write_report(path, rep)
        release_lock(lock)
        if usage_dir is not None:
            os.environ["AI_USAGE_DIR"] = usage_dir
    if state is not None:
        print("\n".join(summary_lines(rep)), flush=True)
    print(f"[quality] report: {path}", flush=True)
    return 0 if rep.get("passed") or (not is_full(rep) or rep.get("reused_read")) and rep.get("checks_ok") else 1


if __name__ == "__main__":
    sys.exit(main())
