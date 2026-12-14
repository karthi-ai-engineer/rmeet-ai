"""Step 11 fix B (B19): asked to log a decision in a place turned off on the Setup page, Max told Rachitaa "I don't
have access to this channel, ask me in our 1:1 chat" (a wrong reason and wrong advice). The tool's refusal now gives
the model the exact words to say and forbids pointing elsewhere. Free: scripted AI, the real simulated world."""

from max.agent import plan_tools as pt
from max.agent.intake import Incoming
from max.agent.service import Answers
from max.llm import LLM
from tests.unit.test_agent import ID, Brain, Out, last_tool, limits_with, place, say, tool_call
from tests.unit.test_places_setting import run, save, w  # noqa: F401 (w: the fixture)


def test_an_off_place_refusal_gives_the_words_to_say(w, tmp_path, meter):
    k = w["k"]
    sync = place(k, "New model sync")
    assert save(w, "prince", [{"key": sync["key"], "reading": False}])[0] == 200
    brain = Brain([tool_call("offer_decision", what="Launch moves to 9 Jan", topic="launch date",
                             quote="the launch moves to 9 Jan"),
                   lambda turns: say(f"{last_tool(turns)}\nSTATUS: answered")])
    answers = Answers(k, LLM(brain, meter, ["main"]), limits_with(tmp_path, rerank=False, fact_check=False))
    inc = Incoming(id="q-off", text="@Max log this: the launch moves to 9 Jan", conversation_id=sync["graph_id"],
                   conversation_type="groupChat", asker_id=ID("prince"), asker_name="Prince", asker_mri="29:prince")

    async def go():
        await answers.take(inc, Out())
        await answers.wait()
    run(w, go())
    said = last_tool(brain.turns[-1])
    assert f'in these words: "{pt.NOT_READING_SAY}"' in said and "Don't suggest another place" in said
    assert "Setup page" in pt.NOT_READING_SAY and "not reading this place" in pt.NOT_READING_SAY
    assert k.conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 0
