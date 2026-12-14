# Research 8: recording our own app (Playwright + virtual camera)

**9 Dec 2026.** Read-only research of `teams_sim/` (server + React UI), `run.py`, `tests/e2e/`, `world/`, `max/` (card
texts), `limits.toml` and the installed Playwright (1.58). Nothing was started, no AI was called. Builds on
`06-capture-list.md` (top 8: M1, C1, M3, M4, E1, W1, C4, M6). "To verify" = reasoned from code, needs one dry run.

---

## 1. Starting a clean recording

### 1.1 Own data folder (never the live `data/`)
`run.py start` copies the whole shell environment to its children (`run.py:62-66`), and every program reads its paths
from env vars. So a recording folder needs **no code change**: set these before `python run.py start`.

| Env var | Points to | Read at |
|---|---|---|
| `TEAMS_SIM_DB` | `<rec>/live/teams_sim.db` | `teams_sim/server.py:193,700` |
| `MAX_DATA_DIR` | `<rec>/live/max_data` | `max/app.py:413` |
| `WORLD_CACHE_DIR` | `<rec>/live/world_cache` | `teams_sim/cloud/world.py:73` |
| `SIM_CLOCK_FILE` | `<rec>/live/sim_clock.json` | `max/clock.py:100`, `teams_sim/cloud/clock.py:58` |
| `LIMITS_FILE` | `<rec>/live/limits.toml` (recording settings, see 1.3) | `limits.py:35` |
| `TEAMS_SIM_TODAY` (optional) | a fixed world day, e.g. the recording day | `teams_sim/cloud/world.py:30` |

This is the same set `run.py quality` uses (`tests/quality_round.py:171-174, 220-235`). Leave `AI_USAGE_DIR` unset so
the real cost meter and daily cap still count. Caveats: `run.py start` has fixed ports 5100 / 3978 / 8400
(`run.py:169`), so stop the live copy first; its logs still go to `data/logs/` (`run.py:302`); the reading models stay
in `data/models/` (read only, `max/knowledge/extract.py:132`).

### 1.2 "Reset world" is not a full reset
| Action | What it resets | Code |
|---|---|---|
| `POST /api/reset` (= the **Reset world** button) | the simulated Teams (messages, mail, calendar), the clock offset, running calls, Max's **setup** changes | `teams_sim/server.py:455-481`, `max/setup/service.py:581` |
| not reset | Max's own memory: decisions, plans, tasks, notes, call text, people facts, lessons | — |

So decisions or tasks made on camera can change later answers (the handover notes already warn about this). **Clean take =
snapshot / restore**, like the quality round (`tests/quality_round.py:250-261`): start once, wait until Max has read
everything, stop, copy `live/` → `read/`; before each take: stop, copy `read/` → `live/`, start. With
`TEAMS_SIM_TODAY` set, resets are fast (restored from memory, `server.py:463`) and dates are the same in every take.
Note: Max's reading window counts from the real date (`tests/world_copy.py` docstring), so pin a day close to the
recording day, not an old one.

### 1.3 Recording settings (a copy of `limits.toml` lines in `LIMITS_FILE`)
| Setting | Default | For recording | Why |
|---|---|---|---|
| `[calls] summary_wait_s` | 120 (`limits.toml:223`) | e.g. 5 | M6: no 2-minute wait after the call |
| `[briefs] on` | true (`limits.toml:157`) | false for M1/M3/M4 | the brief card in the meeting chat says "… 10:00 JST" (`max/meetings/briefs.py:353`) |
| `[calls] join_early_min` | 15 (`limits.toml:188`) | keep | time travel instead (below) |
| `[time] team_timezone` | Asia/Tokyo (`limits.toml:30`) | **don't change** | post times are hard-coded to Tokyo in the UI (`api.ts:392-401`) and the world is built in Tokyo time (`world/facts.yaml:16`): it would be inconsistent |

### 1.4 Who to sign in as, and how
Sign-in is a URL param, never the switcher: `/?as=<person>&theme=light&...` (`App.tsx:261-275`). One page (= one
browser context) per person; e2e does exactly this (`tests/e2e/conftest.py:163-167`, viewport 1400×900).

| Clip | Main window | Second window | URL |
|---|---|---|---|
| M1 | Karthi (in the call) | — (Prince speaks via API) | `?as=karthi&view=call&event=<meeting id>` |
| C1 | Rachitaa | — | `?as=rachitaa&channel=sa-accounts` |
| M3 | Karthi (call) | Prince (only the speaker sees Confirm, `test_call_e2e.py:383-400`) | Prince: `?as=prince&view=chat&chat=<meeting chat id>` |
| M4 | Karthi (call) | — | as M1 |
| E1 | Prince | Praga (Mail) | `?as=prince&view=chat&chat=max-prince`, then `?as=praga&view=mail` |
| W1 | Prince | Rachitaa (presses Done) | `?as=prince&channel=pp-models` |
| C4 | Rachitaa (asks) | Prince (team owner, presses Stop) | `?as=rachitaa&channel=pp-pricing` (see 6.2: pick another channel) |
| M6 | Karthi | the task owner's 1:1 with Max | meeting chat, then `?view=chat&chat=max-<owner>` |

Meeting to use: **New model check-in** (Prince, Praga, Rachitaa, Karthi; `world/facts.yaml:1546-1560`). Find its id
with `GET /api/calendar?as=karthi` (as `joinable_meeting`, `test_call_e2e.py:62-75`).

### 1.5 URL params and views
| Param | Effect | Code |
|---|---|---|
| `as`, `theme=light\|dark\|contrast`, `view=teams\|chat\|calendar\|mail\|max\|call\|activity`, `channel`, `tab=posts\|files\|plans`, `chat`, `mtab`, `meeting`, `event`, `file` | real screens | `App.tsx:261-275, 530-545` |
| `demo`, `fresh`, `step` | **switch the whole app to mock data** (showcase mode) | `api.ts:7` |
| `view=avatar` + `state`, `freeze`, `at`, `from`, `bg=white\|tinted\|meeting`, `sheet=1\|moves`, `states` | the real character component, alone (fine for B1) | `avatar/AvatarLab.tsx:1-5` |
| `view=meeting`, `listening`, `cards`, `emoji`, `pview` | design mock-ups: never film as product | `App.tsx:538-542, 591` |

Without `theme`, the app follows the OS dark/light setting (`App.tsx:263`): always pass `theme=light`.

### 1.6 Time travel (no bar needed)
| How | Code |
|---|---|
| `POST /api/clock {to: "hour" \| "tomorrow_9" \| "monday_9" \| "back"}` | `teams_sim/server.py:535-576` |
| `POST /api/clock {to: "before_meeting", as: "karthi", lead_min: 5}` = 5 min before Karthi's next meeting | same |
| `POST /api/clock {at: "<iso>"}` (forward only) | same |
| Bar menu: `[data-testid=time-travel]`, `time-plus-hour`, `time-monday`, `time-before-meeting` | `TimeTravel.tsx:30-47` |
| Calendar panel "Jump to N min before" `[data-testid=jump-before]` (simulator only) | `CalendarScreen.tsx:339` |

### 1.7 How the e2e tests drive flows (reuse as the recording skeleton)
- Starts sim + Max + voice on free ports with their own folder and a scripted AI (`conftest.py:51-111`).
- Edge via Playwright (`channel="msedge"`), `E2E_HEADED=1` = visible + slowed (`conftest.py:153-160`).
- Typing: `get_by_test_id("post-box").fill(...)` + `post-send`; card buttons by role and name
  (`get_by_role("button", name="Approve and send")`).
- Calls: a browser with a **silent fake mic** + autoplay (`test_call_e2e.py:40-55`); people speak via
  `POST /api/calls/{call_id}/say {as, text}` (`test_call_e2e.py:159`); the call id is on
  `[data-testid=call-page]@data-call-id`.
- Socket capture of everything the call page receives (`test_call_e2e.py:140-188`): basis for audio and captions (§4).
- `E2E_SHOTS=<folder>` saves screenshots at key moments.

---

## 2. Hiding simulator-only UI (no app code change)

Everything below can be hidden with one injected style sheet (`page.add_style_tag` or a style added in
`context.add_init_script`). Fluent's styles are hashed class names, so the rules hang on `data-testid` and `:has()`
(Edge supports it). No query param exists for this today (06 lists a "capture" switch as an optional code change).

| Part | Where | Selector to hide | Sure? |
|---|---|---|---|
| Simulator bar (SIMULATED TEAMS, Playing as, Theme, Mail sent outside, Time, Reset world) | `App.tsx:468-510` | `div:has(> [data-testid="person-switcher"])` | to verify (the button is a direct child) |
| Person switcher alone | `App.tsx:474` | `[data-testid="person-switcher"]` | yes |
| "Make someone say… [simulator]" | `CallScreen.tsx:565-578` | `div:has(> [data-testid="call-chat"]) > div:first-child` | to verify |
| Tab row "Chat / What Max heard [developer view]" (Chat stays open, it is the default) | `CallScreen.tsx:579-582, 207` | `div:has(> [data-testid="call-chat"]) > [role="tablist"]` | to verify |
| "Your mic is on / Mic paused while a voice plays" | `CallScreen.tsx:509` | `[data-testid="mic-state"]` (visibility: hidden) | yes |
| Mail: "Simulated mailbox (read only)…" | `MailActivity.tsx:143-145` | `[data-testid="mail"] > nav > :last-child` | to verify |
| Calendar "Jump to N min before" | `CalendarScreen.tsx:339` | `[data-testid="jump-before"]` | yes |
| Hover clutter: reaction bar on messages | `ChatScreen.tsx:417` (`.msg-actions`, static class) | `.msg-actions` | yes |
| Hover clutter: Fluent tooltips ("Send", "Reply") | Fluent v9 | `.fui-Tooltip__content` | to verify |

With the bar hidden there is no Reset / Time button on screen: the script calls the API (§1.2, §1.6). Hiding the
"Make someone say" box is fine because speech is driven by `POST /api/calls/{id}/say` anyway.

---

## 3. Stable selectors for camera keyframes

All `data-testid` unless marked. Card buttons are Adaptive Card buttons (`button.ac-pushButton`, `RenderedCard.tsx:24-50`):
select them by role + name inside the message.

| Moment | Selector | Code |
|---|---|---|
| Channel post box / Post | `post-box` / `post-send` | `App.tsx:612, 615` |
| Chat compose box / Send | `chat-box` / `chat-send` | `ChatScreen.tsx:970, 990` |
| Any message (chat or channel) | `[data-testid=msg][data-author=max]`, `data-msg-id` | `ChatScreen.tsx:402`, `App.tsx:184` |
| Channel thread / reply box | `thread[data-thread-id]` / `reply-box` | `App.tsx:224, 243` |
| "Max is typing…" | `typing` | `App.tsx:236`, `ChatScreen.tsx:384` |
| Streaming answer (1:1 chat) | `stream` | `ChatScreen.tsx:504` |
| A card inside a message | `live-card` (`data-busy`, `data-refreshed`) | `LiveCard.tsx:106` |
| Card answer note | `card-notice` | `LiveCard.tsx:111` |
| Citation pill | `citation` (aria-label "Citation 1: <title>") | `ui.tsx:217` |
| Citation popover (portal, outside the message) / its Open | `citation-card` / `citation-open` | `ui.tsx:184, 198` |
| References list | `references-toggle` / `references` / `reference` | `ui.tsx:270, 296, 305` |
| 👍 / 👎 | `feedback-like` / `feedback-dislike` | `ui.tsx:456` |
| Approval buttons (E1, W1, C11) | role button "Approve and send" / "Approve all" / "Approve and post" / "Edit" / "Deny" | `test_email_e2e.py:30`, `test_plans_e2e.py:26` |
| Working card + Stop (C4) | message with text "Working on it" → button "Stop"; result "Stopped by …" | `test_cards_e2e.py:30-36`, `max/teams/cards.py:54-90` |
| Plan card (W1) | message with "📅 Launch plan" → button "Done"; Plans tab: role tab "Plans", `plan`, `plan-task` | `ChannelTabs.tsx:583, 608` |
| Call lobby / Join now | `call-lobby` / `call-join` | `CallScreen.tsx:459, 472` |
| Call page | `call-page` (`data-call-id`, `data-max`) | `CallScreen.tsx:497` |
| Person tiles | `tile-<id>` (`data-talking=yes\|no`) | `CallScreen.tsx:526` |
| **Max tile** | `max-tile` (`data-state`, `data-face=listening\|heard\|thinking\|speaking\|asleep`) / label `max-label` | `CallScreen.tsx:537, 544` |
| Recording pill | `recording` (`data-paused`) | `CallScreen.tsx:502` |
| **Pause banner** | `paused-banner` (only while paused) | `CallScreen.tsx:515` |
| Mute / Leave (call's "Stop") | `call-mic` / `call-leave` | `CallScreen.tsx:558, 561` |
| Meeting chat in the call | `call-chat` (then `msg` inside) | `CallScreen.tsx:584` |
| Pause / Resume card | message with button "Pause" / "Resume" | `test_call_e2e.py:228-257` |
| Note card (M3) | message with the note text → "Confirm" / "Edit" / "Dismiss" | `test_call_e2e.py:383-400` |
| Captions | **none in the app** (closest: `heard-list` / `heard-line` / `said-line`, developer view) | `CallScreen.tsx:594-612` |
| Summary card (M6) | Max message with the recap → "10:12 ▸" toggles, "Save decisions", "Forget a part"; owner's "OK, they're mine" | `test_call_e2e.py:574-603` |
| Mail inbox / item / open mail | `mail-inbox` / `mail-item[data-subject]` / `mail-read`, body `mail-body` (iframe), `written-with-max` | `MailActivity.tsx:136-191` |
| Calendar | `calendar`, `cal-event[data-subject]`, `meeting-panel`, `join`, `countdown` | `CalendarScreen.tsx:247-337` |
| Rail | `rail-chat`, `rail-teams`, `rail-calendar`, `rail-mail`, `rail-max` | `App.tsx:522` |

**Box logging idea:** an init script that, on every animation frame, stores `getBoundingClientRect()` of a list of
selectors with `performance.now()` into `window.__boxes`; the script reads it out at the end. Boxes are CSS pixels
(× `deviceScaleFactor` for the video). Show a one-frame sync flash at the start so boxes and video line up. Chats
scroll to the newest message by themselves (`useStayAtBottom`), so boxes move as messages arrive: log, don't guess.

---

## 4. Predictability on camera

### 4.1 Timing
| What | Typical | Setting / code |
|---|---|---|
| Real chat answer | ~6 s (06 doc) | — |
| Working card + Stop | after 1 s in a channel, 5 s in a chat | `limits.toml:62-63` |
| "Max is typing…" / compose lock end by themselves | 20 s | `App.tsx:355`, `ChatScreen.tsx:349` |
| Call answer | 3-8 s; "One moment." spoken after 2 s | `limits.toml:201` |
| Summary after the call | waits 120 s + AI | `limits.toml:223` |
| Cold start | Max reads every file (minutes); voice 11-13 s per line while reading | poll `GET /api/max/status` until `state: "ready"` (`api.ts:309`); warm up with one throwaway question and one `say`, then restore the snapshot |

### 4.2 Animations already in the app
| Where | Animation | Code |
|---|---|---|
| Call | tile pop-in (480 ms spring), Max pop-in (650 ms) + wave, heard = pop + orange ring + chime, thinking face, mouth follows his voice, listening ripple follows the room's loudness, asleep + night fade (900 ms), banner grows (450 ms), pill colour (600 ms), bye wave on leave | `CallScreen.tsx:72-115, 273-341, 536-546` |
| Chat | typing dots, status bar shimmer, text cursor, card swap fade, card note slide, busy spinner on the pressed button, flash on a jumped-to message, references open | `ChatScreen.tsx:381-525`, `LiveCard.tsx:20-29`, `RenderedCard.tsx:37-45` |
| Character | breathing, blinks every 3-6 s, glances; seeded random (`rng(7)`) but tied to frame timing, so **not frame-identical** between takes; pauses when off-screen or the tab is hidden; still under reduced motion | `avatar/MaxCharacter.tsx:10, 421, 472, 860-879, 1408` |

Don't set Playwright `reduced_motion="reduce"` (it stops these). Keep a headed window visible (rAF pauses when hidden).

### 4.3 What changes between takes
| Thing | Changes? | Fix |
|---|---|---|
| AI wording, hearing (names can be misspelled) | yes | check every take; keep the best |
| Dates in the world | slide to today | `TEAMS_SIM_TODAY` |
| Times on messages, cards ("Paused by Prince at 10:03", "Stopped by … at …"), call timer `00:12` | yes (simulated clock) | time travel to a fixed moment before each take (forward only) |
| "Today / Yesterday" labels | use the **browser's** real clock (`api.ts:404-427`), not the simulated one | pin day = recording day, or Playwright `page.clock` (to verify: it also fakes rAF timing) |
| Ids, socket key | yes, never on screen | — |

### 4.4 Fake AI: repeatable, but not honest for publishing
`tests/e2e/fake_ai.py` answers with canned text ("Here is what I found: <first source>"), and its hearing returns the
test's script **whatever was said** (`fake_ai.py:1-17`). Fine for rehearsing camera paths and timing; never in a
published clip (06 §4 agrees).

| Option for real answers | Good | Bad |
|---|---|---|
| **A. Record the real run once and keep it** (video + box log + socket log + audio); all camera moves done in post | honest, simplest, no new tools | a bad moment means a new take |
| B. Live real takes, retake until good | honest, cheap (~$0.004 a chat question) | words and timing differ each take |
| C. Record-and-replay AI proxy: Max's AI is reachable over `openai_compatible` + `LLM_BASE_URL` (the fake AI proves the contract), so a small proxy could save one real run's AI replies and replay them | real Max words, repeatable timing | new tool; Gemini runs on the native backend (`max/llm/backends.py:10`), so the proxy path would differ from production; hearing has its own provider (`HEAR_*`); requests carry times, so match by order |

**Recommendation: A**, with B for retakes. The virtual camera works on footage, so the app only needs to be captured
once, well.

### 4.5 Sound
| Fact | Code |
|---|---|
| All call audio is played **in the page**: one Web Audio context at **16 kHz**, voices from the call socket | `call/audio.ts:13-20` |
| Voices: Kokoro, resampled 24 → 16 kHz; Max `af_heart`, Prince `bm_george`, Rachitaa `bf_emma`, Praga `am_fenrir`, Karthi `am_michael` | `voice/server.py:32-33, 85`, `teams_sim/cloud/calls.py:59-60` |
| Each voice frame: 16-byte header (version, kind, **lane**, seq, **ms since call start**) + PCM16; lane 0 = Max | `teams_sim/cloud/calls.py:51-71` |
| The chime is made in the page (sine 880 Hz, then 1320 Hz at +0.11 s), not on the socket | `call/audio.ts:114-125` |
| Playwright's own video has **no audio** (`-an`) | Playwright `videoRecorder.js:46` |

Ways to capture sound:
1. **Socket frames** (already done in `test_call_e2e.py:140-188`): rebuild one clean WAV per lane from the `ms` in each
   header; add the chime at each `face: heard` event. Lossless, perfectly timed, no room noise. **Best.**
2. In-page tap: an init script routes everything sent to the context's output into a `MediaRecorder` too. Captures the
   chime as played. To verify.
3. OS loopback (OBS) of a headed window: simplest, but picks up any system sound.

Also from the socket: `heard` events (name, text, start/end ms) and `say` events (Max's spoken line) = **honest
captions** made in post from what Max really heard and said. Must-do: the silent fake-mic file
(`--use-file-for-fake-audio-capture=<silence.wav>`); Chrome's default fake mic beeps, and Max would hear it.
16 kHz sounds like a phone call; re-voicing the same lines at 24 kHz would be nicer, but then it is no longer the call's
audio (only with a note).

---

## 5. Look

| Topic | Finding | Code |
|---|---|---|
| Theme | Fluent v9 **Teams light** for everything with `theme=light`; the **call page is always dark** (forced `teamsDarkTheme`) | `App.tsx:65, 462`, `CallScreen.tsx:171` |
| Fits the website | warm light site with one dark meetings band (03 doc) → chat clips light, meeting clips dark | — |
| Fonts | Fluent's Segoe UI stack (mail body too); Segoe UI Emoji for 📅 ✅ 🎤. Record on Windows (elsewhere it falls back to Roboto / sans) | `MailActivity.tsx:93` |
| Fixed widths | rail 68, channel list 280, chat list 320, chat column max 980, call side pane 420 | `App.tsx:84-104`, `ChatScreen.tsx:63-100`, `CallScreen.tsx:106` |
| Window size | **1440 × 900 at `device_scale_factor=2`** (2880 × 1800): room to zoom to a 1920 × 1080 crop; e2e uses 1400 × 900. Call stage at 1440 ≈ 950 px wide, 5 tiles = 3 columns | `conftest.py:165`, `CallScreen.tsx:494` |
| DPR 2 | all vector (Fluent, SVG character, Adaptive Cards): sharp at 2× | — |
| Playwright video quality | built-in `record_video` = JPEG screencast → **VP8, 25 fps, 1 Mbit/s**; default size fits 800 × 800 unless `record_video_size` is set | `videoRecorder.js:26, 46`, `crPage.js:235-241` |
| For "very smooth" | own CDP `Page.startScreencast` (JPEG q≈95, every frame, timestamps → ffmpeg at 60 fps) or OBS window capture at 60 fps of a headed Edge; use built-in video only for rehearsal | — |

---

## 6. On screen: to change or crop

### 6.1 "Thirdwave" (top-8 flows, on screen only)
| Where | Flow | Code |
|---|---|---|
| Max chat intro "AI teammate · Thirdwave" (shown while a person's Max chat has no question yet: Prince's and Praga's start empty) | **E1** | `ChatScreen.tsx:284, 649` |
| Email card From / To: "Prince <prince@thirdwave.example>" | **E1** | `max/teams/mail_cards.py:25-35` |
| Mail read pane "<prince@thirdwave.example>" | **E1** | `MailActivity.tsx:179` |
| Max's answers and citation quotes when a source names the company (pitch "On-site setup by Thirdwave Support", warranty, NDA, market report) | C1 (Northwind pitch), any | `world/facts.yaml:605, 701-839` |
| Max app header "Your AI teammate · Thirdwave · Product Planning" | not top 8 | `MaxApp.tsx:278` |

Not on screen: `thirdwave.sharepoint.com` citation URLs (buttons, no visible URL), tenant ids. Rewriting text in the
page would also rewrite Max's answers (= editing what Max said): rename in the world instead, before recording.

### 6.2 "Tokyo", "JST", yen
| String | Where | Flow | Code |
|---|---|---|---|
| "Work week · Tokyo time", "10:00 – 11:00 Tokyo time" | Calendar header, meeting panel (zone shown as "GMT+9" → "Tokyo time") | M1/M3/M4/M6 if started from the Calendar → **open the call URL directly** | `CalendarScreen.tsx:154-158, 258, 326` |
| "… 10:00 JST" | meeting brief card in the meeting chat (posted by Max 15 min before; time travel can trigger it) | M1/M3/M4 call Chat pane | `max/meetings/briefs.py:353`; `[briefs] on=false` |
| "JST" in times Max writes | meeting booking cards | E2 (not top 8) | `max/agent/meeting_tools.py:147-153` |
| "(Tokyo)" | reminder read-backs | W2 (not top 8) | `max/agent/jobs.py:165` |
| yen / ¥ prices | Pricing channel history, Parts prices.xlsx, budgets; Max's pricing answers | **C4** if run in `pp-pricing` | `world/facts.yaml:101-140, 837` |
| hidden Tokyo time | every message time is Tokyo time (no label) | all | `api.ts:392-401` |

C4 also needs a real long task: "slowly" only slows the **fake** AI (`fake_ai.py:31`); a real answer may finish before
Stop. Use a big task in a channel without prices (e.g. "Summarise everything about the GPU suppliers", 06 C5).

### 6.3 Real-looking personal data
| Item | Where | Note |
|---|---|---|
| Karthi, Prince, Rachitaa, Praga | everywhere (tiles "Karthi (you)", avatars, cards) | Karthi is a real person; open question in 06 §5 |
| `<id>@thirdwave.example`, `@brightcore.example`, `@arvane.example` | email card, Mail | fake domains, but show the company name |
| Phone "+81 3-5555-0142" (old "…0124") | Northwind contact fact | only if asked; `world/facts.yaml:986` |
| Background names (Kenji Mori, Mei Chen, Hannah Weiss, …) | history, files | invented (`world/facts.yaml:47-55`) |

---

## 7. The earlier hero clip

| Fact | Value |
|---|---|
| Files | `site/public/clips/hero.webm` (VP9) + `hero.mp4` (H.264) + `hero-poster.png` (also in `lab/public/clips/`) |
| Format | 900 × 826, 30 fps, 15.5 s, **no audio track**, re-encoded with ffmpeg (Lavf 63) |
| Source | the website's own hero animation, recorded in the browser (`lab/src/pages/ui-kit.astro:156-163`), not the app |
| Script | **none in the repo** (not in `product_marketing/`, not in the temp folders); only the result was kept |

Lessons: (1) keep the capture script in the repo next to its clips; (2) 900 px at 1× is soft on retina: capture at 2×;
(3) a page whose frames are a pure function of time renders identically every time: the earlier prototype's
film did that (frame by frame + ffmpeg). The live app can't be rendered that way, which is
why option A (record once, keep it) fits it.

---

## Summary

**Biggest blockers**
1. "Thirdwave" sits inside the E1 flow (email card, mail address, Max chat intro) and in some answers: needs the
   world rename before recording, not a crop or text swap.
2. Reset world doesn't clear Max's memory: clean takes need a snapshot / restore of a recording folder.
3. Playwright's built-in video is 25 fps VP8 at 1 Mbit/s and silent: finals need CDP screencast or OBS, and sound from
   the call socket.
4. Fake AI is not publishable; real takes vary, so record one good real run and keep it.
5. M6 still waits on Step 14's full test pass.

**Easiest wins**
1. One injected style sheet hides the simulator bar, "Make someone say", the developer tab and hover clutter.
2. Env vars give a fresh data folder with no code change.
3. Open calls by URL and time-travel by API: no Calendar, no "Tokyo time", no bar.
4. Rich `data-testid`s (`max-tile` with `data-face`, `paused-banner`, `call-chat`, `citation-card`) make box logging easy.
5. Socket frames give clean, timed audio and honest captions.
