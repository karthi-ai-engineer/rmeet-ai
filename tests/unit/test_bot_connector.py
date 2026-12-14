"""Fake Microsoft bot service: what Max receives, and what Max can send back (real Bot Framework contract)."""

import json

import pytest
from fastapi.testclient import TestClient
from microsoft_teams.api.activities import ActivityTypeAdapter

from teams_sim.cloud import bot_connector as bc
from teams_sim.cloud import store
from teams_sim.server import create_app

SU = "http://127.0.0.1:5100/"


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(db_path=tmp_path / "teams_sim.db", bot_url=None)) as c:
        yield c


@pytest.fixture
def db(client):
    return client.app.state.conn


# ---------------------------------------------------------------- who gets sent to Max

def test_max_gets_every_message_in_its_own_chat(db):
    msg = store.post(db, "prince", "chat", "max-prince", "hello")
    assert bc.should_deliver(db, msg)


def test_max_gets_every_message_of_places_he_is_in(db):
    """Step 6b: the install grants resource-specific consent, so Max gets all messages there and decides himself."""
    plain = store.post(db, "prince", "channel", "pp-models", "no mention")
    tagged = store.post(db, "prince", "channel", "pp-models", "@Max hi", mentions=["max"])
    group_plain = store.post(db, "prince", "chat", "sync", "hi all")
    assert bc.should_deliver(db, plain) and bc.should_deliver(db, tagged) and bc.should_deliver(db, group_plain)
    act = bc.build_activity(db, plain, "http://x/")
    assert not any(e["type"] == "mention" for e in act["entities"])          # but it doesn't mention Max


def test_a_quote_reply_carries_teams_quoted_reply_entity(db):
    answer = store.post(db, "max", "chat", "sync", "The launch is on Mon 18 Jan")
    reply = store.post(db, "praga", "chat", "sync", "and the old date?", quote_id=answer["id"])
    q = next(e for e in bc.build_activity(db, reply, "http://x/")["entities"] if e["type"] == "quotedReply")
    assert q["quotedReply"]["messageId"] == answer["id"] and q["quotedReply"]["senderId"] == bc.BOT_ID


def test_max_never_gets_its_own_messages(db):
    msg = store.post(db, "max", "chat", "max-prince", "Hi Prince")
    assert not bc.should_deliver(db, msg)


def test_max_not_sent_messages_from_chats_it_is_not_in(db):
    msg = store.post(db, "prince", "chat", "prince-praga", "@Max hi", mentions=["max"])
    assert not bc.should_deliver(db, msg)


# ---------------------------------------------------------------- the activity Max receives

def test_channel_mention_activity_matches_the_teams_schema(db):
    root = store.post(db, "prince", "channel", "pp-models", "Launch moved")
    msg = store.post(db, "rachitaa", "channel", "pp-models", "@Max does Northwind know?", thread_id=root["id"], mentions=["max"])
    a = bc.build_activity(db, msg, SU)
    assert a["type"] == "message" and a["id"] == msg["id"] and a["channelId"] == "msteams"
    assert a["serviceUrl"] == SU
    assert a["conversation"]["conversationType"] == "channel"
    assert a["conversation"]["id"] == f"19:pp-models@thread.tacv2;messageid={root['id']}"   # replies go into the thread
    assert a["text"] == "<at>Max</at> does Northwind know?"
    assert a["entities"][0] == {"type": "mention", "text": "<at>Max</at>",
                                "mentioned": {"id": a["recipient"]["id"], "name": "Max"}}
    assert a["channelData"]["channel"]["id"] == "19:pp-models@thread.tacv2"
    assert a["channelData"]["team"]["name"] == "Product Planning"
    assert a["from"]["name"] == "Rachitaa" and a["from"]["aadObjectId"]
    parsed = ActivityTypeAdapter.validate_python(a)                    # the SDK's own model accepts it
    assert parsed.is_recipient_mentioned()


def test_personal_chat_activity(db):
    msg = store.post(db, "praga", "chat", "max-praga", "hello")
    a = bc.build_activity(db, msg, SU)
    assert a["conversation"]["conversationType"] == "personal"
    assert a["conversation"]["id"] == "a:max-praga"
    assert a["text"] == "hello" and a.get("entities", []) == []
    ActivityTypeAdapter.validate_python(a)


def test_group_chat_activity(db):
    msg = store.post(db, "prince", "chat", "sync", "@Max when is launch?", mentions=["max"])
    a = bc.build_activity(db, msg, SU)
    assert a["conversation"]["conversationType"] == "groupChat" and a["conversation"]["isGroup"] is True
    assert a["conversation"]["id"] == "19:sync@thread.v2"
    ActivityTypeAdapter.validate_python(a)


def test_conversation_ids_round_trip():
    assert bc.parse_conversation("19:pp-models@thread.tacv2;messageid=123") == ("channel", "pp-models", "123")
    assert bc.parse_conversation("19:pp-models@thread.tacv2") == ("channel", "pp-models", None)
    assert bc.parse_conversation("19:sync@thread.v2") == ("chat", "sync", None)
    assert bc.parse_conversation("a:max-prince") == ("chat", "max-prince", None)
    with pytest.raises(ValueError):
        bc.parse_conversation("garbage")


# ---------------------------------------------------------------- what Max sends back

def bot_send(client, conv, body):
    return client.post(f"/v3/conversations/{conv}/activities", json={"type": "message", **body})


def test_reply_lands_in_the_right_thread_and_goes_live(client, db):
    root = store.post(db, "prince", "channel", "pp-models", "@Max hi", mentions=["max"])
    with client.websocket_connect("/api/live?as=rachitaa") as ws:
        r = bot_send(client, f"19:pp-models@thread.tacv2;messageid={root['id']}", {"text": "Hi Prince 👋"})
        assert r.status_code in (200, 201)
        new_id = r.json()["id"]
        event = ws.receive_json()
    assert event["type"] == "message" and event["message"]["id"] == new_id
    thread = next(t for t in store.channel_threads(db, "pp-models") if t["id"] == root["id"])
    assert thread["replies"][-1]["author"] == "max" and thread["replies"][-1]["text"] == "Hi Prince 👋"


def test_reply_in_personal_chat(client, db):
    r = bot_send(client, "a:max-prince", {"text": "Hi Prince"})
    assert store.chat_messages(db, "max-prince")[-1]["id"] == r.json()["id"]


def test_quoted_reply_is_understood(client, db):
    msg = store.post(db, "prince", "chat", "max-prince", "hello")
    r = bot_send(client, "a:max-prince", {"text": f'<quoted messageId="{msg["id"]}"/> Hi!',
                                          "entities": [{"type": "quotedReply", "quotedReply": {"messageId": msg["id"]}}]})
    saved = store.get_message(db, r.json()["id"])
    assert saved["text"] == "Hi!" and saved["quote"]["id"] == msg["id"]


def test_cards_are_kept(client, db):
    card = {"contentType": "application/vnd.microsoft.card.adaptive", "content": {"type": "AdaptiveCard", "version": "1.5", "body": []}}
    r = bot_send(client, "a:max-prince", {"attachments": [card]})
    assert store.get_message(db, r.json()["id"])["attachments"] == [card]


def test_update_and_delete_own_message(client, db):
    mid = bot_send(client, "a:max-prince", {"text": "Working…"}).json()["id"]
    r = client.put(f"/v3/conversations/a:max-prince/activities/{mid}", json={"type": "message", "id": mid, "text": "Done ✅"})
    assert r.status_code == 200 and r.json()["id"] == mid
    assert store.get_message(db, mid)["text"] == "Done ✅"
    assert client.delete(f"/v3/conversations/a:max-prince/activities/{mid}").status_code == 200
    assert store.get_message(db, mid)["deleted"] == 1


def test_a_working_card_that_becomes_the_answer_gets_its_feedback_and_ai_label(client, db):
    """Found by the memory test (1 Dec 2026): an edit replaces the whole activity, also 👍/👎 and the AI label."""
    mid = bot_send(client, "a:max-prince", {"text": "Working…"}).json()["id"]
    assert store.get_message(db, mid)["feedback"] == 0
    client.put(f"/v3/conversations/a:max-prince/activities/{mid}", json={
        "type": "message", "id": mid, "text": "The answer",
        "channelData": {"feedbackLoop": {"type": "custom"}},
        "entities": [{"type": "https://schema.org/Message", "@type": "Message", "@context": "https://schema.org",
                      "additionalType": ["AIGeneratedContent"]}]})
    msg = store.get_message(db, mid)
    assert msg["feedback"] == 2 and msg["ai_label"] == 1


def test_cannot_change_someone_elses_message(client, db):
    msg = store.post(db, "prince", "chat", "max-prince", "mine")
    assert client.put(f"/v3/conversations/a:max-prince/activities/{msg['id']}",
                      json={"type": "message", "text": "hacked"}).status_code == 403
    assert client.delete(f"/v3/conversations/a:max-prince/activities/{msg['id']}").status_code == 403


def test_cannot_post_where_max_is_not(client):
    assert bot_send(client, "19:prince-praga@thread.v2", {"text": "hi"}).status_code == 403
    assert bot_send(client, "19:nope@thread.tacv2", {"text": "hi"}).status_code == 404


def test_typing_and_streaming_go_live_only(client, db):
    before = len(store.chat_messages(db, "max-prince"))
    with client.websocket_connect("/api/live?as=prince") as ws:
        assert bot_send(client, "a:max-prince", {"type": "typing"}).status_code in (200, 201)
        assert ws.receive_json()["type"] == "typing"
        first = client.post("/v3/conversations/a:max-prince/activities", json={
            "type": "typing", "text": "Thinking",
            "entities": [{"type": "streaminfo", "streamType": "informative", "streamSequence": 1}]}).json()
        sid = first["id"]
        client.post("/v3/conversations/a:max-prince/activities", json={
            "type": "typing", "text": "Hi Pri", "id": sid,
            "entities": [{"type": "streaminfo", "streamId": sid, "streamType": "streaming", "streamSequence": 2}]})
        client.post("/v3/conversations/a:max-prince/activities", json={
            "type": "message", "text": "Hi Prince", "id": sid,
            "entities": [{"type": "streaminfo", "streamId": sid, "streamType": "final"}]})
        events = [ws.receive_json() for _ in range(3)]
    assert [e["type"] for e in events] == ["stream", "stream", "message"]
    assert events[1]["text"] == "Hi Pri"
    msgs = store.chat_messages(db, "max-prince")
    assert len(msgs) == before + 1 and msgs[-1]["text"] == "Hi Prince"          # one message, not one per chunk


# ---------------------------------------------------------------- review fixes (27 Nov 2026)

def test_cannot_change_a_message_through_another_conversation(client, db):
    mid = bot_send(client, "a:max-prince", {"text": "for Prince only"}).json()["id"]
    with client.websocket_connect("/api/live?as=rachitaa") as ws:
        assert client.put(f"/v3/conversations/a:max-rachitaa/activities/{mid}",
                          json={"type": "message", "text": "leak"}).status_code == 404
        assert client.delete(f"/v3/conversations/a:max-rachitaa/activities/{mid}").status_code == 404
        bot_send(client, "a:max-rachitaa", {"text": "marker"})
        assert ws.receive_json()["message"]["text"] == "marker"        # nothing about Prince's message came first
    assert store.get_message(db, mid)["text"] == "for Prince only"


def test_update_goes_to_the_people_of_that_place(client, db):
    mid = bot_send(client, "a:max-prince", {"text": "v1"}).json()["id"]
    with client.websocket_connect("/api/live?as=prince") as ws:
        client.put(f"/v3/conversations/a:max-prince/activities/{mid}", json={"type": "message", "text": "v2"})
        event = ws.receive_json()
    assert event["type"] == "update" and event["message"]["text"] == "v2"


def stream_post(client, conv, body):
    return client.post(f"/v3/conversations/{conv}/activities", json=body)


def test_streamed_answer_keeps_one_id_from_first_chunk_to_edit(client, db):
    first = stream_post(client, "a:max-prince", {"type": "typing", "text": "Thinking",
                        "entities": [{"type": "streaminfo", "streamType": "informative", "streamSequence": 1}]})
    sid = first.json()["id"]
    assert sid.isdigit()                                               # a real message id, like Teams
    final = stream_post(client, "a:max-prince", {"type": "message", "text": "Done", "id": sid,
                        "entities": [{"type": "streaminfo", "streamId": sid, "streamType": "final"}]})
    assert final.json()["id"] == sid
    assert client.put(f"/v3/conversations/a:max-prince/activities/{sid}",
                      json={"type": "message", "text": "Done ✅"}).status_code == 200
    assert store.get_message(db, sid)["text"] == "Done ✅"


def test_streaming_only_in_one_to_one_chats(client):
    for conv in ("19:sync@thread.v2", "19:pp-models@thread.tacv2"):
        r = stream_post(client, conv, {"type": "typing", "text": "x",
                        "entities": [{"type": "streaminfo", "streamType": "informative", "streamSequence": 1}]})
        assert r.status_code == 403


AI_ENTITY = {"type": "https://schema.org/Message", "@type": "Message", "@context": "https://schema.org",
             "additionalType": ["AIGeneratedContent"]}


def test_ai_label_and_feedback_only_when_the_bot_asks(client, db):
    plain = bot_send(client, "a:max-prince", {"text": "Hi"}).json()["id"]
    ai = bot_send(client, "a:max-prince", {"text": "Answer", "entities": [AI_ENTITY],
                                           "channelData": {"feedbackLoop": {"type": "default"}}}).json()["id"]
    legacy = bot_send(client, "a:max-prince", {"text": "Answer", "channelData": {"feedbackLoopEnabled": True}}).json()["id"]
    assert (store.get_message(db, plain)["ai_label"], store.get_message(db, plain)["feedback"]) == (0, 0)
    assert (store.get_message(db, ai)["ai_label"], store.get_message(db, ai)["feedback"]) == (1, 1)
    assert store.get_message(db, legacy)["feedback"] == 1


def test_max_can_only_mention_people_in_the_place(client, db):
    praga = bc.user_id("praga")
    mid = bot_send(client, "a:max-prince", {"text": "<at>Praga</at> hi",
                                            "entities": [{"type": "mention", "text": "<at>Praga</at>",
                                                          "mentioned": {"id": praga, "name": "Praga"}}]}).json()["id"]
    assert store.get_message(db, mid)["mentions"] == []


def test_team_id_is_the_general_channel(client, db):
    msg = store.post(db, "prince", "channel", "pp-models", "@Max hi", mentions=["max"])
    team_id = bc.build_activity(db, msg, SU)["channelData"]["team"]["id"]
    assert team_id == "19:pp-general@thread.tacv2"                     # in Teams the team id is General's id
    r = bot_send(client, team_id, {"text": "Hello General"})
    assert store.get_message(db, r.json()["id"])["where_id"] == "pp-general"


def test_reply_to_a_channel_message_goes_into_its_thread(client, db):
    root = store.post(db, "prince", "channel", "pp-models", "root")
    reply = store.post(db, "rachitaa", "channel", "pp-models", "reply", thread_id=root["id"])
    a = client.post(f"/v3/conversations/19:pp-models@thread.tacv2/activities/{reply['id']}",
                    json={"type": "message", "text": "via path"}).json()["id"]
    b = bot_send(client, "19:pp-models@thread.tacv2", {"text": "via replyToId", "replyToId": root["id"]}).json()["id"]
    assert store.get_message(db, a)["thread_id"] == root["id"]
    assert store.get_message(db, b)["thread_id"] == root["id"]


def test_conversation_ids_are_strict(client):
    assert bot_send(client, "a:sync", {"text": "x"}).status_code == 404            # a group chat isn't "a:"
    assert bot_send(client, "19:max-prince@thread.v2", {"text": "x"}).status_code == 404


def test_only_json_requests(client):
    r = client.post("/v3/conversations/a:max-prince/activities", content='{"type":"message","text":"x"}',
                    headers={"content-type": "text/plain"})
    assert r.status_code == 415


def test_stream_timeout_fallback_finishes_the_answer(client, db):
    """The SDK's fallback after a stream times out: PUT the final text onto the stream id (no streaminfo)."""
    sid = stream_post(client, "a:max-prince", {"type": "typing", "text": "Thinking",
                      "entities": [{"type": "streaminfo", "streamType": "informative", "streamSequence": 1}]}).json()["id"]
    with client.websocket_connect("/api/live?as=prince") as ws:
        r = client.put(f"/v3/conversations/a:max-prince/activities/{sid}",
                       json={"type": "message", "id": sid, "text": "Final answer", "entities": [AI_ENTITY]})
        event = ws.receive_json()
    assert r.status_code == 200
    assert event["type"] == "message" and event["stream_id"] == sid
    saved = store.get_message(db, sid)
    assert saved["pending"] == 0 and saved["edited_at"] is None and saved["ai_label"] == 1
    assert store.chat_messages(db, "max-prince")[-1]["id"] == sid


def test_typing_ignores_reply_to(client):
    r = bot_send(client, "19:pp-models@thread.tacv2", {"type": "typing", "replyToId": "999"})
    assert r.status_code in (200, 201)


def test_half_streamed_answers_are_cleared_on_start(tmp_path):
    from teams_sim.server import create_app

    path = tmp_path / "teams_sim.db"
    conn = store.connect(path)
    draft = store.post(conn, "max", "chat", "max-prince", "", pending=True)
    conn.close()
    with TestClient(create_app(db_path=path, bot_url=None)) as c:
        with pytest.raises(store.NotFound):
            store.get_message(c.app.state.conn, draft["id"])


# ---------------------------------------------------------------- Step 5: citations (Teams' own entity)

def cited(*claims):
    return {**AI_ENTITY, "citation": [
        {"@type": "Claim", "position": n, "appearance": {"@type": "DigitalDocument", "name": name, "abstract": quote,
                                                         "url": url, "keywords": ["Pricing", "20 Nov"],
                                                         "encodingFormat": "application/vnd.microsoft.card.adaptive"}}
        for n, name, quote, url in claims]}


LINK = "https://teams.microsoft.com/l/message/19%3App-pricing%40thread.tacv2/123?groupId=g&parentMessageId=123"


def test_citations_are_kept_and_served(client, db):
    body = {"text": "Old price [1]. Up 5% [2].", "entities": [cited((2, "Price sheet", "+5%", "javascript:alert(1)"),
                                                                     (1, "Pricing thread", "Old price", LINK))]}
    mid = bot_send(client, "a:max-prince", body).json()["id"]
    msg = client.get("/api/chats/max-prince/messages", params={"as": "prince"}).json()[-1]
    assert msg["id"] == mid and msg["citations"] == [
        {"n": 1, "title": "Pricing thread", "abstract": "Old price", "url": LINK, "keywords": ["Pricing", "20 Nov"]},
        {"n": 2, "title": "Price sheet", "abstract": "+5%", "url": None, "keywords": ["Pricing", "20 Nov"]}]  # web links only


def test_citations_of_a_streamed_answer_and_an_edit(client, db):
    sid = stream_post(client, "a:max-prince", {"type": "typing", "text": "Thinking",
                      "entities": [{"type": "streaminfo", "streamType": "informative", "streamSequence": 1}]}).json()["id"]
    stream_post(client, "a:max-prince", {"type": "message", "text": "Old price [1].", "id": sid, "entities": [
        {"type": "streaminfo", "streamId": sid, "streamType": "final"}, cited((1, "Pricing thread", "Old price", LINK))]})
    assert [c["n"] for c in store.get_message(db, sid)["citations"]] == [1]
    client.put(f"/v3/conversations/a:max-prince/activities/{sid}", json={"type": "message", "text": "Corrected"})
    assert store.get_message(db, sid)["citations"] == []                # an update replaces the whole message


def test_channel_answer_with_citations(client, db):
    root = store.post(db, "rachitaa", "channel", "pp-pricing", "@Max price?", mentions=["max"])
    mid = bot_send(client, f"19:pp-pricing@thread.tacv2;messageid={root['id']}",
                   {"text": "Old price [1].", "entities": [cited((1, "Pricing thread", "Old price", LINK))]}).json()["id"]
    thread = next(t for t in client.get("/api/channels/pp-pricing/threads", params={"as": "prince"}).json()
                  if t["id"] == root["id"])
    assert thread["replies"][-1]["id"] == mid and thread["replies"][-1]["citations"][0]["title"] == "Pricing thread"


def test_the_feedback_invoke_is_what_teams_sends(db):
    from microsoft_teams.api.activities import ActivityTypeAdapter
    from microsoft_teams.api.activities.invoke.message.submit_action import MessageSubmitActionInvokeActivity

    root = store.post(db, "rachitaa", "channel", "pp-pricing", "@Max price?", mentions=["max"])
    answer = store.post(db, "max", "channel", "pp-pricing", "Old price", thread_id=root["id"], feedback=True)
    a = bc.build_feedback_invoke(db, answer, "prince", "dislike", "old numbers", SU)
    assert a["type"] == "invoke" and a["name"] == "message/submitAction" and a["replyToId"] == answer["id"]
    assert a["from"]["name"] == "Prince" and a["recipient"]["id"] == bc.BOT_ID and a["serviceUrl"] == SU
    assert a["conversation"]["id"] == f"19:pp-pricing@thread.tacv2;messageid={root['id']}"
    assert a["value"] == {"actionName": "feedback",
                          "actionValue": {"reaction": "dislike", "feedback": '{"feedbackText": "old numbers"}'}}
    assert "text" not in a
    parsed = ActivityTypeAdapter.validate_python(a)                    # the SDK routes it to its feedback handler
    assert isinstance(parsed, MessageSubmitActionInvokeActivity)
    assert parsed.value.action_value.reaction == "dislike"


# ---------------------------------------------------------------- Step 6: conversation members, card invokes

def test_conversation_members_are_the_people_of_the_place(client):
    from microsoft_teams.api import TeamsChannelAccount

    members = client.get("/v3/conversations/19:pp-pricing@thread.tacv2;messageid=123/members").json()
    by_name = {m["name"]: m for m in members}
    assert set(by_name) == {"Prince", "Rachitaa", "Karthi", "Kenji Mori", "Sven Lund", "Aiko Tanaka", "Lena Fischer"}
    assert bc.BOT_ID not in {m["id"] for m in members}                          # the bot is never listed
    kenji = next(m for m in members if m["name"].startswith("Kenji"))
    assert kenji == {"id": bc.user_id("kenji"), "name": kenji["name"], "aadObjectId": bc.guid("user", "kenji"),
                     "givenName": "Kenji", "surname": kenji["name"].split(" ", 1)[1], "email": "kenji@thirdwave.example",
                     "userPrincipalName": "kenji@thirdwave.example", "tenantId": bc.TENANT_ID, "userRole": "user"}
    assert TeamsChannelAccount.model_validate(kenji).aad_object_id == bc.guid("user", "kenji")   # the SDK reads it
    # the same without a thread, a private channel, a group chat and the 1:1 chat
    assert client.get("/v3/conversations/19:pp-pricing@thread.tacv2/members").json() == members
    assert {m["name"] for m in client.get("/v3/conversations/19:pp-budget@thread.tacv2/members").json()} == {"Prince", "Karthi"}
    assert {m["name"] for m in client.get("/v3/conversations/19:sync@thread.v2/members").json()} == {"Prince", "Praga", "Rachitaa"}
    assert [m["name"] for m in client.get("/v3/conversations/a:max-praga/members").json()] == ["Praga"]


def test_conversation_members_only_where_max_is(client):
    assert client.get("/v3/conversations/19:prince-praga@thread.v2/members").status_code == 403   # Max not in it
    assert client.get("/v3/conversations/19:nope@thread.tacv2/members").status_code == 404
    assert client.get("/v3/conversations/garbage/members").status_code == 400


def test_one_member_and_paged_members(client):
    from microsoft_teams.api.models.conversation.paged_members_result import PagedMembersResult

    conv = "19:pp-models@thread.tacv2"
    assert client.get(f"/v3/conversations/{conv}/members/{bc.user_id('rachitaa')}").json()["name"] == "Rachitaa"
    assert client.get(f"/v3/conversations/{conv}/members/{bc.guid('user', 'rachitaa')}").json()["name"] == "Rachitaa"
    assert client.get(f"/v3/conversations/{conv}/members/{bc.user_id('praga')}").status_code == 404   # not in that team
    everyone = client.get(f"/v3/conversations/{conv}/members").json()
    pages, token = [], None
    while True:
        params = {"pageSize": 3, **({"continuationToken": token} if token else {})}
        page = client.get(f"/v3/conversations/{conv}/pagedMembers", params=params).json()
        PagedMembersResult.model_validate(page)
        pages += page["members"]
        token = page.get("continuationToken")
        if not token:
            break
    assert pages == everyone and len(everyone) > 3
    assert client.get(f"/v3/conversations/{conv}/pagedmembers").json()["members"] == everyone


def stop_card(asker: str) -> dict:
    return {"type": "AdaptiveCard", "version": "1.5", "body": [{"type": "TextBlock", "text": "Working on it"}],
            "refresh": {"action": {"type": "Action.Execute", "verb": "refreshRun", "data": {"run": "r1"}},
                        "userIds": [bc.user_id(asker)]}}


def test_the_card_invoke_is_what_teams_sends(db):
    from microsoft_teams.api import AdaptiveCardInvokeActivity

    root = store.post(db, "prince", "channel", "pp-pricing", "@Max long task", mentions=["max"])
    msg = store.post(db, "max", "channel", "pp-pricing", "", thread_id=root["id"],
                     attachments=[{"contentType": bc.CARD, "content": stop_card("prince")}])
    a = bc.build_card_invoke(db, msg, "rachitaa", "stop", {"run": "r1"}, "manual", SU)
    assert a["type"] == "invoke" and a["name"] == "adaptiveCard/action" and a["replyToId"] == msg["id"]
    assert a["value"] == {"action": {"type": "Action.Execute", "verb": "stop", "data": {"run": "r1"}}, "trigger": "manual"}
    assert a["from"] == {"id": bc.user_id("rachitaa"), "name": "Rachitaa", "aadObjectId": bc.guid("user", "rachitaa")}
    assert a["recipient"]["id"] == bc.BOT_ID and a["serviceUrl"] == SU and a["channelId"] == "msteams"
    assert a["conversation"]["id"] == f"19:pp-pricing@thread.tacv2;messageid={root['id']}"
    assert a["channelData"]["team"]["aadGroupId"] == bc.guid("team", "planning") and "text" not in a
    parsed = AdaptiveCardInvokeActivity.model_validate(a)                  # the Teams SDK reads it
    assert parsed.value.action.verb == "stop" and parsed.value.action.data == {"run": "r1"}
    assert parsed.value.trigger == "manual" and parsed.from_.id == bc.user_id("rachitaa")
    chat = store.post(db, "max", "chat", "max-praga", "", attachments=[{"contentType": bc.CARD, "content": stop_card("praga")}])
    b = bc.build_card_invoke(db, chat, "praga", "refreshRun", {"run": "r1"}, "automatic", SU)
    assert b["conversation"] == {"id": "a:max-praga", "conversationType": "personal", "tenantId": bc.TENANT_ID}
    assert AdaptiveCardInvokeActivity.model_validate(b).value.trigger == "automatic"


def test_who_a_card_refreshes_for(db):
    card = stop_card("prince")
    assert bc.refreshes_for(card, "prince") and not bc.refreshes_for(card, "rachitaa")
    assert not bc.refreshes_for({"type": "AdaptiveCard"}, "prince")
    assert not bc.refreshes_for({**card, "refresh": {"action": {"type": "Action.Submit"}, "userIds": [bc.user_id("prince")]}}, "prince")
    assert bc.card_of({"attachments": [{"contentType": "image/png"}, {"contentType": bc.CARD, "content": card}]}) == card
    assert bc.card_of({"attachments": []}) is None


def test_a_custom_feedback_loop_is_remembered_as_max_own_form(client, db):
    mid = bot_send(client, "a:max-prince", {"text": "Answer", "channelData": {"feedbackLoop": {"type": "custom"}}}).json()["id"]
    assert store.get_message(db, mid)["feedback"] == bc.FEEDBACK_CUSTOM


def test_the_feedback_form_invoke_is_what_teams_sends(db):
    """Teams' custom feedback loop: a 👎 click asks the bot for its form (message/fetchTask); the SDK must route it."""
    from microsoft_teams.api.activities import ActivityTypeAdapter
    from microsoft_teams.api.activities.invoke.message.fetch_task import MessageFetchTaskInvokeActivity

    answer = store.post(db, "max", "chat", "max-prince", "Old price", feedback=2)
    a = bc.build_feedback_form_invoke(db, answer, "prince", "dislike", SU)
    assert a["name"] == "message/fetchTask" and a["replyToId"] == answer["id"]
    assert a["value"] == {"data": {"actionName": "feedback", "actionValue": {"reaction": "dislike"}}}
    parsed = ActivityTypeAdapter.validate_python(a)
    assert isinstance(parsed, MessageFetchTaskInvokeActivity) and parsed.value.data.action_value.reaction == "dislike"
    sub = bc.build_feedback_invoke(db, answer, "prince", "dislike", "", SU,
                                   inputs={"feedbackText": "old numbers", "next_time": "true"})
    assert json.loads(sub["value"]["actionValue"]["feedback"]) == {"feedbackText": "old numbers", "next_time": "true"}


def test_max_can_open_a_persons_1_1_chat_himself(client, db):
    """Bot Framework "create conversation" (Step 7 review #5: private cards go to the 1:1 chat)."""
    r = client.post("/v3/conversations", json={"members": [{"id": bc.guid("user", "prince"),
                                                            "aadObjectId": bc.guid("user", "prince")}]})
    assert r.status_code == 200 and r.json()["id"] == "a:max-prince"
    assert client.post("/v3/conversations", json={"members": [{"id": bc.user_id("prince")}]}).json()["id"] == \
        "a:max-prince"
    assert client.post("/v3/conversations", json={"members": [{"id": "nobody"}]}).status_code == 404
    assert client.post("/v3/conversations", json={"isGroup": True, "members": [{"id": bc.user_id("prince")}]}
                       ).status_code == 400
