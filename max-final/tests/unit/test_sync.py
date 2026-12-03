"""Staying up to date (Step 4b), offline: the simulator's change notes reach Max's inbox, the worker fetches the
newest version and the index follows; 'missed' means a catch-up; wrong secrets are refused."""

import asyncio
import shutil
import time

import httpx
import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader

from limits import LimitsStore
from max.app import build_app
from max.config import load_teams_settings
from max.knowledge import extract
from max.knowledge.service import Knowledge
from teams_sim.cloud import notify
from teams_sim.cloud.bot_connector import guid
from teams_sim.server import create_app


def _quick_readers(monkeypatch):
    monkeypatch.setattr(extract, "read_docx", lambda p: [
        {"title": "text", "where": {"section": ""}, "text": "\n".join(x.text for x in Document(p).paragraphs)}])

    async def pdf(p, name, see):
        pages = [pg.extract_text() or "" for pg in PdfReader(p).pages]
        return [{"title": f"page {n}", "where": {"page": n}, "text": t} for n, t in enumerate(pages, 1) if t.strip()], "ok", "", 0
    monkeypatch.setattr(extract, "read_pdf", pdf)


@pytest.fixture
def quick_readers(monkeypatch):
    _quick_readers(monkeypatch)


@pytest.fixture(scope="session")
def synced(tmp_path_factory, world_cache):
    """Speed (Step 8): building the simulated world and Max's first full read takes ~20 s. It is done ONCE per test
    run here; each test starts from a copy (both databases + Max's files), so every test still gets its own fresh,
    fully read world."""
    base = tmp_path_factory.mktemp("synced")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TEAMS_SIM_TODAY", "2026-11-27")
        mp.setenv("WORLD_CACHE_DIR", str(world_cache))
        mp.setenv("LIMITS_FILE", str(base / "limits.toml"))
        mp.setenv("SIM_CLOCK_FILE", str(base / "sim_clock.json"))
        _quick_readers(mp)
        sim = create_app(db_path=base / "sim.db", bot_url=None)
        k = Knowledge(load_teams_settings(_env_file=None, teams_mode="sim"), base / "max", LimitsStore(),
                      transport=httpx.ASGITransport(app=sim), notify_url="http://max/graph/notify")
        k.graph.base = "http://sim/graph/v1.0"
        loop = asyncio.new_event_loop()
        loop.run_until_complete(k.update())
        loop.close()
        k.conn.close()
        sim.state.conn.close()
    return base


@pytest.fixture
def setup(tmp_path, quick_readers, monkeypatch, synced):
    """Simulator + Max's knowledge in one process; the simulator's notes are handed straight to Max."""
    shutil.copy(synced / "sim.db", tmp_path / "sim.db")
    shutil.copytree(synced / "max", tmp_path / "max")
    sim = create_app(db_path=tmp_path / "sim.db", bot_url=None)
    settings = load_teams_settings(_env_file=None, teams_mode="sim")
    k = Knowledge(settings, tmp_path / "max", LimitsStore(), transport=httpx.ASGITransport(app=sim),
                  notify_url="http://max/graph/notify")
    k.graph.base = "http://sim/graph/v1.0"
    delivered = []

    async def to_max(url, payload):
        if "validationToken=" in url:
            return 200, url.split("validationToken=")[1]
        delivered.append(payload)
        return (202 if k.sync.take(payload) else 400), ""

    monkeypatch.setattr(notify, "_post", to_max)
    loop = asyncio.new_event_loop()
    loop.run_until_complete(k.update())
    loop.run_until_complete(k.sync.subscribe())
    yield {"sim": sim, "k": k, "loop": loop, "delivered": delivered}
    loop.close()


def run(s, coro):
    return s["loop"].run_until_complete(coro)


def post(s, **body):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=s["sim"]), base_url="http://sim") as c:
            r = await c.post("/api/messages", json=body)
            r.raise_for_status()
            return r.json()
    return run(s, go())


def found(s, question, pid):
    return " ".join(h["piece"]["text"] for h in run(s, s["k"].search(question, guid("user", pid))))


def test_one_subscription_per_team_and_chat(setup):
    assert setup["k"].sync.health["subscribed"] == 3 + 5 + 10     # 3 departments, 5 chats Max is in, 10 meeting chats


def test_a_new_post_becomes_searchable_through_a_note(setup):
    post(setup, **{"as": "prince", "kind": "channel", "where": "pp-models", "text": "The otter prototype is ready"})
    assert setup["delivered"] and setup["k"].sync.health["notes"] == 1
    assert "otter" not in found(setup, "otter prototype", "prince")             # not yet: the worker does it
    assert run(setup, setup["k"].sync.work())["notes"] == 1
    assert "otter" in found(setup, "otter prototype", "prince")


def test_reply_and_chat_notes(setup):
    root = post(setup, **{"as": "prince", "kind": "channel", "where": "pp-models", "text": "Pelican plan"})
    post(setup, **{"as": "rachitaa", "kind": "channel", "where": "pp-models", "text": "Pelican looks good",
                   "thread_id": root["id"]})
    post(setup, **{"as": "praga", "kind": "chat", "where": "sync", "text": "Heron samples arrive soon"})
    run(setup, setup["k"].sync.work())
    assert "Pelican looks good" in found(setup, "pelican", "prince")
    assert "Heron samples" in found(setup, "heron samples", "praga")


def test_a_delete_reaches_max(setup):
    m = post(setup, **{"as": "prince", "kind": "channel", "where": "pp-models", "text": "Walrus budget note"})
    run(setup, setup["k"].sync.work())
    assert "Walrus" in found(setup, "walrus", "prince")
    db = setup["sim"].state.conn
    from teams_sim.cloud import store as sim_store
    gone = sim_store.delete(db, m["id"])
    run(setup, setup["sim"].state.notifier.changed("channel", "pp-models", gone, "deleted"))
    run(setup, setup["k"].sync.work())
    assert "Walrus" not in found(setup, "walrus", "prince")


def test_duplicate_notes_are_one_fetch(setup):
    post(setup, **{"as": "prince", "kind": "channel", "where": "pp-models", "text": "Lynx review"})
    again = setup["delivered"][-1]
    setup["k"].sync.take(again)                                                   # the same note twice
    assert run(setup, setup["k"].sync.work())["notes"] == 2
    assert found(setup, "lynx review", "prince").count("Lynx review") == 1


def test_wrong_secret_is_refused(setup):
    fake = {"value": [{"clientState": "guess", "changeType": "created", "resource": "chats('x')/messages('1')"}]}
    assert setup["k"].sync.take(fake) == 0


def test_missed_notes_mean_a_catch_up(setup):
    before = setup["k"].sync.health["catch_ups"]
    run(setup, setup["sim"].state.notifier.missed())
    run(setup, setup["k"].sync.work())
    assert setup["k"].sync.health["catch_ups"] == before + 1


def test_max_answers_the_validation_handshake(tmp_path):
    settings = load_teams_settings(_env_file=None, teams_mode="sim")
    k = Knowledge(settings, tmp_path / "max", LimitsStore(), notify_url="http://127.0.0.1:3978/graph/notify")
    _, web, _ = build_app(settings, k)
    c = TestClient(web, client=("127.0.0.1", 50000), base_url="http://127.0.0.1")
    r = c.post("/graph/notify?validationToken=abc%20123")                       # no body, no JSON: Graph's way
    assert r.status_code == 200 and r.text == "abc 123" and r.headers["content-type"].startswith("text/plain")
    bad = c.post("/graph/notify", json={"value": [{"clientState": "nope", "changeType": "created", "resource": "x"}]})
    assert bad.status_code == 400


def test_nightly_time():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from max.knowledge.sync import seconds_until

    tz = ZoneInfo("Asia/Tokyo")
    assert seconds_until("02:00", datetime(2026, 11, 30, 1, 0, tzinfo=tz)) == 3600
    assert seconds_until("02:00", datetime(2026, 11, 30, 3, 0, tzinfo=tz)) == 23 * 3600     # tomorrow


def test_echo_comes_back_or_max_catches_up(setup):
    sync, lim = setup["k"].sync, setup["k"].limits
    lim.update({"knowledge": {"echo_wait_s": 0.001}})
    m = post(setup, **{"as": "praga", "kind": "chat", "where": "sync", "text": "echo me"})
    sync.expect_echo(m["id"])
    sync.take(setup["delivered"][-1])            # its note came back: nothing to do
    assert run(setup, sync.echo_once()) == 0
    sync.expect_echo("never-posted")             # a message whose note never comes
    time.sleep(0.02)                             # ... and its wait is over
    before = sync.health["catch_ups"]
    assert run(setup, sync.echo_once()) == 1 and sync.health["catch_ups"] == before + 1


def test_lost_subscription_is_renewed_with_a_catch_up(setup):
    sync = setup["k"].sync
    assert run(setup, sync.renew_once()) is True
    setup["sim"].state.notifier.subs.clear()     # Teams forgot them (restart)
    before = sync.health["catch_ups"]
    assert run(setup, sync.renew_once()) is False
    assert len(setup["sim"].state.notifier.subs) == 18 and sync.health["catch_ups"] == before + 1


def test_status_names_only_what_the_person_may_see(setup):
    k = setup["k"]
    prince = [p["name"] for p in k.summary(guid("user", "prince"))["places"]]
    rachitaa = [p["name"] for p in k.summary(guid("user", "rachitaa"))["places"]]
    assert "Product Planning > Budget" in prince and "Product Planning > Budget" not in rachitaa
    assert not any(f["name"] == "GPU budget BLUEHERON.xlsx" for f in k.summary(guid("user", "rachitaa"))["files"])
    anonymous = k.summary()
    assert anonymous["places"] == [] and anonymous["files"] == [] and anonymous["stats"]["places"] == 23


# ---------------------------------------------------------------- bugs found in the Step 4 review (one test each)

def _todo(k):
    return k.conn.execute("SELECT * FROM inbox WHERE done_at IS NULL").fetchall()


def test_echo_that_arrives_before_max_hears_the_id_counts(setup):
    """The simulator (and Teams) can send the note before Max's send() returns the id: no false alarm."""
    sync = setup["k"].sync
    setup["k"].limits.update({"knowledge": {"echo_wait_s": 0.001}})
    m = post(setup, **{"as": "praga", "kind": "chat", "where": "sync", "text": "fast echo"})   # note taken first
    sync.expect_echo(m["id"])                                                                  # ... then the id
    time.sleep(0.02)
    before = sync.health["catch_ups"]
    assert run(setup, sync.echo_once()) == 0 and sync.health["catch_ups"] == before and not sync.health["suspect"]


def test_one_failing_note_never_blocks_the_others(setup, monkeypatch):
    from max.graph.client import GraphError

    k = setup["k"]
    real_get = k.graph.get

    async def get(url):
        if "pp-budget" in url:
            raise GraphError(403, "Forbidden")
        return await real_get(url)
    monkeypatch.setattr(k.graph, "get", get)
    post(setup, **{"as": "prince", "kind": "channel", "where": "pp-budget", "text": "Budget blip"})
    post(setup, **{"as": "prince", "kind": "channel", "where": "pp-models", "text": "The gannet arrives"})
    assert run(setup, k.sync.work())["failed"] == 1
    assert "gannet" in found(setup, "gannet", "prince")                          # the good note went through
    for _ in range(2):                                                            # tried again, then given up
        run(setup, k.sync.work())
    assert not _todo(k) and k.sync.health["suspect"]                             # the next catch-up fixes it
    assert k.conn.execute("SELECT error FROM inbox WHERE error IS NOT NULL").fetchone()[0].startswith("GraphError")


def test_a_note_for_a_message_max_never_had_and_is_gone(setup):
    """404 for an unknown id: nothing stored (an empty raw row once crashed the whole index)."""
    k = setup["k"]
    k.sync.take({"value": [{"clientState": k.sync.client_state, "changeType": "deleted",
                            "resource": "chats('19:sync@thread.v2')/messages('999')", "resourceData": {"id": "999"}}]})
    run(setup, k.sync.work())
    assert run(setup, k.update())["error"] is None


def test_chat_pieces_skip_messages_without_a_date():
    from zoneinfo import ZoneInfo

    from max.knowledge.pieces import chat_pieces

    place = {"key": "chat:x", "name": "X", "kind": "chat"}
    msgs = [{"id": "1", "deletedDateTime": "2026-11-27T00:00:00Z", "body": {"content": ""}},
            {"id": "2", "createdDateTime": "2026-11-27T01:00:00Z", "from": {"user": {"displayName": "A"}},
             "body": {"contentType": "html", "content": "hello"}}]
    assert len(chat_pieces(place, msgs, ZoneInfo("Asia/Tokyo"), 45)) == 1


def test_the_worker_waits_while_max_catches_up(setup):
    """A note fetched in the middle of a catch-up could be marked 'vanished': the worker takes the same lock."""
    k = setup["k"]
    post(setup, **{"as": "prince", "kind": "channel", "where": "pp-general", "text": "Racing narwhal update"})

    async def go():
        await k.lock.acquire()                        # a catch-up is running
        task = asyncio.ensure_future(k.sync.work())
        await asyncio.sleep(0.2)
        waiting = len(_todo(k))                       # the worker hasn't touched the note yet
        k.lock.release()
        await task
        return waiting
    assert run(setup, go()) == 1 and not _todo(k)
    assert "narwhal" in found(setup, "narwhal", "prince")


def test_live_reply_to_a_thread_older_than_the_window(setup):
    from datetime import datetime, timedelta, timezone

    from teams_sim.cloud import store as sim_store

    old = [m for m in sim_store.history(setup["sim"].state.conn, "channel", "pp-models") if not m["thread_id"] and
           datetime.fromisoformat(m["created_at"].replace("Z", "+00:00")) < datetime.now(timezone.utc) - timedelta(days=35)]
    assert old, "the world has no old thread"
    post(setup, **{"as": "prince", "kind": "channel", "where": "pp-models", "text": "Reviving with puffin numbers",
                   "thread_id": old[-1]["id"]})
    run(setup, setup["k"].sync.work())
    assert "puffin" in found(setup, "puffin numbers", "prince")


def test_search_works_when_meaning_search_fails(setup):
    class Broken:
        embed_model = "x"

        async def embed(self, texts, **kw):
            raise RuntimeError("budget reached")
    setup["k"]._embed = lambda: Broken()
    assert "BLUEHERON" in found(setup, "BLUEHERON budget", "prince")


def test_a_new_chat_gets_notes_after_a_catch_up(setup):
    k = setup["k"]
    k.conn.execute("DELETE FROM places WHERE key = (SELECT key FROM places WHERE kind = 'chat' LIMIT 1)")
    run(setup, k.sync.subscribe())                     # as if Max wasn't in that chat when he subscribed
    assert k.sync.health["subscribed"] == 17
    run(setup, k.sync.catch_up("test"))                # the catch-up finds the chat again ...
    assert k.sync.health["subscribed"] == 18           # ... and subscribes to it


def test_a_rewritten_file_version_is_read_again(tmp_path):
    """Found 30 Nov 2026 (Step 5 answer test): the simulator rebuilt its world on a new day; a file version kept its
    id and size but got other dates inside. Max compared sizes only and kept answering from the old text."""
    from datetime import datetime, timedelta, timezone
    from max.knowledge import read
    from max.store import connect
    from max.store import knowledge as kn

    conn = connect(tmp_path / "max.db")
    body = {"text": b"valid until Fri 11 Dec", "at": "2026-11-27T01:00:00Z"}

    class FakeGraph:
        async def all(self, url):
            yield {"id": "1.0", "lastModifiedDateTime": body["at"], "size": len(body["text"]),
                   "lastModifiedBy": {"user": {"displayName": "Praga"}}}

        async def content(self, url):
            return body["text"]

    item = {"id": "f1", "name": "quote.txt", "size": len(body["text"]), "lastModifiedDateTime": body["at"]}
    horizon = datetime.now(timezone.utc) - timedelta(days=400)
    report = {"files": 0, "file_versions": 0, "skipped_old": 0}

    def read_once():
        asyncio.run(read._read_file(FakeGraph(), conn, tmp_path / "files", "d", dict(item, lastModifiedDateTime=body["at"]),
                                    "channel:t/c", horizon, report, set()))

    read_once()
    kn.put_extraction(conn, item_id="f1", version="1.0", method="text", quality="ok", note="", sections=[{"title": "t", "where": {}, "text": "old"}])
    body.update(text=b"valid until Mon 14 Dec", at="2026-11-30T01:00:00Z")      # same size, same version id
    read_once()
    assert (tmp_path / "files" / "f1" / "1.0" / "quote.txt").read_bytes() == b"valid until Mon 14 Dec"
    assert kn.get_extraction(conn, "f1", "1.0") is None                           # read again next refresh


def test_no_meaning_vectors_now_is_not_a_failed_update(tmp_path):
    """Found 30 Nov 2026: with the daily AI limit reached, embedding failed and the whole knowledge update was marked
    failed. The pieces were fine (keyword search); vectors simply come later."""
    from max.knowledge import index
    from max.llm import LLMError
    from max.store import connect, put_raw
    from zoneinfo import ZoneInfo

    conn = connect(tmp_path / "max.db")
    from max.store import knowledge as kn
    kn.upsert_place(conn, key="chat:c1", kind="chat", graph_id="c1", name="Chat", members=["u1"])
    put_raw(conn, "message", "chat:c1#m1", {"id": "m1", "createdDateTime": "2026-11-30T01:00:00Z",
                                            "from": {"user": {"displayName": "Prince"}}, "body": {"content": "Heron"}})

    class NoBudget:
        embed_model = "e"
        async def embed(self, texts, **kw):
            raise LLMError("budget", "daily request limit reached")

    report = asyncio.run(index.refresh(conn, embed=NoBudget(), tz=ZoneInfo("Asia/Tokyo"), gap_min=45))
    assert report["changed"] == 1 and report["embed_later"] == 1


def test_a_reading_older_than_its_file_is_stale(tmp_path):
    """Found 30 Nov 2026: a re-downloaded file kept its old reading (and Max answered with last week's dates)."""
    import os
    from max.knowledge.index import _older_than_file
    f = tmp_path / "quote.pdf"
    f.write_bytes(b"x")
    os.utime(f, (1_800_000_000, 1_800_000_000))                    # the file changed after the reading below
    assert _older_than_file({"made_at": "2026-11-27T01:00:00+00:00"}, str(f))
    assert not _older_than_file({"made_at": "2030-01-01T00:00:00+00:00"}, str(f))
    assert not _older_than_file({"made_at": "2026-11-27T01:00:00+00:00"}, str(tmp_path / "gone.pdf"))


def test_a_forgotten_reply_can_be_read_again_from_teams(setup):
    """The memory test's fresh start: an earlier "forget this" wiped Max's copy; Teams still has the message."""
    from max.store import knowledge as kn
    from max.store import latest_raw
    from max.knowledge.pieces import plain_text

    root = post(setup, **{"as": "prince", "kind": "channel", "where": "pp-models", "text": "Badger plan"})
    reply = post(setup, **{"as": "rachitaa", "kind": "channel", "where": "pp-models", "text": "Badger budget is fine",
                           "thread_id": root["id"]})
    run(setup, setup["k"].sync.work())
    conn = setup["k"].conn
    [place] = [p["key"] for p in kn.places(conn) if p["key"].endswith("pp-models@thread.tacv2")]
    key = f"{place}#{reply['id']}"
    from max.memory.forget import scrub_copies
    scrub_copies(conn, place, reply["id"], "Badger budget is fine")          # exactly as "forget this" leaves the copy
    assert plain_text(latest_raw(conn, "message", key)["payload"]["body"]) == ""
    # an ordinary read of the same unchanged message never brings a forgotten copy back
    run(setup, setup["k"].sync._fetch(f"teams('{place.split(':', 1)[1].split('/')[0]}')/channels("
                                      f"'{place.split('/', 1)[1]}')/messages('{root['id']}')/replies('{reply['id']}')",
                                      "updated"))
    assert plain_text(latest_raw(conn, "message", key)["payload"]["body"]) == ""
    from max.sim_routes import reread
    item = run(setup, reread(setup["k"], place, reply["id"]))
    assert item == f"thread:{place}#{root['id']}"
    assert plain_text(latest_raw(conn, "message", key)["payload"]["body"]) == "Badger budget is fine"
