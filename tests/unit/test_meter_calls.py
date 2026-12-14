"""Step 12a: AI calls made in Teams calls (source "calls") have their own daily budget and never use up chat Max's;
the meter's totals are kept up to date by reading only the new lines of each usage file."""

from __future__ import annotations

import json
import os

import pytest

from ai_usage import Blocked, Meter
from ai_usage.dashboard import KIND_LABEL, summary
from ai_usage.meter import CALLS_SOURCE, day_of
from limits import LimitsStore

MODEL = "gemini-3.1-flash-lite"


def meter_with(tmp_path, text: str) -> Meter:
    own = tmp_path / "limits.toml"
    own.write_text(text, encoding="utf-8")
    return Meter(tmp_path / "u", limits=LimitsStore(user_file=own))


def test_calls_source_does_not_use_chat_daily_cap(tmp_path):
    m = meter_with(tmp_path, "[ai]\ndaily_requests = 2\ndaily_budget_usd = 0.001\n")
    for _ in range(5):
        m.record(MODEL, "stt", CALLS_SOURCE, 200, 10, {"in": 10_000, "audio_in": 9_000, "out": 50})
    m.check(MODEL, "max")                                    # chat Max is not blocked by the calls' spending
    assert m.today_totals() == {"requests": 0, "cost": 0}
    m.check(MODEL, CALLS_SOURCE)                             # [calls] daily_budget_usd = 0: no cap
    # chat Max's own calls don't block the calls either
    m.record(MODEL, "agent", "max", 200, 10, {"in": 1_000_000})
    with pytest.raises(Blocked):
        m.check(MODEL, "max")
    m.check(MODEL, CALLS_SOURCE)


def test_calls_daily_budget_caps_the_calls_when_set(tmp_path):
    m = meter_with(tmp_path, "[calls]\ndaily_budget_usd = 0.01\n")
    m.record(MODEL, "stt", CALLS_SOURCE, 200, 10, {"in": 10_000, "audio_in": 10_000})     # $0.005
    m.check(MODEL, CALLS_SOURCE)
    m.record(MODEL, "meeting_check", CALLS_SOURCE, 200, 10, {"in": 20_000})                # +$0.005
    with pytest.raises(Blocked, match="calls"):
        m.check(MODEL, CALLS_SOURCE)
    m.check(MODEL, "max")                                    # chat Max goes on
    assert m.calls_today()["requests"] == 2


def test_pause_switch_also_stops_calls(tmp_path):
    m = Meter(tmp_path)
    m.set_paused(True)
    with pytest.raises(Blocked, match="paused"):
        m.check(MODEL, CALLS_SOURCE)


def test_audio_billed_by_time_is_priced_from_the_setting(tmp_path):
    m = meter_with(tmp_path, "[calls]\ntranscribe_usd_per_min = 0.6\n")
    e = m.record("whisper-large", "stt", CALLS_SOURCE, 200, 10, {"audio_s": 30})
    assert e["audio_s"] == 30 and e["cost"] == pytest.approx(0.3) and "price_estimated" not in e
    failed = m.record("whisper-large", "stt", CALLS_SOURCE, 500, 10, {"audio_s": 30})
    assert failed["cost"] == 0


def test_totals_read_only_new_lines_and_still_see_other_programs(tmp_path):
    m = Meter(tmp_path)
    first = m.record(MODEL, "brain", "max", 200, 1, {"in": 1000})["cost"]
    assert m.today_totals()["requests"] == 1
    # another program (its own file) and a half-written line that is finished later
    other = tmp_path / f"usage-{day_of()}-p999999.jsonl"
    line = json.dumps({"ts": 1.0, "model": MODEL, "kind": "brain", "source": "max", "status": 200, "cost": 0.5})
    other.write_text(line + "\n" + line[:20], encoding="utf-8")
    assert m.today_totals() == {"requests": 2, "cost": pytest.approx(0.5 + first)}
    with open(other, "a", encoding="utf-8") as f:
        f.write(line[20:] + "\n")
    assert m.today_totals()["requests"] == 3                 # counted once, when complete
    # the reads are incremental: a second call reads nothing new
    sizes = dict(m._offsets)
    m.today_totals()
    assert m._offsets == sizes and all(v == os.path.getsize(k) for k, v in sizes.items())


def test_a_replaced_usage_file_is_read_again(tmp_path):
    m = Meter(tmp_path)
    f = tmp_path / f"usage-{day_of()}-p999998.jsonl"
    row = {"ts": 1.0, "model": MODEL, "kind": "brain", "source": "max", "status": 200, "cost": 0.1}
    f.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
    assert m.today_totals()["requests"] == 2
    f.write_text(json.dumps(row) + "\n", encoding="utf-8")   # shorter now (a test reset it, someone cleaned up)
    assert m.today_totals()["requests"] == 1


def test_dashboard_names_the_meeting_kinds(tmp_path):
    assert "meeting_check" in KIND_LABEL and "stt" in KIND_LABEL
    m = Meter(tmp_path)
    m.record(MODEL, "meeting_check", CALLS_SOURCE, 200, 10, {"in": 100})
    row = summary(m)["byFeature"][0]
    assert row["source"] == CALLS_SOURCE and row["kind"] == KIND_LABEL["meeting_check"]
