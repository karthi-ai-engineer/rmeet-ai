# Step 8 research: jobs, reminders, chases, weekly digest (parts 8a, 8d, 8e)

Date: 2 Dec 2026. Scope: **8a** job engine + simulated clock + timers/reminders + working hours, **8d** private chases
with "Stop these", **8e** weekly digest. Compared against the agreed design (`04-agent-design.md` §7, §12;
`05-tools.md` Part 4; `08-personality.md` Part 4; `09-cards.md` Part 4; `03-requirements.md` P-4/P-5/P-6, R-9, R-10;
`limits.toml` `[messages]`, `[jobs]`). Earlier timer research: `docs/research/tools.md` §3 (still holds).

## 1. Answer first

| Question | Answer |
|---|---|
| Is the agreed design right? | **Mostly yes.** Own SQLite jobs table + one loop, read-back with time zone, private kind chases with buttons, "why you got this", limits as settings, Monday digest: all match what good products do. |
| Biggest changes | (1) **Chases are not jobs**: one daily "chase sweep" works them out from the tasks. (2) **Missed jobs: one rule per kind** (use §7 of `04`, drop the "2 hours" rule of `05`). (3) **A clock object** (`now()` + `sleep()`) and a `tick(now)` function, so tests and the browser can jump in time. (4) **No AI when a reminder, chase or digest is sent**: text and lists come from code. |
| Bug found in existing code | `seconds_until()` (`max/knowledge/sync.py`) is **1 hour wrong across a daylight-saving change** (tested: 75,600 s instead of 72,000 s for Europe/Berlin, 28→29 Mar). Harmless for Tokyo, but the team time zone is a setting. The job engine must compare times in UTC. |
| APScheduler? | **No.** 4.x is still alpha (4.0.0a6, Apr 2025, nothing since); 3.11 is stable but pickles jobs and knows nothing about working hours, message limits or "done once" keys. We would still write all of that ourselves. |

## 2. How others do reminders and chases

| Product | Natural time + read-back | Repeats | Snooze / stop | Chase timing | Tone / notes |
|---|---|---|---|---|---|
| **Slack `/remind`** | "/remind me … tomorrow"; a day without a time = **9:00 in your time zone**; Slackbot also takes plain requests | "every weekday", "every two weeks"; **no hourly repeats** | 20 min / 1 h / tomorrow 9:00; recurring ones can't be marked done, only deleted; channel reminders can't be snoozed | n/a | Says who set it when you remind someone else |
| **Teams "Remind me"** (new, rolling out Oct-Nov 2026) | On a message: later today (~+2 h), tomorrow (9:00), next week | — | Complete / update / delete; own Reminders view | n/a | Private, toast + badge, **follows the user's Teams notification settings** |
| **Planner** | — | — | Settings per plan | **Email only**: "late, due today, or due in the next 7 days"; Teams feed only shows assignments | Many users say they miss these emails |
| **Asana** | — | Rules for overdue tasks | — | **One note the morning a task is due** (no exact-time alerts); daily summary; users complained about midnight sends, moved to 7-8 am local | Overdue reminders were a long-standing request |
| **Linear** | "4pm", "next Tuesday" reminders to the Inbox | — | Snooze hides; new activity cancels a snooze | "Due date near" and "past due" notes (user setting) | Red icon when due today/overdue |
| **ClickUp** | Reminders with dates | Recurring reminders; only the **next** one shows | Snooze on mobile | "Due date overdue" setting | Users ask for alarm-style repeats (not built) |
| **Motion** | — | — | — | Warns **days ahead** when a task is "at risk"; suggests fixes (new deadline) | Shows why + a fix, not just "late" |
| **YouTrack** (for comparison) | — | — | — | Daily check at 10:00: overdue → assignee; no assignee → project owner | Same shape as our P-4 |

**What this tells us**
- **Default time 9:00** when only a day is given (Slack, Teams). Ours: start of working hours. ✅ matches.
- **Repeat back the exact time** is not universal, but our read-back ("Reminder set: Mon 1 Dec, 09:00 JST") is
  better than most: keep it.
- **Chasers send few messages, in the morning**: Asana once on the due morning, YouTrack once a day at 10:00. Our P-4
  (day before, morning after, plan owner at 2 days late) is in the same range. Then **stop**: the late item stays on
  the plan card and in the digest. Research on reminders shows **less effect with each extra reminder and more
  annoyance** (PNAS 2024: diminishing returns + spill-over; a second donation reminder raised unsubscribes by 76%).
  So: **no daily chasing after the third note** (keep "extend later" closed unless people ask).
- **Snooze**: everyone has it on reminders (Slack, Teams, Linear, ClickUp). Our chase card already has **New date**,
  which is a better snooze for tasks. For plain reminders see question Q3.
- Teams' own "Remind me" covers "remind me about this message tomorrow". Max's value is elsewhere: plain-language
  times, repeats, reminding someone else, reminders tied to tasks. **Don't build a reminders view**; `list_jobs` in
  chat is enough.

## 3. Teams proactive messages (what the platform allows)

| Topic | Fact | What it means for Max |
|---|---|---|
| Rate limits per bot per conversation | Send: 7/1 s, 8/2 s, 60/30 s, 1,800/hour. Create conversation: same. All bots per conversation: 14/1 s | 4 users: no problem. A 9:00 burst (chases + digest) for a big team: send one by one, retry |
| Per app per tenant | 50 requests per second | Same |
| On 429 | Exponential back-off **with random jitter**; also retry 412, 502, 504; Microsoft says limits may change | One retry helper in the out layer (not in each feature) |
| 1:1 chat | Needs Max **installed for that person** (else 403). Create once, **store the conversation id** | Already done: `_personal_out()` + `open_personal()` remember it |
| Blocked / uninstalled | 403 with `MessageWritesBlocked` | Treat as "stop everything" for that person; show on Health; never retry in a loop |
| Good notifications (Microsoft) | Say what happened, why, who triggered it, what you can do, **how to opt out**; scheduled messages in the person's time zone | Our "why" line + buttons + "Stop these" cover all five ✅ |
| Quiet time / Do not disturb | Quiet time is a **mobile** user setting (silences alerts, messages still arrive); DND silences most alerts except urgent/priority contacts | Teams already respects the person's own quiet time. **R-9 working hours is Max's own manners on top**: keep it |

## 4. Job engine: our own loop vs APScheduler 4

| Need | Own loop (agreed) | APScheduler |
|---|---|---|
| Same database, same backups | ✅ one `jobs` table in Max's SQLite | Own tables via SQLAlchemy (new library) |
| Stable | ✅ ~200 lines we understand | 4.x alpha since 2022; 3.x stable but pickles functions |
| Working hours, message limits, bundling, "why" line, privacy audience | ✅ in the same place | Not there: we write it anyway |
| Missed runs | Our rule per kind (§6) | `misfire_grace_time` + `coalesce` (one number for all kinds) |
| Tests with a fake clock | ✅ `tick(now)` | Harder (its own internal timers) |

**Decision holds: own loop.** How to make it safe:

1. **Store times in UTC, compute repeats in local time.** `python-dateutil` `rrule` (already installed as 4.0.0
   through other libraries: **pin it** in `requirements.txt`). Next time = next rrule time in the job's time zone →
   convert to UTC. Never add `timedelta(days=1)` to a local time and subtract (that is the `seconds_until` bug).
   Times that don't exist (spring forward) are moved forward; doubled times (autumn) use the first one.
   Avoid `croniter` (abandoned early 2025, now under Pallets community; we don't need cron syntax).
2. **Claim before running** (one statement, so two copies of Max can never take the same job):
   `UPDATE jobs SET status='running', lease_until=? WHERE id=? AND status='pending' RETURNING …`
   (SQLite 3.50 here supports `RETURNING`).
3. **One "done once" key per occurrence**: `job:<id>:<due time>`. Written to a small `job_runs` table right after the
   message is sent. On start: a `running` job whose lease ran out → if its key is in `job_runs`, mark done; else run
   it again. Teams has no idempotency key, so a crash in the split second between "sent" and "written" can give **one
   duplicate**; that is better than a lost reminder. (Same pattern as small SQLite queues: claim with a lock, lease,
   dedupe key.)
4. **Repeating job**: after a run, the next time is computed **from the scheduled time, skipping any times already in
   the past** (no burst of 5 old reminders after downtime).
5. **Poll every 30 s, reading the wall clock each time** (agreed), plus wake at once when a new job is added (an
   `asyncio.Event`), so "in 1 minute" works. A loop that sleeps for many hours (like the nightly loops today) is
   fragile when the laptop sleeps or the clock changes; a short poll is not.
6. **Fails 3 times → paused, owner told** (agreed). Daily AI cap reached → AI jobs wait; plain reminders still go
   (they use no AI).

### Simulated clock (needed for tests and for the browser check)
- One small `Clock` with `now()` (UTC, aware) and `sleep(s)`; Max's job engine and policy get it passed in (the
  agent service already takes a `clock=` for timing).
- The engine's core is **`tick(now)`**: find due jobs, apply rules, send. The loop is just
  `while True: await tick(clock.now()); await clock.sleep(…)`. Tests call `tick()` at chosen times: 8:59, 9:00,
  18:01 (R-9), a restart in the middle, a DST zone (Europe/Berlin), a weekend. No extra test library needed
  (`time-machine` / `looptime` exist but aren't required).
- **Browser:** a simulator-only "time travel" control ("jump to Mon 9:00"). The offset must be shared by Max **and**
  the fake Microsoft cloud, or new messages show the real time while Max acts on the jumped time. Today the
  simulator has three separate `_now()` functions (`teams_sim/cloud/store.py`, `notify.py`, `world.py`). See Q5.

## 5. Working hours and time zones (R-9)

| Rule | Recommendation |
|---|---|
| Time a person chose ("at 3 AM") | Fires at that time (agreed). Read back with the time zone |
| Max's own messages (chases, digest, notices) outside working hours | **Moved to the next working-hours start**, not dropped; counted in that day's limits |
| Working **days** | Not in settings yet. Add `work_days = Mon-Fri`. "Day before due" for a Monday task = Friday. Public holidays: R2 |
| Time zone | R1: team time zone (Asia/Tokyo). **Store a `tz` column per job anyway**; Teams sends the person's `localTimezone` with each message and Graph has each person's working hours (`mailboxSettings.workingHours`) for later |
| Words the AI fills | The AI gives **structured fields** (date, time, `in_minutes`, repeat: freq/days/time/until), code does all date maths and checks (future, valid, ≥ 15 min repeat). Same spirit as R-12 "numbers from code". Unclear ("at 3") → during the work day assume 15:00 and say it in the read-back; past time → one clarifying question |

## 6. Missed jobs: the two rules in our docs, and a recommendation

| Doc | Rule |
|---|---|
| `04-agent-design.md` §7 | Own reminder: **sent late** with "(late: I was offline at 03:00)". Digest + chasing: late **only the same working day**, else skipped. Brief: skipped if the meeting started |
| `05-tools.md` Part 4 | **Any** job: run at next start if **< ~2 h late**; otherwise skipped with a "missed" note to the owner |

**Recommendation: keep `04` §7 (one rule per kind), add two lines, drop the 2-hour rule.**

| Kind | Missed while Max was off |
|---|---|
| A person's reminder (once) | **Always sent**, marked "⏰ Late: you asked for 03:00, I was offline". A "missed" note must carry the same text anyway, so skipping helps nobody; the 3 AM reminder found at 9 AM is exactly the case people care about |
| A person's repeating reminder | **One** late message for the newest missed time only; then normal times (like APScheduler's "coalesce latest") |
| A task Max runs for a person ("every Friday summarise …") | Same working day → run late; otherwise skip + one line to the owner |
| Chase sweep, weekly digest | Same working day only; otherwise skip (the next sweep / next week covers it) |
| Meeting brief (not this lane) | Skip if the meeting has started |
"Late" label only when more than a few minutes late (setting `late_note_after_min = 5`; the poll itself is ≤ 30 s).

## 7. Chases (8d): make them a daily sweep, not jobs

**Problem with "3 jobs per task":** every due-date change, Done, Blocked or new owner must find and fix those jobs.
**Simpler:** one system job, **the chase sweep**, at the start of working hours on each working day:
1. Read open tasks. Work out each task's stage: due next working day → `before`; due date passed yesterday →
   `after`; 2 working days late → `owner_note` (to the plan owner).
2. Skip: done, blocked (waiting on a reason already given), "Stop these" set, stage already sent (unique key
   `task + stage` in a `chases_sent` table, so never twice, also after a restart).
3. **Bundle per person**: several tasks → one message (counts 1 against `private_per_person_per_day = 3`).
4. Over the limit → the rest wait for the next working day (never silently dropped; the plan card still shows them).
5. Check right before sending that the task is still open (agreed).

**Text (code template, no AI, $0):** first line says why, kind, no blame, buttons. Example:
"⏰ You own **Send Q1 forecast** (Budget plan), due **tomorrow (Thu 4 Dec)**." [Done] [New date] [Blocked] · Stop these.
Plan owner note: "⚠️ **Send Q1 forecast** (Prince) is 2 working days late. No update yet." [Open plan].

**"Stop these"** (agreed for R1): a button on every proactive message and the typed reply "stop these" in the 1:1
chat → turns off **that kind** (chases / digest by private message / notices) for that person; Max confirms in one
line and says how to turn it back on. Stored as `(person, kind)`. Blocked bot (403) = all kinds off.

## 8. Weekly digest (8e)

**What works elsewhere:** Notion's "Team Weekly Digest" agent: Monday 9:00, counts on top (total, per person,
overdue), overdue carried over, grouped, linked to the source. Status Hero / Geekbot / Range: short check-ins rolled
into one report in the channel, at a set day, time and time zone. Digest best practice (Novu, Knock): **one message
instead of many, short, links back to the source, urgent things not held for the digest, nothing sent when empty,
opt-out**. Little hard data on length; the shared advice is "short, predictable, actionable".

| Our agreed design | Keep / change |
|---|---|
| Channel, Monday 9:00 (setting) | ✅ Keep |
| 📌 decided · ✅ done · ⚠️ late · 📅 coming up, with sources | ✅ Keep. **Add one count line on top**: "3 decided · 5 done · 2 late · 4 due this week" |
| Late items name the task, never shame a person | ✅ Keep: task + plan + due date; first name in plain text, no @mention |
| Quiet week → one line | ✅ Keep (in a channel one line confirms Max works; it is not noise). A channel with no plans and no decisions ever → no digest |
| Optional reviewer | ✅ Keep, default **off** |
| (new) Length cap | **Max 5 items per section** (setting), then "+3 more · Open plans tab". Phone-friendly |
| (new) Built by code | Lists come from the decisions log and tasks tables (exact, free). AI only for an optional one-line headline (setting, default off) |
| (new) Sources | Each decision links to where it was decided; each task to the plan card |

## 9. New settings (starting values; all editable)

| Section | Setting | Default |
|---|---|---|
| `[time]` (new) | `team_timezone`, `work_start`, `work_end`, `work_days` | Asia/Tokyo, 09:00, 18:00, Mon-Fri |
| `[jobs]` | `check_every_s`, `late_note_after_min`, `fail_pause_after`, `lease_s` | 30, 5, 3, 300 |
| `[messages]` | `chase_at` (sweep time) | = `work_start` |
| `[digest]` (new) | `day`, `time`, `items_per_section`, `reviewer`, `headline_ai` | Mon, 09:00, 5, off, off |

## 10. Open questions for Karthi (with my recommendation)

| # | Question | Recommendation |
|---|---|---|
| Q1 | Missed jobs: use the rule per kind (§6) and drop the 2-hour rule? | **Yes.** Then fix `05-tools.md` Part 4 to point to `04` §7 |
| Q2 | Chases as a daily sweep from the tasks instead of separate jobs? | **Yes**: simpler, no stale jobs, missed days handled for free |
| Q3 | A "Later" button on plain reminders (1 h / tomorrow 9:00)? | **Yes, just that one button** (every competitor has it); full snooze/mute stays R2 (U43) |
| Q4 | No AI when sending reminders, chases and the digest (code templates)? | **Yes**: exact, free, works when the AI is down or the daily cap is hit |
| Q5 | Time travel in the browser: one shared clock offset for Max and the simulator (sim mode only)? | **Yes**, needed to check Monday 9:00 and "2 days late" in the browser |
| Q6 | Over the message limit: wait for the next working day (not dropped)? | **Yes** |
| Q7 | After the plan owner note, any more chasing? | **No** (research: more reminders = less effect, more annoyance); the plan card and digest keep showing it |
| Q8 | Time zone per person in R1? | **No**, team time zone; but store `tz` per job so it's a small change later |
| Q9 | Repeating AI tasks ("every Friday summarise this channel"): build in 8a? | **Last in Step 8**, after the digest (same parts, real use clearer then) |
| Q10 | Digest by private message ("My settings", `13-ui-design.md`): in 8e? | **Not in 8e**: channel digest first; add only if people ask |
| Q11 | Fix `seconds_until()` (DST) now? | **Yes, in 8a** with a test; the nightly loops can move onto the job engine later (not needed now) |

## Sources
- Slack: [Set a reminder](https://slack.com/help/articles/208423427-Set-a-reminder) ·
  [How to use reminders](https://slack.com/resources/using-slack/how-to-use-reminders-in-slack) ·
  [Zapier: Slack reminders](https://zapier.com/blog/slack-reminders/)
- Teams reminders: [Office 365 IT Pros, Sep 2026](https://office365itpros.com/2026/09/16/remind-me-teams/) ·
  [MC1470887](https://mc.merill.net/message/MC1470887)
- Planner: [Notifications in Planner](https://support.microsoft.com/en-us/planner/stay-updated-with-notifications-in-planner) ·
  [Q&A: 7-day email only](https://learn.microsoft.com/en-us/answers/questions/5507939/how-to-change-notification-timeframe-in-planner)
- Asana: [Forum: due-date notifications](https://forum.asana.com/t/reminder-notifications-for-due-dates-set-with-specific-times/1041429) ·
  [Midnight notifications](https://forum.asana.com/t/midnight-notifications-are-not-nice/1595)
- Linear: [Issue reminders](https://linear.app/changelog/2023-01-31-issue-reminders) · [Snooze](https://linear.app/docs/snooze) ·
  [Due dates](https://linear.app/docs/due-dates.md)
- ClickUp: [Recurring reminders](https://help.clickup.com/hc/en-us/articles/6325992145303-Recurring-reminders) ·
  Motion: [Resolve issues](https://help.usemotion.com/product-and-feature-guides/calendar/tasks/understanding-the-resolve-issues-box-in-motion) ·
  YouTrack: [Due Date workflow](https://www.jetbrains.com/help/youtrack/cloud/workflow-due-date.html)
- Reminder research: [PNAS 2024, spill-over of reminder nudges](https://pubmed.ncbi.nlm.nih.gov/38630716/) ·
  [The hidden costs of reminders](https://behavioralscientist.org/the-hidden-costs-of-reminders/)
- Teams platform: [Rate limiting for agents](https://learn.microsoft.com/en-us/microsoftteams/platform/bots/how-to/rate-limit) ·
  [Send proactive messages](https://learn.microsoft.com/en-us/microsoftteams/platform/bots/how-to/conversations/send-proactive-messages) ·
  [Quiet time on mobile](https://support.microsoft.com/teams/platform/quiet-time-in-microsoft-teams-for-mobile-devices) ·
  [Graph workingHours](https://learn.microsoft.com/en-us/graph/api/resources/workinghours)
- Scheduler: [APScheduler on PyPI (4.x alpha)](https://pypi.org/project/APScheduler/#history) ·
  [APScheduler 4 user guide](https://apscheduler.readthedocs.io/en/master/userguide.html) ·
  [croniter abandoned (OpenStack list)](https://lists.openstack.org/archives/list/openstack-discuss@lists.openstack.org/thread/LB2WEKNJPY6RVROAJT6AKSW2RDL3JAYB) ·
  [qler (SQLite queue: claims, leases, idempotency)](https://pypi.org/project/qler/) ·
  [looptime](https://www.Github.com/nolar/looptime) ·
  [time-machine vs freezegun](https://betterstack.com/community/guides/testing/time-machine-vs-freezegun/)
- Digests: [Notion Team Weekly Digest agent](https://www.notion.com/custom-agent-templates/team-weekly-digest) ·
  [Novu: digest best practices](https://novu.co/blog/digest-notifications-best-practices-example/) ·
  [Knock: alert digest](https://knock.app/template-library/workflows/alert-digest) ·
  [Range check-ins](https://www.range.co/help/article/what-are-check-ins) ·
  [Geekbot weekly reporting](https://geekbot.com/blog/weekly-reporting-tool/) ·
  [Status Hero (Slack Marketplace)](https://slack.com/marketplace/A0FRKLJDA-status-hero)
