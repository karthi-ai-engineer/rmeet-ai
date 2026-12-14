# Step 12a contract: Max hears (for the two builders)

Written by the lead before building (7 Dec 2026). Plan: `step-12.md` (review fixes win). Builders follow this file;
a change here goes through the lead. **Nothing in this file is Gemini-only**: the same messages work with the real
audio door (C#) later.

## 1. Who builds what (never the same files)
| Owner | Files |
|---|---|
| **Builder 1 · Max side** | `max/llm/backend.py`, `client.py`, `gemini.py`, `openai_compat.py`, `backends.py`, `config.py` · `max/calls/*` (new) · `max/store/meetings.py` (lookup helper) · `ai_usage/meter.py`, `ai_usage/dashboard.py` · new unit tests `tests/unit/test_hear*.py`, `test_calls_*.py`, `test_meter_calls.py` |
| **Builder 2 · simulator + voice** | `voice/__init__.py`, `voice/server.py` · `teams_sim/cloud/calls.py`, `teams_sim/server.py` (router, Origin) · `teams_sim/web/src/CallScreen.tsx`, `src/call/*` (worklets), `App.tsx` (call view), `CalendarScreen.tsx` (Join), `api.ts` · tests `tests/unit/test_sim_calls.py`, `test_voice_server.py`, `tests/e2e/test_call_e2e.py` (own browser fixture inside the file) |
| **Lead (shared files)** | `max/app.py` (socket route + wiring), `limits.toml`, `limits.py`, `requirements.txt`, `.env.example`, `run.py`, `tests/unit/conftest.py`, `tests/unit/test_boundaries.py`, `tests/e2e/conftest.py`, `tests/e2e/fake_ai.py`, `docs/decisions.md`, this file |

## 2. Programs and settings
| Program | Port | Notes |
|---|---|---|
| simulated Teams | 5100 | as today |
| Max | 3978 | + WebSocket `/calls/media` |
| **voice server** (`python -m voice.server`) | **8400** (`VOICE_PORT`) | started by `run.py start`; **not fatal**: if it fails or has no model files, `start` warns and goes on |

**`.env` names (values never in git):**
- `HEAR_PROVIDER`, `HEAR_MODEL`, `HEAR_FALLBACK_MODEL`, `HEAR_API_KEY`, `HEAR_BASE_URL`. An empty one falls back to
  the matching `LLM_*` **only when the provider is the same** (a Gemini key never goes to another provider).
  Missing hearing settings never break chat Max (own settings class, like `TeamsSettings`).
- `VOICE_URL` (default `http://127.0.0.1:8400`), `VOICE_NAME` (default `af_heart`).
- `CALL_SOCKET_KEY`: if `.env` has none, `run.py start` makes a random one per start and gives it to the simulator
  and Max. Sent only as the header `X-Max-Call-Key`, never in a URL. Masked in logs.
- `TTS_PROVIDER` / `LOCAL_TTS_URL` (Step 0 leftovers, unused) are removed from `.env.example`.

**`limits.toml [calls]`** (every line has a `# why` comment; the lead adds them; live edits apply without restart):
`quiet_end_s = 1.0` · `max_sentence_s = 30` · `min_speech_s = 0.3` · `min_loudness_dbfs = -45` ·
`voice_start = 0.5` · `voice_end = 0.35` · `name_sounds = ["max", "macs", "mags", "mack", "maks", "marks"]` ·
`followup_window_s = 20` · `check_lines = 6` · `hear_timeout_s = 5` · `check_timeout_s = 5` ·
`transcript_lines_kept = 300` · `daily_budget_usd = 0` (0 = off) · `transcribe_usd_per_min = 0.006` (only for
providers that bill audio by time) · `mute_mic_while_playing = true` · `join_early_min = 15` (simulator: how early a
meeting can be joined).

**Libraries (pinned by the lead):** `kokoro-onnx`, `soundfile`, `scipy`, `websockets`, `python-multipart`.
**Model files (not in git):** `voice/models/kokoro-v1.0.onnx`, `voice/models/voices-v1.0.bin`,
`voice/models/silero_vad.onnx`. `run.py models` fetches them with a sha256 check (or copies Kokoro from a local copy of the
earlier prototype when one is next to the repo).

## 3. Call socket: simulator (stands in for the audio door) ↔ Max
`ws://127.0.0.1:3978/calls/media`. Max refuses (close 4403) when: the host is not this PC, a forwarded header is
present, or `X-Max-Call-Key` is wrong. Checked inside the handler (the HTTP guard does not cover sockets).

**Audio frames (binary, both ways):** a 16-byte header, little-endian, then PCM16 mono 16 kHz.
| Bytes | Field |
|---|---|
| 0 | version = 1 |
| 1 | kind = 1 (audio) |
| 2–3 | `speaker` (u16): the `index` from `participant`; **0 = Max** (only Max → door) |
| 4–7 | `seq` (u32), per speaker, starts at 0 |
| 8–15 | `ms` (u64): milliseconds since the call started, on the door's clock (**all hearing timing uses this, never the wall clock**) |
| 16– | 640 bytes = 20 ms (a last frame may be shorter, never odd) |

**Control messages (JSON text):**
| Direction | Message | Meaning |
|---|---|---|
| door → Max | `{"type":"hello","call_id","chat_id","join_url","started_utc"}` | first message. Max looks the meeting up by `chat_id` (then `join_url`); unknown meeting or a call already running for it → `leave` + close |
| door → Max | `{"type":"participant","index","user_id","name","joined":true/false}` | people come and go; `user_id` is the AAD id, or `guest:<n>` for unknown people |
| door → Max | `{"type":"recording_status","on":true/false}` | **no audio is used before `on:true`** (frames before that are dropped) |
| door → Max | `{"type":"played","seq"}` / `{"type":"ended"}` / `{"type":"ping"}` | Max's audio finished playing (12b) / call over / keep-alive |
| Max → door | `{"type":"join"}` then `{"type":"recording","on":true}` | Max is in; asks Teams to show "recording / transcribing" |
| Max → door | `{"type":"face","state","move"}` | `state`: `listening` · `heard` · `thinking` · `speaking` · `asleep`; `move`: `hello` · `bye` · `perk` · `oops` · `stretch` · `nod` or null. `heard` = pop up + orange border + chime (the page draws it) |
| Max → door | `{"type":"heard","line":{"n","speaker","name","start_ms","end_ms","utc","text","for_max":"called"/"follow_up"/null}}` | **simulator-only developer view** of what Max understood (the real door ignores it) |
| Max → door | `{"type":"leave","reason"}` · `{"type":"say",...}` / `{"type":"clear"}` (12b) · `{"type":"ping"}` | |

## 4. Max side (Builder 1)
- **`LLM.hear(pcm16: bytes, hints: list[str]) -> Heard`** with `Heard(text: str | None)`; `None` = no speech.
  Wraps PCM as WAV (stdlib `wave`). Uses **wording A** from the risk check (names + "reply exactly NO_SPEECH" in the
  user message). Provider-neutral rules in `client.py`: `NO_SPEECH`, empty, filler only (`um`, `uh`, `hmm`, `hum`,
  `mm`), or no Latin letters → `None`. **An empty reply here is not an error** (opt-in; the default "empty = error"
  path and `test_empty_answer_counts_as_failure` stay). Own time limit `hear_timeout_s`; one try per model, backup
  model on error/time-out; failure → `None` + a log line (never crashes a lane).
- **`Backend.transcribe(wav: bytes, prompt: str, model: str, timeout_s: float) -> Result`**: Gemini = WAV inline
  (`contents()`, thinking minimal); `openai_compatible` = multipart `POST {base}/audio/transcriptions`
  (`model`, `file`, `prompt`), cost from `transcribe_usd_per_min` × seconds.
- **Meter:** source `calls`; kinds `stt` (hearing), `meeting_check` (was Max called?); local voice is not metered.
  Source `calls` does **not** count toward chat Max's daily caps; `daily_budget_usd` caps it when > 0. Totals are
  kept up to date by reading only new lines of each usage file (remember the offset), so other programs' writes
  still count.
- **`max/calls/`**: `socket.py` (guard + message loop: one reader, a queue per speaker capped at 2 s of frames,
  drop-oldest + log, one sender) · `vad.py` (Silero ONNX, 512-sample windows with the 64-sample context, state per
  speaker, `onnxruntime` only, no torch; a `Detector` protocol so tests use a fake) · `lane.py` (1 s quiet ends a
  sentence, 30 s cap, `min_speech_s` + loudness gate before `hear`) · `transcript.py` (lines merged by `start_ms`;
  `utc` = `started_utc` + ms on Max's `Clock`; last `transcript_lines_kept` in memory only; **audio never written to
  disk**) · `called.py` (name or `name_sounds` as a word, or within `followup_window_s` after Max spoke → one AI check
  with the last `check_lines` lines; reply one word `CALLED` / `FOLLOW_UP` / `NOT_FOR_MAX`; the prompt starts with
  `Decide whether the LAST line was spoken to Max`) · `service.py` (`Calls`: one call per meeting, sends `join`,
  `recording`, `face` and `heard`; posts **one chat notice** in the meeting chat when it joins:
  *"👋 I'm listening in this call. Say "Max" to ask me something. I keep text only, never the audio."*).
- In 12a a called line shows `heard` and goes back to `listening` after 1.5 s (12b answers it).
- Entry for the lead's wiring: `Calls(hear_llm, check_llm, meetings, chat_out, clock, limits)` and
  `async Calls.handle(websocket)`.

## 5. Simulator side (Builder 2)
- **Voice server** `voice/server.py` (FastAPI, port 8400, models loaded lazily, one synthesis at a time):
  `GET /health` → `{"ok":true,"model":true/false}` · `GET /voices` · `POST /speak {"text","voice"}` →
  `audio/wav` **16 kHz mono PCM16** (resampled with `scipy.signal.resample_poly(x, 2, 3)`); no model → 503.
  No imports from `max` or `teams_sim`.
- **`teams_sim/cloud/calls.py`**: one call per meeting. `POST /api/calls/join {"event_id","as"}` → refused (403)
  for people not invited, (409) for an ended meeting or earlier than `join_early_min`; a second join returns the
  same call. On the first join it opens the Max socket (`hello`, `participant`s, then `recording_status on:true`
  when Max sends `recording`). Browser socket `/api/calls/{call_id}/live?as=<user>`: the tab's mic frames in (the
  sim adds the header and the speaker index), Max's `face`/`heard` and people's voices out. **Origin checked**:
  refused only when an `Origin` header is present and is not this server. A second tab with a live mic for the
  same person replaces the first (`replaced`). **Simulated people:** `POST /api/calls/{id}/say {"as","text"}` →
  voice server (each person their own voice) → frames streamed in real time on that person's lane and played on
  the page. Async only; no thread touches the shared SQLite connection.
- **Call page** `?view=call&event=<id>`: tiles (people + Max with `MaxCharacter`, agreed animations: ripple
  listening, perk + orange border + chime on `heard`, pop in + wave on join), mic via an AudioWorklet at 16 kHz
  (check `ctx.sampleRate`, small resampler fallback), mic muted while any voice plays (+300 ms) when
  `mute_mic_while_playing`, a "make someone say…" box, the developer transcript panel ("What Max heard", lines
  marked *for Max*), Leave button. Worklets live in `src/call/` (Vite `?url`). `resume()` the AudioContext on the
  Join click. Calendar **Join** opens this page (today it opens the chat).

## 6. Tests the builders must write first (names from the plan)
Builder 1: `test_hear_no_speech_is_not_an_error`, `test_hear_filler_and_non_latin_count_as_no_speech`,
`test_hear_on_openai_compatible_uses_audio_transcriptions`, `test_lanes_merge_by_start_time_even_when_transcripts_finish_out_of_order`,
`test_overlapping_speakers_both_lines_kept`, `test_short_or_quiet_clips_never_sent_to_transcribe`,
`test_thirty_second_sentence_is_cut`, `test_common_word_max_not_called`,
`test_followup_within_window_reaches_ai_check_and_after_window_does_not`,
`test_no_audio_used_before_recording_notice_is_on`, `test_call_socket_refuses_other_hosts_and_wrong_key`,
`test_second_hello_for_same_meeting_is_refused`, `test_unknown_meeting_is_refused`, `test_transcript_times_utc`,
`test_calls_source_does_not_use_chat_daily_cap`, `test_audio_never_written_to_disk`, `test_vad_real_model` (skipped
when the model file is missing).
Builder 2: `test_voice_server_health_without_models`, `test_speak_returns_16k_wav`,
`test_second_join_for_same_meeting_is_ignored`, `test_join_by_someone_not_invited_is_refused`,
`test_join_on_past_meeting_is_refused`, `test_second_tab_mic_replaces_first`, `test_browser_call_socket_checks_origin`,
`test_say_streams_frames_on_that_persons_lane`, e2e `test_join_call_and_max_hears_a_question` (fake mic file).

## 7. Added while building (accepted by the lead, 7 Dec 2026)
- Simulator extra routes: `GET /api/calls/meeting/{event}` (the lobby), `GET /api/calls/voice` (is the voice server
  there, with a model?), `POST /api/calls/{id}/leave`. The page's socket messages and its voice-frame format are
  listed in the `teams_sim/cloud/calls.py` docstring. A simulated person joins the call on their first `/say`.
- The call ends `[calls] end_after_last_leaves_s` (5 s) after the last real person leaves (a page reload rejoins).
- Max refuses a socket by accepting it and closing with 4403 (wrong host/key), 4404 (unknown meeting) or 4409 (a call
  already running for that meeting), after a `leave` message where the door can read it.
- `HEAR_MODEL` never falls back to `LLM_MODEL` (a chat model can't transcribe); for `openai_compatible` it must be
  set. Key and base URL fall back only for the same provider.
- Lines are released in start order: a line waits until every earlier-starting sentence is heard (a short sentence
  that ends inside a long one comes first). The call page sorts by `start_ms`.
- e2e: the fixture `on_pinned_day` moves the shared simulated time to 9:00 on the world's pinned day, so a test that
  needs the world's meetings ahead works whatever today's date is.

---

# Step 12b contract: Max answers and speaks (7 Dec 2026)

Decisions (Karthi, 7 Dec): **the same agent as the Teams chat**; the full answer with sources goes to the meeting chat
**first**, then Max **says 1-2 short sentences**; **Max stops when someone talks** (barge-in); the page keeps muting
the mic while a voice plays (setting `mute_mic_while_playing`, on; headphones → switch it off). Scout report: the
hook is `max/calls/service.py` `_was_called` (today: `heard` face, back to listening after 1.5 s).

## 8. Who builds what (never the same files)
| Owner | Files |
|---|---|
| **Builder 1 · Max side** | `max/agent/service.py`, `intake.py`, `checks.py`, `memory_cards.py`, new `max/agent/skills/meeting_voice.md` (or wherever `SKILLS` live) · `max/store/db.py` (migration), `max/store/runs.py` · `max/calls/*` · new `max/llm/voice.py` (+ export in `max/llm/__init__.py`) · unit tests: new `tests/unit/test_voice_runs.py`, `test_calls_speak.py`, edits in `test_calls_service.py`, and fake `intake` signatures in older tests if they break |
| **Builder 2 · simulator side** | `teams_sim/cloud/calls.py`, `teams_sim/web/src/CallScreen.tsx`, `src/call/player-worklet.js`, `src/call/audio.ts`, `src/api.ts` (if needed), `voice/server.py` (only if needed) · tests `tests/unit/test_sim_calls.py`, `test_voice_server.py`, `tests/e2e/test_call_e2e.py` |
| **Lead (shared files)** | `max/app.py` (wiring), `limits.toml`, `limits.py`, `tests/unit/conftest.py`, `tests/e2e/conftest.py`, `tests/e2e/fake_ai.py`, docs |

## 9. New settings `[calls]` (the lead adds them)
`spoken_words = 35` (longest spoken line) · `voice_wait_s = 20` (a called line waiting longer than this behind
another voice answer gets the chat answer only, no voice) · `voice_steps = 6` · `voice_seconds = 30` ·
`voice_cost_usd = 0.02` (a voice answer's budget; no Continue) · `barge_in_ms = 300` (a person speaking this long
while Max talks stops Max) · `speak_timeout_s = 10` (one voice-server request).

## 10. Max side (Builder 1)
- **`max/llm/voice.py`**: `Voice(url, name, timeout_s)` with `async speak(text) -> bytes` (PCM16 mono 16 kHz, the WAV
  header stripped) via `POST {url}/speak {"text","voice"}`; any error/time-out → raises `VoiceError` (callers fall
  back to chat only). Local, not metered. `VOICE_URL` / `VOICE_NAME` come from the hearing settings (`config.py`).
- **`Answers.answer_by_voice(inc, out, voice: VoiceRun) -> str | None`**: runs the normal `take` and waits for it;
  returns the **spoken line** only if the chat answer was posted (else `None`). `VoiceRun(transcript: list[str],
  call_people: frozenset[str])` lives in `max/agent/intake.py`. The transcript is **not** put into `Incoming` (the
  run row saves `asdict(inc)`; the transcript stays in memory only).
- **A voice run** (marked by `Job.voice`, not by `task_type`):
  - loads `meeting_voice.md` (the meeting skill: "you are in a live call; end with one line `SPOKEN: <= 35 words`,
    plain words, no sources, no lists; if the answer needs detail say 'The details are in the chat.'") **only for
    voice runs**; `instructions()` without the flag is unchanged;
  - the transcript reaches the prompt as **its own block** (`Situation.transcript`), after the chat history;
  - **read-only tools** (no post, plan, mail, meeting writes, jobs, forget, correct, decision offer, checklist,
    `ask_for_more_steps`); no Working card; no Continue (`pause_on_budget` off); no "Log it?" offer; **no 10-minute
    follow-up window** (`on_answer` not called); no "I'll answer after the current one" text; budget from `[calls]`;
    AI calls metered under source `calls`;
  - **late-joiner rule:** audience = chat members ∪ `call_people`; anyone in the call who is not a chat member →
    no chat history, no thread summary, no people facts (`Situation.late_joiner`);
  - **`SPOKEN:`** is split off the model's text **before** the answer checks (`split_spoken` next to `split_status`
    in `checks.py`); it never reaches the chat, the run row, audit rows or thread memory. Every number/date in it
    must appear in the checked final answer (`checks.numbers_in`), else the line becomes **"The answer is in the
    chat."**; longer than `spoken_words` → cut at the last full sentence that fits, or that fallback line. A model
    reply without a `SPOKEN:` line → the fallback line;
  - after a restart, `recover` posts a short chat note for a voice run (`runs.voice` column, new migration) instead
    of "please ask again".
- **`max/calls/service.py`**: `Calls(..., ask=None, voice=None)`. **`ask=None` keeps 12a exactly** (heard → listening).
  With `ask`, on CALLED / FOLLOW_UP:
  1. face `heard` (perk) at once, then `thinking`; the run starts in its own task (the transcript never waits);
  2. `Incoming(id=f"call:{call_id}:{speaker}:{start_ms}", text=line, conversation_id=chat_id,
     conversation_type="groupChat", asker_id/asker_name from the call's person)`; a guest (`guest:<n>`) is never the
     asker → face back to listening, nothing said;
  3. **one question at a time per call**: a second called line waits; if it waited more than `voice_wait_s` it gets
     the chat answer only;
  4. spoken line → `voice.speak()` → `{"type":"say","id":<n>,"text":<line>}` (developer view) → frames on
     **speaker 0**, 640 bytes, paced every 20 ms, `ms` on the door's clock (`door_ms` + real time since the door's
     last frame); face `speaking` while frames go out, `listening` when done;
  5. **barge-in:** while Max speaks, a person's lane voiced for `barge_in_ms` → stop the pacing at once, send
     `{"type":"clear","id":<n>}`, face `listening` (the chat answer stays);
  6. the follow-up window (`followup_window_s`) counts from when Max **finished** speaking;
  7. anything fails (no answer, voice server down, time-out) → face `listening`, nothing said (the agent already
     posts its own chat note when it fails).
- Typed "@Max" in the meeting chat during a call: unchanged (normal chat run).

## 11. Messages added (Max → door; the real C# door will do the same)
| Message | Meaning |
|---|---|
| `{"type":"say","id","text"}` | Max starts saying this line (simulator developer view; the real door ignores it). Max's audio follows as frames on speaker 0 |
| `{"type":"clear","id"}` | stop playing Max's voice **now** (barge-in); drop his queued frames |
| `{"type":"face","state":"thinking"/"speaking"/"listening",...}` | as in §3 |

## 12. Simulator side (Builder 2)
- `teams_sim/cloud/calls.py`: pass `say` and `clear` to the call's pages (today a no-op); Max's frames keep going to
  the pages as now.
- Call page: on `clear`, drop **only Max's lane** in the player (the worklet clears all lanes today → a lane-only
  clear); Max's tile follows `thinking` / `speaking` / `listening` (drawn already) and his **mouth follows his
  voice level**; the developer panel shows Max's spoken line ("Max said: ...", marked as Max). Mic mute while any
  voice plays stays (setting).
- Simulated people (`/say`) speaking while Max talks are how the barge-in is shown in the simulator (your own mic is
  muted while Max talks, unless the setting is off).

## 13. Tests to write first
Builder 1: `test_voice_run_posts_chat_answer_then_returns_spoken_line`, `test_spoken_line_never_posted_to_chat`
(also run row + audit + thread memory), `test_spoken_number_not_in_checked_answer_falls_back_to_answer_is_in_the_chat`,
`test_spoken_line_too_long_is_cut_or_falls_back`, `test_missing_spoken_line_falls_back`,
`test_voice_run_is_answer_only_no_cards_jobs_or_actions` ("Max, remind me…" by voice → no card, no job),
`test_voice_run_opens_no_followup_window`, `test_meeting_skill_only_in_voice_runs`,
`test_transcript_in_its_own_prompt_block_and_not_saved`, `test_call_person_not_in_chat_means_no_chat_history_used`
(+ no summary, no people facts), `test_voice_run_after_restart_gets_short_chat_note`,
`test_called_line_starts_voice_answer_and_max_speaks_on_speaker_0`, `test_ask_none_keeps_12a_behaviour`,
`test_second_call_waits_one_at_a_time`, `test_waited_too_long_gets_chat_only`, `test_barge_in_stops_max_and_sends_clear`,
`test_followup_window_counts_from_end_of_speech`, `test_any_failure_returns_face_to_listening_and_says_nothing`,
`test_no_voice_server_means_chat_only_answers`, `test_guest_never_asks`.
Builder 2: `test_say_and_clear_reach_the_page`, `test_max_frames_still_reach_the_page`, e2e
`test_join_call_and_max_answers_in_chat_and_speaks` (extend the 12a e2e: the meeting chat gets the answer; the page
gets `say` + Max's frames + `speaking` then `listening`).

## 14. Shared pieces the lead has done (7 Dec 2026)
- `[calls]` settings of §9 are in `limits.toml` / `limits.py` (`limits.get().calls.spoken_words`, ...).
- `tests/e2e/fake_ai.py`: when the **system** prompt contains the literal text `SPOKEN:` (so the meeting skill must
  contain it, and the normal chat prompt must not), a tool-enabled reply that ends with `STATUS:` gets
  `SPOKEN: I found it. The details are in the chat.` on its own line before the `STATUS:` line. `split_spoken` must
  accept the `SPOKEN:` line anywhere on its own line.
- `max/app.py` wiring is done by the lead **after** Builder 1 reports: `Calls(..., ask=lambda inc, voice:
  answers.answer_by_voice(inc, <ProactiveOut for the meeting chat>, voice), voice=Voice(VOICE_URL, VOICE_NAME,
  speak_timeout_s))`. Builder 1: keep those names, and add a unit test that builds `Calls` with fakes for both.
