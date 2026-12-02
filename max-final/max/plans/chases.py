"""
Chases (Step 8d; P-4, 08-personality.md Part 4): which reminder a task needs today, and the words. Plain code, no AI.

  stage_of(task, today, work_days, owner_after=2)   # "before" | "after" | "owner_note" | None
  owner_lines(...) / plan_owner_lines(...)          # the private message's words (the "why" line first)

The stages (each once per task and due date; then Max stops: the task stays on the plan card and in the digest):
- before:     the working day before the due date, to the task's owner;
- after:      the first working day after the due date, to the owner;
- owner_note: `owner_after` working days late, a private note to the plan's owner.
Only the newest stage counts: after a missed day Max never sends an older, stale one.
"""

from __future__ import annotations

from datetime import date, timedelta

from max.plans.tasks import day_text

STAGES = ("before", "after", "owner_note")
KIND_OF = {"before": "chases", "after": "chases", "owner_note": "plan_notes"}     # what "Stop these" turns off


def next_work_day(d: date, work_days: set[int]) -> date:
    d += timedelta(days=1)
    for _ in range(14):
        if d.weekday() in work_days:
            return d
        d += timedelta(days=1)
    raise ValueError("no work days set")


def work_days_late(due: date, today: date, work_days: set[int]) -> int:
    """Working days after the due date up to today (0 on or before the due date)."""
    n, d = 0, due
    while d < today:
        d += timedelta(days=1)
        if d.weekday() in work_days:
            n += 1
    return n


def stage_of(t: dict, today: date, work_days: set[int], owner_after: int = 2, stale_after: int = 5) -> str | None:
    """Which chase an open task needs today (None: none). A task later than `stale_after` working days is never
    chased (e.g. already long late when Max came, or someone turned reminders back on months later): it stays on
    the plan card and in the digest."""
    if t.get("status") != "open" or not t.get("due"):
        return None
    due = date.fromisoformat(t["due"])
    if due > today:
        return "before" if t.get("owner") and due <= next_work_day(today, work_days) else None
    late = work_days_late(due, today, work_days)
    if late > max(stale_after, owner_after):
        return None
    if late >= owner_after:
        return "owner_note"
    if late >= 1 and t.get("owner"):
        return "after"
    return None


def when_words(due_iso: str, today: date) -> str:
    """"due today", "due tomorrow (Thu 3 Dec)", "due Mon 7 Dec", "was due Tue 1 Dec"."""
    due = date.fromisoformat(due_iso)
    if due == today:
        return "due today"
    if due == today + timedelta(days=1):
        return f"due tomorrow ({day_text(due_iso)})"
    return f"due {day_text(due_iso)}" if due > today else f"was due {day_text(due_iso)}"


def owner_why(n: int) -> str:
    return (f"You're getting this because you own {'this task' if n == 1 else 'these tasks'} in a team plan. "
            "Just a friendly heads-up, no pressure.")


def owner_line(t: dict, today: date) -> str:
    return f"• **{t['title']}** ({t['plan_title']}) · {when_words(t['due'], today)}"


OWNER_HELP = "Already done? Press Done. Need more time? Pick a new date. Something in the way? Tell me with Blocked."


def plan_owner_why(n: int) -> str:
    return (f"You're getting this because you own the plan{'' if n == 1 else 's'} below. "
            f"{'This task has' if n == 1 else 'These tasks have'} had no update for a little while; "
            "a quick check-in may help.")


def plan_owner_line(t: dict, today: date, work_days: set[int]) -> str:
    late = work_days_late(date.fromisoformat(t["due"]), today, work_days)
    who = f"{t['owner_name']}'s task" if t.get("owner_name") else "no owner yet"
    return (f"• **{t['title']}** ({t['plan_title']}) · {who} · {when_words(t['due'], today)}, "
            f"{late} working day{'s' if late != 1 else ''} ago")


PLAN_OWNER_HELP = "I won't remind anyone about it again; it stays on the plan card and in the weekly digest."

STOPPED_TEXT = {"chases": "OK, no more task reminders from me.",
                "plan_notes": "OK, no more notes about late tasks in your plans."}
BACK_ON_TEXT = {"chases": "Task reminders are back on.", "plan_notes": "Notes about late tasks are back on."}
