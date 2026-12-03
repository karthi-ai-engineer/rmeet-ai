# Max: the agent frame (what exists, what comes)

**Why this page (Karthi, 30 Nov 2026):** "are we building the building without the metal frame?" Answer: the frame
was designed first (`04-agent-design.md`, agreed 26 Nov) and is built as a **walking skeleton**: a thin version that
runs end to end through every layer (Teams → Max → tools → AI → answer), then each step adds a floor on it.
Published guidance says the same: start with one agent + tools and grow it in tested steps (Anthropic, *Building
effective agents*; OpenAI, *A practical guide to building agents*). "Tuning Max" = prompts, skill files, tools and
settings, measured by the answer test; privacy, approvals, Stop and memory are code (a prompt can't guarantee them).

## The frame (each part plain Python; only `runner.py` knows Pydantic AI)
| Frame part | File | Status |
|---|---|---|
| Model layer: any provider, metered, time limits, backup model, tool calling (`chat()`) | `max/llm/` | ✅ Steps 0-1, 5 |
| The loop: THINK ⇄ GATES ⇄ ACT, budgets, loop guard | `max/agent/runner.py`, `service.py` | ✅ Step 5 |
| Pause and continue a run (saved conversation + sources; survives restarts) | `runner.py`, `service.py`, `store/runs.py` | ✅ Step 6 |
| Intake: who asked, where, who will see the answer (audience), the conversation | `max/agent/intake.py` | ✅ Step 5 |
| Tool registry with levels L1-L4 checked by code; reading tools | `max/agent/tools.py` | ✅ Step 5 (action tools: Steps 6b, 8, 9) |
| Answer checks: sources, numbers, fact-check (a fix may never add an action the answer did not take; refusals are evidence) | `max/agent/checks.py` | ✅ Step 5 (Step 9) |
| Runs + audit trail; one run per thread; restart handling | `max/store/runs.py` | ✅ Step 5 |
| Cards with buttons: per-person views, first click wins, expiry (Stop, Continue) | `max/teams/cards.py`, `store/cards.py` | ✅ Step 6a |
| Approvals (L3 actions wait for the right person; checked again at Approve) | `service.py`, `tools.py` (`post_message`) | ✅ Step 6b |
| Follow-ups without @Max | `max/teams/followups.py` | ✅ Step 6b |
| Working memory inside a run (old tool results become stubs, older steps summarised, Continue at the limit) | `max/agent/compact.py` (hooked into `runner.py`) | ✅ Step 7a |
| Memory: thread summaries, people facts, "what do you know about me?", lessons from 👎, forgetting | `max/memory/`, `store/memory.py` | ✅ Step 7 (notepad: Step 8) |
| Max starts work himself: the job engine (timers, reminders, the daily chase sweep, the weekly digest), the shared clock | `max/agent/jobs.py`, `sweeps.py`, `max/clock.py`, `max/plans/` | ✅ Step 8 |
| Long tasks: the checklist + notes (the notepad) in the same loop: `update_checklist` (checked by code), `Loop.notes()` adds it to every model call outside the history, free reminders, early Continue + the `long` budget, the checklist on the Working / Continue cards, `run.py long-quality` | `tools.py`, `runner.py`, `service.py`, `store/runs.py` (`checklist` column) | ✅ Step 8, **off by default** (no gain in the on/off test) |
| Workflow mode (`04-agent-design.md` §12): fixed steps in code, texts from templates (reminders, chases, digest, meeting brief) | `max/plans/chases.py`, `digest.py`, `max/meetings/briefs.py` | ✅ Steps 8, 9 |
| Decisions log, tasks, living plan card, Plans tab | `max/plans/`, `plan_tools.py`, `plan_cards.py`, `store/plans.py` | ✅ Step 8 |
| Email in the asker's name: the card is the email (frozen copy), only the asker approves, inside the company only, sent once; reading your own mail only in your 1:1 chat, as untrusted data | `max/agent/mail_tools.py`, `mail_cards.py`, `max/mail/`, `max/teams/mail_cards.py`, `store/mail.py` | ✅ Step 9c |
| Meetings: slots found by code (3 times), book / move (same meeting) / cancel, checked again at the click, done-once keys | `max/agent/meeting_tools.py`, `meeting_cards.py`, `max/meetings/{slots,times,booking}.py`, `max/teams/meeting_cards.py` | ✅ Step 9d |
| Calendar reading + the meeting brief (one card in the meeting chat, countdown, content by code) + meetings in the digest | `max/meetings/{calendar,briefs,brief_rules}.py`, `max/teams/brief_cards.py`, `store/meetings.py` | ✅ Step 9e |

## The floors (features on the frame)
Step 4 knowledge · Step 5 answers with sources · Step 6 cards, Stop, Continue, approvals, follow-ups · Step 7 memory ·
Step 8 plans and reminders · Step 9 email and meetings · Step 10 setup page · Step 11 R1 hardening.
