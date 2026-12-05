# Max final: handover

Last updated: 5 Dec 2026. Read with `CLAUDE.md` (rules for Claude).

## 1. Where we are in one minute

- **Max** = a semi-autonomous AI teammate for Microsoft Teams. This is the **real product** (not a demo).
- **Built so far (each step: plan → tests → build → independent review → end-to-end test → docs):**
  Step 0 foundation · Step 1 any AI provider + one limits file (merged into `max-final`) · **Step 2 simulated Teams
  in the browser** (branch `step-2`): people, departments, channels (one private), chats, live updates; Max connects
  through the **real Bot Framework contract** (Teams SDK for Python) and says hello. `docs/plans/step-2.md`.
  **Step 11 R1 ready** (branch `step-11`, 5 Dec, on the HP Omen): 255 questions + 62 behaviour scenarios, one command
  for the whole real-AI round (`python run.py quality`), late-joiner privacy everywhere, 3 full runs in a row passed,
  final round all green except one memory gate in one run of three. R1 ready (checks done 5 Dec).
  `docs/plans/step-11.md` (Results).
  **Step 3 Thirdwave's world** (branch `step-3`): 45 days of history (~1,280 messages), 40 real files (Excel,
  PowerPoint, Word, PDF incl. scans, images), 116 planted facts proven by code, dates that slide to today.
  `docs/plans/step-3.md`, `world/README.md`.
  **Step 4 Max reads everything and keeps up to date** (branch `step-4`): through a fake **Microsoft Graph** (messages,
  chats, files + versions) and Graph **change notes**; files read by Docling / Excel / PowerPoint readers, OCR and AI
  vision; labelled pieces; search = privacy filter first, keyword + meaning, merged; a new post is searchable in ~1 s.
  Search page: Max → **Knowledge**. `docs/plans/step-4.md` (results, review, known gaps for the real tenant).
  **Step 10 setup page** (branch `step-10`): the team lead's 6-screen wizard in Max's app (Places on/off and
  history, who approves what, working hours + time zone, limits, emoji off, Review + change log); applies at once,
  no restart; a team owner sees only their own places; a wrong decision can be removed from the Plans tab.
  `docs/plans/step-10.md`. **Test speed** (merged): unit ~2-3 min, browser ~18 min, laptop stays usable.
  **Step 9 email and meetings** (branch `step-9`): a simulated Outlook (mail, calendars, meeting chats); Max writes an
  email in your name (the card is the email, only you approve, inside the company only), finds 3 free times and
  books / moves / cancels, posts a meeting brief in the meeting chat 15 min before with a countdown, and the weekly
  digest lists the team's meetings. `docs/plans/step-9.md`.
  **Step 8 Max keeps the work moving** (branch `step-8`): job engine + shared clock (simulator time travel),
  reminders with Later, working hours, decisions log ("Log it?"), "make a plan from this" → batch approval → living
  plan card + Plans tab (List), private chases (daily sweep, "Stop these"), weekly digest; checklist + notepad built
  but off by default (no gain). `docs/plans/step-8.md`.
  **Step 7 Max remembers** (branch `step-7`): thread summaries + compaction inside a run, people facts (who handles
  what, date + source, newest wins, per-source privacy), "what do you know about me?" (Correct / Delete), lessons from
  👎 with a reason (team lead accepts), forgetting (markers, every copy, leavers after 30 days). `docs/plans/step-7.md`.
  **Step 6 Cards, approvals, follow-ups** (branch `step-6`): Working + Stop, Continue, approval cards (Approve / Edit /
  Deny), follow-ups without @Max. `docs/plans/step-6.md`.
  **Step 5 Max answers with sources** (branch `step-5`): the agent loop (`max/agent/`; Pydantic AI only in
  `runner.py`; tool calling through `max/llm` `chat()`, any provider), reading tools (search with AI re-rank, threads,
  files, sheets by code, calculator, people), the audience set by code + live member check, answer checks (sources,
  numbers, AI fact-check; fix once, else "not sure"), Teams citations + "AI generated" + 👍/👎 saved, a separate
  weekly test budget, `run.py answer-quality`. `docs/plans/step-5.md`.
- **The design phase is DONE (26 Nov 2026).** All topics in `docs/plans/01-open-topics.md` are agreed, except
  **Max Meeting** (topic 7), which became its own module and is **paused until the chat Max (R1) is built**
  (`docs/plans/meeting/01-overview.md`). UI: `docs/plans/13-ui-design.md`; Max's character and chat animations:
  `docs/plans/14-avatar.md` (agreed 27 Nov).
- **Run it:** `python run.py start` → open http://localhost:5100 (switch person in the top bar, write `@Max`).
  Design showcases still work with URL params, e.g. `?view=chat&chat=max&demo=moments`.
- **R1 size:** one laptop, about 4 simulated users in 1-2 teams, Karthi plays all of them (`03-requirements.md` §1).
- In examples and the simulated team use the names **Karthi, Prince, Rachitaa, Praga**.

## 2. Read in this order

| File | What |
|---|---|
| `CLAUDE.md` | Rules: how to work with Karthi, models allowed, git, process |
| `docs/plans/01-open-topics.md` | **The master list of what's left to decide** (start here for the next session) |
| `docs/decisions.md` | Approved tech stack |
| `docs/plans/02-use-cases.md` | 45 use cases, control levels L0-L4, triggers, decisions (agreed) |
| `docs/plans/03-requirements.md` | Requirements, 13 rules, R1 scope, quality targets (approved) |
| `docs/plans/04-agent-design.md` | Agent loop design (approved), loop graph (section 11), 3 modes + skill files (section 12) |
| `docs/plans/pictures/agent-loop.excalidraw` | The loop as a diagram (open at excalidraw.com, or with the VS Code Excalidraw extension); quick picture: `pictures/agent-loop-preview.png` |
| `docs/plans/06-memory.md` | Memory design, all 6 parts agreed (26 Nov). Pictures in `docs/plans/pictures/`: `memory-stories.excalidraw` (simple, 4 stories) and `memory.excalidraw` (full), each with a `-preview.png` |
| `docs/plans/07-rag.md` | RAG (live knowledge) design, all parts + Decisions 1-4 agreed (26 Nov). Pictures in `docs/plans/pictures/` |
| `docs/plans/05-tools.md` | Tool contracts, all agreed (26 Nov) |
| `docs/plans/08-personality.md` | Personality and answer style, agreed (26 Nov) |
| `docs/plans/09-cards.md` | Cards and message formats, agreed (26 Nov); pictures `docs/plans/pictures/cards-*.png` |
| `docs/plans/10-skill-files.md` | Skill files list (agreed) |
| `docs/plans/11-sim-world.md` | Simulated Thirdwave world + test set (agreed; scale test later) |
| `docs/plans/12-build-plan.md` | Build steps in order + "R1 done" checklist (agreed) |
| `docs/plans/13-ui-design.md` | UI design, all agreed; mock-ups in `teams_sim/web/` |
| `docs/plans/meeting/01-overview.md` | Max Meeting module (paused) |
| `docs/plans/step-0.md` | Step 0 plan and results |
| `docs/plans/step-1.md`, `step-2.md`, ... | One file per build step: plan, results, review fixes, known gaps |
| `docs/plans/14-avatar.md` | Max's character + the chat animation moments (agreed 27 Nov) |
| `docs/plans/15-agent-frame.md` | **The agent frame: what exists and what each next step adds** |
| `docs/plans/README.md` | Map of the plans folder: numbered files in reading order + one `pictures/` folder |
| `docs/research/` | All research reports (Teams access, storage, AI stack, app stack, prototype review, knowledge/RAG, tools, competitors, memory) |

## 3. Key decisions so far (short)

| Area | Decision |
|---|---|
| Teams | **Simulated** for now (fake Microsoft cloud with real contracts). Real tenant later. IT admin only installs once. |
| Models | **Gemini only** for now: main `gemini-3.1-flash-lite`, backup `gemini-3.5-flash-lite` (2.5-flash-lite is blocked for new users). `gemini-embedding-2` allowed if tests show it helps. Qwen later. |
| Agent | **Pydantic AI**, only in `max/agent/runner.py` (swappable to LangGraph). 3 modes: workflow / simple loop / plan-then-act. Skill files per task type (written later). |
| Safety | Levels L0-L4, approvals by the right person (configurable), Stop button, budgets per task type + Continue card, loop guard, privacy filter, hidden-instruction guard |
| Memory | Compaction 40k/120k/200k (notepad: Step 8); thread summaries; people facts with date + source (newer wins); run cards 60 days; lessons only from people (team lead accepts); work-only memory; forgetting rules |
| Knowledge (RAG) | Agreed (`07-rag.md`): structure-based pieces, keyword + meaning search, AI re-rank to best 8, answer checks, ~250-question test set |
| Plans | Living plan card + Plans tab; Max's DB is the source of truth; no Microsoft Planner (Karthi, 26 Nov); Jira/Notion later |
| Time | Team time zone Asia/Tokyo, working hours 9:00-18:00 |

## 4. Setup on another machine (e.g. home laptop)

1. Install **Python 3.12+** (developed on 3.13), Git and **Node.js 20+** (builds the Teams screens).
2. Clone and switch to the work branch:
   ```
   git clone https://github.com/karthi-ai-engineer/rmeet-ai.git
   cd rmeet-ai
   git checkout max-final        # Steps 0-10 are all in it (4 Dec 2026)
   git checkout -b step-11       # Step 11 is built on its own branch
   cd max-final
   ```
3. Copy `.env.example` to `.env` and paste your **AI key** (`LLM_API_KEY`; the old `GEMINI_API_KEY` also works). Never commit `.env`.
4. `python run.py setup` (creates `.venv`, installs exact library versions), then `python run.py models` once
   (file-reading models, ~730 MB, into `data/models/`).
5. `python run.py test` → all pass (offline, free). `python run.py e2e` → end-to-end + browser tests (needs Node.js
   20+ and Microsoft Edge; builds the screens itself).
6. `python run.py check` → live check with the key (main, backup, fallback drill).
7. `python run.py start` → simulated Teams + Max on http://localhost:5100 (`python run.py stop` to stop).
8. `python run.py settings` → provider, models and every limit. Optional: `python run.py dashboard` → AI usage
   dashboard on http://localhost:8600. Own limits: copy lines from `limits.toml` into `data/limits.toml`.

Notes:
- `data/` (cost log, logs, database) is per machine and not in git. The daily cost cap ($1) counts per machine.
- **Not in git, redo by hand on a new machine:** (1) `.env` with your AI key (bring it from your password manager,
  never by chat or git); (2) `data/limits.toml` for the Step 11 week (Karthi OK'd $12 for that week):
  ```
  [ai]
  daily_requests = 2000
  test_budget_usd_per_week = 12.0
  ```
  Delete it after Step 11 to go back to the defaults.
- The first `run.py test` on a new machine is slower (~5-10 min): the fake company is built once and cached, file
  reading (OCR) is remembered after the first run. Then ~3 min unit, ~18 min browser.
- **Claude's own notes ("memory") stay on the office laptop.** Everything important is in `CLAUDE.md` and this file.
  Rules that lived only in that memory:
  - UI: Claude decides the design, builds it and shows PNG screenshots (no Figma round trips).
  - Light test runs (`run.py test` / `run.py e2e`) need no permission; ask only for heavy runs (no CPU limit,
    several heavy jobs at once, long real-AI runs), with the expected time.
  - Commits only as `karthi-ai-engineer` (repo-local `git config user.name karthi-ai-engineer` and
    `git config user.email 296384397+karthi-ai-engineer@users.noreply.github.com`: set both on the new clone).
- **Start Claude Code on the Omen** in the `max-final` folder and say: "Read HANDOVER.md and continue Step 11".

## 5. Next session: start here (5 Dec 2026)

**Where we stopped (5 Dec, Step 11 on the HP Omen):**
- **Step 11 built and tested** (branch `step-11`, not committed yet: Karthi commits). Results, fixes, the 5 rounds of
  the day and the honest gaps: `docs/plans/step-11.md` → Results. R1 checklist status: `12-build-plan.md` Part 2.
- 3 full runs in a row passed (1,401 unit + 42 browser each, same code). Final real-AI round
  `data/quality/2026-12-05-1119.json`: every gate passes, 0 leaks, except memory "summary items kept" 75% in one run
  of three (passed in ~15 other runs).
- **R1 checks done by Claude on Karthi's instruction** (5 Dec afternoon): 40 judged answers marked (the judge agrees
  90%, mark 85%), 25 questions checked (5 wording flags), F309/F312 kept, the one memory miss accepted, the working
  day played with the real AI (5 of 6 steps; the digest step's script was wrong). Karthi may redo any of them.
  **Step 11 = R1 ready.** Known gaps for after R1 (none a must-pass check): `docs/plans/step-11.md` → "Known gaps"
  (first: a plan from a long chat can still miss its newest page).
- `data/limits.toml` (local, $12 test week): ~$9.50 used on 5 Dec; deleted after Step 11 (5 Dec): the defaults apply again (copy it back from section 4 for another heavy test week).
- This PC only: the Teams screens need a 64-bit Node (`local-node/`, git-excluded); file reading on the GPU
  (`local-gpu/use_gpu.ps1` again after a `run.py setup`).
- **After R1: Max Meeting** (unchanged plan below).

**Earlier (4 Dec):**
- **Step 10 DONE** (branch `step-10`): unit 1,302 + browser 41 pass. Waiting for Karthi's OK to merge into
  `max-final` and push.
- **Next: Step 11 (R1 ready), on the HP Omen at home** (branch `step-11` from `max-final`). Plan:
  `docs/plans/step-11.md`: read all of it, the "Plan review fixes" and "Karthi's answers (4 Dec)" sections win over
  the draft. Order:
  1. Write `docs/plans/step-11-contract.md` first (file names, formats, who owns which file).
  2. Groundwork (Claude): quality runs on a copy of the data, the simulator's "delete a message", the group-chat
     late-joiner privacy gap, model prices and the round budget as settings.
  3. Two builders in parallel, never on the same files: A = question set 121 -> ~255 + world additions;
     B = behaviour scenarios 37 -> ~62 + `run.py quality`.
  4. First real-AI round (~$1.75, alone, light) -> fix each failure with a test -> code review once.
  5. 3 free scripted-AI runs in a row passing + the final real-AI round passing once.
  6. Karthi marks 40 AI-judged answers (~20 min). Docs. R1 done.
  Estimate: 10-14 h of work, much of it machine time.
- Office laptop only (later): remove the old `.claude/worktrees/` copies; Karthi reviews the Step 8 "decided while
  away" items (`step-8.md`).
- **Max Meeting planning (4 Dec, branch `meeting-design`, pushed; plan only, build after R1).** Plan:
  `docs/plans/meeting/01-overview.md` (parts table) + `02-max-side.md` (details). Agreed: Parts 0, 1, 2 (connection),
  4 (all animations locked; options pages `docs/plans/meeting/max-*-options.html`, the meeting demo `?view=meeting`),
  5 (answering: 2 spoken sentences + full chat answer, voice Kokoro `af_heart`), 6 (summary in the meeting chat,
  fixed format, "Save decisions", transcript 30 days, no email). Transcription: Gemini 3.1 flash-lite.
  **Open:** Part 7 testing (Karthi: decide later, keep it short), Part 8 code layout, Part 3 hearing (sentence ends,
  "was Max called?": own discussion, last). Next extension after meetings: 1:1 calls with Max.
  New way of working (CLAUDE.md steps 0 and 3): research agents before big plans, a scout before building.
- R2 ideas + extension catalogue (research): `docs/plans/r2-ideas.md`; showcase workflows:
  `docs/research/showcase-workflows.md`.

**Earlier (3 Dec):**
- **Step 9 DONE** (branch `step-9`, pushed). Built in 5 lanes over 2 rounds + 2 review rounds. Results: unit + e2e
  pass; real AI: email 97%, meetings 95%, brief 100% (0 leaks everywhere), answers 98% (best so far). Details,
  review fixes and known gaps: `docs/plans/step-9.md`.
- **For Karthi to decide:** a logged decision stays when its message is deleted, and a wrong decision can't be removed
  (only replaced). A stray decision from a Step 8 browser check made answers wrong and was removed by hand.
- Try it: `python run.py start`, open http://localhost:5100. As Prince in your chat with Max: "email Praga the new
  launch date" → the card → Approve and send → Praga's Mail. "Set up 30 minutes with Praga and Rachitaa next week" →
  pick a time → everyone's Calendar. **Time** → just before a Teams meeting → the brief counts down in its chat.
- **Next: Step 10** (setup page), see `12-build-plan.md`. Still open from Step 8: Karthi reviews the "decided while
  away" items in `step-8.md`.
- **How we work (agreed 2 Dec):** small verified parts; only one worker per area of code; real-AI tests always run
  alone; free tests may run in parallel. Browser checks in the live simulator must not leave decisions / tasks
  behind (use **Reset world** after, and check `decisions`).
- `product_marketing/` has its README only; Karthi will give the order and plan.
- Test budget: raised to $10 for this week in `data/limits.toml` (local, not in git), which also raises the daily AI
  limit to 2,000. Delete that file to go back to the defaults.

**Step 8 (2 Dec):** DONE (`step-8`, pushed); plan quality 86%; the notepad is off by default (no gain).

**Earlier (30 Nov):**
- **Step 2 DONE** (`step-2`), **Step 3 DONE** (`step-3`), **Step 4 DONE** (`step-4`, pushed), **Step 5 DONE**
  (`step-5`, built on `step-4`): Karthi merges them into `max-final` when happy.
- **Git identity:** commit only as `karthi-ai-engineer` (repo-local `git config user.email` =
  `296384397+karthi-ai-engineer@users.noreply.github.com`; check it on a new clone). Old commits under the company
  account stay as they are (Karthi, 27 Nov).
- **Karthi wants to play with examples** in the simulated Teams to check everything (`python run.py start`).
- **Step 6 DONE** (branch `step-6`, on `step-5`): cards work (Working + Stop, Continue, per-person buttons, first click
  wins, expiry), approvals (`post_message` into another place, checked again at Approve, privacy guard), follow-ups
  without @Max (quiet on 100% of the real-AI test). `docs/plans/step-6.md`. Where the agent frame stands:
  `docs/plans/15-agent-frame.md`.
- Today's AI request limit was raised to 2,000 in `data/limits.toml` (local, not in git) so Karthi could try the cards;
  the default (1,000) applies again when that file is removed.
- Try Step 5: `python run.py start`, open http://localhost:5100, play Rachitaa, ask in Sales > Big accounts
  "@Max what's Northwind's order number?"; hover [1]; 👍. Ask Max in your 1:1 chat as Prince and as Rachitaa about
  the GPU budget (only Prince gets it). Step 4's search page: Max → Knowledge.

**Keep the rules in `CLAUDE.md`:** one part at a time, limits are settings, model stays swappable, Claude decides UI
details and shows images, test end to end before saying something works.
