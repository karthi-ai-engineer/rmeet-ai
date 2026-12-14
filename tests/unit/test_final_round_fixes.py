"""Step 11, found by the final quality round (5 Dec 2026): each fix has its test."""

from __future__ import annotations

from zoneinfo import ZoneInfo

from limits import LimitsStore
from max.agent.tools import PAGE_SIZE, more_pages
from max.config import SIM_APP_ID, load_teams_settings
from max.store import knowledge as kn


def _msgs(n: int) -> list[dict]:
    return [{"id": str(i), "createdDateTime": f"2026-11-{1 + i // 10:02d}T01:00:00Z"} for i in range(n)]


def test_a_page_that_is_not_the_last_says_so():
    """The plan from the New model sync chat (95 messages, 2 pages, oldest first) was made from page 1 only: the late
    price list (page 2) was missed and a task already done on page 2 was proposed. A page now ends with what is
    still unread."""
    tz = ZoneInfo("Asia/Tokyo")
    msgs = _msgs(95)
    tail = more_pages(1, 2, msgs, tz)
    assert "NOT THE END" in tail and "page 2 of 2" in tail and "newer" in tail
    assert "Read every page" in tail
    assert "06 Nov 2026" in tail                       # the day the unread page starts (message 50)
    assert more_pages(2, 2, msgs, tz) == ""            # the last page: nothing more
    assert more_pages(1, 1, msgs[:PAGE_SIZE], tz) == ""


def test_no_guessed_owner_when_nothing_is_found():
    """Memory A3 (final round): "who handles the supplier credit checks?" after that message was deleted. Max said he
    couldn't find it, then guessed "ask Lena Fischer, it often falls under her department" from her job title. The
    instructions now forbid naming someone from a title or department alone."""
    from max.agent.service import instructions

    text = instructions()
    assert "don't suggest someone only because the work fits their" in text and "name no one" in text
    # narrow: s06 (meetings) needs job titles to find "the buyer" (Praga or Mei) and ask which one
    assert "like \"the\n  buyer\" from the directory's job titles, is fine" in text


def test_the_year_of_a_date_is_not_a_private_detail():
    """B18 (final round): "post the new launch date in Product Planning > General" was refused: Max wrote "Fri 22 Jan
    2027" and "2027" was also in a source not everyone there may see. A date's year is not a detail; amounts, codes
    and other numbers still are."""
    from max.agent.tools import details

    assert details("The launch is now Fri 22 Jan 2027 [1].") == set()
    assert details("Launch moved to January 22, 2027; order date 2026-12-08") == set()
    assert details("Budget 2027: 12,500,000 yen, code BLUEHERON") == {"2027", "12500000", "BLUEHERON"}
    assert details("2,400 units by 22 Jan 2027") == {"2400"}


def test_the_simulator_id_for_max_matches_the_simulator():
    from teams_sim.cloud.bot_connector import BOT_APP_ID

    assert SIM_APP_ID == BOT_APP_ID


def test_max_knows_his_own_app_before_he_reads_anything(tmp_path):
    """The round's fresh read ran before any message reached Max, so he didn't know his app id yet and indexed his
    own old "Kenji handles the warranty returns" as team knowledge (memory A7 then quoted it). Now known at start."""
    from max.knowledge.service import Knowledge

    sim = load_teams_settings(_env_file=None, teams_mode="sim")
    assert sim.own_app_id == SIM_APP_ID
    k = Knowledge(sim, tmp_path / "sim", LimitsStore(None))
    assert SIM_APP_ID in kn.own_apps(k.conn)
    max_post = {"id": "m736", "from": {"application": {"id": SIM_APP_ID, "displayName": "Max"}}}
    assert kn.is_max(max_post, "chat:x", kn.own_apps(k.conn), set())

    real = load_teams_settings(_env_file=None, teams_mode="teams", client_id="abc", client_secret="s", tenant_id="t")
    assert real.own_app_id == "abc"                    # real Teams: the registration's client id, never the sim's
