"""
Max's cards in a meeting chat while he is in its call. Plain Adaptive Card JSON like max/teams/cards.py.

  notice(card_id, data)          Step 13a: "I'm listening" with Pause / Resume. Everyone sees the same card (who may
                                 press is checked at the click, in max/calls/service.py), so it has no personal view.
  note(card_id, data, view=...)  Step 13b: "Max, note that ..." said in the call -> a decision to confirm. Only the
                                 speaker sees Confirm / Edit / Dismiss (personal view); the card's state comes from
                                 the card row (max/calls/notes.py).
  summary(card_id, data, lines_now, tz) / short(card_id, data)
                                 Step 14: the summary after the call, or the note instead of one (see below and
                                 max/calls/summary_card.py).

notice data: state ("listening" | "paused" | "ended"), days ([calls] transcript_days), emoji (style), and while paused
by_name, at_text ("10:42", team time), by_voice.
note data: quote (the heard line), what (the decision; edited text after Save), speaker_name, at_text (when it was
said, team time).
"""

from __future__ import annotations

from max.teams.cards import _button, _card, _text

NOTICE, NOTE, SUMMARY, SHORT = "call_notice", "call_note", "call_summary", "call_short"   # SUMMARY/SHORT: Step 14
KINDS = (NOTICE, NOTE, SUMMARY, SHORT)

LISTENING = ("I'm listening in this call. Say \"Max\" to ask me something. "
             "I keep the text for {days} days, never the audio.")
PAUSED = "Paused by {name} at {at}. Nothing is heard until Resume."
ENDED = "The call ended."


def listening_text(days: int, emoji: bool) -> str:
    return ("👋 " if emoji else "") + LISTENING.format(days=days)


def notice(card_id: str, d: dict) -> dict:
    state = d.get("state") or "listening"
    if state == "ended":
        return _card([_text(ENDED, isSubtle=True)])
    if state == "paused":
        name = d.get("by_name") or "someone"
        if d.get("by_voice"):
            name += " (said in the call)"
        body = [_text(PAUSED.format(name=name, at=d.get("at_text") or "now"), weight="Bolder"),
                _text(LISTENING.format(days=d.get("days", 30)), isSubtle=True, size="Small")]
        return _card(body, [_button("Resume", "resume", card_id, primary=True)], card_id=card_id)
    body = [_text(listening_text(d.get("days", 30), bool(d.get("emoji", True))))]
    return _card(body, [_button("Pause", "pause", card_id)], card_id=card_id)


# ---------------------------------------------------------------- the note card (Step 13b)

NOTE_VIEWS = ("draft", "logged", "dismissed", "expired")


def note(card_id: str, d: dict, *, view: str, by_name: str = "", by_at: str = "", personal: bool = False,
         editing: bool = False, mris: list[str] | None = None) -> dict:
    """view: draft | logged | dismissed | expired. by_name / by_at: who logged or dismissed it, and when (HH:MM)."""
    speaker = d.get("speaker_name") or "someone"
    said = _text(f"— {speaker}, {d.get('at_text') or '?'} in the call", isSubtle=True, size="Small", spacing="None")
    quote = f"\"{d.get('quote') or ''}\""
    if view == "logged":
        return _card([_text("📌 Decision logged", weight="Bolder"), _text(d.get("what") or ""), said,
                      _text(f"Logged by {by_name}, {by_at}", isSubtle=True, size="Small")])
    if view == "dismissed":
        return _card([_text(quote, isSubtle=True), said, _text(f"Dismissed by {by_name}. Nothing was logged.",
                                                               isSubtle=True, size="Small")])
    if view == "expired":
        return _card([_text(quote, isSubtle=True), said, _text("Expired, nothing was logged.", isSubtle=True,
                                                               size="Small")])
    body = [_text("📌 Decision said in the call", weight="Bolder")]
    if personal and editing:
        body += [{"type": "Input.Text", "id": "text", "isMultiline": True, "value": d.get("what") or "",
                  "maxLength": 4000, "label": "The decision"}, _text(quote, isSubtle=True, size="Small"), said]
        actions = [_button("Save", "save", card_id, primary=True), _button("Cancel", "cancel", card_id)]
        return _card(body, actions, card_id=card_id, mris=mris)
    body += [{"type": "Container", "style": "emphasis", "items": [_text(quote)]}, said]
    if personal:
        body.append(_text("Confirm to add it to the decisions log.", isSubtle=True, size="Small"))
        actions = [_button("Confirm", "confirm", card_id, primary=True), _button("Edit", "edit", card_id),
                   _button("Dismiss", "dismiss", card_id)]
        return _card(body, actions, card_id=card_id, mris=mris)
    body.append(_text(f"Waiting for {speaker} to confirm.", isSubtle=True, size="Small"))
    return _card(body, None, card_id=card_id, mris=mris)


# ---------------------------------------------------------------- the summary after the call (Step 14)
#
# summary(card_id, data, lines_now, tz)  the summary card: title bar + "AI summary", recap, ✅ Decided, 📌 Next steps
#                                        (what / who / by), ❓ Still open, pause marks. Each item ends with "10:12 ▸"
#                                        (Action.ToggleVisibility) that opens the cited line ± context inside the card
#                                        (the cited line bold). Buttons: Save decisions, Forget a part.
# short(card_id, data)                   the note instead of a summary: too short / nothing heard / paused / failed.
#
# lines_now maps (call_id, n) -> the call_lines row for every line of the cited calls still stored (read at render,
# max/calls/summary_card.py). An item whose cited lines are all gone (forgotten) is hidden; no lines at all (the
# 30-day purge) -> items without toggles + "Call text deleted after N days".
# summary data: summary_id, chat_id, subject, day, start_utc, end_utc, people_n, organizer, recap, decided, steps,
# open, marks, cut_from, from_utc, saved ({by_name, at, n} | None). Items: {text, cites: [[call_id, n], ...], utc}
# (+ steps: owner ("" = not clear), owner_name, due "YYYY-MM-DD" | ""). cites may be tuples or lists. marks:
# {kind: paused | away, from_utc, to_utc, by_name, text} (text plain: "Paused 10:14-10:17"; the ⏸ is added here).
# short data: summary_id, reason (short | nothing | all_paused | failed | budget), made_by_name, made (bool), subject.

SHORT_TEXTS = {
    "short": "This call was too short for a summary.",
    "nothing": "Nothing was heard in this call.",
    "all_paused": "I was paused the whole call.",
    "failed": "I couldn't make the summary.",
    "budget": "Meeting help has reached today's limit.",
}
SHORT_BUTTONS = {"short": "Make one anyway", "failed": "Try again", "budget": "Try again"}
MAKING = "Being made by {name}…"
MADE = "Made by {name}, see below."
SAVED = "✅ Saved by {name} at {at} ({n} decision{s})"
PURGED = "Call text deleted after {days} days."


def _local(utc: str | None, tz):
    from max.clock import parse
    try:
        return parse(utc).astimezone(tz) if utc else None
    except (TypeError, ValueError):
        return None


def _hm(utc: str | None, tz) -> str:
    t = _local(utc, tz)
    return f"{t:%H:%M}" if t else ""


def _day(t) -> str:
    return f"{t:%a} {t.day} {t:%b}"


def _due(due) -> str:
    from datetime import date
    if isinstance(due, date):
        return _day(due)
    try:
        return _day(date.fromisoformat(due))
    except (TypeError, ValueError):
        return "–"


def cites_of(item: dict) -> list[tuple[str, int]]:
    """An item's cited lines as (calls row id, line n)."""
    out = []
    for c in item.get("cites") or []:
        try:
            out.append((str(c[0]), int(c[1])))
        except (TypeError, ValueError, IndexError):
            continue
    return out


def shown(item: dict, lines_now: dict) -> bool:
    """An item stays on the card while one of its cited lines is still there (or the call text is purged)."""
    return not lines_now or any(c in lines_now for c in cites_of(item))


def context_keys(item: dict, lines_now: dict, context: int) -> list[tuple[str, int]]:
    """The lines to open under an item: each cited line still there, ± `context` neighbours in its call."""
    by_call: dict[str, list[int]] = {}
    for (cid, n) in lines_now:
        by_call.setdefault(cid, []).append(n)
    keys: set[tuple[str, int]] = set()
    for cid, n in cites_of(item):
        if (cid, n) not in lines_now:
            continue
        ns = sorted(by_call[cid])
        i = ns.index(n)
        keys.update((cid, m) for m in ns[max(0, i - context):i + context + 1])
    return sorted(keys, key=lambda k: (lines_now[k].get("utc") or "", k))


def _toggle(target: str, at: str) -> dict:
    """The "10:12 ▸" at the end of an item: opens / closes its lines inside the card."""
    return {"type": "Column", "width": "auto", "verticalContentAlignment": "Top",
            "selectAction": {"type": "Action.ToggleVisibility", "title": f"Show what was said at {at}",
                             "targetElements": [target]},
            "items": [_text(f"{at} ▸", color="Accent", size="Small", wrap=False)]}


def _context(target: str, keys: list, cited: set, lines_now: dict, tz) -> dict:
    items = []
    for k in keys:
        ln = lines_now[k]
        items.append(_text(f"{_hm(ln.get('utc'), tz)}  {ln.get('name') or 'Someone'}: {ln.get('text') or ''}",
                           size="Small", spacing="None", **({"weight": "Bolder"} if k in cited else {"isSubtle": True})))
    return {"type": "Container", "id": target, "isVisible": False, "style": "emphasis", "spacing": "Small",
            "items": items}


def _item(target: str, columns: list[dict], item: dict, lines_now: dict, tz, context: int, toggles: bool,
          separator: bool = False) -> list[dict]:
    """One item as a row (+ its hidden lines when toggles are on and a cited line is still there)."""
    keys = context_keys(item, lines_now, context) if toggles and lines_now else []
    cited = set(cites_of(item))
    row = {"type": "ColumnSet", "spacing": "Small", "columns": list(columns)}
    if separator:
        row["separator"] = True
    if not keys:
        return [row]
    at = _hm(item.get("utc") or lines_now[next(k for k in keys if k in cited)].get("utc"), tz)
    row["columns"].append(_toggle(target, at))
    return [row, _context(target, keys, cited, lines_now, tz)]


def _section(icon: str, label: str, rows: list[dict]) -> dict:
    return {"type": "Container", "spacing": "Medium", "items": [_text(f"{icon}  **{label}**"), *rows]}


def summary(card_id: str, d: dict, lines_now: dict, tz, *, context: int = 1, toggles: bool = True,
            days: int = 30) -> dict:
    """The summary card everyone sees (the same for all; who may press is checked at the click)."""
    purged = not lines_now
    start = _local(d.get("from_utc") or d.get("start_utc"), tz)
    span = "–".join(x for x in (_hm(d.get("from_utc") or d.get("start_utc"), tz), _hm(d.get("end_utc"), tz)) if x)
    sub = [_day(start)] if start else []
    if span:
        sub.append(("from " if d.get("from_utc") else "") + span)
    if d.get("people_n"):
        sub.append(f"{d['people_n']} {'person' if d['people_n'] == 1 else 'people'}")
    title = {"type": "ColumnSet", "columns": [
        {"type": "Column", "width": "auto", "items": [_text(f"**{d.get('subject') or 'Meeting'}**", size="Medium")]},
        {"type": "Column", "width": "auto", "verticalContentAlignment": "Center", "items": [
            {"type": "Container", "style": "emphasis", "items": [
                _text("AI summary", size="Small", weight="Bolder", wrap=False)]}]}]}
    body = [{"type": "Container", "style": "accent", "bleed": True, "items": [
        title, _text(" · ".join(sub), isSubtle=True, size="Small", spacing="None")]}]
    if d.get("recap"):
        body.append(_text(d["recap"], spacing="Medium"))
    decided = [(i, x) for i, x in enumerate(d.get("decided") or []) if shown(x, lines_now)]
    steps = [(i, x) for i, x in enumerate(d.get("steps") or []) if shown(x, lines_now)]
    open_ = [(i, x) for i, x in enumerate(d.get("open") or []) if shown(x, lines_now)]
    if decided:
        rows = []
        for i, x in decided:
            rows += _item(f"d{i}", [{"type": "Column", "width": "stretch", "items": [_text(x.get("text") or "")]}],
                          x, lines_now, tz, context, toggles)
        body.append(_section("✅", "Decided", rows))
    if steps:
        head = {"type": "ColumnSet", "spacing": "Small", "columns": [
            {"type": "Column", "width": 5, "items": [_text("What", isSubtle=True, size="Small", weight="Bolder")]},
            {"type": "Column", "width": 2, "items": [_text("Who", isSubtle=True, size="Small", weight="Bolder")]},
            {"type": "Column", "width": 2, "items": [_text("By", isSubtle=True, size="Small", weight="Bolder")]}]}
        rows = [head]
        for i, x in steps:
            who = (_text(x["owner_name"]) if x.get("owner") and x.get("owner_name")
                   else _text("not clear", color="Attention"))
            cols = [{"type": "Column", "width": 5, "items": [_text(x.get("text") or "")]},
                    {"type": "Column", "width": 2, "items": [who]},
                    {"type": "Column", "width": 2, "items": [_text(_due(x.get("due") or ""))]}]
            rows += _item(f"s{i}", cols, x, lines_now, tz, context, toggles, separator=True)
        body.append(_section("📌", "Next steps", rows))
    if open_:
        rows = []
        for i, x in open_:
            rows += _item(f"o{i}", [{"type": "Column", "width": "stretch", "items": [_text(x.get("text") or "")]}],
                          x, lines_now, tz, context, toggles)
        body.append(_section("❓", "Still open", rows))
    if not (decided or steps or open_):
        body.append(_text("No decisions, next steps or open questions were heard.", isSubtle=True, spacing="Medium"))
    foot = []
    for m in d.get("marks") or []:
        text = m.get("text") if isinstance(m, dict) else (m[2] if isinstance(m, (list, tuple)) and len(m) > 2 else m)
        if text:
            text = str(text)
            paused = m.get("kind") == "paused" if isinstance(m, dict) else text.startswith("Paused")
            foot.append("⏸ " + text + (" (nothing heard)" if paused else ""))
    if d.get("cut_from"):
        foot.append(f"Only the end of a long call was summarised, from {_hm(d['cut_from'], tz)}.")
    if purged:
        foot.append(PURGED.format(days=days))
    for i, text in enumerate(foot):
        body.append(_text(text, isSubtle=True, size="Small", spacing="Medium" if i == 0 else "None"))
    saved = d.get("saved")
    if saved:
        n = int(saved.get("n") or 0)
        body.append(_text(SAVED.format(name=saved.get("by_name") or "someone", at=_hm(saved.get("at"), tz) or "?",
                                       n=n, s="" if n == 1 else "s"), size="Small", spacing="Medium"))
    actions = []
    if not purged:
        if decided and not saved:
            actions.append(_button("Save decisions", "save", card_id, primary=True))
        choices = []
        for k, ln in sorted(lines_now.items(), key=lambda kv: (kv[1].get("utc") or "", kv[0])):
            if any(k in cites_of(x) for _, x in decided + steps + open_):
                said = f"{_hm(ln.get('utc'), tz)} {ln.get('name') or 'Someone'}: {ln.get('text') or ''}"
                choices.append({"title": said if len(said) <= 80 else said[:79].rstrip() + "…",
                                "value": f"{k[0]}:{k[1]}"})
        if choices:
            actions.append({"type": "Action.ShowCard", "title": "Forget a part", "card": {
                "type": "AdaptiveCard", "body": [
                    _text("Remove one line from the call text. Only its speaker or the organizer can.", size="Small",
                          isSubtle=True),
                    {"type": "Input.ChoiceSet", "id": "line", "style": "compact", "label": "Which line?",
                     "isRequired": True, "choices": choices}],
                "actions": [_button("Forget", "forget", card_id)]}})
    return _card(body, actions or None, card_id=card_id)


def short(card_id: str, d: dict) -> dict:
    """Instead of a summary: why there is none, with Make one anyway / Try again where it can help."""
    reason = d.get("reason") or "short"
    body = []
    if d.get("subject"):
        body.append(_text(f"**{d['subject']}**", isSubtle=True, size="Small"))
    body.append(_text(SHORT_TEXTS.get(reason, SHORT_TEXTS["failed"])))
    name = d.get("made_by_name") or ""
    if name and d.get("made"):
        body.append(_text(MADE.format(name=name), isSubtle=True, size="Small"))
        return _card(body)
    if name:
        body.append(_text(MAKING.format(name=name), isSubtle=True, size="Small"))
        return _card(body)
    button = SHORT_BUTTONS.get(reason)
    return _card(body, [_button(button, "make", card_id, primary=True)] if button else None, card_id=card_id)
