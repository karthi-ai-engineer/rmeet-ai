"""Follow-ups without @Max (08-personality.md Part 2): when Max answers and when he stays quiet. Offline (the AI check
is a fake)."""

import asyncio

from limits import LimitsStore
from max.teams.followups import FollowUps


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class Check:
    """The 'is this for Max?' AI step, scripted."""

    def __init__(self, word="yes"):
        self.word, self.asked = word, []

    async def ask(self, prompt, **kw):
        self.asked.append(prompt)

        class R:
            text = self.word
        return R()


def follow(word="yes", minutes=10, tmp_path=None):
    lim = tmp_path / "limits.toml"
    lim.write_text(f"[messages]\nfollow_up_window_min = {minutes}\n", encoding="utf-8")
    clock, check = Clock(), Check(word)
    return FollowUps(check, LimitsStore(user_file=lim), clock=clock), clock, check


def decide(f, text="and in October?", sender="prince", conv="19:sync@thread.v2", kind="groupChat", **kw):
    args = {"mentioned": False, "mentions_others": False, "quotes_max": False, **kw}
    return asyncio.run(f.decide(conversation=conv, kind=kind, sender=sender, text=text, **args))


def test_always_in_the_1to1_chat_on_mention_and_on_quote_reply(tmp_path):
    f, _, check = follow(tmp_path=tmp_path)
    assert decide(f, kind="personal")[0]
    assert decide(f, mentioned=True)[0]
    assert decide(f, quotes_max=True)[0]
    assert not decide(f)[0] and check.asked == []                   # no window, no mention: quiet, no AI cost


def test_the_same_persons_follow_up_is_answered_after_a_check(tmp_path):
    f, _, check = follow(tmp_path=tmp_path)
    f.opened("19:sync@thread.v2", "prince", "Prince", "The launch is on Mon 18 Jan [1].")
    assert decide(f) == (True, "follow-up (AI check: yes)")
    assert "Mon 18 Jan" in check.asked[0] and "and in October?" in check.asked[0]


def test_unsure_or_no_means_quiet(tmp_path):
    for word in ("no", "unsure", ""):
        f, _, _ = follow(word, tmp_path=tmp_path)
        f.opened("19:sync@thread.v2", "prince", "Prince", "answer")
        assert not decide(f)[0]


def test_someone_else_joining_closes_the_conversation(tmp_path):
    f, _, check = follow(tmp_path=tmp_path)
    f.opened("19:sync@thread.v2", "prince", "Prince", "answer")
    assert decide(f, sender="praga") == (False, "someone else wrote")
    assert not decide(f)[0] and check.asked == []                   # closed for Prince too


def test_mentioning_someone_else_thanks_and_not_you_close_it(tmp_path):
    for kw in ({"mentions_others": True}, {"text": "Thanks!"}, {"text": "ok thanks"}, {"text": "that's all"},
               {"text": "not you, Max"}):
        f, _, check = follow(tmp_path=tmp_path)
        f.opened("19:sync@thread.v2", "prince", "Prince", "answer")
        assert not decide(f, **kw)[0] and check.asked == []


def test_the_window_closes_after_its_time_and_is_a_setting(tmp_path):
    f, clock, _ = follow(minutes=10, tmp_path=tmp_path)
    f.opened("19:sync@thread.v2", "prince", "Prince", "answer")
    clock.now += 10 * 60 + 1
    assert decide(f) == (False, "window closed (time)")
    f, _, _ = follow(minutes=0, tmp_path=tmp_path)                  # 0 = follow-ups off
    f.opened("19:sync@thread.v2", "prince", "Prince", "answer")
    assert not decide(f)[0]


def test_other_threads_are_separate(tmp_path):
    f, _, _ = follow(tmp_path=tmp_path)
    f.opened("19:pp-models@thread.tacv2;messageid=1", "prince", "Prince", "answer")
    assert not decide(f, conv="19:pp-models@thread.tacv2;messageid=2", kind="channel")[0]
    assert decide(f, conv="19:pp-models@thread.tacv2;messageid=1", kind="channel")[0]
