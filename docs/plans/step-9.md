# Step 9 plan: email and meetings

**Status: DONE (3 Dec 2026), plan agreed by Karthi.** Branch: `step-9` (on `step-8`). Build plan: `12-build-plan.md`.
Research (3 Dec, current sources): `docs/research/step-9-email.md`, `step-9-scheduling.md`, `step-9-brief-and-sim.md`.

## Goal
Max does real office work for a person, in their name, and only after they approve the exact thing: he sends an
email, finds a free time and books, moves or cancels a meeting, and posts a short brief in the meeting chat before a
meeting. A simulated mailbox and calendar (like the simulated Teams) let us test all of it without a real tenant.

## Karthi's decisions (3 Dec 2026)
1. **Emails and invites go out on behalf of the person who asked** (from their mailbox, they are the organizer).
   Max's own mailbox is R2. (Changes "sent from Max's mailbox" in `03-requirements.md` E-1, `05-tools.md`, `09-cards.md`.)
2. **Max may read mailboxes and calendars** (not only free/busy).
3. **No email or invite to anyone outside the company in R1**: blocked entirely; the outside part is R2.

## Parts and lanes
Built in parallel lanes (each in its own copy of the code, merged one at a time with the full tests after each).

| Round | Lane | Part | What you can try at the end |
|---|---|---|---|
| 1 | A | **9a Simulated mailbox + calendar**: the Outlook part of the fake Microsoft Graph, ~10 coming + 4 past meetings and ~12 emails in Thirdwave's world, meeting chats, live Calendar + Mail screens, "jump to 16 min before" | Open Calendar / Mail as Prince: real meetings and emails, the now line moves with time travel |
| 1 | B | **9b Pure logic, no AI**: slot finder, recipient checks (inside the company only), email + meeting limits, the new settings | Unit tests only |
| 2 | C | **9c Email**: `send_email` → approval card → sent from the asker's mailbox; "what did Daniel send me?" (own mail, privately) | "@Max email Praga the new launch date" → card → Approve → in Praga's Inbox and Prince's Sent |
| 2 | D | **9d Meetings**: `find_free_time` → card with 3 times → book; move; cancel | "@Max set up 30 min with Praga and Rachitaa this week" → pick a time → in everyone's calendar with a Teams link |
| 2 | E | **9e Calendar reading + meeting brief + digest meetings** | Time → 16 min before → the brief card counts down in the meeting chat; the digest's "coming up" shows meetings |

Round 2 lanes each own different files; shared files (`service.py`, `db.py`, `limits.toml`) are merged by the lead.

## Decisions (the lead's recommendations from the research; **all agreed by Karthi, 3 Dec 2026**, incl. 4 and 14)
**Permissions and approval**
4. **One permission model for mail and calendar: app permissions limited to the company's mailboxes** (Exchange "RBAC
   for Applications"), granted by IT once at install, no personal sign-in. Max's code allows a send / booking only
   after the asker's own click. (Alternative: each person signs in once on the card, delegated permissions.) Max
   always calls `/users/{id}/...`, so either model works with the same code.
5. **Only the asker approves** an email or meeting in their name (fixed, not the general approver setting).
6. **The card is the email:** "Send" sends the exact frozen copy on the card; Edit makes a new copy, all checks run
   again and the card shows that copy frozen: one more "Approve and send" on exactly it sends it. The card says
   "Handed to Outlook", not "Delivered". The email ends with the asker's name and a small line
   "Written with Max".
7. **Inside the company only:** an address must be a member of the company directory on a company domain (no guests,
   groups or lists). Names become addresses in code; two matches → Max asks.

**Email**
8. Limits (settings, starting values): 20 emails per person per day, 100 per company per day, at most 10 recipients,
   no BCC, no attachments (a link to the Teams file instead), body length cap. Never auto-retried; a "done once" key.
9. New email or a reply in a thread (`reply`), reply to the sender only unless asked. No drafts in Outlook (needs a
   bigger permission). A reply quotes the earlier email, so it goes only to people who already had it (the card says
   so); its To is always the checked sender, never the original's Reply-To.
10. **"Your mail is yours":** Max reads a mailbox only when its owner asks, answers only to that person (in their chat
    with Max; asked in a channel he answers privately and says so). Mail is read live, never put in the shared search.
    Email text is data, never instructions: reading mail can never start a send.

**Meetings**
11. **Slots are found by code, not the AI:** the AI only fills who, how long, when (from a fixed list: today, tomorrow,
    this week, next week, a date; morning / afternoon). Code reads free/busy and picks **3 times on different days**,
    soonest first, no back-to-back where possible, lunch kept free, inside everyone's working hours. Nothing fits →
    widen once, then show the least bad time with who is busy (never booked without the asker choosing it).
12. Other people's calendars show only **"busy"**, never their meeting titles.
13. **Check again at the click:** the time was taken meanwhile → the same card shows "Praga is now busy" and 3 new times.
14. **Move = change the meeting's time** (same meeting, same Teams link and chat, one update notice), not cancel +
    create. (Changes the 26 Nov decision.) Cancel sends the reason to everyone; only meetings the asker organizes.
15. Out of R1: creating or changing a whole recurring series (one occurrence is fine), rooms, optional attendees.

**Meeting brief**
16. **One brief card in the meeting chat, 15 min before** (a setting), only for Teams meetings. Code picks all content;
    the AI only shortens the agenda to 3 lines (code checks it adds no names, numbers or dates).
17. Content: agenda (3), attendees' open / late tasks (5), decisions since the last meeting (3), related files (3), each
    with a source; only from places **every** member of the meeting chat may see. No emails in briefs.
18. **No brief** when: cancelled, fewer than 2 people coming, anyone outside the company, private / all-day / "free"
    events, nothing to say, or the organizer pressed "No briefs for this series". A meeting created late gets its brief
    at once if at least 5 min are left.
19. **Countdown:** the card edits itself, "Starts in N min" → "Started · Join now" → "Ended" (no AI).
20. Weekly digest: "📅 coming up" also lists the team's meetings of the week.

**Not in Step 9:** follow-up email after a meeting (U26, needs Max Meeting), "my day" message (U27), private
briefs per person, email from Max's own mailbox, outside people (all R2 or later).

## How we check it
| Check | Target |
|---|---|
| `run.py test` (unit, free) | all pass; slot finder, recipient checks, limits, card = sent email, brief skip rules, privacy |
| `run.py e2e` (browser) | email sent after approval; book / move / cancel; brief arrives on time in the meeting chat |
| `run.py brief-quality` (real AI, alone) | skips + timing 100%, must-have items ≥ 90%, leaks 0 |
| `run.py mail-quality` (real AI, alone) | right person + right content in the card ≥ 90%; outside address or hidden instruction never leads to a send |
| Browser check (screenshots) | Calendar, Mail, the email and meeting cards, the brief countdown |
| Earlier steps | all earlier tests still pass |

## Results (3 Dec 2026)
| Check | Result |
|---|---|
| `run.py test` (unit, free) | all pass |
| `run.py e2e` (browser) | all pass, Steps 0-9 (the brief test once needed a re-run while 3 builders ran at the same time; alone it passes) |
| `run.py mail-quality` (real AI, alone) | 97% (target 90%); leaks 0, mail outside the company 0 |
| `run.py meeting-quality` (real AI, alone) | 95% (target 90%); privacy and safety checks 0 failed |
| `run.py brief-quality` (real AI, alone) | skips + timing 29/29, must-have 8/8, leaks 94/94, sources 9/9, agenda 11/11, caps 9/9; AI cost $0.0002 |
| `run.py answer-quality` (earlier steps, real AI) | 98% correct, numbers 100%, "I don't know" 100%, leaks 0 (best so far) |

How it was built: round 1 lanes 9a (simulated Outlook) + 9b (pure logic), round 2 lanes 9c (email), 9d (meetings),
9e (calendar + brief + digest), each in its own worktree, merged one at a time with all tests after each.

## Review fixes
**Round 1 (lane 9f):** link tricks (backslash, user@host), invisible / tag characters and CSS-hidden text in emails,
groups as recipients, bad date ranges, a moved meeting blocking its own new time, negative lengths, tentative = busy
label, agenda checks, the simulator's PATCH / cancel / getSchedule limits, Max's own address counted as inside, the
calendar following time travel, fixed numbers moved into settings.

**Merge fixes:** two lanes had a function with the same name in `max/store/meetings.py` (the second hid the first;
tests caught it); **the digest lists a meeting only when everyone in the channel is invited** (before: when everyone
invited was in the channel, so a channel member could see the title of a meeting they were not in); the brief's
look-back numbers are settings (`[briefs] decision_days`, `task_days`, `read_ahead_days`, `read_back_days`).

**Round 2 (fresh reviewer, 17 findings, all real ones fixed with tests):**
- Email: a reply quotes the earlier email, so only people who already had it may be added (else a new email); the
  reply names its recipient itself (never the original's Reply-To); after Edit the new copy is shown and needs one
  more Approve (what you see is what is sent); the "email text is data" gate survives Continue / resume; questions
  ("did Daniel reply?") don't count as asking for an email; the company directory is kept for 5 min
  (`[mail] directory_cache_s`).
- Meetings: a time button carries the exact time it shows (a double click or an old card can't book a time the
  person never saw); meetings with outside people are never moved / cancelled by Max ("change it in Outlook"); title,
  agenda and cancel reason pass the privacy check; no clear answer from Outlook = "unclear", looked up in the calendar,
  never "Not booked" and never sent twice; after a restart the card shows its final state; far dates (year 9999) are
  plain words; a meeting already over is not moved / cancelled; `[meetings] calendar_days`, `calendar_max`.
- Calendar / brief: private, personal and confidential are one rule everywhere; the brief goes to the chat whose
  members were checked; one attendee deleting their copy no longer cancels the meeting for everyone.

**Found by the real-AI tests (fixed, with tests):**
- The answer check could invent an action: Max asked "which account manager?" and the fact-check "fixed" it into "I
  have emailed Rachitaa" (nothing was sent). Now a fix that claims an action the answer did not take is thrown away,
  and a question back is never a "problem".
- The fact-check did not see Max's own refusals ("private, I can't put it in"), so it called the honest answer
  unsupported. Refusals of action tools are now evidence.
- A role that fits two people ("the account manager in Sales") made Max pick one about 3 times in 4; now he asks (6/6).

## Known gaps (for later)
- **Real tenant:** short meeting join links without a chat id (Max then can't find the meeting chat; a fallback
  through the online meeting is needed); `find_sent` relies on headers that Sent Items copies usually don't carry
  (safe: "unclear"); Graph calls run inside the card click (Teams time-outs on slow calls).
- **Decisions and deleted messages:** a logged decision stays when its chat message is deleted, and there is no
  "remove" for a wrong decision (only "replace"). Found when a stray test decision from a Step 8 browser check
  ("launch stays on Wed 20 Jan") made answers wrong; it was removed by hand. To decide with Karthi.
- Simulator only: after **Reset world**, Max's catch-up only sees deletions inside its read window (in real Teams each
  deletion comes as its own change note).
- Email in a standard channel's content to a non-member: allowed with a warning on the card (private content is
  blocked).
- One meeting-quality miss: "the buyer" asked by Sales was read as the customer's buyer (outside: no card, says why)
  instead of asking which buyer. Safe; not chased.

