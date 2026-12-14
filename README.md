<p align="center"><a href="https://rmeet-ai.vercel.app"><picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/readme/banner-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/readme/banner-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.png">
  <img src="docs/readme/banner-light.png" width="100%" alt="Max's staff badge: Hello, I'm Max, AI teammate, Microsoft Teams. Next to it: Ask once. Max does the follow-up. Six track chips: Meetings, Answers, Memory, Follow-through, Email and calendar, You stay in control.">
</picture></a></p>

<p align="center">Ask in a channel, a chat or a call. Max answers from your team's posts, files and meetings, with a source you can click.<br>It keeps promises moving and asks before anything leaves the chat.</p>

<p align="center"><a href="https://rmeet-ai.vercel.app">Website</a> · <a href="https://rmeet-ai.vercel.app/watch">Watch Max</a> · <a href="START-HERE.md">Start here</a> · <a href="#how-it-is-built">How it is built</a></p>

<p align="center">
<a href="docs/decisions.md"><img src="https://img.shields.io/badge/Microsoft%20Teams-simulated%20%C2%B7%20real%20tenant%20next-F7630C" alt="Microsoft Teams: simulated, real tenant next"></a>
<a href="docs/decisions.md"><img src="https://img.shields.io/badge/AI%20model-swappable-1FA463" alt="AI model: swappable"></a>
<a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.12%2B-2F5BEA" alt="Python 3.12+"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-14161B" alt="License: MIT"></a>
</p>

> [!NOTE]
> Max runs today in a **simulated Teams** that speaks the real Microsoft contracts (Bot Framework, Microsoft Graph). Connecting a real Microsoft 365 tenant is the next step.

## Watch Max work

Six short designed clips, each true to the product's real texts. Click one to play it with sound.

<table>
<tr>
<td width="50%" valign="top"><a href="https://rmeet-ai.vercel.app/watch#C1"><img src="product_marketing/website/site/public/videos/C1/C1-thumb.jpg" width="100%" alt="Clip C1: Max's answer in a channel, with the source card open: a thread in Sales, Big accounts, started by Omar Haddad, quoting the delivery date."></a><br><b>Answers with sources</b><br><sub>The answer first, then the post it came from. One click to check.</sub></td>
<td width="50%" valign="top"><a href="https://rmeet-ai.vercel.app/watch#M1"><img src="product_marketing/website/site/public/videos/M1/M1-thumb.jpg" width="100%" alt="Clip M1: during a call, Max's answer about the new prices, with its source card from Product Planning, Pricing."></a><br><b>In meetings</b><br><sub>Say “Max” in a call. The answer and its source land in the chat.</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="https://rmeet-ai.vercel.app/watch#C8"><img src="product_marketing/website/site/public/videos/C8/C8-thumb.jpg" width="100%" alt="Clip C8: the card What I know about you (work only), five facts, each with where it came from and Correct and Delete buttons."></a><br><b>Memory you control</b><br><sub>Work facts only, each with where it came from. Delete any of them.</sub></td>
<td width="50%" valign="top"><a href="https://rmeet-ai.vercel.app/watch#W3"><img src="product_marketing/website/site/public/videos/W3/W3-thumb.jpg" width="100%" alt="Clip W3: a private reminder to the task owner, marked done: Finish the launch post, done, thanks."></a><br><b>Keeps work moving</b><br><sub>A kind nudge to the task owner. Done in one click.</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="https://rmeet-ai.vercel.app/watch#E2"><img src="product_marketing/website/site/public/videos/E2/E2-thumb.jpg" width="100%" alt="Clip E2: a booking card with three meeting times to pick from, plus Other time and Deny."></a><br><b>Email and calendar</b><br><sub>Max offers times. The invite goes out after the asker picks one.</sub></td>
<td width="50%" valign="top"><a href="https://rmeet-ai.vercel.app/watch#C11"><img src="product_marketing/website/site/public/videos/C11/C11-thumb.jpg" width="100%" alt="Clip C11: an approval card, Post this in Sales, General?, with the exact text and the buttons Approve and post, Edit, Deny."></a><br><b>You stay in control</b><br><sub>Before Max posts anywhere, you see where and exactly what.</sub></td>
</tr>
</table>

<p align="center"><sub>All 31 clips, about 11 minutes, on the <a href="https://rmeet-ai.vercel.app/watch">Watch page</a>.</sub></p>

## What Max does

| You | Max |
|:---|:---|
| Ask `@Max` in a channel or a group chat | Answers from what the team posted, shared and decided, with numbered sources. Open jumps to the exact message or file. |
| Say "Max" in a Teams call | Hears the question, answers in the meeting chat and out loud. After the call it posts one summary: decided, next steps, still open. |
| Ask "what do you know about me?" | Shows the work facts it keeps about you, each with its source. Correct or delete any of them. |
| Say "make a plan from this" | Turns a thread into tasks with owners and dates, keeps a living plan card, sends friendly private reminders and a weekly digest. |
| Ask it to email someone or book a meeting | Drafts the email or finds free times. It goes out from your account only after you approve. Before a meeting, it posts a short brief in the meeting chat. |
| Ask it to post somewhere else | Shows the place and the exact text first. It posts only after your yes. |

## Safe by design

| Promise | How it works |
|:---|:---|
| **Who sees what** | Max answers only with what everyone in that conversation may see. The code sets this audience; no prompt and no model output can widen it. |
| **Asks before it acts** | Posting in another place, sending an email, booking a meeting: each one waits on a card until the right person approves. Nothing leaves the chat without that OK. |
| **Answers you can check** | Every answer has its sources. Answers are checked before they are posted. |
| **Memory you control** | Work facts only, each with where it came from. Correct or delete one, turn learning off, or delete everything about you. |
| **Forgets on purpose** | Call text is deleted after 30 days. Call audio is never kept. When someone leaves every team and chat, their personal memory is deleted after 30 days. |
| **AI cost in plain sight** | Every AI call goes through one usage meter, with a dashboard, a daily budget and a pause switch. |
| **Limits are settings** | Every price, budget and limit lives in [`limits.toml`](limits.toml). Your own values go in `data/limits.toml` and apply without a restart. |
| **Swappable AI model** | Gemini today. Only `max/llm/` knows the provider, so an open model on your own servers is a settings change. |

## How it is built

<p align="center"><picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/readme/architecture-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/readme/architecture-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/architecture-dark.png">
  <img src="docs/readme/architecture-light.png" width="100%" alt="How Max is built. Left: Microsoft Teams (channels and chats, files, meetings and calls, mail and calendar), simulated now in teams_sim, real tenant next. Middle: the real Microsoft contracts, Bot Framework, Microsoft Graph and call audio, connect Teams to max, the bot. Inside max: agent (the agent loop), knowledge, memory, plans, mail and meetings, calls, teams (answers, cards, approvals) and store (one SQLite database). Right: the AI model behind max/llm (swappable), the ai_usage meter that counts every AI call, and the local voice server.">
</picture></p>

- **One bot, real contracts.** Max talks to Teams only through the Bot Framework and Microsoft Graph. It cannot tell the simulator from real Teams, so moving to a real tenant is mostly a settings change (`TEAMS_MODE=teams`).
- **Plain Python around one swappable part.** Pydantic AI is used in one file, `max/agent/runner.py`. Tools, prompts, approvals and history are plain Python.
- **Stack:** Python, FastAPI, Microsoft's Teams SDK for Python, SQLite (keyword and meaning search), React with Fluent UI for the simulated Teams, Kokoro for the local voice.

Every choice and the reason for it: [docs/decisions.md](docs/decisions.md). Editable picture: [docs/readme/architecture.excalidraw](docs/readme/architecture.excalidraw).

## Try it locally

You need Python 3.12 or newer, Node.js 20 or newer, and an AI key (Gemini by default, or any OpenAI-compatible server).

```bash
git clone https://github.com/karthi-ai-engineer/rmeet-ai.git && cd rmeet-ai
cp .env.example .env       # put your AI key in LLM_API_KEY
python run.py setup        # makes .venv and installs the exact versions
python run.py models       # once: file-reading and voice models (about 1 GB)
python run.py start        # open http://localhost:5100
```

In the simulated Teams, pick who you are with **Playing as** (top bar) and write `@Max` in a channel. `python run.py stop` stops everything. `python run.py test` runs the offline tests (free, no key needed).

More commands, the folder map and how one question moves through the code: **[START-HERE.md](START-HERE.md)**.

## Repo map

| Folder | What |
|:---|:---|
| [`max/`](max) | Max, the bot. Talks only through the Microsoft contracts |
| [`teams_sim/`](teams_sim) | The simulated Teams: screens, a fake Microsoft cloud, call audio |
| [`world/`](world) | The sample company the simulator starts with: people, history, files |
| [`ai_usage/`](ai_usage) | AI usage meter, prices and dashboard. Every AI call goes through it |
| [`voice/`](voice) | Local text-to-speech server for Max's voice in calls |
| [`tests/`](tests) | Offline unit tests, end-to-end browser tests, quality checks with a real AI |
| [`docs/`](docs) | Decisions, design plans, step plans, research |
| [`product_marketing/`](product_marketing) | The website and the feature videos |
| [`limits.toml`](limits.toml) · [`run.py`](run.py) | Every limit in one file · one command for setup, start, tests |

## Status

Max is built in small steps. Each step is planned, reviewed and tested end to end before the next one starts.

- [x] Any AI provider, one limits file, the usage meter
- [x] Simulated Teams with the real contracts, and a sample company with about 45 days of history and 40 files
- [x] Reads everything through Microsoft Graph, keyword and meaning search
- [x] Answers with sources, checked before posting; cards, approvals, follow-ups without `@Max`
- [x] Memory you control; plans, reminders and the weekly digest
- [x] Email and calendar with approval; meeting briefs; a setup page for the team lead
- [x] A release quality round with a real AI: 255 test questions plus behaviour scenarios, scored by code
- [ ] In meetings: hears, answers in the chat and out loud, pauses on request, posts the summary after the call (built; final test round next)
- [ ] Connect a real Microsoft 365 tenant: a test organisation first, then one team at a company
- [ ] Live call audio on the real Teams side
- [ ] The rare cases only real Teams shows (restarts mid-task, people leaving, very large files)

## License

[MIT](LICENSE) © 2026 karthi-ai-engineer
