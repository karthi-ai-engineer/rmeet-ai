"""
The weekly digest (Step 8e; P-6, 09-cards.md Part 4): built by code from the decisions log and the tasks, no AI.

  sections(decisions, tasks, today=..., since=..., coming_days=7)   # {"decided": [...], "done": [...], ...}
  count_line(sections)                                               # "2 decided · 3 done · 1 late · 4 coming up"

Late items name the task and its plan, never the person. Callers pass only decisions and tasks from places whose
members include everyone in the channel the digest goes to.

Step 9e: "Coming up" also lists the team's meetings of the coming days (title, day, time): only meetings whose every
invited person is in the digest's channel, never private, cancelled or gone ones.
  team_meetings(meetings, members, start=..., end=...)        meeting_line(m, tz)
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from max.meetings.brief_rules import PRIVATE
from max.plans.tasks import day_text

SECTIONS = (("decided", "📌", "Decided"), ("done", "✅", "Done"), ("late", "⚠️", "Late"),
            ("coming", "📅", "Coming up"))
COUNT_WORDS = {"decided": "decided", "done": "done", "late": "late", "coming": "coming up"}


def sections(decisions: list[dict], tasks: list[dict], *, today: date, since: str, coming_days: int) -> dict:
    """since: UTC iso time the week starts (decisions decided and tasks finished after it count)."""
    until = today + timedelta(days=coming_days)
    decided = sorted((d for d in decisions if d["state"] == "active" and d["decided_at"] >= since),
                     key=lambda d: d["decided_at"], reverse=True)
    def done_when(t: dict) -> str:   # when it was done (Step 11: done_at); a later edit doesn't move it
        return t.get("done_at") or t["updated_at"]
    done = sorted((t for t in tasks if t["status"] == "done" and done_when(t) >= since), key=done_when, reverse=True)
    late = [t for t in tasks if t["status"] in ("open", "blocked") and t["due"] and t["due"] < today.isoformat()]
    coming = [t for t in tasks if t["status"] in ("open", "blocked") and t["due"] and
              today.isoformat() <= t["due"] <= until.isoformat()]
    return {"decided": decided, "done": done, "late": sorted(late, key=lambda t: t["due"]),
            "coming": sorted(coming, key=lambda t: t["due"])}


def count_line(s: dict) -> str:
    """Meetings (Step 9e, s["meetings"]) count as coming up."""
    return " · ".join(f"{len(s[k]) + (len(s.get('meetings') or []) if k == 'coming' else 0)} {COUNT_WORDS[k]}"
                      for k, _, _ in SECTIONS)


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


# ---------------------------------------------------------------- the team's meetings (Step 9e)

def team_meetings(meetings: list[dict], members: set[str], *, start: str, end: str) -> list[dict]:
    """Meetings (rows of max/store/meetings.py) starting in [start, end) that this channel may hear of: EVERYONE in
    the channel is invited (Step 9 decision 12: Max never shows a meeting's title to someone who isn't in it), and at
    least 2 people. Private, cancelled and gone meetings never."""
    out = []
    for m in meetings:
        people = m.get("people") or []
        if m.get("deleted") or m.get("cancelled") or (m.get("sensitivity") or "").lower() in PRIVATE:
            continue
        if not (start <= m["start_at"] < end) or not m.get("subject") or len(people) < 2:
            continue
        invited = {p.get("aad") for p in people if p.get("aad")}
        if members and members <= invited:
            out.append(m)
    return sorted(out, key=lambda m: (m["start_at"], m["subject"]))


def meeting_line(m: dict, tz) -> str:
    """"🗓️ **Pricing weekly** · Fri 4 Dec 14:00" (team time)."""
    local = datetime.fromisoformat(m["start_at"].replace("Z", "+00:00")).astimezone(tz)
    when = "all day" if m.get("all_day") else f"{local:%H:%M}"
    return f"🗓️ **{m['subject']}** · {day_text(local.date().isoformat())} {when}"
