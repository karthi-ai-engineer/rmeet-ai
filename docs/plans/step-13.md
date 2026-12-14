# Step 13: Max in the call, part 2 (pause, "one moment", "note that", "what did I miss?", transcript kept)

**Status: 13a BUILT AND TESTED (7 Dec 2026), see "13a Results" at the end; 13b BUILT AND TESTED (8 Dec 2026), see
`step-13b-contract.md` (§10 review fixes, §11 results). PLAN v1 + review fixes APPROVED (Karthi, 7 Dec 2026): split 13a + 13b; voice tasks move to Step 14's notes; Resume is button only (the fixes at the end win). Karthi: "go with all the parts with the best approach" (the lead decides each part from
the research). Next: plan review, then build after the Step 12b commit.** Branch: `step-12` continues (or `step-13`
from it after the 12b commit).
Research (7 Dec, two agents): our own code (what to reuse, hooks, risks) + outside (Teams Copilot / Facilitator,
Zoom AI Companion, Google Meet, Fireflies, Read.ai, Otter; voice-agent filler research). Design: `meeting/01-overview.md`
Part 4 (the 10 moments), `meeting/02-max-side.md`.

## 1. What you will see at the end
In the call (simulator): Max's "I'm listening" message in the meeting chat has a **Pause** button. Press it (or say
*"Max, pause"*) → Max falls asleep, the chat says *"Paused by Karthi. Nothing is heard until Resume."*, nothing is
heard. **Resume** → he stretches and listens again. Ask Max something hard → after ~2 s he says *"One moment."* once,
then answers. Say *"Max, note that we go with the blue banner"* → Max says *"Noted. It's in the chat to confirm."* →
a **decision card** in the meeting chat quoting your words: **Confirm / Edit / Dismiss** (only you can confirm).
Praga joins 10 minutes late and types *"@Max what did I miss?"* (or says it) → a **private summary** in Praga's own
chat with Max (key points, who said what). The transcript is **kept 30 days**, then deleted.

## 2. The parts and the decisions (research → choice)
| # | Part | Decision (and why) |
|---|---|---|
| 1 | **Pause / Resume** | **Anyone in the meeting** can pause (design; Read.ai / Fireflies / Meet). Pause = **nothing heard at all** (users expect "capture nothing", not "hear but don't store"): audio dropped, half-heard sentences dropped, Max stops talking, a running answer still finishes in the chat but is not spoken. **Pause:** a button on the listening notice, or saying "Max, pause" (matched in code before the AI: "pause", "stop listening"). **Resume: button only** (he hears nothing while paused; like Fireflies). Chat notes: "Paused by X…" / "Listening again (X resumed)." The transcript gets a marker "paused 10:42-10:49". Faces: asleep / stretch (already drawn). Double clicks are harmless (same state twice = no new note). |
| 2 | **"One moment."** | If no answer after `one_moment_s` = **2 s** (research: 1.5-2 s; > 4 s feels broken), Max says **"One moment." once per question**, never in chat. It does **not** start the follow-up window, and a person talking over it stops only the filler, **never the real answer**. No status line (the thinking face is enough; lean). |
| 3 | **"Max, note that …"** | Voice runs get **one** write: a **decision draft card** in the meeting chat quoting the spoken line, who said it and when: **Confirm / Edit / Dismiss**, only **the speaker** can confirm (they said it; first click wins). A spoken "yes" is never approval. Max says "Noted. It's in the chat to confirm." Confirm → the decisions log, citing the transcript line. **Tasks** ("Praga will do X by Friday") are not made live: Step 14's after-meeting notes propose owner task cards (owners and dates are what AIs get wrong most; research). **"Remind me" by voice:** not in Step 13 (design keeps voice actions to "note that"); Max says "Type it in the chat and I'll set it." Guests: "Sorry, I can only take notes for people from the team." |
| 4 | **"What did I miss?"** | Typed (meeting chat or Max's 1:1 chat) **or** said. The summary goes **only to the asker's 1:1 chat with Max** (Teams Copilot "private catch-up"); in the meeting Max says / writes only "I've sent you a summary privately." Covers the call **from its start until the asker joined** (plus up to now if they ask after a gap); built **only from the stored transcript** (never other chats), short: up to 6 key points + who said them + open questions. Who may ask: people **from the company who are invited or in the call**; never guests. Setting `catch_up_before_join = true` (an organizer may later turn it off; Zoom has this switch). |
| 5 | **Transcript kept 30 days** | New tables `calls` (start, end, pause spans, who was there and when they joined/left) and `call_lines` (each released line). Written as lines are released (memory keeps only the last 300). Readable **only through Max** (what did I miss; Step 14 notes) by people invited or in the call, from the company. **Deleted after `transcript_days` = 30** by the nightly cleanup. Not tied to the calendar's meeting rows (those are purged sooner). Audio is never stored (unchanged). |

**New settings `[calls]`:** `one_moment_s = 2` · `transcript_days = 30` · `catch_up_before_join = true` ·
`catch_up_points = 6` · `pause_words = ["pause", "stop listening"]`.

## 3. Edge cases (named tests)
| Case | Test |
|---|---|
| Pause: audio after pause never heard, half sentences dropped, Max stops talking | `test_pause_drops_audio_and_half_sentences_and_stops_voice` |
| Pause while an answer is running | `test_pause_during_answer_posts_chat_but_says_nothing` |
| "Max, pause" by voice; "pause" inside a normal sentence to someone else | `test_said_pause_pauses_and_pause_in_other_talk_does_not` |
| Double click Pause / Resume, two people at once | `test_pause_and_resume_clicks_are_idempotent` |
| Who may click Pause (not in the meeting → refused) | `test_only_meeting_people_can_pause` |
| Restart while paused | `test_restart_mid_call_ends_call_and_keeps_pause_marker` |
| One moment: fast answer → no filler; slow → once; talked over → answer still comes | `test_one_moment_only_when_slow_and_only_once`, `test_barge_in_on_filler_keeps_the_answer` |
| Filler doesn't open the follow-up window | `test_one_moment_does_not_open_followup_window` |
| Note that: card quotes the line, only the speaker confirms, first click wins | `test_note_that_makes_a_draft_card_only_speaker_confirms` |
| Note that by a guest / an unknown speaker | `test_guest_note_is_refused_politely` |
| Confirm / Edit / Dismiss; confirmed decision cites the transcript line | `test_confirmed_note_goes_to_decisions_log_with_transcript_source` |
| "Remind me" by voice | `test_remind_me_by_voice_says_type_it` |
| Voice runs still can't do anything else (the 12b allow-list + only `note_decision`) | `test_voice_run_offers_only_read_tools_and_note_decision` |
| What did I miss: private, only transcript before join, short | `test_what_did_i_miss_goes_to_private_chat_and_covers_before_join` |
| Asked by a guest / someone not invited and not in the call | `test_what_did_i_miss_refused_for_guests_and_outsiders` |
| Asked when nothing was said / Max wasn't in the call | `test_what_did_i_miss_with_no_transcript_says_so` |
| Paused spans are not in the summary | `test_catch_up_skips_paused_time` |
| Setting off | `test_catch_up_before_join_off_covers_only_after_join` |
| Transcript stored and deleted after 30 days | `test_transcript_lines_stored_and_purged_after_days` |
| Transcript readable only by meeting people (through Max) | `test_transcript_never_used_for_people_outside_the_meeting` |
| Time zones | transcript stored in UTC, shown in team time (`test_catch_up_times_in_team_zone`) |
| Effect on existing parts | the 12b voice tests keep passing; the typed "@Max" in the meeting chat unchanged; decisions log / digest show confirmed notes |
| What the AI may get wrong | wrong decision wording → the card shows the quote and needs Confirm / Edit; summary invents → built only from transcript lines with speaker names; quality clips later with the real AI |

## 4. Test cost
- Unit: ~+35 fast tests (fakes, audio time): +~15 s.
- Browser: extend the call e2e (pause/resume button, a note card, a late joiner's private summary): +~2 min.
- Real AI: the catch-up summary and the "note that" wording on ~10 scripted transcripts (~$0.02), run alone.
- Light. OK.

## 5. Order of work
1. Plan review (separate). 2. Lead: contract (`step-13-contract.md`), settings, shared files. 3. Scout. 4. Two
builders, never the same files: **Builder 1 = Max side** (`max/calls/*`, `max/agent/*` for `note_decision` +
catch-up, `max/store/*` tables + purge), **Builder 2 = simulator side** (Pause/Resume button rendering, paused
banner, call page states, e2e). 5. Code review once. 6. Tests once. 7. Docs; commit.

## Plan review fixes (7 Dec 2026; separate reviewer; all taken; these win over the parts above)
1. **Split (honest size):** **13a** = Pause / Resume, "One moment.", transcript stored + deleted + forgotten.
   **13b** = "Max, note that ..." card and "What did I miss?".
2. **"Note that" is matched in code, not by a write tool:** "Max, note that <text>" (the line starts with the name,
   then "note that") → a draft card quoting the **exact line**, speaker from the lane; **no AI, `VOICE_TOOLS`
   unchanged** (voice runs still only answer). "Max, note that." alone → "Say it with the decision." "Did you note
   that?" / "notice that ..." → no card. Tests for each.
3. **Notes survive the transcript:** a confirmed decision keeps its own copy of the quote, speaker, time and call
   id, plus the line id (Step 14 skips notes already confirmed). Unclicked drafts expire after `note_expire_min`
   (setting); a late click → "This expired." Tests `test_confirmed_note_survives_transcript_purge`,
   `test_draft_note_expires`.
4. **Who belongs to the call is copied when it starts:** the `calls` row keeps the invitee list (calendar rows are
   purged sooner). Access to a transcript (through Max) = invited or in the call, **and still in the company now**.
   Tests: invited-never-joined after the calendar rows are gone; a leaver is refused.
5. **Forgetting (design `02-max-side.md` §9):** a leaver's lines go with `purge_people_who_left`; a deleted meeting
   chat deletes its transcript; forgetting **single** lines moves to Step 14 ("Forget a part"). Notice text becomes:
   *"I'm listening in this call. Say "Max" to ask me something. I keep the text for 30 days, never the audio."*
6. **"What did I miss?" means:** the **live call** of a meeting the person is invited to or in; none → "No meeting
   is running."; several `calls` rows for one meeting (rejoin after a restart) are covered together. It covers the
   **whole call so far** (capped by `catch_up_max_lines`), no join-time maths. Setting off → "Catch-up is off for
   this meeting." Tests for each case.
7. **13b: typed only** (meeting chat or Max's 1:1 chat). Nothing is said in the room. The summary is a reply, so it
   doesn't count toward `private_per_person_per_day`. No 1:1 chat possible → "Open a chat with me and ask there."
8. **Grounded summary:** each point cites line ids; code drops a point whose line doesn't exist or whose speaker
   doesn't match; pauses are shown ("Paused 10:42-10:49, nothing heard"). New settings `catch_up_max_lines`,
   `catch_up_cost_usd`, `catch_up_per_person_per_call`; metered under `calls`. The test checks the paused span is
   shown (not "skipped").
9. **Pause details:** by voice only when the whole sentence is the name + a pause word (≤ 4 words; "Max, pause the
   slides" does not pause). It counts from the **end of that line**: other speakers' lines that started after it
   are dropped. A pause counter discards sentences still being heard or transcribed (no `Lane` reset needed).
   Anyone in the meeting may Pause; **only company people in the meeting may Resume**. A rejoin of the same meeting
   after a restart **starts paused** if it was paused. A `calls` row left open by a crash is closed at start-up.
10. **"One moment." races:** the clip is **rendered once when Max joins** (Kokoro can take 11-13 s at start-up); an
    answer arriving during the filler waits for it to end; queued questions get no filler; never while paused; the
    filler doesn't touch `spoke_end_ms`, the barge-in counters or the transcript.
11. **Card rules:** a speaker in the call but not in the meeting chat → "I can only note this for people in the
    meeting chat." Note cards per call capped (`notes_per_call`). Edit reuses the existing text-box card
    (`max/teams/cards.py`); if it doesn't fit → Confirm / Dismiss only, corrections typed.
12. **Two differences from the agreed design (Karthi OK'd, 7 Dec):** voice **tasks** move to Step 14's notes (the
    design said "decision or task"); **Resume is button only**.
13. **More tests:** confirm after the call ended; two Confirm clicks across a restart; `transcript_days` lowered
    (the next nightly run deletes more); a call that crosses midnight in team time; the e2e on a fresh data copy.

## 13a Results (7 Dec 2026)
Built by 2 builders (Max side, simulator side) from `step-13-contract.md`; the lead wired `max/app.py`.

| What | Where |
|---|---|
| Pause / Resume card in the meeting chat (listening, paused "Paused by X at HH:MM", ended); note per change | `max/teams/call_cards.py`, `Calls.pause/resume/card_action` (`max/calls/service.py`) |
| Said "Max, pause." / "stop listening" (whole sentence, polite words don't count, `pause_max_words`) | `max/calls/called.py` `said_pause` |
| While paused: audio dropped, sentences that start inside a pause span dropped (lines before it kept), voice stopped, a running answer goes to the chat only (also after a quick Resume), no "was Max called?" | `max/calls/service.py`, `transcript.py` `drop_held` |
| Resume: company people only (Teams guest check through Graph; can't check → "try again") | `Calls(is_guest=...)`, wired in `max/app.py` |
| "One moment." rendered at join, said once after `one_moment_s` (0 = off); doesn't touch the follow-up window or barge-in | `max/calls/service.py` |
| Transcript kept: `calls` + `call_lines` (UTC, pause spans), deleted after `transcript_days` by the nightly cleanup; leavers forgotten (also who paused); "Forget this place" on the setup page deletes a meeting chat's calls; old notice cards purged | `max/store/calls.py`, `max/memory/forget.py`, `max/setup/service.py` |
| Restart: open calls closed at start-up; a rejoin starts paused if the last call ended paused the same day or less than `rejoin_paused_hours` ago | `max/app.py`, `max/calls/service.py` |
| Call page: Max asleep "Max (bot) · paused", banner "Max is paused · nothing is heard", blue pill; Resume = stretch | `teams_sim/web/src/CallScreen.tsx` |

New settings `[calls]`: `one_moment_s`, `transcript_days`, `pause_words`, `pause_max_words`, `rejoin_paused_hours`.
Code review: 10 findings (2 bugs: guests could Resume in real Teams; an answer could be spoken after a quick
pause + resume), all fixed with tests. Known gaps: deleting a meeting chat in Teams has no trigger yet
(`forget_meeting_chat` is ready); a meeting chat Max hasn't read yet can't be checked for guests (Resume says "try
again"); call-only speakers aren't on the leaver check (their lines expire after `transcript_days`).
Tests: unit **1,600 pass**; browser **45 of 45 pass** (26 min), call tests rerun after the last fix: 3 of 3.
Last fix (found by the full run on a busy PC): a question's wait is counted from when it was heard, not from when
its task first ran (else a too-old answer could still be spoken).
