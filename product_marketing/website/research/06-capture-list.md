# Research 6: what we can capture for "Watch Max" (videos, GIFs, images)

**9 Dec 2026.** Read-only research of the Max repo (handover notes, plans, Step 12-14 results, `max/`, `teams_sim/`, `world/`,
`tests/e2e/`, `run.py`, git status). Nothing was run. We pick what to record later, one item at a time, with Karthi.

**Status words (exactly three):**
- **built and tested**: code plus passing tests (unit and/or browser e2e, most also real-AI quality rounds in Step 11).
- **built, not fully tested**: code exists, tests are missing, failing or not yet run in full.
- **planned / coming**: designed or a mock-up only.

**Big news for the website:** the site still labels all of "In the meeting" as **Coming** (`site/src/components/capabilities/data.ts`,
`PRODUCT.md`). In the simulator, Steps 12a-13b are now **built and tested** (join, hear, answer aloud, pause, "note that",
"What did I miss?"). Step 14 (the summary after the call) is **built, not fully tested**: its code is uncommitted, the
plan file still says "waiting for Karthi's OK", and the last local test run recorded `test_summary_after_call_e2e` and
`test_catch_up_e2e` as failed (`.pytest_cache/.../lastfailed`, 8 Dec 15:42). Also still open (handover notes): **Karthi's
live try with the real AI in a call** has not happened yet. Browser tests of calls use a scripted fake AI for hearing
and answers; the real voice (Kokoro) is real.

---

## 1. Feature inventory

How to read "Where": **Rail** = left app rail of the simulated Teams (Chat, Teams, Calendar, Mail, Max...).
**Call page** = Calendar → a Teams meeting → **Join now** (`?view=call&event=<id>`).

### 1.1 In the meeting

| Feature | Status | Where it shows | Code | Proof (e2e) |
|---|---|---|---|---|
| Join a Teams meeting; Max pops in with a wave; "Recording · Max is listening" pill; "I'm listening..." card in the meeting chat | built and tested | Call page tiles + top bar; Chat tab | `max/calls/service.py`, `socket.py`, `teams_sim/cloud/calls.py`, `CallScreen.tsx` | `test_join_call_and_max_hears_a_question` |
| Max hears each person (one lane per voice → sentence → text) | built and tested | Call page → "What Max heard" tab (**developer view**, not a Teams-style caption) | `max/calls/lane.py`, `vad.py`, `transcript.py` | same test |
| "Max, ..." → heard: pop-up, chime, orange ring; then the thinking bubble | built and tested | Max's tile | `max/calls/called.py`, `MaxCharacter.tsx` | same test |
| Answer: full answer with sources in the meeting chat ("🎤 Prince asked in the call: ...") + 1-2 spoken sentences in Max's voice (Kokoro `af_heart`), mouth follows the voice | built and tested (fake AI in tests; real-AI live try pending) | Max's tile + Chat tab | `max/calls/service.py`, `voice/server.py`, `skills/meeting_voice.md` | `test_join_call_and_max_answers_in_chat_and_speaks` |
| Stops talking when someone talks over him | built and tested (unit) | Tile; "stopped, someone spoke" in developer view | `max/calls/service.py` | unit; e2e checks no false stop |
| "One moment." said when the answer is slow | built and tested (unit) | spoken | `max/calls/service.py` | unit (13a) |
| Pause / Resume (card button or "Max, pause."): Max falls asleep, moon banner "nothing is heard", blue pill; Resume = stretch | built and tested | Tile, banner, card in Chat tab | `max/teams/call_cards.py`, `called.py` | `test_pause_and_resume_from_the_chat_card` |
| "Max, note that ..." → note card (only the speaker sees Confirm / Edit / Dismiss), Max says "Noted." → decisions log, cited "said in the call" | built and tested | Chat tab; later answers | `max/calls/notes.py`, `max/store/plans.py` | `test_note_card_e2e` |
| "@Max what did I miss?" typed in the meeting chat → one short line there, private summary (with pause times) in your 1:1 with Max | built and tested in 13b (47/47); **last local run recorded a failure** after Step 14 work | Meeting chat + 1:1 chat | `max/calls/catch_up.py` | `test_catch_up_e2e` |
| Type to Max during the call (Chat tab, cards and buttons work) | built and tested | Call page Chat tab | `ChatScreen.tsx` (pane mode) | covered in note test |
| Text kept 30 days, never audio | built and tested (unit) | Listening card text | `max/store/calls.py`, `max/memory/forget.py` | unit |
| Summary card after the call: recap, ✅ Decided, 📌 Next steps (who / by), ❓ Still open, ⏸ pause times, "AI summary", "10:12 ▸" opens the words said | **built, not fully tested** | Meeting chat | `max/calls/summary.py`, `summary_card.py`, `max/teams/call_cards.py` | `test_summary_after_call_e2e` (last run: failed) |
| Save decisions (one click), owners get task cards (OK / Change date / Not mine) | built, not fully tested | Summary card; owner's 1:1 with Max | `summary_card.py`, `max/agent/plan_cards.py` | same test |
| Short call → "Make one anyway"; Forget a part (remove one line) | built, not fully tested | Meeting chat | `summary_card.py`, `forget.py` | `test_short_call_make_anyway_e2e`, `test_forget_a_part_e2e` |
| Real Teams meetings (Azure bot + audio door), guests, 1:1 calls with Max, echo check | planned / coming | — | — | — |

### 1.2 Answers with sources

| Feature | Status | Where | Code | Proof (e2e) |
|---|---|---|---|---|
| Ask in a channel, group chat or 1:1; answer first, then [1][2] sources; hover → popover → Open jumps to the exact message / file | built and tested | Teams › channel Posts; Chat | `max/agent/`, `ui.tsx` | `test_answer_in_a_channel_thread_with_citations`, `test_in_the_browser_citation_opens_and_feedback_reaches_max` |
| Live status lines ("Reading ...") on the Working card | built and tested | Working card | `max/teams/cards.py`, `LiveCard.tsx` | `test_working_card_stop_by_the_team_owner` |
| Numbers worked out by code (sums, sheets) | built and tested | Answer text | `max/agent/` tools | unit + Step 11 quality |
| Reads Word, PDF, scans (OCR), Excel, PowerPoint, charts | built and tested | Citations open the file (Files tab, with versions) | `max/knowledge/` | `test_reading_e2e` (4 tests), `test_files_tab_with_versions` |
| Up to date: a new / edited / deleted post reaches Max in seconds | built and tested | — | Graph change notes | `test_new_post_edit_and_delete_reach_max_within_30s` |
| Honest "not sure"; never hints private data exists | built and tested | Answer text | `max/agent/` checks | `test_privacy_outsider_and_shared_places` |
| Follow-ups without @Max; quiet when people talk to each other | built and tested | Group chat | `max/agent/followups` | `test_follow_ups_without_at_max_and_quiet_when_people_talk` |
| "Catch me up" (chat) | built and tested (unit + quality) | Chat | `max/agent/` | unit |
| 👍 / 👎 with a reason (Teams-like dialog) | built and tested | Under each answer | `ui.tsx` | `test_the_dislike_dialog_looks_like_teams` |
| Knowledge tab: search what Max has read, as the person (only what they may see) | built and tested (unit) | Rail › Max › Knowledge | `KnowledgeTab.tsx`, `max/knowledge/` | unit only |

### 1.3 Memory you control

| Feature | Status | Where | Code | Proof |
|---|---|---|---|---|
| Thread summaries | built and tested (unit + quality) | invisible (better answers) | `max/memory/` | unit |
| People facts with date + source, newest wins | built and tested (unit + quality) | Answers | `max/memory/facts` | `test_facts.py` |
| "What do you know about me?" → card with Correct / Delete (asked in a channel → goes to your 1:1) | built and tested (unit) | 1:1 chat with Max | `max/agent/`, `max/teams/` | `test_agent.py` (4 tests); no browser test |
| Lessons from 👎 → card to the team lead, who accepts | built and tested (unit) | Team lead's 1:1 | `max/memory/` | `test_agent.py`, `test_memory_review.py` |
| Forgetting: deleted message gone everywhere; leavers after 30 days; work-only | built and tested | — | `max/memory/forget.py` | unit + `test_new_post_edit_and_delete...` |

### 1.4 Keeps work moving

| Feature | Status | Where | Code | Proof (e2e) |
|---|---|---|---|---|
| Reminders (once / repeating) with Later | built and tested | Channel / chat card | `max/agent/jobs.py`, `job_tools.py` | `test_remind_me_in_one_hour_then_time_travel` |
| Decisions log ("we decided ...", "Log it?") + "what have we decided?" with source; remove a wrong one | built and tested | Channel; Plans tab | `max/store/plans.py` | `test_a_decision_said_to_max_is_logged_and_found`, `test_a_wrong_decision_is_removed_from_the_plans_tab` |
| "Make a plan from this" → Approve all → living plan card (Done updates it) → Plans tab (List) | built and tested | Channel; Plans tab | `max/agent/plan_cards.py`, `ChannelTabs.tsx` | `test_make_a_plan_approve_done_and_the_card_updates_in_place` |
| Private chases (Done / New date / Blocked, "Stop these") + Monday digest | built and tested | Owner's 1:1; channel | `max/agent/sweeps.py` | `test_chase_the_day_before_done_updates_the_plan_card_and_the_monday_digest` |
| Plans Board and Timeline views | planned / coming (mock-up only) | showcase `?pview=` | `ChannelTabs.tsx` (PlansTab) | — |
| Checklist + notepad | built, off by default (no gain) | — | — | unit |

### 1.5 Email & calendar

| Feature | Status | Where | Code | Proof (e2e) |
|---|---|---|---|---|
| Email in your name: the card is the email, only you approve, company-only | built and tested | 1:1 chat → receiver's Mail | `max/mail/`, `mail_cards.py`, `MailActivity.tsx` | `test_email_praga_approve_and_it_is_in_her_inbox` |
| Find 3 free times → book / move / cancel; Deny books nothing | built and tested | Chat card → Calendar | `max/meetings/`, `CalendarScreen.tsx` | `test_book_then_cancel_a_meeting`, `test_deny_books_nothing` |
| Meeting brief 15 min before, live countdown, then "Started · Join now" | built and tested | Meeting chat | `max/meetings/briefs.py`, `brief_cards.py` | `test_the_brief_appears_15_minutes_before_and_counts_down` |
| Own mailbox, outside email | planned / coming | — | — | — |

### 1.6 You stay in control

| Feature | Status | Where | Code | Proof (e2e) |
|---|---|---|---|---|
| Approval cards: Approve / Edit / Deny, first click wins, expiry | built and tested | Chat card | `max/teams/cards.py` | `test_approval_then_the_post_appears_in_the_other_channel` |
| Stop any task (asker or team owner); "Continue?" card; "Stop here, post what you have" | built and tested | Working / Continue cards | `max/agent/`, `cards.py` | `test_working_card_stop_by_the_team_owner`, `test_continue_card_and_continue`, `test_stop_here_posts_what_max_has` |
| Only what everyone in the conversation may see (late joiners too, calls too) | built and tested | Answers | `max/knowledge/`, intake | `test_privacy_outsider_and_shared_places`, `test_private_world_stays_private` |
| Hidden-instruction guard (an email hides an instruction to Max) | built and tested (unit + quality) | — | `max/agent/` | unit |
| Voice runs can't act (no email, plan, post by voice) | built and tested (unit) | — | `max/calls/service.py` | unit |
| Pause in a meeting; "Forget a part" | see 1.1 | | | |
| "What do you know about me?" | see 1.3 | | | |

### 1.7 For team leads & IT

| Feature | Status | Where | Code | Proof (e2e) |
|---|---|---|---|---|
| 6-screen setup: places, approvers, hours + zone, limits, emoji, Review + change log; applies at once | built and tested | Rail › Max › Setup | `SetupTab.tsx`, `max/setup/` | `test_team_lead_sets_up_max_and_it_applies_at_once`, `test_a_team_owner_changes_only_their_own_places` |
| Daily AI cost cap + AI usage dashboard (calls, tokens, cost, forecast, **Pause AI calls**) | built and tested (unit) | `python run.py dashboard` → http://localhost:8600 (plain developer page, not Teams) | `ai_usage/` | `test_ai_usage.py` |
| Every limit a setting (`limits.toml`, `python run.py settings`) | built and tested | terminal / file | `limits.py` | unit |
| Swappable AI model | built (design rule + 2 backends), nothing to film | — | `max/llm/` | unit |
| Max app Health, Costs, My settings, Home numbers, Activity | planned / coming (**mock-ups with static data**) | Rail › Max | `MaxApp.tsx`, `MaxHome.tsx`, `MailActivity.tsx` | — |
| IT installs once (real tenant) | planned / coming | — | — | — |

### 1.8 Counts

| Status | Count (rows above, sub-features counted once) |
|---|---|
| built and tested | 41 |
| built, not fully tested | 3 (summary card; Save decisions + owner tasks; Make one anyway + Forget a part), plus "What did I miss?" needs a re-run |
| planned / coming | 5 (real Teams meetings + guests + 1:1 calls; Plans Board/Timeline; own mailbox + outside email; Max app Health/Costs/My settings/Home/Activity; IT install) |

Not counted: checklist + notepad (built, off by default) and the swappable model (built, but nothing to film).

---

## 2. Capture candidates

**Common setup for all:** `python run.py models` once (voice models), `python run.py start`, open http://localhost:5100
in a clean browser profile. Wait until Max has read the world (a cold start reads all files; while it reads, answers
and the voice are slow). **Reset world** before each take and after (decisions and tasks made on camera change later
answers). Real AI for every final take (fake AI = rehearsal only, its answers are canned). Cost: about $0.004 per
chat question; call hearing about a cent per few dozen sentences; all under the default $1 daily cap, but retakes add
up (the cap is a setting).

**Meeting setup (M-items):** Calendar → a Teams meeting (e.g. "New model check-in" or "Pricing weekly") → simulator bar
**Time → "16 min before my next meeting"** (a call opens 15 min before the start, `join_early_min`) → Join now. Other
people speak through the simulator's "Make someone say..." box (their own Kokoro voices); mute your own mic or use
headphones. Sound must be recorded with a screen recorder that takes system audio (Playwright videos have no sound).

### 2.1 In the meeting

| ID | Title | Type | Length | Flow | Setup | AI | Link from |
|---|---|---|---|---|---|---|---|
| **M1** ⭐ | "Max, when is the launch?" | video with sound | 30-45 s | Karthi joins → Max's tile pops in, waves → "Recording · Max is listening" + listening card in Chat → Prince says "Max, when is the launch?" → chime, orange ring, thinking bubble → answer with [1] in the meeting chat ("🎤 Prince asked in the call") → Max says 1-2 sentences, mouth moving → back to listening | Meeting setup, as Karthi | real (hearing + answer) | hero, meetings band, "In the meeting" tile |
| M2 | Talked over, he stops | video with sound | 8-12 s | Max starts speaking → Rachitaa talks → his voice stops at once ("oops" flinch) | after M1 | real | meetings band, FAQ "does he interrupt?" |
| **M3** ⭐ | "Max, note that ..." | video with sound | 25-35 s | Prince: "Max, note that we go with the blue banner" → note card in Chat, Max says "Noted." → Prince's view: Confirm → later "@Max what have we decided about the blue banner?" → answer cites "said in the call" | Meeting setup; two windows (Karthi, Prince) | real | meetings band, "Keeps work moving" tile |
| **M4** ⭐ | Pause and resume | GIF (or short video with chime) | 8-12 s | "Max, pause." → Max falls asleep, moon banner "Max is paused · nothing is heard", card "Paused by Prince at ..." → Resume on the card → stretch, listening | Meeting setup | real (hearing) | control section, meetings band |
| M5 | "What did I miss?" (private) | silent video | 20-25 s | Praga joins late, types "@Max what did I miss?" in the meeting chat → "sent you a summary privately" → her 1:1 with Max: short summary with names and the paused time | M4 first (shows the pause span); two windows | real | meetings band, memory/control tiles |
| M6 ⭐ (after Step 14 passes) | The summary after the call | silent video | 30-40 s | Everyone leaves → summary card in the meeting chat (recap, Decided, Next steps, Still open, ⏸) → click "10:12 ▸" → the words said open → Save decisions → "Saved by Karthi" → owner's 1:1: task card "Please confirm or change the date" → OK | Meeting with ≥ 6 people-lines (`summary_min_lines`); `summary_wait_s` 120 s wait (setting; cut or lower it) | real (summary AI) | meetings band (last step), FAQ "what happens after the call" |
| M7 | Forget a part | GIF | 8 s | Speaker → Forget a part → pick a line → Forget → the item leaves the card for everyone | after M6 | real | control section, memory tile |
| M8 | Short call: Make one anyway | still image | — | "This call was too short for a summary." + Make one anyway | short call | real | capabilities page only |
| M9 | Brief → join (bridge) | GIF | 10-15 s | 16 min before: brief card in the meeting chat counting down → "Started · Join now" | time travel | real | "Email & calendar" tile, meetings band intro |

### 2.2 Chat: answers, memory, control

| ID | Title | Type | Length | Flow | Setup | AI | Link from |
|---|---|---|---|---|---|---|---|
| **C1** ⭐ | Answer with a source you can click | silent video | 15-20 s | As Rachitaa in Sales › Big accounts: "@Max What's Northwind's order number?" → status line → answer + [1] → hover → popover → Open → jumps to the exact message / file | Reset; as Rachitaa | real | hero, chat section, "Answers" tile |
| C2 | Same question, different person | 2 still images (or split video) | — | Prince and Rachitaa each ask about the GPU budget in their 1:1 → Prince gets the figure with a source, Rachitaa gets an honest answer that hints nothing | as both | real | control section, FAQ privacy |
| C3 | Reads files: scan, sheet, chart | silent video or 3 stills | 15 s | A question answered from a scanned PDF / Excel / chart; citation opens the file at the row or slide | needs a question without the company name or yen (see §3) | real | "Answers" tile, capabilities page |
| **C4** ⭐ | See what he does, stop him | GIF | 10 s | As Rachitaa: "@Max go through the pricing threads slowly" → Working card with live status lines → Prince (team owner) presses Stop → "Stopped by Prince" | two windows | real | control section |
| C5 | Continue? | still image | — | "Summarise everything about the GPU suppliers" → Continue card | | real | control tile |
| C6 | Follow-ups without @Max, quiet when people talk | silent video | 15 s | Praga: "@Max what's the launch date?" → "and who decided that?" (answered) → someone else writes → Max stays quiet | New model sync chat | real | chat section, FAQ "will he spam us?" |
| C7 | 👍 / 👎 with a reason | GIF | 6 s | 👎 → Teams-like dialog → "It gave the old order number" → Submit | after C1 | real (for the answer) | "Answers" tile |
| C8 | "What do you know about me?" | silent video | 15 s | In 1:1 → card with work facts, each with date + source → Delete one | world facts for Karthi / Rachitaa (memory scenarios exist after 09:00 team time) | real | "Memory" tile, control section |
| C9 | A 👎 becomes a lesson | silent video | 20 s | 👎 with a reason → team lead's 1:1: lesson card → Accept | as Prince (team lead) | real | "Memory" tile |
| C10 | Deleted means gone | silent video | 20 s | Delete a post → ask Max → he no longer uses it | | real | memory tile, FAQ forgetting |
| C11 | Approve before it leaves | GIF | 10 s | "Find the Northwind order sheet and post it in Sales General" → approval card → Approve and post → the post appears in the other channel | 1:1 chat | real | control section |

### 2.3 Work, email, calendar, setup

| ID | Title | Type | Length | Flow | Setup | AI | Link from |
|---|---|---|---|---|---|---|---|
| **W1** ⭐ | A plan from a chat | silent video | 25-30 s | Prince in a channel: "@Max make a plan from this" → batch approval → Approve all → living plan card → Rachitaa presses Done on her item → card updates → Plans tab | two windows | real | "Keeps work moving" tile, chat section |
| W2 | Reminder with Later | GIF | 10 s | "@Max remind me in 1 hour to call Northwind" → read-back → Time +1 h → reminder → Later → In 1 hour | time travel; **read-back shows "(Tokyo)"** | real | work tile |
| W3 | Kind private chase + Monday digest | silent video | 20-25 s | "@Max make a dated plan" → Approve all → Time to the due day → owner's private chase (Done / New date / Blocked / Stop these) → Monday 9:00 digest in the channel | time travel | real | work tile |
| W4 | "What did we decide?" | GIF | 10 s | "@Max we decided: the launch post goes out on Monday" → later "what have we decided about the launch post?" → answer with source | | real | work tile |
| **E1** ⭐ | Email in your name, after you approve | silent video | 20-25 s | As Prince in 1:1: "email Praga the launch date moved" → the card is the email → Approve and send → switch to Praga → Mail: it is in her inbox | person switch (crop the bar) | real | "Email & calendar" tile, control section |
| E2 | Find a time and book it | silent video | 20 s | "Set up 30 min with Praga and Rachitaa next week about the price list" → 3 times → pick → everyone's Calendar | **times show "JST"** | real | email & calendar tile |
| L1 | Set up in six screens | 6 stills or silent video | 30 s | Rail › Max › Setup as Prince: Places → Approvals → Hours → Limits → Style → Review + change log | Hours screen shows the team zone (crop) | none | "Team leads & IT" tile |
| L2 | Cost you can see | still image | — | AI usage dashboard: today's cost, cap, Pause AI calls | crop model names (no provider branding) | none | leads tile, FAQ cost |
| B1 | Meet Max: the moods | GIF loop | 6-8 s | Character moods from the real component (`?view=avatar`) | none | none | "Meet Max" section (brand, not a feature claim) |
| H1 | A working day (later) | video with sound | 60-90 s | Cut of M9 → M1 → M3 → M6 → E1 | after the singles exist | real | hero "Watch Max", Watch Max page top |

### 2.4 Must capture (top 8)

| # | ID | Why |
|---|---|---|
| 1 | M1 | The strongest moment: Max hears, answers in the chat with sources and speaks. Built and tested; nothing else on the site shows real voice. |
| 2 | C1 | The core promise (answers with a source you can click), short, low risk. |
| 3 | M3 | Shows meeting → decisions log → later answer: the "closes the loop" pitch in one clip. |
| 4 | M4 | Control inside a meeting, very visual (asleep face, moon banner), works as a silent GIF. |
| 5 | E1 | "Only you approve" made visible: the card is the email, then it lands in the inbox. |
| 6 | W1 | Plans that keep themselves up to date; a clear before / after. |
| 7 | C4 | Stop button + live status: trust in one GIF. |
| 8 | M6 | The summary after the call is what buyers expect from a meeting bot; **record only after Step 14's full test passes**. |

---

## 3. Look and feel risks

### On camera
| Risk | Where | What to do (list only) |
|---|---|---|
| Simulator bar ("SIMULATED TEAMS · Playing as · Theme · Mail sent outside · Time · Reset world") | top of every page | crop out |
| "Make someone say... [simulator]" box and the "What Max heard [developer view]" tab | call page side pane, above the Chat | crop or hide; there are no Teams-style live captions to show instead |
| Call tiles are initials only (no camera video), only Mute / Leave in the bar | call page | fine for a bot view, but it looks thinner than real Teams |
| All people's voices are synthetic (Kokoro: Prince `bm_george`, Rachitaa `bf_emma`, Praga `am_fenrir`) | calls | say so, or use real voices |
| **Company name "Thirdwave"** in the Max chat header ("AI teammate · Thirdwave"), Max app header, mail addresses (`@thirdwave.example`), many files (warranty, NDA, market report) | chat, Mail, files | conflicts with `PRODUCT.md` (website uses an invented neutral company) |
| **Time zone and currency**: "(Tokyo)" in reminder read-backs, "JST" in meeting times and briefs, team zone on the Setup Hours screen; yen in prices, budgets, Parts prices.xlsx | answers, cards, files | avoid these scenes, crop, or change the team zone / world (a world change) |
| Mock-ups that look real: Max app Home (static "Answered 12 questions"), Health, Costs, My settings, Activity, Plans Board/Timeline, `?view=meeting`, `?view=cards` | Rail › Max, showcase URLs | never film as proof of a working feature |
| Old pictures say "from Max's mailbox" (`ui-15-maxchat-5b-card-done`, `ui-6-mail`) | `docs/plans/pictures/` | don't reuse |
| AI usage dashboard is a plain developer page and shows model names | localhost:8600 | crop; still image only |
| Machine-heard text can misspell names | developer view, quotes | retake |

### Slow or confusing
| Risk | Note |
|---|---|
| Cold start reads all files (minutes); the voice took 11-13 s per line while Max read PDFs | start well before, wait until idle |
| Answer wait about 6 s typical, 3-8 s in calls (thinking face covers it) | keep real time, or cut with a visible "sped up" mark |
| A call can only be joined from 15 min before the start | time travel (crop the bar) |
| The summary waits `summary_wait_s` (120 s) after the call ends, plus the AI | cut, or lower the setting in `data/limits.toml` for the recording |
| Light chat vs dark call page | choose one look per clip |
| Real AI gives slightly different words each take | check numbers and sources in every take |
| Things made on camera (decisions, tasks, notes) change later answers | Reset world before and after |
| Mic echo test still parked; the mic is muted while a voice plays | headphones, or mute your own mic |

### Could be tidied in the simulator before recording (list only, nothing changed)
1. A "capture" URL switch that hides the simulator bar, "Make someone say..." and the developer tab.
2. A neutral sample company name in the world and in the chat / Max app headers.
3. A neutral team time zone and currency for recordings (both are world/limits changes).
4. A quick "a meeting starts in 5 min" helper so no time travel label is needed.
5. Lower `summary_wait_s` in the local limits file for summary takes.
6. Finish Step 14 tests (and re-run the catch-up test) before any summary or "What did I miss?" take.

---

## 4. Privacy and honesty notes

- Only the sample world (`world/`): invented people, products, customers and numbers. No real mail, chats or files.
- People names Prince, Rachitaa, Praga, Karthi are the project's sample names; Karthi is a real person (see questions).
- Use synthetic voices (Kokoro) for everyone unless Karthi wants his own voice in a clip.
- Clean browser profile: no tabs, bookmarks, accounts or notifications. Never show the terminal, `.env`, keys or `data/`.
- Every video and GIF carries **"Recorded in our test Teams"** (the simulated Teams with real Microsoft contracts).
- Real AI answers only in final takes; the fake AI (`tests/e2e/fake_ai.py`) is for rehearsals and never published.
- Keep the "AI generated" label and sources visible in answer shots.
- Meeting clips: say "in our test Teams; real Teams meetings coming". Don't show Step 14 features as done until they pass.
- Cuts that remove waiting time get a visible "sped up" mark; no edits that change what Max said.
- No customers, logos, pricing or certifications in any frame.

---

## 5. Open questions for Karthi

1. The company name "Thirdwave" shows in chat headers, mail addresses and files. Crop, rename the sample company for
   recordings, or keep it?
2. "(Tokyo)", "JST" and yen show in reminders, meeting times and prices. Avoid those scenes, crop, or change the team
   zone and currency for recordings?
3. Are the names Prince, Rachitaa, Praga and Karthi OK on a public website?
4. Voices: synthetic voices for everyone, or your own voice for one person?
5. Meetings are now built and tested in our test Teams. Should the website change "Coming" to "built and tested in
   our test Teams" for the meeting features (Step 14 summary still excluded)?
6. Wait for Step 14's full test pass (and your live try with the real AI) before recording any meeting clip?
7. Real-AI budget for a recording session: keep the $1 daily cap, or raise it for that day?
8. Waiting time: show it in real time, or cut it with a visible "sped up" mark?
9. Hide simulator parts by cropping in editing, or add a small "capture" switch to the simulator (a code change)?
10. Which one first? Recommendation: **M1** ("Max, when is the launch?").
