"""Step 11 fix B (B24): "Max, turn the digest off" made the model call task_reminders(on=false), so Prince's own task
reminders stopped and Max said "OK, I've turned off your task reminders" (a wrong action; the digest is a team
setting on the Setup page). The tool's description, as the model is offered it, now says it is not for the digest or
any setting and where those are changed. Free (the model's choice is measured by tests/behaviour_quality.py B24)."""

from max.agent import tools


def test_task_reminders_is_not_offered_for_the_digest():
    desc = next(d for name, d, _ in tools.specs("answer") if name == "task_reminders")
    assert "NOT for the team's weekly digest" in desc and "Setup page" in desc
