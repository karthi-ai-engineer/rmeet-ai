"""Step 11 fix phase A (answers and knowledge), offline and free: each test is a bug the first real-AI quality round
found on 5 Dec 2026 (data/quality/2026-12-05-0103.json), fixed in Max's tools, answer checks or prompts."""

import re

from max.agent import checks, service
from max.llm import Result, ToolCall
from tests.unit.test_agent import answer, last_tool, personal, say, tool_call, world  # noqa: F401 (world: fixture)


# ---------------------------------------------------------------- numbers the answer works out and shows (F285, F250)

def test_a_total_with_its_working_shown_is_supported_by_code():
    rows = "| Line A | Day | 60 |\n| Line A | Night | 40 |\n| Line B | Day | 55 |"
    assert checks.unsupported_numbers("All shifts together: 60 + 40 + 55 = **155** units a day.", rows) == []
    assert checks.unsupported_numbers("¥62,000 − ¥58,280 = ¥3,720 per card.", "62000 | 58280") == []
    # a number from the question counts as known (the round passes it with the evidence): "a 13-week quarter"
    assert checks.unsupported_numbers("107 × 13 = 1,391 vs 1,390 in the review.", "107 | 1,390\nover a 13-week") == []
    assert checks.unsupported_numbers("107 x 13 = 1,391", "107\n13-week quarter") == []


def test_wrong_or_made_up_working_is_still_flagged():
    rows = "| Line A | Day | 60 |\n| Line A | Night | 40 |\n| Line B | Day | 55 |"
    assert checks.unsupported_numbers("60 + 40 + 55 = 165 units.", rows) == ["165"]      # wrong sum
    assert checks.unsupported_numbers("60 + 41 = 101 units.", rows) == ["41", "101"]     # 41 is in no result
    assert checks.unsupported_numbers("In total **155** units.", rows) == ["155"]        # no working shown


def test_the_fixer_keeps_a_supported_conclusion_and_the_fact_check_takes_dates_without_a_year():
    """F158, F250, F285: right answers were "fixed" into "I cannot confirm"; F084: the fact-check called "Wed 9 Dec"
    a problem because the source had no year."""
    assert "never turn a supported answer into" in checks.FIX_PROMPT and "30 + 25 + 20 = 75" in checks.FIX_PROMPT
    assert "a date without its year" in checks.FACT_PROMPT and "has NOT happened" in checks.FACT_PROMPT


def test_a_shown_total_passes_the_answer_checks_end_to_end(world, tmp_path, meter):
    def sheet_total(turns):
        rows = re.findall(r"\|\s*(\d+)\s*\|", last_tool(turns))
        sid = re.search(r"\[(S\d+)\]", last_tool(turns)).group(1)
        return say(f"All shifts together: {' + '.join(rows)} = **{sum(map(int, rows))}** units a day [{sid}].\n"
                   "STATUS: answered")
    r = answer(world, tmp_path, meter, [tool_call("search_knowledge", query="production schedule units per shift"),
                                        sheet_total],
               personal(world["k"], "prince", "How many units do all the production line shifts make together?"))
    text = r["out"].posted[0].text
    assert re.search(r"= \*\*\d+\*\* units", text) and checks.NOT_SURE not in text, text


# ---------------------------------------------------------------- tools (F273, F281, F288)

def test_catch_up_on_a_name_takes_the_place_called_that(world, tmp_path, meter):
    """F273: "What did I miss in Pricing?" matched the channel Pricing AND the meeting chat "Pricing weekly": Max asked
    back. The place CALLED "Pricing" wins; a name that fits several equally still asks."""
    r = answer(world, tmp_path, meter, [tool_call("list_recent", place="Pricing", since="2026-11-01"),
                                        say("ok\nSTATUS: answered")],
               personal(world["k"], "prince", "What did I miss in Pricing since 1 Nov?"))
    out = last_tool(r["brain"].turns[-1])
    assert "matches several places" not in out and "Product Planning > Pricing" in out, out[:300]
    r = answer(world, tmp_path, meter, [tool_call("list_recent", place="Product Planning", since="2026-11-01"),
                                        say("ok\nSTATUS: answered")],
               personal(world["k"], "prince", "What did I miss in Product Planning?"))
    assert "matches several places" in last_tool(r["brain"].turns[-1])


def test_someone_not_in_the_directory_sends_the_model_to_the_posts(world, tmp_path, meter):
    """F281: "Daniel Okafor's job title?" stopped at the company directory; he is a supplier's contact."""
    look_up = Result("", {"in": 500, "out": 20}, [ToolCall("c1", "list_people", {"name": "Daniel Okafor"})])
    r = answer(world, tmp_path, meter, [look_up, say("ok\nSTATUS: not_found")],
               personal(world["k"], "praga", "What's Daniel Okafor's job title?"))
    out = last_tool(r["brain"].turns[-1])
    assert "outside the company" in out and "search_knowledge" in out


def test_an_earlier_version_of_a_file_is_read_when_asked(world, tmp_path, meter, monkeypatch):
    """F288: "What weight did the first version of the spec sheet give?": only the current version was readable.
    (Version 1 is older than the default 30-day window and never shown then: test_review_fixes_product.py; here the
    place reads 60 days back.)"""
    monkeypatch.setattr(world["k"], "window_for", lambda place_key: 60)
    def open_file(turns):
        sid = re.search(r"\[(S\d+)\][^\n]*spec sheet", last_tool(turns)).group(1)
        return tool_call("read_file", file_id=sid)

    def open_v1(turns):
        sid = re.search(r"\[(S\d+)\]", last_tool(turns)).group(1)
        return tool_call("read_file", file_id=sid, version="1")
    r = answer(world, tmp_path, meter, [tool_call("search_knowledge", query="Raptor X9 spec sheet weight", kind="file"),
                                        open_file, open_v1, say("ok\nSTATUS: answered")],
               personal(world["k"], "prince", "What weight did the first version of the spec sheet give?"))
    turns = r["brain"].turns[-1]
    tools_out = [t.text for t in turns if t.role == "tool"]
    now, old = tools_out[-2], tools_out[-1]
    # (the unit tests' quick Word reader skips tables, so the weights themselves are not in the text here)
    assert "Versions: 1.0" in now and "current)" in now and "Specification (v2)" in now
    assert "OLDER version" in old and "Specification (v1)" in old and "(v2)" not in old, old[:400]
    # the old version's parts are sources of their own (cited apart from the current version's)
    assert set(re.findall(r"\[(S\d+)\]", old)).isdisjoint(re.findall(r"\[(S\d+)\]", now))
    r2 = answer(world, tmp_path, meter, [tool_call("search_knowledge", query="Raptor X9 spec sheet weight", kind="file"),
                                         open_file, lambda t: tool_call("read_file", file_id="S1", version="7"),
                                         say("ok\nSTATUS: answered")],
                personal(world["k"], "prince", "And version 7?"))
    assert "has no version 7" in last_tool(r2["brain"].turns[-1])


# ---------------------------------------------------------------- the answer instructions (general, any model)

def test_the_instructions_cover_the_answer_test_findings():
    text = service.instructions()
    for must in ("that IS the answer",                     # F027, F158: found in other words = found
                 "not a quote or a list",                  # F306: our limit is not their quote
                 'Start with "No" or "Not yet"',            # F084, F231: "did we tell them?" is answered by no
                 "never list the parts and leave the total out",   # F285
                 "used as given",                          # F250: the question's premise
                 "no 🔍",                                   # F273: a question back is not "not found"
                 "list_recent(place=X, since=…)",          # F274: catch-up reads the whole window
                 "someone from outside",                   # F281
                 'Never "the group"',                      # F264
                 "version=",                               # F288
                 "in concrete terms"):                      # F313, F317: the decision's date / amount
        assert must in text, must


# ---------------------------------------------------------------- the answer test itself (F224)

def test_the_judge_knows_who_asked():
    """F224: "Mei Chen runs it; she took over from you", said to Praga, was judged wrong ("from Praga" expected)."""
    from tests import answer_quality as aq
    q = {"type": "latest", "bucket": "knowledge", "person": "praga", "question": "Who runs the supplier review call?",
         "expected": "Mei Chen (took it over from Praga)"}
    assert 'asked by Praga: "you" / "your" in the teammate\'s answer mean Praga' in aq.judge_prompt(q, "from you")


# ---------------------------------------------------------------- decisions and tool marks (F313, F250)

def test_a_decisions_own_message_is_read_as_it_is_now(world):
    """F313 / F317: the log line said "moves a week later"; its own message has the date. message_now gives that
    message's current text, and nothing from a place the audience may not see."""
    from max.agent import tools
    from max.store import knowledge as kn
    k = world["k"]
    pricing = next(p for p in kn.places(k.conn) if p["name"] == "Product Planning > Pricing")
    msg = next(m for m in kn.messages_in(k.conn, pricing["key"]) if "5%" in str(m.get("body")))
    run = tools.Run(knowledge=k, audience=frozenset({pricing["members"][0]}), allowed={pricing["key"]}, tz=k.tz)
    assert "5%" in tools.message_now(run, pricing["key"], msg["id"])
    run.allowed = set()
    assert tools.message_now(run, pricing["key"], msg["id"]) == ""
    assert tools.message_now(tools.Run(knowledge=k, audience=frozenset(), allowed={pricing["key"]}, tz=k.tz),
                             pricing["key"], "no-such-id") == ""


def test_a_tool_name_used_as_a_citation_is_taken_out():
    assert checks.TOOL_MARK.sub("", "107 × 13 = **1,391** [calc], close to 1,390 [S1].") == \
        "107 × 13 = **1,391**, close to 1,390 [S1]."


# ---------------------------------------------------------------- search (F231, F288)

def test_a_search_without_other_phrasings_also_uses_the_question_as_asked(world, monkeypatch):
    """F231: one keyword search ("launch date Northwind Rachitaa") missed "I'll send Northwind the new launch date
    together with the quote by ...": the person's whole question is searched too when the model gives no phrasings."""
    from max.agent import tools
    k, asked = world["k"], []
    real = k.search

    async def record(question, *a, **kw):
        asked.append(question)
        return await real(question, *a, **kw)
    monkeypatch.setattr(k, "search", record)
    run = tools.Run(knowledge=k, audience=frozenset(), allowed=set(), tz=k.tz, rerank=False,
                    context="When will Rachitaa send Northwind the new launch date?\nearlier: hello")
    world["loop"].run_until_complete(tools.call(run, "search_knowledge", {"query": "launch date Northwind"}))
    assert asked == ["launch date Northwind", "When will Rachitaa send Northwind the new launch date?"]
    asked.clear()
    world["loop"].run_until_complete(tools.call(run, "search_knowledge", {"query": "launch date Northwind",
                                                                         "other_phrasings": ["new date"]}))
    assert asked == ["launch date Northwind", "new date"]          # the model's own phrasings are kept as they are


def test_a_file_hit_says_the_file_has_earlier_versions(world, tmp_path, meter, monkeypatch):
    monkeypatch.setattr(world["k"], "window_for", lambda place_key: 60)     # version 1 is inside a 60-day window
    r = answer(world, tmp_path, meter, [tool_call("search_knowledge", query="Raptor X9 spec sheet", kind="file"),
                                        say("ok\nSTATUS: answered")],
               personal(world["k"], "prince", "What does the spec sheet say?"))
    out = last_tool(r["brain"].turns[-1])
    spec = [line for line in out.splitlines() if "spec sheet" in line and line.startswith("[S")]
    assert spec and all("version 2.0; earlier: 1.0 (read_file with version=)" in line for line in spec), spec


def test_a_search_for_something_else_is_not_mixed_with_the_question(world, monkeypatch):
    """A step of a bigger task ("Share the order number in Sales General" -> search "project codename") keeps its own
    query only: the question is added only to a search that is the question in short."""
    from max.agent import tools
    k, asked = world["k"], []
    real = k.search

    async def record(question, *a, **kw):
        asked.append(question)
        return await real(question, *a, **kw)
    monkeypatch.setattr(k, "search", record)
    run = tools.Run(knowledge=k, audience=frozenset(), allowed=set(), tz=k.tz, rerank=False,
                    context="Share the Northwind order number in Sales General")
    world["loop"].run_until_complete(tools.call(run, "search_knowledge", {"query": "project codename for the GPU deal"}))
    assert asked == ["project codename for the GPU deal"]
