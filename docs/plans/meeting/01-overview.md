# Max Meeting: overview (separate module)

**Status: Max's side agreed (Parts 0-8, 5 Dec 2026) and built in the simulator (Steps 12-14: `../step-12.md`,
`../step-13.md`, `../step-14.md`); Part 9 (the real Teams side) later.** Where each part runs: `pictures/meetings-4-real-setup.png`.
**Karthi (26 Nov 2026): Max Meeting is its own module and its own section of the plans**, because it has many parts
and can grow into many more use cases later. It uses the same Max brain (knowledge, memory, tools, personality,
cards) through a clear interface; meeting-specific work lives here. Files in this folder are numbered in reading order.

Research: `docs/research/meetings-live.md` (Microsoft options), `meetings-asr.md` (speech-to-text, boundaries,
hearing "Max"), `meetings-live-agent.md` (addressee detection, live understanding, speaking, real systems).
Pictures (in `docs/plans/pictures/`): `meetings-1-how-max-joins.png`, `meetings-2-audio.excalidraw`
(quick view `meetings-2-audio-preview.png`, older: NVIDIA model, replaced by `02-max-side.md`), `meetings-3-where-max-runs.excalidraw` (quick view `meetings-3-where-max-runs-preview.png`: the 4 laptops, Microsoft's servers, Max's server; now vs later, 5 Dec 2026), `meetings-4-real-setup.png`, `meetings-5-hearing-lanes.excalidraw` (quick view `meetings-5-hearing-lanes-preview.png`: how 4 voices become one transcript: one lane per person (Silero -> 1 s quiet -> Gemini), merged by start time; Karthi 7 Dec) (illustrated, source `.html`: the people, Teams servers, the audio door in Azure, Max on the company server, one question step by step; Karthi 5 Dec).
Already agreed in the main plans: brief + live countdown, "taking notes" notice + pause, notes with review, owners
confirm (`../09-cards.md` Part 3).

## Direction (Karthi, 26 Nov 2026)
- Max is in the meeting **like a real person** and responds whenever it's called (like chat).
- **Our own pipeline**, not dependent on extra Microsoft services: audio → processing → **streaming speech-to-text**
  with dynamic boundaries → transcript → Max understands continuously. Never "raw audio straight to an LLM".
- **Process naturally; don't over-engineer edge cases.** Meeting-room devices, open mics, people talking over each
  other in one room: best effort only (Microsoft's own tools struggle there too). No special handling in R1.
- Research verdict: the pipeline is right (all group-meeting products use it); speech-to-speech "audio AI" models are
  not suited to group meetings (one person, no transcript, one provider, ~10x cost).

**Karthi, 4 Dec 2026:**
- Max joins the Teams meeting and is there **when someone calls him by name**, like Alexa: interactive, not a
  silent recorder.
- A meeting is **shared**, so Max in a meeting is a team member for everyone, not anyone's personal assistant.
- **Two sides:** Max in the **meeting chat** (text) and Max **in the call** (voice).
- Plan first: how Max connects, what he can do, how it helps everyone, then the pipeline.
- Same agent loop as the chat Max, with a "meeting mode" (`../r2-ideas.md` idea 4).

## Parts (renumbered 4 Dec 2026: Max's side first; details in `02-max-side.md`)
| # | Part | Status |
|---|---|---|
| 0 | What Max does in a meeting (shared, for everyone) | ✅ Agreed 4 Dec |
| 1 | How Max joins and hears the call | ✅ Agreed 4 Dec |
| 2 | Max's side + the loose connection (voice in/out, face; meeting chat stays on the chat path) | ✅ Agreed 4 Dec |
| 3 | Hearing: transcription Gemini 3.1 flash-lite; sentences = Silero VAD, 1 s quiet, 30 s cap; "was Max called?" = name or follow-up window, then the AI decides | ✅ Agreed 5 Dec |
| 4 | How Max acts and looks: all animations | ✅ Locked 4 Dec |
| 5 | Answering: 2 sentences by voice + full chat answer, "note that" card (human in the loop), one at a time with "One moment", stops when talked over, "what did I miss?" privately, voice Kokoro `af_heart` | ✅ Agreed 4 Dec |
| 6 | After the meeting: summary (fixed format) in the meeting chat; "Save decisions" button + owner task cards; transcript 30 days; no email | ✅ Agreed 4 Dec |
| 7 | Testing: does Max work end to end in the simulator; Kokoro voices for every person, labelled by the simulator | ✅ Agreed 5 Dec |
| 8 | Code layout: `max/calls/`, `max/llm/` (hear + speak), `voice/server.py` (Kokoro), `teams_sim/cloud/calls.py` | ✅ Agreed 5 Dec |
| 9 | Teams side later: the simulator's call, then the C# gateway with the real tenant (failures, guests, limits there) | ⬜ After Max's side |

## Part 0: what Max does in a meeting (AGREED, Karthi 4 Dec 2026)
Base rule: a meeting is shared. Max answers for the room and uses only what **everyone in the meeting may see** (the
same audience rule as group chats).
| When | What Max does |
|---|---|
| Before | The brief with a countdown in the meeting chat (built, Step 9) |
| During, called by name | A short **spoken** answer + the full answer with sources in the **meeting chat**; numbers and files; "note that" -> decision / task card people confirm; books the follow-up |
| During, late joiner | "What did I miss?" goes to **that person's own 1:1 chat** with Max (private, the room is not interrupted) |
| After | Notes, decisions, tasks with review before saving; follow-up email draft (`../09-cards.md` Part 3) |
- Max speaks **only when called**, never on his own (agreed).
- Not in the first version: speaking up uninvited, meeting coaching, live translation.

## Part 1: how Max joins and hears (AGREED, Karthi 4 Dec 2026: people add Max, simulator first + the C# gateway
with the real tenant, a visible "Max is listening / recording" notice for everyone)
- **Max joins the call as a participant** ("Max (bot)" tile). Added by the organizer, in channel meetings of its
  team, or in meetings it booked (agreed: people add Max; it doesn't add itself).
- **Media gateway:** a small C# program (Microsoft's real-time media kit exists only for .NET on Windows). Its only
  job: join the call, pass audio in and out. Everything after the audio is Python and ours.
- **Each speaker as a separate audio stream** (the media kit is said to give a bot a few loudest speakers unmixed,
  each labelled) **(not verified, `meetings-live.md` §2: test first)**; if not, speaker labels come from our own
  speech-to-text (diarisation).
- Facts to plan around (`meetings-live.md`): C#/.NET only; production on a Windows Server VM in Azure (on-prem
  Windows only for dev/test: the HP Omen can host it); admin consent once; the platform is still a preview; Max must
  show the recording state (`updateRecordingStatus`) before using live audio.
- Until a real tenant exists, the **simulated Teams plays each person's voice as its own stream**; the C# gateway is
  added later.
- The meeting chat is still used: full answers, sources, cards, and "@Max" typed there as a backup.

## Part 2: Max's side first (Karthi's direction, 4 Dec 2026; details being agreed)
- **Build Max's side first, the Teams side later**, joined by a small loose contract (audio in per speaker, audio
  out, chat out), so the simulator now and the C# gateway later both plug in without changing Max.
- Pipeline: speech pieces -> **transcription (not live: a whole sentence at a time, accurate first)** -> "was Max
  called?" -> the same agent -> voice (Kokoro) -> back to the meeting.
- A sentence ends after **1 s of quiet** (a setting).
- **The AI decides whether Max was called**, also when "Max" is in the middle of a sentence (not fixed word rules).
- **The AI also decides follow-ups** (AGREED 4 Dec): every sentence goes to a small, cheap AI check with the last few
  sentences and whether Max just answered; it returns "called / follow-up / not for Max". No word lists or scripts.
- Agreed 4 Dec: the pop-up and chime come **after** the sentence ends (not at the word "Max"); total wait about 4-6 s,
  hidden by the instant thinking animation and speaking the first sentence early.
- Cost per meeting hour (4 people, starting estimate, flash-lite prices in `ai_usage/prices.py`): transcription about
  $0.08 + the "called?" checks about $0.10 = **about $0.20, ~1,200 AI calls**. Meetings get **their own limits** in
  `limits.toml` (separate from chat Max's daily cap of 1,000 calls), editable like every limit.

## Part 2 preview: live transcription model candidates (checked 26 Nov 2026)
Behind one swappable `transcribe_stream(speaker)` function (partial + final text), chosen by our own test:
| Candidate | Type | Notes |
|---|---|---|
| **Gemini 3.5 Transcribe Live** (`gemini-3.5-transcribe-live`) | Cloud, Google (our current provider) | Public preview since Aug 2026; streaming with partial + final text, built-in voice detection; Google reports ~4.0% average WER streaming; ~$0.009/min (secondary source); sessions cap at 10 min (auto-reconnect needed). No GPU needed: runs from any laptop |
| NVIDIA streaming models (Nemotron / Parakeet) | Own hardware, free | 11.9% WER on real meeting audio (AMI); needs a GPU (Omen / server); custom NVIDIA licence (legal check) |
| Deepgram / AssemblyAI | Cloud | Strong streaming options; fallback / comparison |
Cost idea: only send audio while someone is actually speaking (voice detection first), so a 1-hour, 4-person meeting
is billed for speaking time only, not 4 x 60 minutes.

**Superseded (history):** first plan = text mode via meeting chat + Microsoft "Work IQ" live transcript + the
after-meeting transcript API. Dropped by Karthi on 26 Nov (too dependent on Microsoft services).

## Part 4 draft: the 10 moments (PROPOSED 4 Dec 2026; reuses the agreed character, `../14-avatar.md`)
| # | Moment | Tile | Voice | Meeting chat |
|---|---|---|---|---|
| 1 | Joins | appears, small wave | silent | "Max is listening. Say 'Max, ...' to ask." + Pause; Teams shows recording |
| 2 | Listening | calm breathing | silent | - |
| 3 | Hears "Max, ..." | eyes light up, look at the speaker | silent (no "Yes?") | - |
| 4 | Thinking (> ~2 s) | pulse ring | "One moment..." once | status line ("Checking the decisions log...") |
| 5 | Answers | mouth moves with the voice | 1-2 sentences | full answer + sources |
| 6 | Talked over | stops at once | stops | full answer stays in chat |
| 7 | "Max, note that..." | small nod | "I've put it in the chat to confirm." | decision / task card: Confirm / Edit |
| 8 | Paused | grey, asleep | silent | "Paused. Nothing is heard until Resume." |
| 9 | Late joiner | - | - | "what you missed" in that person's 1:1 chat |
| 10 | Ends | waves, leaves | silent | organizer: "Notes ready to review" |
Open: a small sound when Max hears his name (like Alexa) or visual only.

**Live demo (4 Dec 2026):** `python run.py start` -> http://localhost:5100/?view=meeting (branch `meeting-design`):
the 10 moments on mock data with the agreed animated character; Next / Back / Replay / Play all; **Chime** on/off
(the "heard you" sound) and **Voice** on/off (the browser reads Max's lines; the real voice will be Kokoro).
Code: `teams_sim/web/src/MeetingDemo.tsx` (design only, not wired to Max).

## Part 4: animations (Karthi, 4 Dec 2026: the first demo is "too flat", plan each state again)
- Problem: listening barely moves; the talking mouth uses a fixed rhythm. Nothing reacts to real sound.
- **Listening (AGREED, Karthi 4 Dec 2026): style 2 "body ripples with the voice"**: a calm face that turns to
  whoever talks; Max's own cloud outline ripples softly with their voice (inside his shape, no rings or glow). Chosen
  from 4 styles shown side by side; rejected: a glowing ring.
- **Hears his name (AGREED, Karthi 4 Dec 2026): option 4, pop up + orange tile border**: a squash, a big pop
  up with wide eyes and small "pop" lines, and his tile border turns orange until he answers.
  Chime: ON (a short two-note sound, like Alexa).
- **Thinking (AGREED): option 1, thought bubble**: eyes up to the side, a thought bubble with bouncing dots.
- **Talked over (AGREED): option 1, oops flinch**: stops at once, a blink and small flinch back, mouth shut, then listens.
- **Paused (AGREED): option 2, falls asleep in colour**: droops, falls asleep (Zzz), the tile keeps its colour; wakes
  with a big stretch on Resume.
- **Join / leave (AGREED): option 1**: pops in with a wave; at the end waves and shrinks away twirling.
- **Talking ring (Karthi, 4 Dec 2026): keep** the two faint orange circles that pulse with his voice while he talks.
- **All Max Meeting animations are locked (4 Dec 2026).** The options pages they were picked from can be rebuilt with
  `teams_sim/web/design_pages.py` (not kept in git).
- **Talking (AGREED):** cartoon-style, not realistic. The mouth follows the **loudness** of Max's own voice (closed in
  pauses, small / open / wide / "O" on long loud sounds, closes with a small smile at the end); a small body bounce on
  stressed words, eyes squint a little on loud words. Loudness only = works with any voice (stays swappable).
- Next, one state at a time with a live preview: listening (reacts to the room's voices, eyes to the speaker, breathing,
  blinks) -> "heard you" (perk-up hop + an orange light sweep round the tile) -> thinking -> talked over -> paused /
  wake -> join / leave. Research on how the best voice assistants animate: in progress.
- In a real call Max's tile is a video stream Max sends: every animation must also work as video (to verify).
