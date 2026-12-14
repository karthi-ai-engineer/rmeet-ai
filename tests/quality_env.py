"""
Where a quality set finds Max and the simulated Teams, and how a set reports (Step 11 contract, sections 2-3).

  e = env()                      MAX_URL / TEAMS_SIM_URL / QUALITY_DAY / QUALITY_OUT from the environment
                                 (defaults: the running `run.py start` on 3978 / 5100, today, data/)
  e.budget()                     before every item: raises RoundBudget when the round's budget is used up
  gate(0.91, 0.85)               {"value", "mark", "ok", "hard"}
  marks()                        the [quality] pass marks in use (limits.toml + data/limits.toml)
  result("answers", gates, ...)  one set's result in the contract's shape

Run alone (`python run.py mail-quality`), a set uses the defaults; inside `python run.py quality` the round sets the
environment for its own simulator + Max and passes its budget check in.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]


class RoundBudget(Exception):
    """The round has spent its budget ([quality] round_budget_usd): the set stops, the round is not passed."""


def _no_budget() -> None:
    return None


@dataclass
class Env:
    max_url: str
    sim_url: str
    day: date
    out_dir: Path
    budget: Callable[[], None] = field(default=_no_budget)


def env(budget: Callable[[], None] | None = None) -> Env:
    port = os.environ.get("TEAMS_SIM_PORT", "5100")
    day = os.environ.get("QUALITY_DAY", "").strip()
    return Env(max_url=os.environ.get("MAX_URL", "http://127.0.0.1:3978").rstrip("/"),
               sim_url=os.environ.get("TEAMS_SIM_URL", f"http://127.0.0.1:{port}").rstrip("/"),
               day=date.fromisoformat(day) if day else date.today(),
               out_dir=Path(os.environ.get("QUALITY_OUT") or ROOT / "data"),
               budget=budget or _no_budget)


def marks():
    """The [quality] section in use (re-read from the files on every call)."""
    from limits import LimitsStore

    return LimitsStore().get().quality


def gate(value: float, mark: float, *, higher_is_better: bool = True, hard: bool = False) -> dict:
    ok = value >= mark if higher_is_better else value <= mark
    return {"value": value, "mark": mark, "ok": bool(ok), "hard": hard}


def result(name: str, gates: dict, *, cost_usd: float = 0.0, seconds: float = 0.0, items: int = 0,
           failures: list[dict] | None = None, stopped: str | None = None, **extra) -> dict:
    """One set's result (contract section 3). passed = every gate ok and the set was not stopped."""
    out = {"set": name, "gates": gates, "passed": bool(gates) and all(g["ok"] for g in gates.values()) and not stopped,
           "cost_usd": round(cost_usd, 4), "seconds": round(seconds, 1), "items": items, "failures": failures or []}
    if stopped:
        out["stopped"] = stopped
    out.update(extra)
    return out


def failure(item_id: str, kind: str, what: str, detail: str = "") -> dict:
    """kind: wrong | leak | error | hard."""
    return {"id": item_id, "kind": kind, "what": what, "detail": detail[:500]}
