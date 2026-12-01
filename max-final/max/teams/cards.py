"""
Max's run cards as Adaptive Cards 1.5 with Universal Actions (09-cards.md Part 2; the look agreed in
13-ui-design.md Part 4, pictures/ui-13-cards-run.png). Plain JSON, so Teams and the simulator draw the same card.

Every card has two views: the BASE card everyone sees (status only, no buttons) and the PERSONAL card for the people
who may act (with buttons). Teams shows the personal one through `refresh.userIds`: it asks Max for it with the
"refresh" verb. Every button is Action.Execute with the card id; Max answers a click with the updated card.

  card = working(card_id, "Searching 3 files…", step=3, about=8, mris=["29:..."])
  base = working(card_id, ..., personal=False)
"""

from __future__ import annotations

CARD = "application/vnd.microsoft.card.adaptive"
MAX_REFRESH_USERS = 60      # Teams refreshes a card for at most 60 people


def _card(body: list[dict], actions: list[dict] | None = None, *, card_id: str | None = None,
          mris: list[str] | None = None) -> dict:
    card = {"type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "version": "1.5",
            "body": body}
    if actions:
        card["actions"] = actions
    if card_id and mris:
        card["refresh"] = {"action": {"type": "Action.Execute", "verb": "refresh", "data": {"card": card_id}},
                           "userIds": list(mris)[:MAX_REFRESH_USERS]}
    return card


def _text(text: str, **kw) -> dict:
    return {"type": "TextBlock", "text": text, "wrap": True, **kw}


def _button(title: str, verb: str, card_id: str, primary: bool = False) -> dict:
    b = {"type": "Action.Execute", "title": title, "verb": verb, "data": {"card": card_id}}
    if primary:
        b["style"] = "positive"
    return b


def working(card_id: str, doing: str, *, step: int, about: int, mris: list[str] | None = None,
            personal: bool = False, by_line: str = "") -> dict:
    """Working on it + Stop (for tasks longer than a few seconds). Updated in place as Max works."""
    body = [_text(f"Working on it: {doing}"), _text(f"Step {step} of about {about}", isSubtle=True, spacing="None",
                                                    size="Small")]
    if by_line:
        body.insert(0, _text(by_line, isSubtle=True, size="Small"))
    actions = [_button("Stop", "stop", card_id)] if personal else None
    return _card(body, actions, card_id=card_id, mris=mris)


def stopped(by_name: str, at: str) -> dict:
    return _card([_text(f"Stopped by {by_name} at {at}."),
                  _text("Nothing was posted or sent. Ask again any time.", isSubtle=True, spacing="None", size="Small")])


def continue_card(card_id: str, *, done_so_far: str, left: str, chooser_name: str, expires: str,
                  mris: list[str] | None = None, personal: bool = False) -> dict:
    """Continue? when a task is bigger than its budget (R-6): what is done, what is left; the asker decides."""
    body = [_text("⚠️ This is bigger than expected", weight="Bolder", size="Medium"),
            _text(f"Done so far: {done_so_far}"),
            _text(f"To finish: {left}", spacing="Small"),
            _text(f"Only {chooser_name} can choose · open {expires}", isSubtle=True, size="Small")]
    actions = [_button("Continue", "continue", card_id, primary=True),
               _button("Stop here, post what you have", "wrap_up", card_id)] if personal else None
    return _card(body, actions, card_id=card_id, mris=mris)


def continued(by_name: str, at: str, card_id: str, mris: list[str] | None = None, personal: bool = False) -> dict:
    body = [_text(f"Continued by {by_name}, {at}. Working on it…")]
    return _card(body, [_button("Stop", "stop", card_id)] if personal else None, card_id=card_id, mris=mris)


def wrapping_up(by_name: str, at: str) -> dict:
    return _card([_text(f"{by_name} asked for what I have so far ({at}). Writing it up…")])


def expired(what: str = "Expired, nothing was done.") -> dict:
    return _card([_text(what, isSubtle=True)])


def attachment(card: dict) -> dict:
    return {"contentType": CARD, "content": card}


def approval(card_id: str, *, place: str, text: str, asker: str, expires: str, sources: str = "",
             mris: list[str] | None = None, personal: bool = False, editing: bool = False) -> dict:
    """Approval (L3), the agreed look (pictures/ui-13-cards-run.png): what will happen, the exact text, who may
    approve. Only the approver sees the buttons; Edit shows the text as a field."""
    body = [_text(f"⚠️ Post this in {place}?", weight="Bolder", size="Medium"),
            _text(f"{asker} asked me to post this.", isSubtle=True, spacing="None", size="Small")]
    if personal and editing:
        body.append({"type": "Input.Text", "id": "text", "isMultiline": True, "value": text, "maxLength": 4000,
                     "label": "The post"})
    else:
        body.append({"type": "Container", "style": "emphasis", "bleed": False, "items": [_text(text)]})
    foot = f"Only {asker} can approve · open {expires}" + (f" · sources {sources}" if sources else "")
    body.append(_text(foot, isSubtle=True, size="Small"))
    if not personal:
        actions = None
    elif editing:
        actions = [_button("Approve and post", "approve", card_id, primary=True), _button("Cancel", "view", card_id)]
    else:
        actions = [_button("Approve and post", "approve", card_id, primary=True), _button("Edit", "edit", card_id),
                   _button("Deny", "deny", card_id)]
    return _card(body, actions, card_id=card_id, mris=mris)


def approved(place: str, text: str, by_name: str, at: str) -> dict:
    return _card([_text(f"✅ Posted in {place}", weight="Bolder"),
                  _text(text, isSubtle=True, maxLines=3),
                  _text(f"Approved by {by_name}, {at}", isSubtle=True, size="Small")])


def denied(place: str, by_name: str, at: str) -> dict:
    return _card([_text(f"Not posted in {place}", weight="Bolder"),
                  _text(f"Denied by {by_name}, {at}. Nothing was sent.", isSubtle=True, size="Small")])


def post_failed(place: str, by_name: str, at: str, why: str) -> dict:
    """Approved, but the post didn't go out: say so plainly (review 1 Dec 2026: it showed "Posted")."""
    return _card([_text(f"Not posted in {place}", weight="Bolder"),
                  _text(f"Approved by {by_name}, {at}, but nothing was posted: {why}", isSubtle=True, size="Small")])
