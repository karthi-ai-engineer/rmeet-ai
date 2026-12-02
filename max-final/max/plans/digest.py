"""
The weekly digest (Step 8e; P-6, 09-cards.md Part 4): built by code from the decisions log and the tasks, no AI.

  sections(decisions, tasks, today=..., since=..., coming_days=7)   # {"decided": [...], "done": [...], ...}
  count_line(sections)                                               # "2 decided · 3 done · 1 late · 4 coming up"

Late items name the task and its plan, never the person. Callers pass only decisions and tasks from places whose
members include everyone in the channel the digest goes to.
"""

from __future__ import annotations

from datetime import date, timedelta

from max.plans.tasks import day_text

SECTIONS = (("decided", "📌", "Decided"), ("done", "✅", "Done"), ("late", "⚠️", "Late"),
            ("coming", "📅", "Coming up"))
COUNT_WORDS = {"decided": "decided", "done": "done", "late": "late", "coming": "coming up"}


def sections(decisions: list[dict], tasks: list[dict], *, today: date, since: str, coming_days: int) -> dict:
    """since: UTC iso time the week starts (decisions decided and tasks finished after it count)."""
    until = today + timedelta(days=coming_days)
    decided = sorted((d for d in decisions if d["state"] == "active" and d["decided_at"] >= since),
                     key=lambda d: d["decided_at"], reverse=True)
    done = sorted((t for t in tasks if t["status"] == "done" and t["updated_at"] >= since),
                  key=lambda t: t["updated_at"], reverse=True)
    late = [t for t in tasks if t["status"] in ("open", "blocked") and t["due"] and t["due"] < today.isoformat()]
    coming = [t for t in tasks if t["status"] in ("open", "blocked") and t["due"] and
              today.isoformat() <= t["due"] <= until.isoformat()]
    return {"decided": decided, "done": done, "late": sorted(late, key=lambda t: t["due"]),
            "coming": sorted(coming, key=lambda t: t["due"])}


def count_line(s: dict) -> str:
    return " · ".join(f"{len(s[k])} {COUNT_WORDS[k]}" for k, _, _ in SECTIONS)


def quiet(s: dict) -> bool:
    return not any(s.values())


def decision_line(d: dict, link: str = "") -> str:
    what = f"[{d['what']}]({link})" if link else d["what"]
    return f"{what} · {day_text(d.get('day') or d['decided_at'][:10])}"       # day: team-time date, if given


def task_line(kind: str, t: dict, today: date, link: str = "") -> str:
    """No person's name: the task, its plan and its date only."""
    title = f"[{t['title']}]({link})" if link else f"**{t['title']}**"
    if kind == "done":
        return f"{title} ({t['plan_title']})"
    if kind == "late":
        return f"{title} ({t['plan_title']}) · was due {day_text(t['due'])}" + \
            (" · blocked" if t["status"] == "blocked" else "")
    blocked = " · blocked" if t["status"] == "blocked" else ""
    when = "today" if t["due"] == today.isoformat() else day_text(t["due"])
    return f"{title} ({t['plan_title']}) · due {when}{blocked}"
