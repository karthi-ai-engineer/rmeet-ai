# Research: long tasks, the notepad and plan-then-act (Step 8f, 2 Dec 2026)

Builds on `06-memory.md` Part 1 (the notepad), `04-agent-design.md` §12 (3 modes), `09-cards.md` (Working, Continue),
`memory-agent.md` §2 and the code (`runner.py`, `compact.py`, `service.py`, `intake.py`, `tools.py`). Only new detail here.

## Headline
- **The agreed idea holds up.** The leading agents all keep a short list of steps that the model writes during long
  work: Claude Code, Codex, Manus, Cursor, Devin and Deep Research. Anthropic and OpenAI also keep a notes or progress file.
  Our notepad (steps + findings with source ids, ~2k tokens, outside the history, never cut) is the same pattern.
- **Change 1: one loop, not a separate PLAN node.** These products plan **inside the normal loop**, with one tool and
  the same model. There is no separate planner call. Separate planner/executor systems win benchmarks only with a
  trained planner or a replan call after every step, which costs more. So "plan, then act" = **the simple loop + the checklist**.
- **Change 2: the model decides when to make a checklist, and code nudges it.** No task-type rule for chat requests.
  Workflows (mode 1) stay in code.
- **Change 3: no separate "approve the plan" card.** Each L3 action already gets its own approval card showing the
  exact text (Step 6b). The checklist is shown at once with Stop. A second approval would only add clicks.
- **Name it the "checklist" for people.** "Plan" already means the team's plans (living plan card, Plans tab, `plan.md`).
- **The evidence is real but modest.** It mostly comes from web and coding benchmarks. The gain is bigger for small models
  like the flash-lite model we use. **We prove it ourselves** with an on/off test before relying on it.

## 1. How the best agents keep a plan and notes

| Product | What it keeps | Who writes it | Shown to the user | Source |
|---|---|---|---|---|
| Claude Code | To-do list: pending / in progress / done, **one in progress at a time**; used for 3+ step tasks, skipped for trivial ones | Model, via a tool (rewrites the list) | Live checklist | [Agent SDK: todo tracking](https://code.claude.com/docs/en/agent-sdk/todo-tracking) |
| Codex | `update_plan`: steps + status; **feeds compaction and resume prompts** | Model, via a tool | Plan panel | [Codex update_plan opt-in (Aug 2026)](https://codex.danielvaughan.com/2026/08/31/codex-cli-update-plan-tool-opt-in-external-planning-competing-surfaces/) |
| Codex (long work) | ExecPlan: Progress (timestamped checkboxes), Surprises, Decision log, Outcomes; "restart from only the plan" | Model edits a file | File | [OpenAI cookbook: PLANS.md](https://developers.openai.com/cookbook/articles/codex_exec_plans) |
| Manus | `todo.md`, rewritten and ticked each step; ~50 tool calls per task. "Reciting its objectives into the end of the context" | Model | File | [Manus: context engineering](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus) |
| Cursor | Plan mode: plan + to-dos, editable before "Build"; "not needed for quick changes" | Model; user edits | Plan + to-do list | [Cursor plan mode](https://cursor.com/docs/agent/plan-mode), [blog](https://cursor.com/blog/plan-mode) |
| Devin 2.0 | Plan shown at start; **waits 30 s for feedback, then goes on**; explicit approval optional | Model | Plan | [Devin docs](https://docs.devin.ai/work-with-devin/interactive-planning) |
| Gemini / ChatGPT Deep Research | Research plan shown first, editable ("Edit plan") | Model | Plan | [Gemini help](https://support.google.com/gemini/answer/15719111), [OpenAI help](https://help.openai.com/en/articles/10500283-deep-research-faq) |
| Anthropic long-running harness | Feature list in **JSON, the agent may only flip a `passes` field**; `claude-progress.txt` log | Model, narrow edits | Files | [Anthropic, Nov 2025](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) |
| Anthropic context guide | "Structured note-taking": notes outside the context, read back later (Pokémon tallies, NOTES.md) | Model | n/a | [Anthropic, Sep 2025](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) |
| LangGraph | Planner → executor → replanner after each step | Separate calls | Up to you | [LangChain: planning agents](https://www.langchain.com/blog/planning-agents) |

**Lessons we take:**
1. **Steps + status, short, one "doing".** Everyone uses this shape.
2. **Narrow edits beat rewrites.** Anthropic only lets the agent flip a status field ("the model is less likely to
   overwrite JSON"). ACE finds that full rewrites shrink a context and drop key detail ("context collapse",
   [ACE, ICLR 2026](https://arxiv.org/abs/2510.04618)). This is the same reason our thread summaries are edited, not rewritten.
3. **Put it at the end of what the model reads, every call** (Manus "recitation"). Keep the start of the prompt stable.
4. **Keep failures visible.** "Erasing failure removes evidence" (Manus). A failed step stays as "failed: why".
5. **2026 trend: Claude Code and Codex made the to-do tool opt-in** for their strongest models. Claude Code: "newer
   models track multi-step work without a written todo list". Codex's reasons were wasted calls when nobody watches,
   and a second planner (Jira/Linear) drifting from it. For Max: (a) small models still gain; (b) the visible card and
   surviving a pause are real value; (c) **don't let the run checklist compete with team plans** (naming, below).

## 2. The evidence: does a plan + notes help long tasks?

| Finding | Number | Source |
|---|---|---|
| Planner + executor, plan re-made as the page changes | 57.6% on WebArena-Lite, top score then (planner **trained** on synthetic plans) | [Plan-and-Act, 2025](https://arxiv.org/abs/2503.09572) |
| Plan with reasons per step vs plain ReAct | +70% action recall (avg of 5 models); fine-tuned 70B +28% goal completion vs GPT-4 | [Pre-Act, 2025](https://arxiv.org/abs/2505.09970) |
| Re-planning after each step | Up to +13.7 points success on WebChoreArena | [WebDART, 2025](https://arxiv.org/abs/2510.06587) |
| Plan format and the model that writes it | Both "significantly influence" success on hard WebArena tasks (checklist, subgoals, pseudocode, narrative) | [PlanAhead, 2026](https://arxiv.org/abs/2605.29927) |
| Long tasks fail on **execution**, not reasoning | Errors compound; models "self-condition" on their own earlier errors; thinking helps | [Illusion of diminishing returns, ICLR 2026](https://arxiv.org/abs/2509.09677) |
| Notes outside the context + clearing old tool results | +39% vs baseline (clearing alone +29%); 84% fewer tokens in a 100-turn search test (self-reported) | [Anthropic context management](https://www.anthropic.com/news/context-management) |
| "Plan-and-execute is faster and cheaper" | Claimed, mainly from a cheaper executor model; frequent re-planning eats the saving; one hands-on test found it costlier | [LangChain](https://www.langchain.com/blog/planning-agents), [DEV comparison](https://dev.to/jamesli/react-vs-plan-and-execute-a-practical-comparison-of-llm-agent-patterns-4gh9) |
| Plan fixed before reading outside content | Injected text can't add new actions (it can still change arguments) | [Prompt-injection design patterns, 2025](https://arxiv.org/abs/2506.08837) |

**Plain reading:** a written plan that is **updated as results come in** helps, especially for weaker models and
tasks of 10+ steps. A plan written once and never changed helps less. The big numbers come from trained planners or
web tasks, not from team chat work, so **our own on/off test decides** (section 7).

**Plan drift** (the plan says one thing while the agent does another) is the top user complaint in Cursor's forum
(to-dos not ticked, old to-dos staying; [example](https://forum.cursor.com/t/plan-mode-todo-list-does-not-update/137115)).
The Anthropic harness saw two more failures: **doing too much at once** and **declaring victory early**. Guards in code (§5) target all three.

## 3. What people should see (the Working card)

| Study | Finding | Source |
|---|---|---|
| CHI 2026, N=45, multi-step assistant | Showing planned steps and intermediate results **improved perceived speed, trust and experience, and lowered load** vs silence. People want lots of detail at first, less once it proves reliable | [Kirmayr et al.](https://arxiv.org/abs/2602.15569) |
| CHI 2025, N=248, plan-then-execute assistant | Plausible-looking plans make people **trust wrong plans**; plan quality matters | [He et al.](https://arxiv.org/abs/2502.01390) |
| Magentic-UI (Microsoft, 2025) | People edit plans to add preferences, and want **to see when the plan changes**. Guards are wanted for risky actions (email, payment) and found annoying for low-risk ones | [Magentic-UI](https://arxiv.org/abs/2507.22358) |

**Liked:** the checklist with ✅ for done, the current step, "changed because…". **Noise:** every tool call, findings
(not yet checked, and they may hold numbers), long lists, a card that doesn't match what Max is doing.

## 4. The notepad and compaction

| Question | Answer (agreed design + this research) |
|---|---|
| Never cut | The notepad is **not part of the history**. Code adds it to each model call, so compaction can't touch it. (Also never cut: the request, the situation, actions and approvals, the source ids.) |
| Where it goes | The **last** message of each call ("Your checklist and notes: …"), not the instructions: recency for attention (Manus), and the start of the prompt stays stable |
| Size | ~2k tokens (setting). Steps ≤ 12 (setting), each ≤ 120 characters; findings one line each, ≤ 200 characters, **each with real S-ids** |
| Who writes | **The model**, via one tool. **Code** checks it, stores it, enforces size, and draws the card |
| Pause / Continue / restart | Saved with the run (a JSON field on `runs`, written on each change), so it survives Continue, approval pauses and restarts. The Continue card reads "done / left" **from the checklist** |
| After 120k (summary) | The AI summary of old steps keeps working. The notepad is what the model itself chose to keep, so the two support each other |
| Answer checks | The notepad is **never evidence**. The checks compare against what tools really showed (`run.evidence`), so a wrong note can't make a wrong number "pass" |

## 5. Recommended R1 design (minimal)

### 5.1 One mode switch, no extra AI call
- Mode 1 (workflows) unchanged: code. Mode 2 = the loop. **Mode 3 = the same loop once the model writes a checklist.**
- **The model decides.** The tool description and `base.md` say: "For a task with 4+ steps, or any action
  (posting, tasks, email), write a checklist first. Skip it for a simple question."
- **Code nudges** (no AI cost): after `checklist_nudge_after_steps` (4) tool calls with no checklist, one line is added:
  "This is a longer task: write your checklist." A skill file can also say "start with a checklist" (e.g. `plan.md`).

### 5.2 One tool: `update_checklist` (L1, plain Python in `tools.py`)
```
update_checklist(steps: list[{text, status}] | None,      # status: todo | doing | done | failed | skipped
                 why_changed: str | None,                 # required when steps are added, removed or reworded
                 add_notes: list[{text, sources: [S-ids]}] | None,
                 drop_notes: list[int] | None)            # to make room when it is full
```
Code checks (a bad call comes back to the model as a plain-words problem, like the other tools):
- At most one `doing`. A `done` or `failed` step can't disappear (code puts it back). Steps ≤ 12.
- Changing the steps needs `why_changed`, which the card shows ("Changed: the Osaka sheet isn't there; using the PDF").
- Every note needs at least one S-id from this run (`run.source()`); a note's sources must be allowed for this audience.
- Over the size limit → "Your notepad is full: drop or merge notes".
- Steps are the model's own words, but **an L3 action still pauses for its approval card** (exact text, the right
  approver; already built). The checklist itself never grants anything.

### 5.3 Guards against drift and early "done" (code, free)
| Problem | Guard |
|---|---|
| Checklist goes stale | After `checklist_stale_after_calls` (5) tool calls with no update, one line: "Update your checklist." |
| Declaring victory early | The model answers while steps are still open → one reminder ("steps 4-5 are open: finish them or say why"). Then the answer is posted with a short "Not done: …" line from the checklist |
| A step ticked but never worked on | The audit records the tool calls made while each step was "doing". The test (not the live run) flags `done` steps with none |
| Too many steps for the budget | §5.5 |

### 5.4 Card changes (`cardjson.working`, `continue_card`)
```
Working on it                                   (who asked · Stop)
✅ Read the 3 sales threads   ✅ Checked the order sheet   (+1 done)
▶ Writing the summary for #leads…
•  Post it in #leads (you approve first)
Changed: the Osaka sheet isn't there, used the PDF instead
Step 6 of about 9
```
- At most ~7 lines (phone): done steps folded after 3, at most 3 next steps, "Changed" shown until the next update.
- No findings, no tool chatter. Runs without a checklist keep today's card.
- Updated only when the checklist changes (plus the existing 1.5 s minimum gap).
- Continue card: "Done: 5 of 9 steps" + the open steps, instead of "searched 3 times".
- The final answer replaces the card as today. The checklist stays in the run record (60 days).

### 5.5 Budget for a big checklist
Today every chat request starts as `answer` (8 steps, 60 s, $0.02). A 15-step checklist would hit Continue twice.
**Recommended:** when the first checklist has more steps than the budget allows, Max shows the existing **Continue card
right away**: "This needs about 14 steps (~$0.04, ~3 min)" + the steps → **Continue** / **Just a quick answer**. Continue
gives the `long` budget (defaults from `04-agent-design.md` §2's `plan` row: 20 steps, 180 s, $0.05; all settings). One
click, only for big tasks, with real information before any money is spent. This works like Devin and Deep Research.

### 5.6 Code touched (small)
| File | Change |
|---|---|
| `runner.py` | `Loop.notes: Callable[[], str] \| None`: in `think()` the text is added as the last turn of each call and never kept in the history. No new Pydantic AI feature |
| `tools.py` | `update_checklist` + a `Checklist` dataclass on `Run` (plain Python) |
| `service.py` | nudges, the open-steps reminder, the card data, the early Continue, saving with the run, Continue "done/left" |
| `compact.py` | warning text: "write what you still need in your notepad, with its source id" |
| `store/runs.py` | one JSON column `notes` |
| `limits.toml [agent]` | `notepad_max_tokens = 2000`, `checklist_max_steps = 12`, `checklist_nudge_after_steps = 4`, `checklist_stale_after_calls = 5`, `long_steps = 20`, `long_seconds = 180`, `long_cost_usd = 0.05` |

Provider-neutral: a normal function tool and plain text, so any model with tool calling can use it. No Gemini-only or
OpenAI-only features. LangGraph could replace the runner: it only needs to call `notes()` before each model call.

## 6. Compared with what we agreed
| Agreed | Verdict |
|---|---|
| Notepad = plan + findings, one line each with source ids, ~2k, every call in long tasks, never cut | **Keep** (place it last; findings must have real S-ids) |
| Survives pauses, ticked off step by step, adjusted when a step fails | **Keep** (a reason is required, shown on the card) |
| A separate PLAN node with its own AI call | **Change**: the checklist tool inside the loop (no extra call; how Claude Code, Codex and Manus work) |
| Intake (code) picks mode 3 from the task type | **Change** for chat requests: the model decides, code nudges. Workflows stay code |
| Plan approval only if the plan has L3 actions | **Change**: no plan approval. Each L3 action is approved with its exact text (stronger: you see the real email or post, not a step title). A big plan asks once about budget (§5.5) |
| `run_notes` table + `note()` tool (`memory-agent.md`) | **Simplify**: one JSON column + one tool for steps and notes |

## 7. How to test it

**Free tests (offline, scripted model, `tests/unit/`):**
- Tool checks: one `doing`; done steps can't vanish; `why_changed` required; S-ids real and allowed; size cap; drop notes.
- The notepad is in every model call, last, and never in the saved history. It survives the 40k stubs, the 120k
  summary, Continue, an approval pause and a restart.
- The nudge fires after 4 calls with no checklist, and the stale reminder after 5 calls with no update. Open steps at the
  end → one reminder, then the "Not done" line.
- Card: folding, ≤ 7 lines, the "Changed" line, no findings. Continue card from the checklist. Early Continue when steps > budget.
- An L3 step still pauses for its own approval. A note never counts as evidence in the answer checks.

**Real-AI scenarios (run alone, from the test budget):** ~10 long tasks + 6 short questions in the Thirdwave world,
for example:
1. "Catch me up on the three sales threads this week and post a 5-line summary in #leads" (L3 approval at the end).
2. "Compare Northwind's orders across the regional sheets and the PDF" (big files force a 40k clear: notes must keep the numbers).
3. A planted missing file → a step fails → re-plan with a reason.
4. A task that needs Continue, with a restart in between.
5. "Make tasks for what we agreed in this thread and remind owners Friday" (actions; uses Step 8's task tools when ready).
6. Short control questions (must not get a checklist, and must not get slower or costlier).

**Quality measures (pass marks are settings in `[quality]`):**
| Measure | How (scored by code) | Start target |
|---|---|---|
| Long-task success | All planted facts present with correct sources | ≥ 80%, and **better than with the notepad off** |
| On/off test | The same scenarios with `notepad_max_tokens = 0` | If there is no gain, keep the checklist for the card and Continue, drop the notes |
| Checklist when needed | Long tasks with a checklist | ≥ 90% |
| No checklist on short questions | Short questions without one | ≥ 90% |
| Honest ticks | `done` steps that had ≥ 1 tool call while `doing` | ≥ 95% |
| Note ids valid | Code-checked | 100% (hard rule) |
| Cost / clicks | $ per long task; Continue clicks per task | ≤ $0.06; ≤ 1 click |
| No regression | Step 5 answer test + Step 7 memory test still pass | Same as before |
Plus a browser check: the card at phone width, with ticks updating in place.

## 8. Open questions for Karthi (with my recommendation)
1. **No separate "approve the plan" card; each L3 action keeps its own approval with the exact text?** Recommend **yes**.
2. **The model decides when to make a checklist (code nudges after 4 steps), instead of a task-type rule?** Recommend **yes**.
3. **A big checklist (more steps than the budget) shows the Continue card right away, with steps, cost and time?**
   Recommend **yes**: one click, before money is spent.
4. **Call it the "checklist" for people, and keep "plan" for the team's plans?** Recommend **yes**.
5. **Show the notes on the card too?** Recommend **no**: steps only. Notes are unchecked and may hold numbers.
6. **Keep the final checklist in the run record (60 days), for "what did you do?" later?** Recommend **yes** (free; the U14 feature itself stays R2).
7. **Test money:** about $1 is left this week. The on/off test is ~32 runs (~$0.6-1.0). Recommend: the free tests and
   the notepad-on run now, the on/off comparison at the start of next week's budget.
