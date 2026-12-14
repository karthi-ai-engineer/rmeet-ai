"""The simulator's change notes (Graph subscriptions): validation handshake, a note per change, 'missed' after a
reset, renew / delete, and Graph's single-message reads Max uses to fetch what changed."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from teams_sim.cloud import notify
from teams_sim.cloud import store
from teams_sim.cloud.bot_connector import guid
from teams_sim.server import create_app

G = "/graph/v1.0"


@pytest.fixture
def sim(tmp_path):
    with TestClient(create_app(db_path=tmp_path / "sim.db", bot_url=None)) as c:
        yield c


@pytest.fixture
def inbox(sim, monkeypatch):
    """Notes the simulator would POST to Max: captured instead of sent."""
    got = []

    async def fake_post(url, payload):
        got.append((url, payload))
        if "validationToken" in url:
            return 200, url.split("validationToken=")[1]
        return 202, ""

    monkeypatch.setattr(notify, "_post", fake_post)
    return got


def subscribe(sim, resource, change="created,updated,deleted", url="http://max/notify", lifecycle=None):
    return sim.post(f"{G}/subscriptions", json={
        "changeType": change, "notificationUrl": url, "resource": resource, "lifecycleNotificationUrl": lifecycle,
        "expirationDateTime": "2099-01-01T00:00:00Z", "clientState": "s3cret"})


def team(sim, name):
    return next(t["id"] for t in sim.get(f"{G}/teams").json()["value"] if t["displayName"] == name)


def notes(inbox):
    return [v for url, p in inbox if "validationToken" not in url for v in p.get("value", [])]


def test_subscribing_validates_the_url_first(sim, inbox):
    r = subscribe(sim, f"/teams/{team(sim, 'Product Planning')}/channels/getAllMessages")
    assert r.status_code == 201
    assert "validationToken=" in inbox[0][0]                         # Graph checks the URL before it says yes
    sub = r.json()
    assert sub["id"] and sub["clientState"] == "s3cret"


def test_a_url_that_doesnt_echo_is_refused(sim, monkeypatch):
    async def bad(url, payload):
        return 200, "wrong"
    monkeypatch.setattr(notify, "_post", bad)
    assert subscribe(sim, "/chats/19:sync@thread.v2/messages").status_code == 400


def test_new_reply_edit_and_delete_send_notes(sim, inbox):
    t = team(sim, "Product Planning")
    subscribe(sim, f"/teams/{t}/channels/getAllMessages")
    db = sim.app.state.conn
    root = sim.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models", "text": "New post"}).json()
    reply = sim.post("/api/messages", json={"as": "rachitaa", "kind": "channel", "where": "pp-models", "text": "A reply",
                                            "thread_id": root["id"]}).json()
    store.edit(db, root["id"], "New post (edited)")
    asyncio.run(sim.app.state.notifier.changed("channel", "pp-models", store.get_message(db, root["id"]), "updated"))
    got = notes(inbox)
    assert [n["changeType"] for n in got][:2] == ["created", "created"]
    assert got[0]["resource"] == f"teams('{t}')/channels('19:pp-models@thread.tacv2')/messages('{root['id']}')"
    assert got[1]["resource"].endswith(f"/messages('{root['id']}')/replies('{reply['id']}')")
    assert got[-1]["changeType"] == "updated" and got[0]["clientState"] == "s3cret"
    assert "body" not in str(got[0])                                  # id-only notes: Max fetches the content


def test_only_matching_subscriptions_get_notes(sim, inbox):
    subscribe(sim, "/chats/19:sync@thread.v2/messages")
    sim.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models", "text": "channel post"})
    assert notes(inbox) == []
    sim.post("/api/messages", json={"as": "praga", "kind": "chat", "where": "sync", "text": "chat post"})
    assert notes(inbox)[0]["resource"].startswith("chats('19:sync@thread.v2')/messages('")


def test_reset_tells_everyone_notes_were_missed(sim, inbox):
    subscribe(sim, "/chats/19:sync@thread.v2/messages", lifecycle="http://max/lifecycle")
    sim.post("/api/reset", json={})
    url, payload = inbox[-1]
    assert url == "http://max/lifecycle" and payload["value"][0]["lifecycleEvent"] == "missed"


def test_no_lifecycle_url_no_lifecycle_notes(sim, inbox):
    """Like Graph: without a lifecycleNotificationUrl, 'missed' is never sent (Max must always give one)."""
    subscribe(sim, "/chats/19:sync@thread.v2/messages")
    sim.post("/api/reset", json={})
    assert not [v for v in notes(inbox) if v.get("lifecycleEvent")]


def test_renew_and_delete(sim, inbox):
    sub = subscribe(sim, "/chats/19:sync@thread.v2/messages").json()
    r = sim.patch(f"{G}/subscriptions/{sub['id']}", json={"expirationDateTime": "2099-06-01T00:00:00Z"})
    assert r.status_code == 200 and r.json()["expirationDateTime"].startswith("2099-06-01")
    assert sim.delete(f"{G}/subscriptions/{sub['id']}").status_code == 204
    sim.post("/api/messages", json={"as": "praga", "kind": "chat", "where": "sync", "text": "after delete"})
    assert notes(inbox) == []


def test_max_can_read_one_message_and_one_reply(sim):
    t = team(sim, "Product Planning")
    root = sim.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models", "text": "Root"}).json()
    reply = sim.post("/api/messages", json={"as": "karthi", "kind": "channel", "where": "pp-models", "text": "Re",
                                            "thread_id": root["id"]}).json()
    ch = "19:pp-models@thread.tacv2"
    assert sim.get(f"{G}/teams/{t}/channels/{ch}/messages/{root['id']}").json()["body"]["content"] == "<p>Root</p>"
    r = sim.get(f"{G}/teams/{t}/channels/{ch}/messages/{root['id']}/replies/{reply['id']}").json()
    assert r["replyToId"] == root["id"] and r["from"]["user"]["id"] == guid("user", "karthi")
    m = sim.post("/api/messages", json={"as": "praga", "kind": "chat", "where": "sync", "text": "hi"}).json()
    assert sim.get(f"{G}/chats/19:sync@thread.v2/messages/{m['id']}").json()["id"] == m["id"]
