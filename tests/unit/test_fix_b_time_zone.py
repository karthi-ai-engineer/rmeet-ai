"""Step 11 fix B (B05, final round): "remind me at 9am London time" became a reminder at 09:00 Tokyo, because the
tool took only a team-time `time` and the model had to convert (it didn't). schedule_job now takes the zone the
person named and code converts; the read-back is in the team's time. Free: no AI."""

from datetime import datetime, timezone

import pytest

from max.agent.job_tools import ScheduleArgs, when_from, zone_of
from max.agent.tools import ToolError

TOKYO = "Asia/Tokyo"
NOW = datetime(2026, 12, 4, 1, 0, tzinfo=timezone.utc)          # Fri 4 Dec, 10:00 Tokyo, 01:00 London


def test_a_time_in_another_zone_is_converted_by_code():
    t = when_from(ScheduleArgs(text="call Daniel", time="09:00", time_zone="London"), NOW, TOKYO, "09:00")
    assert t == datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)             # 09:00 London = 18:00 Tokyo, today
    t = when_from(ScheduleArgs(text="x", time="00:30", time_zone="Europe/London"), NOW, TOKYO, "09:00")
    assert t == datetime(2026, 12, 5, 0, 30, tzinfo=timezone.utc)            # passed in London: the next one
    t = when_from(ScheduleArgs(text="x", day="2026-12-07", time="09:00", time_zone="new york"), NOW, TOKYO, "09:00")
    assert t == datetime(2026, 12, 7, 14, 0, tzinfo=timezone.utc)            # 09:00 EST on Mon 7 Dec


def test_the_team_zone_and_unknown_zones():
    t = when_from(ScheduleArgs(text="x", time="16:00"), NOW, TOKYO, "09:00")
    assert t == datetime(2026, 12, 4, 7, 0, tzinfo=timezone.utc)             # no zone: the team's (as before)
    with pytest.raises(ToolError, match="already passed"):                   # team time already passed: asks (as before)
        when_from(ScheduleArgs(text="x", time="09:00"), NOW, TOKYO, "09:00")
    with pytest.raises(ToolError, match="time zone"):
        zone_of("Atlantis")
    with pytest.raises(ToolError, match="repeating"):
        when_from(ScheduleArgs(text="x", time="09:00", time_zone="London", repeat="daily"), NOW, TOKYO, "09:00")
