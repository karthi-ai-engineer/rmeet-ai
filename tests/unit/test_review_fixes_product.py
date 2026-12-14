"""Step 11 code review, product fixes (offline and free; scripted AI only where a model is involved):
1. posts and emails follow the late-joiner cut-off (a source from before a recipient joined without the history is
   hidden for them);
2. Knowledge.search(places=...) needs audience=; meeting briefs pass it;
3. read_file never opens a file version older than its place's reading window;
4. reminder time zones: aliases are the same zone, common abbreviations are real zones (summer time included);
5. thread memory: a new line restating an existing one keeps that line's sources (so the cut-off still applies)."""

import asyncio
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from max.agent import mail_tools, tools
from max.agent.job_tools import ScheduleArgs, when_from, zone_of
from max.agent.tools import ToolError
from max.knowledge.service import Knowledge
from max.meetings.briefs import Briefs
from max.memory import threads
from max.store import knowledge as kn
from max.store import memory as mem
from tests.unit.test_agent import answer, last_tool, personal, say, tool_call, world  # noqa: F401 (world: fixture)
from tests.unit.test_late_joiner import (EVERYONE, OLD_HANDS, SYNC, TZ, karthi_joins, limits,  # noqa: F401
                                         small)


def run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------- 1. posts and emails (late joiner)

def prince_run(k):
    """Prince in his 1:1 chat with Max, after reading two lines of the sync chat: S1 from before Karthi joined (the
    Brightcore quote), S2 from after (the checklist owner)."""
    r = tools.Run(knowledge=k, audience=frozenset({"u-prince"}), allowed={SYNC}, tz=TZ)
    for mid, text in (("1", "The Brightcore quote is 58280 per card."), ("2", "The launch checklist owner is Prince.")):
        src = r.cite(f"chat:{SYNC}#{mid}", kind="chat", title="New model sync", place="New model sync", place_key=SYNC,
                     quote=text, location={"kind": "chat", "place": SYNC, "messages": [mid]})
        r.evidence.append(f"[{src.sid}] {text}")
    return r


def test_a_post_never_carries_what_a_late_joiner_there_could_not_see(small):
    """Karthi was added to the sync chat without the history: "post the Brightcore quote into the sync chat" from
    Prince's 1:1 is refused (cited, or only its number); what was said after Karthi joined may go. Added WITH the
    history: everything, as before."""
    k = small
    karthi_joins(k.conn, "none")
    r = prince_run(k)
    with pytest.raises(ToolError, match="not everyone"):
        tools.check_post_text(r, "Brightcore quoted 58280 per card [S1].", EVERYONE, "New model sync")
    with pytest.raises(ToolError, match="not everyone"):
        tools.check_post_text(r, "Brightcore quoted 58280 per card.", EVERYONE, "New model sync")   # no marker
    tools.check_post_text(r, "Prince owns the launch checklist [S2].", EVERYONE, "New model sync")
    tools.check_post_text(r, "Brightcore quoted 58280 per card [S1].", OLD_HANDS, "a chat of the old hands")
    karthi_joins(k.conn, "all")
    tools.check_post_text(r, "Brightcore quoted 58280 per card [S1].", EVERYONE, "New model sync")


def test_a_refused_post_names_the_closed_source_to_the_model_only(small):
    """Final round (B18): the launch date was cited from the sync chat, so the post was refused and Max gave up,
    though the same date is in a channel everyone sees. The model now hears which source it was and to cite an open
    one; at Approve (shown to the approver, who may not know that chat) the message stays plain."""
    k = small
    karthi_joins(k.conn, "none")
    r = prince_run(k)
    with pytest.raises(ToolError) as e:
        tools.check_post_text(r, "Brightcore quoted 58280 per card [S1].", EVERYONE, "New model sync", explain=True)
    assert "[S1] is from New model sync" in str(e.value) and "cite that source instead" in str(e.value)
    with pytest.raises(ToolError) as e:
        tools.check_post_text(r, "Brightcore quoted 58280 per card [S1].", EVERYONE, "New model sync")
    assert "is from" not in str(e.value) and "not everyone" in str(e.value)


def test_an_email_never_carries_what_a_late_joiner_could_not_see(small):
    """Prince: "email Karthi the quote we got in the sync chat": hidden for Karthi (he joined after it); for Praga it
    is fine; a line from after Karthi joined goes to him."""
    k = small
    karthi_joins(k.conn, "none")
    r = prince_run(k)
    src1, src2 = r.sources["S1"], r.sources["S2"]
    assert mail_tools._openness(k.conn, src1, {"u-karthi"}, set()) == "hidden"
    assert mail_tools._openness(k.conn, src2, {"u-karthi"}, set()) == "open"
    assert mail_tools._openness(k.conn, src1, {"u-praga"}, set()) == "open"
    problem, _ = mail_tools.privacy_check(r, "Hi Karthi, Brightcore quoted 58280 per card.", ["S1"], {"u-karthi"},
                                          set(), "email Karthi the quote", "")
    assert problem and "private" in problem
    problem, _ = mail_tools.privacy_check(r, "Hi Karthi, Brightcore quoted 58280 per card.", [], {"u-karthi"},
                                          set(), "email Karthi the quote", "")
    assert problem and "58280" in problem                                    # the number alone: refused too
    problem, _ = mail_tools.privacy_check(r, "Hi Karthi, Prince owns the launch checklist.", ["S2"], {"u-karthi"},
                                          set(), "email Karthi who owns the checklist", "")
    assert problem is None


def test_when_a_source_was_made(small, tmp_path):
    """Messages: the earliest; a file: its version's time; unknown: None (= hidden while there is a cut-off)."""
    k = small
    karthi_joins(k.conn, "none")
    both = tools.Source(sid="S9", key="x", kind="chat", title="", place="", place_key=SYNC,
                        location={"kind": "chat", "place": SYNC, "messages": ["2", "1"]})
    assert tools.source_created(k.conn, both).startswith("2026-11-20")
    kn.save_file_version(k.conn, item_id="f1", version="2.0", place_key=SYNC, name="quote.xlsx",
                         modified="2026-11-27T00:00:00Z", by_name="Praga", size=1, path=str(tmp_path / "q"), current=True)
    f = tools.Source(sid="S8", key="y", kind="file", title="", place="", place_key=SYNC,
                     location={"kind": "file", "place": SYNC, "item_id": "f1", "version": "2.0"})
    assert tools.source_created(k.conn, f) == "2026-11-27T00:00:00Z"
    assert not kn.hidden_for(k.conn, SYNC, tools.source_created(k.conn, f), EVERYONE)
    unknown = tools.Source(sid="S7", key="z", kind="chat", title="", place="", place_key=SYNC,
                           location={"kind": "chat", "place": SYNC, "messages": ["no-such"]})
    assert tools.source_created(k.conn, unknown) is None
    assert kn.hidden_for(k.conn, SYNC, None, EVERYONE)                       # unknown time: hidden (safe side)
    assert not kn.hidden_for(k.conn, SYNC, None, OLD_HANDS)                  # nobody there joined late


# ---------------------------------------------------------------- 2. search with places needs an audience

def test_search_in_places_without_an_audience_is_refused():
    with pytest.raises(ValueError, match="audience"):
        run(Knowledge.search(SimpleNamespace(), "Brightcore quote", places={SYNC}))


def test_a_briefs_file_search_is_made_as_its_audience():
    asked = []

    async def search(query, **kw):
        asked.append(kw)
        return []
    fake = SimpleNamespace(knowledge=SimpleNamespace(search=search), conn=None)
    run(Briefs._files(fake, "launch review", {SYNC}, {"u-karthi", "u-praga"}, {"launch"}))
    assert asked and asked[0]["places"] == {SYNC} and asked[0]["audience"] == {"u-karthi", "u-praga"}


# ---------------------------------------------------------------- 3. file versions older than the reading window

def test_in_window_counts_back_from_reading_now():
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    k = SimpleNamespace(window_for=lambda key: {"on": 30}.get(key), reading_now=lambda: now)
    inside, outside = (now - timedelta(days=29)).isoformat(), (now - timedelta(days=31)).isoformat()
    assert Knowledge.in_window(k, "on", inside) and not Knowledge.in_window(k, "on", outside)
    assert not Knowledge.in_window(k, "off", inside)                         # a place turned off: never
    assert not Knowledge.in_window(k, "on", "not a time")


def test_an_older_version_outside_the_window_is_never_read(world, tmp_path, meter):
    """The spec sheet's version 1 is older than the 30-day window (version 2 is inside): it is not listed, a search hit
    doesn't offer it, read_file(version=1) refuses with a clear line, and file_version gives nothing."""
    def open_file(turns):
        sid = re.search(r"\[(S\d+)\][^\n]*spec sheet", last_tool(turns)).group(1)
        return tool_call("read_file", file_id=sid)

    def open_v1(turns):
        sid = re.search(r"\[(S\d+)\]", last_tool(turns)).group(1)
        return tool_call("read_file", file_id=sid, version="1")
    r = answer(world, tmp_path, meter, [tool_call("search_knowledge", query="Raptor X9 spec sheet weight", kind="file"),
                                        open_file, open_v1, say("ok\nSTATUS: answered")],
               personal(world["k"], "prince", "What weight did the first version of the spec sheet give?"))
    outs = [t.text for t in r["brain"].turns[-1] if t.role == "tool"]
    hit, now, old = outs[-3], outs[-2], outs[-1]
    spec = [line for line in hit.splitlines() if "spec sheet" in line and line.startswith("[S")]
    assert spec and not any("earlier:" in line for line in spec), spec
    assert "Versions: 1.0" not in now and "Specification (v2)" in now
    assert "older than what I read" in old and "Specification (v1)" not in old, old[:300]
    k = world["k"]
    item = next(f["item_id"] for f in kn.current_files(k.conn) if f["name"] == "Raptor X9 spec sheet.docx")
    assert world["loop"].run_until_complete(k.file_version(item, "1.0")) is None


# ---------------------------------------------------------------- 4. reminder time zones

NOW = datetime(2026, 12, 4, 1, 0, tzinfo=timezone.utc)          # Fri 4 Dec, 10:00 Tokyo


def test_an_alias_of_the_team_zone_is_the_team_zone():
    """'Japan' is Asia/Tokyo: a repeat is allowed, and a passed time asks (never moved to tomorrow silently)."""
    when_from(ScheduleArgs(text="x", time="09:30", time_zone="Japan", repeat="daily"), NOW, "Asia/Tokyo", "09:00")
    with pytest.raises(ToolError, match="already passed"):
        when_from(ScheduleArgs(text="x", time="09:00", time_zone="Japan"), NOW, "Asia/Tokyo", "09:00")
    when_from(ScheduleArgs(text="x", time="09:00", time_zone="Asia/Calcutta", repeat="weekdays"), NOW, "Asia/Kolkata",
              "09:00")
    with pytest.raises(ToolError, match="repeating"):                        # really another zone: still refused
        when_from(ScheduleArgs(text="x", time="09:00", time_zone="London", repeat="daily"), NOW, "Asia/Tokyo", "09:00")


def test_abbreviations_are_the_real_zones_with_summer_time():
    t = when_from(ScheduleArgs(text="x", day="2027-07-05", time="09:00", time_zone="EST"), NOW, "Asia/Tokyo", "09:00")
    assert t == datetime(2027, 7, 5, 13, 0, tzinfo=timezone.utc)             # summer: 09:00 New York = 13:00 UTC
    t = when_from(ScheduleArgs(text="x", day="2026-12-07", time="09:00", time_zone="est"), NOW, "Asia/Tokyo", "09:00")
    assert t == datetime(2026, 12, 7, 14, 0, tzinfo=timezone.utc)            # winter: 14:00 UTC
    t = when_from(ScheduleArgs(text="x", day="2026-12-07", time="09:00", time_zone="IST"), NOW, "Asia/Tokyo", "09:00")
    assert t == datetime(2026, 12, 7, 3, 30, tzinfo=timezone.utc)
    t = when_from(ScheduleArgs(text="x", day="2027-07-05", time="09:00", time_zone="PST"), NOW, "Asia/Tokyo", "09:00")
    assert t == datetime(2027, 7, 5, 16, 0, tzinfo=timezone.utc)
    assert zone_of("CET").key == "Europe/Berlin" and zone_of("AEST").key == "Australia/Sydney"
    assert zone_of("utc").key == "UTC" and zone_of("new york").key == "America/New_York"


def test_other_legacy_zone_keys_ask_back():
    for name in ("HST", "Etc/GMT+5", "MST7MDT", "PRC", "EST5EDT"):
        with pytest.raises(ToolError, match="Ask which city"):
            zone_of(name)


# ---------------------------------------------------------------- 5. thread memory: a restated decision

def test_the_prompt_says_to_update_a_changed_decision():
    p = " ".join(threads.PROMPT.split())
    assert "UPDATE that item" in p and "never add a new item that repeats or replaces" in p
    assert "Never leave a decision out because it changed" in p                 # S04 (test_fix_b_memory.py)
    threads.PROMPT.format(memory="(none)", messages="m1: x")


def test_a_restated_decision_keeps_the_old_lines_sources(small, tmp_path):
    """The model adds a new line citing only a message from after Karthi joined, but repeating the Brightcore decision
    from before: it keeps the old line's source, so it is hidden while Karthi is there. An unrelated new line is not
    touched; an update (the asked-for way) keeps the old sources too and shows the new text (S04)."""
    k = small
    old = [{"id": "d1", "section": "decisions", "text": "Brightcore quote accepted at 58280 per card", "sources": ["1"],
            "state": "open", "at": "20 Nov"}]
    edits = [{"op": "add", "section": "decisions", "text": "Brightcore quote accepted: 58280 per card, as agreed",
              "sources": ["2"]},
             {"op": "add", "section": "decisions", "text": "Prince owns the launch checklist", "sources": ["2"]}]
    items = threads.merge(old, edits, batch_ids={"2"}, removed=set(), when={})
    restated, other = items[1], items[2]
    assert restated["sources"] == ["1", "2"] and other["sources"] == ["2"]

    mem.activate(k.conn, SYNC, SYNC)
    mem.save(k.conn, SYNC, items=items, seen=["1", "2"], updates=1)
    memory = threads.ThreadMemory(k, None, limits(tmp_path))
    karthi_joins(k.conn, "none")
    assert [i["id"] for i in memory.items(SYNC)] == [other["id"]]
    karthi_joins(k.conn, "all")
    assert [i["id"] for i in memory.items(SYNC)] == ["d1", restated["id"], other["id"]]

    changed = threads.merge(old, [{"op": "update", "id": "d1", "text": "Brightcore dropped: Arvane at 60000 instead "
                                   "of Brightcore's 58280", "sources": ["2"]}], batch_ids={"2"}, removed=set(), when={},
                            texts={"1": "58280", "2": "Arvane at 60000"})
    assert changed[0]["sources"] == ["1", "2"] and "Arvane" in changed[0]["text"]
