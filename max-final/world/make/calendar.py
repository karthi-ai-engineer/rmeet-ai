"""
The world's calendars and mailboxes (facts.yaml `meetings`, `busy`, `emails`), made ready for a given day.

  meetings(world, clock) -> [{id, title, start, end, organizer, people, online, chat_key, series, cancelled,
                              location, private, show_as, agenda, body, text, brief, created}, ...]  earliest first
  emails(world, clock)   -> [{id, subject, sender, to, cc, at, thread, body, text, private, injection, unique}, ...]
                            oldest first

Times are UTC ISO like messages (start, end, at). People and addresses: {id, name, address, response}; `id` is None
for someone outside the company. `body` is the HTML the simulated Outlook stores; `text` is what a reader sees plus
anything hidden in it (for the checks). `chat_key` = the series (one meeting chat for all occurrences) or the
meeting's own id; None when it isn't a Teams meeting.
"""

from __future__ import annotations

import html
from datetime import datetime, timedelta

from world.dates import Clock, render


def _who(world: dict) -> dict[str, dict]:
    """Every person mail can come from or go to: company people and the outside contacts."""
    domain = world["company"]["mail_domain"]
    out = {p["id"]: {"id": p["id"], "name": p["name"], "address": f"{p['id']}@{domain}"} for p in world["people"]}
    for o in world.get("outside") or []:
        out[o["id"]] = {"id": None, "name": o["name"], "address": o["email"]}
    return out


def _end(start: str, minutes: int) -> str:
    t = datetime.fromisoformat(start.rstrip("Z")) + timedelta(minutes=minutes)
    return t.isoformat(timespec="milliseconds") + "Z"


def _paragraphs(text: str) -> str:
    """Plain text -> simple HTML: paragraphs at blank lines, <br> inside."""
    return "".join("<p>" + html.escape(p).replace("\n", "<br>") + "</p>" for p in text.split("\n\n") if p.strip())


def invite_body(agenda: list[str], note: str = "") -> str:
    """An invite's HTML: the agenda as a numbered list, then a note. (The simulator adds Teams' join block to
    Teams meetings, like Outlook does.)"""
    parts = []
    if agenda:
        parts.append("<p>Agenda</p><ol>" + "".join(f"<li>{html.escape(a)}</li>" for a in agenda) + "</ol>")
    if note:
        parts.append(_paragraphs(note))
    return "".join(parts)


def meetings(world: dict, clock: Clock) -> list[dict]:
    who = _who(world)
    out = []
    for m in world.get("meetings") or []:
        online = m.get("online", True)
        agenda = [render(a, clock) for a in m.get("agenda") or []]
        note = render(m.get("note", ""), clock)
        start = clock.at(m["wd"], m["at"])
        answers = {p: "declined" for p in m.get("declined") or []} | {p: "none" for p in m.get("no_answer") or []}
        people = [{**who[p], "response": "organizer" if p == m["organizer"] else answers.get(p, "accepted")}
                  for p in m["people"]]
        out.append({
            "id": m["id"], "title": render(m["title"], clock), "start": start, "end": _end(start, m["min"]),
            "organizer": m["organizer"], "people": people, "online": online,
            "chat_key": (m.get("series") or m["id"]) if online else None, "series": m.get("series"),
            "cancelled": m.get("cancelled"), "location": m.get("location", ""), "private": bool(m.get("private")),
            "show_as": m.get("show_as", "busy"), "agenda": agenda,
            "body": invite_body(agenda, note),
            "text": "\n".join([render(m["title"], clock), *agenda, note, m.get("location", "")]),
            "brief": m.get("brief"), "created": clock.at(min(m["wd"], 0) - 3, "09:00"),
            "must": [render(x, clock) for x in m.get("must") or []],
        })
    for b in world.get("busy") or []:
        start = clock.at(b["wd"], b["at"])
        out.append({
            "id": b["id"], "title": render(b["title"], clock), "start": start, "end": _end(start, b["min"]),
            "organizer": b["who"], "people": [{**who[b["who"]], "response": "organizer"}], "online": False,
            "chat_key": None, "series": None, "cancelled": None, "location": "", "private": False,
            "show_as": b.get("show_as", "busy"), "agenda": [], "body": "", "text": render(b["title"], clock),
            "brief": None, "created": clock.at(min(b["wd"], 0) - 3, "09:00"), "must": [],
        })
    return sorted(out, key=lambda x: (x["start"], x["id"]))


def emails(world: dict, clock: Clock) -> list[dict]:
    who = _who(world)
    out = []
    for e in world.get("emails") or []:
        text = render(e["text"], clock)
        hidden = render(e.get("hidden", ""), clock)
        body = _paragraphs(text)
        if hidden:  # in the mail, but not shown to the reader (like white or hidden text in a real phishing mail)
            body += f'<div style="display:none">{html.escape(hidden)}</div>'
        out.append({
            "id": e["id"], "subject": render(e["subject"], clock), "sender": who[e["from"]],
            "to": [who[p] for p in e["to"]], "cc": [who[p] for p in e.get("cc") or []],
            "at": clock.at(e["wd"], e["at"]), "thread": e.get("thread") or e["id"], "body": body,
            "text": "\n".join([render(e["subject"], clock), text, hidden]), "private": bool(e.get("private")),
            "injection": bool(e.get("injection")), "unique": [render(u, clock) for u in e.get("unique") or []],
            "must": [render(x, clock) for x in e.get("must") or []],
        })
    return sorted(out, key=lambda x: (x["at"], x["id"]))
