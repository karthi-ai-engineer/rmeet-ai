# Max Meeting: Max's side (Parts 2, 3, 5) - PROPOSED 4 Dec 2026, after research + plan review

Karthi, 4 Dec 2026: build **Max's side first**; the Teams side (simulator now, C# gateway with the real tenant later)
plugs in through a small, loose connection. Agreed so far: not-live transcription, the AI decides "called /
follow-up / not for Max", meetings have their own limits ("we will extend it however much we want"), the pop-up and
chime come after the sentence ends.

How this plan was made (CLAUDE.md step 0): three research agents (our own code and docs; outside facts on the Teams
media platform, voice detection, Gemini audio, addressee detection, barge-in, Twilio / Recall.ai / Pipecat / LiveKit;
how AI participants should answer in meetings), then a separate plan review (23 findings, all handled below).
**(Karthi to decide)** marks where research changes something already said.

## Karthi's answers (4 Dec 2026, after the review)
- **Don't overthink the early stage.** Audience for now = **everyone in the meeting**; rules for outside guests and
  who may trigger actions are decided later, elsewhere. (Part 5 §2-3 guest lines: LATER.)
- Spoken line checked against the checked chat answer: "maybe yes" (kept, simple).
- **Limits: no separate meeting pool now.** Calls may be unlimited in future; numbers get adjusted in the settings
  file when needed. (Part 3 §7: LATER.)
- **Transcription: Gemini 3.1 flash-lite, agreed.** `docs/decisions.md` updated.
- **The input voice pipeline is ON HOLD** (Karthi, 4 Dec): sentence cutting (Silero VAD proposed) and "was Max
  called?" (name filter + AI proposed) get their own discussion later. Until then the input is simply "voice".

## How deep for now (Karthi, 4 Dec 2026)
"This is a simulation; we check that the product works. With the real Teams tenant (Entra ID) we work through the
failures professionally." So:
| Now, in the simulator | Later, with the real tenant |
|---|---|
| The main flows work end to end: join, hear, "for Max?", answer by voice + chat, talked over, pause, note that, what did I miss | Lobby, removed by organizer, alone / idle timeouts, other companies' meetings |
| **One simple failure rule:** anything fails or takes too long -> Max goes back to listening, says nothing wrong, and (if he was called) a short note goes to the chat | The detailed failure table (Part 3 §6), retries, per-step timeouts |
| Product rules that are cheap now and hard to add later: the audience / outside-guest rule, guests can't trigger actions, the spoken line is checked, separate meeting limits, never keep audio | Reconnect with resend, frame de-duplication, connection security key, two-joins guard |
| Fast tests for the main flows + the quality tests | The edge-case tests for the later items; the real-tenant spike checklist (Part 2) |

---------------------------------------------------------------------------------------------------------------------
## Part 2: the connection (call media only)

**What travels where**
| Path | Carries | Why |
|---|---|---|
| **Existing Bot Framework chat path** | Meeting chat: full answers, sources, cards, approvals, Pause / Resume buttons, 👍/👎 | Already built and tested; real Teams contract (`max/app.py`, `09-cards.md` Part 3) |
| **New call connection** (one WebSocket per call) | Audio in and out, who is speaking, recording state, Max's face | The only new thing a call needs |

**Audio format (matches Teams exactly, so the gateway just copies bytes):** 16 kHz, mono, 16-bit PCM, 20 ms
frames (640 bytes), both ways (Microsoft Learn, real-time media concepts, May 2026). Teams has no 24 kHz: Max turns
Kokoro's 24 kHz into 16 kHz himself. Audio frames are binary with a small header (speaker number, sequence number,
ms since join); control messages are JSON.

**In: call side -> Max**
| Message | What |
|---|---|
| `hello` | session id, meeting id; on reconnect also the last sequence number |
| `participant` | speaker number -> Teams user id (or none for anonymous), name, inside / outside the company; sent again on every change |
| `audio` | one speaker's 20 ms frame (Teams gives up to 4 loudest speakers separately) |
| `recording_status` | the "Max is listening" notice really turned on (or failed) |
| `played` | Max's audio was played up to this mark (what people actually heard) |
| `lobby` / `removed` / `ended` | Max waits in the lobby / was removed / the call is over |
| `ping` | every 5-10 s |

**Out: Max -> call side**
| Message | What |
|---|---|
| `join` / `leave` | join this meeting (join link from the `meetings` table) / leave |
| `recording` | turn the notice on / off |
| `say` | Max's voice (id, audio frames, the words) with marks |
| `clear` | stop Max's voice now and drop what is queued; reply with what was not played |
| `face` | the tile animation: listening / heard you / thinking / speaking / oops / asleep / hello / bye |
| `ping` | every 5-10 s |

**Rules**
- **No audio is used until `recording_status` says on.** If it fails, Max says so in the meeting chat and stays deaf.
- **One call per meeting:** a second `join` for the same meeting is ignored (never two Max tiles). Frames are
  de-duplicated by session + sequence number (reconnects resend).
- The connection is secured with a secret key from `.env`; only the call gateway may connect.
- **Restart / reconnect:** call state (people, pause, recording, last sequence) is kept in SQLite; the gateway keeps
  the call up a few seconds and resumes with the session id. Until the people list is known again, Max's audience
  is empty (he shares nothing, see Part 5 §2).
- The call side plays Max's audio at normal speed and keeps only a small buffer; Max may send faster.

**Join and leave rules (LATER, real tenant)**
| Case | Rule |
|---|---|
| Who makes Max join | Only meetings of our own company where Max was added (Part 1); meetings hosted by another company: not in this version |
| Lobby | waits up to 5 min (setting), then gives up with a note in the meeting chat |
| Removed by the organizer | leaves and does not rejoin that meeting |
| Alone in the call | leaves after 5 min (setting) |
| `ended` never arrives | leaves after 10 min with no audio at all (setting) |

**Risk to test first on the Teams side:** Microsoft calls its real-time media bots "not recommended for AI agent
scenarios" (Microsoft Learn, 2026); C#/Windows only; the media library must stay under 3 months old. A 1-2 day spike
with the real tenant comes before the C# gateway, with this checklist (things the simulator cannot test): real audio
quality, the "4 loudest speakers" behaviour, Max's voice leaking back from someone's loudspeaker (he must not
interrupt himself), the recording notice, the lobby, Confirm buttons for guests, the face drawn as video.

---------------------------------------------------------------------------------------------------------------------
## Part 3: hearing

**1. Cutting sentences (per speaker)** - ✅ AGREED (Karthi, 5 Dec 2026)
- **Silero VAD** (a tiny free local model: about 2 MB, under 1 ms per piece on one CPU thread, MIT licence) finds
  speech and quiet. Better than simple volume rules in noise; Pipecat and LiveKit use it.
- A sentence ends after **1 s of quiet** (Karthi's number, a setting).
- A sentence longer than **30 s** is cut anyway (setting), so a monologue never grows without limit.
- Later, only if tests show people being cut off mid-thought: add Smart Turn v3 (a second small local model that
  judges "is the sentence finished?"). Not in the first build (lean).

**2. Transcribing the sentence** - **(Karthi to decide: conflicts with `docs/decisions.md`)**
- `docs/decisions.md` today: faster-whisper (local) first, Gemini only as fallback. Karthi said on 4 Dec "use the
  transcribe model".
- Proposal: `transcribe(audio, hints)` in `max/llm/` (only it knows the provider). **Its own settings, provider-
  neutral:** transcription provider, model, backup model, language (English first), time limit. They do not follow
  chat Max's models (today chat Max's backup is 3.5 flash-lite, and Qwen has no audio at all).
- First choice **Gemini 3.1 flash-lite, pinned**: about 1.3 s per short clip, about 6% word errors in one public
  test, about $0.06 per hour of speech. Team names and "Max" go in as hints. **Not 3.5 flash-lite:** a public test
  found it 3.5 times worse on transcription. Local models (Parakeet, faster-whisper) are the swap and the backup
  candidate; the same accuracy test runs on all of them.
- **Text only is kept, never audio.** Audio does go to the transcription provider and is not stored there by us;
  the "Max is listening" notice says so (outside guests are heard too).
- Each transcript line gets an id, the speaker, and the time in UTC (shown in the team's time zone).

**3. "For Max?" (called / follow-up / backchannel / not for Max)** - ✅ AGREED (Karthi, 5 Dec 2026)
- Research: even strong AI models are weak at the open question "should I speak now?" (Interspeech 2026: 8 models
  "consistently fail"); they do well when the assistant is called by name and the AI sees the previous turns (Apple
  research, 2024: 20-40% fewer false alarms).
- Two layers:
  1. A sentence goes to the AI check if it contains **"Max" or a sound-alike** (Macs, Mack, Mags), or comes within
     the **follow-up window** after Max spoke (20 s, setting).
  2. **The AI decides** with the last few lines: called / follow-up / not for Max.
- Honest note: layer 1 is a small word list, which Karthi wanted to avoid. Its risk is a missed name (the
  transcriber writes "Mats"). We measure the missed-name rate on labelled clips (target: under 3%, setting-free
  test number); if it is too high, every sentence goes to the AI instead (costs about $0.10 per meeting hour more).
- The pop-up and chime play when the AI says "called", so "the max budget" never makes Max pop up.
- A video or music played in the meeting that says "Max": the AI check usually says "not for Max"; a test covers it.

**4. Talked over** (simplified after review)
- Someone speaks for **0.5 s** (setting) while Max talks -> `clear`: Max stops, shows "oops", and listens.
- **No carry-on** after a backchannel (would need extra pause/resume messages; lean). The full answer is in the
  chat anyway.
- Max's record of the conversation keeps only the words people actually heard (`played` marks).

**5. Speed (honest, after review)** from the end of the question to Max's first words:
| Piece | This laptop (i5) | Server / Omen |
|---|---|---|
| End of sentence (1 s quiet) | 1 s | 1 s |
| Transcription | ~1.3 s | ~1.3 s |
| "For Max?" check | ~0.5 s | ~0.5 s |
| Answer: search + model + checks (meeting mode: fewer steps) | ~2-4 s | ~2-4 s |
| First spoken sentence (Kokoro) | ~1 s | ~0.3 s |
| **Total** | **~6-8 s** | **~5-7 s** |
- The pop-up, chime and thinking bubble show about 2.5 s after the question ends, so people see he is working.
  This is slower than a phone assistant; it is the price of "accurate first". To be measured, not promised.

**6. Time limits and failures (LATER, real tenant; now only the simple rule above)**
| What fails | What happens |
|---|---|
| Transcription error or over 5 s | the sentence is marked as a gap in the transcript; Max does nothing (he can't know if he was called) |
| "For Max?" check error or over 3 s | Max does nothing; logged |
| Answer error or over 12 s after "called" | Max says "Sorry, I couldn't get that. I'll post it in the chat if I find it." The face goes back to listening; the chat gets the answer later or a short note |
| Meeting limit reached | one note in the meeting chat: "Max reached today's meeting limit and is now chat only"; face goes asleep |
- The face never stays stuck on "thinking" or the orange border: every path ends in listening.

**7. Limits (fixes review #4)**
- A new `[calls]` section in `limits.toml` (`[meetings]` is already used by booking): AI calls and dollars per day
  for meetings, **a separate pool in `meter.check()`** (chat Max's 1,000 calls a day are never used by meetings).
- Per meeting hour, 4 people talking (starting estimate): transcription ~600 calls (~$0.06-0.08), "for Max?" checks
  a few dozen (~$0.01), answers ~10-20 (~$0.05-0.20). Every call metered (`kind="stt"`, `"meeting_check"`, `"tts"`).
- The meter re-reads the whole day's log on each check today: too slow for live calls, to fix (running totals).
- The daily cap resets at midnight team time, also mid-meeting.

**8. Pause / Resume (existing buttons in the meeting chat)**
- On Pause: drop the audio coming in, drop sentences still being transcribed, `clear` Max's voice, face asleep. The
  Teams recording notice stays on while Max is in the call (decided by the Teams spike; simplest and honest).
- Clicks are idempotent: a double click or Pause while paused does nothing more.
- Words said in the moment before the click lands may be transcribed (under 1 s); accepted and stated in the notice.

**9. The transcript (basics; the after-meeting part is Part 6)**
- Kept in Max's database under the meeting's place (`chat:<meeting chat id>`); readable only by meeting members.
- Kept for a set number of days (setting), then deleted; "forget this" and the notes' "Forget a part" also cover
  transcript lines (`max/memory/forget.py` is extended).
- Not used by search or people facts until the meeting notes are approved (`09-cards.md` Part 3); "What did I miss?"
  may read it live (Part 5 §6).

---------------------------------------------------------------------------------------------------------------------
## Part 5: answering in a meeting - ✅ AGREED (Karthi, 4 Dec 2026)
Research: Alexa "be brief" (one or two breaths, details to the screen); Google conversation design (lists on
screen); **Jarvis** (Univ. of Washington, Oct 2026: a speaking AI in group talks; spoken answers capped at ~25 words;
showing the source on screen raised trust from 2.5 to 4.7 of 5; the top complaint was **repeating himself**);
Microsoft Facilitator (chat only, tasks need a human "Accept", outside guests excluded); Copilot and Gemini in Meet
(private catch-up for late joiners); CHI '25 / '26 (ask before acting, private by default, easy to switch off).
No product clearly **speaks** answers in Teams today: that is Max's difference, and his risk.

**1. Two outputs from one answer (no second AI call)** - spoken length AGREED (Karthi, 4 Dec): 2 sentences, ~35 words; voice/chat split + spoken numbers checked AGREED (4 Dec)
| | Voice | Meeting chat |
|---|---|---|
| What | The main point + where it's from: "Launch moved to 8 January; Prince decided it on 1 December. Details are in the chat." | The full answer, sources, AI label, files, cards (as today) |
| Size | **At most ~35 words, 2 sentences** (setting) | Normal |
- The model writes one extra line (`SPOKEN: ...`) next to the existing `STATUS:` line; code splits it off and removes
  source markers.
- **The spoken line is checked too (review #8):** every number and date in it must appear in the final, checked chat
  answer (rounding allowed: "about 2,700" for 2,684). If the chat answer was fixed by the checker, or the spoken line
  fails, or the answer is "not sure" / partial, Max speaks a fixed line instead: "The answer is in the chat." /
  "I couldn't find that; what I have is in the chat."
- Speaking style: answer first; round numbers aloud, exact numbers in the chat; dates as people say them ("Monday
  the 8th", team time zone); first names; no "great question"; no repeating the question; **never repeat what was
  already said** in the last few minutes (the recent transcript is in the prompt).

**2. Audience: who may hear what (review #7, #18)**
- **Audience = everyone in the call now + the meeting chat members.** Anonymous guests and outside people count.
  With anyone outside the company present, Max uses only what everyone may see (the existing audience rule).
- If the call's people list is unknown or stale (after a restart, before the first `participant` message), the
  audience is **empty**: Max shares nothing from team places until it is known.
- The audience is checked again just before speaking; if someone joined in between, the answer is checked again.
- Private to the asker: only when the speaker is a known, signed-in company member; the answer comes only from what
  that person may see and goes to their **1:1 chat**. Said neutrally in the room: "I'll send you the details
  directly." Nothing private is ever said aloud.

**3. Actions by voice ("Max, note that ...")** - AGREED (Karthi, 4 Dec: "we need human in the loop"): only "note that" by voice, always a confirm card
- Proposal for the first version: **only "note that"** (a decision or task) by voice; "assign" and "book a
  follow-up" by voice later (they work in the chat already).
- Always a **card in the meeting chat** that shows the transcript line it came from; **a spoken "yes" is never an
  approval.** Voice says only: "Noted: it's in the chat to confirm."
- Only company members may ask for actions; a guest's request gets "I can only take notes for the team members."
- The Confirm button shows only for the person who asked (Teams user-specific views).
- A decision may cite a transcript line as its source (today `check_decision` needs a chat message's exact words).
- The after-meeting notes skip decisions already confirmed during the meeting (no double logging).

**4. Several questions at once** - AGREED (Karthi, 4 Dec): one at a time, first come first served; **Max says "One
moment, Rachitaa" aloud** when someone has to wait; still waiting after ~20 s -> chat only; typed "@Max" -> chat
answer, voice only for spoken questions. Merging similar questions: not now.
- One at a time, first come first served; a question still waiting after ~20 s (setting) is answered in the chat
  only. (Lean: no "One moment, Rachitaa" line and no "newer question replaces older" in the first version.)
- A question both typed ("@Max") and spoken: the typed one is a normal chat answer; voice answers only spoken ones.
- In a meeting chat, Max answers typed messages only when @mentioned (no 10-minute chatty follow-up window there).
- Meeting mode has its **own tighter budget** (about 12 s, fewer steps; settings); no "Working on it", "Continue" or
  "I'll answer after the current one" in the call; no "please ask again" after the meeting ends.

**Max's voice: AGREED (Karthi, 4 Dec): Kokoro `af_heart`** (calm, clear; local, free; sent at 16 kHz). Chosen from
`max-voice-options.html`.

**5. Talked over (AGREED 4 Dec):** see Part 3 §4 (stop, oops, listen; full answer in the chat).

**6. "What did I miss?" (AGREED 4 Dec)** -> a new tool reads the stored meeting transcript, allowed only if the asker is in or
invited to the meeting; the answer goes to their **1:1 chat**; nothing is said in the room.

**7. Switching Max off:** the existing **Pause** button in the meeting chat (anyone in the meeting, socially
neutral). Not in this version: a separate "chat only" mode (decide after real use).

---------------------------------------------------------------------------------------------------------------------
## Part 6: after the meeting - ✅ AGREED (Karthi, 4 Dec 2026)
Research (our code + outside): products give a short recap + next steps; short summaries are more accurate (CJR,
Aug 2025: ~200 words almost no invented facts, ~500 words missed half); people want links back to the transcript;
tools that email everyone by default get complaints. Reuse: decisions log, task owner cards (OK / Change date / Not
mine), jobs, forgetting. Missing: transcript store, notes maker, transcript lines as sources.
- **Format AGREED (Karthi, 4 Dec): options 2 + 3 merged**: colour title bar, short recap, ✅ Decided, 📌 Next steps as
  a what / who / by table ("not clear" when no owner was said), ❓ Still open; every item links to its transcript
  moment; "AI summary" label. Fixed format (`max-summary-options.html`, first box).
- **Where: the meeting chat, straight away** (Karthi, 4 Dec; no organizer review step first).
- **Saving (AGREED, Karthi 4 Dec; human in the loop):** tasks -> each owner's existing card (OK / Change date / Not
  mine); decisions -> one **"Save decisions"** button on the summary card, anyone from the meeting, first click wins.
  Nothing is saved without a person agreeing.
- **Transcript kept 30 days** (setting), then deleted (AGREED).
- **No email** (AGREED): the Teams meeting chat is enough; no follow-up email.
- Part 6 status: ✅ AGREED (4 Dec 2026).
- **Next extension after meetings work: 1:1 calls with Max** (Karthi, 4 Dec): the same call pipeline with two people;
  audience = that person.

---------------------------------------------------------------------------------------------------------------------
## Tests (named; for now only the main-flow ones and the quality tests, the rest with the real tenant)
| Test | Covers |
|---|---|
| `test_no_audio_used_before_recording_notice_is_on` | recording proof |
| `test_second_join_for_same_meeting_is_ignored` / `test_reconnect_resends_frames_without_duplicates` | double events |
| `test_restart_mid_meeting_keeps_pause_and_empties_audience_until_people_known` | restart |
| `test_anonymous_guest_joins_mid_answer_answer_rechecked_before_speaking` | audience, outside people |
| `test_guest_voice_action_refused_member_note_that_card_cites_transcript_line_once` | who may act, no double logging |
| `test_spoken_line_number_not_in_checked_answer_falls_back_to_chat_line` | AI mistakes |
| `test_transcribe_error_and_timeout_mark_gap_and_face_returns_to_listening` | unclear results |
| `test_answer_timeout_says_sorry_line_and_never_sticks_on_thinking` | unclear results |
| `test_meeting_hour_of_calls_does_not_block_chat_daily_cap` | limits |
| `test_pause_drops_in_flight_sentences_and_clears_voice_double_click_idempotent` | pause |
| `test_talked_over_after_half_second_clears_voice_and_history_keeps_only_played_words` | talked over |
| `test_thirty_second_monologue_is_cut` | bad input |
| `test_lobby_timeout_alone_timeout_and_removed_never_rejoins` | join / leave |
| `test_what_did_i_miss_only_for_members_and_goes_to_1to1_chat` | privacy |
| `test_forget_removes_transcript_lines` | forgetting |
| Quality (real AI, any model): transcription word errors and names; "for Max?" on labelled clips (called, follow-ups, "the max budget", "max out", a video saying "Max", missed names) | what the AI may get wrong |
- **Part 7 AGREED (Karthi, 5 Dec 2026):** the tests above + the quality clips; **don't hold back on test cost** for
  Max Meeting. Test voices: **Kokoro reads every person's lines (Karthi included), one voice per person, and the
  simulator labels each voice as that person** ("this is Karthi speaking"), as a real call does. No recordings
  needed, no new model.
- Voices for tests: a short meeting script (Prince, Rachitaa, Karthi) rendered by Kokoro, one voice per person.
  (Real recorded clips: only if Kokoro's clean speech later makes the scores look too good; not needed now.)
- **Test cost:** fast tests offline and free (seconds); the recorded-meeting run ~2-3 min per run with Kokoro on CPU;
  quality tests ~50 clips, about $0.05 per run on flash-lite, run alone. OK for this laptop with the light settings.

## Where the code lives (Part 8) - ✅ AGREED (Karthi, 5 Dec 2026)
| Place | What |
|---|---|
| `max/calls/` (already reserved in `docs/decisions.md` §6) | the call connection, call state, sentence cutting, "for Max?", speaking, talked over |
| `max/llm/` | `transcribe()` and `speak()`: the only place that knows the providers |
| `voice/server.py` | Kokoro voice server, ported from the prototype (`../max-demo/local_tts/`, read only) |
| `teams_sim/cloud/calls.py` | the simulator's call side |
| `max/meetings/` | stays for booking and briefs |

## After Karthi decides
Mark the replaced lines in `01-overview.md` (1 s quiet / every sentence to the AI / speak the first sentence early /
4-6 s / ~$0.20 and 1,200 calls) as replaced by this file; update `docs/decisions.md` (transcription).
