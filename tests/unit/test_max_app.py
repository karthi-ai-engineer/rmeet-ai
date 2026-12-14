"""Max's app setup: simulator mode can never use real credentials or be reached from outside this PC;
real-Teams mode always checks Microsoft's signature."""

import pytest
from fastapi.testclient import TestClient

from max.app import SIM_UNSAFE_ENV, build_app
from max.config import load_teams_settings

LOCAL = ("127.0.0.1", 50000)


@pytest.fixture
def clean_env(monkeypatch):
    for k in [*SIM_UNSAFE_ENV, "TEAMS_MODE", "BOT_PORT"]:
        monkeypatch.delenv(k, raising=False)
    return monkeypatch


def sim():
    return load_teams_settings(_env_file=None, teams_mode="sim", bot_port=3999)


def test_sim_mode_ignores_real_credentials_from_the_environment(clean_env):
    clean_env.setenv("CLIENT_ID", "11111111-2222-3333-4444-555555555555")
    clean_env.setenv("CLIENT_SECRET", "not-a-real-secret")
    clean_env.setenv("TENANT_ID", "tenant")
    app, _, server = build_app(sim())
    assert app.credentials is None                                   # no real token can ever be fetched
    assert app.options.dangerously_allow_unauthenticated_requests is True
    assert server.config.host == "127.0.0.1"


def test_real_mode_always_checks_signatures(clean_env):
    clean_env.setenv("DANGEROUSLY_ALLOW_UNAUTHENTICATED_REQUESTS", "true")   # a stray line in .env
    s = load_teams_settings(_env_file=None, teams_mode="teams", client_id="11111111-2222-3333-4444-555555555555",
                            client_secret="x" * 12, tenant_id="tenant")
    app, _, _ = build_app(s)
    assert app.options.dangerously_allow_unauthenticated_requests is False
    assert app.credentials is not None


def test_sim_mode_only_answers_this_pc(clean_env):
    _, web, _ = build_app(sim())
    local = TestClient(web, client=LOCAL, base_url="http://127.0.0.1")
    assert local.get("/health").status_code == 200
    assert TestClient(web, client=("192.168.1.20", 50000), base_url="http://127.0.0.1").get("/health").status_code == 403
    assert local.get("/health", headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 403  # tunnels / proxies
    assert local.get("/health", headers={"Forwarded": "for=203.0.113.9"}).status_code == 403


def test_sim_mode_only_takes_json_posts(clean_env):
    _, web, _ = build_app(sim())
    r = TestClient(web, client=LOCAL, base_url="http://127.0.0.1").post("/api/messages", content="{}", headers={"content-type": "text/plain"})
    assert r.status_code == 415


# ---------------------------------------------------------------- Step 5: 👍/👎 and reading a message

class _Knowledge:
    def __init__(self, path):
        import sqlite3
        from max.store import migrate
        self.conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)  # the test client's thread
        self.conn.row_factory = sqlite3.Row
        migrate(self.conn)


def _activity(**extra):
    base = {"type": "message", "id": "1700000000001", "channelId": "msteams", "serviceUrl": "http://127.0.0.1:5100/",
            "from": {"id": "29:u-1", "name": "Rachitaa", "aadObjectId": "aad-rachitaa"},
            "recipient": {"id": "28:max", "name": "Max"},
            "conversation": {"id": "a:max-rachitaa", "conversationType": "personal", "tenantId": "t"}}
    return {**base, **extra}


def test_feedback_from_teams_is_saved_with_its_run(clean_env, tmp_path):
    import json
    from max.store import runs as rs
    k = _Knowledge(tmp_path / "max.db")
    run = rs.new_run(k.conn, conversation="a:max-rachitaa", asker="aad-rachitaa", asker_name="Rachitaa",
                     message_id="q1", question="?", task_type="answer")
    rs.set_answer_id(k.conn, run["id"], "ans-1")
    import asyncio
    app, web, _ = build_app(sim(), knowledge=k)
    asyncio.run(app.initialize())                     # registers the Bot Framework route, like app.start()
    invoke = _activity(type="invoke", name="message/submitAction", replyToId="ans-1",
                       value={"actionName": "feedback", "actionValue": {
                           "reaction": "dislike", "feedback": json.dumps({"feedbackText": "wrong month"})}})
    r = TestClient(web, client=LOCAL, base_url="http://127.0.0.1").post("/api/messages", json=invoke)
    assert r.status_code == 200
    saved = rs.feedback(k.conn, "ans-1")
    assert [(f["reaction"], f["text"], f["run_id"], f["user_id"]) for f in saved] == \
        [("dislike", "wrong month", run["id"], "aad-rachitaa")]


def test_incoming_reads_a_channel_message():
    from microsoft_teams.api import MessageActivity
    from max.app import incoming_from
    a = MessageActivity.model_validate(_activity(
        text="What did we decide?", conversation={"id": "19:pp-general@thread.tacv2;messageid=1700000000001",
                                                  "conversationType": "channel", "isGroup": True},
        channelData={"team": {"id": "19:pp-general@thread.tacv2", "aadGroupId": "team-guid"},
                     "channel": {"id": "19:pp-general@thread.tacv2"}}))
    inc = incoming_from(a)
    assert (inc.conversation_type, inc.team_id, inc.channel_id, inc.thread_root, inc.asker_id) == \
        ("channel", "team-guid", "19:pp-general@thread.tacv2", "1700000000001", "aad-rachitaa")


def test_sim_mode_refuses_other_host_names(clean_env):
    """A web page could point its own name at this PC (DNS rebinding); simulator mode answers only 127.0.0.1/localhost."""
    _, web, _ = build_app(sim())
    assert TestClient(web, client=LOCAL, base_url="http://evil.example").get("/health").status_code == 403
    assert TestClient(web, client=LOCAL, base_url="http://localhost:3978").get("/health").status_code == 200
