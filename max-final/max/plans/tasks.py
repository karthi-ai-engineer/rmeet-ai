"""
Tasks and plans (Step 8; P-1, P-2): plain helpers, no AI. Tasks are made only from "@Max make a plan from this";
action items and spreadsheets are inputs to that request, never automatic sources.

  confirm_by(now, 1)              # 1 working day later (silence = OK)
  order(tasks, today)             # late, blocked, open, done (the card and the tab)
  progress(tasks, today)          # "6 of 9 done · 1 late"
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from max.store.plans import is_late

ORDER = ("late", "blocked", "open", "done")


def working_days_later(now: datetime, days: int) -> datetime:
    """`days` working days (Mon-Fri) after `now`, same time of day."""
    at = now
    while days > 0:
        at += timedelta(days=1)
        if at.weekday() < 5:
            days -= 1
    return at


def shown_status(t: dict, today: date) -> str:
    return "late" if t["status"] == "open" and is_late(t, today) else t["status"]


def order(tasks: list[dict], today: date) -> list[dict]:
    return sorted(tasks, key=lambda t: (ORDER.index(shown_status(t, today)), t["due"] or "9999", t["id"]))


def progress(tasks: list[dict], today: date) -> str:
    done = sum(t["status"] == "done" for t in tasks)
    late = sum(shown_status(t, today) == "late" for t in tasks)
    blocked = sum(t["status"] == "blocked" for t in tasks)
    parts = [f"{done} of {len(tasks)} done"]
    if late:
        parts.append(f"{late} late")
    if blocked:
        parts.append(f"{blocked} blocked")
    return " · ".join(parts)


def day_text(iso: str | None) -> str:
    """"Fri 4 Dec" for a due date; "no date" when nobody gave one (never guessed)."""
    if not iso:
        return "no date"
    try:
        return f"{date.fromisoformat(iso):%a} {date.fromisoformat(iso).day} {date.fromisoformat(iso):%b}"
    except ValueError:
        return iso


def parse_day(value: str | None) -> str | None:
    """A due date from a card field or the model: YYYY-MM-DD, or None. Anything else raises ValueError."""
    if value is None or str(value).strip() == "":
        return None
    return date.fromisoformat(str(value).strip()[:10]).isoformat()


def find_person(people: list[dict], name: str) -> dict | None:
    """One person from the directory by (part of) their name; None if nobody or several match."""
    want = " ".join((name or "").lower().split())
    if not want:
        return None
    exact = [p for p in people if (p.get("displayName") or "").lower() == want]
    if len(exact) == 1:
        return exact[0]
    first = [p for p in people if (p.get("displayName") or "").lower().split()[:1] == want.split()[:1]
             and want in (p.get("displayName") or "").lower()]
    if len(first) == 1:
        return first[0]
    part = [p for p in people if want in (p.get("displayName") or "").lower()]
    return part[0] if len(part) == 1 else None
