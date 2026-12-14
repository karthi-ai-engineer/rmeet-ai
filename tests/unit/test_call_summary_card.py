"""Step 14, track B: the summary card after a call and the note instead of one (max/teams/call_cards.py views,
max/calls/summary_card.py clicks). Database only; fakes for the card sender, the summary starter and forgetting."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from max.calls import summary_card as sc
from max.memory import forget
from max.store import calls as cstore
from max.store import cards as cs
from max.store import plans
from max.store import summaries
from max.teams import call_cards
from tests.unit.test_calls_fakes import CallLimits, meeting_db

TZ = ZoneInfo("Asia/Tokyo")
CHAT = "19:meeting-launch"
ROW = "row:launch:1"                       # a calls row id with ":" in it (the forget id is split with rsplit)
LINES = [  # n, who, utc, text
    (1, "aad-rachitaa", "2026-12-07T01:11:00Z", "Can we still make the 15th?"),
    (2, "aad-karthi", "2026-12-07T01:12:00Z", "Yes, we keep 15 January, no change."),
    (3, "aad-prince", "2026-12-07T01:12:30Z", "Okay, then pricing must be done this week."),
    (4, "aad-prince", "2026-12-07T01:22:00Z", "Rachitaa, can you finish the pricing page by Friday?"),
    (5, "aad-karthi", "2026-12-07T01:30:00Z", "Do we need a press release?"),
]
NAMES = {"aad-rachitaa": "Rachitaa", "aad-karthi": "Karthi", "aad-prince": "Prince"}
MADE = {
    "recap": "The team checked launch readiness. The date holds.",
    "decided": [{"text": "Launch stays on 15 Jan", "cites": [(ROW, 2)], "utc": "2026-12-07T01:12:00Z"}],
    "steps": [{"text": "Finish pricing page", "owner": "aad-rachitaa", "owner_name": "Rachitaa", "due": "2026-12-11",
               "cites": [(ROW, 4)], "utc": "2026-12-07T01:22:00Z"},
              {"text": "Send beta invites", "owner": "", "owner_name": "", "due": "", "cites": [(ROW, 3)],
               "utc": "2026-12-07T01:12:30Z"}],
    "open": [{"text": "Do we need a press release?", "cites": [(ROW, 5)], "utc": "2026-12-07T01:30:00Z"}],
    "marks": [{"kind": "paused", "from_utc": "2026-12-07T01:14:00Z", "to_utc": "2026-12-07T01:17:00Z",
               "by_name": "Prince", "text": "Paused 10:14-10:17"}],
    "cut_from": None,
}


class Out:
    def __init__(self):
        self.updated = []

    async def update(self, message_id, activity):
        self.updated.append((message_id, activity.attachments[0].content))


class Starter:
    def __init__(self):
        self.started = []

    def __call__(self, summary_id, force=False):
        self.started.append((summary_id, force))


CLOCK = SimpleNamespace(now=lambda: __import__("datetime").datetime(2026, 12, 7, 2, 0, tzinfo=ZoneInfo("UTC")))


def words(card) -> str:
    out = []

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "TextBlock":
                out.append(x.get("text", ""))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(card.get("body"))
    return " ".join(out)


def find(card, type_):
    found = []

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == type_:
                found.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(card)
    return found


def verbs(card):
    return [a.get("verb") or a.get("title") for a in card.get("actions") or []]


def setup(made=MADE, kind="summary", reason="short"):
    """A finished call (Prince, Karthi, Rachitaa invited; Prince organizer), its summary row and posted card."""
    conn = meeting_db()
    cstore.open_call(conn, id=ROW, meeting_key="k-launch", chat_id=CHAT, subject="Launch sync",
                     started_utc="2026-12-07T01:00:00Z", invited=["aad-prince", "aad-karthi", "aad-rachitaa"])
    cstore.set_present(conn, ROW, {"aad-prince": {}, "aad-karthi": {}, "aad-rachitaa": {}, "aad-mei": {}})
    for n, who, utc, text in LINES:
        cstore.add_line(conn, ROW, SimpleNamespace(n=n, speaker=n, user_id=who, name=NAMES[who], start_ms=n * 1000,
                                                   end_ms=n * 1000 + 500, utc=utc, text=text, for_max=None))
    cstore.close_call(conn, ROW, "2026-12-07T01:32:00Z")
    sid = summaries.closed(conn, row=cstore.get(conn, ROW), team_day="2026-12-07", due_utc="2026-12-07T01:34:00Z",
                           organizer="aad-prince", organizer_name="Prince")
    summary = summaries.get(conn, sid)
    if kind == "summary":
        data = sc.new_data(summary, made, [cstore.get(conn, ROW)])
        card = cs.new(conn, run_id=None, kind=call_cards.SUMMARY, conversation=CHAT, allowed=[], allowed_mri=[],
                      data=data)
        summaries.set_state(conn, sid, "posted", card_id=card["id"])
    else:
        card = cs.new(conn, run_id=None, kind=call_cards.SHORT, conversation=CHAT, allowed=[], allowed_mri=[],
                      data=sc.short_data(summary, reason))
        summaries.set_state(conn, sid, "failed" if reason in ("failed", "budget") else
                            "short" if reason == "short" else "nothing", short_card_id=card["id"])
    cs.set_message(conn, card["id"], "msg-1")
    return conn, cs.get(conn, card["id"]), sid


def act(conn, card, verb, user, name, inputs=None, start=None, out=None, limits=None):
    return asyncio.run(sc.action(conn, card, verb, user, name, inputs, limits or CallLimits(), CLOCK, out,
                                 start or Starter(), TZ))


def decisions(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM decisions ORDER BY id")]


# ---------------------------------------------------------------- the tests named in step-14.md §6

def test_kinds_constants_and_no_notice_fallthrough():
    assert call_cards.KINDS == ("call_notice", "call_note", "call_summary", "call_short")
    assert (call_cards.SUMMARY, call_cards.SHORT) == ("call_summary", "call_short")
    conn, card, _ = setup()
    seen = sc.view(conn, card, CallLimits(), TZ)
    assert "I'm listening" not in words(seen) and "Launch sync" in words(seen) and "AI summary" in words(seen)
    conn, short, _ = setup(kind="short")
    seen = sc.view(conn, short, CallLimits(), TZ)
    assert "I'm listening" not in words(seen) and "too short" in words(seen)
    # the Teams SDK reads both cards (ToggleVisibility, ChoiceSet inside a ShowCard)
    from microsoft_teams.cards import AdaptiveCard
    AdaptiveCard.model_validate(sc.view(conn, card, CallLimits(), TZ))
    AdaptiveCard.model_validate(seen)


def test_view_toggle_lines_and_hidden_when_forgotten():
    conn, card, _ = setup()
    seen = sc.view(conn, card, CallLimits(), TZ)
    text = words(seen)
    for part in ("Mon 7 Dec · 10:00–10:32 · 4 people", "The team checked launch readiness.", "✅  **Decided**",
                 "📌  **Next steps**", "❓  **Still open**", "Launch stays on 15 Jan", "Fri 11 Dec", "not clear",
                 "⏸ Paused 10:14-10:17 (nothing heard)"):
        assert part in text, part
    [unclear] = [t for t in find(seen, "TextBlock") if t["text"] == "not clear"]
    assert unclear["color"] == "Attention"
    # "10:12 ▸" opens the cited line ± 1 (summary_context_lines), the cited line bold
    toggles = [c for c in find(seen, "Column") if c.get("selectAction")]
    assert [c["items"][0]["text"] for c in toggles] == ["10:12 ▸", "10:22 ▸", "10:12 ▸", "10:30 ▸"]
    assert all(c["selectAction"]["type"] == "Action.ToggleVisibility" for c in toggles)
    [box] = [c for c in find(seen, "Container") if c.get("id") == "d0"]
    assert box["isVisible"] is False
    assert [t["text"] for t in box["items"]] == ["10:11  Rachitaa: Can we still make the 15th?",
                                                 "10:12  Karthi: Yes, we keep 15 January, no change.",
                                                 "10:12  Prince: Okay, then pricing must be done this week."]
    assert [t.get("weight") for t in box["items"]] == [None, "Bolder", None]
    assert verbs(seen) == ["save", "Forget a part"]
    [choice] = find(seen, "Input.ChoiceSet")
    assert choice["id"] == "line" and [c["value"] for c in choice["choices"]] == [f"{ROW}:{n}" for n in (2, 3, 4, 5)]
    # no context lines: only the cited line
    seen0 = sc.view(conn, card, CallLimits(summary_context_lines=0), TZ)
    [box] = [c for c in find(seen0, "Container") if c.get("id") == "d0"]
    assert len(box["items"]) == 1
    # a forgotten line: its item is hidden, the neighbours' boxes skip it
    conn.execute("DELETE FROM call_lines WHERE call_id = ? AND n = 5", (ROW,))
    seen = sc.view(conn, card, CallLimits(), TZ)
    assert "press release" not in words(seen) and "❓" not in words(seen)
    # all call text purged: items stay, no toggles, no buttons, the footer says why
    conn.execute("DELETE FROM call_lines")
    seen = sc.view(conn, card, CallLimits(), TZ)
    assert "press release" in words(seen) and "Call text deleted after 30 days." in words(seen)
    assert not [c for c in find(seen, "Column") if c.get("selectAction")] and verbs(seen) == []
    # too big for Teams: the context lines go first, then the toggles
    small = sc.view(conn, card, CallLimits(), TZ)
    from max.teams import plan_cards as pj
    assert pj.size_kb(small) <= CallLimits().get().plans.card_max_kb


def test_view_drops_context_lines_when_too_big(monkeypatch):
    conn, card, _ = setup()
    from max.teams import plan_cards as pj
    real = pj.size_kb
    monkeypatch.setattr(pj, "size_kb", lambda c: 99 if any(len(b["items"]) > 1 for b in find(c, "Container")
                                                           if b.get("id")) else real(c))
    seen = sc.view(conn, card, CallLimits(), TZ)
    boxes = [b for b in find(seen, "Container") if b.get("id")]
    assert boxes and all(len(b["items"]) == 1 for b in boxes)


def test_save_creates_call_decisions_with_all_fields_once():
    conn, card, _ = setup()
    out = Out()
    kind, seen = act(conn, card, "save", "aad-mei", "Mei", out=out)      # in the call (present), not invited
    assert kind == "card" and "✅ Saved by Mei at 11:00 (1 decision)" in words(seen) and "save" not in verbs(seen)
    [d] = decisions(conn)
    assert (d["place_key"], d["thread_root"], d["topic"], d["what"], d["quote"], d["message_id"]) == \
        (f"chat:{CHAT}", None, "Launch sync", "Launch stays on 15 Jan", "Yes, we keep 15 January, no change.",
         f"call:{ROW}:2")
    assert (d["decided_by"], d["decided_by_name"], d["decided_at"], d["logged_by"], d["logged_by_name"]) == \
        ("aad-karthi", "Karthi", "2026-12-07T01:12:00Z", "aad-mei", "Mei")
    assert (d["source"], d["call_id"], d["line_n"], d["call_subject"], d["state"]) == \
        ("call", ROW, 2, "Launch sync", "active")
    assert out.updated and out.updated[0][0] == "msg-1"
    # a second click (anyone) saves nothing more
    assert act(conn, card, "save", "aad-prince", "Prince") == ("message", "Saved by Mei at 11:00.")
    assert len(decisions(conn)) == 1
    # someone from outside the meeting
    assert act(conn, card, "save", "aad-stranger", "Stranger") == ("message", sc.ONLY_MEETING)


def test_save_skips_lines_already_noted():
    made = {**MADE, "decided": MADE["decided"] + [
        {"text": "Pricing done this week", "cites": [(ROW, 3)], "utc": "2026-12-07T01:12:30Z"}]}
    conn, card, _ = setup(made)
    plans.add_decision(conn, place_key=f"chat:{CHAT}", thread_root=None, topic="x", what="we keep the 15th",
                       quote="Yes, we keep 15 January, no change.", message_id=f"call:{ROW}:2", decided_by="aad-karthi",
                       decided_by_name="Karthi", decided_at="2026-12-07T01:12:00Z", logged_by="aad-karthi",
                       logged_by_name="Karthi", source="call", call_id=ROW, line_n=2, call_subject="Launch sync")
    kind, seen = act(conn, card, "save", "aad-karthi", "Karthi")
    assert kind == "card" and "(1 decision)" in words(seen)
    assert [(d["what"], d["line_n"]) for d in decisions(conn)] == [("we keep the 15th", 2),
                                                                    ("Pricing done this week", 3)]


def test_make_claims_and_starts_summary_once():
    conn, card, sid = setup(kind="short")
    start, out = Starter(), Out()
    kind, seen = act(conn, card, "make", "aad-rachitaa", "Rachitaa", start=start, out=out)
    assert kind == "card" and "Being made by Rachitaa…" in words(seen) and verbs(seen) == []
    assert start.started == [(sid, True)] and out.updated
    s = summaries.get(conn, sid)
    assert (s["state"], s["made_by_name"]) == ("making", "Rachitaa")
    assert act(conn, card, "make", "aad-prince", "Prince", start=start) == ("message", sc.BEING_MADE)
    assert start.started == [(sid, True)]
    # outsiders can't; a summary row that is gone: too old
    assert act(conn, card, "make", "aad-stranger", "X", start=start) == ("message", sc.ONLY_MEETING)
    summaries.forget_chat(conn, CHAT)
    assert act(conn, card, "make", "aad-prince", "Prince", start=start) == ("message", sc.TOO_OLD)
    # starting failed: back as it was
    conn, card, sid = setup(kind="short", reason="failed")

    def broken(summary_id, force=False):
        raise RuntimeError("no")
    assert act(conn, card, "make", "aad-prince", "Prince", start=broken) == ("message", sc.FAILED)
    assert summaries.get(conn, sid)["state"] == "failed" and not cs.get(conn, card["id"])["data"]["made_by_name"]


def test_forget_speaker_or_organizer_rsplit_id(monkeypatch):
    conn, card, _ = setup()
    asked = []

    def forget_call_line(c, call_id, n):
        asked.append((call_id, n))
        row = next((ln for ln in cstore.lines(c, call_id) if ln["n"] == n), None)
        c.execute("DELETE FROM call_lines WHERE call_id = ? AND n = ?", (call_id, n))
        return row
    monkeypatch.setattr(forget, "forget_call_line", forget_call_line)
    # Rachitaa may not remove Karthi's line; Karthi (speaker) may
    assert act(conn, card, "forget", "aad-rachitaa", "Rachitaa", {"line": f"{ROW}:2"}) == \
        ("message", sc.NOT_SPEAKER)
    out = Out()
    kind, seen = act(conn, card, "forget", "aad-karthi", "Karthi", {"line": f"{ROW}:2"}, out=out)
    assert asked == [(ROW, 2)] and kind == "card" and "Launch stays on 15 Jan" not in words(seen) and out.updated
    assert act(conn, card, "forget", "aad-karthi", "Karthi", {"line": f"{ROW}:2"}) == ("message", sc.REMOVED)
    # the organizer (Prince) may remove anyone's line
    kind, seen = act(conn, card, "forget", "aad-prince", "Prince", {"line": f"{ROW}:5"})
    assert asked == [(ROW, 2), (ROW, 5)] and "press release" not in words(seen)
    assert act(conn, card, "forget", "aad-karthi", "Karthi", {}) == ("message", sc.CHOOSE)


@pytest.mark.parametrize("reason,text,button", [
    ("short", "This call was too short for a summary.", "Make one anyway"),
    ("nothing", "Nothing was heard in this call.", None),
    ("all_paused", "I was paused the whole call.", None),
    ("failed", "I couldn't make the summary.", "Try again"),
    ("budget", "Meeting help has reached today's limit.", "Try again"),
])
def test_short_texts_per_reason(reason, text, button):
    d = {"summary_id": "sum-1", "reason": reason, "made_by_name": ""}
    seen = call_cards.short("c1", d)
    assert text in words(seen)
    assert [(a["title"], a["verb"], a["data"]) for a in seen.get("actions") or []] == \
        ([(button, "make", {"card": "c1"})] if button else [])
    assert words(call_cards.short("c1", {**d, "made_by_name": "Karthi"})).endswith("Being made by Karthi…")
    made = call_cards.short("c1", {**d, "made_by_name": "Karthi", "made": True})
    assert words(made).endswith("Made by Karthi, see below.") and "actions" not in made
