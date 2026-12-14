# Step 12: Max hears and speaks (in the simulated meeting)

**Status: 12a + 12b BUILT AND TESTED (7 Dec 2026): Max hears, answers in the meeting chat and speaks in the call. Still open: a live try with the real AI and an echo test.** Plan v1 approved by Karthi on 7 Dec (split 12a + 12b; transcript in memory only until Step 13). Built after Step 11.
Design: `meeting/01-overview.md`, `meeting/02-max-side.md`; pictures `pictures/meetings-5-hearing-lanes-preview.png`,
**`pictures/step12a-max-hears-preview.png`** (12a in one picture: what you see, what happens inside, the call page).
Builders' contract: `step-12-contract.md`.
Research (7 Dec, two agents): our own code (fits without touching `runner.py`) + outside how-to (Silero, browser
audio, echo, Gemini audio, Kokoro, FastAPI WebSockets).

## 1. What you will see at the end
Open a meeting in the simulator → **Join** → a call page with the tiles (Prince, Rachitaa, Praga, you) and Max's
tile. The simulated people talk (Kokoro voices, each their own stream) and **you talk through your laptop mic**.
You say *"Max, when is the launch?"* → Max pops up (orange border, chime) → thinks → **says 2 sentences** (voice
`af_heart`) → the **full answer with sources appears in the meeting chat**. "The max budget is…" → Max stays quiet.

Not in Step 12 (Step 13): talked over, Pause / Resume, "One moment", "note that", "what did I miss?", storing the
transcript. Step 14: the summary. Real Teams (C# audio door): later.

## 2. The parts
| # | Part | Where |
|---|---|---|
| A | **Voice server**: Kokoro `af_heart`, ported from the prototype (read only); one sentence per request; started by `run.py start` as a third program; missing model files → Max runs chat-only, never crashes. `run.py models` fetches Kokoro + Silero files (the Omen); this laptop copies them from the prototype folder | `voice/server.py`, `run.py` |
| B | **`hear()` and `speak()`** in the swappable AI part: sentence audio wrapped as WAV → Gemini 3.1 flash-lite (pinned, thinking minimal, team names as hints, "empty if no clear speech"); speak = voice server → 16 kHz. Own settings (provider, model, backup, voice, time limit), not chat Max's models | `max/llm/` |
| C | **The call connection + hearing lanes**: one WebSocket per call (this PC only + secret key from `.env`); one lane per person: Silero (own small wrapper, no torch) → sentence after **1 s quiet** (30 s max) → clips under 0.3 s or too quiet are never sent → transcribe → **one transcript by start time** (kept in memory in Step 12) | `max/calls/` |
| D | **"Was Max called?"**: "Max" or a sound-alike, or within 20 s after Max spoke → a small AI check (called / follow-up / not for Max) with the last few lines | `max/calls/` |
| E | **Answer in meeting mode**: the same brain (`Answers.take`); a spoken line (`SPOKEN:`) split off and checked against the checked chat answer (numbers, dates); a tighter budget; no "Working on it" / "Continue" / "I'll answer after" in a call; one question at a time; full answer posted in the meeting chat as today | `max/agent/service.py`, `checks.py`, `intake.py`, a skill file |
| F | **Max's face**: listening (ripple) / heard you (pop up + orange border + chime) / thinking (bubble) / speaking / hello / bye, sent to the call page | `max/calls/` → call page |
| G | **Simulator call side**: "Join" on a meeting → Max is asked to join (like Teams) → `calls.py` opens the connection; the **call page** (`?view=call`, reuses the agreed meeting look and animations): mic → 16 kHz pieces; Max's voice played back; mouth follows the voice; simulated people's lines spoken by Kokoro, paced by the audio clock; **your mic is muted while Max speaks** (a setting, on by default; headphones also fine) | `teams_sim/cloud/calls.py`, `teams_sim/web/src/CallScreen.tsx` |

**Settings (all in `limits.toml`, new `[calls]`):** quiet to end a sentence 1 s · max sentence 30 s · shortest clip
0.3 s · voice thresholds 0.5 / 0.35 · follow-up window 20 s · spoken words 35 · meeting answer budget (time, steps, $)
· transcribe time limit 5 s · mute mic while Max speaks (on). Meeting AI calls are counted and visible in the usage
dashboard but **don't use up chat Max's daily cap** (Karthi: limits are adjusted later; this only keeps chat Max
working during tests).

## 3. Edge cases (named tests; lean: main flows now, the rest with the real Teams tenant)
| Case | Test |
|---|---|
| Four people at once, transcriptions finish out of order | `test_lanes_merge_by_start_time_even_when_transcripts_finish_out_of_order` |
| Two people talking at the same time | `test_overlapping_speakers_both_lines_kept` |
| Silence, a cough, typing | `test_short_or_quiet_clips_never_sent_to_transcribe` |
| Someone talks 45 s without a pause | `test_thirty_second_sentence_is_cut` |
| "the max budget" / "max out" | `test_common_word_max_not_called` (fake AI says "not for Max"; real-AI clips in the quality set) |
| Follow-up without the name | `test_followup_within_window_reaches_ai_check_and_after_window_does_not` |
| The same sentence delivered twice (reconnect) | `test_same_line_id_answered_once` |
| Max answering and someone calls him again | `test_second_call_waits_one_at_a_time` (Step 13 adds "One moment") |
| Spoken line has a number not in the checked answer | `test_spoken_number_not_in_checked_answer_falls_back_to_answer_is_in_the_chat` |
| `SPOKEN:` line must never show in the chat | `test_spoken_line_never_posted_to_chat` |
| Anything fails (Gemini error, voice server down, over time) | `test_any_failure_returns_face_to_listening_and_says_nothing_wrong` + chat note when he was called |
| Who hears what | `test_call_audience_is_call_people_plus_chat_members_and_unknown_people_share_nothing` |
| Late joiner in the call, not in the chat (Step 11 rule) | `test_call_person_not_in_chat_means_no_chat_history_used` |
| Connection from outside this PC / wrong key | `test_call_socket_refuses_other_hosts_and_wrong_key` |
| Voice server or model files missing | `test_no_voice_server_means_chat_only_answers` |
| Restart while a call is on | `test_restart_mid_call_ends_call_cleanly_and_recover_skips_voice_runs` |
| Typed "@Max" in the meeting chat still works as today | existing chat tests + `test_typed_question_in_call_chat_answered_in_chat_only` |
| Time | transcript times are the shared audio clock → UTC; shown in the team's time zone (`test_transcript_times_utc`) |
| What the AI may get wrong | quality clips (real AI, any model): names spelled right, "max" traps, follow-ups, nothing invented from silence |

## 4. Risks to test FIRST (before building, ~20 min)
1. **Echo on Edge:** does Max's voice from the laptop speakers come back through your mic? (needs you for 2 min)
2. **Gemini on near-silent clips** (silence, cough, keys, a short "um"): does it invent words? (~$0.01)
3. **Kokoro speed on this laptop:** time to the first sound of a 2-sentence answer.
4. **Edge records the mic at 16 kHz** while it plays Max's voice on the same page.

**Results (7 Dec 2026, this laptop):**
| Check | Result |
|---|---|
| 1 Echo | **Parked** (office; Karthi reruns later with laptop speakers). The first run showed almost no sound reaching the mic even with echo cancelling off, so nothing could be judged. Safe anyway: the mic is muted while any voice plays (setting, on). |
| 2 Gemini on silence / noise | **Wording-sensitive.** Prompt A (names + "reply NO_SPEECH" in the user message): silence, room noise, typing, cough → NO_SPEECH 12/12; names and questions right; "Hmm" → `हम` (Hindi letters). Adding "write in English letters" made **pure silence come back as the name list**; a system-prompt version made **silence come back as "Max, can you hear me?"** (would wake Max). **Decision:** prompt A, plus rules in code that do not depend on the model: silence and quiet clips are never sent (voice detector + loudness gate); a result that is only filler ("um", "hmm") or not in Latin letters counts as no speech. These clips become fixed quality tests (any model). Speed ~1 s per clip; 1 call in ~80 took 21 s → the 5 s hearing time limit is needed. Cost of all checks ~$0.01. |
| 3 Kokoro speed | **0.85 s** for the first sentence (1.8 s of audio), 1.6 s for a 3.6 s sentence; model load 0.9 s. Sentence by sentence is fast enough. |
| 4 Edge 16 kHz | **Passed:** Edge 158 ran the page's audio at 16,000 Hz with the mic open while playing sound. |

## 5. Test cost
- Unit: about +60 fast tests (fake hearing, fake AI, fake voice; audio time, so no waiting): +~20 s on today's ~4.5 min.
- Browser: +2 tests (join a call, ask Max with a recorded voice file as the mic): +~2 min on today's ~18 min.
- Real AI: one scripted meeting with real Gemini + Kokoro (~3 min, ~$0.02) + ~30 hearing quality clips (~$0.01).
- Light on this laptop. OK.

## 6. Order of work
1. Risk tests (§4). 2. Lead: the contract (messages, settings, test names) and shared files. 3. Two builders, never
the same files: **Builder 1 = Max's side** (B, C, D, E, F), **Builder 2 = simulator side + voice server** (A, G).
4. Code review (separate). 5. Final tests once (unit, browser, the scripted meeting), then **you try it live**.
6. Docs; Karthi commits.

## 7. Questions for Karthi
1. Is the end result in §1 the right "done" for Step 12?
2. OK to keep the transcript **in memory only** in Step 12 (stored with 30-day deletion in Step 13, where "what did I
   miss?" needs it)?

## Plan review fixes (7 Dec 2026; these win over the parts above where they differ)
24 findings from a separate reviewer; all taken.
**Split (honest size: ~2 days, not 1):**
- **12a · Max hears:** voice server, join, the call page, lanes (Silero → 1 s quiet → hear), the live transcript
  shown on the call page, "was Max called?" shown (pop-up + chime + orange border), the recording notice.
- **12b · Max answers and speaks:** meeting mode in the brain, the spoken line, Kokoro back into the call, the face
  while thinking / speaking, the chat answer.

**Fixes**
1. **No speech is not an error:** `hear()` returns an explicit "no speech" result (today an empty reply goes to the
   backup model and fails). Test.
2. **Hearing on any provider:** `Backend.transcribe()` (not through `images`); Gemini: WAV inline;
   `openai_compatible`: the standard `/v1/audio/transcriptions`; `fake_ai.py` serves it for the browser tests.
3. **Settings:** provider, model, key, URL in `.env` as `HEAR_*` / `VOICE_*`; numbers and time limits in
   `limits.toml [calls]`; the hearing client uses its own time limit (5 s), not `[ai]`'s 60 s.
4. **Voice runs answer only:** no actions (no post, plan, mail, job, forget, approval cards), no Working card, no
   Continue pause. Test: "Max, remind me ..." by voice creates no card or job.
5. **No 10-minute chat follow-up window** opened by voice runs or in meeting chats. Test.
6. **Late joiner rule (Step 11) covers calls:** anyone in the call who is not a chat member → no chat history, no
   thread summary, no people facts. Code fix in intake; the named test covers all three.
7. **Recording notice:** one "Max is listening" notice in the meeting chat; no audio used before the call side says
   it is on (`test_no_audio_used_before_recording_notice_is_on`).
8. **The spoken-line skill loads only in meeting mode**; `SPOKEN:` is split off before the checks; the never-in-chat
   test also checks thread memory and the run row.
9. **Both call sockets are locked:** Max's socket checks host, forwarded headers and the key inside the handler (the
   HTTP-only guard doesn't cover sockets); the simulator's browser socket checks `Origin`. Tests for both.
10. Meeting AI calls: own source with `[calls] daily_budget_usd` (0 = off); the meter keeps running totals instead of
    re-reading the day's log.
11. Meeting grace time is a `[calls]` setting (not the fixed 30 s).
12. Spoken questions: no "I'll answer after the current one" text; waiting over 20 s (setting) → chat only. Test.
13. After a restart a voice run gets a short chat note (no "please ask again" in the call); voice runs are marked by
    their own field, not `task_type`.
14. **Echo test covers every voice:** the simulated people's voices from the speakers could be heard again as yours;
    the mic is muted while any voice plays (setting, on), headphones fine.
15. Silero: frames re-buffered to 512 samples; unit tests use a fake voice detector; one real Silero test skipped
    when the model file is missing.
16. New libraries pinned in `requirements.txt` and noted in `decisions.md`: `kokoro-onnx`, `websockets`, resampler
    (`scipy`, already installed).
17. `run.py models / start / stop` extended (not replaced) for the voice server; e2e gets a fake voice server.
18. More checklist tests: double-click Join / second join (`test_second_join_for_same_meeting_is_ignored`), Join by
    someone not in the meeting, Join on a past meeting, two tabs with live mics.
19. **Contract first:** the lead owns the shared files (`max/app.py` wiring, `limits.*`, `requirements.txt`,
    `.env.example`, e2e `conftest.py` / `fake_ai.py`) and writes the voice-server API and both sockets' messages
    before the builders start.
20. The recent transcript reaches the prompt in its own field (it does not replace the chat history).
21. Cut from Step 12: the reconnect/same-line test (later, real tenant), the Omen model download stays a simple copy
    step in the docs.
22. **The chat answer is posted before** Max says "details are in the chat"; a test checks no audio is ever written
    to disk (logs, caches).
23. Kokoro test clips are rendered once and cached in `data/test-cache`; the call browser test has its own browser
    fixture (fake mic, autoplay) so the other browser tests stay unchanged.
24. `/audio/transcriptions` cost: audio seconds recorded and priced (no tokens there).

## 12a Results (7 Dec 2026)

**What works (simulator):** Join on a calendar meeting → the call page (`?view=call`) → Max joins over the call socket
(`ws://127.0.0.1:3978/calls/media`, secret key) → the recording notice for everyone → your mic in 20 ms pieces →
one lane per person (Silero → 1 s quiet ends a sentence, 30 s cut) → Gemini writes the sentence → the transcript in
start order (in memory, cleared after the call) → "What Max heard" on the call page → "Max, ..." → the AI check
(CALLED / FOLLOW_UP / NOT_FOR_MAX) → pop-up, chime, orange ring. The voice server (`voice/server.py`, Kokoro) runs as a
third program, ready for 12b.

**New parts:** `max/calls/` (socket, vad, lane, transcript, called, service) · `LLM.hear()` on any provider (Gemini WAV
inline, `openai_compatible` `/audio/transcriptions`) with `HEAR_*` settings · meter source `calls` (own daily budget)
· `teams_sim/cloud/calls.py` + `CallScreen.tsx` + mic / player worklets · `voice/server.py` · `[calls]` in
`limits.toml` (every number a setting) · `run.py models / start / stop` extended (voice port 8400).

**Code review (separate, once): 10 findings, all fixed** (key reuse only for the same provider and server · join
during greeting · finishing a call twice · start order when people talk over each other · leaving the page while
joining · quick rejoin · `.env` call key reaching the simulator · voice server JSON-only · Firefox sample rate ·
two fixed numbers moved to `[calls]`). One side effect found and fixed: a "Max" line no longer waits behind another
speaker's long sentence (the check runs at once; only the transcript keeps strict order).

**Tests:** unit **1,522 passed** (2 min 51 s, after the clock fix). Browser 40 passed + the new call test; 3 older tests failed for reasons
outside Step 12 and were fixed in the tests only: two needed the pinned world day (the real date, 7 Dec, is past the
world's last shared meeting → `pin_clock()` in `tests/e2e/conftest.py`), one cold start took 4 min 13 s on the office
laptop (wait raised 240 → 420 s). Rerun of those 3: brief and first answer passed; the working day then showed an
**old Step 8 bug**: the agent's "today" came from the PC clock, while reminders and briefs follow Max's clock (time
travel in the simulator), so a plan due "tomorrow" was refused as past. Fixed (`intake(now=...)` from Max's clock,
also the task list's "overdue"), test `test_today_follows_maxs_clock_not_the_pc_clock`. Real use: no change (the
two clocks are the same). Then: working day **passed**; full unit **1,522 passed** (one older test's fake `intake`
updated for the new input). The checklist test with a 1 s time limit can fail when the PC is busy (passed alone and
in the full run).

**Left for 12a:** Karthi's live try with his mic (real Gemini hearing, a few cents) · the echo test (parked: office
noise; laptop speakers, no Bluetooth headset). Known small follow-up: Silero runs on the event loop (~1 ms per
window, fine for 4 lanes).

## 12b decisions (Karthi, 7 Dec 2026)
- **Same agent as the Teams chat.** "Meeting mode" = the same agent + a short meeting prompt + the last lines said
  in the call. No second brain.
- **Chat + a short spoken line, together in 12b** (researched: Copilot in Teams meetings answers in text only; voice
  agents should keep speech short because listeners can't skim or check numbers; details go in text). The full answer
  with sources goes to the meeting chat first; then Max says 1-2 sentences (Kokoro `af_heart`).
- **Max stops talking when someone starts talking** (barge-in), from the research. Small; one test.
- Honest wait: Max searches first, so ~3-8 s to answer; the thinking face covers it.

## 12b Results (7 Dec 2026)

**What works (simulator):** "Max, when is the launch?" in the call → Max perks up, then **thinks** (bubble) → the
**same agent as the chat** runs in voice mode → the full answer with sources appears in the meeting chat, starting
with *🎤 Karthi asked in the call: "..."* → Max **says** the short line (Kokoro `af_heart`), his mouth following his
voice → back to listening. Someone talks over him → he stops at once ("stopped, someone spoke"). The call page has a
**Chat tab** (the real chat view: cards and buttons work, "@Max ..." can be typed during the call) next to "What Max
heard".

**Voice mode = switches on the same agent:** read-only tool allow-list (a new tool is never usable by voice by
accident); no Working card, Continue, "Log it?", follow-up window or queued text; `[calls]` budget; AI metered under
`calls`; the meeting skill (`skills/meeting_voice.md`) only in voice runs; the last `voice_transcript_lines` (40)
of the call as their own prompt block (never stored). The `SPOKEN:` line is split off before the checks and never
reaches the chat, run row, audit or memory; Max only says it if its numbers are in the checked answer and the checks
changed nothing, else "The answer is in the chat." One question at a time per call; too old → chat only. Late
joiner: anyone in the call (asker included) not in the chat, or unknown → no chat history, summary or people facts.
After a restart a voice run gets a short chat note.

**New settings `[calls]`:** `spoken_words` 35 · `voice_wait_s` 20 · `voice_steps` 6 · `voice_seconds` 30 ·
`voice_cost_usd` 0.02 · `barge_in_ms` 300 · `speak_timeout_s` 10 · `voice_transcript_lines` 40 ·
`asked_line_chars` 300.

**Found and fixed while building:** the 12a "I'm listening" notice never reached the meeting chat (wrong message
type in `max/app.py`); Kokoro took 11-13 s for one line while Max was reading PDFs at start-up (browser tests get
`speak_timeout_s = 60`; real use keeps 10 s, then chat only).

**Code review (separate, once): 2 important + 4 minor + 4 nits, all fixed:** an asker in the call but not in the
chat got chat history (privacy) · a spoken line could repeat what the checks had corrected · barge-in could fire on
a sentence that ended as Max started · an answer delayed behind a long typed task could still be spoken · people
without an id weren't counted for privacy · an inline `SPOKEN:` could reach the chat · face, door clock, a fixed
limit, empty call id.

**Tests:** unit **1,563 passed** (2 min 38 s). Browser: **43 of 44 passed** (25 min); the one failure was a test timing issue (on a
busy PC Max's Working card showed first and the test read it before it turned into the answer); the answer tests now
wait for the finished answer: **4 of 4 passed** on the rerun.

**Left:** Karthi's live try with the real voice + the echo test (office quiet; laptop speakers).
