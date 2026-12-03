"""Step 9 review fixes (round 1) for the brief rules: list numbers, times and lowercase words in the invite don't
make new numbers or dates "known", plain agenda verbs aren't names, and "free" only counts on the organizer's copy."""

from __future__ import annotations

import pytest

from max.meetings import brief_rules as br
from tests.unit.test_brief_rules import brief, event

INVITE = """Agenda
1. Launch date
2. Price list
3. GPU supplier
- Stand-up at 10:00
We may decide on the supplier; a march through the open items."""


@pytest.mark.parametrize("line, word", [
    ("Launch date moved by 2 weeks", "2"),           # "2." was only a list number in the invite
    ("Price list: 3 options", "3"),
    ("Stand-up at 11:00", "11:00"),                  # a time is known only as that exact time
    ("Stand-up at 10:30", "10:30"),
    ("Launch date: 10 days left", "10"),             # "10" inside "10:00" is not a known number
    ("Decide the supplier by May", "May"),           # "we may decide" doesn't make the month known
    ("Price list for March", "March"),
])
def test_list_numbers_times_and_lowercase_words_are_not_known(line, word):
    problems = br.agenda_ok(INVITE, [line])
    assert problems and any(word in p for p in problems), problems


def test_the_same_time_and_real_numbers_still_pass():
    assert br.agenda_ok(INVITE, ["Stand-up at 10:00", "Launch date", "GPU supplier"]) == []
    assert br.agenda_ok("Agenda\n- Price list v2, 5 items\n- Ship on 3 May", ["Price list v2: 5 items, ship 3 May"]) == []
    assert br.agenda_ok("1. Launch date", ["1. Launch date"]) == []                 # a list number on both sides


@pytest.mark.parametrize("verb", ["Cut", "Review", "Agree", "Check", "Decide", "Plan", "Confirm", "Discuss",
                                  "Approve", "Update", "Share", "Finalise", "Finalize", "Sign"])
def test_plain_agenda_verbs_at_the_start_are_not_names(verb):
    assert br.agenda_ok(INVITE, [f"{verb} the price list"]) == []
    assert br.agenda_ok(INVITE, [f"- {verb} the GPU supplier"]) == []


def test_a_real_new_name_is_still_caught_after_a_verb():
    problems = br.agenda_ok(INVITE, ["Review the price list with Daniel"])
    assert any("Daniel" in p for p in problems)


def test_free_only_skips_on_the_organizers_copy():
    assert brief(event(showAs="free", isOrganizer=True)) == (False, "free")
    assert brief(event(showAs="free")) == (False, "free")                      # no isOrganizer: as before
    assert brief(event(showAs="free", isOrganizer=False)) == (True, "ok")      # an attendee's copy: ignored
