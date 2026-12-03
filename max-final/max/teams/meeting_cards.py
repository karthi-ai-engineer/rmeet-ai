"""
The meeting approval cards (Step 9d; 09-cards.md Part 2, the look in pictures/ui-13-cards-run.png): "Book this
meeting?", "Move this meeting?", "Cancel this meeting?". Plain Adaptive Card JSON; the words are worked out by
max/agent/meeting_cards.py. Only the asker sees the buttons (decision 5): everyone else sees the status.

  ask(card_id, head=..., why=..., facts=[("Who", "Prince, Praga")], options=[{"label", "text", "notes"}], ...)
  record(head, facts, foot, join_url="")       after the click: a short record, no buttons left
"""

from __future__ import annotations

from max.teams.cards import _button, _card, _text


def _facts(facts: list[tuple[str, str]]) -> dict:
    return {"type": "FactSet", "facts": [{"title": t, "value": v} for t, v in facts if v]}


def ask(card_id: str, *, head: str, why: str, facts: list[tuple[str, str]], agenda: list[str] | None = None,
        options: list[dict] | None = None, notes: list[str] | None = None, warnings: list[str] | None = None,
        foot: str, other: bool = True, other_day: str = "", other_time: str = "",
        confirm_title: str = "", deny_title: str = "Deny", personal: bool = False,
        mris: list[str] | None = None) -> dict:
    """The approval card. options: the times code found (a button each, "Thu 10 Dec 10:00" under "Pick a time": three
    side by side fit the card; each carries the slot's
    number and its exact start, ISO UTC, so a click can only book the time it showed); other: a field for
    another day + time (code checks it); confirm_title: one button instead of times (cancel)."""
    body = [_text(head, weight="Bolder", size="Medium"),
            _text(why, isSubtle=True, spacing="None", size="Small"),
            _facts(facts)]
    if agenda:
        body.append(_text("**Agenda**", spacing="Small"))
        body += [_text(f"{n}. {a}", spacing="None", size="Small") for n, a in enumerate(agenda, 1)]
    for w in warnings or []:
        body.append(_text(f"⚠️ {w}", size="Small", color="Warning"))
    if options:
        body.append(_text("**Pick a time**", spacing="Medium"))
        for n, o in enumerate(options, 1):
            body.append(_text(f"{n}. {o['text']}", spacing="Small"))
            if o.get("notes"):
                body.append(_text(o["notes"], isSubtle=True, size="Small", spacing="None"))
    if personal and options:          # the times as buttons right under them (Teams shows at most 4 card actions)
        times = []
        for n, o in enumerate(options):
            b = _button(o["label"], "pick", card_id, primary=n == 0)
            b["data"]["slot"] = n
            b["data"]["start"] = o.get("start", "")     # the exact time shown: checked at the click (an old card)
            times.append(b)
        body.append({"type": "ActionSet", "actions": times})
    for n in notes or []:
        body.append(_text(n, isSubtle=True, size="Small"))
    body.append(_text(foot, isSubtle=True, size="Small"))
    actions = None
    if personal:
        actions = []
        if confirm_title:
            actions.append(_button(confirm_title, "approve", card_id, primary=True))
        if other:
            actions.append({"type": "Action.ShowCard", "title": "Other time", "card": {
                "type": "AdaptiveCard", "body": [
                    {"type": "Input.Date", "id": "other_day", "label": "Day", "value": other_day},
                    {"type": "Input.Time", "id": "other_time", "label": "Time (team time)", "value": other_time}],
                "actions": [_button("Check and use this time", "other", card_id, primary=True)]}})
        actions.append(_button(deny_title, "deny", card_id))
    return _card(body, actions, card_id=card_id, mris=mris)


def record(head: str, facts: list[tuple[str, str]], foot: str, join_url: str = "") -> dict:
    """After the click: what happened, who approved, when. A Teams meeting gets its Join link."""
    body = [_text(head, weight="Bolder"), _facts(facts), _text(foot, isSubtle=True, size="Small")]
    actions = [{"type": "Action.OpenUrl", "title": "Join meeting", "url": join_url}] if join_url else None
    return _card(body, actions)


def checking(head: str) -> dict:
    return _card([_text(head, isSubtle=True)])
