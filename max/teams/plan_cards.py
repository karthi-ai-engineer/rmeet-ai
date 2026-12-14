"""
Plan and decision cards (09-cards.md Part 4, the agreed look in teams_sim/web/src/cards.ts "Living plan card"). Plain
Adaptive Card JSON like max/teams/cards.py; every button is Action.Execute with the card id (and the task for item
buttons).

- task_approval: "Make this plan?" (the batch, one card) or "Change this task?" (update_task by someone else).
- plan: the living plan card, one per plan, updated in place; each owner sees buttons only on their own items.
- my_tasks: an owner's private card: OK / Change date / Not mine until confirmed; Done / New date / Blocked after.
- decision_offer: "Log it?" under a reply Max gives anyway.
"""

from __future__ import annotations

import json
from datetime import date

from max.plans import tasks as tk
from max.teams.cards import _button, _card, _text

ICON = {"late": "⚠️ ", "blocked": "⛔ ", "open": "• ", "done": "✅ "}


def _exec(title: str, verb: str, data: dict, primary: bool = False) -> dict:
    b = {"type": "Action.Execute", "title": title, "verb": verb, "data": data}
    if primary:
        b["style"] = "positive"
    return b


def size_kb(card: dict) -> float:
    """What Teams counts (UTF-16)."""
    return len(json.dumps(card, ensure_ascii=False).encode("utf-16-le")) / 1024


# ---------------------------------------------------------------- the batch approval

def task_approval(card_id: str, *, title: str, place: str, rows: list[str], warnings: list[str], asker: str,
                  expires: str, update: bool = False, personal: bool = False, mris: list[str] | None = None) -> dict:
    head = f"⚠️ Change this task in {title}?" if update else f"⚠️ Make the plan \"{title}\" in {place}?"
    body = [_text(head, weight="Bolder", size="Medium"),
            _text(f"{asker} asked me to." if not update else "Someone asked me to change it.", isSubtle=True,
                  spacing="None", size="Small"),
            {"type": "Container", "style": "emphasis", "items": [_text(r, spacing="Small") for r in rows]}]
    for w in warnings:
        body.append(_text(f"⚠️ {w}", size="Small", color="Warning"))
    body.append(_text(f"Only {asker} can approve · open {expires}", isSubtle=True, size="Small"))
    actions = [_button("Approve all" if not update else "Approve", "approve", card_id, primary=True),
               _button("Deny", "deny", card_id)] if personal else None
    return _card(body, actions, card_id=card_id, mris=mris)


def approval_done(title: str, verb: str, by_name: str, at: str, what: str) -> dict:
    if verb == "approve":
        return _card([_text(f"✅ {what}", weight="Bolder"), _text(f"Approved by {by_name}, {at}", isSubtle=True,
                                                                   size="Small")])
    return _card([_text(f"Not done: {title}", weight="Bolder"),
                  _text(f"Denied by {by_name}, {at}. Nothing changed.", isSubtle=True, size="Small")])


# ---------------------------------------------------------------- the living plan card

def task_line(t: dict, today: date) -> str:
    status = tk.shown_status(t, today)
    who = t["owner_name"] or "**owner needed**"
    due = ("was due " if status == "late" else "due ") + tk.day_text(t["due"]) if t["due"] else "no date"
    line = f"{ICON[status]}**{t['title']}** · {who} · {due}"
    if status == "blocked" and t["note"]:
        line += f" · blocked: {t['note']}"
    if not t["confirmed"] and t["owner"]:
        line += " · not confirmed yet"
    return line


def _item_buttons(card_id: str, t: dict, plan_owner_name: str) -> dict:
    data = {"card": card_id, "task": t["id"], "rev": t["rev"]}
    return {"type": "ActionSet", "actions": [
        _exec("Done", "done", data, primary=True),
        {"type": "Action.ShowCard", "title": "New date", "card": {"type": "AdaptiveCard", "body": [
            {"type": "Input.Date", "id": f"due_{t['id']}", "label": "New due date", "value": t["due"] or ""}],
            "actions": [_exec("Save", "new_date", data, primary=True)]}},
        {"type": "Action.ShowCard", "title": "Blocked", "card": {"type": "AdaptiveCard", "body": [
            {"type": "Input.Text", "id": f"reason_{t['id']}", "label": "What's blocking it?", "maxLength": 200,
             "placeholder": "e.g. waiting for supplier costs"}],
            "actions": [_exec(f"Send to {plan_owner_name}", "blocked", data, primary=True)]}}]}


def plan(card_id: str, p: dict, tasks: list[dict], today: date, *, viewer: str | None = None,
         open_items: int = 8, owner_buttons: int = 3, footer: str = "", note: str = "",
         mris: list[str] | None = None, tab_hint: bool = True) -> dict:
    """The living plan card. `viewer`: whose view (their own items get buttons); None: the base card everyone sees."""
    tasks = tk.order(tasks, today)
    open_ = [t for t in tasks if t["status"] != "done"]
    done = [t for t in tasks if t["status"] == "done"]
    body = [_text(f"📅 {p['title']}", weight="Bolder", size="Medium"),
            _text(f"{tk.progress(tasks, today)} · owner {p['owner_name']}", isSubtle=True, size="Small",
                  spacing="None")]
    if note:
        body.append(_text(note, size="Small", color="Warning"))
    items: list[dict] = []
    buttons_left = owner_buttons
    for t in open_[:open_items]:
        items.append(_text(task_line(t, today), spacing="Small",
                           **({"color": "Attention"} if tk.shown_status(t, today) == "late" else {})))
        if viewer and t["owner"] == viewer and buttons_left > 0:
            items.append(_item_buttons(card_id, t, p["owner_name"]))
            buttons_left -= 1
    more = len(open_) - min(len(open_), open_items)
    if more:
        items.append(_text(f"+ {more} more open" + (" → Plans tab" if tab_hint else ""), isSubtle=True,
                           size="Small"))
    if done:
        items.append(_text(f"+ {len(done)} done", isSubtle=True, size="Small"))
    if not tasks:
        items.append(_text("No tasks yet.", isSubtle=True))
    body.append({"type": "Container", "spacing": "Medium", "separator": True, "items": items})
    if footer:
        body.append(_text(footer, isSubtle=True, size="Small"))
    return _card(body, None, card_id=card_id, mris=mris)


def plan_fitting(card_id: str, p: dict, tasks: list[dict], today: date, *, max_kb: float, open_items: int,
                 **kw) -> dict:
    """The plan card under the size budget (Teams refuses big bot messages): fewer items until it fits."""
    n = open_items
    while True:
        card = plan(card_id, p, tasks, today, open_items=n, **kw)
        if size_kb(card) <= max_kb or n <= 1:
            return card
        n -= 1


def plan_pointer(title: str) -> dict:
    return _card([_text(f"Moved: the newest card for \"{title}\" is further down ↓", isSubtle=True)])


# ---------------------------------------------------------------- an owner's private card

def my_tasks(card_id: str, *, title: str, place: str, tasks: list[dict], today: date, personal: bool,
             plan_owner_name: str, note: str = "", outside: bool = False, mris: list[str] | None = None) -> dict:
    body = [_text(f"📋 Your tasks in \"{title}\"", weight="Bolder", size="Medium"),
            _text(f"{plan_owner_name}'s plan in {place}." + (" You're not in that place, so your tasks come here."
                                                                if outside else ""),
                  isSubtle=True, size="Small", spacing="None")]
    waiting = [t for t in tasks if not t["confirmed"] and t["status"] != "done"]
    for t in tasks:
        body.append(_text(task_line(t, today), spacing="Small"))
        if not personal or t["status"] == "done" or not t["owner"]:
            continue
        data = {"card": card_id, "task": t["id"], "rev": t["rev"]}
        if not t["confirmed"]:
            body.append({"type": "ActionSet", "actions": [
                {"type": "Action.ShowCard", "title": "Change date", "card": {"type": "AdaptiveCard", "body": [
                    {"type": "Input.Date", "id": f"due_{t['id']}", "label": "Due date", "value": t["due"] or ""}],
                    "actions": [_exec("Save", "change_date", data, primary=True)]}},
                _exec("Not mine", "not_mine", data)]})
        elif outside:
            body.append(_item_buttons(card_id, t, plan_owner_name))
    if waiting:                  # tasks from a call summary (Step 14) are never OK'd by silence: no confirm_by
        body.append(_text("No answer by the next working day counts as OK." if any(t.get("confirm_by") for t in waiting)
                          else "Please confirm or change the date.", isSubtle=True, size="Small"))
    if note:
        body.append(_text(note, isSubtle=True, size="Small"))
    actions = [_button("OK, they're mine", "ok", card_id, primary=True)] if personal and waiting else None
    return _card(body, actions, card_id=card_id, mris=mris)


# ---------------------------------------------------------------- a chase (private, Step 8d)

STOP_TITLE = {"chases": "Stop task reminders", "plan_notes": "Stop late-task notes"}
STOPPED_LINE = {"chases": "No more task reminders from me.", "plan_notes": "No more notes about late tasks from me."}


def chase(card_id: str, *, why: str, items: list[dict], help_lines: list[str], kinds: list[str],
          stopped: list[str], note: str = "") -> dict:
    """A kind private reminder: the "why" line first, the tasks, Done / New date / Blocked on the person's own open
    tasks, and "Stop these" per kind (or "Turn back on" once stopped). items: {"line", "task" (or None for a
    heading), "buttons", "plan_owner_name"}."""
    body = [_text(why, weight="Bolder")]
    for it in items:
        body.append(_text(it["line"], spacing="Small" if it.get("task") else "Medium"))
        if it.get("buttons") and it.get("task"):
            body.append(_item_buttons(card_id, it["task"], it.get("plan_owner_name") or "the plan owner"))
    for line in help_lines:
        body.append(_text(line, isSubtle=True, size="Small"))
    if note:
        body.append(_text(note, isSubtle=True, size="Small"))
    actions = []
    for k in kinds:
        if k in stopped:
            body.append(_text(f"{STOPPED_LINE[k]} Changed your mind? Turn them back on here, or ask me any time.",
                              isSubtle=True, size="Small"))
            actions.append(_button("Turn back on", f"start_{k}", card_id))
        else:
            actions.append(_button("Stop these" if len(kinds) == 1 else STOP_TITLE[k], f"stop_{k}", card_id))
    return _card(body, actions)


# ---------------------------------------------------------------- the weekly digest (Step 8e)

def digest(*, team: str, week: str, count: str, sections: list[tuple[str, str, list[str], int]],
           quiet_line: str = "") -> dict:
    """sections: (icon, title, lines, more). A quiet week: one line."""
    if quiet_line:
        return _card([_text(f"🗓️ **Weekly digest · {team}** · {week}", spacing="None"),
                      _text(quiet_line, isSubtle=True, size="Small", spacing="Small")])
    body = [_text(f"🗓️ Weekly digest · {team}", weight="Bolder", size="Medium"),
            _text(f"{week} · {count}", isSubtle=True, size="Small", spacing="None")]
    for icon, title, lines, more in sections:
        if not lines:
            continue
        items = [_text(f"{icon} **{title}**", spacing="Medium")]
        items += [_text(f"- {line}", spacing="None") for line in lines]
        if more:
            items.append(_text(f"+{more} more · Plans tab", isSubtle=True, size="Small", spacing="None"))
        body.append({"type": "Container", "items": items})
    return _card(body)


# ---------------------------------------------------------------- "Log it?"

def decision_offer(card_id: str, *, what: str, old_what: str = "", old_at: str = "", logged_by: str = "",
                   at: str = "", gone: bool = False) -> dict:
    body = [_text(f"📌 **Decision:** {what}")]
    if old_what:
        body.append(_text(f"Replaces \"{old_what}\" ({old_at})", isSubtle=True, size="Small", spacing="None"))
    if logged_by:
        body.append(_text(f"Logged by {logged_by}, {at}", isSubtle=True, size="Small"))
        return _card(body)
    if gone:
        body.append(_text("Not logged (it can't be logged any more).", isSubtle=True, size="Small"))
        return _card(body)
    return _card(body, [_button("Log it", "log", card_id, primary=True)])
