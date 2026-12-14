"""
The email approval card (09-cards.md Part 2; the agreed look: pictures/ui-13-cards-run.png "Approval: send an
email"). Plain Adaptive Card JSON like max/teams/cards.py. The card IS the email: From, To, Cc, Subject and the exact
text (with the sign-off and the "Written with Max" line) are what "Approve and send" sends.

- email: "Send this email?" + Approve and send / Edit / Deny (only the asker sees the buttons). Edit: the same card
  with fields (to, cc, subject, the text) and "Check the new copy": every check runs again and the new copy is shown
  frozen; only Approve and send on that copy (its number is on the button) sends it. A reply says the earlier email is
  quoted below it.
- after: "✅ Handed to Outlook" (never "Delivered": Outlook still delivers it), "Not sent" (denied, or approved but
  refused), "Not sure it was sent" (no clear answer from Outlook: never retried by itself).
"""

from __future__ import annotations

from max.teams.cards import _button, _card, _text

QUOTED = "The earlier email is quoted below your reply (Outlook adds it)."


def _people(people: list[dict]) -> str:
    return ", ".join(p.get("name") or p["address"] for p in people) or "nobody"


def _addresses(people: list[dict]) -> str:
    return ", ".join(f"{p['name']} <{p['address']}>" if p.get("name") else p["address"] for p in people)


def _facts(d: dict, full: bool = True) -> dict:
    facts = []
    if full:
        facts.append({"title": "From", "value": f"{d['from_name']} <{d['from_address']}>"})
    facts.append({"title": "To", "value": _addresses(d["to"]) if full else _people(d["to"])})
    if d.get("cc"):
        facts.append({"title": "Cc", "value": _addresses(d["cc"]) if full else _people(d["cc"])})
    facts.append({"title": "Subject", "value": d["subject"]})
    return {"type": "FactSet", "facts": facts, "spacing": "Small"}


def _sources(d: dict) -> str:
    return " · ".join(f"{n}. {s['title']}" + (f" ({s['place']})" if s.get("place") else "")
                      for n, s in enumerate(d.get("sources") or [], start=1))


def email(card_id: str, d: dict, *, personal: bool = False, editing: bool = False, note: str = "",
          mris: list[str] | None = None) -> dict:
    """The open card. d: the frozen copy (from_name, from_address, to, cc, subject, body, footer_text, sources,
    reply_subject, asker, expires)."""
    reply = bool(d.get("reply_to"))
    body = [_text("⚠️ Send this reply?" if reply else "⚠️ Send this email?", weight="Bolder", size="Medium"),
            _text(f"{d['asker']} asked me to {'reply to' if reply else 'email'} {_people(d['to'])}. It goes out in "
                  f"{d['asker']}'s name, from their mailbox.", isSubtle=True, spacing="None", size="Small")]
    for w in ([note] if note else []) + list(d.get("warnings") or []):
        body.append(_text(f"⚠️ {w}", size="Small", color="Warning"))
    if personal and editing:
        if not reply:
            body.append({"type": "Input.Text", "id": "to", "label": "To", "value": ", ".join(
                p["address"] for p in d["to"]), "maxLength": 1000})
        body.append({"type": "Input.Text", "id": "cc", "label": "Cc", "value": ", ".join(
            p["address"] for p in d.get("cc") or []), "maxLength": 1000})
        if not reply:
            body.append({"type": "Input.Text", "id": "subject", "label": "Subject", "value": d["subject"],
                         "maxLength": 300})
        body.append({"type": "Input.Text", "id": "body", "label": "The email", "value": d["body"],
                     "isMultiline": True, "maxLength": 20000})
        body.append(_text(f"Max adds at the end: {d['footer_text'].strip().replace(chr(10), ' ')}", isSubtle=True,
                          size="Small"))
        if reply:
            body.append(_text(QUOTED, isSubtle=True, size="Small", spacing="None"))
    else:
        body.append(_facts(d))
        if reply:
            body.append(_text(f"In reply to: {d.get('reply_subject', '')}", isSubtle=True, size="Small",
                              spacing="None"))
        body.append({"type": "Container", "style": "emphasis", "items": [_text(d["body"] + d["footer_text"])]})
        if reply:
            body.append(_text(QUOTED, isSubtle=True, size="Small", spacing="None"))
    src = _sources(d)
    if src:
        body.append(_text(f"Sources: {src}", isSubtle=True, size="Small"))
    body.append(_text(f"Only {d['asker']} can approve · open {d['expires']} · only people inside the company",
                      isSubtle=True, size="Small"))
    if not personal:
        actions = None
    elif editing:     # an edit is never sent at once: the new copy is shown first, then Approve and send
        actions = [_button("Check the new copy", "save", card_id, primary=True), _button("Cancel", "view", card_id)]
    else:
        approve = _button("Approve and send", "approve", card_id, primary=True)
        approve["data"]["copy"] = str(d.get("copy", 0))     # which copy was approved (an older one never sends)
        actions = [approve, _button("Edit", "edit", card_id), _button("Deny", "deny", card_id)]
    return _card(body, actions, card_id=card_id, mris=mris)


def handed_over(d: dict, by_name: str, at: str) -> dict:
    """After Approve: the record of what went out ("Handed to Outlook", not "Delivered")."""
    return _card([_text(f"✅ Handed to Outlook · approved by {by_name}, {at}", weight="Bolder"), _facts(d, full=False),
                  _text(d["body"] + d["footer_text"], isSubtle=True, maxLines=3),
                  _text(f"Sent from {d['from_name']}'s mailbox · a copy is in their Sent Items", isSubtle=True,
                        size="Small")])


def sending(d: dict, by_name: str, at: str) -> dict:
    return _card([_text(f"Sending… approved by {by_name}, {at}", weight="Bolder"), _facts(d, full=False)])


def not_sent(d: dict, by_name: str, at: str, why: str, denied: bool = False) -> dict:
    line = f"Denied by {by_name}, {at}. Nothing was sent." if denied else \
        f"Approved by {by_name}, {at}, but nothing was sent: {why}"
    return _card([_text(f"Not sent: {d['subject']}", weight="Bolder"),
                  _text(line, isSubtle=True, size="Small")])


def unclear(d: dict, by_name: str, at: str, why: str) -> dict:
    return _card([_text(f"⚠️ Not sure it was sent: {d['subject']}", weight="Bolder"),
                  _text(f"Approved by {by_name}, {at}. {why} Check {d['from_name']}'s Sent Items before asking again "
                        "(I never send twice by myself).", isSubtle=True, size="Small")])
