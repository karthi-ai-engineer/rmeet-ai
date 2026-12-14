"""Step 9 review fixes (round 2) for calendars, briefs and the digest, offline: one set of "private" sensitivities
everywhere, the brief goes to the chat whose members were checked, an attendee deleting their own copy never cancels
the meeting for everyone, and how far ahead Max reads the calendars is a setting."""

from __future__ import annotations

from datetime import timedelta

from limits import LimitsStore
from max.meetings import brief_rules as br
from max.meetings.calendar import row_from_event
from max.plans import digest as dg
from max.store import meetings as ms
from tests.unit.test_brief_rules import brief, event
from tests.unit.test_briefs import at, meeting, posted_in, setup, start_of
from tests.unit.test_agent import world  # noqa: F401 (the fixture)
from tests.unit.test_calendar_sync import ID, book, by_subject, cal, rows, run  # noqa: F401 (cal: the fixture)
from tests.unit.test_sync import _quick_readers, synced  # noqa: F401  (the read-once world, shared)


# ---------------------------------------------------------------- one set of "private" sensitivities

def test_private_personal_and_confidential_are_private_everywhere():
    assert br.PRIVATE == frozenset({"private", "personal", "confidential"})
    for s in ("private", "personal", "confidential", "Confidential"):
        assert brief(event(sensitivity=s)) == (False, "private"), s
        row = row_from_event(event(sensitivity=s), "u1", {})
        assert row["subject"] == "" and row["body"] == "" and row["people"] == [], s      # only the busy time
    listed = [{"subject": "Secret", "start_at": "2026-12-01T02:00:00Z", "people": [{"aad": "p"}, {"aad": "k"}],
              "deleted": 0, "cancelled": 0, "sensitivity": s, "all_day": 0} for s in ("confidential", "normal")]
    got = dg.team_meetings(listed, {"p", "k"}, start="2026-11-30T00:00:00Z", end="2026-12-07T00:00:00Z")
    assert [m["sensitivity"] for m in got] == ["normal"]


# ---------------------------------------------------------------- the brief goes where it was checked

def test_the_brief_goes_to_the_chat_whose_members_were_checked(world, tmp_path, meter):
    answers, briefs, sent, _ = setup(world, tmp_path, meter)
    k = world["k"]
    m = meeting(k, "Budget review")
    real = m["chat_id"]
    k.conn.execute("UPDATE meetings SET chat_id = '19:meeting_old@thread.v2' WHERE key = ?", (m["key"],))
    briefs.calendar._keep = lambda *a, **kw: None          # the event read again isn't stored (another owner's copy)
    at(world, briefs, start_of(m) - timedelta(minutes=12))
    assert len(posted_in(sent, real)) == 1 and posted_in(sent, "19:meeting_old@thread.v2") == []
    assert ms.get(k.conn, m["key"])["chat_id"] == real                      # the stored row follows the event


# ---------------------------------------------------------------- an attendee deleting their own copy

def test_an_attendee_deleting_their_copy_never_cancels_the_meeting_for_everyone(cal):
    c = cal["cal"]
    run(cal, c.catch_up("start"))
    book(cal, subject="Otter attendee test", who=("karthi", "praga"))
    team = c.people() - {ID("prince")}                     # the organizer isn't in Max's teams: an attendee's copy
    c.people = lambda: team
    run(cal, c.catch_up("again"))
    m = by_subject(cal, "Otter attendee test")[0]
    assert m["owner"] in (ID("karthi"), ID("praga")) and not m["deleted"]
    cal["sim"].state.conn.execute("UPDATE event_people SET deleted = 1 WHERE copy_id = ?", (m["copy_id"],))
    run(cal, c._note(m["owner"], m["copy_id"], "deleted", c.people(), run(cal, c.by_address())))
    after = ms.get(cal["k"].conn, m["key"])
    assert not after["deleted"] and not after["cancelled"]
    assert after["owner"] != m["owner"] and after["owner"] in (ID("karthi"), ID("praga"))    # the other copy
    run(cal, c.catch_up("night"))
    again = ms.get(cal["k"].conn, m["key"])
    assert not again["deleted"] and not again["cancelled"] and again["owner"] == after["owner"]


def test_the_last_copy_deleted_is_gone_but_not_cancelled_and_the_organizers_delete_cancels(cal):
    c = cal["cal"]
    run(cal, c.catch_up("start"))
    book(cal, subject="Otter solo test", who=("karthi",))
    team = c.people() - {ID("prince")}
    c.people = lambda: team
    run(cal, c.catch_up("again"))
    m = by_subject(cal, "Otter solo test")[0]
    cal["sim"].state.conn.execute("UPDATE event_people SET deleted = 1 WHERE copy_id = ?", (m["copy_id"],))
    run(cal, c._note(m["owner"], m["copy_id"], "deleted", c.people(), run(cal, c.by_address())))
    after = ms.get(cal["k"].conn, m["key"])
    assert after["deleted"] and not after["cancelled"]                   # nobody in Max's teams has it any more
    own = next(r for r in rows(cal) if r["raw"].get("isOrganizer") and not r["deleted"])   # an organizer's copy
    run(cal, c._note(own["owner"], own["copy_id"], "deleted", c.people(), {}))
    assert ms.get(cal["k"].conn, own["key"])["cancelled"] == 1


# ---------------------------------------------------------------- how far ahead: a setting

def test_how_far_ahead_the_calendars_are_read_is_a_setting(cal, tmp_path):
    c = cal["cal"]

    def ahead(text: str) -> float:
        (tmp_path / "limits.toml").write_text(text, encoding="utf-8")
        cal["k"].limits = LimitsStore(user_file=tmp_path / "limits.toml")
        run(cal, c.catch_up("test"))
        return (c.window[1] - c.clock.now()) / timedelta(days=1)
    assert ahead("") == 14                                                # the default
    assert ahead("[briefs]\nread_ahead_days = 20\n") == 20
    assert ahead("[briefs]\nread_ahead_days = 3\n[digest]\ncoming_up_days = 7\n") == 8   # the digest's week + 1
