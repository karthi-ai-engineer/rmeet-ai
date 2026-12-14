# Research 9: the plan for "Watch Max" videos (conclusion of research 6, 7, 8)

Status (9 Dec 2026): proposed, waiting for Karthi's decisions. Sources: `06-capture-list.md` (what to capture),
`07-recording-style-outside.md` (how premium product videos are made, tools, numbers), `08-recording-our-app.md`
(how our simulator can be recorded).

## The idea in one line
Record each flow **once, with the real Max**, sharp and clean; then a **virtual camera** (zoom, pan, our cursor,
captions, brand frame) is added afterwards. Nothing is filmed full-screen; only the part that matters is shown.

## Why this way
| Choice | Reason |
|---|---|
| Our own "camera player" (React + Motion), rendered frame by frame to ffmpeg | Free, our own stack, same result every render, full control. Remotion needs a paid company licence; Cap needs a paid plan; OpenScreen is "not production grade"; Motion Canvas looks abandoned; ffmpeg zoompan shakes |
| Fallback: HyperFrames (Apache 2.0) for the compose step | Active project; frame-exact capture is Linux-only, weaker on Windows |
| Record once with the real AI, keep the take | Marketing must show real answers; the fake AI from e2e is canned (rehearsals only). Real takes cost a little AI money, visible in the usage meter |
| Not Playwright's built-in video | 25 fps, VP8 at 1 Mbit/s, no sound: too soft. Use a CDP screencast at 2× (or OBS on the home PC) |

## Style rules (starting defaults, all settings)
| Rule | Value |
|---|---|
| Zoom on the action | 1.5× (range 1.25–2.2×); start 300 ms before the click; hold ~2.5 s; each zoom < 5 s |
| Camera motion | spring, no overshoot (tension 200, friction 40, mass 2.25); moves 0.7–1.0 s |
| Two actions close together (≤ 1.5 s) | pan between them over 1 s, don't zoom out and in |
| Cursor | our own, ~1.5× size, smooth path, shrinks to 0.8× for 130 ms on click + soft ripple, hidden when idle |
| Motion blur | only while the camera moves |
| Frame | brand background (track colour), rounded window 12–16 px, soft shadow, window ~85 % of width |
| Captions | one line, burned in, in our type; hold = 1 s + characters / 15 |
| Length | 6–20 s per clip; one "working day" cut (60–90 s) later |
| Sound | designed for sound off; meeting clips with Max's real voice (from the call's voice frames) + chime |
| Quality | capture at 1440×900, deviceScaleFactor 2; 60 fps masters; H.264 CRF 18–20 + VP9 WebM; poster image; GIF by ffmpeg two-pass palette |
| Honesty | label on every clip: "Recorded in our test Teams" |

## Steps
| # | Step | Where | Needs |
|---|---|---|---|
| 0a | Finish and commit Step 14 (after-meeting summary; 2 e2e tests failed on 8 Dec) | product | Karthi |
| 0b | Rename the company to **Rmeet-ai** in the world data, simulator, settings and tests (207 places, 61 files); also the +81 phone number in world facts | product (own small step) | Karthi's OK, light tests |
| 1 | Recording kit: separate data folder (env vars), snapshot/restore before each take (Reset world keeps Max's memory), one CSS file that hides simulator-only UI, open calls by URL, time travel by API, meeting brief off in meeting takes, silent fake mic | `product_marketing/` only | none |
| 2 | Capture script: drives the flow, logs clicks, typed text, element boxes per frame, voice frames | `product_marketing/` | real AI per take |
| 3 | Camera player: background, cursor, zoom/pan, captions, sound; render to MP4/WebM/GIF/poster | `product_marketing/` | heavy renders on the home PC |
| 4 | **First sample: C1 "Answer with a source you can click"** (no meeting, no company name in frame) → Karthi approves the style | | |
| 5 | The other top-8 clips: M1, M3, M4, E1 (after 0b), W1, C4 (needs a real long task, not the Pricing channel), M6 (after 0a) | | |
| 6 | "Watch Max" page + small "Watch it" links from hero, meetings band, chat, tiles, control | `site/` | |

## Decided
- **All 31 clips published (Karthi, 11 Dec 2026),** including M5, M6, M7, E3 before Step 14's tests pass (their "Wait" hold is lifted).
- Everything is finalised here first; recordings run later on a new laptop (requested: XPS 16 preferred) or the HP Omen (9 Dec 2026).
- **Rachitaa is the main on-screen person** in most clips (Karthi, 9 Dec 2026); others only where a second person is needed.
- Each clip has an action script (what happens, camera) and a words script (captions, end card); all in `10-video-scripts.md`.
- Top-bar name **"Watch Max"**; page = one big meeting video on top, then clips grouped by colour track; small "Watch it"
  links from hero, meetings band, chat section, the 7 tiles and "You stay in control" (9 Dec 2026).
- Short clips: **captions only**, no voice-over (a narrated "day with Max" cut maybe later).
- Scripts get a review by a "normal viewer" persona agent before Karthi's final OK.
- After Meena's first review (her second one is `11-viewer-review-v2.md`), Karthi approved (9 Dec 2026): two sets ("best of" ~8 + full library
  by track, setup/cost in a "For team leads & IT" group); simple sample names in DESIGNED clips; real clips end card
  "Real recording · sample team"; most clips DESIGNED in the website's style, 3–5 REAL as proof; scripts v2 by a
  specialist writer, then Meena reviews again.
- **Look rules approved (9 Dec 2026):** the style-rules table above; frame = track-colour background, rounded window,
  small Max logo, end card; sound = Max's voice + chime in REAL meeting clips only, no music; sizes = 16:9 for the
  website + square for LinkedIn. Next: an options page for the look of DESIGNED clips.
- **Scripts v3 approved as final (9 Dec 2026):** 31 clips (best-of 8), 5 REAL + 26 DESIGNED, Rachitaa main person;
  REAL end card "Real recording · example team". Answers to the writer's 11 questions are in `10-video-scripts.md`.
- **Look of DESIGNED clips = "D · Combined" (Karthi, 9 Dec 2026):** Teams layout (rail, tabs, @mention) drawn in the
  website's fonts and colours; at the key moment the card lifts out big and floats while the app blurs behind.
  Options page: `lab/src/pages/designed-look.astro#d`; images `pictures/designed-look-d-wide.png`, `-d-lift.png`.
- **ALL 31 clips are DESIGNED; no simulator recording (Karthi, 9 Dec 2026).** This replaces "5 REAL + 26 DESIGNED",
  steps 0b, 1 and 2 above, and the laptop plan: no recording kit, no Omen / new laptop needed for videos. Kept: show
  only what Max really does (a truth sheet copied from the code); meeting clips public only after Step 14's tests pass;
  Rmeet-ai only in our designed sample data. Optional later: 1–2 proof clips recorded in real Teams.
- **Plan first (9 Dec 2026):** research (own code → truth sheet `12-truth-sheet.md`; outside → UI motion
  `13-ui-motion-outside.md`), then one plan: truth sheet, components, motion kit, clip timelines, render rules,
  quality checks → review → Karthi's OK → components + motion kit + sample clip E3 → OK → parallel builders.
- **Animation approved; go on (Karthi, 9 Dec 2026):** the motion kit as shown at `lab/animation-options`
  (`15-animation-open-source.md`). Tool = **our own player**: React + Motion's maths (`spring`, `cubicBezier`, `mix`),
  every frame a pure function of t, Playwright seeks t → screenshot → ffmpeg; software rendering for identical frames;
  website keeps Motion. Fallback HyperFrames + GSAP. Scripts v4 (`10-video-scripts.md`) with the lead's 6
  recommendations: real card words, Max's real voice + chime in meeting clips (no music), L2 = real usage page,
  **first sample = C1** (not E3), Prince's task date Fri 18 Dec, M9 shows the 2 Dec decision as logged.
  Code lives in `product_marketing/feature-videos/`. Clips are made one by one, each reviewed before the next.
  Phone fixes for the website are built; discussing them waits until the desktop work is done.
- **C1 and M1 approved as the template (Karthi, 9–10 Dec 2026):** "that kind of format is good and the voice is also
  good, we can do with this itself." Next: W3, E2, C2 built in parallel (each builder owns its clip file + new ui files;
  the lead runs the full renders one at a time).
- **Viewer review fixes applied (Karthi, 10 Dec 2026, "do all"):** Meena's review (`16-viewer-review-videos.md`):
  C1 answer by ~3 s; M1 shows its source, voice = chat, Rachitaa has her own voice (`bf_emma`); end card says
  "Your AI teammate in Teams". "Watch Max" page (`/watch`) and "Watch it" links built (`npm run sync-videos`).
- **Every clip has audio: a voice-over in Max's voice (Karthi, 10 Dec 2026).** Max narrates in first person (Kokoro
  `af_heart`), written to be understood by ear and timed to the picture; captions stay as the short form of each line.
  Rules: `19-voiceover-guide.md`. Meeting clips keep their in-scene voices. No music.
  "Rachitaa" is said "Rahchithaa" (RA-chi-thaa; Karthi picked sample C, 10 Dec 2026).
- **Silent end card from now on (Karthi, 10 Dec 2026):** hearing "Max. Your AI teammate in Teams." after every short clip
  gets irritating. The 13 finished clips stay as they are (Karthi checked them: "really good, no issue"); every next clip
  ends silent.
- **Review before rendering (Karthi, 10 Dec 2026):** each clip is reviewed from a review pack (`tools/review_pack.py`:
  frames every 0.5 s plus the words spoken at each frame), fixed, then rendered once. No render just to review.
- **Top bar (Karthi, 11 Dec 2026):** "Watch Max" is 3rd in the bar as a yellow pill with a tiny live preview of Max
  (option F, `20-watch-link-options.md`): plays 2.6 s once, then rests; hover replays. The logo top left uses Max's
  real face (MaxCharacter), the same as the videos.
- **Render last, one by one (Karthi, 10 Dec 2026):** building, stills, review packs and Meena's reviews (light) happen
  first for every clip; the heavy full renders run only at the end, one clip at a time, with nothing else running, when
  Karthi says it's a good time (e.g. while he's away). Never render while builders work.
- **Watch page = Option B (Karthi, 10 Dec 2026):** player + playlist grouped by topic (`17-watch-page-plan.md`,
  `18-watch-page-components.md`). YouTube-style Up next (5 s ring, Cancel), a pale one-line description per clip, and a
  seek bar to jump to any moment. Option C dropped.
- **Max keeps his current face (Karthi, 10 Dec 2026).** No change to Max.

## Decisions for Karthi
1. Main pick (own camera player) OK?
2. Real AI for final takes (small cost), fake AI only for rehearsal?
3. Heavy renders on the home PC?
4. Top-bar name: "Watch Max" / "See it work" / "Demos"?
