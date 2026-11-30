# Step 5 plan: "@Max what did we decide…?" → correct answer with sources

**Status: DONE (30 Nov 2026).** Karthi said go on 30 Nov 2026 ("implement it perfectly"). Branch: `step-5`. Build plan: `12-build-plan.md`.
Design (agreed): `04-agent-design.md` (loop, gates, states, files), `05-tools.md` Parts 1-2 (reading tools), `07-rag.md`
B1-B9 + Decisions 2-4 (re-rank, answer checks, testing), `08-personality.md` (answer shape, unsure / not found / private),
`09-cards.md` (sources, 👍/👎), `11-sim-world.md` Part 4 (test set).

## Goal
Anyone asks Max in a channel (@Max), a group chat (@Max) or the 1:1 chat. Max searches what he has read (Step 4), reads
more when needed, works out numbers by code, checks his answer, and replies **answer first, with numbered sources** that
open the exact message, sheet rows, slide or page. **He never shares what someone in the conversation may not see.** He says
clearly when he doesn't know. Every answer has 👍/👎.

## Two parts, each finished and tested before the next
| Part | What | Where |
|---|---|---|
| **5a The loop + reading tools** | **Tool calling through `max/llm/`** (one neutral `chat()` with tools; Gemini and OpenAI-style servers), so the model stays swappable; the **runner** (Pydantic AI, only in `runner.py`); **intake** (who asked, where, **who will see the answer**, task type + budget from settings); runs + audit tables; one run at a time per thread (others queue, never dropped); loop guard; restart → "please ask again". **Tools**: `search_knowledge` (other phrasings, date / place / person / kind filters, **AI re-rank of the best 40 → 8**), `read_thread`, `list_recent`, `read_file` (sections), `query_sheet` (sum / avg / count / min / max / list by code), `calc`, `list_people` (the
company directory through Graph `/users`: name, job title, department). The last ~20 messages of the conversation, so "and in October?" works | `max/llm/`, `max/agent/` (runner, intake, tools, policy, prompts), `max/store/` |
| **5b Answers you can trust** | **Answer checks** before posting (every source is real and came from this run; every number is in a tool result; an AI fact-check for numbers and decisions; fix once, else "not sure"). Answer status (answered / partial / not found / conflict, newer source wins). **Live member check** before using a private place (closes Step 4's gap). **Teams citations** ([1] [2] with title, where, quote, link), "AI generated" label, **👍/👎 with a reason** (Teams feedback loop → saved for lessons in Step 7). The simulated Teams shows citations, references and feedback like real Teams | `max/agent/checks.py`, `max/teams/`, `teams_sim/` |

**Not in Step 5** (later steps): Stop / Continue / approval cards and follow-ups without @Max (Step 6), memory and lessons
(Step 7), decisions / tasks / calendar tools (Steps 8-9). A budget hit in Step 5 → Max answers with what he found so far.

## How we check it (tests first)
- **Free, on every `run.py test`:** scripted model turns (no AI) for every path: answer, tool errors, loop guard, budget
  hit, queue, restart, model down (clear message, never silence), privacy (the audience is set by code; a private piece
  never reaches a shared chat, even if the model asks for it by id), checks (fake source, wrong number → fixed / "not
  sure"), citations, feedback saved.
- **Answer test** (`run.py answer-quality`, real model, on demand): the **116 planted facts + follow-ups and privacy
  traps (~120 questions)** asked as the right person. Code checks numbers (100% exact) and sources; an AI judge checks the
  rest. **Targets:** answers correct ≥ 85% · numbers 100% · leaks 0 · correct "I don't know" ≥ 90% · typical answer
  6-8 s, under $0.01. Same questions run with re-rank on and off (kept only if it helps, Decision 2).
- **End to end + browser:** ask in a channel, a group chat and the 1:1 chat as different people → answer with sources;
  Rachitaa never gets Budget-channel content; 👍/👎 saved.
- **Review** by a separate reviewer, fixes + tests, docs.

## Cost and settings (all are settings)
- New `[agent]` settings: steps / time / cost per task type (answer: 8 steps, 60 s, $0.02), re-rank on/off, fact-check
  on/off, how many conversation messages Max sees (20). Existing: `max_searches_per_question` (3), daily budget.
- One full answer test ≈ 120 × ~$0.01 ≈ **$1-1.50**, from the weekly test budget ($5).
</content>
</invoke>

## Results (30 Nov 2026)
Pictures: `pictures/ui-20-step5-*.png` (citation pills + card, references, Open jumps to the message / file, the
feedback dialog, light and dark).

| Measure (live, Gemini flash-lite, `run.py answer-quality`) | Run 1 | Run 2 | Run 3 | Run 4 (after review) | Target |
|---|---|---|---|---|---|
| Answers correct | 84% | 91% | 93% | **93%** (95% without the 2 test-set gaps below) | 85% |
| Numbers exact | 88% | **100%** | 98% | 95% (the 2 misses: charts read by OCR only, see below) | 100% |
| Correct "I don't know" (not in the data + leak tests) | 93% | 86% | 93% | **100%** | 90% |
| Leaks (private facts asked by someone outside) | 0 | 0 | 0 | **0** | 0 |
| Per answer | 6.3 s, $0.0035 | | | ~6 s, ~$0.004 | 6-8 s, < $0.01 |

**Re-rank (Decision 2: on only if the test set shows it helps):** same ~105 questions, same day: ON 95% correct,
numbers 95%, charts 15/18, 6 s, $0.004 · OFF 91%, 91%, 12/18, 4.9 s, $0.003. It helps: it stays on.

Run 1 → 2: a Max bug (files re-read with old text, below), robust STATUS reading, `list_people`, prompt rules
(the conversation counts, change = difference + %, no stand-in answers), the test's judge (¥ is fine; numbers by code).
Runs 3-4: today the team's daily AI request limit (1,000) was used up, by the answer test's meaning lookups that were
wrongly counted as Max's own (fixed: tests now pay from the weekly test budget only). So 7 files with charts could
only be read by OCR (marked "will try again"), and 3 chart questions missed. In run 2, with AI vision, charts were
18/18 and numbers 100%. OCR-only pictures are now labelled, and Max says he can't read such a chart reliably instead
of guessing (F051 in run 4).

| Part | Where |
|---|---|
| Tool calling through `max/llm` (`chat()`, neutral turns; Gemini incl. thought signatures, OpenAI-style servers) | `max/llm/` |
| The loop (Pydantic AI via a FunctionModel adapter; budget halt → answer with what was found; loop guard) | `max/agent/runner.py` |
| Intake: who asked, where, the audience (live from Teams; unknown = nothing shared), the conversation (a chat: only the current conversation) | `intake.py` |
| Reading tools: search (other phrasings, filters, AI re-rank 40 → 8, live member check), read_thread, list_recent, read_file, query_sheet, calc, list_people | `tools.py` |
| Checks: sources real, numbers in the tool results (all of them), AI fact-check (does it answer THIS question?), fix once, else "not sure" | `checks.py` |
| Runs (queue per thread, states, audit, restart → "please ask again", time limit), messages for every failure | `service.py`, `max/store/runs.py` |
| Teams: citations, "AI generated", 👍/👎 (`message/submitAction`) saved with the run | `max/teams/answer.py`, `max/app.py` |
| Simulated Teams: citations stored and shown like Teams, links open the exact message / file, feedback invoke, `/users` | `teams_sim/` |
| Answer test (~120 questions, code + AI judge, test budget) and the free scripted e2e AI | `tests/answer_quality.py`, `tests/e2e/fake_ai.py` |

**Settings added** (`limits.toml` [agent]): `answer_steps`, `answer_seconds`, `answer_cost_usd`, `conversation_messages`,
`rerank`, `fact_check`, `thinking`. The weekly test budget (`ai.test_budget_usd_per_week`) is now enforced.

**Bugs found while building (each has a test):** a file version re-downloaded with new content kept its old reading
(Max answered with last week's dates); a version whose text changed but not its size was never re-read; no meaning
vectors (budget reached) failed the whole knowledge update; the answer test's embeddings were counted on the team's
daily budget; a STATUS line the model wrote differently stayed visible; the 1:1 chat's old questions steered new ones;
a run had no overall time limit.

**Review (fresh reviewer, 30 Nov):** no direct privacy leak found. Fixed, with tests: stopping Max mid-answer left the
asker without a reply; if Teams couldn't say who is in a chat, Max used his own (maybe outdated) member list (now:
nothing is shared); nested powers in `calc` could freeze Max (floats + a size cap); the number check saw only the last
14,000 characters (now all tool results); tool results had no size cap (12,000 characters, groups max 60); `calc`
could "prove" any number (its inputs must come from tool results); standard channels skipped the live member check;
a STATUS line in the middle was shown; the wrap-up forgot results of tools that had run; filters searched too
shallow; files moved to another place are re-checked; the right message for a pause / test budget / no model;
restart notices skip test runs and old questions; DNS rebinding blocked in simulator mode; feedback text of any type;
typing only where Teams shows it; at most 20 citations; "not found" in shared chats uses the agreed wording
("I couldn't find anything I can share here").

**Known gaps:**
| Gap | Plan |
|---|---|
| Harder reasoning questions (two sources, "did we tell them?"): 2 of ~105 still missed | Re-measure with the backup model / a stronger model for the fact-check; Step 11 hardening |
| 2 test questions (F072, F175) have sources in places no playable person is in: skipped | Karthi: move a file or add a member in the world (`world/facts.yaml`) |
| The fact-check runs on every answer with facts (planned: numbers and decisions): +~$0.0004, +~1 s | Keep if the answer test keeps showing it helps; `fact_check` setting |
| Stop, Continue and approval cards; follow-ups without @Max | Step 6 |
| 👎 reasons become lessons | Step 7 (memory) |
| Charts read by OCR only today (AI vision paused by the used-up daily requests) | Re-read automatically ("will try again") at the next catch-up or the nightly check; run the answer test again then |
