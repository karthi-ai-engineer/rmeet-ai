"""
The reminder card (09-cards.md, Step 8): the reminder's words (a code template, no AI) and ONE "Later" button
(in 1 hour / the next work day's start). Nothing more: full snooze and mute are R2.

  activity = await build(answers, job, due, text)        # the card, stored so the click can find its job
  view(card, jobs) / action(conn, card, verb, ...)         # Universal Actions, called from Answers
"""

from __future__ import annotations

from max.agent import jobs as jobs_mod
from max.clock import parse
from max.store import cards as cs

from max.teams import cards as cardjson
from max.teams.answer import card_activity

VERBS = {"later_hour": "hour", "later_tomorrow": "tomorrow"}


def _body(text: str) -> list[dict]:
    lines = text.split("\n")
    return [cardjson._text(lines[0], weight="Bolder")] + [cardjson._text(x, isSubtle=True, spacing="Small")
                                                           for x in lines[1:]]


def later_label(jobs, now) -> str:
    """'Tomorrow 09:00' or 'Mon 09:00' (the next work day's start)."""
    t = jobs.hours().next_start(now, after_today=True)
    words = jobs_mod.when_text(t, jobs.team_tz(), now)
    return words.rsplit(" (", 1)[0]


def card_json(card_id: str, text: str, *, hour_label: str, tomorrow_label: str) -> dict:
    later = {"type": "AdaptiveCard", "version": "1.5", "body": [], "actions": [
        cardjson._button(hour_label, "later_hour", card_id), cardjson._button(tomorrow_label, "later_tomorrow", card_id)]}
    return cardjson._card(_body(text), [{"type": "Action.ShowCard", "title": "Later", "card": later}])


async def build(answers, job: dict, due, text: str):
    """The reminder as a card with Later. Where it goes must be known first (a click is checked against it)."""
    jobs = answers.jobs
    if job["person"]:
        _, conversation = await answers._personal_out(job["person"], job["service_url"], job["bot_id"])
        if conversation is None:
            return None                                  # can't reach them: the send says so (NotInstalled)
    else:
        conversation = job["conversation"]
    who, name = (job["person"], job["person_name"]) if job["person"] else (job["owner"], job["owner_name"])
    later_min = jobs.limits.get().jobs.later_min
    hour = f"In {later_min / 60:g} hour{'s' if later_min != 60 else ''}" if later_min % 60 == 0 else \
        f"In {later_min:g} minutes"
    data = {"job": job["id"], "key": due.key, "text": text, "asker": name or "the person it is for", "hour": hour,
            "tomorrow": later_label(jobs, jobs.clock.now())}
    card = cs.unsent_for_job(answers.conn, job["id"], due.key)      # a send retry: the same card, no new row
    if card is not None and card["conversation"] == conversation:
        cs.set_data(answers.conn, card["id"], data)
        card = cs.get(answers.conn, card["id"])
    else:
        card = cs.new(answers.conn, run_id=None, kind="reminder", conversation=conversation,
                      allowed=[who] if who else [], allowed_mri=[], data=data)
    return card_activity(view(card, jobs))


def view(card: dict, jobs) -> dict:
    d = card["data"]
    if card["state"] == "open":
        return card_json(card["id"], d["text"], hour_label=d.get("hour", "In 1 hour"),
                         tomorrow_label=d.get("tomorrow", "Tomorrow 09:00"))
    body = _body(d["text"])
    if d.get("moved_to"):
        body.append(cardjson._text(f"⏰ Moved to {d['moved_to']} by {card.get('done_name') or 'you'}.",
                                   isSubtle=True, size="Small"))
    return cardjson._card(body)


def action(conn, card: dict, verb: str, user: str, user_name: str, jobs) -> tuple[str, object]:
    if verb not in VERBS or jobs is None:
        return "message", "That button doesn't do anything here."
    if not cs.claim(conn, card["id"], by=user, by_name=user_name, verb=verb):
        return "card", view(cs.get(conn, card["id"]), jobs)          # already moved: first click wins
    try:
        new = jobs.later(card["data"]["job"], VERBS[verb])
    except jobs_mod.JobError as e:
        cs.reopen(conn, card["id"])                  # nothing moved: Later stays usable (review)
        return "message", str(e)
    now = jobs.clock.now()
    cs.set_data(conn, card["id"], {**card["data"], "moved_to": jobs_mod.when_text(parse(new["due_at"]), new["tz"], now),
                                   "new_job": new["id"]})
    return "card", view(cs.get(conn, card["id"]), jobs)
