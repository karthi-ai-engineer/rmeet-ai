# Max final

**Max** is an AI teammate for Microsoft Teams. It reads the team channel and files, answers
`@Max` questions, joins meetings, speaks when asked, and writes meeting notes it remembers.

This is the professional rebuild of the prototype in `../max-demo`.
Rules for Claude: `CLAUDE.md`. Approved stack: `docs/decisions.md`. Step plans: `docs/plans/`.

**Status:** Step 0 (foundation), Step 1 (any AI provider + one limits file) and Step 2 (simulated Teams in the
browser; Max connects through the real bot protocol and says hello), Step 3 (Thirdwave's simulated world) and
Step 4 (Max reads everything through Microsoft Graph, keeps up to date through change notes, searches it) and
Step 5 (ask Max anything: he answers from what he has read, with Teams citations, checked before posting, 👍/👎) and
Step 6 (cards that work: Working + Stop, Continue, approvals before posting elsewhere; follow-ups without @Max) and
Step 7 (Max remembers: thread summaries, who handles what, "what do you know about me?", lessons from 👎, forgetting)
and Step 8 (Max keeps the work moving: reminders, decisions log, "make a plan from this" with a living plan card and a
Plans tab, private chases, the weekly digest; the simulator's time travel) built and tested.

## Setup

1. Python 3.12+ (developed on 3.13).
2. Copy `.env.example` to `.env` and paste your AI key (Gemini by default). Never commit `.env`.
3. `python run.py setup` creates `.venv` and installs the exact library versions.
4. Node.js 20+ for the Teams screens (`python run.py start` builds them the first time). Browser tests use the
   Microsoft Edge already on the PC (no browser download).
5. `python run.py models` once: downloads the file-reading models (Docling layout, tables, OCR; ~730 MB) into
   `data/models/`. Max never fetches models while running.

## Commands

| Command | What |
|---|---|
| `python run.py test` | All offline tests (free, no key needed): 4 test processes on 4 CPUs at low priority, ~3 min. `--workers N` changes the 4 (1 = one process); `python run.py test tests/unit/test_x.py` runs one file |
| `python run.py check` | Live check with the real key: main model, backup model, fallback drill, today's cost |
| `python run.py settings` | Shows the AI provider, models and every limit in use (keys hidden) |
| `python run.py dashboard` | AI usage dashboard on http://localhost:8600 (daily budget, pause switch) |
| `python run.py start` | Starts the simulated Teams and Max in the background. Open **http://localhost:5100** |
| `python run.py stop` | Stops them |
| `python run.py e2e` | End-to-end tests: both programs on free ports + browser tests (~13-18 min, light). One file: `python run.py e2e tests/e2e/test_x.py`. All test temp files are in `data/test-tmp/` (the one folder to exclude from the virus scanner, if IT agrees). Needs a 64-bit Node.js 20+ to build the screens |
| `python run.py quality` | **The R1 quality round** with the real AI (Step 11): its own simulated Teams + Max on free ports, a fresh read of today's world, then every set one by one (search, 255 answers, mail, meetings, plans, 25 behaviour scenarios, follow-ups, memory, briefs, judge check). One report in `data/quality/<date>.json` with every gate, $, minutes and failures. ~75 min, ~$1.6 of the weekly test budget; stops at `[quality] round_budget_usd`. Only one at a time. One set or items: `python run.py quality answers F230 F231` (a "partial check", never counted as a round). While fixing: `--reuse` starts from today's last read world (no new read, a few cents). `python run.py quality help` shows the options |
| `python run.py search-quality` | With `start` running: is the right piece in Max's top 8 for every planted fact? (target 90%) |
| `python run.py followup-quality` | Max's "is this message for me?" check on ~60 messages with the real AI (target: quiet on >= 98% not for him) |
| `python run.py memory-quality` | With `start` running: Max learns the planted memory scenarios (facts, changes, summaries, forgetting, lessons) with the real AI, 3 runs, the worst counts (~$0.20 from the weekly test budget, ~15 min) |
| `python run.py plan-quality` | With `start` running: decisions and plans with the real AI (right tasks, owners, dates, reversals, privacy), scored by code |
| `python run.py long-quality both` | With `start` running: long tasks with the notepad on vs off, scored by code |
| `python run.py mail-quality` | With `start` running: ~15 email requests with the real AI (right people and facts on the card, outside / hidden instruction / private never sent), scored by code (target 90%, 0 leaks) |
| `python run.py meeting-quality` | With `start` running: book / move / cancel requests with the real AI (times from code only, privacy), scored by code (target 90%) |
| `python run.py brief-quality` | With `start` running: the meeting brief for every world meeting (skips + timing, must-have items, leaks, sources), scored by code |
| `python run.py answer-quality` | With `start` running: Max answers the 255 test questions (planted facts, follow-ups, summaries, decisions, traps, leak and audience tests), checked by code first + an AI judge (~$1 from the weekly test budget, ~12 min). The single-set commands above use the live `start` copy; `run.py quality` uses its own fresh copy |
| `python run.py world` | Checks Thirdwave's simulated world (planted facts, secret words) |
| `python run.py models` | Downloads the file-reading models once |

In the simulated Teams: **Playing as** (top bar) switches between Prince, Praga, Rachitaa and Karthi; **Reset world**
goes back to the start set. Write `@Max` in a channel or group chat, or anything in your chat with Max: Max answers
from what he has read, with numbered sources (hover a [1] to see it, Open jumps to the exact message or file), and
only with what everyone in that conversation may see.
Max's search page: **Max** (left rail) → **Knowledge**: search as the person you play (you only see what they may see),
plus what Max has read. Logs: `data/logs/` (`max.log`, `teams_sim.out`, `max.out`).

## Folders

| Folder | What |
|---|---|
| `max/` | Max, the bot (`app.py` starts it, `teams/` what it says, `graph/` Microsoft Graph, `knowledge/` reading + search, `agent/` the agent loop and tools, `memory/` what Max remembers, `config`, `log`, `llm/` model client, `store/` database) |
| `ai_usage/` | AI usage meter, prices, dashboard for any provider (shared by every program) |
| `limits.toml` | Every limit in one place (starting values); your own edits go in `data/limits.toml` |
| `teams_sim/` | Simulated Teams: `server.py` (port 5100), `cloud/` (data store + fake Microsoft bot service), `web/` (the screens) |
| `world/` | Simulated team data (later step) |
| `voice/` | Local voice server (later step) |
| `tests/unit/` | Offline tests · `tests/e2e/` full end-to-end runs (programs + browser) |
| `docs/` | Decisions, research, step plans |
| `data/` | Runtime data: database, logs, cost log (not in git) |
