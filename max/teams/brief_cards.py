"""
The meeting brief card (09-cards.md Part 3; the look agreed in pictures/ui-13-cards-plan.png, "Meeting brief + live
countdown"). Plain Adaptive Card JSON like max/teams/plan_cards.py.

  brief(card_id, data, label, organizer_view=False, mris=[...])

data (built by max/meetings/briefs.py): subject, time_text, people, declined, agenda, tasks, decisions, files (lines
with their source links already in them), more {tasks, decisions, files}, join_url, series, opted_out, opted_out_by,
organizer_name. label: the countdown ("Starts in 12 min" / "Started · Join now" / "Ended"). Everyone sees the same
base card; the organizer's own view (Teams' refresh) adds "No briefs for this series".
"""

from __future__ import annotations

from max.teams.cards import _button, _card, _text
from max.teams.plan_cards import size_kb

BLOCKS = (("agenda", "Agenda"), ("tasks", "Open items"), ("decisions", "Decided lately"), ("files", "Related files"))
FOOTER = "You get this because you're invited · only from places everyone in this chat may see"


def _label_text(label: str) -> str:
    if label.startswith("Starts in "):
        return f"Starts in **{label[len('Starts in '):]}**"
    if label.startswith("Started"):
        return "Started · **Join now**"
    return label


def brief(card_id: str, d: dict, label: str, *, organizer_view: bool = False, mris: list[str] | None = None,
          max_kb: float = 20) -> dict:
    """The brief, cut line by line until it fits under max_kb (Teams refuses big bot messages)."""
    keep = {name: list(d.get(name) or []) for name, _ in BLOCKS}
    more = dict(d.get("more") or {})
    while True:
        card = _build(card_id, d, keep, more, label, organizer_view, mris)
        biggest = max((n for n, _ in BLOCKS if keep[n]), key=lambda n: len(keep[n]), default=None)
        if size_kb(card) <= max_kb or biggest is None:
            return card
        keep[biggest].pop()
        if biggest != "agenda":
            more[biggest] = more.get(biggest, 0) + 1


def _build(card_id, d, keep, more, label, organizer_view, mris) -> dict:
    ended = label == "Ended"
    head = {"type": "ColumnSet", "columns": [
        {"type": "Column", "width": "stretch", "items": [
            _text(f"📅 {d['subject'] or 'Meeting'} · {d['time_text']}", weight="Bolder", size="Medium")]},
        {"type": "Column", "width": "auto", "verticalContentAlignment": "Center", "items": [
            {"type": "Container", "style": "emphasis" if ended else "accent",
             "items": [_text(_label_text(label), size="Small")]}]}]}
    who = ", ".join(d.get("people") or [])
    if d.get("declined"):
        who += " · Declined: " + ", ".join(d["declined"])
    body = [head, _text(who, isSubtle=True, size="Small", spacing="None")]
    items: list[dict] = []
    for name, title in BLOCKS:
        lines = keep[name]
        if name == "agenda" and not lines:
            items.append(_text("**Agenda**", size="Small"))
            items.append(_text("No agenda in the invite", isSubtle=True, size="Small", spacing="None"))
            continue
        if not lines:
            continue
        items.append(_text(f"**{title}**", size="Small", spacing="Medium" if items else "Default"))
        items += [_text(line, size="Small", spacing="None") for line in lines]
        if more.get(name):
            items.append(_text(f"+{more[name]} more", isSubtle=True, size="Small", spacing="None"))
    body.append({"type": "Container", "spacing": "Medium", "separator": True, "items": items})
    if d.get("opted_out"):
        body.append(_text(f"No more briefs for this series (turned off by {d.get('opted_out_by') or 'the organizer'}).",
                          isSubtle=True, size="Small"))
    body.append(_text(FOOTER, isSubtle=True, size="Small"))
    actions = []
    if not ended and d.get("join_url"):
        actions.append({"type": "Action.OpenUrl", "title": "Join meeting", "url": d["join_url"]})
    if organizer_view and not ended and d.get("series") and not d.get("opted_out"):
        actions.append(_button("No briefs for this series", "no_briefs", card_id))
    return _card(body, actions or None, card_id=card_id, mris=mris)
