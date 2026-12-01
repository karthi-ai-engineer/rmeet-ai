# Step 6 plan: cards work (Stop, approvals, Continue) + follow-ups without @Max

**Status: DONE (1 Dec 2026).** Plan approved by Karthi 30 Nov (all 3 questions: yes). Branch: `step-6` (on `step-5`). Build plan: `12-build-plan.md`.
Design (agreed): `09-cards.md` Parts 1-2 (card rules, run cards), `13-ui-design.md` Part 4 + Max chat element 5 (the
card look, already agreed 26 Nov: `pictures/ui-13-cards-run.png`, `ui-15-maxchat-5*.png`), `04-agent-design.md`
sections 3 + 11 (states, APPROVE / CONTINUE nodes, Stop), `05-tools.md` Part 3 (`post_message`, `ask_for_more_steps`),
`08-personality.md` Part 2 (follow-ups without @Max), `03-requirements.md` R-5, R-6, A-5.

## Goal
Max's cards really work, exactly as Teams does them: a click goes to Max and **the card updates in place for
everyone**; only the right person sees the buttons; the first click wins; cards expire. People can **Stop** Max,
**approve** an action before it happens, and say **Continue** when a task is bigger than its budget. And Max answers a
follow-up **without @Max**, but never cuts into people talking to each other.

## Two parts, each finished and tested before the next
| Part | What | Where |
|---|---|---|
| **6a The card engine + Stop + Continue** | Adaptive Cards 1.5 with Universal Actions (`Action.Execute` → Max; Max answers with the updated card; user-specific views through `refresh.userIds`; "done once" keys; expiry is a setting). **Working on it + Stop** (a task longer than ~5 s, a setting: progress updated in place, then the card turns into the answer itself; Stop = the asker or a team owner → "Stopped by Prince at 10:42. Nothing was posted or sent.", nothing more happens). **Continue?** when the budget is used up (or Max calls `ask_for_more_steps`): done so far + what is left (steps, time, cost) → Continue (budget refilled, the run goes on) / "Stop here, post what you have". Paused runs survive a restart (their conversation is saved). The simulated Teams: card clicks send Teams' real `adaptiveCard/action` invoke; cards refresh per person | `max/agent/` (runner pause/resume, service), `max/teams/cards.py`, `max/store/` (pending actions), `teams_sim/` |
| **6b Approvals + follow-ups** | **Approval (L3)** with the first real action, `post_message`: in the current conversation it just posts (L2); in **another** channel or chat it needs approval → the agreed card ("Post this in Sales > General?", the exact text, sources) → Approve / Edit / Deny; only the approver sees the buttons (default: the asker; a setting later in Setup); a wrong click gets "Only Rachitaa can approve this"; after the click the card becomes the record ("✅ Posted · approved by Rachitaa, 10:42"); expired → "Expired, nothing was done". Email, meetings and tasks plug into the same engine in Steps 8-9. **Follow-ups without @Max** (rules agreed in `08-personality.md`): a quote-reply to Max and everything in the 1:1 chat always; the same person within ~10 min (a setting) after Max answered → a small, cheap AI check "is this for Max?" (unsure = quiet); closes when someone else joins, someone else is @mentioned, "thanks"/"that's all", or "not you, Max". Teams contract: the bot gets all messages of chats it is in through resource-specific consent (the simulator delivers them like Teams) | `max/agent/policy.py`, `tools.py` (`post_message`), `max/teams/followups.py`, `teams_sim/` |

## How we check it (tests first)
- **Free, on every `run.py test`:** scripted model turns for every card path: Stop while working / while waiting
  (nothing posted after it, pending actions cancelled), Continue / stop-here, approve / deny / edit / wrong person /
  double click / two approvers at once / expiry, restart while waiting (still approvable), the card JSON (schema +
  Teams limits). Follow-ups: a scripted set of conversations, follow-ups vs. people talking to each other.
- **Follow-up test (real model, on demand):** ~60 messages (follow-ups and people-to-people). Targets: follow-ups
  answered, **Max quiet on ≥ 98%** of messages not for him (A-5).
- **End to end + browser:** ask something long → Working card → Stop; ask to post in another channel → approve in the
  card → the post appears there, the card is the record; a second person sees the card without buttons; a follow-up
  without @Max is answered; two people chatting get no Max.
- **Review** by a separate reviewer, fixes + tests, docs.

## Settings (all editable)
`[agent]`: `working_card_after_s` (5), `continue_budget` (same as the task's), `[approvals] expire_after_h` (24,
exists), `[messages] follow_up_window_min` (10, exists). Costs: the "is this for Max?" check ~$0.0002 per message
in an open conversation; nothing else new.

## Questions for Karthi
1. OK with the plan and the order (6a cards + Stop + Continue, then 6b approvals + follow-ups)?
2. OK that the first approval action is `post_message` to another channel / chat (email, meetings and tasks join the
   same engine in Steps 8-9)?
3. Who may press Stop besides the asker: the **team owners** from Teams (my proposal, no setup needed now; the Setup
   page in Step 10 can change it)?

## Results
### 6a (30 Nov 2026)
**6a done:** card engine (Adaptive Cards 1.5, Universal Actions, per-person views via `refresh.userIds`, first click
wins, expiry), Working card + progress + Stop (asker or team owner), Continue? / "Stop here, post what you have"
(paused runs saved with their conversation and sources: also after a restart), the `ask_for_more_steps` tool, setting
`[agent] working_card_after_s`. Simulated Teams: cards in real chats, per-person refresh, card clicks as Teams'
`adaptiveCard/action` invoke, team owners (Prince / Praga / Rachitaa), Bot Framework conversation members.
Tests: all unit tests pass (38 agent tests incl. every card path), end to end 27/27 (`test_cards_e2e.py`: Stop by the
team owner, Continue, Stop here). Watch them: `$env:E2E_HEADED="1"; .venv\Scripts\python -m pytest tests\e2e\test_cards_e2e.py`.
Live check: a 21 s answer showed the Working card, then turned into the answer. Pictures: `pictures/ui-22-step6-*.png`.

### 6b (1 Dec 2026)
**Approvals:** `post_message` posts at once in this conversation (L2); into another channel or chat the run pauses and
the asker gets the agreed approval card ("Post this in Sales > General?", the exact text, sources) → Approve and post /
Edit / Deny; only the approver sees the buttons; afterwards the card is the record ("✅ Posted in …", "Not posted:
denied / failed"). Everything is checked again at Approve (the asker still in the target; the privacy guard on the
possibly edited text); the "Posted by Max for …" line is added by code. Email, meetings and tasks join this engine in
Steps 8-9. **Privacy guard for posts:** only into places the asker is in; from a shared conversation only into places
everyone there can see; no cited source and no distinctive detail (numbers, codes) from anything the target's members
may not see (the full text the tools showed, and the conversation itself when it is smaller, e.g. a 1:1 chat).
**Follow-ups without @Max:** the simulated Teams delivers every message of places Max is in (Teams' resource-specific
consent, asked for at the one-time install); Max answers his 1:1 chat, @Max, a quote-reply to him, and the same
person's next message within `follow_up_window_min` if a cheap AI check says it is for him (`max/teams/followups.py`);
someone else writing, another @mention, "thanks" / "not you, Max" close it.

| Measure | Result | Target |
|---|---|---|
| Follow-up test, real AI (`run.py followup-quality`, 60 messages) | quiet on **40/40** not for Max, **20/20** follow-ups answered (3 runs) | quiet >= 98% |
| Unit tests (64 agent incl. every card + approval path, 7 follow-up rules) | all pass | |
| End to end + browser (`test_cards_e2e.py`, `test_approvals_e2e.py`) | all pass (the post appears in Sales > General after Approve; a follow-up answered; quiet after someone else wrote) | |

**Review (fresh reviewer, 1 Dec 2026):** no direct leak in normal use, but 3 serious problems, all fixed with tests: an
approval's result could land on another call of the same tool (results now go by the call's id; one action waits at a
time); a failed post showed "✅ Posted" (now "Not posted: …"); the privacy guard compared only a short quote, not what
the tools showed nor the 1:1 conversation (now both). Also fixed: place names listed in shared chats; Continue,
"Stop here" and the after-approval answer re-check who is in the conversation; Approve re-checks the target and the
edited text (length, privacy), the footer can't be edited away, citations whose markers were edited out are dropped;
a restart right after Approve tells the truth (posted / nothing posted), nothing stays waiting forever; a Working card
being posted as the answer comes is awaited (no orphan Stop); Stop never changes a finished run; the follow-up check
runs in the background (Teams isn't kept waiting), "Thanks" as a quote-reply closes instead of starting an answer,
Teams' quote tag is stripped; Continue tells the model what the person said; the run's cost adds up over a pause;
resumed runs wait their turn (one run per thread); a click must come from the card's own conversation; a click on an
old Working card shows the card now in that message; answer tests get no actions; cards show a real end time; team
owners keep Stop after Continue.

**Known gaps (real tenant):**
| Gap | Plan |
|---|---|
| Updating a card message into a text answer, citations and 👍/👎 on an *updated* message, proactive posts into a channel and the bot being installed there: proven only in the simulator | Check on the real tenant (Step 11) |
| Posting into a person's 1:1 chat with Max (needs the bot's own conversation id) | `send_private_message` (Step 8) |
| The approver is the asker; other approvers (organizer, owner) | Setup page (Step 10) |
| Follow-up windows are kept in memory: after a restart the next message needs @Max | Fine for R1 |
