# Step 8 research: decisions log, tasks and the living plan card (8b + 8c)

Date: 2 Dec 2026. Lane: **8b decisions log**, **8c tasks + living plan card** (and whether the Plans tab is in Step 8).
Checked against the agreed design: `03-requirements.md` §4.2 A-3 and §4.4 P-1…P-3, `05-tools.md` Parts 2-3,
`09-cards.md` Parts 2-4, `02-use-cases.md` §11, `10-skill-files.md`, `13-ui-design.md` Part 3 #10, `06-memory.md`,
`step-7.md`, `world/facts.yaml`, `max/teams/cards.py`, `max/store/cards.py`, `max/agent/service.py`.

## 1. The answer in short

| Question | Answer |
|---|---|
| Does the agreed design hold? | **Mostly yes.** Max's DB as the one source of truth, `replaces` for decisions, a batch approval and owner confirm, one living card per plan, buttons only for each owner: all match what the market and Microsoft's docs show. |
| Biggest change | **Decisions log: explicit capture only** (asked for, or said to Max), never filled automatically from thread summaries. Max *offers* to log a decision only inside a reply he is already giving. |
| Second change | **Owner confirm gets lighter:** tasks go into the plan right after the batch approval, marked "not confirmed yet"; silence for 1 working day counts as OK (setting). It is skipped when the owner approved the batch or offered the task themselves. |
| Where tasks come from in R1 | **One path: "@Max make a plan from this"** (a thread, a chat, or a file the person names). Thread-memory action items and spreadsheets are *inputs* to that request, never automatic task sources. |
| Plans tab in Step 8? | **Yes, but small:** the List view only, read-only, served by Max (same pattern as the Knowledge page). Board and Timeline views later. |
| Card limits | Bot message limit is **40 KB** (28 KB is for incoming webhooks); `refresh.userIds` max **60**; per-thread rate limits mean card updates must be grouped. Card shows ≤ 8 open items; bigger plans point to the tab. |

## 2. How others capture decisions and action items (2025-2026)

| Product | Decisions | Action items / tasks | Confirm / correct | Source |
|---|---|---|---|---|
| **Teams Copilot recap** | In AI notes | "Suggested action items"; Planner task creation rolling out (Sep 2026); "capture action items" into Planner still "coming soon" | Read only; users report "Add to To Do" missing on action items | [Teams blog, Aug 2026](https://techcommunity.microsoft.com/t5/microsoft-teams-blog/turn-meetings-into-momentum-with-microsoft-365-copilot/ba-p/4545675), [Planner deck 2026](https://adoption.microsoft.com/files/microsoft-365-community-conference/2026/pdf/MS13%20-%20Planner,%20Copilot%20and%20Agents_%20AI%20Assisted%20Projects%20with%20Work%20IQ.pdf), [Tech Community](https://techcommunity.microsoft.com/discussions/microsoft-365/how-to-integrate-tasks-from-teams-copilot-to-to-do-list/4449821) |
| **Facilitator** | Recaps "decisions made and open questions" mid-meeting and at the end | Planner task tracking is **still preview** (Nov 2026) | Notes anyone can edit; "participants remain responsible for reviewing generated notes, decisions, and action items". **Not supported in 1:1 or group chats** | [Admin doc, Nov 2026](https://learn.microsoft.com/microsoftteams/facilitator-teams), [Training](https://learn.microsoft.com/en-us/training/modules/facilitator-in-microsoft-teams/2-facilitator-overview) |
| **Asana AI Meetings** | Links discussion to work | "Suggested tasks, each with a suggested assignee" | Attendees "accept them one at a time or all at once" | [Asana](https://asana.com/inside-asana/introducing-ai-meetings-and-tables.md) |
| **Slack huddle notes / Slackbot** | Topics + action items in a canvas | Can surface tasks from conversations | Canvas is editable; Slack calls Slackbot "not a precise search engine" | [Slack help](https://slack.com/help/articles/31377193680019-Use-AI-to-take-huddle-notes-in-Slack), [Slack AI task guide](https://slack.com/blog/productivity/ai-task-automation-guide) |
| **Slack decision apps** (Decision, Simple Decisions, TrailMark, DecisionIQ) | **Explicit**: `/decision`, an emoji tap, or "detect decision language and ask for confirmation before logging" | Owner + deadline on the decision | The person who logs it is the check | [Decision app](https://slack.com/marketplace/A09CEEHQR9D), [Simple Decisions](https://www.producthunt.com/p/simple-poll/simple-decisions-for-slack), [TrailMark](https://www.producthunt.com/p/trailmark/trailmark-2), [DecisionIQ](https://devpost.com/software/decisioniq-ai-decision-capture-for-slack) |
| **Linear agent (Slack, Teams)** | n/a | "@Linear" turns a thread into an issue; manual path via message menu | Issue stays synced with the thread | [Linear changelog](https://linear.app/changelog/2025-10-23-linear-agent-for-slack), [Linear for Teams, Apr 2026](https://linear.app/changelog/2026-04-16-linear-for-microsoft-teams) |
| **Notion AI meeting notes** | In summary | Agent assigns owners, priority, dates into a Tasks database | Community templates add "post to Slack for approval before creating" | [Notion help](https://www.notion.com/help/guides/preserve-perfect-meeting-memory-with-ai-meeting-notes) |
| **Otter / Fathom / Fireflies / Read.ai** | "Key decisions" in summary | Action items with owners, synced to tools | Edit in the app | reviews below |

**Measured problems (honest note: no solid public benchmark exists; these are reviews and small tests):**
- Wrong owners and invented items are the most named errors: Otter users see "tasks assigned to the wrong person or
  important decisions credited to someone else" ([eesel review](https://www.eesel.ai/blog/otter-ai-reviews)); one
  tester still cleaned up ~30% of Fathom's action items ([dev.to test](https://dev.to/faiso0ole/i-spent-3-weeks-testing-ai-note-taking-tools-so-you-dont-have-to-1icc));
  blog tests report a "maybe next quarter" turned into a firm, dated commitment and invented deadlines
  ([example](https://www.lilachbullock.com/ai-meeting-notetaker-problem/); anecdotal).
- Implied tasks, missing owners and guessed deadlines are where errors rise ([Granola](https://www.granola.ai/blog/meeting-action-items-ai-extraction)).
- Following how a decision **changes** is hard: on a 2026 benchmark the best system recovered only ~21% of full
  decision chains across speakers ([DecisionTraceBench, Oct 2026](https://arxiv.org/abs/2610.34746); spoken finance
  talk, so a loose fit). LLMs catch explicit decision factors but miss implicit ones in group chats
  ([Lim et al. 2026](https://arxiv.org/abs/2601.05582v1)).
- **Our own data agrees:** Step 7 summaries left out a reversed decision in about 3 of 10 runs (S04).

**Reversed decisions, best practice (decision records):** never edit an old decision; mark it "superseded", link old
↔ new, keep both in history ([Fowler](https://www.martinfowler.com/bliki/ArchitectureDecisionRecord.html),
[AWS guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/best-practices.html)).
This is exactly our agreed `replaces`.

**Gap we fill:** Facilitator does not work in chats or channels, and decisions stay per meeting. A cited decisions
log across threads is still rare (matches `competitors-meetings.md`).

## 3. Decisions log (8b): explicit vs automatic

| | Explicit only (asked / said to Max) | Automatic from thread summaries |
|---|---|---|
| Wrong entries | Very few: a person chose to log it | Real risk: wrong decider, "maybe" read as decided, reversal missed (3/10 in our test) |
| Trust | High; "Recorded as a decision" + Undo gives a quick check | One wrong "decision" in a weekly digest hurts trust in the whole log |
| Coverage | Sparse at first | Full, but needs review work by someone |
| Cost | ~0 (inside the run) | One more AI pass per summary update + a review card |
| Market | Slack decision apps, ADRs | Meeting tools, always with "please review" |

**Recommendation: explicit capture, plus a soft offer.**
1. `record_decision` runs only when someone asks ("@Max log this as a decision") or says a decision **to Max**
   ("@Max we decided: +5% from 1 Jan").
2. **Offer, don't log:** when Max is already replying (a catch-up, an answer) and sees a clear decision in that
   thread that is not in the log, he adds one line: "This looks like a decision. Log it?" with a **Log it** button
   for the people in that conversation. No extra messages, no cutting in.
3. **Code guards (reuse Step 7's):** the quote must be in a real human message in that place; code sets
   `decided_by` and the date from that message, never the AI; the decision gets that place's audience (a Budget
   decision never shows in a public answer).
4. **Reversals by code, not by memory:** before saving, code looks up active decisions on the same topic and shows
   them to the AI; if it sets `replaces`, the old one becomes "replaced" with a link both ways, and the
   confirmation says so: "📌 Recorded: launch on 7 Jan. **Replaces** 'launch on 2 Jan' (12 Nov)." People see the
   reversal and can Undo if it is wrong.
5. **Feed the summary back:** a logged reversal also closes the old line in that thread's summary (fixes the Step 7
   S04 gap where it matters most).
6. **"What have we decided about X?"** = the log first (newest active first, replaced ones shown as "changed on …"),
   then search for older talk, clearly marked "from chat, not in the log".
7. Undo/Edit: the person who logged it, the decider, or the team lead (setting); after that, "@Max that's wrong".

Thread summaries keep their Decisions section as memory for Max (as agreed); they just don't write the log.

## 4. Tasks (8c): batch approval, owner confirm, source of truth

**Is owner confirm used and liked?** Accept/decline exists in Outlook tasks and enterprise tools
([Outlook tasks](https://www.oreilly.com/library/view/office-2007-bible/9780470046913/9780470046913_ch30lev1sec9.html),
[Oracle](https://docs.oracle.com/cd/G18097_01/English/User_Guides/user_bp/73279.htm)); Asana users ask for it because
assignments get pushed on people ([Asana forum](https://community.asana.com/t/feature-request-request-a-task/2746)).
But one Asana team settled on "**accepted unless they push back by the next day**"
([Asana forum](https://forum.asana.com/t/assignment-and-due-date-etiquette/1900)): a hard "Accept" step leaves tasks
in limbo. Since wrong owners are the #1 AI error, the confirm is worth keeping, just lighter.

| Point | Agreed design | Recommendation |
|---|---|---|
| Who approves the batch | Meeting organizer | In chat R1 there is no organizer: **the person who asked**; they become plan owner by default (same as our default approver rule). Meetings (Step 9+) keep the organizer |
| Approval card | One card creates all tasks | Keep. Show each row (task · owner · due · source); **Edit** opens the same card with fields (pattern from Step 6); "Approve all". Max batch size = a setting (default 15) |
| Owner confirm | Accept → into plan | Tasks go **into the plan at approval**, marked "not confirmed". **One bundled private card per owner per batch** (not per task; fits the 3-messages-a-day limit): **OK** / Change date / Not mine. No answer in 1 working day (setting) = OK |
| Skip confirm when | n/a | The owner approved the batch, or the owner offered the task in their own words ("I'll send it Friday") |
| Not mine | Max asks the organizer | Ask the plan owner; the task shows "owner needed" on the card |
| Source of truth | Max's DB | **Keep.** Planner links are still preview/coming soon in Microsoft's own tools; one DB avoids two truths |

**New finding from the world:** Praga owns "Price list" in `Launch tasks.xlsx`, but he is **not a member of Product
Planning**, where the sheet (and a plan card in New models) lives. Cross-team owners are normal. Rule: an owner who
cannot see the plan's place gets their own tasks privately (only their task titles), updates them from that private
card, and the approval card warns: "Praga isn't in Product Planning: he'll get his task privately."

## 5. Living plan card: what Teams allows

| Limit | Fact | What it means for us |
|---|---|---|
| Message size | **40 KB for a bot message** (28 KB is incoming webhooks); over → 413 `MessageSizeTooBig`; counted as UTF-16 | Budget the card at ≤ 20 KB, checked by code; [format doc](https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format), [Q&A](https://learn.microsoft.com/en-us/answers/questions/5566078/why-am-i-getting-requestentitytoolarge-while-sendi) |
| Personal views | Max **60** userIds; Teams refreshes a personal view only if the last one is older than **a minute**; a message update refreshes both; opening the chat refreshes; client caches 50 personal cards per user | userIds = plan owner + task owners (rarely > 60). Don't rely on refresh for speed: the clicker gets the new card in the click answer, others on update. [User-specific views](https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/universal-actions-for-adaptive-cards/user-specific-views) |
| Rate limits | Per bot per conversation: 7 ops/1 s, 60/30 s, 1,800/hour; back off on 429 | **Group card updates** (e.g. at most one per plan per ~10 s, a setting). [Rate limits](https://learn.microsoft.com/en-us/microsoftteams/platform/bots/how-to/rate-limit) |
| Buttons | 1-3 primary actions advised, up to 6 | Per item, owners see **Done** + **New date / Blocked**; at most ~3 of their items with buttons on the card, the rest via the tab. [Card design](https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/design-effective-cards) |
| Scrolling away | "Once cards scroll out of view, they become less useful"; an edit doesn't move the message; **bots can't pin channel posts** (Graph pins chats only) | **One live copy:** "@Max plan status" or the digest posts a fresh card and turns the old one into "Moved: newest plan card ↓" (no stale buttons). [Pin API](https://learn.microsoft.com/en-us/answers/questions/2260081/pin-a-message-in-a-channel-in-ms-teams-using-ms-gr) |
| Card vs tab | Tabs fit "more content than can fit inside a card"; a card should be quick and actionable | Card: ≤ 8 open/late items (setting), done folded, "+ N more → Open plans tab". [Bots with tabs](https://learn.microsoft.com/bg-bg/microsoftteams/platform/resources/bot-v3/bots-with-tabs), [Tab design](https://learn.microsoft.com/en-us/microsoftteams/platform/tabs/design/tabs) |

**Card engine gap (our code):** `max/store/cards.py` `claim()` closes the **whole card** on the first click. That is
right for approvals but wrong for a plan card that lives for weeks. The plan card needs: card stays open; each click
has its own "done once" key (task + verb + plan version); a click on an old version gets "This plan changed, here's
the latest". The approval path in `service.py` holds one pending `post_message` only; `propose_tasks` needs a batch
kind and a recheck at Approve (owners still members, privacy).

## 6. Where tasks come from in R1

| Option | Good | Bad | Verdict |
|---|---|---|---|
| **"@Max make a plan from this"** (thread, chat or a named file) | Explicit, someone owns it, fits `plan.md` + plan-then-act mode, one approval card | Needs a person to ask | **Recommend** |
| Thread-memory action items, automatically | Free, already extracted with sources | Same precision problems as §2; often no owner or date; S05 shows they stay open after changes | Use as **input** to the request, not as a trigger |
| Spreadsheet (`Launch tasks.xlsx`) | Real teams keep task lists in Excel | **No due dates**, and it is a **stale snapshot** (trap T10: every task "Open"; newer messages say late/blocked); a sync would make two truths | Read **once, on request**, and reconcile with newer messages |

A strong first test from the world: in the New model sync chat, "@Max make a launch plan from the Launch tasks sheet and
this chat" → the card must show Price list (Praga) due {date:+2} and earlier late, GPU supplier decision **blocked**
(e306), owners from the sheet, and dates only where a message gives one ("no date" otherwise, never guessed).

## 7. Plans tab: in Step 8?

The card needs a place for "Open plans tab" and plans over 8 open items. The mock-up exists (`ChannelTabs.tsx`, static
data) and the Knowledge page shows the pattern: the simulator asks Max through `/api/max/*`, Max answers from his DB
with the privacy filter. **Recommend in Step 8 (small part 8d): List view, filters All / Late or blocked / Mine,
read-only** (changes happen on cards, so one place writes). Board and Timeline (agreed and liked) come in Step 11 or
right after R1. In a real tenant this becomes a channel tab served by Max (added once with the app install).

## 8. Compared with the agreed design

| Agreed | Holds? | Change |
|---|---|---|
| `record_decision` L2 + "Recorded as a decision" | Yes | Explicit only; offer inside Max's replies; code sets decider/date; shows what it replaces |
| `replaces?` | Yes (ADR practice) | Code finds candidates on the same topic; logged reversal closes the summary line |
| `list_decisions` | Yes | Log first, then marked search results; audience filter by code |
| `propose_tasks` L3, organizer approves | Yes | In chat: the requester approves; batch cap; cross-team owners warned |
| Accept / Change date / Not mine | Mostly | OK / Change date / Not mine, bundled per owner; silence = OK after 1 working day; skipped when not needed |
| Living plan card, buttons per owner | Yes | ≤ 20 KB, ≤ 8 items, grouped updates, one live copy; new per-task click model in the card engine |
| Plans tab (P-3) | Yes | Step 8: List view only; Board/Timeline later |
| Max's DB = source of truth, no Planner | Yes | Spreadsheets read once on request, never synced |

## 9. Open questions for Karthi (with my recommendation)

1. **Decisions log only explicit** (asked, or said to Max) plus a "Log it?" offer inside Max's own replies; never
   filled automatically from summaries? → **Yes.**
2. **Past decisions** (before Max arrived): one review card to the team lead at install, or just search? → **Just
   search for R1** (marked "from chat, not in the log"); a backfill card later if people miss it.
3. **Owner confirm:** tasks enter the plan at approval as "not confirmed", one bundled card per owner, silence = OK
   after 1 working day (setting), skipped for the approver and self-offered tasks? → **Yes.**
4. **Who approves a task batch in a chat** (no meeting organizer)? → **The person who asked; they own the plan.**
5. **Task source in R1:** only "@Max make a plan from this (thread / chat / file)"; action items and spreadsheets are
   inputs, never automatic? → **Yes.**
6. **Owners outside the plan's place** (Praga and the Product Planning plan): their tasks reach them privately, the
   approval card warns? → **Yes.**
7. **Plans tab in Step 8** as List view, read-only; Board/Timeline later? → **Yes.**
8. **Card size and freshness:** ≤ 8 open items (setting), "one live copy" re-post on "@Max plan status" and the digest?
   → **Yes.**
