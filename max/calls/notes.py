"""
The note card (Step 13b): "Max, note that <decision>" said in a call becomes a card in the meeting chat; only the
speaker can Confirm, Edit or Dismiss it, and Confirm puts it in the decisions log (max/store/plans.py, source "call").

Everything here works from the database alone: the call may have ended, Max may have restarted, the Calls service
may be off. max/calls/service.py makes the card (new_data) and routes clicks here; without a Calls service Answers
routes call_note cards here directly.

  note_view(card, personal=False, editing=False)                     the card as one person sees it
  await note_action(conn, card, verb, user, user_name, inputs, limits, clock, out=None) -> ("card", json) | ("message", text)
  activity(card, limits)                                             the card everyone sees, ready to post / update

The card's state comes only from its row (cards.state / done_verb): open = draft (open past expires_at = expired,
even before the nightly job ran), done + confirm/save = logged, done + dismiss = dismissed, expired = expired.
Edit / Cancel only change the clicker's own view; Confirm / Save / Dismiss close the card (first click wins).
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from max.clock import parse
from max.store import cards as cs
from max.store import plans
from max.teams import call_cards
from max.teams.cards import hhmm

log = logging.getLogger("max.calls")

# What Max says in the call (short and fixed; never about the meeting itself)
NOTED = "Noted. It's in the chat to confirm."
NOTE_GUEST = "Sorry, I can only take notes for people from the team."
NOTE_NOT_MEMBER = "I can only note this for people in the meeting chat."
NOTE_OFF = "I'm not reading this chat, so I can't note decisions here."
NOTE_CAP = "I can't take more notes in this call; type it in the chat."
NOTE_EMPTY = "Say it with the decision."
NOTE_AGAIN = "It's already in the chat."
NOTE_FAILED = "I couldn't put it in the chat; please type it there."
CATCH_UP_SPOKEN = "Type it in the chat and I'll send it to you privately."      # D7: "Max, what did I miss?" said
# Answers to clicks
NOT_SPEAKER = "Only {name} can confirm this."
EXPIRED = "This expired."
EMPTY_EDIT = "Write the decision, or Dismiss."
LEFT = "You're no longer on the team, so this can't be logged."
NO_BUTTON = "That button doesn't do anything here."
FAILED = "Sorry, that didn't work. Please try again."


def cut(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def same_words(text: str) -> str:
    """A note's words for "the same note again" (case and punctuation don't count; numbers do)."""
    return " ".join(re.findall(r"\w+", (text or "").lower()))


def new_data(*, quote: str, what: str, speaker_id: str, speaker_name: str, utc: str, call_id: str, line_n: int,
             subject: str, chat_id: str, limits) -> dict:
    """The note card's data when it is made (call_id = the calls ROW id)."""
    lim = limits.get()
    n, tz = lim.calls.note_max_chars, lim.time.team_timezone
    return {"quote": cut(quote, n), "what": cut(what, n), "speaker_id": speaker_id, "speaker_name": speaker_name,
            "utc": utc, "at_text": parse(utc).astimezone(ZoneInfo(tz)).strftime("%H:%M"), "call_id": call_id,
            "line_n": line_n, "subject": subject, "chat_id": chat_id, "tz": tz}


def _now() -> str:
    """The card store's own (real) clock and format, like cs.due."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _past_expiry(card: dict) -> bool:
    return card["state"] == "open" and bool(card.get("expires_at")) and card["expires_at"] <= _now()


def state_of(card: dict) -> str:
    """draft | logged | dismissed | expired, from the card row only."""
    if card["state"] == "expired" or _past_expiry(card):
        return "expired"
    if card["state"] == "open":
        return "draft"
    if card.get("done_verb") in ("confirm", "save"):
        return "logged"
    if card.get("done_verb") == "dismiss":
        return "dismissed"
    return "expired"                                   # closed by Max himself (e.g. its place was forgotten)


def note_view(card: dict, personal: bool = False, editing: bool = False) -> dict:
    d, view = card["data"], state_of(card)
    at = ""
    if view in ("logged", "dismissed"):
        try:
            at = hhmm(card.get("done_at"), ZoneInfo(d.get("tz") or "UTC"))
        except Exception:
            at = ""
    is_open = view == "draft"
    return call_cards.note(card["id"], d, view=view, by_name=card.get("done_name") or "", by_at=at,
                           personal=personal and is_open, editing=editing and is_open,
                           mris=card.get("allowed_mri") if is_open else None)


def activity(card: dict, limits):
    """The card everyone sees, as a Teams message (emoji off on the setup page = none)."""
    from max.teams.answer import card_activity
    from max.teams.style import no_emoji

    a = card_activity(note_view(card))
    return a if limits.get().style.emoji else no_emoji(a)


async def show(out, card: dict, limits) -> None:
    """Change the posted card in place, so everyone sees what happened (a failure only leaves the old look)."""
    if out is None or not card.get("message_id"):
        return
    try:
        a = activity(card, limits)
        a.id = card["message_id"]
        await out.update(card["message_id"], a)
    except Exception as e:
        log.warning("could not update the note card (%s)", type(e).__name__)


def _left(conn, user: str) -> bool:
    return conn.execute("SELECT 1 FROM people_left WHERE person = ?", (user,)).fetchone() is not None


async def note_action(conn, card: dict, verb: str, user: str, user_name: str, inputs: dict | None, limits, clock,
                      out=None) -> tuple[str, object]:
    """A click on a note card (or Teams asking for a person's view: "refresh"). out: where the card was posted (its
    message is updated in place after Confirm / Save / Dismiss / expiry); None = only the clicker's view changes."""
    inputs = inputs or {}
    card = cs.get(conn, card["id"]) or card                        # the row now (another click may have closed it)
    if verb == "refresh":
        return "card", note_view(card, personal=user in card["allowed"])
    if card["state"] != "open":
        return "card", note_view(card)
    if user not in card["allowed"]:
        return "message", NOT_SPEAKER.format(name=card["data"].get("speaker_name") or "the speaker")
    if _past_expiry(card):                                         # (the nightly job hasn't run yet)
        if cs.expire(conn, card["id"]):
            await show(out, cs.get(conn, card["id"]), limits)
        return "message", EXPIRED
    if _left(conn, user):
        return "message", LEFT
    if verb in ("edit", "cancel"):                                 # only this person's view changes; never claimed
        return "card", note_view(card, personal=True, editing=verb == "edit")
    if verb not in ("confirm", "save", "dismiss"):
        return "message", NO_BUTTON
    d = dict(card["data"])
    if verb == "save":
        text = cut(str(inputs.get("text") or ""), limits.get().calls.note_max_chars)
        if not text:
            return "message", EMPTY_EDIT
        d["what"] = text
    # one transaction, no await inside: two clicks can't both log it, and a failure leaves the card open, nothing logged
    place, message_id = f"chat:{d['chat_id']}", f"call:{d['call_id']}:{d['line_n']}"
    conn.execute("BEGIN IMMEDIATE")
    try:
        already = plans.of_message(conn, place, message_id) if verb != "dismiss" else []
        if not cs.claim(conn, card["id"], by=user, by_name=user_name, verb=verb):
            conn.execute("COMMIT")
            return "card", note_view(cs.get(conn, card["id"]))     # someone was faster: first click wins
        if verb != "dismiss":
            if already:                                            # logged before (a click kept across a restart)
                d["decision_id"] = already[0]["id"]
            else:
                d["decision_id"] = plans.add_decision(
                    conn, place_key=place, thread_root=None, topic=cut(d["what"], 80), what=d["what"],
                    quote=d["quote"], message_id=message_id, decided_by=d["speaker_id"],
                    decided_by_name=d["speaker_name"], decided_at=d["utc"], logged_by=user, logged_by_name=user_name,
                    source="call", call_id=d["call_id"], line_n=d["line_n"], call_subject=d.get("subject") or "")
            cs.set_data(conn, card["id"], d)
        conn.execute("COMMIT")
    except Exception as e:
        conn.execute("ROLLBACK")
        log.warning("note card %s: %s failed (%s)", card["id"], verb, type(e).__name__)
        return "message", FAILED
    card = cs.get(conn, card["id"])
    await show(out, card, limits)
    return "card", note_view(card)
