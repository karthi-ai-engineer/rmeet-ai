# Step 8 plan: Max keeps the work moving

**Status: DONE (2 Dec 2026).** Branch: `step-8` (on `step-7`). Build plan: `12-build-plan.md`.
Karthi agreed the split and the parallel lanes (2 Dec) and gave the lead full control while he was away for 2 hours:
**every decision marked "decided while Karthi was away" is the lead's recommendation, to be reviewed by Karthi.**
Research (2 Dec, current sources): `docs/research/step-8-jobs-reminders-chases-digest.md`,
`step-8-decisions-tasks-plans.md`, `step-8-long-tasks-notepad-plan.md`.

## Goal
Max doesn't only answer: he keeps the team's work moving. He remembers what was decided, turns an agreed list into
a plan with owners and dates, reminds people kindly and privately, sums up the week, and keeps a visible checklist
for his own long tasks. Everything private stays private; Max never blames anyone.

## Parts and lanes
Built in parallel lanes (each in its own copy of the code, merged one at a time with the full tests after each).

| Lane | Part | What you can try at the end |
|---|---|---|
| A | **8a Clock + reminders**: job engine, simulated clock, timers, working hours; faster unit tests | "@Max remind me at 4pm to call Northwind" arrives at 4pm |
| B | **8b Decisions log** | "What did we decide about the X9 colours?" lists decisions with dates and sources |
| B | **8c Tasks + living plan card + Plans tab (List)** | "@Max make a plan from this" → approve → the card updates when the owner presses Done |
| C | **8f Long tasks: checklist + notepad** | A big request shows a checklist on the Working card and ticks it off |
| round 2 | **8d Chases** + **8e Weekly digest** (need 8a-8c) | Move the clock: a kind private reminder; Monday 9:00 the digest |

## Decisions (decided while Karthi was away, from the research)
**8b Decisions log**
1. Filled only when someone asks Max or tells Max a decision. When Max replies anyway and spots a decision, he adds
   a **"Log it?"** button (never a separate message). Code sets who decided and when from the real message; a decision
   has its place's privacy. A reversal marks the old one replaced (both kept) and corrects that thread's summary.
   Why: no product measures automatic capture as reliable; our own summaries miss reversals in ~3 of 10 runs.
2. Decisions from before Max: found by search, marked "not in the log". No review card at install.

**8c Tasks and plans**
3. Tasks are made only via **"@Max make a plan from this"** (a thread, chat or named file); action items and sheets are
   inputs; a sheet is read once, never synced. Max's database is the single list (no Planner).
4. The person who asked approves the batch and owns the plan (also in chats). Owners outside the plan's place get
   their tasks privately; the approval card warns about it.
5. **Lighter owner confirm:** tasks start as "not confirmed"; each owner gets one bundled private card (OK / Change
   date / Not mine); no answer in 1 working day counts as OK (a setting); no card for the approver or for tasks people
   offered themselves.
6. **Living plan card:** under 20 KB, at most 8 open items (a setting), updates grouped (Teams allows ~7 edits per
   second per conversation), one live copy (a re-post turns the old card into a pointer). Each owner sees Done / New
   date / Blocked only on their own items; each item click is claimed once.
7. **Plans tab in Step 8: List view only, read-only.** Board and Timeline later.

**8f Long tasks**
8. People see a **"checklist"** (the word "plan" is for the team's plans). One tool `update_checklist`; code enforces
   one step "doing", done steps never vanish, a step and size limit; notes need real source ids and never count as
   evidence. The model decides when to make one; code nudges after a few tool calls. The notepad is added to every
   model call, never cut by compaction, survives pause / Continue / restart.
9. No separate "approve the plan" card: every L3 action already gets its own approval with the exact text.
10. The Working card shows the steps (done folded, current, next 3, "Changed: why"), never the notes.
11. A quality test compares notepad **on vs off** with the real AI; if there is no gain, the checklist stays for the
    card and Continue and the notes are dropped.

**8a Clock + reminders**
12. **Own job engine** (`max/agent/jobs.py`, SQLite; no APScheduler: 4.x is still alpha, 3.x pickles functions and
    knows nothing about working hours or limits). Times in UTC, each job keeps its time zone; repeats computed in local
    time; a job is claimed once with a lease; a job failing a few times pauses and tells its owner.
13. **Missed jobs, one rule per kind:** a person's one-off reminder is always sent, marked late; a missed repeating
    reminder sends once (newest time only); the chase sweep and digest run late only on the same working day.
14. **Working hours and work days are settings** (`[time]`); Max's own messages stay inside them; a time a person
    picked ("at 3 AM") is kept; messages over a limit wait for the next working day, never dropped.
15. Reminder texts come from **code templates, no AI at send time** (exact, free, work when the daily cap is hit).
    One **"Later"** button (1 hour / tomorrow 9:00); full snooze and mute are R2.
16. **Simulated clock:** one clock shared by Max and the fake Microsoft cloud, with a "time travel" control in the
    simulator, so reminders, chases and the digest can be checked in the browser.
17. Teams sending backs off on rate limits; a person who blocked Max gets nothing more.
18. Fix a daylight-saving bug in the existing nightly timer (`seconds_until`, 1 hour wrong across a change).
19. Not in Step 8: a time zone per person (each job stores one, so it's easy later), repeating AI tasks ("every Friday
    summarise this channel"), the digest by private message.

**8d Chases** (round 2)
20. **One daily "chase sweep"** at the start of working hours instead of 3 jobs per task: the day before the due date,
    the morning after, and at 2 days late a private note to the plan owner. Each stage is sent once; several tasks for
    one person go in one message; then Max stops chasing (research: each extra reminder helps less and annoys more);
    the late task stays on the plan card and in the digest. Always private, kind, never names anyone publicly.

**8e Weekly digest** (round 2)
21. Monday 9:00 in the team channel (settings): a count line on top, then 📌 decided · ✅ done · ⚠️ late · 📅 coming
    up, at most 5 items per section ("+N more"), with source links; a quiet week gets one line. Built by code from the
    decisions log and tasks. Meetings join "coming up" in Step 9.

## Decided while building (2 Dec 2026, from the test results)
22. **Notepad off by default** (`[agent] notepad_max_tokens = 0`; 2000 turns it on). The on/off test with the real
    AI: long tasks right 70% with and without it; the checklist was used on 1 of 10 long tasks and its ticks matched
    the real work 25% of the time. A checklist that doesn't match the work misleads people (research: plausible plans
    make people trust wrong answers). The code and its 33 tests stay; turn it on when Step 9 brings truly long tasks.
23. Tasks from **this conversation** are cited as source "here" plus the message's exact words (code checks the words
    are there); a due day in the past is refused ("check the year").
24. Chases (round 2 builder's choices): no plan-owner note when the task owner is the plan owner; "Stop these" has two
    kinds (task reminders, late-task notes) and "Turn back on"; months-old late tasks are not chased on the first
    sweep (`stale_after_working_days`).

## How we check it
- **Free, every `run.py test`:** unit tests for every code rule (job times and time zones, missed jobs, item claims,
  privacy of tasks and decisions, checklist rules, chase limits), e2e browser flows with the scripted AI.
- **Real AI, run alone:** `run.py plan-quality` (tasks, owners, dates, decisions, reversals, privacy) and
  `run.py long-quality` (checklist on vs off).
- **Review** by separate reviewers per lane, then the browser check with screenshots.

## Results (2 Dec 2026)
| Check | Result |
|---|---|
| Unit tests | all pass (~800, incl. 34 jobs, 24 plans, 33 checklist, 29 chases) |
| End to end (browser, scripted AI) | see the line below |
| **Plan quality, real AI** (`run.py plan-quality`) | **86%** (pass mark 80%; was 57% before 3 real fixes). Decisions, reversals, privacy: all right |
| Long tasks, real AI (`run.py long-quality both`) | 70% right with and without the notepad: no gain, so it is off by default |
| Browser check | reminder set → time travel +1 h → it arrives with **Later**; "we decided …" logged and listed; "make a plan from this chat" → approve → the living plan card |
| Unit suite time | about half of before (one world build per day, the fake Graph reads threads with SQL) |

**Real bugs found by the tests and fixed:** an approval in a test run was wrapped up as a plain answer (the batch was
lost); "make a plan from this chat" had no source id for the chat itself; due days with the wrong year; a true
"Reminder set" was "fixed" into "I couldn't confirm" when a long thread summary pushed the confirmation out of the
fact-check's view; plan cards ignored the shared clock.

## Review
Each lane had its own reviewer: lane A 7 fixes (e.g. "every Monday" firing on a Wednesday, cancel too wide), lane B 9
(e.g. a reversal could link decisions across places, a fake "offered"), lane C 6 (e.g. answer tests cut off at
90 s), round 2 8 (e.g. a send error lost a chase, the owner note could skip the owner, months-old tasks chased at once).

## Known gaps
- Plan quality misses: an owner's own "I'll take it" is not always marked as offered; few tasks taken from the Launch
  tasks sheet; one guessed date (1 of 3 runs' worth of scenarios).
- The digest's "done this week" uses the task's last change (no `done_at` column yet).
- Plans made in group chats get no weekly digest (one digest per team, in its newest plan's channel).
- In the simulator only: a time jump of more than 60 days can purge fresh cards.
- Members who join after a plan card was posted get no buttons until `show_plan` re-posts it.
- Not built (later): Undo / Edit on a logged decision, Edit on the batch approval card, decision offers while
  summarising, a time zone per person, repeating AI tasks, the digest by private message, the reviewer-before-posting.
- On a real tenant: check the 1:1 chat opening (`29:` id) and proactive limits (Teams' rate limits are handled with
  back-off).
