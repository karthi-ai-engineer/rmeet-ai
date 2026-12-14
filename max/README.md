# max/: the bot

Max talks to Teams only through real Microsoft contracts (Bot Framework, Graph, calling), so the same code runs
against the simulated Teams (`TEAMS_MODE=sim`, default) and real Teams (`TEAMS_MODE=teams`).
Start everything with `python run.py start` (or only Max with `python -m max.app`).

| Path | What |
|---|---|
| `app.py` | The bot program (port 3978): receives Teams messages and card clicks, hands them to the agent |
| `config.py`, `log.py`, `clock.py` | Settings from `.env`, logging, the clock (the simulator can move it) |
| `agent/` | The agent: `service.py` (one run per message), `runner.py` (the only file that knows the agent framework), tools, cards, answer checks, jobs and timers, `prompts/` and `skills/` (plain text) |
| `llm/` | Model clients behind one interface. The only folder that knows which AI provider is used |
| `knowledge/` | Reading the team's messages and files, pieces, keyword + meaning search (privacy filter first) |
| `graph/` | Reading Microsoft Graph (simulated or real Microsoft 365) |
| `memory/` | Thread memory, facts about people, lessons, forgetting |
| `plans/` | Decisions log, tasks and plans (plain code, no AI) |
| `mail/`, `meetings/` | Email rules and checks; free-time finding and the meeting brief (plain code, no AI) |
| `calls/` | Max in a Teams call: hearing, "was Max called?", speaking, pause, notes, the summary after the call |
| `setup/` | The setup page for the team lead |
| `teams/` | What Max posts in chats and channels (cards and messages) |
| `store/` | Max's database (SQLite). Other parts use its functions, never raw SQL |
| `sim_routes.py` | Routes that exist only with the simulated Teams (test helpers); real Teams never gets them |

Folder rules (checked by `tests/unit/test_boundaries.py`): `max/` never imports `teams_sim/` or `world/`.
