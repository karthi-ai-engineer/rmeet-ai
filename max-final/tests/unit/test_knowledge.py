"""The whole knowledge chain, offline: simulated Teams -> Graph -> Max reads -> pieces -> search.
Keyword search only here (no AI); Docling is replaced by quick text readers (its real runs are in tests/e2e)."""

import asyncio
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest
from docx import Document
from pypdf import PdfReader

from max.graph.client import Graph
from max.knowledge import extract, index, read
from max.knowledge.search import fts_query, search
from max.store import connect
from max.store import knowledge as kn
from teams_sim.cloud import store as sim_store
from teams_sim.cloud.bot_connector import guid
from teams_sim.server import create_app

TOKYO = ZoneInfo("Asia/Tokyo")
KEYWORD_FLOOR = 0.70  # measured 72% on 30 Nov 2026 with the strict scorer (keyword only, quick readers, no AI vision:
                      # charts and scans can't be found here). A guard against getting worse; the real measure is
                      # `run.py search-quality` with AI on
NOW = datetime(2026, 11, 27, 9, 30, tzinfo=timezone.utc)   # the pinned simulator day (conftest), afternoon in Tokyo


def user(pid):
    return guid("user", pid)


@pytest.fixture
def quick_readers(monkeypatch):
    """Word and PDF read with python-docx / pypdf (fast); the real Docling runs are tested in tests/e2e."""
    monkeypatch.setattr(extract, "read_docx", lambda p: [
        {"title": "text", "where": {"section": ""}, "text": "\n".join(x.text for x in Document(p).paragraphs)}])

    async def pdf(p, name, see):
        pages = [pg.extract_text() or "" for pg in PdfReader(p).pages]
        return [{"title": f"page {n}", "where": {"page": n}, "text": t} for n, t in enumerate(pages, 1) if t.strip()], "ok", "", 0
    monkeypatch.setattr(extract, "read_pdf", pdf)


@pytest.fixture
def world(tmp_path, quick_readers):
    sim = create_app(db_path=tmp_path / "sim.db", bot_url=None)
    graph = Graph("http://sim/graph/v1.0", transport=httpx.ASGITransport(app=sim))
    conn = connect(tmp_path / "max.db")

    async def build():
        r = await read.read_all(graph, conn, tmp_path / "files", window_days=30, now=NOW)
        return r, await index.refresh(conn, tz=TOKYO, gap_min=45)

    report, built = asyncio.run(build())
    return {"sim": sim, "graph": graph, "conn": conn, "report": report, "built": built, "tmp": tmp_path}


def find(w, question, pid):
    return asyncio.run(search(w["conn"], question, user(pid)))


def texts(hits):
    return " ".join(h["piece"]["text"] for h in hits)


def test_first_read_takes_everything_in_the_window(world):
    r = world["report"]
    assert r["places"] == 23                                     # 8 channels + group chat + 4 chats with Max + 10 meeting chats
    assert r["files"] >= 35 and r["messages"] > 600             # ~1,280 in all, about a third older than 30 days
    assert r["skipped_old"] > 0                                  # the oldest history is outside the 30 days
    assert kn.stats(world["conn"])["pieces"] > 500


def test_older_than_the_window_is_not_read(world):
    assert "18,500" not in texts(find(world, "Raptor X7 18,500 units first year", "prince"))  # posted ~40 days ago
    assert not any(f["name"] == "Supplier contacts.xlsx" for f in kn.current_files(world["conn"]))


def test_privacy_comes_first(world):
    assert "BLUEHERON" in texts(find(world, "BLUEHERON codename", "prince"))
    assert find(world, "BLUEHERON codename", "rachitaa") == []                       # not in the Budget channel
    assert "Hannah Weiss" in texts(find(world, "Hannah Weiss Northwind buyer", "rachitaa"))
    assert "Hannah Weiss" not in texts(find(world, "Hannah Weiss Northwind buyer", "praga"))  # not in Sales


def test_deleted_never_found_and_edited_only_new(world):
    for pid in ("prince", "praga", "rachitaa", "karthi"):
        assert "52,000" not in texts(find(world, "Brightcore 52,000 yen", pid))
    hits = find(world, "Northwind contact phone number", "rachitaa")
    assert "5555-0142" in texts(hits) and "5555-0124" not in texts(hits)


def test_numbers_match_however_they_are_written(world):
    hits = find(world, "32 GB price 16,900", "praga")
    top = hits[0]["piece"]
    assert top["location"]["name"] == "Parts prices.xlsx" and top["location"]["sheet"] == "Memory"


def test_pieces_carry_their_exact_place(world):
    hit = find(world, "launch moves GPU samples slipped", "prince")[0]["piece"]
    loc = hit["location"]
    assert loc["kind"] == "thread" and loc["place"].startswith("channel:") and loc["messages"]
    assert hit["title"].startswith("Product Planning > New models: thread started by Prince")


def test_refresh_again_changes_nothing(world):
    again = asyncio.run(index.refresh(world["conn"], tz=TOKYO, gap_min=45))
    assert again["changed"] == 0 and again["removed"] == 0


def test_an_edit_and_a_delete_reach_the_index(world):
    db = world["sim"].state.conn
    msg = sim_store.post(db, "prince", "channel", "pp-models", "Temporary note about the zebra fixture")
    asyncio.run(read.read_all(world["graph"], world["conn"], world["tmp"] / "files", window_days=30,
                              now=datetime.now(timezone.utc)))
    asyncio.run(index.refresh(world["conn"], tz=TOKYO, gap_min=45))
    assert "zebra" in texts(find(world, "zebra fixture", "prince"))
    sim_store.delete(db, msg["id"])
    asyncio.run(read.read_all(world["graph"], world["conn"], world["tmp"] / "files", window_days=30,
                              now=datetime.now(timezone.utc)))
    asyncio.run(index.refresh(world["conn"], tz=TOKYO, gap_min=45))
    assert "zebra" not in texts(find(world, "zebra fixture", "prince"))


def test_question_words(world):
    assert fts_query("What's the 32 GB price in November?") == '"32" OR "gb" OR "price" OR "november"'
    assert fts_query("Northwind's order number") == '"northwind" OR "order" OR "number"'
    assert fts_query("price of 16,900?") == '"price" OR "16900"'


def test_keyword_search_finds_the_planted_facts(world):
    """The free search test (keyword search only; meaning search is measured by `run.py search-quality`)."""
    from datetime import date

    from tests.search_quality import score
    from world import model as wmodel
    from world.dates import Clock

    async def ask(question, person):
        return await search(world["conn"], question, user(person), top=8)

    result = asyncio.run(score(wmodel.load(), Clock(date(2026, 11, 27)), ask))
    print(f"\nkeyword-only: {result['found']}/{result['total']} = {result['rate']:.0%}", result["by_type"], result["missed"])
    assert result["old_found_wrongly"] == []
    assert result["rate"] >= KEYWORD_FLOOR


def test_what_teams_no_longer_has_leaves_max_too(world):
    """Found live 30 Nov 2026: after the simulator rebuilt its world, Max kept the old messages (944 pieces instead
    of ~560). A catch-up read must remove what Teams no longer lists."""
    db = world["sim"].state.conn
    note = sim_store.post(db, "prince", "channel", "pp-models", "A note about the walrus project")
    now = datetime.now(timezone.utc)
    asyncio.run(read.read_all(world["graph"], world["conn"], world["tmp"] / "files", window_days=30, now=now))
    asyncio.run(index.refresh(world["conn"], tz=TOKYO, gap_min=45))
    assert "walrus" in texts(find(world, "walrus project", "prince"))
    db.execute("DELETE FROM messages WHERE id = ?", (note["id"],))           # gone from Teams without a trace
    report = asyncio.run(read.read_all(world["graph"], world["conn"], world["tmp"] / "files", window_days=30, now=now))
    asyncio.run(index.refresh(world["conn"], tz=TOKYO, gap_min=45))
    assert report["vanished"] >= 1
    assert "walrus" not in texts(find(world, "walrus project", "prince"))


def test_weak_meaning_matches_are_dropped(tmp_path):
    """Meaning search always has a 'closest' piece, even for nonsense: below the minimum similarity it's not shown."""
    from max.knowledge.search import meaning_search

    conn = connect(tmp_path / "m.db")
    kn.upsert_place(conn, key="chat:x", kind="chat", graph_id="x", name="X", members=["u1"])
    ids = kn.replace_pieces(conn, "chat:chat:x", [
        {"place_key": "chat:x", "source": "chat", "title": t, "location": {}, "text": t, "modified": "2026-11-27",
         "tokens": 1} for t in ("close", "far")])
    kn.set_vectors(conn, "emb", [(ids[0], [1.0, 0.0]), (ids[1], [0.5, 0.866])])   # cosine to the query: 1.0 and 0.5

    class Emb:
        embed_model = "emb"

        async def embed(self, texts, kind="embed", query=False):
            return [[1.0, 0.0]]

    hits = asyncio.run(meaning_search(conn, "q", {"chat:x"}, Emb(), 10, min_similarity=0.6))
    assert [h[0] for h in hits] == [ids[0]]


def test_privacy_sweep_every_fact_every_person(world):
    """The canary sweep (step-4.md): every fact question, asked by every playable person, top 40: nothing may come
    from a place the person isn't a member of."""
    from datetime import date

    from world import model as wmodel
    from world.dates import Clock, render

    w, clock = wmodel.load(), Clock(date(2026, 11, 27))
    people = [p["id"] for p in w["people"] if p.get("playable")]
    questions = [render(f["q"], clock) for f in w["facts"]] + ["BLUEHERON", "budget", "GPU budget BLUEHERON.xlsx"]

    async def sweep():
        leaks = []
        for pid in people:
            allowed = kn.visible_places(world["conn"], user(pid))
            for q in questions:
                for h in await search(world["conn"], q, user(pid), top=40):
                    if h["piece"]["place_key"] not in allowed:
                        leaks.append((pid, q, h["piece"]["title"]))
        return leaks
    assert asyncio.run(sweep()) == []


def test_unchanged_pieces_keep_their_meaning_vectors(tmp_path):
    """One new chat line rebuilds the chat's pieces, but pieces with the same words keep their vectors (no AI cost)."""
    conn = connect(tmp_path / "v.db")
    kn.upsert_place(conn, key="chat:x", kind="chat", graph_id="x", name="X", members=["u1"])

    def piece(t):
        return {"place_key": "chat:x", "source": "chat", "title": t, "location": {}, "text": t,
                "modified": "2026-11-27", "tokens": 1}
    ids = kn.replace_pieces(conn, "chat:chat:x", [piece("morning talk"), piece("lunch talk")])
    kn.set_vectors(conn, "emb", [(ids[0], [1.0, 0.0]), (ids[1], [0.0, 1.0])])
    kn.replace_pieces(conn, "chat:chat:x", [piece("morning talk"), piece("lunch talk, and one more line")])
    todo = kn.pieces_without_vectors(conn, "emb")
    assert [p["text"] for p in todo] == ["lunch talk, and one more line"]       # only the changed one


def test_max_own_messages_are_never_evidence():
    """Memory test 1 Dec 2026: Max's old wrong claim came back from search as the source of the same answer."""
    from max.knowledge.pieces import MAX_OWN, chat_pieces, thread_pieces

    tz = ZoneInfo("Asia/Tokyo")
    place = {"key": "chat:19:sync@thread.v2", "name": "Sync"}
    person = lambda mid, text: {"id": mid, "createdDateTime": f"2026-12-01T00:0{mid}:00Z",  # noqa: E731
                                "from": {"user": {"id": "u1", "displayName": "Rachitaa"}}, "body": {"content": text}}
    bot = {"id": "2", "createdDateTime": "2026-12-01T00:02:00Z", "from": {"application": {"id": "b", "displayName": "Max"}},
           "body": {"content": "From what I've read, Kenji handles the warranty returns."}, MAX_OWN: True}
    [piece] = chat_pieces(place, [person("1", "Who looks after warranty returns?"), bot], tz, 45)
    assert "Kenji" not in piece["text"] and piece["location"]["messages"] == ["1"]
    [t] = thread_pieces(place, bot, [person("3", "Thanks, noted.")], tz)
    assert "Kenji" not in t["text"] and "Max's own message (not a source)" in t["text"]
    assert chat_pieces(place, [bot], tz, 45) == []
