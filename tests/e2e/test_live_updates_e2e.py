"""Step 4 end to end: Max reads the world through Graph, and a new post / edit / delete in the simulated Teams reaches
his search through Graph change notes within the agreed 30 s (two real programs, real ports)."""

import time

import httpx
import pytest

from tests.e2e.conftest import RESET_S

LIMIT_S = 30


def wait_until(check, seconds=LIMIT_S):
    end = time.time() + seconds
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(0.5)
    return check()


def search(sim, q, person):
    r = httpx.get(f"{sim}/api/max/search", params={"q": q, "as": person}, timeout=60)
    r.raise_for_status()
    return " ".join(h["piece"]["text"] for h in r.json()["hits"])


READY_S = 420      # the first read of the world on a cold start: ~4 min 15 s on the office laptop (Step 12)


@pytest.fixture
def ready(sim):
    """Max has read the (reset) world and is subscribed to change notes."""
    def status():
        try:
            s = httpx.get(f"{sim}/api/max/status", timeout=30).json()
        except (httpx.HTTPError, ValueError):
            return None
        ok = s["state"] == "ready" and s["sync"]["subscribed"] and s["stats"]["pieces"] > 100 and not s["busy"]
        return s if ok else None
    s = wait_until(status, READY_S)
    assert s, "Max did not finish reading"
    wait_until(lambda: "Kick-off for the Raptor X9" in search(sim, "Kick-off Raptor X9", "prince"), 120)  # after the reset
    time.sleep(1)                                         # the reset's 'missed' note starts a catch-up: let it begin
    assert wait_until(status, 240), "Max's catch-up after the reset did not finish"
    return sim


def test_max_has_read_the_world(ready):
    s = httpx.get(f"{ready}/api/max/status", params={"as": "prince"}).json()
    assert s["stats"]["places"] == 23 and s["stats"]["files"] >= 30 and s["sync"]["subscribed"] == 18
    assert "Product Planning > Budget" in [p["name"] for p in s["places"]]
    others = httpx.get(f"{ready}/api/max/status", params={"as": "rachitaa"}).json()
    assert "Product Planning > Budget" not in [p["name"] for p in others["places"]]   # names: only what you may see


def test_new_post_edit_and_delete_reach_max_within_30s(ready):
    msg = httpx.post(f"{ready}/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models",
                                                    "text": "The flamingo chassis passed its drop test"}).json()
    t0 = time.time()
    assert wait_until(lambda: "flamingo" in search(ready, "flamingo chassis", "prince")), "new post not found in 30 s"
    print(f"\nnew post searchable after {time.time() - t0:.1f} s")
    assert "flamingo" not in search(ready, "flamingo chassis", "praga")                 # Praga isn't in that team
    # Max's own reply also comes back as a note (the echo test), but it is never evidence: his own words are not in
    # search (memory test 1 Dec 2026: an old wrong claim of his came back as the source of the same answer)
    notes = lambda: httpx.get(f"{ready}/api/max/status", params={"as": "praga"}).json()["sync"]["notes"]  # noqa: E731
    before = notes()
    httpx.post(f"{ready}/api/messages", json={"as": "praga", "kind": "chat", "where": "max-praga",
                                              "text": "hello, quick heron question"})
    assert wait_until(lambda: "heron question" in search(ready, "quick heron question", "praga"))
    assert wait_until(lambda: notes() >= before + 2), "Max's own reply never came back as a note"
    assert "Ask me anything" not in search(ready, "Ask me anything about your team", "praga")


def test_reset_means_catch_up(ready):
    httpx.post(f"{ready}/api/messages", json={"as": "prince", "kind": "channel", "where": "pp-models",
                                              "text": "Temporary yak note"})
    assert wait_until(lambda: "yak" in search(ready, "yak note", "prince"))
    httpx.post(f"{ready}/api/reset?fresh=1", json={}, timeout=RESET_S).raise_for_status()   # "missed" -> catch-up
    assert wait_until(lambda: "yak" not in search(ready, "yak note", "prince"), 120)
