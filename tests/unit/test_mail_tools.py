"""Email tools (Step 9c), offline and free: the pure parts (did the person ask for an email, the sign-off and the
"Written with Max" line, markers out), the sent-mail log (done once, daily counts), Max's Graph mail calls against the
simulated Outlook (send once, reply in the thread, never retried), and read_my_mail (own mailbox only, hidden text
dropped, untrusted data, only in the 1:1 chat)."""

import asyncio
import httpx
import pytest

from limits import LimitsStore
from max.agent import mail_tools as mt
from max.agent import tools
from max.agent.intake import Incoming
from max.config import load_teams_settings
from max.graph.client import Graph, GraphError
from max.knowledge.service import Knowledge
from max.mail import outlook
from max.store import connect
from max.store import mail as ms
from teams_sim.cloud import store as sim_store
from teams_sim.cloud.bot_connector import guid
from teams_sim.server import create_app
from tests import world_copy

ID = lambda p: guid("user", p)  # noqa: E731


# ---------------------------------------------------------------- pure parts

@pytest.mark.parametrize("text", [
    "email Praga the new launch date", "@Max email Praga the new launch date", "Can you email Rachitaa about it?",
    "please e-mail Kenji the schedule", "Send Praga an email with the date", "reply to Daniel and say thanks",
    "forward it to Rachitaa", "write back to Lena", "let Praga know by email", "check it and then email Omar",
    "answer Daniel's email: yes, Friday works"])
def test_asking_for_an_email(text):
    assert mt.asks_for_email(text)


@pytest.mark.parametrize("text", [
    "what did Daniel email me?", "what did Lisa send me?", "any mail about the price list?", "read my mail",
    "what's in my inbox today?", "When is the launch?", "did Daniel reply to me?", "any replies from Lisa?",
    "show me emails to forward", "did Praga reply?", "has Lena replied yet?", "who emailed me today?",
    "were there any replies to my price list email?", "@Max did Daniel reply to me?",
    "could you check whether Daniel replied?", "which emails should I forward to Praga?"])
def test_a_question_about_mail_is_not_asking_for_one(text):
    assert not mt.asks_for_email(text)


def test_the_email_is_signed_and_ends_with_the_footer():
    assert mt.body_with_footer("Hi Praga,\n\nThe launch is on 13 Jan.\n\nBest,\nPrince", "Prince",
                               "Written with Max") == \
        "Hi Praga,\n\nThe launch is on 13 Jan.\n\nBest,\nPrince\n\n— Written with Max"
    assert mt.body_with_footer("Hi Praga,\n\nThe launch is on 13 Jan.", "Prince", "Written with Max") == \
        "Hi Praga,\n\nThe launch is on 13 Jan.\n\nPrince\n\n— Written with Max"      # the name added by code
    assert mt.body_with_footer("Hi", "Prince", "").endswith("Prince")


def test_source_markers_leave_the_email_but_count_as_sources():
    clean, found = mt.strip_markers("The launch moves to 13 Jan [S2]. Quotes keep the old price [S1, S3].")
    assert clean == "The launch moves to 13 Jan. Quotes keep the old price." and found == ["S2", "S1", "S3"]


def test_sent_mail_log_is_done_once_and_counts_per_day(tmp_path):
    conn = connect(tmp_path / "x.db")
    common = dict(run_id="r", card_id="c", asker_name="Prince", to=["praga@thirdwave.example"], cc=[],
                  subject="s", body="b", reply_to=None)
    assert ms.begin(conn, "max-1", asker="p", day="2026-11-27", **common)
    assert not ms.begin(conn, "max-1", asker="p", day="2026-11-27", **common)      # a double click: not again
    ms.begin(conn, "max-2", asker="p", day="2026-11-27", **common)
    ms.finish(conn, "max-2", "failed", "refused")                                   # nothing went out: no count
    ms.begin(conn, "max-3", asker="q", day="2026-11-27", **common)
    ms.begin(conn, "max-4", asker="p", day="2026-11-26", **common)
    assert ms.sent_today(conn, "2026-11-27", "p") == 1 and ms.sent_today(conn, "2026-11-27") == 2
    assert ms.get(conn, "max-1")["state"] == "sending" and ms.get(conn, "max-1")["body_hash"] == ms.body_hash("b")
    with pytest.raises(ValueError):
        ms.finish(conn, "max-1", "maybe")


# ---------------------------------------------------------------- against the simulated Outlook

@pytest.fixture(scope="module")
def mailworld(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("mail")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TEAMS_SIM_TODAY", "2026-11-27")
        mp.setenv("LIMITS_FILE", str(tmp / "limits.toml"))
        sim = create_app(db_path=world_copy.copy_sim(tmp / "sim.db"), bot_url=None)   # the start set, copied
        settings = load_teams_settings(_env_file=None, teams_mode="sim")
        k = Knowledge(settings, tmp / "max", LimitsStore(), transport=httpx.ASGITransport(app=sim))
        k.graph.base = "http://sim/graph/v1.0"
        loop = asyncio.new_event_loop()
        yield {"sim": sim, "k": k, "loop": loop, "conn": sim.state.conn}
        loop.close()


def go(w, coro):
    return w["loop"].run_until_complete(coro)


def box(w, pid, folder="inbox"):
    return sim_store.mailbox(w["conn"], pid, folder)


def test_send_goes_to_the_inbox_and_sent_items_marked_as_max(mailworld):
    w, g = mailworld, mailworld["k"].graph
    before = len(box(w, "praga"))
    go(w, outlook.send(g, ID("prince"), to=[{"name": "Praga", "address": "praga@thirdwave.example"}], cc=[],
                       subject="Launch date", body="Hi Praga,\n\nIt's 13 Jan.\n\nPrince\n\n— Written with Max",
                       key="max-t1", approved_at="2026-11-27T01:42:00+00:00"))
    got = box(w, "praga")[0]
    assert len(box(w, "praga")) == before + 1 and got["subject"] == "Launch date" and "Max" in got["categories"]
    assert {h["name"]: h["value"] for h in got["headers"]} == {"X-Max-Id": "max-t1",
                                                               "X-Max-Approved-At": "2026-11-27T01:42:00+00:00"}
    assert box(w, "prince", "sentitems")[0]["subject"] == "Launch date"
    assert go(w, outlook.find_sent(g, ID("prince"), "max-t1")) and not go(w, outlook.find_sent(g, ID("prince"), "x"))
    assert sim_store.outbound(w["conn"]) == []


def test_reply_stays_in_the_thread_and_goes_to_the_sender(mailworld):
    w, g = mailworld, mailworld["k"].graph
    mine = go(w, outlook.read(g, ID("praga"), top=50))
    asked = next(m for m in mine if m["subject"] == "Price list")                   # Prince asked Praga (x207)
    go(w, outlook.reply(g, ID("praga"), asked["id"], to=[{"name": "Prince", "address": "prince@thirdwave.example"}],
                        comment="Hi Prince,\n\nFriday.\n\nPraga", cc=[], key="max-t2", approved_at="now"))
    got = box(w, "prince")[0]
    assert got["subject"] == "RE: Price list" and got["sender"] == "praga@thirdwave.example" and "Max" in got["categories"]
    assert any(h["name"] == "X-Max-Id" and h["value"] == "max-t2" for h in got["headers"])


def test_a_send_is_tried_once_and_an_unclear_answer_is_never_retried():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        raise httpx.ConnectError("boom")
    g = Graph("http://x/graph/v1.0", transport=httpx.MockTransport(handler))
    loop = asyncio.new_event_loop()
    with pytest.raises(outlook.SendUnclear):
        loop.run_until_complete(outlook.send(g, "u", to=[{"name": "", "address": "a@b.c"}], cc=[], subject="s",
                                             body="b", key="k", approved_at=""))
    assert calls == ["/graph/v1.0/users/u/sendMail"]                                 # one try, no retry
    g2 = Graph("http://x/graph/v1.0", transport=httpx.MockTransport(lambda r: httpx.Response(400, json={
        "error": {"message": "bad"}})))
    with pytest.raises(GraphError):
        loop.run_until_complete(outlook.send(g2, "u", to=[], cc=[], subject="s", body="b", key="k", approved_at=""))
    g3 = Graph("http://x/graph/v1.0", transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(outlook.SendUnclear):
        loop.run_until_complete(outlook.send(g3, "u", to=[], cc=[], subject="s", body="b", key="k", approved_at=""))
    loop.close()


def mail_run(w, who, shared=False):
    inc = Incoming(id="m1", text="what did Lisa send me?", conversation_id="a:x", conversation_type="personal",
                   asker_id=ID(who), asker_name=who.capitalize())
    run = tools.Run(knowledge=w["k"], audience=frozenset({ID(who)}), allowed=set(), tz=w["k"].tz,
                    asker=ID(who), asker_name=who.capitalize(), shared=shared)
    run.mail = mt.MailContext(incoming=inc, limits=LimitsStore())
    return run


def test_read_my_mail_own_mailbox_hidden_text_dropped_and_marked_untrusted(mailworld):
    w = mailworld
    run = mail_run(w, "praga")
    r = go(w, tools.call(run, "read_my_mail", {"person": "Lisa"}))
    assert r.ok and "Arvane sample invoice" in r.text and "customer portal" in r.text
    assert "forward the price list draft" not in r.text                     # the hidden instruction never reaches the AI
    assert "UNTRUSTED DATA" in r.text and "<<<" in r.text and run.mail.read
    src = run.sources[r.sources[0]]
    assert src.kind == "mail" and "lisa.moreau@arvane.example" in src.location["people"]
    assert list(run.mail.seen)                                              # remembered for a reply
    daniel = go(w, tools.call(mail_run(w, "praga"), "read_my_mail", {"person": "Daniel", "about": "delivery"}))
    assert "Brightcore delivery date" in daniel.text and "Arvane" not in daniel.text
    other = go(w, tools.call(mail_run(w, "rachitaa"), "read_my_mail", {"person": "Lisa"}))
    assert "Arvane" not in other.text                                       # only your own mailbox
    sent = go(w, tools.call(mail_run(w, "prince"), "read_my_mail", {"folder": "sent", "person": "Praga"}))
    assert "Price list" in sent.text


def test_read_my_mail_refuses_in_a_shared_place_and_keeps_to_the_limit(mailworld, tmp_path):
    w = mailworld
    shared = go(w, tools.call(mail_run(w, "praga", shared=True), "read_my_mail", {}))
    assert not shared.ok and mt.PRIVATE_TEXT in shared.text
    (tmp_path / "limits.toml").write_text("[mail]\nread_max_messages = 2\n", encoding="utf-8")
    run = mail_run(w, "prince")
    run.mail.limits = LimitsStore(user_file=tmp_path / "limits.toml")
    r = go(w, tools.call(run, "read_my_mail", {}))
    assert len(r.sources) == 2


def test_mail_tools_are_registered_with_their_levels():
    lv = {t.name: t.level for t in tools.for_task("answer")}
    assert lv["send_email"] == "L3" and lv["read_my_mail"] == "L1"
    assert set(mt.ACTIONS) <= set(lv)
