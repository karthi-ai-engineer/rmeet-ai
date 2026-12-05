"""Step 11 fix B (memory set, S04: 1 of 3 runs left a changed decision out of the chat's summary entirely): the
summary prompt now says a changed decision stays as ONE line with where it ended and what it replaced. The model's
behaviour is measured by tests/memory_quality.py (S04); here, free: the rule is in the prompt any model gets."""

from max.memory import threads


def test_the_summary_prompt_keeps_a_changed_decision():
    p = threads.PROMPT.lower()
    assert "a decision that was changed" in p and "never leave a decision out because it changed" in p
    assert "what it replaced" in p
    threads.PROMPT.format(memory="(none)", messages="m1: x")        # still a valid template
