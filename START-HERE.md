# Start here

A guide for developers who are new to this repo. It covers what lives where, which rules never change, how to run
it, and how one question moves through the code. For what Max does, see [README.md](README.md).

## 1. What this repo is

Max is an AI teammate for Microsoft Teams. It reads the team's channels, chats and files, answers `@Max` questions
with sources, remembers who handles what, keeps plans and reminders moving, and joins meetings to listen, answer
and write the summary afterwards.

**Where it runs today:** in a simulated Teams (`teams_sim/`) that speaks the real Microsoft contracts (Bot Framework,
Microsoft Graph, Adaptive Cards). Max cannot tell the simulator from real Teams. Moving to a real Microsoft 365
tenant is the next step. For chat, the code is built so that the move is a settings change (`TEAMS_MODE=teams`).
Live calls will also need an audio connection on the real Teams side.

## 2. The 2-minute map

| Folder / file | What lives there | Start with |
|---|---|---|
| `max/` | Max, the bot. Talks only through Microsoft contracts | `max/app.py` |
| `max/agent/` | The agent: intake, loop, tools, answer checks, cards, jobs | `max/agent/service.py` |
| `max/llm/` | The model client. The only code that knows which AI provider is used | `max/llm/client.py` |
| `max/knowledge/` | Reading (Graph sync, file extraction) and search | `max/knowledge/search.py` |
| `max/teams/` | What Max posts: answers with citations, cards, follow-up rules | `max/teams/answer.py` |
| `max/memory/` | Thread summaries, facts about people, lessons, forgetting | `max/memory/facts.py` |
| `max/plans/` | Decisions log, tasks, chases, weekly digest | `max/plans/digest.py` |
| `max/mail/`, `max/meetings/` | Email in your name, finding times, booking, meeting briefs | `max/meetings/briefs.py` |
| `max/calls/` | Max in a live call: hearing, answering aloud, notes, the summary afterwards | `max/calls/service.py` |
| `max/graph/` | The Microsoft Graph client | `max/graph/client.py` |
| `max/store/` | One SQLite database, plain SQL, no ORM | `max/store/db.py` |
| `max/setup/` | The team lead's setup page (places, approvers, hours, limits) | `max/setup/service.py` |
| `ai_usage/` | AI usage meter, prices and dashboard. Every AI call goes through it | `ai_usage/meter.py` |
| `limits.toml`, `limits.py` | Every limit and budget, in one file | `limits.toml` |
| `teams_sim/` | The simulated Teams: server, fake Microsoft cloud, React screens | `teams_sim/server.py` |
| `teams_sim/cloud/` | Fake Bot Framework service, fake Graph, change notes, calls, Outlook | `teams_sim/cloud/bot_connector.py` |
| `teams_sim/web/` | The Teams-like screens (React, Vite, Fluent UI) | `teams_sim/web/src/App.tsx` |
| `world/` | The sample company the simulator starts with: people, history, files, planted facts | `world/README.md` |
| `voice/` | Local text-to-speech server (Kokoro) for Max's voice in calls | `voice/server.py` |
| `tests/` | `unit/` (offline), `e2e/` (programs + browser), `*_quality.py` (real AI) | `tests/e2e/test_answers_e2e.py` |
| `docs/` | Decisions, design plans, step plans, research | [docs/README.md](docs/README.md) |
| `product_marketing/` | The website and the feature videos | `product_marketing/README.md` |
| `run.py` | One command for everything (standard library only) | `run.py` |
| `data/` | Runtime files: database, logs, models, test output. Not in git | |

## 3. Rules that never change

These come from [docs/decisions.md](docs/decisions.md). A unit test (`tests/unit/test_boundaries.py`) enforces the
import rules.

| Rule | What it means in the code |
|---|---|
| The AI model is swappable | Only `max/llm/` knows the provider (Gemini now, any OpenAI-compatible server too). No provider-only features anywhere else. Embeddings sit behind one `embed()` function |
| The agent framework is swappable | Pydantic AI is used in `max/agent/runner.py` only. Tools, prompts, approvals and history are plain Python, so another runner can replace that one file |
| Every limit is a setting | Budgets, prices, time limits and message limits live in `limits.toml`. Your own edits go in `data/limits.toml` and apply without a restart. Machinery numbers (retry counts, search tuning) stay named constants with a comment |
| Secrets only in `.env` | Keys never go in code, docs or git. Settings are printed with values hidden |
| Max talks only through Microsoft contracts | `max/` never imports `teams_sim/` or `world/`. It reads through Graph and posts through the Bot Framework, like in real Teams |
| The audience is set by code | Who will see an answer decides what Max may use. No tool input and no model output can widen it |
| Tests are offline and free by default | `run.py test` and `run.py e2e` use fake AI servers. Only the `*-quality` commands call a real model |

## 4. Run it

**You need:** Python 3.12 or newer (developed on 3.13), Node.js 20+ (64-bit) for the Teams screens, and Microsoft
Edge for the browser tests (no browser download). An AI key (Gemini by default) is needed only to chat with Max for
real, not for the tests.

```
cp .env.example .env          # then paste your AI key into .env; never commit it
python run.py setup           # creates .venv and installs requirements.txt (again only when it changes)
python run.py models          # once: file-reading models and call models into data/models/ and voice/models/
python run.py start           # simulated Teams + Max + voice server in the background
                              # open http://localhost:5100
python run.py stop
```

Every command runs `setup` first, so a fresh clone can also start with `python run.py test`.

In the simulated Teams, **Playing as** (top bar) switches between the team members, **Reset world** goes back to
the start set, and the clock button moves time forward (reminders, briefs, the weekly digest). Logs are in
`data/logs/`.

**All `run.py` commands** (`python run.py help` prints the same list):

| Group | Command | What |
|---|---|---|
| Everyday | `setup` | Create `.venv` and install the pinned libraries |
| | `start` / `stop` | Start / stop the simulated Teams (port 5100), Max (3978) and the voice server (8400) |
| | `settings` | Show the AI provider, models and every limit in use (keys hidden) |
| | `check` | Live check with the real key: main model, backup model, today's cost |
| | `dashboard` | AI usage dashboard on http://localhost:8600 (daily budget, pause switch) |
| | `models` | Download the model files once (file reading, voice, voice detection) |
| Tests | `test` | All offline unit tests. `--workers N` sets the number of processes; a path runs one file |
| | `e2e` | End-to-end: both programs on free ports plus browser tests, with a fake AI. A path runs one file |
| | `quality` | The full quality round with the real AI on its own fresh copy. `quality help` shows the options |
| | `answer-quality`, `search-quality`, `memory-quality`, `plan-quality`, `long-quality`, `mail-quality`, `meeting-quality`, `brief-quality` | One quality set with the real AI, against the running `start` copy |
| | `followup-quality` | "Is this message for Max?" on a fixed set of messages, real AI |
| Tools | `world` | Check the sample company for today (every planted fact is where the fact sheet says) |
| | `world-write` | Write the everyday messages of the sample company with the AI (`--plan` only shows the plan) |

## 5. Follow one question through the code

Someone in the Sales team writes in the *Big accounts* channel:
**"@Max when does Northwind want delivery?"**

| # | Where | What happens |
|---|---|---|
| 1 | `teams_sim/web/src/api.ts` → `teams_sim/server.py` (`POST /api/messages`, `new_message`) | The screen sends the post. The server saves it, pushes it live to everyone who may see it, and sends Graph change notes (`teams_sim/cloud/notify.py`) |
| 2 | `teams_sim/cloud/bot_connector.py` (`start_delivery` → `deliver` → `build_activity`) | The fake Bot Framework service builds the same activity JSON real Teams sends (sender, conversation id, mention) and POSTs it to Max at `http://127.0.0.1:3978/api/messages` |
| 3 | `max/app.py` (`build_app` → `on_message`) | The Teams SDK receives it. An @mention goes straight in; other messages first pass the follow-up check (`max/teams/followups.py`). Then `Answers.take` |
| 4 | `max/agent/service.py` (`Answers.take` → `_run`), `max/agent/intake.py` (`intake`) | The run is queued (one per thread, never dropped). Intake works out who asked, where, and **who will see the answer**. That audience limits every later step |
| 5 | `max/agent/runner.py` (`run_loop`) | The agent loop. The model is reached through `max/llm` (`LLM.chat`), so the usage meter, time limits and backup model always apply |
| 6 | `max/agent/tools.py` (`call` → `search_knowledge`) → `max/knowledge/search.py` (`search`) | The model asks to search. Privacy filter first (only places the audience can see), then keyword (SQLite FTS5) plus meaning search, merged, then an AI re-rank (`rerank`). Each result gets a short source id like `[S1]` |
| 7 | `max/agent/checks.py` (`review`, `renumber`) | Before posting: every `[S1]` must be a source shown in this run, every number must appear in a tool result, and claims get an AI fact-check. A problem gets one fix, else Max says it is not sure |
| 8 | `max/teams/answer.py` (`answer_activity`) | The answer becomes a Teams message with numbered citations `[1]`, the "AI generated" label and thumbs up/down |
| 9 | `max/app.py` (`ContextOut.post`) → `teams_sim/cloud/bot_connector.py` (`POST /v3/conversations/{id}/activities`) | The Teams SDK posts it back. The simulator saves it and pushes it to the screen. Hovering `[1]` shows the source; Open jumps to the exact message (`GET /api/links`) |

The answer here: the buyer wants delivery by a given date, citing the account manager's post in *Big accounts*.
The world also holds an older date that was sent to the customer earlier. The quality tests check that Max does
not mix them up.

Max's copy of the team's data is built separately: `max/knowledge/sync.py` works off Graph change notes and reads
new content through `max/graph/client.py`. A new post is searchable about a second later.

## 6. Reading order

1. [README.md](README.md): what Max does.
2. [docs/decisions.md](docs/decisions.md): the approved stack and the rules.
3. [docs/plans/15-agent-frame.md](docs/plans/15-agent-frame.md): which parts of the agent exist and which step added them.
4. `max/app.py`: how messages arrive and how answers leave.
5. `max/agent/service.py`, then `max/agent/runner.py`: one run, start to finish.
6. `max/agent/tools.py` and `max/knowledge/search.py`: how Max finds things, and the privacy rules.
7. `tests/e2e/test_answers_e2e.py`: the whole path, tested end to end.

## 7. Where is X?

| Looking for | Where |
|---|---|
| Max's system prompt and task instructions | `max/agent/prompts/max.md`, `max/agent/skills/*.md` |
| Memory (thread summaries, people facts, lessons, forgetting) | `max/memory/`, tables in `max/store/memory.py` |
| Approvals (Approve / Edit / Deny cards, who approves) | `Answers._ask_approval` and `who_approves` in `max/agent/service.py`, card JSON in `max/teams/cards.py`, state in `max/store/cards.py` |
| Reminders and scheduled jobs | `max/agent/jobs.py` (the job engine), `max/agent/sweeps.py` (daily chases, weekly digest) |
| Weekly digest | `max/plans/digest.py` (built by code, no AI) |
| Decisions log, tasks, plans | `max/plans/`, `max/agent/plan_tools.py` |
| Email | `max/mail/`, `max/agent/mail_tools.py` |
| Meetings: booking, briefs | `max/meetings/`, `max/agent/meeting_tools.py` |
| Meetings: live calls and the summary afterwards | `max/calls/` (`service.py`, `summary.py`, `summary_card.py`) |
| Voice | `voice/server.py` (speech), `max/llm/voice.py` (Max's side), hearing in `max/llm/client.py` |
| AI cost meter and dashboard | `ai_usage/meter.py`, `ai_usage/prices.py`, `ai_usage/dashboard.py` |
| Limits and budgets | `limits.toml` (defaults), `data/limits.toml` (your edits), loaded by `limits.py` |
| Settings from `.env` | `max/config.py` (`python run.py settings` shows them) |
| Setup page for the team lead | `max/setup/`, screen in `teams_sim/web/src/SetupTab.tsx` |
| Routes that exist only with the simulator | `max/sim_routes.py` |
| The sample company's facts | `world/facts.yaml` |
| Logs | `data/logs/` (`max.log`, `teams_sim.out`, `max.out`) |
| Website | `product_marketing/website/site/` |
| Feature videos | `product_marketing/feature-videos/` |

## 8. Tests

| Kind | Command | Cost | What it covers |
|---|---|---|---|
| Unit | `python run.py test` | Free, offline, no key | Every module with fake models. Uses 4 CPUs at low priority so the machine stays usable |
| End to end | `python run.py e2e` | Free, no key | Both programs on free ports, a scripted fake AI server (`tests/e2e/fake_ai.py`) and real browser tests in Edge |
| Quality, one set | `python run.py answer-quality` and the other `*-quality` commands | Real AI calls | Needs `start` running (except `followup-quality`). Scored by code first, then an AI judge where needed |
| Quality, full round | `python run.py quality` | Real AI calls | Its own simulator and Max on free ports, a fresh copy of the world, every set in turn. One report in `data/quality/` |

AI calls from tests count only against the weekly test budget (`[ai] test_budget_usd_per_week`), never against
the team's daily budget. A full round stops when it reaches `[quality] round_budget_usd`. Test files are written to
`data/test-tmp/`, never to the live `data/`.

## 9. Website and videos

`product_marketing/` holds what markets Max. The website is in `product_marketing/website/site/`: Astro with React
islands and Motion, deployed to Vercel at https://rmeet-ai.vercel.app (`npm install`, then `npm run dev` on
http://localhost:4321). The short feature clips are made in `product_marketing/feature-videos/`. Each clip is a web
page where every frame depends only on time, and `render.py` steps through it to produce the MP4, GIF and poster.
The clips are designed animations of what Max does, not screen recordings. See
`product_marketing/feature-videos/README.md`.
