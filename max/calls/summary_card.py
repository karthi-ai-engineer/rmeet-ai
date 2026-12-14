"""
The summary card after a call (Step 14, plan step-14.md §6), and the note posted instead when there is no summary.
Everything here works from the database alone (like max/calls/notes.py): the call is over, Max may have restarted.
max/calls/service.py posts the cards and routes their clicks here.

  new_data(summary, made, rows)          the call_summary card's data (summary: the call_summaries row; made: what
                                         max/calls/summary.py made; rows: the summary's calls rows)
  short_data(summary, reason)            the call_short card's data
  view(conn, card, limits, tz)           the card as everyone sees it (the toggles read the call lines now)
  activity(conn, card, limits, tz)       the card as a Teams message, ready to post / update
  await action(conn, card, verb, user, user_name, inputs, limits, clock, out, start_summary, tz) -> (kind, payload)

Buttons (Action.Execute, data {"card": card_id}): "save" (Save decisions), "forget" (Forget a part; input "line" =
"<call_id>:<n>"), "make" (Make one anyway / Try again on the short card). Who may press: people invited to or present
in the summary's calls. Nothing is saved without a click: Save puts the decided items in the decisions log (source
"call"), once per card; Forget removes one call line everywhere (speaker or organizer only).
"""

from __future__ import annotations

import inspect
import logging
from zoneinfo import ZoneInfo

from max.clock import iso
from max.store import calls as cstore
from max.store import cards as cs
from max.store import plans
from max.store import summaries
from max.teams import call_cards

log = logging.getLogger("max.calls")

ONLY_MEETING = "Only people from this meeting can do this."
TOO_OLD = "This is too old now."
SAVED_BY = "Saved by {name} at {at}."
BEING_MADE = "Already being made."
NOT_SPEAKER = "Only the speaker or the organizer can remove this line."
REMOVED = "Already removed."
CHOOSE = "Choose a line first."
NO_BUTTON = "That button doesn't do anything here."
FAILED = "Sorry, that didn't work. Please try again."


def _zone(tz, limits):
    if tz is None:
        tz = limits.get().time.team_timezone
    return ZoneInfo(tz) if isinstance(tz, str) else tz


# ---------------------------------------------------------------- data

def _items(items: list[dict]) -> list[dict]:
    """JSON-ready items: cites as [call_id, n] lists, a due date as "YYYY-MM-DD"."""
    out = []
    for x in items or []:
        y = {**x, "cites": [[str(c[0]), int(c[1])] for c in x.get("cites") or []]}
        if "due" in y:
            y["due"] = y["due"].isoformat() if hasattr(y["due"], "isoformat") else (y["due"] or "")
        out.append(y)
    return out


def new_data(summary: dict, made: dict, rows: list[dict]) -> dict:
    present: set[str] = set()
    for r in rows:
        present.update(k for k in (r.get("present") or {}) if k)
    ends = [r["ended_utc"] for r in rows if r.get("ended_utc")]
    return {"summary_id": summary["id"], "chat_id": summary.get("chat_id") or "", "subject": summary.get("subject") or "",
            "day": summary.get("team_day") or "", "start_utc": rows[0]["started_utc"] if rows else None,
            "end_utc": max(ends) if ends else None, "people_n": len(present),
            "organizer": summary.get("organizer") or "", "recap": made.get("recap") or "",
            "decided": _items(made.get("decided")), "steps": _items(made.get("steps")), "open": _items(made.get("open")),
            "marks": [list(m) if isinstance(m, (list, tuple)) else m for m in made.get("marks") or []],
            "cut_from": made.get("cut_from"), "from_utc": summary.get("from_utc"), "saved": None}


def short_data(summary: dict, reason: str) -> dict:
    return {"summary_id": summary["id"], "reason": reason, "made_by_name": "", "made": False,
            "subject": summary.get("subject") or ""}


# ---------------------------------------------------------------- the view

def _cited_calls(d: dict) -> list[str]:
    ids = []
    for key in ("decided", "steps", "open"):
        for x in d.get(key) or []:
            for cid, _ in call_cards.cites_of(x):
                if cid not in ids:
                    ids.append(cid)
    return ids


def lines_now(conn, d: dict) -> dict:
    """Every line still stored of the calls the items cite: (call_id, n) -> line."""
    return {(cid, ln["n"]): ln for cid in _cited_calls(d) for ln in cstore.lines(conn, cid)}


def view(conn, card: dict, limits, tz=None) -> dict:
    """The card as everyone sees it. Too big for Teams: the context lines go first, then the toggles."""
    from max.teams import plan_cards as pj

    tz = _zone(tz, limits)
    if card["kind"] == call_cards.SHORT:
        return call_cards.short(card["id"], card["data"])
    lim = limits.get()
    now = lines_now(conn, card["data"])
    days, max_kb = lim.calls.transcript_days, lim.plans.card_max_kb
    out = None
    for context, toggles in ((lim.calls.summary_context_lines, True), (0, True), (0, False)):
        out = call_cards.summary(card["id"], card["data"], now, tz, context=context, toggles=toggles, days=days)
        if pj.size_kb(out) <= max_kb:
            break
    return out


def activity(conn, card: dict, limits, tz=None):
    """The card everyone sees, as a Teams message (emoji off on the setup page = none)."""
    from max.teams.answer import card_activity
    from max.teams.style import no_emoji

    a = card_activity(view(conn, card, limits, tz))
    return a if limits.get().style.emoji else no_emoji(a)


async def show(conn, out, card: dict, limits, tz=None) -> None:
    """Change the posted card in place, so everyone sees it (a failure only leaves the old look)."""
    if out is None or not card.get("message_id"):
        return
    try:
        a = activity(conn, card, limits, tz)
        a.id = card["message_id"]
        await out.update(card["message_id"], a)
    except Exception as e:
        log.warning("could not update the summary card (%s)", type(e).__name__)


# ---------------------------------------------------------------- clicks

def _in_meeting(conn, summary: dict, user: str) -> bool | None:
    """Invited to or present in one of the summary's calls. None = none of its calls is kept any more."""
    rows = [r for r in (cstore.get(conn, cid) for cid in summary.get("rows") or []) if r]
    if not rows:
        return None
    return user == summary.get("organizer") or any(user in r["invited"] or user in r["present"] for r in rows)


async def action(conn, card: dict, verb: str, user: str, user_name: str, inputs: dict | None, limits, clock, out,
                 start_summary, tz=None) -> tuple[str, object]:
    """A click on a summary or short card ("refresh": Teams asking for the card). Returns ("card", json) or
    ("message", text). start_summary(summary_id, force=True): starts making it in the background (returns at once)."""
    inputs = inputs or {}
    tz = _zone(tz, limits)
    card = cs.get(conn, card["id"]) or card
    if verb == "refresh":
        return "card", view(conn, card, limits, tz)
    allowed = {call_cards.SHORT: ("make",), call_cards.SUMMARY: ("save", "forget")}.get(card["kind"], ())
    if verb not in allowed:
        return "message", NO_BUTTON
    summary = summaries.get(conn, card["data"].get("summary_id") or "")
    may = _in_meeting(conn, summary, user) if summary else None
    if may is None:
        return "message", TOO_OLD
    if not may:
        return "message", ONLY_MEETING
    if verb == "make":
        return await _make(conn, card, summary, user_name, limits, out, start_summary, tz)
    if verb == "save":
        return await _save(conn, card, user, user_name, limits, clock, out, tz)
    return await _forget(conn, card, summary, user, inputs, limits, out, tz)


async def _make(conn, card, summary, user_name, limits, out, start_summary, tz):
    """Make one anyway / Try again: one click wins; the summary is made in the background and posted as a new card."""
    if card["data"].get("reason") not in call_cards.SHORT_BUTTONS:
        return "message", NO_BUTTON
    before = summary["state"]
    if not summaries.claim(conn, summary["id"], ("short", "failed"), user_name):
        return "message", BEING_MADE
    old = card["data"]
    cs.set_data(conn, card["id"], {**old, "made_by_name": user_name, "made": False})
    try:
        started = start_summary(summary["id"], force=True)
        if inspect.isawaitable(started):
            await started
    except Exception as e:
        log.warning("summary %s: could not start making it (%s)", summary["id"], type(e).__name__)
        summaries.set_state(conn, summary["id"], before)
        cs.set_data(conn, card["id"], old)
        return "message", FAILED
    card = cs.get(conn, card["id"])
    await show(conn, out, card, limits, tz)
    return "card", view(conn, card, limits, tz)


async def _save(conn, card, user, user_name, limits, clock, out, tz):
    """Save decisions: the decided items still on the card go to the decisions log, once per card. Items whose
    cited line is already a decision (a 13b note) are skipped."""
    d = dict(card["data"])
    now = lines_now(conn, d)
    at = iso(clock.now()) if clock is not None and hasattr(clock, "now") else summaries._now()
    place = f"chat:{d.get('chat_id') or card['conversation']}"
    conn.execute("BEGIN IMMEDIATE")
    try:
        if not plans.claim_click(conn, card["id"], "save", user):
            conn.execute("COMMIT")
            saved = (cs.get(conn, card["id"])["data"].get("saved") or {})
            return "message", SAVED_BY.format(name=saved.get("by_name") or "someone",
                                              at=call_cards._hm(saved.get("at"), tz) or "?")
        cs_ids = _cited_calls(d)
        noted = {(x["call_id"], x["line_n"]) for x in plans.decisions_of_calls(conn, cs_ids)}
        n = 0
        for item in d.get("decided") or []:
            cites = [c for c in call_cards.cites_of(item) if c in now]
            if not cites or any(c in noted for c in call_cards.cites_of(item)):
                continue                              # forgotten / purged, or already in the log
            call_id, line_n = cites[0]
            line = now[(call_id, line_n)]
            plans.add_decision(
                conn, place_key=place, thread_root=None, topic=d.get("subject") or "", what=item.get("text") or "",
                quote=line.get("text") or "", message_id=f"call:{call_id}:{line_n}", decided_by=line.get("user_id") or "",
                decided_by_name=line.get("name") or "", decided_at=item.get("utc") or line.get("utc"), logged_by=user,
                logged_by_name=user_name, source="call", call_id=call_id, line_n=line_n,
                call_subject=d.get("subject") or "")
            noted.add((call_id, line_n))
            n += 1
        d["saved"] = {"by_name": user_name, "at": at, "n": n}
        cs.set_data(conn, card["id"], d)
        conn.execute("COMMIT")
    except Exception as e:
        conn.execute("ROLLBACK")
        log.warning("summary card %s: save failed (%s)", card["id"], type(e).__name__)
        return "message", FAILED
    card = cs.get(conn, card["id"])
    await show(conn, out, card, limits, tz)
    return "card", view(conn, card, limits, tz)


async def _forget(conn, card, summary, user, inputs, limits, out, tz):
    """Forget a part: one cited line goes everywhere (its speaker or the organizer); the card is drawn again."""
    from max.memory import forget

    try:
        call_id, n = str(inputs.get("line") or "").rsplit(":", 1)
        n = int(n)
    except ValueError:
        return "message", CHOOSE
    line = next((ln for ln in cstore.lines(conn, call_id) if ln["n"] == n), None)
    if line is None:
        return "message", REMOVED
    organizer = card["data"].get("organizer") or summary.get("organizer") or ""
    if user != line.get("user_id") and not (organizer and user == organizer):
        return "message", NOT_SPEAKER
    try:
        gone = forget.forget_call_line(conn, call_id, n)
    except Exception as e:
        log.warning("summary card %s: forget failed (%s)", card["id"], type(e).__name__)
        return "message", FAILED
    if gone is None:
        return "message", REMOVED
    card = cs.get(conn, card["id"])
    await show(conn, out, card, limits, tz)
    return "card", view(conn, card, limits, tz)
