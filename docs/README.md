# Docs

Everything behind Max's design: the fixed decisions, the design plans, one plan per build step, and the research
those plans rest on. New to the repo? Read [../START-HERE.md](../START-HERE.md) first.

| Folder / file | What |
|---|---|
| [decisions.md](decisions.md) | The approved tech stack, AI stack, storage design, reliability rules and folder layout. Changes only with an explicit OK |
| [plans/](plans/) | Design plans (`01`-`15`), build steps (`step-0` … `step-14`), the meeting module (`meeting/`) |
| [research/](research/) | The research behind the plans. Each file is dated and marks claims it could not verify |
| [plans/pictures/](plans/pictures/) | Diagrams and screen images used by the plans |

## Design plans

Read in number order. Each one was agreed before any code was written for it.

| File | What's inside |
|---|---|
| [01-open-topics.md](plans/01-open-topics.md) | The master list of design topics and what was decided for each |
| [02-use-cases.md](plans/02-use-cases.md) | What Max does: the use cases, its tools, and the control levels L0-L4 |
| [03-requirements.md](plans/03-requirements.md) | Rules R-1 … R-13, what is in R1, quality targets |
| [04-agent-design.md](plans/04-agent-design.md) | The agent loop as nodes and edges, modes, gates, states |
| [05-tools.md](plans/05-tools.md) | Every tool's exact inputs and outputs, and the rules all tools follow |
| [06-memory.md](plans/06-memory.md) | Working memory, thread summaries, facts about people, lessons, forgetting |
| [07-rag.md](plans/07-rag.md) | The live knowledge system: history, updates, file reading, pieces, search, re-rank, answer checks, testing |
| [08-personality.md](plans/08-personality.md) | Tone, answer shape, how Max says "not sure" or "no", follow-ups without @Max |
| [09-cards.md](plans/09-cards.md) | Every card and message format |
| [10-skill-files.md](plans/10-skill-files.md) | Which task types get a skill file |
| [11-sim-world.md](plans/11-sim-world.md) | The sample company, its data, planted facts, and the test set |
| [12-build-plan.md](plans/12-build-plan.md) | The build steps in order, and what "R1 done" means |
| [13-ui-design.md](plans/13-ui-design.md) | The simulated Teams screens, cards and Max's chat (pictures `ui-*.png`) |
| [14-avatar.md](plans/14-avatar.md) | Max's face: the animated cloud used in the simulator, website and videos |
| [15-agent-frame.md](plans/15-agent-frame.md) | Which parts of the agent exist and which step added each one |
| [r2-ideas.md](plans/r2-ideas.md) | Ideas noted for the release after R1. Not planned or built |

## Build steps

One step adds one complete feature: plan, tests first, build, review, end-to-end test. Each step file ends with its
results and known gaps. A `-contract.md` file fixes file owners, names and formats for the builders of that step.

| Step | What it adds |
|---|---|
| [step-0](plans/step-0.md) | The foundation: `run.py`, settings, logs, the model client with a backup model, the database, the AI usage meter |
| [step-1](plans/step-1.md) | Any AI provider by settings only, and every limit in one file that applies without a restart |
| [step-2](plans/step-2.md) | The simulated Teams for real (people, channels, chats, live updates); Max connects through the real bot protocol and says hello |
| [step-3](plans/step-3.md) | The sample company's world: history, real files, planted facts proven by code, dates that slide to today |
| [step-4](plans/step-4.md) | Max reads everything through Microsoft Graph, stays current through change notes, and searches it |
| [step-5](plans/step-5.md) | Ask Max anything: the agent loop, reading tools, answer checks, Teams citations, thumbs up/down |
| [step-6](plans/step-6.md) | Cards that work (Working + Stop, Continue, approvals before posting elsewhere) and follow-ups without @Max |
| [step-7](plans/step-7.md) | Max remembers: thread summaries, who handles what, "what do you know about me?", lessons from feedback, forgetting |
| [step-8](plans/step-8.md) | Keeping work moving: reminders, decisions log, plans with a living plan card, private chases, weekly digest, time travel in the simulator |
| [step-9](plans/step-9.md) | Email in your name and meetings: find a time, book, move, cancel, and a brief before each meeting |
| [test-speed](plans/test-speed.md) | Lighter, faster test runs that keep the machine usable |
| [step-10](plans/step-10.md) | The team lead's setup page (places, approvers, working hours, limits), with its API in [step-10-api](plans/step-10-api.md) |
| [step-11](plans/step-11.md) | R1 ready: 255 test questions, 62 behaviour scenarios, one command for the full real-AI quality round. Contract: [step-11-contract](plans/step-11-contract.md) |
| [step-12](plans/step-12.md) | Max hears and speaks in the simulated meeting. Contract: [step-12-contract](plans/step-12-contract.md) |
| [step-13](plans/step-13.md) | In the call, part 2: pause / resume, "One moment.", the transcript kept, "Max, note that ...", "What did I miss?". Contracts: [13a](plans/step-13-contract.md), [13b](plans/step-13b-contract.md) |
| [step-14](plans/step-14.md) | The summary after the meeting: decisions and next steps posted to the meeting chat |

## The meeting module

Max in live calls has its own design, in its own folder.

| File | What |
|---|---|
| [meeting/01-overview.md](plans/meeting/01-overview.md) | The module: its parts, where each part runs, what is agreed |
| [meeting/02-max-side.md](plans/meeting/02-max-side.md) | Max's side: the connection, hearing, answering, the summary |

## Research

| File | Topic |
|---|---|
| [ai-stack.md](research/ai-stack.md) | Models for thinking, hearing, voice and embeddings, some measured on a laptop |
| [app-stack.md](research/app-stack.md) | The app stack: Teams SDK, web server, database, frontend |
| [teams-access.md](research/teams-access.md) | How to get Max into a real Teams tenant |
| [storage.md](research/storage.md) | Storage design: raw, working and app data |
| [prototype-review.md](research/prototype-review.md) | What to keep, drop and fix from the earlier prototype (not in this repo) |
| [knowledge.md](research/knowledge.md) | How Max finds answers in a big team: search first, then open only what is needed |
| [rag-advanced-retrieval.md](research/rag-advanced-retrieval.md) | Chunking, keyword plus meaning search, re-ranking |
| [rag-answer-accuracy.md](research/rag-answer-accuracy.md) | Turning found pieces into a correct, cited answer |
| [rag-extraction-ocr.md](research/rag-extraction-ocr.md) | Reading Word, Excel, PowerPoint, PDF, scans and images into searchable text |
| [rag-history-scale.md](research/rag-history-scale.md) | How much history Max reads, and how it scales |
| [rag-live-updates.md](research/rag-live-updates.md) | Keeping the search index live and correct on top of Graph change notes |
| [rag-real-systems-eval.md](research/rag-real-systems-eval.md) | How real company search assistants are built, and how to prove accuracy |
| [memory-agent.md](research/memory-agent.md) | Working memory, compaction, episodic memory |
| [memory-team.md](research/memory-team.md) | Team and people memory, forgetting, per-person vs team |
| [memory-build-2026.md](research/memory-build-2026.md) | Details and recent evidence for building the memory design |
| [memory-lessons-teams-2026.md](research/memory-lessons-teams-2026.md) | Lessons from feedback, Teams contracts, "what Max knows" |
| [tools.md](research/tools.md) | Tool options: web, files, timers, apps, agents, charts |
| [step-8-jobs-reminders-chases-digest.md](research/step-8-jobs-reminders-chases-digest.md) | Job engine, simulated clock, reminders, chases, weekly digest |
| [step-8-decisions-tasks-plans.md](research/step-8-decisions-tasks-plans.md) | Decisions log, tasks and the living plan card |
| [step-8-long-tasks-notepad-plan.md](research/step-8-long-tasks-notepad-plan.md) | Long tasks, the notepad, plan-then-act |
| [step-9-email.md](research/step-9-email.md) | Sending and reading email in the asker's name |
| [step-9-scheduling.md](research/step-9-scheduling.md) | Finding time, booking, moving and cancelling meetings |
| [step-9-brief-and-sim.md](research/step-9-brief-and-sim.md) | The meeting brief, and the simulated mailbox and calendar |
| [meetings-live.md](research/meetings-live.md) | Following a live Teams meeting as text |
| [meetings-asr.md](research/meetings-asr.md) | Speech-to-text options for live meetings |
| [meetings-live-agent.md](research/meetings-live-agent.md) | Max as a live meeting agent: was Max called, when to speak, latency, cost |
| [teams-animation.md](research/teams-animation.md) | Making Max feel alive inside Teams within the platform's limits |
| [use-cases-market.md](research/use-cases-market.md) | What comparable AI teammates offer |
| [competitors-meetings.md](research/competitors-meetings.md) | Meeting AI products and the Microsoft ecosystem |
| [competitors-workspace.md](research/competitors-workspace.md) | Workspace AI teammates and knowledge agents |
| [showcase-workflows.md](research/showcase-workflows.md) | A few named workflows that show what Max does |

## Pictures

[plans/pictures/](plans/pictures/) holds every diagram. A diagram is an `.excalidraw` file (open it at
excalidraw.com or with the VS Code Excalidraw extension), usually with a `-preview.png` next to it. Names start
with the topic: `agent-loop`, `rag-*` (knowledge), `memory-*`, `cards-*`, `meetings-*`, `world-*`, `avatar-*`,
`ui-*` (screens), and `step10-*` / `step12a-*` for step results.

## Glossary

| Term | Meaning |
|---|---|
| R1 / R2 | The first release / the release after it |
| Step | One build unit that adds one complete feature (`plans/step-N.md`) |
| Simulated Teams, simulator | `teams_sim/`: a Teams-like app plus a fake Microsoft cloud that speaks the real contracts |
| Real tenant | A real Microsoft 365 organisation with real Teams. The next move after the simulator |
| World | The sample company the simulator starts with (`world/`). Max never reads it directly |
| Planted fact | A fact placed in the world on purpose, so tests can check that Max finds it |
| Trap | A planted fact meant to mislead, such as an old date that was later changed |
| Canary word | A secret word that appears only in the private channel. If it shows up anywhere else, privacy failed |
| Place | A channel or chat Max is in |
| Audience | Everyone who will see an answer. Set by code; it decides which places Max may use |
| Late joiner | Someone added to a chat or call later. While they are in the audience, Max does not use what was said before they joined |
| Piece | A searchable chunk of a message, thread or file (a sheet row, a slide, a PDF page) |
| Keyword / meaning search | SQLite full-text search plus embedding search, merged into one ranked list |
| Re-rank | An AI pass that puts the best search candidates first |
| Change note | Graph's short "something changed" notification; Max then fetches only the changed item |
| Activity | The Bot Framework JSON message Teams sends to a bot and a bot sends back |
| Adaptive Card | Microsoft's JSON card format; Max's cards use Universal Actions for buttons |
| Run | One piece of work for one message: intake, agent loop, checks, reply |
| Control levels L0-L4 | How much Max may do: L0 no tool, L1 read, L2 write in its own space, L3 only after approval, L4 never |
| Approval | A card where the right person approves, edits or denies before Max acts in their name |
| Skill file | A short how-to (`max/agent/skills/*.md`) loaded only for one task type |
| Job | Scheduled work in Max's own job engine: reminders, daily chases, weekly digest |
| Chase | A private reminder to someone about their own open task |
| Digest | The weekly summary of decisions, tasks and meetings, built by code |
| Brief | The short note Max posts in a meeting chat before the meeting |
| Lesson | What Max learns from a thumbs-down with a reason, once the team lead accepts it |
| Notepad / checklist | Working notes for long tasks; built but off by default |
| Raw / Working / App data | The three storage groups: data as received, rebuildable tables and index, and Max's own state |
| Quality round | The full test run with a real AI model (`run.py quality`), scored by code and an AI judge |
| Test budget | The weekly AI budget for quality tests, separate from the team's daily budget |
| Lane | One speaker's audio path in a call: voice detection, then a sentence, then speech-to-text |
| Audio door | The future connection that brings real Teams call audio to Max |
| Contract | In a step: the file that fixes owners, names and formats before builders start. Elsewhere: a Microsoft interface (Bot Framework, Graph) |
