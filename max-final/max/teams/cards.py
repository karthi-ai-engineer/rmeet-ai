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

from datetime import datetime

from max.memory.threads import ITEM_NAMES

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
            personal: bool = False, by_line: str = "", checklist: list[dict] | None = None,
            changed: str = "") -> dict:
    """Working on it + Stop (for tasks longer than a few seconds). Updated in place as Max works. With a checklist
    (Step 8) the card shows its steps instead of what tool runs now."""
    if checklist:
        body = checklist_lines(checklist, changed, next_steps=SHOW_NEXT - 1 if by_line else SHOW_NEXT)   # ≤ 7 lines
    else:
        body = [_text(f"Working on it: {doing}"), _text(f"Step {step} of about {about}", isSubtle=True,
                                                        spacing="None", size="Small")]
    if by_line:
        body.insert(0, _text(by_line, isSubtle=True, size="Small"))
    actions = [_button("Stop", "stop", card_id)] if personal else None
    return _card(body, actions, card_id=card_id, mris=mris)


MARKS = {"done": "✅", "failed": "❌", "skipped": "⏭️"}
SHOW_FINISHED = 3            # finished steps shown on the card; older ones are folded into "+N done"
SHOW_NEXT = 3                # next steps shown


def checklist_lines(steps: list[dict], changed: str = "", next_steps: int = SHOW_NEXT) -> list[dict]:
    """The checklist on the Working card, at most 7 lines (fits a phone): the title with the step count, the newest
    finished steps on one line, the step now, up to 3 next ones, and why the steps changed. Never the notes."""
    finished = [s for s in steps if s["status"] in MARKS]
    doing = next((s for s in steps if s["status"] == "doing"), None)
    todo = [s for s in steps if s["status"] == "todo"]
    now = min(len(finished) + 1, len(steps))
    body = [_text(f"**Working on it** · step {now} of about {len(steps)}")]
    if finished:
        shown = finished[-SHOW_FINISHED:]
        line = "   ".join(f"{MARKS[s['status']]} {s['text']}" for s in shown)
        if len(finished) > len(shown):
            line += f"   (+{len(finished) - len(shown)} more)"
        body.append(_text(line, isSubtle=True, size="Small", spacing="Small"))
    if doing:
        body.append(_text(f"▶ {doing['text']}…", weight="Bolder", spacing="Small"))
    body += [_text(f"• {s['text']}", size="Small", spacing="None") for s in todo[:next_steps]]
    if changed:
        body.append(_text(f"Changed: {changed}", isSubtle=True, size="Small", spacing="Small"))
    return body


def stopped(by_name: str, at: str) -> dict:
    return _card([_text(f"Stopped by {by_name} at {at}."),
                  _text("Nothing was posted or sent. Ask again any time.", isSubtle=True, spacing="None", size="Small")])


def continue_card(card_id: str, *, done_so_far: str, left: str, chooser_name: str, expires: str,
                  mris: list[str] | None = None, personal: bool = False, title: str = "",
                  open_steps: list[str] | None = None, wrap_title: str = "") -> dict:
    """Continue? when a task is bigger than its budget (R-6): what is done, what is left; the asker decides.
    Step 8: with a checklist, done / left come from it and the open steps are listed (at most 5 + "N more")."""
    body = [_text(title or "⚠️ This is bigger than expected", weight="Bolder", size="Medium"),
            _text(f"Done so far: {done_so_far}")]
    if open_steps:
        body += [_text(f"• {s}", size="Small", spacing="None") for s in open_steps[:5]]
        if len(open_steps) > 5:
            body.append(_text(f"… and {len(open_steps) - 5} more", isSubtle=True, size="Small", spacing="None"))
    body += [_text(f"To finish: {left}", spacing="Small"),
             _text(f"Only {chooser_name} can choose · open {expires}", isSubtle=True, size="Small")]
    actions = [_button("Continue", "continue", card_id, primary=True),
               _button(wrap_title or "Stop here, post what you have", "wrap_up", card_id)] if personal else None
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
    """Approved, but the post didn't go out: say so plainly (never "Posted")."""
    return _card([_text(f"Not posted in {place}", weight="Bolder"),
                  _text(f"Approved by {by_name}, {at}, but nothing was posted: {why}", isSubtle=True, size="Small")])


ICONS = {"decisions": "📌 ", "action_items": "⏰ "}


def hhmm(iso: str | None, tz) -> str:
    """A card's time of day ("10:42"), in the team's zone."""
    try:
        return f"{datetime.fromisoformat(iso).astimezone(tz):%H:%M}"
    except (TypeError, ValueError):
        return ""


def _more(shown: int, total: int, what: str) -> list[dict]:
    return [_text(f"… and {total - shown} more {what} (the newest are shown).", isSubtle=True, size="Small")] \
        if total > shown else []


def thread_memory(card_id: str, items: list[dict], *, mris: list[str] | None = None, personal: bool = False,
                  removed: list[str] | None = None, size: int = 20) -> dict:
    """"What I remember about this thread" (09-cards.md Part 5, same card shape as "what Max knows"): each item with
    its date; people in the conversation can remove one (it never comes back). At most `size` lines."""
    body = [_text("What I remember about this conversation", weight="Bolder", size="Medium"),
            _text("From people's messages here. Remove anything that's wrong; it won't come back.", isSubtle=True,
                  size="Small", spacing="None")]
    for item in items[:size]:
        row = {"type": "ColumnSet", "spacing": "Small", "columns": [
            {"type": "Column", "width": "stretch", "items": [
                _text(f"**{ICONS.get(item['section'], '')}{ITEM_NAMES.get(item['section'], item['section'])}:** "
                      f"{item['text']}"),
                _text(item.get("at", ""), isSubtle=True, size="Small", spacing="None")]}]}
        if personal:
            row["columns"].append({"type": "Column", "width": "auto", "verticalContentAlignment": "Center", "items": [
                {"type": "ActionSet", "actions": [{"type": "Action.Execute", "title": "Remove", "verb": "remove",
                                                   "data": {"card": card_id, "item": item["id"]}}]}]})
        body.append(row)
    if not items:
        body.append(_text("Nothing yet.", isSubtle=True))
    body += _more(min(size, len(items)), len(items), "lines")
    for text in removed or []:
        body.append(_text(f"Removed: {text}", isSubtle=True, size="Small"))
    return _card(body, None, card_id=card_id, mris=mris)


def my_memory(card_id: str, facts: list[dict], *, learning: bool, mris: list[str] | None = None,
              personal: bool = False, note: str = "", size: int = 20) -> dict:
    """"What do you know about me?" (09-cards.md Part 5): work facts with date + source (the newest `size`); Correct /
    Delete each; "Delete everything about me"; the "learn facts about me" switch. Only the person sees the buttons."""
    body = [_text("What I know about you (work only)", weight="Bolder", size="Medium"),
            _text("From messages people wrote; you can correct or delete anything. A deleted fact isn't learned again "
                  "unless you say it yourself.", isSubtle=True, size="Small", spacing="None")]
    for f in facts[:size]:
        row = {"type": "ColumnSet", "spacing": "Small", "columns": [
            {"type": "Column", "width": "stretch", "items": [
                _text(f"{f['value']}"),
                _text(f"{f.get('as_of', '')} · {f.get('source', '')}", isSubtle=True, size="Small", spacing="None")]}]}
        if personal:
            row["columns"].append({"type": "Column", "width": "auto", "verticalContentAlignment": "Center", "items": [
                {"type": "ActionSet", "actions": [
                    {"type": "Action.ShowCard", "title": "Correct", "card": {
                        "type": "AdaptiveCard", "body": [{"type": "Input.Text", "id": f"value_{f['id']}",
                                                          "value": f["value"], "maxLength": 200, "label": "What is right"}],
                        "actions": [{"type": "Action.Execute", "title": "Save", "verb": "correct",
                                     "data": {"card": card_id, "fact": f["id"]}}]}},
                    {"type": "Action.Execute", "title": "Delete", "verb": "delete",
                     "data": {"card": card_id, "fact": f["id"]}}]}]})
        body.append(row)
    if not facts:
        body.append(_text("Nothing yet.", isSubtle=True))
    body += _more(min(size, len(facts)), len(facts), "facts")
    body.append(_text(f"Learning facts about you: **{'on' if learning else 'off'}**", size="Small"))
    if note:
        body.append(_text(note, isSubtle=True, size="Small"))
    actions = None
    if personal:
        actions = [_button("Turn learning off" if learning else "Turn learning on",
                           "learn_off" if learning else "learn_on", card_id)]
        if facts:
            actions.append(_button("Delete everything about me", "delete_all", card_id))
    return _card(body, actions, card_id=card_id, mris=mris)


def new_lesson(card_id: str, *, text: str, from_name: str, reason: str, when: str, similar: list[str],
               deciders: str, mris: list[str] | None = None, personal: bool = False, editing: bool = False) -> dict:
    """New lesson (09-cards.md Part 5): the rule, where it came from (👎 + reason), similar lessons; the team lead
    accepts, edits or rejects."""
    body = [_text("📌 New lesson for Max", weight="Bolder", size="Medium"),
            _text(f"From {from_name}'s 👎 on {when}: \"{reason}\"", isSubtle=True, size="Small", spacing="None")]
    if personal and editing:
        body.append({"type": "Input.Text", "id": "text", "isMultiline": True, "value": text, "maxLength": 300,
                     "label": "The lesson"})
    else:
        body.append({"type": "Container", "style": "emphasis", "items": [_text(text)]})
    if similar:
        body.append(_text("Similar lessons already active:", size="Small", weight="Bolder"))
        body += [_text(f"• {s}", size="Small", isSubtle=True, spacing="None") for s in similar]
    body.append(_text(f"Only {deciders} can accept it. Lessons never change approvals or privacy.", isSubtle=True,
                      size="Small"))
    actions = None
    if personal:
        actions = ([_button("Accept", "accept", card_id, primary=True), _button("Cancel", "view", card_id)] if editing
                   else [_button("Accept", "accept", card_id, primary=True), _button("Edit", "edit", card_id),
                         _button("Reject", "reject", card_id)])
    return _card(body, actions, card_id=card_id, mris=mris)


def lesson_decided(text: str, verb: str, by_name: str, at: str) -> dict:
    title = "✅ Lesson active" if verb == "accept" else "Lesson rejected"
    return _card([_text(title, weight="Bolder"), _text(text, isSubtle=True),
                  _text(f"{'Accepted' if verb == 'accept' else 'Rejected'} by {by_name}, {at}", isSubtle=True,
                        size="Small")])


def feedback_form(reaction: str) -> dict:
    """Max's 👍/👎 form (Teams custom feedback loop: message/fetchTask -> this dialog -> message/submitAction).
    A 👎 asks one more thing: should Max do this differently next time (only then it can become a lesson)."""
    like = reaction == "like"
    body = [{"type": "Input.Text", "id": "feedbackText", "isMultiline": True, "maxLength": 1000,
             "label": "What did you like?" if like else "What went wrong?", "placeholder": "Add details (optional)"}]
    if not like:
        body.append({"type": "Input.Toggle", "id": "next_time", "title": "Max should do this differently next time",
                     "value": "false", "valueOn": "true", "valueOff": "false"})
    return {"type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "version": "1.5",
            "body": body, "actions": [{"type": "Action.Submit", "title": "Submit", "style": "positive"}]}
