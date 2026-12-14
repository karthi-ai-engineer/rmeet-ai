# Plans: read in number order

## Design (what Max is and how it works)

| File | What's inside | Status |
|---|---|---|
| `01-open-topics.md` | The master list: what's agreed, what's still open | — |
| `02-use-cases.md` | What Max does: 45 use cases, control levels L0-L4 | ✅ |
| `03-requirements.md` | Rules R-1…R-13, R1 scope, quality targets | ✅ |
| `04-agent-design.md` | The agent loop, modes, skill files | ✅ |
| `05-tools.md` | Every tool: exact inputs and outputs | ✅ |
| `06-memory.md` | Working memory, thread summaries, people facts, forgetting, Max Personal | ✅ |
| `07-rag.md` | Live knowledge: history, updates, extraction, pieces, search, re-rank, checks, testing | ✅ |
| `08-personality.md` | Tone, emoji signposts, answer shape, unsure/wrong/no, speaking first | ✅ |
| `09-cards.md` | All cards and message formats | ✅ |
| `10-skill-files.md` | Which task types get a skill file | ✅ |
| `11-sim-world.md` | The simulated team, its data, planted facts, and the test set | ✅ |
| `12-build-plan.md` | The coding steps in order, and what "R1 done" means | ✅ |
| `13-ui-design.md` | UI design: theme, all screens, cards, Max's chat (pictures `ui-*.png`) | ✅ |
| `14-avatar.md` | Max's face and animations | ✅ |
| `15-agent-frame.md` | The agent frame: which parts of the agent exist and which step added them | ✅ |
| `meeting/01-overview.md`, `meeting/02-max-side.md` | **Max in meetings**: joins calls, hears, answers out loud, notes, summary after the call | ✅ (real Teams side later) |
| `r2-ideas.md` | Ideas for after the first release (notes only) | — |

## Build steps (one file per step: plan, tests, results)

| File | Step | Status |
|---|---|---|
| `step-0.md` | The foundation | ✅ |
| `step-1.md` | Any AI provider + all limits in one settings file | ✅ |
| `step-2.md` | The simulated Teams, for real (+ Max says hello) | ✅ |
| `step-3.md` | Thirdwave's world: the simulated company (history, files, reset) | ✅ |
| `step-4.md` | Max reads everything and keeps up to date | ✅ |
| `step-5.md` | "@Max what did we decide…?" → correct answer with sources | ✅ |
| `step-6.md` | Cards work (Stop, approvals, Continue) + follow-ups without @Max | ✅ |
| `step-7.md` | Max remembers | ✅ |
| `step-8.md` | Max keeps the work moving | ✅ |
| `step-9.md` | Email and meetings | ✅ |
| `test-speed.md` | Lighter, faster tests | ✅ |
| `step-10.md` (+ `step-10-api.md`) | Setup page for the team lead | ✅ |
| `step-11.md` (+ `step-11-contract.md`) | R1 ready: hardening, the full test sets, 3 clean runs | ✅ |
| `step-12.md` (+ `step-12-contract.md`) | Max hears and speaks in the (simulated) meeting | ✅ |
| `step-13.md` (+ `step-13-contract.md`, `step-13b-contract.md`) | Pause, "one moment", "note that", "what did I miss?", transcript kept | ✅ |
| `step-14.md` | The summary after the meeting | 🔄 built, final checks open |

A `-contract` file is the build contract for parallel builders (file names, formats, owners), written before any code.

**`pictures/`** holds every picture: an `.excalidraw` file (open at excalidraw.com or with the VS Code Excalidraw
extension) and/or a `.png` quick view. Names start with the topic (`rag-…`, `memory-…`, `cards-…`, `agent-loop…`).

Research behind these plans: `docs/research/`.
