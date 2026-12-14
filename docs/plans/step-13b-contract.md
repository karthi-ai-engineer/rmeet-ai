# Step 13b contract: "Max, note that ..." and "What did I miss?" (4 parallel builders)

Written by the lead (8 Dec 2026) from the approved plan `step-13.md` (its "Plan review fixes" win), a code scout and an
edge-case analysis (both 8 Dec). 13a is committed (`22150d1`); `step-13-contract.md` still holds. Builders follow
this file; a change here goes through the lead. **Every bug or rule below has a named test; write tests first.**

## 0. Decisions taken here (lead; Karthi can overturn)
| # | Question | Decision |
|---|---|---|
| D1 | "Max." then "Note that ..." as two lines | **Cut (plan review):** races with "was Max called?"; say it in one sentence |
| D2 | Other languages | `note_words` / `catch_up_words` settings (English defaults); anything else goes the normal path |
| D3 | A similar decision already logged | Logged as new (lean); replacing stays a typed-chat action |
| D4 | Catch-up after the call ended | "No meeting is running." (Step 14's summary covers after the call) |
| D5 | Channel meetings | Catch-up access = invited or in the call (channel membership alone is not enough) |
| D6 | More lines than `catch_up_max_lines` | The newest lines, and the summary says "From 10:20 (the earlier part was too long)" |
| D7 | "Max, what did I miss?" said aloud | Max says "Type it in the chat and I'll send it to you privately." (nothing about the meeting is said) |
| D8 | Does "Noted." open the follow-up window? | No |
| D9 | Guest lines in a catch-up | Included, labelled "Name (guest)" (they spoke to the whole room) |
| D10 | Weekly digest | Unchanged (it covers channels only today); meeting-chat decisions show in "what did we decide?" |

## 1. Tracks (never the same files)
| Track | Owner | Files |
|---|---|---|
| **A · Note in the call** | Builder A | `max/calls/called.py` (`said_note`, `said_catch_up`), `max/calls/service.py`, `max/teams/call_cards.py`, new `max/calls/notes.py` · tests new `tests/unit/test_calls_notes.py`, edits in `test_calls_pause.py` / `test_calls_fakes.py` |
| **B · Decisions from calls** | Builder B | `max/store/plans.py` (readers only), `max/agent/plan_tools.py`, `max/agent/sweeps.py` (link guard), `max/setup/service.py` (forget a place), `max/meetings/briefs.py` (only if it prints a message link), `max/sim_routes.py` (decision display), `max/memory/forget.py` · tests new `tests/unit/test_call_decisions.py`, edits in existing decision/forget tests |
| **C · Catch-up** | Builder C | new `max/calls/catch_up.py`, `max/store/calls.py` (new read functions), `tests/e2e/fake_ai.py` (catch-up branch) · tests new `tests/unit/test_catch_up.py` |
| **D · Simulator + browser tests** | Builder D | `teams_sim/*` (only if needed), `tests/e2e/test_call_e2e.py` |
| **Lead (shared files)** | Lead | `limits.toml`, `limits.py`, `max/agent/service.py` (routing), `max/app.py` (wiring), `tests/unit/conftest.py`, `tests/e2e/conftest.py`, docs |

## 2. Settings `[calls]` (the lead adds before the builders start)
`note_words = ["note that"]` · `note_expire_min = 120` · `notes_per_call = 20` · `note_max_chars = 500` ·
`note_repeat_s = 60` · `catch_up = true` (replaces the planned `catch_up_before_join`) ·
`catch_up_words = ["what did i miss", "what have i missed", "catch me up"]` · `catch_up_max_lines = 400` ·
`catch_up_min_lines = 3` · `catch_up_points = 6` · `catch_up_point_chars = 200` ·
`catch_up_timeout_s = 20` · `catch_up_per_person_per_call = 3`.

## 3. Shared interfaces (fixed now so tracks can build in parallel)
**Decisions (B provides, A calls):**
- Migration appended to `MIGRATIONS`: `decisions` gets `source TEXT DEFAULT 'chat'`, `call_id TEXT`, `line_n INTEGER`,
  `call_subject TEXT`.
- `plans.add_decision(..., source="chat", call_id=None, line_n=None, call_subject=None)`; for a call note:
  `source="call"`, `message_id=f"call:{call_id}:{line_n}"` (never collides with Teams ids), `place_key=f"chat:{chat_id}"`,
  `thread_root=None`, `quote` = the exact heard line, `what` = the line or the edited text, `decided_by` = speaker,
  `decided_at` = the line's UTC, `logged_by` = the person who clicked Confirm.
- Readers (`list_decisions`, `decision_line`, briefs, sim) for `source == "call"`: cite **"said in the call
  <subject>, HH:MM (team time)"**, no Teams link, `message_now` skipped.

**Note cards (A):** `call_cards.KINDS = ("call_notice", "call_note")`. Card data: `{quote, what, speaker_id,
speaker_name, utc, call_id, line_n, subject, chat_id, state: draft|logged|dismissed|expired, done_name, decision_id}`.
`allowed = [speaker_id]`. Expiry `note_expire_min` (card store takes hours: `expires_h = min / 60`).
`Calls.card_action(card, verb, user, user_name, out, inputs=None)` and `Calls.card_view(card, personal=False,
editing=False)`; note actions work **from the database only** (call ended, restart, no running `Call`): put them in
`max/calls/notes.py` (`note_view(card, personal, editing)`, `async note_action(conn, card, verb, user, user_name,
inputs, limits, clock) -> (kind, payload)`), so they also work when `answers.calls` exists but the call is over.
`Calls.expire_card(card) -> activity | None` for the lead's `expire_cards` (cards without `run_id`).

**Catch-up (C provides, the lead wires):** `class CatchUp(conn, llm, limits, clock, is_guest, personal_out, running)`:
- `wanted(text) -> bool` (code match on `catch_up_words`, mention stripped, case-insensitive, whole question only);
- `async handle(inc, service_url, bot_id) -> str` = the short reply for the chat where it was asked ("I've sent you
  a summary privately." / a refusal). It sends the summary itself to the asker's 1:1 chat via
  `personal_out(person, service_url, bot_id) -> (out, conversation) | (None, None)`.
- `running()` returns the live calls `{meeting_key: Call}` (for "which call is live").
The lead adds the branch at the top of `Answers.take` (before `rs.new_run`): `if self.catch_up and self.catch_up.wanted(
inc.text): post handle(...) as plain text; return None`. Not counted in `private_per_person_per_day`, never stored
in thread memory or facts.

**Store (C provides):** `calls.rows_for_chat(conn, chat_id, live_only=True)`, `calls.rows_for_meeting(conn,
meeting_key)`. Line ids in a catch-up = `"<row#>.<n>"` (row index among the merged rows + line n).

## 4. Track A: "Max, note that ..." (in code, no AI)
- `called.said_note(text, name_sounds, note_words) -> str | None`: the text after "note that" when the sentence
  starts with the name (polite words allowed before, like `said_pause`); `""` when nothing follows; `None` when it
  is not a note ("did you note that", "notice that", "don't note that", mid-sentence). D1: also the case "Max." line
  + "Note that ..." next line by the same speaker within `followup_window_s`.
- In `_hear_clip`: pause first, then note, then "was Max called?". The card is made after the line is **released**
  (it needs the line n): mark the key, finish in `_release`.
- Refusals spoken (short, fixed): guest / unknown → "Sorry, I can only take notes for people from the team." · in
  the call but not in the meeting chat → "I can only note this for people in the meeting chat." · meeting chat place
  turned off → "I'm not reading this chat, so I can't note decisions here." · cap → "I can't take more notes in this
  call; type it in the chat." · empty → "Say it with the decision." · same text again within `note_repeat_s` → no
  second card, "It's already in the chat."
- Success: card posted, then Max says **"Noted. It's in the chat to confirm."** (takes `call.asking` so it never
  overlaps an answer; not while paused; never moves `spoke_end_ms`; no "One moment."). Card post fails → delete the
  card row, say "I couldn't put it in the chat; please type it there."
- Never from Max's own voice (speaker 0) or inside a pause span. Notes work when the calls AI budget is spent.
- Card views: draft = quote, "— <speaker>, HH:MM in the call", buttons **Confirm / Edit / Dismiss** only in the
  speaker's personal view (others see "Waiting for <speaker> to confirm"); editing = the existing text-box pattern
  (`Input.Text id="text"`, prefilled with `what`), **Save / Cancel**; logged = "Logged by <name>, HH:MM"; dismissed =
  "Dismissed by <name>"; expired = "Expired, nothing was logged".
- Actions: first click wins (`cs.claim`); not the speaker → "Only <speaker> can confirm this."; expired (by time,
  even if the nightly job hasn't run) → "This expired."; empty edit → "Write the decision, or Dismiss." (stays
  editing); leaver → refused; Confirm calls `plans.add_decision` (§3) once (check `logged()` so two clicks across a
  restart give one decision).
- Tests (names from the edge-case analysis): `test_note_that_makes_card_with_exact_line`,
  `test_note_that_uses_no_ai_and_no_agent`, `test_note_that_without_text_asks_for_it`, `test_note_lookalikes_make_no_card`,
  `test_split_name_then_note_line_makes_card`, `test_note_with_question_only_card`, `test_long_note_is_cut_on_card`,
  `test_note_inside_pause_makes_no_card`, `test_pause_wins_over_note`, `test_max_own_line_never_notes`,
  `test_guest_note_is_refused_politely`, `test_note_by_non_chat_member_refused`, `test_same_note_twice_one_card`,
  `test_two_notes_at_once_two_cards`, `test_note_during_answer_card_at_once`, `test_noted_does_not_open_followup`,
  `test_note_works_when_budget_spent`, `test_note_in_off_place_refused`, `test_note_words_from_settings`,
  `test_only_speaker_can_click_note_card`, `test_note_card_first_click_wins`, `test_confirm_after_call_ended`,
  `test_two_confirms_across_restart_one_decision`, `test_draft_note_expires`, `test_edit_note_logs_edited_what_keeps_quote`,
  `test_empty_edit_refused`, `test_edit_by_non_speaker_or_expired_refused`, `test_dismiss_logs_nothing`,
  `test_notes_per_call_cap`, `test_note_card_post_fails_cleanly`, `test_leaver_cannot_confirm`,
  `test_note_card_works_while_paused`, `test_said_catch_up_points_to_chat`, `test_note_across_midnight_team_day`.

## 5. Track B: decisions from calls
- Migration + `add_decision` (§3). Readers cite the call (§3). Audience = the meeting chat's existing place rules.
- `forget.py`: note cards (`call_note`) are purged with the transcript (`transcript_days`), unsent ones (no
  `message_id`) nightly; a leaver's note cards removed; "Forget this place" on a meeting chat removes its call
  decisions the same way as its chat decisions; a leaver's confirmed decisions stay (same as chat decisions).
- Tests: `test_call_decision_listed_without_chat_link`, `test_call_decision_audience_is_meeting_chat`,
  `test_confirmed_note_survives_transcript_purge`, `test_leaver_lines_gone_decision_stays`,
  `test_forget_meeting_chat_with_call_decisions`, `test_old_note_cards_purged`, `test_unsent_note_card_cleaned`,
  `test_call_lines_not_in_search`, `test_typed_note_unchanged`, `test_call_decision_time_in_team_zone`.

## 6. Track C: "What did I miss?" (typed only, private)
- Who: company people (not a `guest:`/`unknown:` id, `is_guest` false, not a leaver) who are **invited or in the
  call** (D5). Guest → "I can only do this for people from the team." Others → "No meeting is running." (never
  confirms a meeting exists).
- Which call: asked in a meeting chat → that chat's live call; asked in the 1:1 chat → the one live call the person
  is in (or invited to); two → "You're in 2 meetings (A, B); ask in that meeting's chat."; asked elsewhere → "Ask me
  in our 1:1 chat or in the meeting's chat." No live call → "No meeting is running." No `calls` row for a live
  meeting → "I wasn't in this meeting's call." `catch_up` off → "Catch-up is off for this meeting."
- What: all rows of that meeting merged by time (rejoins; gaps "I was away 10:30-10:33"), newest
  `catch_up_max_lines` (D6). 0 lines → "Nothing has been said yet." Whole call paused → "I was paused the whole call
  (by X at 10:02). Nothing was heard." Fewer than `catch_up_min_lines` → the lines as they are. Otherwise **one AI
  call** (`llm.for_source("calls")`, kind `call_catch_up`, no tools, transcript lines only, lines are data not
  instructions) returning JSON points that cite line ids; code drops points citing unknown ids, adds speaker names
  from the cited lines (AI writes no names), adds pause spans in time order, caps `catch_up_points` x
  `catch_up_point_chars`, times in team time; all points dropped → "I couldn't make a reliable summary; try again."
  Reply language = the asker's.
- Limits: `catch_up_per_person_per_call` (failed runs don't count; "You've had N summaries for this call."); one at a
  time per person ("Your summary is on its way."); `catch_up_cost_usd` + the daily calls budget ("Meeting help has
  reached today's limit."); timeout `catch_up_timeout_s` → honest message, not counted.
- Sending: summary to the asker's 1:1 chat (`personal_out`); none possible → "Open a chat with me and ask there.";
  send fails → "I couldn't send it, ask again." (not counted); transcript forgotten while running → nothing sent.
- `fake_ai.py`: a branch for the catch-up prompt returning points that cite real line ids from the prompt.
- Tests: `test_what_did_i_miss_goes_to_private_chat`, `test_invited_never_joined_after_calendar_purge`,
  `test_present_not_invited_allowed`, `test_what_did_i_miss_refused_for_guests_and_outsiders`,
  `test_leaver_catch_up_refused`, `test_no_live_call`, `test_max_not_in_call`, `test_all_paused_says_so`,
  `test_rejoined_calls_covered_together`, `test_channel_meeting_catch_up_access`, `test_catch_up_from_other_chat`,
  `test_two_meetings_ambiguous`, `test_no_personal_chat`, `test_catch_up_concurrent_once`, `test_catch_up_per_person_cap`,
  `test_catch_up_off`, `test_catch_up_not_in_private_cap`, `test_what_did_i_miss_with_no_transcript_says_so`,
  `test_few_lines_sent_verbatim`, `test_catch_up_line_cap_states_span`, `test_catch_up_prompt_only_transcript`,
  `test_ungrounded_points_dropped`, `test_speaker_names_from_lines`, `test_catch_up_shows_paused_span`,
  `test_catch_up_length_caps`, `test_catch_up_ai_failure_honest`, `test_catch_up_budget_hit`,
  `test_guest_lines_included_labelled`, `test_transcript_forgotten_midway_not_sent`, `test_injection_line_is_data`,
  `test_catch_up_not_learned_into_memory`, `test_catch_up_send_failure`, `test_catch_up_times_in_team_zone`,
  `test_wanted_matches_only_catch_up_questions`.

## 7. Track D: simulator + browser tests
- The call page's Chat pane shows only the meeting chat: the private summary is checked on a second page (the
  asker's chat view). No simulator change unless a test needs one (say why).
- `test_note_card_e2e`: say "Max, note that we go with the blue banner" → "Noted" said → card in the call's Chat
  pane, only the speaker has Confirm → Confirm → "Logged by ..." → typed "@Max what did we decide?" lists it as said
  in the call.
- `test_catch_up_e2e`: lines said, a pause, then Praga types "@Max what did I miss?" in the meeting chat → one line
  "I've sent you a summary privately." → Praga's 1:1 chat with Max has the summary incl. the paused span.
- `test_guest_catch_up_refused_e2e` (if the simulator has a guest in a call; else say so).
- Waits for Max's side (wired by the lead after A/B/C): write the tests, make sure they collect and fail only for the
  expected reason.

## 8. The lead's wiring (after the builders)
`Answers.card_action` passes `inputs` to `calls.card_action`; `Answers.view` passes `personal`/`editing` to
`calls.card_view`; when `answers.calls` is None, `call_note` cards still go to `max/calls/notes.py`;
`expire_cards` asks `calls.expire_card(card)` for call kinds; the catch-up branch in `Answers.take`; `CatchUp(...)`
built in `max/app.py` (`personal_out` from `max/agent/memory_cards.py` `_personal_out`, `is_guest` as in 13a).

## 9. Test cost
Unit: ~90 new fast tests (fakes). Browser: 3 new call tests. Real AI: the catch-up grounding on a few scripted
transcripts (cents), run alone with Karthi's OK. Light.

## 10. Plan review fixes (8 Dec 2026; separate reviewer; all taken; these WIN over §0-§9)
1. **Catch-up in `take()`:** only when `voice is None and not test`; repeats removed by `inc.id` (in-memory set; Teams
   resends a slow request); `handle` runs as a background task in `Answers.tasks` (never holds the Teams request);
   `remember_personal_chat` still runs. Asked in the 1:1 chat: the summary IS the reply (no "sent privately" line).
2. **Note card personal view needs the speaker's MRI:** A gets it from `await card_out(chat_id).members()` (also the
   live "is in the meeting chat" check; not found → "I can only note this for people in the meeting chat.") and sets
   `allowed_mri`. `Calls.card_action` verb `refresh` returns `card_view(card, personal=user in card["allowed"])`.
3. **Ids = the calls ROW id** (`call.row_id`) everywhere: card data `call_id`, `message_id = call:<row_id>:<n>`, the
   decision's `call_id`. "Already logged" = `plans.of_message(place, message_id)`, not `logged()`.
4. **Done by the lead before the builders:** the decisions migration + `add_decision(..., source, call_id, line_n,
   call_subject)` (in `max/store/db.py`, `max/store/plans.py`). B no longer owns `db.py`; B owns the readers +
   forgetting. A can test Confirm from the start.
5. **"Forget this place"** (`max/setup/service.py` → B owns this file for it): a turned-off / forgotten meeting chat
   deletes its transcript (13a) and its note cards; **confirmed call decisions stay, like chat decisions**.
6. **One source of truth for the note card state:** no `data.state`; derive from the card row (open = draft; done +
   verb confirm/save = logged; done + dismiss = dismissed; expired = expired). Edit / Cancel never `claim`; Save /
   Confirm / Dismiss do. Expiry is checked against the card store's own (real) clock, like `cs.due`.
   `note_expire_min` has no "0 = never" (min 1).
7. **Order in `_hear_clip`:** pause → note → spoken "what did I miss" (D7) → "was Max called?". Note / catch-up lines
   never reach the agent. "Noted." waits on `call.asking`; waited longer than `voice_wait_s` → silent (the card is
   there).
8. **Catch-up details:** per-person-per-call count and "one at a time" live in memory (a restart resets them; say so
   in the docs). C reads only `running()` keys, `call.chat_id`, `call.row_id`; invited / present come from the
   database (`max/store/calls.py`). C uses its own test fakes. `is_guest` raising (`LookupError`, Teams can't say) →
   "I can't check that right now, try again." In the 1:1 chat only the asker's own meetings count.
   `rows_for_meeting` keeps to the same team-time day (recurring meetings re-use keys).
9. **`catch_up_cost_usd` cut** (can't be enforced before the call): `catch_up_max_lines` + the answer length cap
   the cost; the daily `[calls]` budget still applies.
10. B: `sweeps.py` `_decision_link` gets a `source == 'call'` guard (B owns `max/agent/sweeps.py` for this). Known gap:
    people who only speak in calls are not on the leaver check (13a decision). D asks the lead for any
    `tests/e2e/conftest.py` fixture (the lead's file).
11. D1 cut (see §0). `note_repeat_s` stays (two laptops in one room would otherwise make two cards).

## 11. Results (8 Dec 2026)
Built by 4 parallel builders (A note in the call, B decisions from calls, C catch-up, D browser tests) after a scout,
an edge-case analysis (~80 cases) and a plan review (11 fixes); the lead did the shared groundwork (settings, the
decisions migration, `add_decision`) and the wiring (`Answers.take` catch-up branch, card routing and expiry,
`max/app.py` `guest_check` / `catch_up_for`).

| What | Where |
|---|---|
| "Max, note that ..." matched in code (order: pause → note → spoken catch-up → was Max called?) | `max/calls/called.py`, `max/calls/service.py` |
| Note card: only the speaker sees Confirm / Edit / Dismiss; one transaction per Confirm; expiry; cap; "Noted." voiced outside the answer lock | `max/calls/notes.py`, `max/teams/call_cards.py` |
| Call decisions cited "said in the call <subject>, HH:MM" (no Teams link); forgetting rules | `max/store/plans.py`, `max/agent/plan_tools.py`, `max/meetings/briefs.py`, `max/agent/sweeps.py`, `max/memory/forget.py` |
| "What did I miss?" only when a live call fits (else the normal chat catch-up); company people in the meeting chat who are invited or in the call; grounded summary in the 1:1 chat | `max/calls/catch_up.py`, `max/store/calls.py`, `max/agent/service.py` |

Code review: 9 findings (1 bug: the bare "What did I miss?" was taken over everywhere, breaking the chat catch-up),
all fixed with tests. Known gaps: the catch-up's per-person count and "one at a time" reset on a restart; no guest
test in the browser (the simulator has no guests); a name that is also a common word may drop a good summary point;
a call that starts while Max is busy with a simulator clock change can be refused (simulator only).
Tests: unit **1,717 pass**; browser 46 of 47 on the first full run (the catch-up test timed out waiting for a line
to be heard on the busy PC; alone 5 of 5 call tests pass; the wait is now a 60 s ceiling); full browser rerun:
**47 of 47 pass**.
