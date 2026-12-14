"""Simulator server API for the screens: load, post, live updates, privacy rules, reset."""

import json

import pytest
from fastapi.testclient import TestClient

from teams_sim.server import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=tmp_path / "teams_sim.db", bot_url=None)  # no Max connected
    with TestClient(app) as c:
        yield c


def test_state_lists_what_the_person_can_see(client):
    s = client.get("/api/state", params={"as": "rachitaa"}).json()
    assert s["me"]["id"] == "rachitaa"
    channel_ids = {c["id"] for t in s["teams"] for c in t["channels"]}
    assert "pp-pricing" in channel_ids and "pp-budget" not in channel_ids
    assert "max-rachitaa" in {c["id"] for c in s["chats"]}
    assert {p["id"] for p in s["people"]} >= {"prince", "praga", "rachitaa", "karthi"}


def test_unknown_person_is_refused(client):
    assert client.get("/api/state", params={"as": "nobody"}).status_code == 404


def test_post_then_read_back(client):
    r = client.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models", "text": "Hello team"})
    assert r.status_code == 200
    root = r.json()
    r2 = client.post("/api/messages", json={"as": "rachitaa", "kind": "channel", "where": "pp-models",
                                             "text": "Hi", "thread_id": root["id"]})
    threads = client.get("/api/channels/pp-models/threads", params={"as": "karthi"}).json()
    mine = next(t for t in threads if t["id"] == root["id"])
    assert [x["id"] for x in mine["replies"]] == [r2.json()["id"]]


def test_private_channel_closed_to_others(client):
    assert client.get("/api/channels/pp-budget/threads", params={"as": "rachitaa"}).status_code == 403
    r = client.post("/api/messages", json={"as": "rachitaa", "kind": "channel", "where": "pp-budget", "text": "x"})
    assert r.status_code == 403
    assert client.get("/api/chats/max-prince/messages", params={"as": "praga"}).status_code == 403


def test_live_update_reaches_everyone_who_can_see_it(client):
    with client.websocket_connect("/api/live?as=rachitaa") as rachitaa, \
         client.websocket_connect("/api/live?as=praga") as praga:
        client.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models", "text": "Live!"})
        event = rachitaa.receive_json()
        assert event["type"] == "message" and event["message"]["text"] == "Live!"
        # Praga is not in Product Planning: the next thing Praga gets is the chat message, not the channel post
        client.post("/api/messages", json={"as": "prince", "kind": "chat", "where": "sync", "text": "Sync!"})
        assert praga.receive_json()["message"]["text"] == "Sync!"


def test_reset_restores_the_start_set(client):
    before = client.get("/api/channels/pp-models/threads", params={"as": "prince"}).json()
    client.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models", "text": "temp"})
    assert client.post("/api/reset", json={}).status_code == 200
    assert client.get("/api/channels/pp-models/threads", params={"as": "prince"}).json() == before


def test_every_handler_runs_on_the_event_loop(client):
    """Sync handlers would run in a thread pool and share the one SQLite connection across threads
    (found as a hang in the browser tests, 27 Nov 2026)."""
    import inspect

    from fastapi.routing import APIRoute, APIWebSocketRoute

    routes = [r for r in client.app.routes if isinstance(r, (APIRoute, APIWebSocketRoute))]
    assert routes
    assert [r.path for r in routes if not inspect.iscoroutinefunction(r.endpoint)] == []


def test_mentions_come_from_the_text_only(client):
    r = client.post("/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models",
                                           "text": "no tag here", "mentions": ["max", "praga", "ghost"]})
    assert r.status_code == 200 and r.json()["mentions"] == []


def test_only_json_posts(client):
    """A web page can send a "simple" cross-site form post without asking; JSON-only stops that."""
    assert client.post("/api/reset", content="x", headers={"content-type": "text/plain"}).status_code == 415
    assert client.post("/api/reset").status_code == 415                       # no body, no JSON type
    assert client.post("/api/reset", json={}).status_code == 200


def test_a_stuck_tab_is_closed_so_it_reconnects():
    import asyncio

    from teams_sim.server import Live

    class Stuck:
        closed = False

        async def send_json(self, event):
            await asyncio.sleep(60)

        async def close(self, code=1000):
            self.closed = True

    class Fine:
        got = []

        async def send_json(self, event):
            self.got.append(event)

    stuck, fine = Stuck(), Fine()
    live = Live(conn=None, send_timeout=0.1)
    live.sockets = {("prince", stuck), ("praga", fine)}
    asyncio.run(live.send_all({"type": "reset"}))
    assert stuck.closed and ("prince", stuck) not in live.sockets
    assert fine.got == [{"type": "reset"}] and ("praga", fine) in live.sockets


# ---------------------------------------------------------------- Step 3: the world, files, names

def test_state_has_everyones_names_but_only_playable_people(client):
    s = client.get("/api/state", params={"as": "prince"}).json()
    assert [p["id"] for p in s["people"]] == ["prince", "praga", "rachitaa", "karthi"]
    assert s["directory"]["kenji"] == "Kenji Mori" and s["directory"]["max"] == "Max"
    assert client.get("/api/state", params={"as": "kenji"}).status_code == 403     # background people can't be played


def test_channel_files_and_download(client):
    listed = client.get("/api/channels/pr-suppliers/files", params={"as": "praga"}).json()
    pp = next(f for f in listed if f["name"] == "Parts prices.xlsx")
    assert pp["version"] == 2 and len(pp["versions"]) == 2
    r = client.get(f"/api/files/{pp['id']}", params={"as": "praga"})
    assert r.status_code == 200 and r.content[:2] == b"PK"                     # an xlsx is a zip
    assert "Parts%20prices.xlsx" in r.headers["content-disposition"]            # the standard encoded name
    old = client.get(f"/api/files/{pp['id']}", params={"as": "praga", "v": 1})
    assert old.status_code == 200 and old.content != r.content


def test_private_files_closed_to_others(client):
    assert client.get("/api/channels/pp-budget/files", params={"as": "rachitaa"}).status_code == 403
    assert client.get("/api/files/gpu-budget", params={"as": "rachitaa"}).status_code == 403
    assert client.get("/api/files/gpu-budget", params={"as": "prince"}).status_code == 200
    assert client.get("/api/files/nope", params={"as": "prince"}).status_code == 404


def test_outsiders_learn_nothing_about_private_versions(client):
    assert client.get("/api/files/gpu-budget", params={"as": "rachitaa", "v": 9}).status_code == 403
    assert client.get("/api/files/gpu-budget", params={"as": "rachitaa", "v": 1}).status_code == 403
    assert client.get("/api/files/gpu-budget", params={"as": "prince", "v": 0}).status_code == 404
    assert client.get("/api/files/gpu-budget", params={"as": "prince", "v": 9}).status_code == 404


# ---------------------------------------------------------------- Step 5: 👍/👎 reach Max, citation links open

from teams_sim.cloud import bot_connector, store  # noqa: E402


@pytest.fixture
def with_max(tmp_path, monkeypatch):
    """The simulator with Max "connected": invokes are captured instead of sent."""
    sent = []

    async def fake_send(bot_url, activity):
        sent.append((bot_url, activity))
        return 200

    monkeypatch.setattr(bot_connector, "send_and_wait", fake_send)
    with TestClient(create_app(db_path=tmp_path / "teams_sim.db", bot_url="http://max.test/api/messages")) as c:
        yield c, sent


def answer(db, where="sync", feedback=True):
    return store.post(db, "max", "chat", where, "The launch is 15 Jan [1].", feedback=feedback, ai_label=True)


def test_feedback_reaches_max_as_an_invoke(with_max):
    client, sent = with_max
    mid = answer(client.app.state.conn)["id"]
    r = client.post("/api/feedback", json={"as": "praga", "message_id": mid, "reaction": "like", "text": "clear"})
    assert r.status_code == 200 and r.json() == {"message_id": mid, "reaction": "like"}
    url, a = sent[0]
    assert url == "http://max.test/api/messages"
    assert a["type"] == "invoke" and a["name"] == "message/submitAction" and a["replyToId"] == mid
    assert a["conversation"]["id"] == "19:sync@thread.v2" and a["from"]["name"] == "Praga"
    assert a["value"]["actionValue"] == {"reaction": "like", "feedback": '{"feedbackText": "clear"}'}
    # the choice is remembered for that person only
    mine = {m["id"]: m for m in client.get("/api/chats/sync/messages", params={"as": "praga"}).json()}
    theirs = {m["id"]: m for m in client.get("/api/chats/sync/messages", params={"as": "prince"}).json()}
    assert mine[mid]["my_reaction"] == "like" and theirs[mid]["my_reaction"] is None


def test_empty_feedback_text_is_fine(with_max):
    client, sent = with_max
    mid = answer(client.app.state.conn, where="max-prince")["id"]
    assert client.post("/api/feedback", json={"as": "prince", "message_id": mid, "reaction": "dislike"}).status_code == 200
    assert sent[0][1]["value"]["actionValue"]["feedback"] == '{"feedbackText": ""}'
    assert sent[0][1]["conversation"]["id"] == "a:max-prince"


def test_feedback_only_on_max_answers_that_ask_for_it(with_max):
    client, sent = with_max
    db = client.app.state.conn
    person = store.post(db, "prince", "chat", "sync", "hi")["id"]
    no_loop = answer(db, feedback=False)["id"]
    for mid in (person, no_loop):
        assert client.post("/api/feedback", json={"as": "prince", "message_id": mid, "reaction": "like"}).status_code == 400
    assert client.post("/api/feedback", json={"as": "prince", "message_id": "999", "reaction": "like"}).status_code == 404
    bad = client.post("/api/feedback", json={"as": "prince", "message_id": answer(db)["id"], "reaction": "love"})
    assert bad.status_code == 400 and sent == []


def test_feedback_only_by_people_who_can_see_the_chat(with_max):
    client, sent = with_max
    mid = answer(client.app.state.conn, where="max-prince")["id"]
    assert client.post("/api/feedback", json={"as": "praga", "message_id": mid, "reaction": "like"}).status_code == 403
    assert client.post("/api/feedback", json={"as": "max", "message_id": mid, "reaction": "like"}).status_code == 403
    assert sent == []


def test_feedback_fails_clearly_when_max_is_not_there(client):
    mid = answer(client.app.state.conn)["id"]               # `client` has no Max connected
    assert client.post("/api/feedback", json={"as": "prince", "message_id": mid, "reaction": "like"}).status_code == 503


def test_feedback_not_remembered_when_max_refuses(with_max, monkeypatch):
    client, _ = with_max

    async def refused(bot_url, activity):
        return 500

    monkeypatch.setattr(bot_connector, "send_and_wait", refused)
    mid = answer(client.app.state.conn)["id"]
    assert client.post("/api/feedback", json={"as": "prince", "message_id": mid, "reaction": "like"}).status_code == 502
    assert store.my_votes(client.app.state.conn, "prince") == {}


def test_message_links_open_for_people_who_can_see_them(client):
    db = client.app.state.conn
    root = store.post(db, "prince", "channel", "pp-pricing", "Prices up 5%")
    reply = store.post(db, "prince", "channel", "pp-pricing", "Quotes keep the old price", thread_id=root["id"])
    url = (f"https://teams.microsoft.com/l/message/19%3App-pricing%40thread.tacv2/{reply['id']}"
           f"?groupId=x&parentMessageId={root['id']}")
    r = client.get("/api/links", params={"as": "rachitaa", "url": url})
    assert r.status_code == 200 and r.json() == {"type": "message", "kind": "channel", "where": "pp-pricing",
                                                 "thread_id": root["id"], "message_id": reply["id"], "deleted": False}
    assert client.get("/api/links", params={"as": "praga", "url": url}).status_code == 403   # not in that team
    chat = store.post(db, "prince", "chat", "sync", "GPU quotes")
    url = (f"https://teams.microsoft.com/l/message/19%3Async%40thread.v2/{chat['id']}"
           "?context=%7B%22contextType%22%3A%22chat%22%7D")
    assert client.get("/api/links", params={"as": "praga", "url": url}).json()["where"] == "sync"
    wrong_place = f"https://teams.microsoft.com/l/message/19%3App-models%40thread.tacv2/{reply['id']}"
    assert client.get("/api/links", params={"as": "prince", "url": wrong_place}).status_code == 404


def test_file_links_open_the_file(client):
    sp = "https://thirdwave.sharepoint.com/sites/Procurement/Shared%20Documents/Suppliers/Parts%20prices.xlsx"
    r = client.get("/api/links", params={"as": "praga", "url": sp})
    assert r.status_code == 200 and r.json()["type"] == "file" and r.json()["channel"] == "pr-suppliers"
    fid = r.json()["file_id"]
    item = f"https://teams.microsoft.com/l/file/{bot_connector.guid('file', fid)}?name=Parts%20prices.xlsx"
    assert client.get("/api/links", params={"as": "praga", "url": item}).json()["file_id"] == fid
    assert client.get("/api/links", params={"as": "rachitaa", "url": sp}).status_code == 403
    assert client.get("/api/links", params={"as": "praga", "url": "https://example.com/x"}).status_code == 404


# ---------------------------------------------------------------- Step 6: card buttons and refreshes reach Max

CARD_TYPE = "application/vnd.microsoft.card.adaptive"


def working_card(asker: str) -> dict:
    return {"type": "AdaptiveCard", "version": "1.5", "body": [{"type": "TextBlock", "text": "Working on it"}],
            "refresh": {"action": {"type": "Action.Execute", "verb": "showRun", "data": {"run": "r7"}},
                        "userIds": [bot_connector.user_id(asker)]}}


def card_message(db, where="sync", asker="prince"):
    return store.post(db, "max", "chat", where, "Reading 12 threads…",
                      attachments=[{"contentType": CARD_TYPE, "content": working_card(asker)}])


@pytest.fixture
def with_card_max(tmp_path, monkeypatch):
    """The simulator with a fake Max that answers card invokes with what the test sets in `answers`."""
    sent, answers = [], []

    async def fake_invoke(bot_url, activity):
        sent.append(activity)
        return answers.pop(0) if answers else (200, {"statusCode": 200, "type": CARD_TYPE, "value": {"type": "AdaptiveCard"}})

    monkeypatch.setattr(bot_connector, "invoke", fake_invoke)
    with TestClient(create_app(db_path=tmp_path / "teams_sim.db", bot_url="http://max.test/api/messages")) as c:
        yield c, sent, answers


def test_a_button_press_reaches_max_and_its_card_comes_back(with_card_max):
    from microsoft_teams.api import AdaptiveCardInvokeActivity

    client, sent, answers = with_card_max
    mid = card_message(client.app.state.conn)["id"]
    stopped = {"type": "AdaptiveCard", "version": "1.5", "body": [{"type": "TextBlock", "text": "Stopped by Prince"}]}
    answers.append((200, {"statusCode": 200, "type": CARD_TYPE, "value": stopped}))
    r = client.post("/api/card-action", json={"as": "prince", "message_id": mid, "verb": "stop", "data": {"run": "r7"}})
    assert r.status_code == 200 and r.json() == {"statusCode": 200, "type": CARD_TYPE, "value": stopped}
    a = sent[0]
    assert a["name"] == "adaptiveCard/action" and a["replyToId"] == mid and a["from"]["name"] == "Prince"
    assert a["value"] == {"action": {"type": "Action.Execute", "verb": "stop", "data": {"run": "r7"}}, "trigger": "manual"}
    assert a["conversation"]["id"] == "19:sync@thread.v2"
    AdaptiveCardInvokeActivity.model_validate(a)


def test_a_message_answer_is_passed_back(with_card_max):
    client, sent, answers = with_card_max
    mid = card_message(client.app.state.conn)["id"]
    answers.append((200, {"statusCode": 200, "type": "application/vnd.microsoft.activity.message",
                          "value": "Only Prince or a team owner can stop this"}))
    r = client.post("/api/card-action", json={"as": "praga", "message_id": mid, "verb": "stop"})
    assert r.status_code == 200 and r.json()["value"] == "Only Prince or a team owner can stop this"
    assert sent[0]["value"]["action"]["data"] == {}


def test_the_automatic_refresh_uses_the_cards_own_action_and_only_for_its_people(with_card_max):
    client, sent, _ = with_card_max
    mid = card_message(client.app.state.conn, asker="rachitaa")["id"]
    r = client.post("/api/card-action", json={"as": "rachitaa", "message_id": mid, "verb": "anything",
                                              "data": {"x": 1}, "trigger": "automatic"})
    assert r.status_code == 200
    assert sent[0]["value"] == {"action": {"type": "Action.Execute", "verb": "showRun", "data": {"run": "r7"}},
                                "trigger": "automatic"}
    r = client.post("/api/card-action", json={"as": "prince", "message_id": mid, "trigger": "automatic"})
    assert r.status_code == 400 and len(sent) == 1                       # Prince sees the base card
    assert client.post("/api/card-action", json={"as": "prince", "message_id": mid, "verb": "x",
                                                 "trigger": "sometimes"}).status_code == 400


def test_max_errors_are_passed_on(with_card_max):
    client, _, answers = with_card_max
    mid = card_message(client.app.state.conn)["id"]
    err = {"statusCode": 400, "type": "application/vnd.microsoft.error", "value": {"code": "BadRequest", "message": "expired"}}
    answers += [(200, err), (500, None), (0, None), (200, {"statusCode": 200, "type": "text/plain", "value": "x"}),
                (200, {"statusCode": 200, "type": CARD_TYPE, "value": "not a card"})]
    press = lambda: client.post("/api/card-action", json={"as": "prince", "message_id": mid, "verb": "stop"})  # noqa: E731
    r = press()
    assert r.status_code == 400 and r.json() == err
    assert press().status_code == 500
    assert press().status_code == 502                                    # not reachable
    assert press().status_code == 502 and press().status_code == 502     # answers Teams can't show


def test_card_actions_only_for_people_who_can_see_the_message(with_card_max):
    client, sent, _ = with_card_max
    db = client.app.state.conn
    mid = card_message(db, where="max-prince")["id"]
    press = lambda who, m=mid: client.post("/api/card-action", json={"as": who, "message_id": m, "verb": "stop"})  # noqa: E731
    assert press("praga").status_code == 403
    assert press("max").status_code == 403
    assert press("nobody").status_code == 404
    assert press("prince", "999").status_code == 404
    no_card = store.post(db, "max", "chat", "max-prince", "Just text")["id"]
    persons = store.post(db, "prince", "chat", "max-prince", "hi",
                         attachments=[{"contentType": CARD_TYPE, "content": working_card("prince")}])["id"]
    assert press("prince", no_card).status_code == 400 and press("prince", persons).status_code == 400
    assert client.post("/api/card-action", json={"as": "prince", "message_id": mid}).status_code == 400   # no verb
    assert sent == []


def test_card_actions_fail_clearly_when_max_is_not_there(client):
    mid = card_message(client.app.state.conn)["id"]
    assert client.post("/api/card-action", json={"as": "prince", "message_id": mid, "verb": "stop"}).status_code == 503


def test_state_says_how_teams_knows_me(client):
    me = client.get("/api/state", params={"as": "rachitaa"}).json()["me"]
    assert me["teams_id"] == bot_connector.user_id("rachitaa")
    owners = {t["id"]: t["owners"] for t in client.get("/api/state", params={"as": "rachitaa"}).json()["teams"]}
    assert owners == {"planning": ["prince"], "sales": ["rachitaa"]}


def test_max_own_feedback_form_is_fetched_from_max_like_teams_does(with_max, monkeypatch):
    client, sent = with_max
    form = {"type": "AdaptiveCard", "version": "1.5", "body": [{"type": "Input.Text", "id": "feedbackText"}],
            "actions": [{"type": "Action.Submit", "title": "Submit"}]}
    asked = []

    async def fake_invoke(bot_url, activity):
        asked.append(activity)
        return 200, {"task": {"type": "continue", "value": {"title": "Tell Max what went wrong", "card": {
            "contentType": "application/vnd.microsoft.card.adaptive", "content": form}}}}

    monkeypatch.setattr(bot_connector, "invoke", fake_invoke)
    db = client.app.state.conn
    mid = answer(db, feedback=2)["id"]
    r = client.post("/api/feedback-form", json={"as": "praga", "message_id": mid, "reaction": "dislike"})
    assert r.status_code == 200 and r.json() == {"title": "Tell Max what went wrong", "card": form}
    assert asked[0]["name"] == "message/fetchTask" and asked[0]["replyToId"] == mid
    # Teams' own form: no fetch (400); the form's inputs go to Max with the submit
    assert client.post("/api/feedback-form", json={"as": "praga", "message_id": answer(db)["id"],
                                                    "reaction": "dislike"}).status_code == 400
    r = client.post("/api/feedback", json={"as": "praga", "message_id": mid, "reaction": "dislike",
                                           "inputs": {"feedbackText": "old numbers", "next_time": "true"}})
    assert r.status_code == 200
    assert json.loads(sent[0][1]["value"]["actionValue"]["feedback"]) == {"feedbackText": "old numbers",
                                                                         "next_time": "true"}


def test_a_broken_form_from_max_is_a_clear_error(with_max, monkeypatch):
    client, _ = with_max

    async def no_form(bot_url, activity):
        return 200, {"task": {"type": "message", "value": "nope"}}

    monkeypatch.setattr(bot_connector, "invoke", no_form)
    mid = answer(client.app.state.conn, feedback=2)["id"]
    assert client.post("/api/feedback-form", json={"as": "praga", "message_id": mid,
                                                    "reaction": "like"}).status_code == 502


def test_someone_leaving_a_team_tells_max_like_teams(with_max):
    client, sent = with_max
    r = client.post("/api/members", json={"team": "sales", "person": "omar", "action": "remove"})
    assert r.status_code == 200 and r.json() == {"changed": True, "max": 200}
    _, a = sent[0]
    assert a["type"] == "conversationUpdate" and a["channelData"]["eventType"] == "teamMemberRemoved"
    assert a["membersRemoved"][0]["aadObjectId"] == bot_connector.guid("user", "omar")
    assert a["conversation"]["id"] == "19:sa-general@thread.tacv2"          # a team's id is its General channel
    db = client.app.state.conn
    assert "omar" not in store.members_of(db, "channel", "sa-accounts")
    assert client.post("/api/members", json={"team": "sales", "person": "omar", "action": "remove"}).json() == \
        {"changed": False, "max": None}                                       # nothing changed: Max isn't told
    r = client.post("/api/members", json={"team": "sales", "person": "omar", "action": "add"})
    assert r.json()["changed"] and sent[-1][1]["membersAdded"][0]["name"] == "Omar Haddad"
    assert "omar" in store.members_of(db, "channel", "sa-accounts")


def test_member_changes_are_checked(with_max):
    client, _ = with_max
    assert client.post("/api/members", json={"team": "sales", "person": "omar", "action": "fire"}).status_code == 422
    assert client.post("/api/members", json={"team": "nope", "person": "omar", "action": "add"}).status_code == 404
    assert client.post("/api/members", json={"team": "sales", "person": "max", "action": "remove"}).status_code == 400
