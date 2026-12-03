"""Step 9 review fixes (round 1) for the limits file: saved text always loads again, and the new meeting setting."""

import pytest

from limits import LimitsStore, _toml_value
from tests.unit.test_limits import write


@pytest.mark.parametrize("footer", ["Written with Max\nSecond line", 'Back\\slash and "quotes"', "Tab\there",
                                    "Return\r\nline", "Odd \x07 bell", "Emoji 👍 and Ünïcode"])
def test_saved_text_with_newlines_quotes_and_backslashes_loads_again(tmp_path, footer):
    user = tmp_path / "limits.toml"
    LimitsStore(user_file=user).update({"mail": {"footer": footer}})
    again = LimitsStore(user_file=user)
    assert again.get().mail.footer == footer and again.problem is None


def test_toml_value_is_one_line():
    assert "\n" not in _toml_value("a\nb") and _toml_value("a\nb") == '"a\\nb"'


def test_max_days_ahead_is_a_setting():
    assert LimitsStore(user_file=None).get().meetings.max_days_ahead == 60


@pytest.mark.parametrize("text", ['[meetings]\nmax_days_ahead = 0\n', '[meetings]\nmax_days_ahead = 100000\n'])
def test_bad_max_days_ahead_is_reported(tmp_path, text):
    user = tmp_path / "limits.toml"
    write(user, text)
    store = LimitsStore(user_file=user)
    assert store.get().meetings.max_days_ahead == 60 and "max_days_ahead" in store.problem
