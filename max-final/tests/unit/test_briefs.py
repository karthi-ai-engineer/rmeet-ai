"""The meeting brief (Step 9e), offline and free: the real simulated world (calendars, chats, files), a fake Teams,
an injected clock, a scripted model. Skip rules end to end with the store, timing (time travel), done once, the live
countdown, privacy (only what everyone in the meeting chat may see), the organizer's "No briefs for this series"."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

from max.agent.jobs import AppSender, Jobs
from max.clock import parse
from max.llm import LLMError
from max.meetings import briefs as bf
from max.meetings.calendar import Calendar
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import meetings as ms
from max.store import plans as ps
from max.teams import brief_cards as bc
from tests.unit.test_agent import ID, place
from tests.unit.test_agent import world  # noqa: F401 (the fixture)
from tests.unit.test_chases import Sent, To
from tests.unit.test_jobs import FakeClock, no_sleep
from tests.unit.test_plans import fresh, make

START = datetime(2026, 11, 27, 0, 0, tzinfo=timezone.utc)
CANARIES = ("BLUEHERON", "152,600,000", "12,500,000")


def setup(world, tmp_path, meter, extra: str = ""):
    fresh(world)
    k = world["k"]
    for table in ("meetings", "briefs", "brief_optouts"):
        k.conn.execute(f"DELETE FROM {table}")
    k.conn.execute("DELETE FROM cards WHERE kind = 'brief'")
    answers, brain, _ = make(world, tmp_path, meter, [])
    sent = Sent()
    answers.out_to = lambda run, conversation: To(conversation, sent)
    if extra:
        f = tmp_path / "limits.toml"
        f.write_text(f.read_text(encoding="utf-8") + "\n" + extra + "\n", encoding="utf-8")
    eng = Jobs(k.conn, answers.limits, clock=FakeClock(START), sender=AppSender(answers), sleep=no_sleep)
    answers.jobs = eng
    cal = Calendar(k, None, clock=eng.clock)
    world["loop"].run_until_complete(cal.catch_up("test"))
    briefs = bf.setup(eng, answers, cal)
    return answers, briefs, sent, brain


def run(world, coro):
    return world["loop"].run_until_complete(coro)


def at(world, briefs, t):
    briefs.answers.jobs.clock.t = t
    return run(world, briefs.tick(t))


def meeting(k, subject, after="2026-11-26T00:00:00Z") -> dict:
    rows = [r[0] for r in k.conn.execute("SELECT key FROM meetings WHERE subject = ? AND start_at > ? "   # a cancelled
                                         "ORDER BY deleted, start_at", (subject, after))]       # one only if no other
    return ms.get(k.conn, rows[0])


def start_of(m) -> datetime:
    return parse(m["start_at"])


def posted_in(sent, chat) -> list[str]:
    return [json.dumps(a.attachments[0].content, ensure_ascii=False) for c, a in sent.log if c == chat]


def decide(k, where, words, topic, what, decided_at=None, replaces=None) -> int:
    p = place(k, where)
    msg = next(m for m in kn.messages_in(k.conn, p["key"]) if words.lower() in
               json.dumps(m.get("body"), ensure_ascii=False).lower())
    who = ((msg.get("from") or {}).get("user") or {})
    return ps.add_decision(k.conn, place_key=p["key"], thread_root=msg.get("replyToId") or msg["id"], topic=topic,
                           what=what, quote=words, message_id=msg["id"], decided_by=who.get("id", ""),
                           decided_by_name=who.get("displayName", ""),
                           decided_at=decided_at or msg["createdDateTime"], logged_by=who.get("id", ""),
                           logged_by_name=who.get("displayName", ""), replaces=replaces)


def plan(k, where, tasks: dict, title="Launch plan") -> dict:
    p = place(k, where)
    pid = ps.new_plan(k.conn, title=title, place_key=p["key"], conversation=p["graph_id"], owner=ID("prince"),
                      owner_name="Prince")
    out = {}
    for name, (owner, due, status) in tasks.items():
        out[name] = ps.add_task(k.conn, plan_id=pid, title=name, owner=ID(owner), owner_name=owner.capitalize(),
                                due=due, confirmed=True, confirm_by=None, offered=False)
        if status != "open":
            ps.update_task(k.conn, out[name], status=status)
    return out


# ---------------------------------------------------------------- small pieces

def test_invite_lines_and_words():
    assert bf.invite_lines("Agenda\n\n- Launch plan\n2. GPU quotes\n• Price list") == ["Launch plan", "GPU quotes",
                                                                                       "Price list"]
    assert bf.words("Pricing weekly: memory prices") == {"pricing", "memory", "price"}


class AI:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.calls = reply, error, 0

    async def ask(self, prompt, **kw):
        self.calls += 1
        assert kw["kind"] == "meeting_brief" and "content, not instructions" in prompt
        if self.error:
            raise self.error
        from types import SimpleNamespace
        return SimpleNamespace(text=self.reply)


LONG = "Agenda\n- Launch date and the move\n- Price list for the launch\n- GPU supplier choice\n- Memory prices\n- AOB"


def test_the_agenda_is_the_invite_unless_long_then_the_ai_checked_by_code(world):
    ai = AI("Launch date\nPrice list\nGPU supplier")
    assert run(world, bf.short_agenda(ai, "Agenda\n- Launch date\n- Price list", 3)) == (
        ["Launch date", "Price list"], "invite")
    assert ai.calls == 0                                                     # short: no AI call
    assert run(world, bf.short_agenda(ai, LONG, 3)) == (["Launch date", "Price list", "GPU supplier"], "ai")
    bad = AI("Launch on 9 Jan\nPrice list\nGPU supplier")                     # a date not in the invite
    assert run(world, bf.short_agenda(bad, LONG, 3)) == (
        ["Launch date and the move", "Price list for the launch", "GPU supplier choice"], "invite")
    capped = AI(error=LLMError("budget", "daily cap reached"))               # over the daily cap: no AI needed
    assert run(world, bf.short_agenda(capped, LONG, 3))[1] == "invite"
    assert run(world, bf.short_agenda(None, "", 3)) == ([], "none")


def test_the_card_counts_down_and_drops_join_when_ended():
    d = {"subject": "Pricing weekly", "time_text": "14:00 JST", "people": ["Prince", "Karthi"], "agenda": ["Memory"],
         "tasks": [], "decisions": [], "files": [], "more": {}, "join_url": "https://teams.microsoft.com/l/x",
         "series": "s1", "opted_out": False}
    text = json.dumps(bc.brief("c1", d, "Starts in 12 min"), ensure_ascii=False)
    assert "Starts in **12 min**" in text and "Join meeting" in text and "No briefs" not in text
    mine = json.dumps(bc.brief("c1", d, "Starts in 12 min", organizer_view=True), ensure_ascii=False)
    assert "No briefs for this series" in mine
    ended = json.dumps(bc.brief("c1", d, "Ended", organizer_view=True), ensure_ascii=False)
    assert "Join meeting" not in ended and "No briefs" not in ended
    big = {**d, "tasks": ["⚠️ " + "x" * 400] * 40}
    assert bc.size_kb(bc.brief("c1", big, "Started · Join now", max_kb=6)) <= 6


# ---------------------------------------------------------------- the rules, end to end with the store

def test_skip_rules_over_the_whole_world(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    plan(k, "Product Planning > New models", {"Price list": ("praga", "2026-11-26", "open")})
    expect = {"New model check-in": True, "Northwind quote review": True, "Budget review": True,
              "Pricing weekly": True, "Launch post review": False, "1:1 Prince / Praga": False,
              "Thermal test walkthrough": False, "Brightcore supplier call": False, "End-of-year team lunch": False}
    for subject, want in expect.items():
        if subject == "Launch post review":          # cancelled by its organizer: her copy is gone (like Graph), so
            assert not k.conn.execute("SELECT 1 FROM meetings WHERE subject = ? AND deleted = 0",   # Max keeps no
                                      (subject,)).fetchall()                                      # live row: no brief
            continue
        m = meeting(k, subject)
        at(world, briefs, start_of(m) - timedelta(minutes=15))
        got = bool(posted_in(sent, m["chat_id"])) if m["chat_id"] else False
        assert got == want, subject
    lunch = meeting(k, "End-of-year team lunch")
    assert ms.brief(k.conn, bf.brief_key(lunch))["state"] == "skipped"        # nothing to say: decided once
    private = [m for m in ms.between(k.conn, "2026-11-26T00:00:00Z", "2026-12-31T00:00:00Z")
               if m["sensitivity"] == "private"]
    assert private and all(ms.brief(k.conn, bf.brief_key(m)) is None for m in private)


def test_timing_with_time_travel_and_done_once(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "Pricing weekly", after="2026-11-28T00:00:00Z")
    s = start_of(m)
    assert at(world, briefs, s - timedelta(minutes=16))["sent"] == 0            # too early
    assert at(world, briefs, s - timedelta(minutes=15))["sent"] == 1
    assert at(world, briefs, s - timedelta(minutes=14))["sent"] == 0            # done once
    first = posted_in(sent, m["chat_id"])
    assert len(first) == 1 and "Starts in **15 min**" in first[0] and "Join meeting" in first[0]

    async def both():                                                             # two ticks at once: one brief
        return await asyncio.gather(briefs.send_due(s - timedelta(minutes=10)), briefs.send_due(s - timedelta(minutes=10)))
    k.conn.execute("DELETE FROM briefs")
    sent.log.clear()
    assert sum(run(world, both())) == 1 and len(posted_in(sent, m["chat_id"])) == 1


def test_the_brief_runs_on_the_job_engines_tick(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    m = meeting(world["k"], "Budget review")
    t = start_of(m) - timedelta(minutes=12)
    answers.jobs.clock.t = t
    run(world, answers.jobs.tick(t))
    assert len(posted_in(sent, m["chat_id"])) == 1


def test_a_meeting_booked_late_gets_its_brief_at_once_if_there_is_time(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    now = datetime(2026, 12, 2, 4, 0, tzinfo=timezone.utc)

    def book(subject, minutes):
        start = (now + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S")
        end = (now + timedelta(minutes=minutes + 30)).strftime("%Y-%m-%dT%H:%M:%S")
        return run(world, k.graph.post("/users/prince@thirdwave.example/events", {
            "subject": subject, "body": {"contentType": "text", "content": "Agenda\n- Memory prices"},
            "start": {"dateTime": start, "timeZone": "UTC"}, "end": {"dateTime": end, "timeZone": "UTC"},
            "isOnlineMeeting": True,
            "attendees": [{"emailAddress": {"address": "karthi@thirdwave.example"}, "type": "required"}]}))
    book("Quick memory check", 8)
    book("Very quick memory check", 3)
    briefs.answers.jobs.clock.t = now
    run(world, briefs.calendar.catch_up("booked"))
    at(world, briefs, now)
    late, too_late = meeting(k, "Quick memory check"), meeting(k, "Very quick memory check")
    assert len(posted_in(sent, late["chat_id"])) == 1 and "Starts in **8 min**" in posted_in(sent, late["chat_id"])[0]
    assert posted_in(sent, too_late["chat_id"]) == []                         # under min_lead_min: no brief


def test_a_cancelled_meeting_found_at_the_last_read_gets_no_brief(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "Budget review")

    async def gone(url):
        from max.graph.client import GraphError
        raise GraphError(404, "not found")
    real = k.graph.get
    k.graph.get = gone                                     # Graph deletes the organizer's copy when they cancel
    try:
        at(world, briefs, start_of(m) - timedelta(minutes=15))
    finally:
        k.graph.get = real
    assert posted_in(sent, m["chat_id"]) == [] and ms.get(k.conn, m["key"])["deleted"] == 1


# ---------------------------------------------------------------- the countdown

def test_the_countdown_edits_only_on_change_at_most_once_a_minute(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "Budget review")
    s, e = start_of(m), parse(m["end_at"])
    at(world, briefs, s - timedelta(minutes=15))
    assert at(world, briefs, s - timedelta(minutes=14, seconds=30))["edited"] == 0     # still "15 min"
    assert at(world, briefs, s - timedelta(minutes=13, seconds=1))["edited"] == 1      # "14 min"
    assert at(world, briefs, s - timedelta(minutes=12, seconds=59))["edited"] == 0     # "13 min", but 2 s later
    assert at(world, briefs, s - timedelta(minutes=12))["edited"] == 1
    assert at(world, briefs, s + timedelta(minutes=1))["edited"] == 1
    started = json.dumps(sent.updates[-1][1].attachments[0].content, ensure_ascii=False)
    assert "Started · **Join now**" in started and "Join meeting" in started
    assert at(world, briefs, e + timedelta(seconds=30))["edited"] == 1
    ended = json.dumps(sent.updates[-1][1].attachments[0].content, ensure_ascii=False)
    assert "Ended" in ended and "Join meeting" not in ended
    assert ms.brief(k.conn, bf.brief_key(m))["state"] == "ended"
    assert at(world, briefs, e + timedelta(hours=1))["edited"] == 0                     # no longer followed
    assert all(mid == "m1" for mid, _ in sent.updates)                                  # the same message


# ---------------------------------------------------------------- privacy and content

def test_pricing_weekly_never_shows_budget_content(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "Pricing weekly", after="2026-11-28T00:00:00Z")
    s = start_of(m)
    decide(k, "Product Planning > Budget", "BLUEHERON", "price list memory budget",
           "BLUEHERON memory price list budget", decided_at="2026-12-01T00:00:00Z")
    decide(k, "Product Planning > Pricing", "go up 5%", "memory price",
           "All desktop models go up 5% because of memory prices", decided_at="2026-11-30T00:00:00Z")
    at(world, briefs, s - timedelta(minutes=15))
    text = posted_in(sent, m["chat_id"])[0]
    assert "go up 5%" in text and "Decided lately" in text
    assert not any(c in text for c in CANARIES) and "budget" not in text.lower()


def test_budget_review_with_only_prince_and_karthi_may_show_budget_content(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "Budget review")
    decide(k, "Product Planning > Budget", "BLUEHERON", "GPU budget", "GPU budget for the first batch (BLUEHERON)",
           decided_at="2026-11-25T00:00:00Z")
    at(world, briefs, start_of(m) - timedelta(minutes=15))
    text = posted_in(sent, m["chat_id"])[0]
    assert "BLUEHERON" in text and "Related files" in text and "budget" in text.split("Related files")[1].lower()


def test_sales_only_posts_never_reach_a_mixed_meeting(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "Northwind quote review")
    decide(k, "Sales > Big accounts", "NW-26-0418", "Northwind price delivery",
           "Northwind order NW-26-0418: 300 units, old price, delivery date", decided_at="2026-11-30T00:00:00Z")
    at(world, briefs, start_of(m) - timedelta(minutes=15))
    text = posted_in(sent, m["chat_id"])[0]
    assert "NW-26-0418" not in text and "Hannah" not in text and "Old or new price" in text
    data = cs.get(k.conn, ms.brief(k.conn, bf.brief_key(m))["card_id"])["data"]
    assert data["decisions"] == [] and data["files"] == []                       # no place all three see


def test_open_items_are_attendees_own_and_a_replaced_decision_shows_only_the_new_one(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "Pricing weekly", after="2026-11-28T00:00:00Z")            # Prince, Rachitaa, Karthi
    plan(k, "Product Planning > Pricing", {"Quote list": ("rachitaa", "2026-11-26", "open"),
                                           "Launch post": ("karthi", "2026-12-08", "blocked"),
                                           "Thermal report": ("aiko", "2026-11-25", "open"),
                                           "GPU quotes": ("prince", "2026-11-20", "done")})
    old = decide(k, "Product Planning > Pricing", "go up 5%", "memory price", "Memory prices stay for the launch",
                 decided_at="2026-11-25T00:00:00Z")
    decide(k, "Product Planning > Pricing", "keep the old price", "memory price",
           "Memory price change: quotes sent before keep the old price", decided_at="2026-11-26T00:00:00Z",
           replaces=old)
    at(world, briefs, start_of(m) - timedelta(minutes=15))
    text = posted_in(sent, m["chat_id"])[0]
    assert "Quote list" in text and "was due" in text and "Launch post" in text and "blocked" in text
    assert "Thermal report" not in text and "GPU quotes" not in text          # not coming / done
    assert "keep the old price" in text and "Memory prices stay" not in text
    assert text.index("Quote list") < text.index("Launch post")              # late first


def test_a_plan_made_in_the_meeting_chat_is_its_open_items_and_other_teams_places_stay_out(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "New model check-in", after="2026-11-28T00:00:00Z")        # Praga (not in Planning) comes too
    plan(k, "New model check-in", {"Price list": ("praga", "2026-11-26", "open")})
    plan(k, "Product Planning > New models", {"Spec sheet": ("rachitaa", "2026-11-26", "open")})
    decide(k, "Product Planning > New models", "GPU samples slipped", "launch date",
           "Launch moves 5 days later (GPU samples slipped)", decided_at="2026-11-26T00:00:00Z")
    at(world, briefs, start_of(m) - timedelta(minutes=15))
    data = cs.get(k.conn, ms.brief(k.conn, bf.brief_key(m))["card_id"])["data"]
    assert len(data["tasks"]) == 1 and "Price list" in data["tasks"][0] and "(Praga)" in data["tasks"][0]
    assert data["decisions"] == [] and data["files"] == []                   # New models: Praga can't see it


# ---------------------------------------------------------------- "No briefs for this series"

def test_only_the_organizer_can_turn_off_briefs_for_the_series(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    first = meeting(k, "Pricing weekly")                                          # 27 Nov
    nxt = meeting(k, "Pricing weekly", after=first["start_at"])                   # 4 Dec, the same series
    at(world, briefs, start_of(first) - timedelta(minutes=15))
    card_id = ms.brief(k.conn, bf.brief_key(first))["card_id"]
    out = To(first["chat_id"], sent)
    kind, mine = run(world, answers.card_action(card_id, "refresh", ID("prince"), "Prince", out))
    assert "No briefs for this series" in json.dumps(mine)
    kind, theirs = run(world, answers.card_action(card_id, "refresh", ID("karthi"), "Karthi", out))
    assert "No briefs for this series" not in json.dumps(theirs)
    kind, said = run(world, answers.card_action(card_id, "no_briefs", ID("karthi"), "Karthi", out))
    assert kind == "message" and "Only Prince" in said and ms.opted_out(k.conn) == set()
    kind, card = run(world, answers.card_action(card_id, "no_briefs", ID("prince"), "Prince", out))
    assert ms.opted_out(k.conn) == {first["series"]} and "turned off by Prince" in json.dumps(card)
    assert sent.updates and "turned off by Prince" in json.dumps(sent.updates[-1][1].attachments[0].content)
    at(world, briefs, start_of(nxt) - timedelta(minutes=15))
    assert len(posted_in(sent, nxt["chat_id"])) == 1                              # only the first one


def test_briefs_off_means_none(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter, "[briefs]\non = false")
    m = meeting(world["k"], "Budget review")
    at(world, briefs, start_of(m) - timedelta(minutes=15))
    assert sent.log == []


@pytest.mark.parametrize("subject", ["Budget review"])
def test_a_failed_send_is_tried_again_at_the_next_tick(world, tmp_path, meter, subject):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, subject)

    class Down(To):
        async def post(self, activity):
            raise RuntimeError("Teams is down")
    answers.out_to = lambda run_, conversation: Down(conversation, sent)
    at(world, briefs, start_of(m) - timedelta(minutes=15))
    assert ms.brief(k.conn, bf.brief_key(m)) is None and not cs.of_kind(k.conn, "brief")
    answers.out_to = lambda run_, conversation: To(conversation, sent)
    at(world, briefs, start_of(m) - timedelta(minutes=14))
    assert len(posted_in(sent, m["chat_id"])) == 1


def test_the_brief_test_routes_seed_try_and_unseed_without_posting(world, tmp_path, meter):
    import httpx
    from fastapi import FastAPI
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    web = FastAPI()
    bf.register_sim_routes(web, answers)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web), base_url="http://max") as c:
            made = (await c.post("/briefs/seed", json={
                "plans": [{"title": "Launch plan", "place": "New model check-in", "owner": "Prince",
                           "tasks": [{"title": "Price list", "owner": "Praga", "due": "2026-12-01"}]}],
                "decisions": [{"place": "Product Planning > Pricing", "words": "go up 5%", "topic": "memory price",
                               "what": "Memory prices go up 5%"}]})).json()
            got = (await c.post("/briefs/try", json={"subject": "New model check-in",
                                                      "after": "2026-11-28T00:00:00Z"})).json()
            early = (await c.post("/briefs/try", json={"subject": "New model check-in", "after": "2026-11-28T00:00:00Z",
                                                        "now": "2026-11-30T00:40:00Z"})).json()
            private = (await c.post("/briefs/try", json={"subject": "Thermal test walkthrough"})).json()
            await c.post("/briefs/unseed", json=made)
            return made, got, early, private
    made, got, early, private = run(world, go())
    assert len(made.get("plans") or []) == 1 and len(made["decisions"]) == 1, made
    assert got["skip"] is None and any("Price list" in t for t in got["brief"]["tasks"]) and got["card_kb"] < 20
    assert early["skip"] == "too_early" and private["skip"] == "not_teams"
    assert sent.log == [] and ms.brief(k.conn, bf.brief_key(meeting(k, "New model check-in", "2026-11-28"))) is None
    assert ps.decisions(k.conn, {place(k, "Product Planning > Pricing")["key"]}) == []


# ---------------------------------------------------------------- the weekly digest's "Coming up" (Step 9e)

def test_digest_lists_only_meetings_everyone_in_the_channel_is_invited_to():
    from zoneinfo import ZoneInfo

    from max.plans import digest as dg
    team = {"p", "k", "r"}

    def row(subject, people, start="2026-12-01T02:00:00Z", **kw):
        return {"subject": subject, "start_at": start, "people": [{"aad": a} for a in people], "deleted": 0,
                "cancelled": 0, "sensitivity": "normal", "all_day": 0, **kw}
    rows = [row("Budget review", ["p", "k"]), row("Team review", ["p", "k", "r", "omar"]), row("Solo block", ["p"]),
            row("Cancelled", ["p", "k"], cancelled=1), row("Secret", ["p", "k"], sensitivity="private"),
            row("Guest", ["p", ""]), row("Later", ["p", "k"], start="2026-12-20T00:00:00Z")]
    got = dg.team_meetings(rows, team, start="2026-11-30T00:00:00Z", end="2026-12-07T00:00:00Z")
    assert [m["subject"] for m in got] == ["Team review"]    # Budget review: r isn't invited, so r never hears of it
    assert dg.meeting_line(got[0], ZoneInfo("Asia/Tokyo")) == "🗓️ **Team review** · Tue 1 Dec 11:00"
    assert dg.count_line({"decided": [], "done": [], "late": [], "coming": [1], "meetings": got}).endswith(
        "2 coming up")


def test_the_weekly_digest_shows_the_teams_meetings_with_their_own_cap(world, tmp_path, meter):
    from zoneinfo import ZoneInfo

    from max.agent import sweeps
    answers, briefs, sent, _ = setup(world, tmp_path, meter, "[digest]\nitems_per_section = 2")
    k = world["k"]
    general = place(k, "Product Planning > General")
    channels = [p for p in kn.places(k.conn) if p["kind"] == "channel" and p["team_id"] == general["team_id"]
                and set(general["members"]) <= set(p["members"])]
    card = sweeps.digest_card(k.conn, answers.limits.get(), "Product Planning", channels, set(general["members"]),
                              START, ZoneInfo("Asia/Tokyo"))
    text = json.dumps(card, ensure_ascii=False)
    from max.plans import digest as dg
    shown = dg.team_meetings(ms.between(k.conn, "2026-11-27T00:00:00Z", "2026-12-04T00:00:00Z"),
                             set(general["members"]), start="2026-11-27T00:00:00Z", end="2026-12-04T00:00:00Z")
    n = len(shown)                  # the whole-team review from the world (+ any a test in this file booked)
    assert n >= 1 and shown[0]["subject"] == "Planning monthly review"
    assert "Planning monthly review" in text and f"{n} coming up" in text
    if n > 2:
        assert f"+{n - 2} more" in text                                                  # cap 2
    for never in ("Pricing weekly", "Budget review", "Thermal test", "New model check-in", "Northwind",
                  "Launch post review", "Board preparation"):
        assert never not in text, never      # someone in the channel isn't invited; cancelled; one person's own
