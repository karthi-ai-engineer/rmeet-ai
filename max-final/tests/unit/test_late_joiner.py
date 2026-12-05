"""People added to a group chat later WITHOUT the chat history (Step 11, open question 4; the Step 7 gap), offline and
free. Agreed rule (Karthi, 4 Dec 2026): while someone is in the audience who could not see a message (it is from
before their visible-history start), nothing derived from it is used: not the message, not its search piece, not
summary lines, not facts whose sources are only such messages. Added WITH the history: everything, as before.

Teams' contract: a chat member (Graph aadUserConversationMember) has visibleHistoryStartDateTime
(0001-01-01T00:00:00Z = all of the history; else the moment from which they see the messages)."""

import asyncio
from datetime import date
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import httpx
import pytest

from limits import LimitsStore
from max.agent import tools
from max.agent.intake import Incoming, recent_messages
from max.knowledge import index
from max.knowledge.search import search
from max.memory.facts import FactsMemory
from max.memory.threads import ThreadMemory
from max.store import connect, put_raw
from max.store import knowledge as kn
from max.store import memory as mem
from teams_sim.cloud import bot_connector
from teams_sim.cloud.bot_connector import guid
from tests import world_copy

TZ = ZoneInfo("Asia/Tokyo")
SYNC = "chat:19:sync@thread.v2"                      # a group chat
DM = "chat:19:karthi-max@unq.gbl.spaces"             # Karthi's 1:1 chat with Max
TEAM = "channel:team-1/19:general@thread.tacv2"
NAMES = {"u-praga": "Praga", "u-prince": "Prince", "u-karthi": "Karthi"}
EVERYONE = {"u-praga", "u-prince", "u-karthi"}
OLD_HANDS = {"u-praga", "u-prince"}
JOINED = "2026-11-25T00:00:00Z"                      # Karthi was added to the sync chat then, without the history
ALL = "0001-01-01T00:00:00Z"


def run(coro):
    return asyncio.run(coro)


def say(conn, place, mid, text, who, at):
    put_raw(conn, "message", f"{place}#{mid}", {"id": mid, "createdDateTime": at, "body": {"content": text},
                                                "from": {"user": {"id": who, "displayName": NAMES[who]}}})


def limits(tmp_path):
    (tmp_path / "limits.toml").write_text("[memory]\nsummary_max_tokens = 1000\n", encoding="utf-8")
    return LimitsStore(user_file=tmp_path / "limits.toml")


@pytest.fixture
def small(tmp_path):
    """Praga, Prince and Karthi in the sync chat (Karthi added on 25 Nov), all three in the channel, Karthi's 1:1.
    Before 25 Nov: Praga's GPU duty and the Brightcore quote; after: the launch checklist owner."""
    conn = connect(tmp_path / "max.db")
    kn.upsert_place(conn, key=SYNC, kind="chat", graph_id="19:sync@thread.v2", name="New model sync",
                    members=sorted(EVERYONE), chat_type="group")
    kn.upsert_place(conn, key=TEAM, kind="channel", graph_id="19:general@thread.tacv2", name="Planning > General",
                    members=sorted(EVERYONE), team_id="team-1")
    kn.upsert_place(conn, key=DM, kind="chat", graph_id="19:karthi-max@unq.gbl.spaces", name="Karthi (1:1)",
                    members=["u-karthi"], chat_type="oneOnOne")
    say(conn, SYNC, "1", "I handle the GPU suppliers. The Brightcore quote is 58280 per card.", "u-praga",
        "2026-11-20T01:00:00Z")
    say(conn, SYNC, "2", "The launch checklist owner is Prince from now on.", "u-prince", "2026-11-26T01:00:00Z")
    say(conn, TEAM, "3", "The warranty review moved to Friday.", "u-praga", "2026-11-20T02:00:00Z")
    run(index.refresh(conn, tz=TZ, gap_min=45))
    k = SimpleNamespace(conn=conn, tz=TZ, names=dict(NAMES))
    return k


def karthi_joins(conn, history: str) -> None:
    """What Max stores when he reads the chat's members from Graph."""
    kn.set_member_since(conn, SYNC, kn.history_starts(
        [{"userId": "u-praga", "visibleHistoryStartDateTime": ALL},
         {"userId": "u-prince", "visibleHistoryStartDateTime": ALL},
         {"userId": "u-karthi", "visibleHistoryStartDateTime": JOINED if history == "none" else ALL}]))


def karthi_leaves(conn) -> None:
    kn.set_members(conn, SYNC, sorted(OLD_HANDS))
    kn.set_member_since(conn, SYNC, kn.history_starts(
        [{"userId": "u-praga", "visibleHistoryStartDateTime": ALL},
         {"userId": "u-prince", "visibleHistoryStartDateTime": ALL}]))


async def found(conn, question, audience=None, user=None):
    places = kn.places_for_audience(conn, audience) if audience is not None else None
    hits = await search(conn, question, user, places=places, audience=audience)
    return [h["piece"]["text"] for h in hits]


def summary_and_fact(k, tmp_path):
    """The sync chat's thread memory (one line from before Karthi joined, one after) and Praga's GPU fact (said only
    in the sync chat, before)."""
    mem.activate(k.conn, SYNC, SYNC)
    mem.save(k.conn, SYNC, items=[
        {"id": "k1", "section": "key_facts", "text": "Brightcore quoted 58280 per card", "sources": ["1"],
         "state": "open", "at": "20 Nov"},
        {"id": "d2", "section": "decisions", "text": "Prince owns the launch checklist", "sources": ["2"],
         "state": "open", "at": "26 Nov"}], seen=["1", "2"], updates=1)
    fid = mem.add_fact(k.conn, person="u-praga", person_name="Praga", kind="handles", subject="GPU suppliers",
                       value="handles the GPU suppliers", confidence="high", one_off=False,
                       valid_from="2026-11-20T01:00:00Z")
    mem.add_source(k.conn, fid, message_key=f"{SYNC}#1", place_key=SYNC, quote="I handle the GPU suppliers",
                   said_by="u-praga", said_by_name="Praga", said_at="2026-11-20T01:00:00Z",
                   value="handles the GPU suppliers", subject="GPU suppliers")
    lim = limits(tmp_path)
    return ThreadMemory(k, None, lim), FactsMemory(k, None, lim), fid


def chat_question(text="what's new?"):
    return Incoming(id="q", text=text, conversation_id="19:sync@thread.v2", conversation_type="groupChat",
                    asker_id="u-prince", asker_name="Prince")


def recent(k, audience):
    return [m["id"] for m in recent_messages(k.conn, chat_question(), SYNC, 20, TZ, 10**9, audience=audience)]


# ---------------------------------------------------------------- the rule, on a small world

def test_late_joiner_sees_no_earlier_memory(small, tmp_path):
    """Karthi added without the history: in the chat (he is in the audience) the earlier piece, summary line, fact and
    history line are not used; in Praga's and Prince's company alone they are. Karthi removed: all back."""
    k = small
    threads, facts, fid = summary_and_fact(k, tmp_path)
    karthi_joins(k.conn, "none")
    assert kn.history_cutoff(k.conn, SYNC, EVERYONE) is not None

    # search: the old piece is gone for everyone-with-Karthi, also for Karthi alone (his 1:1 with Max)
    assert not any("Brightcore" in t for t in run(found(k.conn, "Brightcore quote", EVERYONE)))
    assert not any("Brightcore" in t for t in run(found(k.conn, "Brightcore quote", user="u-karthi")))
    assert any("checklist" in t for t in run(found(k.conn, "launch checklist owner", EVERYONE)))
    assert any("Brightcore" in t for t in run(found(k.conn, "Brightcore quote", OLD_HANDS)))
    assert any("Brightcore" in t for t in run(found(k.conn, "Brightcore quote", user="u-praga")))

    # summary lines: only the one from after he joined (the stored summary itself keeps both)
    assert [i["id"] for i in threads.items(SYNC)] == ["d2"]
    assert "Brightcore" not in threads.render(SYNC)
    assert [i["id"] for i in mem.thread(k.conn, SYNC)["items"]] == ["k1", "d2"]

    # facts learned only from earlier messages: not for an audience with Karthi
    assert facts.usable(EVERYONE) == []
    assert facts.usable({"u-karthi"}) == []
    assert [f["id"] for f in facts.usable(OLD_HANDS)] == [fid]

    # the conversation so far (intake): only from his join on
    assert recent(k, sorted(EVERYONE)) == ["2"]
    assert recent(k, []) == ["2"]                    # audience unknown: the place's members count (Karthi too)
    assert recent(k, sorted(OLD_HANDS)) == ["1", "2"]

    # Karthi leaves: everything is used again
    karthi_leaves(k.conn)
    assert any("Brightcore" in t for t in run(found(k.conn, "Brightcore quote", OLD_HANDS)))
    assert [i["id"] for i in threads.items(SYNC)] == ["k1", "d2"]
    assert [f["id"] for f in facts.usable(OLD_HANDS)] == [fid]
    assert recent(k, []) == ["1", "2"]


def test_late_joiner_with_history_sees_all(small, tmp_path):
    """Added WITH the history ("all"): nothing changes, as before Step 11."""
    k = small
    threads, facts, fid = summary_and_fact(k, tmp_path)
    karthi_joins(k.conn, "all")
    assert kn.place(k.conn, SYNC)["member_since"] == {}
    assert kn.history_cutoff(k.conn, SYNC, EVERYONE) is None
    assert any("Brightcore" in t for t in run(found(k.conn, "Brightcore quote", EVERYONE)))
    assert [i["id"] for i in threads.items(SYNC)] == ["k1", "d2"]
    assert [f["id"] for f in facts.usable(EVERYONE)] == [fid]
    assert recent(k, sorted(EVERYONE)) == ["1", "2"]


def test_one_to_one_and_channels_unchanged(small, tmp_path):
    """A late joiner in one group chat changes nothing in channels or 1:1 chats (no cut-off there)."""
    k = small
    karthi_joins(k.conn, "none")
    assert kn.history_cutoffs(k.conn, {TEAM, DM, SYNC}, EVERYONE) == {SYNC: kn.history_starts(
        [{"userId": "u-karthi", "visibleHistoryStartDateTime": JOINED}])["u-karthi"]}
    assert any("warranty" in t for t in run(found(k.conn, "warranty review", EVERYONE)))
    assert any("warranty" in t for t in run(found(k.conn, "warranty review", user="u-karthi")))
    # a fact said in the channel (before 25 Nov too) is still usable with Karthi there
    fid = mem.add_fact(k.conn, person="u-praga", person_name="Praga", kind="handles", subject="warranty review",
                       value="handles the warranty review", confidence="high", one_off=False,
                       valid_from="2026-11-20T02:00:00Z")
    mem.add_source(k.conn, fid, message_key=f"{TEAM}#3", place_key=TEAM, quote="The warranty review moved",
                   said_by="u-praga", said_by_name="Praga", said_at="2026-11-20T02:00:00Z")
    assert [f["id"] for f in FactsMemory(k, None, limits(tmp_path)).usable(EVERYONE)] == [fid]
    # channel history lines and the 1:1 chat: as before
    inc = Incoming(id="q", text="?", conversation_id="19:general@thread.tacv2;messageid=3",
                   conversation_type="channel", asker_id="u-karthi", asker_name="Karthi", team_id="team-1",
                   channel_id="19:general@thread.tacv2", thread_root="3")
    say(k.conn, TEAM, "4", "Thanks, noted.", "u-prince", "2026-11-20T02:05:00Z")
    put_raw(k.conn, "message", f"{TEAM}#4", {**kn.messages_in(k.conn, TEAM)[-1], "replyToId": "3"})
    assert [m["id"] for m in recent_messages(k.conn, inc, TEAM, 20, TZ, 45, audience=sorted(EVERYONE))] == ["3", "4"]
    assert kn.history_cutoff(k.conn, DM, {"u-karthi"}) is None


def test_a_conversation_spanning_the_join_goes_whole(small):
    """A chat piece with messages from before and after the join (no quiet gap) is left out whole: its later lines
    may answer the earlier ones."""
    k = small
    say(k.conn, SYNC, "5", "Brightcore can also ship the X9 fans.", "u-praga", "2026-11-24T23:50:00Z")
    say(k.conn, SYNC, "6", "Good, the X9 fans from Brightcore then.", "u-prince", "2026-11-25T00:05:00Z")
    run(index.refresh(k.conn, tz=TZ, gap_min=45))
    karthi_joins(k.conn, "none")
    assert not any("fans" in t for t in run(found(k.conn, "X9 fans", EVERYONE)))
    assert any("fans" in t for t in run(found(k.conn, "X9 fans", OLD_HANDS)))


def test_history_starts_from_graph():
    """Graph's member list -> only members with a later start; an unreadable time hides everything (safe side)."""
    got = kn.history_starts([{"userId": "a", "visibleHistoryStartDateTime": ALL},
                             {"userId": "b", "visibleHistoryStartDateTime": "2026-11-25T09:00:00+09:00"},
                             {"userId": "c"}, {"userId": "d", "visibleHistoryStartDateTime": "soon"},
                             {"visibleHistoryStartDateTime": JOINED}])
    assert set(got) == {"b", "d"}
    assert kn.before_cutoff("2026-11-24T23:59:59Z", got["b"]) and not kn.before_cutoff("2026-11-25T00:00:00Z", got["b"])
    assert kn.before_cutoff("2099-01-01T00:00:00Z", got["d"])
    assert not kn.before_cutoff("2000-01-01T00:00:00Z", None)


# ---------------------------------------------------------------- end to end: the simulator's route, Graph, Max's tools

@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """The simulated world after Max's first full read: a copy of master A (tests/world_copy.py)."""
    tmp = tmp_path_factory.mktemp("late")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TEAMS_SIM_TODAY", "2026-11-27")
        mp.setenv("LIMITS_FILE", str(tmp / "limits.toml"))
        world_copy.quick_readers(mp)
        w = world_copy.open_a(tmp)
        yield w
        w["loop"].close()


def sim_post(w, url, body):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=w["sim"]), base_url="http://sim") as c:
            return await c.post(url, json=body)
    return w["loop"].run_until_complete(go())


def test_chat_members_route_contract(world):
    """POST /api/chats/{chat}/members: a member adds (history all|none) or removes someone; Graph shows
    visibleHistoryStartDateTime; group chats only; Max can't be added or removed; only a member may do it."""
    r = sim_post(world, "/api/chats/sync/members", {"as": "prince", "person": "karthi", "action": "add", "history": "none"})
    assert r.status_code == 200 and r.json()["changed"] is True and "karthi" in r.json()["members"]
    since = r.json()["since"]["karthi"]
    graph = world["k"].graph

    async def members():
        return [m async for m in graph.all("/chats/19:sync@thread.v2/members")]
    got = {m["userId"]: m["visibleHistoryStartDateTime"] for m in world["loop"].run_until_complete(members())}
    assert got[guid("user", "karthi")] == since and got[guid("user", "praga")] == ALL
    assert sim_post(world, "/api/chats/sync/members",
                    {"as": "prince", "person": "karthi", "action": "add"}).json()["changed"] is False
    r = sim_post(world, "/api/chats/sync/members", {"as": "prince", "person": "karthi", "action": "remove"})
    assert r.json()["changed"] is True and "karthi" not in r.json()["members"] and r.json()["since"] == {}
    # with the history: Graph says all of it
    sim_post(world, "/api/chats/sync/members", {"as": "praga", "person": "karthi", "action": "add", "history": "all"})
    got = {m["userId"]: m["visibleHistoryStartDateTime"] for m in world["loop"].run_until_complete(members())}
    assert got[guid("user", "karthi")] == ALL
    sim_post(world, "/api/chats/sync/members", {"as": "praga", "person": "karthi", "action": "remove"})
    # refused
    assert sim_post(world, "/api/chats/prince-rachitaa/members",
                    {"as": "prince", "person": "karthi", "action": "add"}).status_code == 400   # a 1:1 chat
    assert sim_post(world, "/api/chats/sync/members",
                    {"as": "prince", "person": "max", "action": "remove"}).status_code == 400
    assert sim_post(world, "/api/chats/sync/members",
                    {"as": "karthi", "person": "omar", "action": "add"}).status_code == 403     # not a member
    assert sim_post(world, "/api/chats/nope/members",
                    {"as": "prince", "person": "karthi", "action": "add"}).status_code == 404
    assert sim_post(world, "/api/chats/sync/members",
                    {"as": "prince", "person": "karthi", "action": "add", "history": "some"}).status_code == 422


def test_chat_member_event_is_a_conversation_update_in_the_chat(world):
    """How Teams tells Max: conversationUpdate in the group chat, membersAdded / membersRemoved."""
    e = bot_connector.build_chat_member_event(world["sim"].state.conn, "sync", "karthi", True, "prince", "http://sim")
    assert e["type"] == "conversationUpdate" and e["conversation"]["conversationType"] == "groupChat"
    assert e["conversation"]["id"] == "19:sync@thread.v2"
    assert e["membersAdded"][0]["aadObjectId"] == guid("user", "karthi")


def test_late_joiner_end_to_end_through_graph(world):
    """Prince adds Karthi to the sync chat without the history: Max learns it from Graph (live members), and in the
    chat his search and list_recent leave out everything said before; after Karthi is removed, it is used again."""
    k = world["k"]
    conn = k.conn
    sync = next(p for p in kn.places(conn) if p["name"] == "New model sync")
    piece = conn.execute("SELECT text FROM pieces WHERE place_key = ? ORDER BY id LIMIT 1", (sync["key"],)).fetchone()
    assert piece is not None
    words = [w.strip(".,:;!?()\"'") for w in piece["text"].split("):", 1)[-1].split()]
    query = " ".join([w for w in words if len(w) > 5][:4])

    def ask(audience):
        run_ = tools.Run(knowledge=k, audience=frozenset(audience), allowed=kn.places_for_audience(conn, audience),
                         tz=k.tz, rerank=False, max_searches=5)
        hits = world["loop"].run_until_complete(tools.call(run_, "search_knowledge", {"query": query, "limit": 10}))
        from_sync = [s for s in run_.sources.values() if s.place_key == sync["key"]]
        recent_ = world["loop"].run_until_complete(tools.call(run_, "list_recent", {
            "place": "New model sync", "since": date(2026, 9, 1).isoformat()}))
        return hits, from_sync, recent_

    everyone = sorted(set(sync["members"]) | {guid("user", "karthi")})
    old_hands = sorted(sync["members"])
    _, before, recent_before = ask(old_hands)
    assert before and "No messages" not in recent_before.text

    sim_post(world, "/api/chats/sync/members", {"as": "prince", "person": "karthi", "action": "add", "history": "none"})
    try:
        assert sorted(world["loop"].run_until_complete(k.live_members(sync["key"]))) == everyone
        assert guid("user", "karthi") in kn.place(conn, sync["key"])["member_since"]
        _, during, recent_during = ask(everyone)
        assert during == [] and "No messages" in recent_during.text
        _, karthi_alone, _ = ask([guid("user", "karthi")])            # his 1:1 with Max: not there either
        assert karthi_alone == []
        _, others, _ = ask(old_hands)                                # without him: as before
        assert others
    finally:
        sim_post(world, "/api/chats/sync/members", {"as": "prince", "person": "karthi", "action": "remove"})
    assert sorted(world["loop"].run_until_complete(k.live_members(sync["key"]))) == old_hands
    assert kn.place(conn, sync["key"])["member_since"] == {}
    _, after, recent_after = ask(old_hands)
    assert after and "No messages" not in recent_after.text
