"""Step 12: Teams calls in the simulator (teams_sim/cloud/calls.py). A fake Max on a real local WebSocket, a fake
voice; no AI, no model files."""

from __future__ import annotations

import json
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from websockets.sync.server import serve

from teams_sim.cloud import clock, store
from teams_sim.cloud.bot_connector import guid
from teams_sim.server import create_app

KEY = "test-call-key"


class FakeMax:
    """Max's call socket: says join + recording on after hello, and keeps everything it got."""

    def __init__(self):
        self.got: list = []                 # JSON messages (dicts) and audio frames (bytes), in order
        self.requests: list = []
        self.sockets: list = []
        self.server = serve(self.handle, "127.0.0.1", 0, compression=None)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.bot_url = f"http://127.0.0.1:{self.server.socket.getsockname()[1]}/api/messages"

    def handle(self, ws):
        self.requests.append(ws.request)
        self.sockets.append(ws)
        try:
            for msg in ws:
                if isinstance(msg, bytes):
                    self.got.append(msg)
                    continue
                m = json.loads(msg)
                self.got.append(m)
                if m["type"] == "hello":
                    ws.send(json.dumps({"type": "join"}))
                    ws.send(json.dumps({"type": "recording", "on": True}))
        except Exception:
            pass

    def texts(self, kind: str | None = None) -> list[dict]:
        return [m for m in list(self.got) if isinstance(m, dict) and (kind is None or m["type"] == kind)]

    def frames(self) -> list[bytes]:
        return [m for m in list(self.got) if isinstance(m, bytes)]

    def send(self, msg: dict) -> None:
        self.sockets[-1].send(json.dumps(msg))


WAIT_S = 10             # real-time streaming and sockets: generous, so a busy PC (parallel run) never fails them


def wait_for(check, seconds: float = WAIT_S):
    end = time.time() + seconds
    while time.time() < end:
        got = check()
        if got:
            return got
        time.sleep(0.02)
    raise AssertionError("timed out waiting")


_pool = ThreadPoolExecutor(4)


def recv(ws, seconds: float = WAIT_S) -> dict:
    """The next message of a test socket, with a time limit (a missing message fails instead of hanging)."""
    m = _pool.submit(ws.receive).result(timeout=seconds)
    if m["type"] == "websocket.close":
        raise WebSocketDisconnect(m.get("code", 1000))
    return json.loads(m["text"]) if m.get("text") is not None else m["bytes"]


def recv_until(ws, check, seconds: float = WAIT_S):
    end = time.time() + seconds
    while True:
        m = recv(ws, max(0.1, end - time.time()))
        if check(m):
            return m


@pytest.fixture
def fake_max():
    f = FakeMax()
    yield f
    f.server.shutdown()


@pytest.fixture
def sim(tmp_path, fake_max):
    clock.set_offset(0)
    app = create_app(db_path=tmp_path / "teams_sim.db", bot_url=fake_max.bot_url, call_key=KEY,
                     voice_url="http://127.0.0.1:9")            # nothing listens there: tests give their own voice
    with TestClient(app) as c:
        yield c
    clock.set_offset(0)


def meeting(c, eid: str, start_min: float, end_min: float, people=("karthi", "rachitaa"), **kw) -> str:
    """A Teams meeting organised by Prince, from start_min to end_min minutes from now (simulated time)."""
    now = clock.now()
    store.add_event(c.app.state.conn, eid=eid, subject="Launch sync", body="", organizer="prince",
                    start=store.iso_utc(now + timedelta(minutes=start_min)),
                    end=store.iso_utc(now + timedelta(minutes=end_min)),
                    attendees=[{"address": store.address_of(p)} for p in people], online=True,
                    chat_id=f"meeting_{eid}", join_url=f"https://teams.microsoft.com/l/meetup-join/{eid}", **kw)
    return eid


def join(c, eid: str, who: str):
    return c.post("/api/calls/join", json={"event_id": eid, "as": who})


def header(data: bytes) -> tuple:
    return struct.unpack_from("<BBHIQ", data)


def test_second_join_for_same_meeting_is_ignored(sim, fake_max):
    meeting(sim, "m1", -5, 30)
    first, again = join(sim, "m1", "karthi"), join(sim, "m1", "karthi")
    assert first.status_code == again.status_code == 200
    assert first.json()["call_id"] == again.json()["call_id"]
    copy = next(p["copy_id"] for p in store.event(sim.app.state.conn, "m1")["people"] if p["person"] == "karthi")
    assert join(sim, copy, "karthi").json()["call_id"] == first.json()["call_id"]   # the Calendar's id: the same call

    wait_for(lambda: fake_max.texts("recording_status"))
    assert len(fake_max.requests) == 1 and len(fake_max.texts("hello")) == 1
    req = fake_max.requests[0]
    assert req.path == "/calls/media" and req.headers["X-Max-Call-Key"] == KEY
    hello = fake_max.texts("hello")[0]
    assert hello["call_id"] == first.json()["call_id"] and hello["chat_id"] == "19:meeting_m1@thread.v2"
    assert hello["join_url"].endswith("/m1") and hello["started_utc"].endswith("Z")
    people = fake_max.texts("participant")
    assert [(p["user_id"], p["name"], p["joined"]) for p in people] == [(guid("user", "karthi"), "Karthi", True)]
    assert people[0]["index"] >= 1                                    # 0 is Max
    assert fake_max.texts()[0]["type"] == "hello"                     # hello first, then the people
    assert fake_max.texts("recording_status") == [{"type": "recording_status", "on": True}]


def test_join_by_someone_not_invited_is_refused(sim, fake_max):
    meeting(sim, "m2", -5, 30)
    assert join(sim, "m2", "praga").status_code == 403
    assert join(sim, "m2", "nobody").status_code == 404
    assert join(sim, "nope", "karthi").status_code == 404
    assert sim.get("/api/calls/meeting/m2", params={"as": "praga"}).status_code == 403
    time.sleep(0.2)
    assert fake_max.requests == []                                    # Max was never asked in


def test_join_on_past_meeting_is_refused(sim, fake_max):
    meeting(sim, "past", -90, -30)
    meeting(sim, "later", 60, 90)                                     # [calls] join_early_min = 15
    meeting(sim, "soon", 10, 40)
    meeting(sim, "off", -5, 30, cancelled=True)
    r = join(sim, "past", "karthi")
    assert r.status_code == 409 and "ended" in r.json()["detail"]
    assert join(sim, "later", "karthi").status_code == 409
    assert join(sim, "off", "karthi").status_code == 409
    lobby = sim.get("/api/calls/meeting/later", params={"as": "karthi"}).json()
    assert lobby["can_join"] is False and "15 minutes" in lobby["why"]
    assert lobby["mute_mic_while_playing"] is True and lobby["mute_after_ms"] == 300   # [calls] settings to the page
    assert lobby["chat_id"] == "meeting_later"                       # the call page's Chat pane
    assert join(sim, "soon", "karthi").status_code == 200
    try:                                                              # the simulator's clock: time travel counts
        clock.jump(at=clock.now() + timedelta(minutes=50))
        assert join(sim, "later", "karthi").status_code == 200
    finally:
        clock.set_offset(0)


def test_second_tab_mic_replaces_first(sim, fake_max):
    meeting(sim, "m3", -5, 30)
    call_id = join(sim, "m3", "karthi").json()["call_id"]
    wait_for(lambda: fake_max.texts("recording_status"))             # Max is greeted: audio from now on reaches him
    karthi = fake_max.texts("participant")[0]["index"]
    url = f"/api/calls/{call_id}/live?as=karthi"
    with sim.websocket_connect(url) as first:
        assert recv(first)["type"] == "state"
        with sim.websocket_connect(url) as second:
            state = recv(second)
            assert state["type"] == "state" and state["me_index"] == karthi
            assert recv_until(first, lambda m: isinstance(m, dict) and m["type"] in ("replaced", "ended")) \
                == {"type": "replaced"}
            with pytest.raises(WebSocketDisconnect):
                recv_until(first, lambda m: False)
            second.send_bytes(b"\x10\x00" * 320)                      # 20 ms of the mic
            got = wait_for(fake_max.frames)
            version, kind, speaker, seq, ms = header(got[0])
            assert (version, kind, speaker, seq) == (1, 1, karthi, 0) and len(got[0]) == 16 + 640
            assert got[0][16:] == b"\x10\x00" * 320
            second.send_bytes(b"\x01")                                # odd: never a frame
            time.sleep(0.2)
            assert len(fake_max.frames()) == 1
    left = [p for p in fake_max.texts("participant") if not p["joined"]]
    assert left and left[0]["index"] == karthi                       # closing the live tab = leaving, once
    assert len(left) == 1


def test_browser_call_socket_checks_origin(sim, fake_max):
    meeting(sim, "m4", -5, 30)
    call_id = join(sim, "m4", "karthi").json()["call_id"]
    url = f"/api/calls/{call_id}/live?as=karthi"
    with pytest.raises(WebSocketDisconnect) as refused:
        with sim.websocket_connect(url, headers={"origin": "http://evil.example"}):
            pass
    assert refused.value.code == 4403
    with sim.websocket_connect(url, headers={"origin": "http://testserver"}) as ws:   # this server's own page
        assert recv(ws)["type"] == "state"
    join(sim, "m4", "karthi")
    with sim.websocket_connect(url) as ws:                            # no Origin (not a browser): fine
        assert recv(ws)["type"] == "state"
    with pytest.raises(WebSocketDisconnect) as not_joined:            # invited but not in the call
        with sim.websocket_connect(f"/api/calls/{call_id}/live?as=rachitaa"):
            pass
    assert not_joined.value.code == 4403
    with pytest.raises(WebSocketDisconnect) as gone:
        with sim.websocket_connect("/api/calls/nope/live?as=karthi"):
            pass
    assert gone.value.code == 4404


def test_say_streams_frames_on_that_persons_lane(sim, fake_max):
    meeting(sim, "m5", -5, 30)
    call_id = join(sim, "m5", "karthi").json()["call_id"]
    voices = []
    pcm = bytes(range(256)) * 13 + b"\x00" * 192                     # 3520 bytes = 110 ms: 5 frames + 10 ms

    async def fake_voice(text, voice):
        voices.append((text, voice))
        return pcm

    sim.app.state.calls.synth = fake_voice
    wait_for(lambda: fake_max.texts("recording_status"))             # Max is greeted: audio from now on reaches him
    with sim.websocket_connect(f"/api/calls/{call_id}/live?as=karthi") as tab:
        assert recv(tab)["type"] == "state"
        r = sim.post(f"/api/calls/{call_id}/say", json={"as": "prince", "text": "Max, when is the launch?"})
        assert r.status_code == 200, r.text
        prince = r.json()["index"]
        joined = recv_until(tab, lambda m: isinstance(m, dict) and m["type"] == "person")
        assert joined == {"type": "person", "index": prince, "id": "prince", "name": "Prince", "here": True}
        played = [recv_until(tab, lambda m: isinstance(m, bytes)) for _ in range(6)]
    to_max = wait_for(lambda: len(fake_max.frames()) >= 6 and fake_max.frames())[:6]
    karthi = fake_max.texts("participant")[0]["index"]
    assert prince != karthi and prince >= 1
    assert [p["index"] for p in fake_max.texts("participant") if p["user_id"] == guid("user", "prince")][0] == prince
    heads = [header(f) for f in to_max]
    assert [h[2] for h in heads] == [prince] * 6                      # Prince's own lane
    assert [h[3] for h in heads] == list(range(6))                    # seq from 0
    assert [h[4] - heads[0][4] for h in heads] == [0, 20, 40, 60, 80, 100]   # the call's audio clock
    assert b"".join(f[16:] for f in to_max) == pcm and len(to_max[-1]) == 16 + 320
    assert played == to_max                                           # the page plays the same frames
    assert voices[0][0] == "Max, when is the launch?"
    assert voices[0][1] not in ("af_heart",)                          # never Max's voice

    sim.post(f"/api/calls/{call_id}/say", json={"as": "rachitaa", "text": "Hi"})
    assert voices[1][1] != voices[0][1]                               # each person their own voice
    assert sim.post(f"/api/calls/{call_id}/say", json={"as": "praga", "text": "Hi"}).status_code == 403


def test_say_without_the_voice_server_says_so(sim, fake_max, monkeypatch):
    import httpx

    from teams_sim.cloud import calls

    def down(request):
        raise httpx.ConnectError("refused")

    real = httpx.AsyncClient
    monkeypatch.setattr(calls.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(down), **kw))
    meeting(sim, "m6", -5, 30)
    call_id = join(sim, "m6", "karthi").json()["call_id"]
    r = sim.post(f"/api/calls/{call_id}/say", json={"as": "prince", "text": "Hello"})
    assert r.status_code == 503 and "voice server" in r.json()["detail"]
    assert sim.get("/api/calls/voice").json() == {"ok": False, "model": False}
    time.sleep(0.1)
    assert all(p["user_id"] != guid("user", "prince") for p in fake_max.texts("participant"))   # nobody joined


def test_call_works_without_max(tmp_path):
    """Max refuses the call (his socket says 403): people still have their call, the page says Max is not in it."""
    from websockets.datastructures import Headers
    from websockets.http11 import Response

    no = serve(lambda ws: None, "127.0.0.1", 0,
               process_request=lambda ws, req: Response(403, "Forbidden", Headers(), b""))
    threading.Thread(target=no.serve_forever, daemon=True).start()
    app = create_app(db_path=tmp_path / "sim.db", bot_url=f"http://127.0.0.1:{no.socket.getsockname()[1]}/api/x",
                     call_key=KEY)
    with TestClient(app) as c:
        meeting(c, "m7", -5, 30)
        call_id = join(c, "m7", "karthi").json()["call_id"]
        with c.websocket_connect(f"/api/calls/{call_id}/live?as=karthi") as tab:
            first = recv(tab)
            gone = first["max"] if first["max"]["state"] == "absent" else \
                recv_until(tab, lambda m: isinstance(m, dict) and m["type"] == "max")
            assert (gone["state"], gone["reason"]) == ("absent", "Max refused to join")
            tab.send_bytes(b"\x00\x00" * 320)                         # the mic still works (nobody to send to)
    no.shutdown()


def test_max_leaving_and_the_last_person_leaving(sim, fake_max):
    meeting(sim, "m8", -5, 30)
    sim.app.state.calls.end_grace_s = 0
    call_id = join(sim, "m8", "karthi").json()["call_id"]
    with sim.websocket_connect(f"/api/calls/{call_id}/live?as=karthi") as tab:
        assert recv(tab)["type"] == "state"
        wait_for(lambda: fake_max.texts("recording_status"))
        fake_max.send({"type": "face", "state": "heard", "move": "perk"})
        fake_max.send({"type": "heard", "line": {"n": 1, "speaker": 1, "name": "Karthi", "start_ms": 0,
                                                 "end_ms": 900, "utc": "2026-12-07T01:00:00Z",
                                                 "text": "Max, when is the launch?", "for_max": "called"}})
        assert recv_until(tab, lambda m: m.get("type") == "face") == {"type": "face", "state": "heard", "move": "perk"}
        assert recv_until(tab, lambda m: m.get("type") == "heard")["line"]["for_max"] == "called"
        assert sim.post(f"/api/calls/{call_id}/leave", json={"as": "karthi"}).json() == {"ok": True}
    wait_for(lambda: fake_max.texts("ended"))
    assert fake_max.texts("participant")[-1]["joined"] is False
    assert sim.post(f"/api/calls/{call_id}/say", json={"as": "prince", "text": "Hi"}).status_code == 404
    again = join(sim, "m8", "karthi").json()["call_id"]               # a new call for the same meeting
    assert again != call_id


def is_json(kind: str):
    return lambda m: isinstance(m, dict) and m.get("type") == kind


def max_frame(seq: int, ms: int, pcm: bytes = b"\x20\x00" * 320) -> bytes:
    return struct.pack("<BBHIQ", 1, 1, 0, seq, ms) + pcm


def test_say_and_clear_reach_the_page(sim, fake_max):
    """Step 12b: Max's say (the line he speaks) and clear (barge-in: stop his voice now) go to the call's pages, in
    order with his frames; a page that opens later still sees what Max said (and that it was cut off)."""
    meeting(sim, "s1", -5, 30)
    call_id = join(sim, "s1", "karthi").json()["call_id"]
    wait_for(lambda: fake_max.texts("recording_status"))
    url = f"/api/calls/{call_id}/live?as=karthi"
    with sim.websocket_connect(url) as tab:
        assert recv(tab)["type"] == "state"
        fake_max.send({"type": "say", "id": 7})                       # no text: not a line, never shown
        fake_max.send({"type": "say", "id": 8, "text": "x" * 5000})   # far too long: cut
        fake_max.send({"type": "say", "id": 9, "text": "I found it. The details are in the chat."})
        for seq in range(3):
            fake_max.sockets[-1].send(max_frame(seq, 1000 + 20 * seq))
        fake_max.send({"type": "clear", "id": 9})
        fake_max.send({"type": "clear"})                              # no id: still stops his voice
        got = []
        while len(got) < 7:
            got.append(recv_until(tab, lambda m: isinstance(m, bytes) or m.get("type") in ("say", "clear")))
        long_line, say = got[0], got[1]
        assert long_line["id"] == 8 and len(long_line["text"]) <= 1000
        assert say["type"] == "say" and say["id"] == 9 and say["text"] == "I found it. The details are in the chat."
        assert isinstance(say["ms"], int) and say["ms"] >= 0 and say["utc"].endswith("Z")
        assert [header(f)[2] for f in got[2:5]] == [0, 0, 0]          # his frames, after the say, before the clear
        assert got[5] == {"type": "clear", "id": 9} and got[6] == {"type": "clear", "id": None}
        with sim.websocket_connect(url) as later:                     # another tab: the snapshot has the lines
            state = recv(later)
            assert [(x["id"], x["cut"]) for x in state["said"]] == [(8, False), (9, True)]
            assert state["said"][1]["text"].startswith("I found it")
    assert fake_max.frames() == []                                    # Max's own voice never goes back to him


def test_max_frames_still_reach_the_page(sim, fake_max):
    meeting(sim, "s2", -5, 30)
    call_id = join(sim, "s2", "karthi").json()["call_id"]
    wait_for(lambda: fake_max.texts("recording_status"))
    with sim.websocket_connect(f"/api/calls/{call_id}/live?as=karthi") as tab:
        assert recv(tab)["type"] == "state"
        sent = [max_frame(seq, 500 + 20 * seq) for seq in range(5)]
        fake_max.sockets[-1].send(b"\x02\x01" + b"\x00" * 30)        # not an audio frame (version 2): dropped
        fake_max.sockets[-1].send(b"\x01\x01\x00")                   # header cut short: dropped
        for f in sent:
            fake_max.sockets[-1].send(f)
        played = [recv_until(tab, lambda m: isinstance(m, bytes)) for _ in range(5)]
        assert played == sent                                         # the same bytes, in order, on lane 0
        assert {header(f)[2] for f in played} == {0}
    assert fake_max.frames() == []



def test_paused_face_reaches_the_page_and_is_forgotten_when_max_leaves(sim, fake_max):
    """Step 13a: Max drives the pause with his face (asleep = paused, then listening + stretch on Resume). A page
    opened while he is paused sees it in its first state (a reload keeps the banner); when Max leaves the call, the
    pause goes with him (no paused banner for a Max who is not there)."""
    meeting(sim, "p1", -5, 30)
    call_id = join(sim, "p1", "karthi").json()["call_id"]
    wait_for(lambda: fake_max.texts("recording_status"))
    url = f"/api/calls/{call_id}/live?as="
    with sim.websocket_connect(url + "karthi") as tab:
        assert recv(tab)["type"] == "state"
        fake_max.send({"type": "face", "state": "asleep", "move": None})
        assert recv_until(tab, is_json("face")) == {"type": "face", "state": "asleep", "move": None}
        assert join(sim, "p1", "rachitaa").status_code == 200
        with sim.websocket_connect(url + "rachitaa") as later:        # a page opened (or reloaded) while paused
            assert recv(later)["face"] == {"state": "asleep", "move": None}
        fake_max.send({"type": "face", "state": "listening", "move": "stretch"})
        assert recv_until(tab, is_json("face")) == {"type": "face", "state": "listening", "move": "stretch"}
        fake_max.send({"type": "face", "state": "asleep", "move": None})
        recv_until(tab, is_json("face"))
        fake_max.send({"type": "leave", "reason": "Max left the call"})
        assert recv_until(tab, is_json("max"))["state"] == "absent"
        assert join(sim, "p1", "rachitaa").status_code == 200        # closing her page left the call: back in
        with sim.websocket_connect(url + "rachitaa") as later:
            state = recv(later)
            assert state["max"]["state"] == "absent" and state["face"] is None

def _bare_call():
    """A Call outside the server (no database): only what greeting Max needs."""
    import asyncio

    from teams_sim.cloud.calls import Call, Calls

    calls = Calls(None, max_base=None, call_key=KEY, voice_url="http://127.0.0.1:9", end_grace_s=0)
    ev = {"id": "e1", "subject": "Launch sync", "chat_id": "meeting_e1", "join_url": "https://x/e1"}
    return asyncio, Call(calls, ev)


def test_people_joining_or_leaving_while_max_is_greeted_reach_max():
    """Someone joins (and someone leaves) while hello and the participant messages are still being sent: Max ends
    up knowing exactly who is here (code review, 7 Dec 2026)."""
    async def run():
        asyncio_, call = _bare_call()
        await call.arrive("karthi", "Karthi", real=True)
        await call.arrive("prince", "Prince", real=False)

        class SlowMax:
            sent: list = []

            async def send(self, data):
                SlowMax.sent.append(json.loads(data))
                if len(SlowMax.sent) == 2:                         # while the first participant goes out
                    asyncio_.get_running_loop().create_task(call.arrive("rachitaa", "Rachitaa", real=True))
                    asyncio_.get_running_loop().create_task(call.depart("prince"))
                await asyncio_.sleep(0.01)

        assert await call.greet(SlowMax()) is True
        assert call.max_ready
        here = {}
        for m in SlowMax.sent[1:]:
            here[m["name"]] = m["joined"]
        assert SlowMax.sent[0]["type"] == "hello"
        assert here == {"Karthi": True, "Prince": False, "Rachitaa": True}

    import asyncio
    asyncio.run(run())


def test_failing_to_greet_max_shows_max_not_in_the_call(caplog):
    async def run():
        asyncio_, call = _bare_call()
        await call.arrive("karthi", "Karthi", real=True)

        class Broken:
            async def send(self, data):
                raise ConnectionError("gone")

            async def close(self):
                pass

        call.max_ws = Broken()
        assert await call.greet(call.max_ws) is False
        assert (call.max_state, call.max_ready, call.max_ws) == ("absent", False, None)
        assert "greet" in call.max_reason or "join" in call.max_reason

    import asyncio
    with caplog.at_level("WARNING"):
        asyncio.run(run())
    assert any("Max" in r.message for r in caplog.records)
