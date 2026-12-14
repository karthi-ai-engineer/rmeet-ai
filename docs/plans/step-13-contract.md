# Step 13a contract: pause / resume, "One moment.", transcript kept (for the two builders)

Written by the lead before building (7 Dec 2026). Plan: `step-13.md` (the "Plan review fixes" at its end win). Builders
follow this file; a change here goes through the lead. Step 12 is committed (`257ec98` 12a, `12cdeb9` 12b); its
contract `step-12-contract.md` still holds. 13b ("note that", "what did I miss?") comes after 13a.

## 1. Who builds what (never the same files)
| Owner | Files |
|---|---|
| **Builder 1 · Max side** | `max/calls/*` · `max/store/db.py` (new migration), new `max/store/calls.py` (transcript store) · `max/memory/forget.py` (transcript rules) · `max/agent/service.py` (`card_action` routing for the call card only) · new `max/teams/call_cards.py` (the notice card) · unit tests: new `tests/unit/test_calls_pause.py`, `test_calls_store.py`, edits in `test_calls_service.py` / `test_calls_speak.py` when faces/messages change |
| **Builder 2 · simulator side** | `teams_sim/cloud/calls.py`, `teams_sim/web/src/CallScreen.tsx`, `src/call/*`, `src/api.ts` · tests `tests/unit/test_sim_calls.py`, `tests/e2e/test_call_e2e.py` |
| **Lead (shared files)** | `max/app.py` (wiring: card routing to `answers.calls`, nightly purge, start-up close of open calls), `limits.toml`, `limits.py`, `tests/unit/conftest.py`, `tests/e2e/conftest.py`, `tests/e2e/fake_ai.py`, docs |

## 2. Settings `[calls]` (the lead adds them)
`one_moment_s = 2` (no answer this long → "One moment." once) · `transcript_days = 30` (stored lines deleted after) ·
`pause_words = ["pause", "stop listening"]` (said as the whole sentence with the name) · `pause_max_words = 4`.

## 3. Pause / Resume (Builder 1, Max side)
- **The notice becomes a card** (`max/teams/call_cards.py`, kind `call_notice`) in the meeting chat, posted once
  when Max joins: text *"I'm listening in this call. Say "Max" to ask me something. I keep the text for 30 days,
  never the audio."* (days from `transcript_days`; 👋 only with emoji on) + **[Pause]**; while paused the same card
  shows *"Paused by <name> at <time>. Nothing is heard until Resume."* + **[Resume]**. The card is updated in place
  (no new message per click); a short plain note in the chat for each change: "Paused by X." / "Listening again (X
  resumed)." Same state clicked twice = no change, no note. After the call ends the card shows "The call ended."
  (no buttons).
- **Who may click:** Pause = anyone in the meeting (chat members or people in the call); Resume = people **from the
  company** in the meeting (not guests). Others → "Only people in this meeting can do that."
- **Said pause:** a released line that is the name (or a `name_sounds` word) + a `pause_words` phrase and at most
  `pause_max_words` words in total ("Max, pause." / "Max, stop listening") pauses at once, in code, before any AI;
  "Max, pause the slides" does not. Max says nothing; the card and the note show it ("Paused by Karthi (said in the
  call)").
- **While paused (= nothing heard at all):** the pause counts from the **end of the pause line** (or the click
  time on the door clock); audio frames are dropped; a **pause counter** (`call.pause_n`) makes every sentence still
  being collected / transcribed / waiting for release with a start before resume be thrown away (no `Lane` reset);
  Max stops speaking (as barge-in: `clear`); a running answer still finishes in the chat but is not spoken; no
  "was Max called?" checks; face `asleep` (move null); on Resume face `listening` move `stretch`.
- **Transcript marker:** the store records the pause span (start/end on the door clock + UTC, who).
- **Restart while paused:** the `calls` row keeps `paused`; a rejoin of the same meeting (new socket, same chat)
  within the same day starts paused (card shows Resume).
- Public entry points for the lead's wiring: `Calls.pause(chat_id, user_id, user_name, by_voice=False) -> str`,
  `Calls.resume(chat_id, user_id, user_name) -> str` (both return the short note or "" when nothing changed), and
  `Calls.card_view(card)` if the card needs a per-person view.

## 4. "One moment." (Builder 1)
- Rendered **once when Max joins** (`voice.speak("One moment.")`, kept in memory as PCM; failure → no filler).
- After `heard` → `thinking`, a timer of `one_moment_s`: if the answer hasn't arrived, play the clip **once per
  question** (not for queued questions, never while paused). An answer arriving during the filler waits for it to
  end. The filler does **not** move `spoke_end_ms` (follow-up window), barge-in counters or the transcript; a
  person talking over it stops only the filler (`clear`), never the coming answer. Sent like speech: `say` with
  text "One moment." then frames on speaker 0.

## 5. Transcript kept (Builder 1)
- New migration (append to `MIGRATIONS`; never edit old ones):
  - `calls (id TEXT PK, meeting_key TEXT, chat_id TEXT, subject TEXT, started_utc TEXT, ended_utc TEXT,
    invited TEXT /* JSON list of user ids copied at start */, present TEXT /* JSON {user_id: {name, joined_utc,
    left_utc}} */, paused INTEGER DEFAULT 0, pauses TEXT /* JSON [{from_utc, to_utc, by}] */)`.
  - `call_lines (call_id TEXT, n INTEGER, speaker INTEGER, user_id TEXT, name TEXT, start_ms INTEGER, end_ms
    INTEGER, utc TEXT, text TEXT, for_max TEXT, PRIMARY KEY (call_id, n))`. No foreign key to calendar rows.
- `max/store/calls.py`: `open_call(...)`, `add_line(...)`, `set_paused(...)`, `close_call(...)`,
  `close_open_calls(conn, now)` (start-up: calls left open by a crash get `ended_utc`), `lines(conn, call_id)`,
  `purge(conn, before_utc) -> int` (deletes calls ended before + their lines), `forget_person(conn, user_id) -> int`
  (a leaver's lines), `forget_chat(conn, chat_id) -> int`.
- Lines are written when released (`_release`), the in-memory transcript is unchanged. Audio never stored.
- `max/memory/forget.py`: the leaver rule also calls `forget_person`; a deleted meeting chat calls `forget_chat`
  (find where chat deletion is handled today; if there is none, say so in the report).
- Readers: none in 13a (13b's "what did I miss?" and Step 14's notes read it, only for people invited or in the
  call **and still in the company**).

## 6. Simulator side (Builder 2)
- The call page shows the pause: Max's tile asleep with label "Max (bot) · paused", a calm banner at the top
  ("Max is paused · nothing is heard"), the recording pill text "Max is paused" while paused. The **Pause / Resume
  buttons live on Max's card in the Chat tab** (rendered by the existing chat view; nothing new to build there).
- `teams_sim/cloud/calls.py`: nothing new for pause (Max drives it with `face`); keep passing `say`/`clear`.
- e2e: in `test_call_e2e.py` add `test_pause_and_resume_from_the_chat_card`: join, press **Pause** on Max's card in
  the call's Chat tab → Max asleep, a "Max, when is the launch?" said while paused gets no answer; **Resume** →
  listening, the same question is answered.

## 7. Tests to write first
Builder 1: `test_pause_drops_audio_and_half_sentences_and_stops_voice`, `test_pause_during_answer_posts_chat_but_says_nothing`,
`test_said_pause_pauses_and_pause_in_other_talk_does_not`, `test_pause_and_resume_clicks_are_idempotent`,
`test_only_meeting_people_can_pause_and_only_company_people_resume`, `test_rejoin_after_restart_starts_paused`,
`test_open_calls_closed_at_start`, `test_one_moment_only_when_slow_and_only_once`, `test_barge_in_on_filler_keeps_the_answer`,
`test_one_moment_does_not_open_followup_window`, `test_no_one_moment_for_queued_or_paused`,
`test_transcript_lines_stored_with_pause_spans`, `test_transcript_purged_after_days` (also a lowered setting),
`test_leaver_lines_forgotten`, `test_deleted_meeting_chat_forgets_transcript`, `test_call_crossing_midnight_stored_in_utc`,
`test_audio_never_written_to_disk` (still true).
Builder 2: `test_pause_and_resume_from_the_chat_card` (e2e), unit tests for any page-socket change.

## 8. Changed while building (code review, 7 Dec 2026)
- The pause counter became **pause spans** `[from_ms, to_ms]`: only sentences that start inside a span are dropped
  (lines said before "Max, pause." are kept).
- `Calls(..., card_out=, is_guest=)`: the card sender and the Teams guest check (Resume = company people only).
- The rejoin-paused rule uses the last call's end: same team-time day or less than `rejoin_paused_hours` (setting).
- `people_to_watch` = the memory people only; call-only speakers' lines expire after `transcript_days`.
