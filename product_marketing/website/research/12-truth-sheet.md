# Research 12: truth sheet for the "Watch Max" clips

**9 Dec 2026.** Read-only check of `max/`, `teams_sim/`, `limits.toml` and the Step 14 code against
`10-video-scripts.md` (v3). Nothing was run. Every claim has a file:line. `{x}` = a placeholder filled at run time.
"AI words" = written by the model each time (no fixed text); only the parts marked as code text are fixed.

Rules that hold for every card (`max/teams/cards.py:1-11`):
- Each card has a **base view** (everyone, no buttons) and a **personal view** (only the people who may press see
  buttons). A click **updates the same card in place**; Max may also post a short reply message.
- "First click wins" on every approval / note / summary card (`max/agent/plan_cards.py:489`, `max/calls/notes.py:166`).
- Approvals stay open `expire_after_h` = 24 h (`limits.toml:36`); the foot reads "open until {Wed 02 Dec, 10:42}"
  (`max/agent/service.py:212-215`). Expired: "Expired, nothing was done." (`max/teams/cards.py:121-122`).
- Emoji can be turned off on the Setup page; then cards and answers have none (`max/calls/summary_card.py:118-124`,
  `max/agent/prompts/max.md:46-47`).

---

## 1. Every UI element Max shows

### 1.1 Answer message (chat, channel, meeting chat)
`max/teams/answer.py:39-47`, citations built at `max/agent/service.py:738, 908`.
- The text with markers **[1] [2]**, Teams' **"AI generated"** label, **👍 / 👎** under it.
- Citation popover (sim `teams_sim/web/src/ui.tsx:176-198`): number · icon · **title** · "quote" (≤160 chars) ·
  keyword chips **[place, day]** (each cut to 28 chars, `answer.py:21`) · **Open** (only when there is a link).
  - Thread title: "{Team > Channel}: thread started by {Omar …} on {2026-11-24}" (`max/knowledge/pieces.py:95`).
  - File title: "{file name} › {slide 3 | sheet Stock, rows 2-4 | page 2}" (`max/agent/tools.py:270-302`).
  - Decision from a call: title "Decision: {what}", chip "said in the call {subject}, {Wed 09 Dec 2026, 14:06}"
    (cut to 28 chars), **no Open** (no message to open) (`max/agent/plan_tools.py:157-163`, `max/store/plans.py:49-55`).
  - Day chip format: "Tue 24 Nov 2026" (`max/agent/tools.py:242-243`).
- Answer style (AI words, rules in prompt): answer first, then ≤3 lines; bold the key date; dates like "Fri 28 Nov"
  (`max/agent/prompts/max.md:40-47`).
- **Not found** (prompt rules, AI words): starts with **🔍** (`max.md:55`). In a channel / group chat exactly
  "🔍 I couldn't find anything I can share here." (may add: ask me in our 1:1 chat). In a 1:1: "say you couldn't find
  it" (free wording) (`max.md:19-24`). Never hints that private things exist.
- Meeting-chat answer to a spoken question starts with: `🎤 _{Rachitaa} asked in the call: "{question}"_`
  (`max/agent/service.py:97-103`).
- Posted for someone in another place ends with: `_Posted by Max for {Rachitaa}._` (`max/agent/service.py:913`).

### 1.2 Working card + Stop (status line)
`max/teams/cards.py:46-59, 89-91`; texts `max/agent/service.py:152-158`.
- Appears after `working_card_after_s` = **5 s** in a 1:1 / group chat, **1 s** in a channel thread
  (`limits.toml:62-63`). A voice question in a call has no Working card (`max/agent/service.py:502-503`).
- Lines: "Working on it: {doing}" + small "Step {n} of about {8}". Button **Stop** (personal view only).
- Updated in place at most every 1.5 s (`service.py:114, 805-814`).
- Who may Stop: the asker; in a **channel** also that team's owners (`service.py:815-822`).
- After Stop: "Stopped by {name} at {10:42}." + "Nothing was posted or sent. Ask again any time." (`cards.py:89-91`).
- (Checklist version, `cards.py:67-86`, is **off by default**: `notepad_max_tokens = 0`, `limits.toml:71`. Don't show.)

### 1.3 Continue card ("bigger than expected")
`max/teams/cards.py:94-118`; data `max/agent/service.py:843-847`. The Working card turns into it (same message).
- Title **"⚠️ This is bigger than expected"**
- "Done so far: {searched 3 times, read 5 threads}" (`service.py:161-171`)
- "To finish: **about {8} more steps, ~{60} s, ~${0.02}**" + " ({reason})" only when the model asked for more.
- "Only {Rachitaa} can choose · open until {…}"
- Buttons **Continue** · **Stop here, post what you have** (asker only; `_deciders(owners=False)`, `service.py:857`).
- After: "Continued by {name}, {10:42}. Working on it…" + Stop · or "{name} asked for what I have so far ({10:42}).
  Writing it up…" (`cards.py:112-118`).
- Triggers when the answer budget runs out: 8 tool calls, 60 s or $0.02 (`limits.toml:56-58`), or the model asks.

### 1.4 Approval: post in another place
`max/teams/cards.py:129-166`.
- "**⚠️ Post this in {Sales > General}?**" · small "{Rachitaa} asked me to post this." · the post in a grey box ·
  "Only {Rachitaa} can approve · open until {…}" (+ " · sources {…}").
- Buttons **Approve and post** · **Edit** · **Deny**. Edit: the text becomes a field "The post"; buttons
  **Approve and post** · **Cancel**.
- After Approve: "**✅ Posted in {place}**" / the text (3 lines) / "Approved by {name}, {10:15}" (three lines).
  Deny: "Not posted in {place}" / "Denied by {name}, {at}. Nothing was sent." Failure: "Not posted in {place}" /
  "Approved by …, but nothing was posted: {why}".
- Who approves: Setup choice `post_elsewhere` = asker (default) | lead | either (`limits.toml:39`).

### 1.5 Approval: send an email
`max/teams/mail_cards.py:45-116`; flow `max/agent/mail_cards.py:318-372`.
- "**⚠️ Send this email?**" (reply: "⚠️ Send this reply?") · "{Rachitaa} asked me to email {Prince, Karthi}. It goes
  out in {Rachitaa}'s name, from their mailbox."
- Fact list: **From** {name <address>} · **To** · **Cc** · **Subject** (addresses shown: draw names only).
- The body in a box, ending with the asker's name (added if missing) and "— Written with Max"
  (`max/agent/mail_tools.py:97-105`, footer setting `limits.toml:150`).
- "Sources: 1. {title} ({place}) · …" · "Only {Rachitaa} can approve · open until {…} · only people inside the company".
- Buttons **Approve and send** · **Edit** · **Deny**.
- Edit: fields To / Cc / Subject / "The email" + "Max adds at the end: Written with Max"; buttons **Check the new copy**
  · **Cancel**. After Check: the card shows the new copy, with the warning line "⚠️ This is the new copy, exactly as it
  will be sent. Check it, then press Approve and send." (`max/agent/mail_cards.py:371-372`).
- After: "**✅ Handed to Outlook · approved by {name}, {10:12}**" / To, Subject / body (3 lines) / "Sent from {name}'s
  mailbox · a copy is in their Sent Items". Also "Sending… approved by …", "Not sent: {subject}" + "Denied by {name},
  {at}. Nothing was sent.", "⚠️ Not sure it was sent: {subject}" (`mail_cards.py:94-116`).
- Only the asker can approve, always (Setup can't change it: `max/setup/service.py:58-59`). Others clicking:
  "Only {Rachitaa} can approve this." (`max/agent/mail_cards.py:322`).

### 1.6 Approval: book / move / cancel a meeting
`max/teams/meeting_cards.py:135-192`; words `max/agent/meeting_cards.py:481-550`.
- Book: "**📅 Book this meeting?**" · "{Rachitaa} asked me to set this up. The invite goes out from {Rachitaa}'s
  calendar, with a Teams link." · facts **Who** {Rachitaa, Prince, Praga} (asker first) · **Topic** · **Length**
  "{30} min" · **Agenda** (numbered) · **Pick a time** "1. {Mon 14 Dec 10:00–10:30 JST}" (+ notes like "{Prince} is
  busy then") · time buttons "{Mon 14 Dec 10:00}" (up to `options` = 3, "on different days when possible",
  `limits.toml:133`) · foot "Only {Rachitaa} can book · times in {zone} · open until {…}".
- Card buttons: **Other time** (day + "Time (team time)" + **Check and use this time**) · **Deny**.
- After: "**✅ Meeting booked**" · When / Who / Topic · "Booked after {Rachitaa}'s OK, {10:12} · invites sent from
  {Rachitaa}'s calendar" · button **Join meeting** (`agent/meeting_cards.py:499-500`). Deny: "Not booked".
  While checking: "Checking the calendars again…". Unsure: "⚠️ Not sure it was booked".
- Max's reply after booking: AI words from "Booked (approved by {name}): "{title}", {when}, with {…}. The invites went
  out…" (`agent/meeting_cards.py:714-716`).
- The invite body says "Set up with Max for {Rachitaa}." (`max/meetings/booking.py:98`).
- Move: "📅 Move this meeting?"; Cancel: "📅 Cancel this meeting?" (`agent/meeting_cards.py:539-550`).

### 1.7 Plans: batch approval, living plan card, owner's card
`max/teams/plan_cards.py:37-164`; agent `max/agent/plan_cards.py`.
- Approval: "**⚠️ Make the plan "{Launch to-dos}" in {Product Planning > New models}?**" · "{Rachitaa} asked me to." ·
  rows "• **{task}** · {owner | owner needed} · {Fri 11 Dec | no date} · from {source}" (`agent/plan_cards.py:277-278`)
  · "Only {Rachitaa} can approve · open until {…}" · **Approve all** · **Deny**.
  After: "✅ Plan "{title}": {3} tasks" / "Approved by {name}, {at}"; Deny: "Not done: {title}" / "Denied by …
  Nothing changed." (`plan_cards.py:52-57`, `agent/plan_cards.py:746-748`).
- Living plan card: "**📅 {Launch to-dos}**" · "{0 of 3 done}[ · 1 late][ · 1 blocked] · owner {Rachitaa}" · open
  items "• **{title}** · {owner} · due {Fri 11 Dec}[ · not confirmed yet]" (late: "⚠️ … · was due …", blocked "⛔ …
  · blocked: {note}") · "+ {N} more open → Plans tab" · "**+ {N} done**" · footer "Updated {10:12} ({last change})".
  **Done items leave the list and are counted in "+ N done"** (no ticked rows).
- Owner buttons on own items only (≤3): **Done** · **New date** (date + Save) · **Blocked** ("What's blocking it?" +
  **Send to {plan owner}**) (`plan_cards.py:74-84, 104`).
- Owner's private card: "**📋 Your tasks in "{plan title}"**" · "{plan owner}'s plan in {place}." · task lines · per
  unconfirmed task **Change date** · **Not mine** · footer "No answer by the next working day counts as OK." (chat plan)
  or "Please confirm or change the date." (call tasks: never OK'd by silence) · button **OK, they're mine**
  (`plan_cards.py:138-164`). After OK: note "Thanks, confirmed." (`agent/plan_cards.py:799`).
- Tasks from a call summary go into a quiet plan titled "**{subject} · {2026-12-09}**" (ISO date), owner = the
  organizer, **no plan card** (`agent/plan_cards.py:512`, `max/calls/service.py:946, 1168`).
- Plans tab (real, List view, read-only) in each channel (`teams_sim/web/src/ChannelTabs.tsx:572, 684`). Board and
  Timeline are mock-ups (`ChannelTabs.tsx:1-3`).

### 1.8 Decisions typed in chat ("Log it?", "Recorded as a decision")
- record_decision tool text the AI must repeat: "📌 Recorded as a decision: {what} (said by {Rachitaa}, {Wed 09 Dec
  2026})." (+ "Replaces "{old}" ({day}); both stay in the history.") (`max/agent/plan_cards.py:135-141`).
- "Log it?" card under a reply: "📌 **Decision:** {what}" · button **Log it** → "Logged by {name}, {at}"
  (`max/teams/plan_cards.py:221-232`).
- The decisions log starts **empty**: only Log it / record_decision / a confirmed call note / Save decisions fill it
  (nothing in `world/` or `teams_sim/` seeds decisions).

### 1.9 Private task reminder (chase)
`max/plans/chases.py:141-180`, card `max/teams/plan_cards.py:173-195`, live view `max/agent/plan_cards.py:597-630`.
- First line, bold, **one line**: "You're getting this because you own this task in a team plan. Just a friendly
  heads-up, no pressure." (`chases.py:151-153`)
- "• **{Finish the launch post}** ({Launch to-dos}) · due tomorrow ({Thu 17 Dec})" (`chases.py:156-157`)
- Buttons under the task: **Done** · **New date** · **Blocked**; small help "Already done? Press Done. Need more time?
  Pick a new date. Something in the way? Tell me with Blocked." (`chases.py:160`)
- Card button **Stop these** (one kind) or **Stop task reminders** / **Stop late-task notes** (two kinds); after:
  "No more task reminders from me. Changed your mind? Turn them back on here, or ask me any time." + **Turn back on**.
- After Done the line becomes "✅ **{title}** ({plan}) · done, thanks!" (`agent/plan_cards.py:611`).
- When: the working day before the due date, the day after, then a note to the plan owner after 2 working days;
  daily sweep at the start of working hours (09:00) (`chases.py:122-138`, `limits.toml:111-116, 31`). Only the owner
  may press (`agent/plan_cards.py:775`).

### 1.10 Weekly digest
`max/teams/plan_cards.py:200-216`, lines `max/plans/digest.py:222-273`, card `max/agent/sweeps.py:256-288`.
- "**🗓️ Weekly digest · {Product Planning}**" · "week of {Mon 14 Dec} · {1} decided · {1} done · **{0} late** · {3}
  coming up" (all four counts always shown; meetings count as coming up).
- Sections "📌 **Decided**", "✅ **Done**", "⚠️ **Late**", "📅 **Coming up**"; lines start with "- ":
  decision "{what} · {Wed 9 Dec}"; done "**{task}** ({plan})"; coming "**{task}** ({plan}) · due {Tue 15 Dec}";
  meeting "🗓️ **{subject}** · {Tue 15 Dec} {15:00}". "+{N} more · Plans tab". **No person names.**
- Quiet week: "A quiet week: nothing new decided or done, nothing late, nothing due in the next 7 days."
- Posted Mon 09:00 (settings, `limits.toml:118-124`) in the team channel where the newest plan was made
  (`sweeps.py:199-207`).

### 1.11 Reminders
Read-back = AI words from the tool text "Reminder #{4} set: {Tomorrow 09:00 (City)}{, repeating every Mon at 09:00},
{in our 1:1 chat | here | to Prince, privately}: “{text}”." (`max/agent/job_tools.py:212-240`; `max/agent/jobs.py:165-189`).
- Delivered (code template): bold "⏰ Reminder: {text}" (or "⏰ {Prince} asked me to remind you: {text}") + small
  "Repeats every Mon at 09:00." (`max/agent/jobs.py:582-596`).
- One button **Later** → **In 1 hour** · **Tomorrow 09:00** (next work day's start) (`max/agent/reminder_cards.py:34-37`,
  `limits.toml:27`). After: "⏰ Moved to {Today 10:00 (City)} by {Rachitaa}." (`reminder_cards.py:72`).
- "Remind me" always comes privately in the 1:1 chat (`job_tools.py:208-216`).

### 1.12 Meeting brief (before a meeting)
`max/teams/brief_cards.py:250-312`, content `max/meetings/briefs.py:1-23, 131-157`.
- Head "**📅 {Pricing weekly} · {14:00 JST}**" + pill "Starts in **{15 min}**" → "Started · **Join now**" → "Ended".
- People line "{Prince, Rachitaa, Karthi}[ · Declined: …]".
- Blocks: **Agenda** (from the invite; "No agenda in the invite" if none) · **Open items** ("⚠️ {task} ({owner}) · was
  due …") · **Decided lately** ("📌 {what} · {Wed 2 Dec}" or "· said in the call …") · **Related files**
  ("📄 {file} · changed {Tue 1 Dec}"). "+{N} more".
- Foot "You get this because you're invited · only from places everyone in this chat may see".
- Button **Join meeting** (not after Ended); organizer of a series also **No briefs for this series**.
- Posted `lead_min` = 15 min before (`limits.toml:155-158`). Nothing to say → no brief.

### 1.13 "What do you know about me?"
`max/teams/cards.py:211-246`, actions `max/agent/memory_cards.py:226-240`.
- "**What I know about you (work only)**" · "From messages people wrote; you can correct or delete anything. A deleted
  fact isn't learned again unless you say it yourself."
- Rows: the fact · small "as of {2026-12-02} · from {Prince} in {Product Planning > New models}"
  (`memory_cards.py:93-94`) · **Correct** (field "What is right" + **Save**) · **Delete**.
- "Learning facts about you: **on**" · buttons **Turn learning off** (or **Turn learning on**) · **Delete everything
  about me**.
- Notes after a click: "Deleted. I won't learn it again unless you say it yourself." · "Corrected." · "Deleted
  everything I knew about you ({n} facts)." · "I won't learn new facts about you (you can turn it back on here)." ·
  "I'll learn work facts about you again."
- Asked in a channel: "I sent you what I know about you in our 1:1 chat: you can correct or delete it there."
  (`memory_cards.py:30`). Only the person sees buttons.

### 1.14 Feedback 👍 / 👎 and lessons
- **Both** 👍 and 👎 open Max's form (`max/teams/cards.py:280-290`): field "What did you like?" / "What went wrong?"
  (placeholder "Add details (optional)"); 👎 adds the switch "Max should do this differently next time"; **Submit**.
- Lesson only with a reason AND the switch on (`max/memory/lessons.py:4-6`, `memory_cards.py:265`).
- Lesson card, in each decider's 1:1 with Max: "**📌 New lesson for Max**" · "From {Rachitaa}'s 👎 on {Wed 09 Dec}:
  "{her reason}"" · the lesson in a box ("When <situation>, <do X> (because <reason>)") · "Similar lessons already
  active:" · "Only {Prince} can accept it. Lessons never change approvals or privacy." · **Accept** · **Edit** ·
  **Reject** (`cards.py:249-277`). After: "✅ Lesson active" / "Lesson rejected" + "Accepted by {name}, {at}".
- Deciders: in a channel the team owners in it; group chat: another member; 1:1: the person (`memory_cards.py:280-292`).
- The asker is told: "Thanks for your feedback: {Prince} accepted it as a lesson I now follow here: "{lesson}""
  (`memory_cards.py:31, 395`).

### 1.15 Meeting/call cards (see section 3 for the flow)
`max/teams/call_cards.py`.
- Listening notice: "👋 I'm listening in this call. Say "Max" to ask me something. I keep the text for {30} days,
  never the audio." · **Pause** (everyone sees it) (`call_cards.py:26-48`).
- Paused: bold "Paused by {Rachitaa}[ (said in the call)] at {14:08}. Nothing is heard until Resume." + small
  listening line · **Resume**. Ended: "The call ended."
- Note card (1.8 of the call): see 3.5.
- Summary card + short card: see 3.7-3.8.

### 1.16 Errors and fixed messages
`max/agent/service.py:62-76`, `max/llm/client.py:34`.
"Got it, I'll answer this after the current one." · "I'm going in circles, so I stopped. Could you ask in another
way?" · "This is taking too long, so I stopped. Nothing else was posted. Please try again in a minute." · "Something
went wrong, so I stopped. Nothing else was posted. Please try again." · "I've reached today's AI budget, so I can't
answer right now. The team lead can raise it in the settings." · "My AI is paused right now (on the usage dashboard),
so I can't answer. Please ask again later." · "I ran out of steps before I could finish an answer. Could you ask a
narrower question (one topic, a time or a place)?" · "Sorry, I can't reach my AI model right now. Please try again in
a minute." · mail in a shared place: "Ask me in our chat — your mail is private." (`max/agent/mail_tools.py:32`) ·
any dead button: "That button doesn't do anything here."

---

## 2. Status texts (live progress), exactly

| Where | Text | Source |
|---|---|---|
| Working card, first | "Working on it: thinking…" | `service.py:128, 1080` |
| search | "Working on it: searching “{query ≤60}”…" (curly quotes) | `service.py:154-155` |
| read_thread / read_file | "reading a thread…" / "reading a file…" | `service.py:156` |
| query_sheet / calc | "working out numbers…" / "calculating…" | `service.py:156-157` |
| list_recent / list_people | "reading recent messages…" / "checking who is who…" | `service.py:157` |
| any other tool | "working…" | `service.py:158` |
| small line | "Step {n} of about {8}" | `cards.py:54` |
| after Continue | "Continued by {name}, {at}. Working on it…" | `cards.py:113` |
| wrap up | "{name} asked for what I have so far ({at}). Writing it up…" | `cards.py:118` |
| meeting card re-check | "Checking the calendars again…" | `agent/meeting_cards.py:517` |
| email | "Sending… approved by {name}, {at}" | `mail_cards.py:102-103` |
| summary short card | "Being made by {name}…" → "Made by {name}, see below." | `call_cards.py:112-113` |
| brief pill | "Starts in {N} min" → "Started · Join now" → "Ended" | `brief_cards.py:254-259` |
| catch-up busy | "Your summary is on its way." | `catch_up.py:61` |
| call page | "Asking Max to join…"; pill "Recording · Max is listening" / "Max is paused" | `CallScreen.tsx:504, 551` |

---

## 3. Meeting / call experience

| # | Moment | What really appears (exact) | Source |
|---|---|---|---|
| 3.1 | Join | Lobby: "Your mic is used in this call (you can mute it). Max listens when he joins; he keeps text only, never the audio." · **Join now**. Max's tile pops in with a wave; meeting chat gets the listening card (1.15) | `CallScreen.tsx:468-474`; `call_cards.py:26-33` |
| 3.2 | Top bar | Pill "Recording · Max is listening" (paused: "Max is paused"). **This wording is the simulator's**; in real Teams the recording sign and its words are Teams' own | `CallScreen.tsx:504` |
| 3.3 | Ask by voice | "Max, …" → face "heard" + chime, then thinking. Full answer in the meeting chat starting `🎤 _{name} asked in the call: "{q}"_`; then a short spoken line (≤35 words; longer → cut at a sentence or "The answer is in the chat.") | `service.py:97-103`; `limits.toml:191`; `skills/meeting_voice.md` |
| 3.4 | Slow answer | Max says "One moment." once after 2 s (`one_moment_s`) | `calls/service.py:92`; `limits.toml:201` |
| 3.5 | "Max, note that …" | Max says "Noted. It's in the chat to confirm." Card: "**📌 Decision said in the call**" · box with the **whole heard line in quotes** ("Max, note that Northwind keeps the old price.") · "— {Rachitaa}, {14:06} in the call" · speaker sees "Confirm to add it to the decisions log." + **Confirm** · **Edit** · **Dismiss**; others see "Waiting for {Rachitaa} to confirm." After Confirm: "**📌 Decision logged**" · {what} · "— …in the call" · "Logged by {name}, {at}". Dismiss: "Dismissed by {name}. Nothing was logged." Expired (120 min): "Expired, nothing was logged." | `notes.py:34-49`; `call_cards.py:56-84`; `limits.toml:207-208` |
| 3.6 | Barge-in | Someone talks ≥300 ms while Max speaks → he stops at once, face back to listening | `calls/service.py:337-340`; `limits.toml:196` |
| 3.7 | Pause | Anyone in the meeting: card button **Pause** or saying "Max, pause." / "Max, stop listening" (whole sentence). Card → paused view (1.15); chat note "Paused by {Rachitaa} (said in the call)." (click: "Paused by {Rachitaa}."). Face asleep; banner "**Max is paused** · nothing is heard" + "Resume on Max's card in the Chat". Nothing is heard (half sentences thrown away). No chime | `calls/service.py:628-662`; `called.py:45-56`; `CallScreen.tsx:517-518` |
| 3.8 | Resume | **Resume** button only (no voice resume); company people only ("Only people from the company in this meeting can resume me."). Note "Listening again ({Rachitaa} resumed)." Face stretches | `calls/service.py:94, 664-680` |
| 3.9 | "What did I miss?" | **Typed** in the meeting chat (or the 1:1) while the call runs; whole message must be "what did I miss" / "what have I missed" / "catch me up". Meeting chat: "I've sent you a summary privately." 1:1 gets: "What you missed in {Pricing weekly} so far:" then lines "- {14:01} {Prince}: {point}" (≤6 points, pause spans "- Paused 14:05-14:07 (by …)", "I was away …"). **No [n] sources.** Said aloud, Max only says "Type it in the chat and I'll send it to you privately." Limits: 3 per person per call | `catch_up.py:1-31, 52-71, 402-409`; `notes.py:42`; `limits.toml:212-220` |
| 3.10 | Call ends | Listening card → "The call ended." Summary waits `summary_wait_s` = 120 s for a rejoin | `call_cards.py:29, 38-39`; `limits.toml:223` |
| 3.11 | Summary card (Step 14) | Header bar "**{Pricing weekly}**" + tag "**AI summary**" · "{Wed 9 Dec} · {14:00–14:20} · {3} people" · recap (≤300 chars) · "✅ **Decided**" rows · "📌 **Next steps**" table **What / Who / By** (Who "not clear" in orange if unknown; By "–" if none) · "❓ **Still open**" · each row ends "{14:03} ▸" which opens the cited line ± 1 line inside the card (cited line bold) · foot "⏸ Paused 14:05-14:07 (nothing heard)", "Only the end of a long call was summarised, from {HH:MM}." · buttons **Save decisions** (only if something is decided and not saved) · **Forget a part**. Nothing decided at all: "No decisions, next steps or open questions were heard." | `call_cards.py:213-300`; `limits.toml:225-232` |
| 3.12 | Save decisions | Anyone invited or present. Card redraws with "✅ Saved by {Rachitaa} at {14:21} ({1} decision)" and the button is gone. Second click: "Saved by {name} at {at}." Outsiders: "Only people from this meeting can do this." | `call_cards.py:115, 277-285`; `summary_card.py:34-36, 197-237` |
| 3.13 | Forget a part | Panel: "Remove one line from the call text. Only its speaker or the organizer can." · dropdown "Which line?" listing **only lines cited by an item** ("{14:04} {Rachitaa}: {text}", ≤80 chars) · button **Forget**. The line is deleted everywhere; items with no cited line left disappear; card redraws. Others: "Only the speaker or the organizer can remove this line." | `call_cards.py:286-299`; `summary_card.py:38, 240-264` |
| 3.14 | Owners' tasks | Each next step with an owner → private card in the owner's 1:1 ("📋 Your tasks in "{Pricing weekly · 2026-12-09}"" …, 1.7) | `agent/plan_cards.py:504-548` |
| 3.15 | Short call | Fewer than 6 people's lines: short card "**{Pricing weekly}**" (small) + "This call was too short for a summary." + **Make one anyway** (anyone from the meeting). Other reasons: "Nothing was heard in this call." / "I was paused the whole call." (no button) / "I couldn't make the summary." or "Meeting help has reached today's limit." + **Try again**. Click → "Being made by {name}…" → new summary card below → "Made by {name}, see below." Second click: "Already being made." | `call_cards.py:104-113, 303-318`; `summary_card.py:37, 174-194`; `limits.toml:224` |
| 3.16 | Kept | Call text kept 30 days (`transcript_days`), never the audio; after purge the card shows "Call text deleted after 30 days." and no buttons | `limits.toml:202`; `call_cards.py:115, 273-283` |

By voice Max **only answers** (read-only tools): no email, post, plan or reminder by voice (`max/agent/service.py:521-522, 225`).

---

## 4. Clip-by-clip check (31 clips)

Real? = does Max really do what the clip shows. "Plain swap" = the approved DESIGNED-only wording from the table in
`10-video-scripts.md` (Karthi said yes, 9 Dec): still listed so nobody mistakes it for product text.

| Clip | Script shows | Real? | Exact real texts / buttons | Mismatches (correct real words) |
|---|---|---|---|---|
| **M1** REAL | Spoken question, chat answer with source, spoken line, pill, 👋 card | **Yes** | `🎤 _Rachitaa asked in the call: "…"_` + answer [1]; "👋 I'm listening in this call. Say "Max" to ask me something. I keep the text for 30 days, never the audio." [Pause] | Pill text "Recording · Max is listening" is the **simulator's** wording, not real Teams'; the caption "Everyone sees that Max is listening" is fine, don't claim Teams shows these words. Answer and spoken line are AI words (check each take) |
| **M2** | Max stops when Rachitaa talks | **Yes** | — (stop is silent) | Flat sound-wave = clip device. Barge-in only after ~300 ms of talking (`limits.toml:196`) |
| **M4** REAL | "Max, pause." → asleep → card → Resume | **Yes** | Card "Paused by Rachitaa (said in the call) at 14:08. Nothing is heard until Resume." [Resume]; chat note "Paused by Rachitaa (said in the call)."; banner "Max is paused · nothing is heard"; "Listening again (Rachitaa resumed)." | Script omits the chat note "Paused by Rachitaa (said in the call)." (it does appear). Resume: company people only |
| **M5** | Late joiner types "@Max what did I miss?"; private summary | **Partly** (built; `test_catch_up_e2e` last run failed, 8 Dec) | "I've sent you a summary privately." · 1:1: "What you missed in Pricing weekly so far:" / "- 14:01 Prince: …" | **Wrong format in script:** real header is "What you missed in Pricing weekly so far:" (no "(14:00-14:12)"), each line "- {HH:MM} {Name}: {point}", **no [1][2][3] sources**. Notes claim "typed or said aloud": said aloud only gets "Type it in the chat and I'll send it to you privately." |
| **M6** | Summary card, time link, Save, owner confirms task | **Partly** (Step 14 uncommitted; `test_summary_after_call_e2e` failed 8 Dec) | Header "Pricing weekly" + "AI summary"; "Wed 9 Dec · 14:00–14:20 · 3 people"; ✅ Decided / 📌 Next steps (What·Who·By) / ❓ Still open; "14:03 ▸"; [Save decisions] [Forget a part]; "✅ Saved by Rachitaa at 14:21 (1 decision)"; 1:1 "📋 Your tasks in "Pricing weekly · 2026-12-09"" + "Prince's plan in Pricing weekly." + "• **Send Northwind the quote** · Rachitaa · due Fri 11 Dec · not confirmed yet" + "Please confirm or change the date." [Change date] [Not mine] [OK, they're mine] → "Thanks, confirmed." | Saved line ends "**(1 decision)**". Task card title has the **ISO date** "· 2026-12-09". Time link opens **3 lines** (one before, cited bold, one after), not one. Next steps show as a What/Who/By table, not "task · name · date" lines. "Written by Max" / "Remove a line" = plain swaps for "AI summary" / "Forget a part". Plan-owner name assumes Prince organizes Pricing weekly |
| **M7** | Remove own line; short call + Make one anyway | **Partly** (Step 14, see M6) | Panel "Remove one line from the call text. Only its speaker or the organizer can." "Which line?" [Forget]; short: "Pricing weekly" / "This call was too short for a summary." [Make one anyway] → "Being made by Rachitaa…" → "Made by Rachitaa, see below." | Button inside the panel is **"Forget"**, not "Remove". Only lines **cited by an item** are in the list. "The card redraws without it" only if that line was the item's only cite. Threshold is **fewer than 6 people's lines**, not "a 2-minute call" (time doesn't count) |
| **C1** REAL | Channel question, Working card, answer, popover, Open | **Yes** | "Working on it: searching “Northwind delivery”…" + "Step 1 of about 8"; popover title "Sales > Big accounts: thread started by Omar … on 2026-11-24", quote, chips "Sales > Big accounts" · "Tue 24 Nov 2026", [Open] | Popover is not "Omar · Big accounts · Tue 24 Nov": real title/chips as left. First status may be "Working on it: thinking…" |
| **C3** | Photo, slide chart, sheet answers | **Yes** (reading tested) | File source titles "{file} › slide 3", "{file} › sheet Stock, rows a-b" | Real separator is "›", e.g. "Launch plan.pptx › slide 3", "Stock plan.xlsx › sheet Stock" (not " · "). Answers AI words |
| **C14** REAL | "I couldn't find…" in 1:1 | **Yes** | AI words; rule: starts with 🔍 | Expect "🔍 I couldn't find …" (prompt: not-found starts with 🔍, `max.md:55`); script line lacks 🔍 |
| **C6** | Follow-up without @Max; quiet when Prince writes | **Yes** | — | Follow-up allowed only within 10 min and only the same person; a cheap AI check decides (unsure = quiet) (`followups.py:1-12`) |
| **C12** | "Catch me up on New models since last week" in 1:1 | **Yes** | "Working on it: reading recent messages…" (card only after 5 s in a 1:1) | Bullets are AI words; no browser e2e |
| **C13** | Find the launch deck; Knowledge tab search | **Yes** | Popover title = file name (+ "› slide n" if a slide is cited), chips place + day, [Open] | Draw the Max app without the mock-up pages (Home, Health, Costs, My settings) |
| **C8** | Memory card, Delete, learning switch | **Yes** | Title "What I know about you (work only)"; rows "as of 2026-12-02 · from Prince in Product Planning > New models"; [Correct] [Delete]; "Deleted. I won't learn it again unless you say it yourself."; "Learning facts about you: **on**"; [Turn learning off] [Delete everything about me] | Row source line format is "as of {YYYY-MM-DD} · from {who} in {place}", not "date · source". Subtitle and "Max learns work facts…: on" + nightly help line are plain swaps; **the nightly help line does not exist on the card** (approved swap, but no product text says it) |
| **C15** | Private 1:1 fact stays private; Prince can't find it; cost page | **Partly** | Prince: AI "couldn't find" (🔍) | "Got it. I'll keep that between us." is AI words (not a fixed text). **The "cost page" a team lead sees in Teams does not exist:** Max app "Costs" is a mock-up (`MaxApp.tsx:1-2`); the real cost view is the developer AI-usage web page (`ai_usage/dashboard.html`, shows model names, "Latest calls"). It stores no questions or names (true), but don't show it as a Teams team-lead screen |
| **C7** | 👍 (no dialog), 👎 + reason + switch, Prince accepts, thanks | **Partly** | Form "What went wrong?" + switch "Max should do this differently next time" + [Submit]; Prince's card "📌 New lesson for Max" / "From Rachitaa's 👎 on Wed 09 Dec: "Say the old date too, people still use it"" / lesson / "Only Prince can accept it. Lessons never change approvals or privacy." [Accept] [Edit] [Reject] → "✅ Lesson active"; Rachitaa: "Thanks for your feedback: Prince accepted it as a lesson I now follow here: "{lesson}"" | **👍 also opens a dialog** ("What did you like?", optional): "no dialog" is wrong. Prince's card **shows Rachitaa's name and her reason** (worth knowing for privacy captions). Thanks message ends with the lesson in quotes. Lesson wording is AI ("When …, … (because …)") |
| **C10** | Delete and edit reach Max | **Yes** | Teams' own "This message has been deleted." / "(Edited)" | Answers AI words; Kestrel post owner changed (approved) |
| **W1** | Proposal flick, list card, Done → 1 of 3, Plans tab | **Partly** | "⚠️ Make the plan "Launch to-dos" in Product Planning > New models?" [Approve all] [Deny] → "✅ Plan "Launch to-dos": 3 tasks"; card "📅 Launch to-dos" / "0 of 3 done · owner Rachitaa" / "• **Send Northwind the new launch date** · Rachitaa · due Fri 11 Dec"; [Done] [New date] [Blocked] | After Done the item **leaves the list** and "**+ 1 done**" appears (no ticked row). Prince's row shows " · not confirmed yet" until he confirms. Rows read "due Fri 11 Dec". "Cancel" = plain swap for Deny |
| **W4** | Voice note → confirm; typed decision; "what have we decided?" | **Partly** | Max: "Noted. It's in the chat to confirm."; card "📌 Decision said in the call" + quoted line + "— Rachitaa, 14:06 in the call" [Confirm] [Edit] [Dismiss] → "📌 Decision logged" + "Logged by Rachitaa, 14:06"; typed: "📌 Recorded as a decision: … (said by Rachitaa, Wed 09 Dec 2026)." | Card shows the **whole heard line in quotes** ("Max, note that Northwind keeps the old price."), not just "Northwind keeps the old price". Signature line ends "**in the call**". Hover on a call decision: chip "said in the call Pricing we…" (cut at 28 chars), **no Open**, not "said in the call · Rachitaa · 14:06" |
| **W5** | Monday digest | **Yes** | "🗓️ Weekly digest · Product Planning" / "week of Mon 14 Dec · 1 decided · 1 done · 0 late · 3 coming up" | Count line always includes "**0 late**"; lines start "- " and add the plan in brackets: "**Sign off the launch deck** (Launch to-dos) · due Tue 15 Dec"; meeting line "🗓️ **Planning monthly review** · Tue 15 Dec 15:00" (only if everyone in the channel is invited) |
| **W3** | Kind private nudge, Done, list updates, "Turn off" | **Yes** | One bold line: "You're getting this because you own this task in a team plan. Just a friendly heads-up, no pressure."; "• **Finish the launch post** (Launch to-dos) · due tomorrow (Thu 17 Dec)"; [Done] [New date] [Blocked]; help line; [Stop these] → after Done "✅ **Finish the launch post** (Launch to-dos) · done, thanks!" | The two sentences are **one line, "You're getting this…" first**. Done line includes "(Launch to-dos)". "Turn off these reminders" = plain swap for "Stop these" |
| **W2** | Reminder set, arrives, Later, weekly | **Yes** | Delivered "⏰ Reminder: call Hannah about the delivery date" [Later → In 1 hour / Tomorrow 09:00] → "⏰ Moved to Today 10:00 ({City}) by Rachitaa."; weekly adds "Repeats every Mon at 09:00." | Read-back is AI words from "Reminder #N set: Tomorrow 09:00 ({City}), **in our 1:1 chat**: “…”" (not "for you"). Weekly wording "every Mon at 09:00" |
| **E3** | Follow-up email from the meeting chat, Edit, send, inbox | **Partly** (built from tested parts; **this flow untested**; needs Step 14 Save) | "⚠️ Send this email?" / "Rachitaa asked me to email Prince, Karthi. It goes out in Rachitaa's name, from their mailbox." / From·To·Cc·Subject / body + "— Written with Max" / [Approve and send] [Edit] [Deny]; Edit → [Check the new copy] [Cancel] + "⚠️ This is the new copy, exactly as it will be sent. Check it, then press Approve and send." → "✅ Handed to Outlook · approved by Rachitaa, 14:24" / "Sent from Rachitaa's mailbox · a copy is in their Sent Items" | "Sent" = plain swap for "Handed to Outlook". The new-copy warning line appears after Check (script doesn't show it). Foot "only people inside the company". Draft is AI words |
| **E4** | Own email in 1:1; hidden instruction ignored | **Yes** (real-AI test) | AI answer; in a channel: "Ask me in our chat — your mail is private." | Header "Rachitaa · private chat with Max" and the "ignored" strike-through are clip devices. Newest 5 emails only (`limits.toml:151-152`) |
| **E2** | Book card with 3 times, booked, calendar | **Yes** | "📅 Book this meeting?" / "Rachitaa asked me to set this up. The invite goes out from Rachitaa's calendar, with a Teams link." / Who · **Topic** · Length "30 min" / Agenda / "Pick a time" 1-3 + time buttons / [Other time] [Deny] → "✅ Meeting booked" / When · Who · Topic / "Booked after Rachitaa's OK, 10:12 · invites sent from Rachitaa's calendar" [Join meeting] | Card has no "Teams meeting" fact; it has **Topic** and a numbered **Pick a time** list above the buttons. Max's reply is AI words ("Booked (approved by Rachitaa)…" is the tool text, not a fixed message). Invite body "Set up with Max for Rachitaa." "Cancel" = plain swap for Deny |
| **M9** | Brief 15 min before | **Partly** | "📅 Pricing weekly · 14:00 {zone}" + "Starts in **15 min**"; Agenda / Decided lately "📌 … · Wed 2 Dec" / Related files "📄 … · changed …"; foot "You get this because you're invited · only from places everyone in this chat may see"; [Join meeting] | "Decided lately" shows **only logged decisions** (log starts empty; the 2 Dec price decision must be logged first). Agenda only if the invite has one. "Join now" is the pill text; the button is **Join meeting** |
| **C4** | Working card + Stop, Continue card | **Partly** | "Working on it: searching “Northwind promises”…" [Stop]; "⚠️ This is bigger than expected" / "Done so far: searched 3 times, read 5 threads" / "To finish: about 8 more steps, ~60 s, ~$0.02 (…)" / "Only Rachitaa can choose · open until …" [Continue] [Stop here, post what you have] | **"To finish" line is numbers and money**, not "read the last threads and the order sheet" (that text could only appear in brackets as the model's reason). Card appears after 5 s in a 1:1. "This will take a bit longer. Keep going?" = plain swap |
| **C2** | Same question, two answers | **Yes** (tested, 0 leaks) | AI words | Rachitaa's answer would start "🔍 I couldn't find …" |
| **C11** REAL | Post in Sales > General after approval | **Yes** | "⚠️ Post this in Sales > General?" / "Rachitaa asked me to post this." / box / "Only Rachitaa can approve · open until …" [Approve and post] [Edit] [Deny] → "✅ Posted in Sales > General" / text / "Approved by Rachitaa, 10:15"; post ends "_Posted by Max for Rachitaa._" | After-approval card is **three lines**, not one line with "·" |
| **L1** | Six setup screens | **Yes** | Steps "Departments and chats" · "Approvals" · "Working hours" · "Limits" · "Style" · "Review"; choices "The person who asked" / "The team lead" / "Either of them"; fixed rows "Emails go out in the asker's name", "Meetings are booked in the asker's name" | Choice labels are full words (not "asker · lead · either"). Limit label is "Daily AI budget" ($ / day) — "Daily spending limit" is a plain swap. Admins only |
| **L2** | Cost per day, limit, Pause, "model chosen by company" | **Partly** | Real page "AI usage": "Cost today", "Requests today", "Forecast end of today", "Forecast this month", "Daily budget", "Today by feature", [Pause AI calls] | This is the **developer AI-usage web page, not a Teams screen**; the Teams "Costs" page is a mock-up. "AI model: chosen by your company" line **does not exist** anywhere (approved as a drawn summary; it is not product text) |
| **B1** | Max's face and moods | **Yes** | — | Moods real (`CallScreen.tsx:537`, avatar) |

---

## 5. Not built / not to show

| Item | Where it shows up | Status |
|---|---|---|
| **Step 14 summary after the call** (summary card, Save decisions, owners' task cards from a call, Forget a part, Make one anyway) | M6, M7, E3 (and M9/W4 indirectly) | Code uncommitted on branch `step-14`; plan "waiting for Karthi's OK"; `test_summary_after_call_e2e` failed on the last local run, 8 Dec (`docs/plans/step-14.md:3`, `06-capture-list.md:13-16, 41-43`). Produce only after the tests pass |
| "What did I miss?" | M5 | Built and tested in 13b, but `test_catch_up_e2e` failed on the 8 Dec run (`06-capture-list.md:38`) |
| Follow-up email from a call (E3 exact flow) | E3 | No test for this flow; needs one real rehearsal |
| A Teams "cost page" for team leads; Max app Home, Health, Costs, My settings | C15, L2 | Mock-ups (`teams_sim/web/src/MaxApp.tsx:1-2`) |
| "AI model: chosen by your company" line | L2 | Not in the product |
| Nightly-learning help line on the memory card | C8 | Not in the product (approved drawn text) |
| Plans Board / Timeline | W1 (if drawn) | Mock-up; only the List view is real (`ChannelTabs.tsx:1-3`) |
| Checklist on the Working card | C4 (if drawn) | Built but off by default (`limits.toml:71-72`) |
| "What did I miss?" by voice | M5 notes | Not built on purpose: voice only points to the chat (`notes.py:42`) |
| Email / post / plan / reminder by voice | E3, W4 | Not possible: voice answers only (`service.py:521-522`) |
| Resume by voice | M4 | Not built: Resume is the card button only (`limits.toml:203`) |
| "Runs" page (who asked what) | C15 claims | Not built (keep admin-only if ever built) |
| Real Teams: recording banner wording, phone app, per-person email sign-in, guests | M1, E4, FAQ | Simulator only / planned |
| Personal "email reading" switch | E4 | Not built |
| Sources in the catch-up | M5 | Not built: lines carry time + speaker only |
