# Feature videos

Short product clips of Max (plan: `../website/research/09-video-plan.md`, scripts: `10-video-scripts.md`,
true texts: `12-truth-sheet.md`). Each clip is a web page whose every frame is a pure function of time `t`;
`render.py` steps through the time, screenshots each frame and encodes the video.

## Preview

```
npm install          # once
npm run dev          # http://localhost:4600
```

| Page | What |
|---|---|
| `/` | list of clips |
| `/preview/C1` | the clip scaled to fit, scrubber, play/pause, beat buttons. Keys: Space, ←/→ one frame, Shift+←/→ 1 s, Home |
| `/clip/C1` | only the frame (1920×1080), for the renderer. `window.seek(ms)`, `window.clipDuration`. `?t=` (ms) and `?format=1x1` |

## Render

The dev server must be running. From this folder (uses the repo's `.venv`, Edge, ffmpeg on PATH):

```
..\..\.venv\Scripts\python.exe render.py C1                 # full: mp4, webm, gif, poster, contact sheet
..\..\.venv\Scripts\python.exe render.py C1 --stills 2,9.5  # single frames to out/C1/stills (seconds)
..\..\.venv\Scripts\python.exe render.py C1 --from 8 --to 12 # part, mp4 only, to out/C1/parts
..\..\.venv\Scripts\python.exe render.py C1 --scale 0.5     # quick 960×540 draft
..\..\.venv\Scripts\python.exe render.py C1 --check         # ~20 frames twice: hashes must match
```

Other options: `--fps` (60), `--workers` (3 pages, 2–4; use 2 on battery), `--no-blur`, `--keep-master`. The renderer
runs at below-normal priority. Outputs in `out/C1/`: `C1-16x9.mp4` (H.264 CRF 18, faststart), `C1-16x9.webm` (VP9),
`C1-poster.png`, `C1.gif` (silent; 720 wide, 15 fps, 128 colours, ordered dither; steps down to 12 / 10 fps and 640
wide until it is at most 3 MB), `C1-sheet.png` (key frames).

**Review before rendering (Karthi, 10 Dec 2026).** The full render is slow, so a clip is reviewed first from a review
pack, fixed, and rendered once:

```
..\..\.venv\Scripts\python.exe tools\review_pack.py C1      # a frame every 0.5 s (--step) to out/C1/review
```

`storyboard-NN.png` shows 12 frames per page with, under each, its time and the words being spoken at that moment;
`review.md` lists every voice line with start and end. The viewer review (Meena) reads the pages in order. Karthi
listens to the final render once.

## Sound

A clip can list sound cues (`audio: [{ src, at, gainDb }]` in its `ClipDef`, files under `public/`). `render.py` mixes
them on one timeline, sets the mix to **-16 LUFS integrated, true peak at most -1 dBTP** (one gain; a limiter only if
needed), and muxes it into the MP4 (AAC 192k) and WebM (Opus 128k). The GIF stays silent. The preview page plays the
cues too.

```
..\..\.venv\Scripts\python.exe tools/make_voice.py M1 C1   # the clips' spoken lines (local Kokoro, en-us); M1 also gets the chime
```

Two kinds of clip: **meeting clips** (M1) play the voices of the scene itself, people and Max in the call, with no
narration on top; **narrated clips** (all others) have Max telling the story in his own voice. No music, no sound effects.

Each line has a speaker; `VOICES` in `tools/make_voice.py` gives each speaker a Kokoro voice:

| Speaker | Voice | Why |
|---|---|---|
| Max | `af_heart` | the product's own voice (`voice/server.py`) |
| Rachitaa | `bf_emma` | natural female English, clearly not Max (British, lower pitch); `af_bella` sounds as natural but too close to `af_heart` |
| Prince | `am_michael` | the most natural male Kokoro voice; clearly not Max (male, much lower) |

Add a person: add them to `VOICES` (never `af_heart`), then their lines to `LINES` as `(file id, speaker, words)`.
Max's spoken answer must say what his chat answer says (same key words). It writes `public/audio/<clip>/*.wav` and
`src/clips/<clip>.audio.json` (speaker, voice, length, sentence spans, level envelope per 10 ms). The clip reads the
JSON, so Max's mouth, the speaking rings, mic bars and the subtitles follow the real audio. Level the voices against
each other with each cue's `gainDb` (measure the files with ffmpeg `ebur128`). A clip with generated voices shows the
corner label (`VoiceNote`: "Computer-generated voice", or "…voices" when people speak too).

**A line cut off mid-word** (M2: someone starts talking and the call drops the rest of Max's voice): list it in `CUT`
in `tools/make_voice.py` as `{"M2": {"answer": 1400}}` (ms into the file). `make_voice.py` renders the whole line (natural
timing), keeps the first 1400 ms, fades the last `CUT_FADE_MS` (15 ms, no click) and writes that as the file; the JSON
entry gets `"cut": {"at", "fadeMs", "fullMs"}` and its envelope ends at the cut. The clip takes its cut moment from it
(`T.CUT = T.M_AT + VOICE.answer.cut.at`), so sound, mouth, badge and subtitle stop together. `render.py` needs nothing
extra (the file is already short). To move the cut, change the number and re-run `make_voice.py M2`. The chime
is the simulator's two-note chime (`teams_sim/web/src/call/audio.ts`: 880 Hz then 1320 Hz at 0.11 s), rebuilt
sample by sample.

### Narration (Max tells the story)

Rules: `website/research/19-voiceover-guide.md`. Steps:

1. Write the lines in `LINES` in `tools/make_voice.py`: `(id, "max", words)`, one short sentence per beat. **No
   `END_LINE`**: the end card is silent (Karthi, 10 Dec 2026). Add the clip id to `NARRATED` (spoken at `NARRATION_SPEED`).
2. Run `make_voice.py <ID>`. It prints each line's length and words per second.
3. In the clip: `import V from "./<ID>.audio.json"`, list the lines with their start times
   (`const LINES: Line[] = [{ id: "ask", at: 300 }, …]`, from `studio/voice.ts`) and set `audio: cuesOf(V, LINES)`.
   Start a line at least 150 ms after the camera settles, put its key word on the moment it appears on screen, and
   never let a line run into the next (`speechOf(V, line)` gives the spoken span).
4. Captions are the short form of the line (same key words) and start from the same times (`AT.<id>`).
5. End card: silent, so `<EndCard … />` without `say`; the clip lasts `T.END + KIT.endCard.holdMs`. (`say` and
   `voiceHoldMs` stay only for the 13 clips rendered before that rule; don't copy them from those clips.) Add `<VoiceNote stage={stage} />` once: the label stays
   top right for the whole clip, end card included.
   A meeting clip's narration after the meeting moment (M1): list those line ids in `NARRATED_LINES`.
   Names: `RACHITAA_PHONEMES` sets how Max says "Rachitaa" (one setting; `make_voice.py --samples` writes the
   candidates to `public/audio/samples/`); after changing it, run `make_voice.py` again for the clips that say the name.
6. Check: `tools/review_pack.py <ID>` (frames with the words spoken), a short part render with sound (`render.py <ID> --from 6 --to 9 --scale 0.5`), and ffmpeg `silencedetect`
   (-35 dB) on it to see where each line really starts and ends against the beats.

## Max's face

`src/studio/maxchar.tsx` is a **copy** of the website's `MaxCharacter.tsx` (never edit the site file) with one addition:
the `script` prop. Every frame a fresh engine replays the script (states, moves, voice level) in fixed 1/120 s steps
from a short pre-roll, so his face is a pure function of t. Remount it per frame (`key`). The end card uses it for
Max's wave (`EndCard`: logo, "Your AI teammate in Teams", the clip's line, then the call to action "Get Max for your
team"; a clip lasts `T.END + KIT.endCard.holdMs`; the 13 older clips where Max says the end line use `voiceHoldMs`).

## Add a clip

1. Copy `src/clips/C1.tsx` to `src/clips/C2.tsx`. A clip is data plus one render function:
   - `T`: the beat times (ms), the words (only real texts from the truth sheet), the camera shots.
   - `Scene({ t })`: draws the frame at time `t`. Use only `at()`, `sp()`, `chain()` etc. from `studio/kit.ts`.
2. Export a `ClipDef` (id, title, track colour, duration, beats, sheet times, poster time) and add it to
   `src/clips/index.ts`.
3. Check it in `/preview/C2`, then `render.py C2 --stills ...`, then the full render and `--check`.

Dark tracks (`dark: true` in `TRACKS`, e.g. "control" on ink): the frame carries `data-dark` and studio.css lifts the
caption pill, the window edge and the rail off the background; nothing to do in the clip. A window without the rail:
`rail: 0` in its geometry.

Rules inside clip code (else frames differ between runs): no Motion `animate` props, no CSS transitions or
animations, no `Date.now`, no unseeded random. All timings and sizes live in `KIT` (`studio/kit.ts`).
Turn a part sharp before the camera moves to it and soften the rest only after it has arrived (a blur filter on
moving text draws stepped, doubled text). No fast scrolls: swap with a short cross-fade instead (C1).
Move things with `transform`, not `top`/`left`: layout snaps to whole CSS pixels, which the camera zoom turns into
visible 3-4 px jumps. Keep the whole scene inside `#st-root` (the renderer hides it for one frame before every
capture so Chrome builds each frame fresh; without that, frames depended on the frame drawn before).

## Folders

| Path | What |
|---|---|
| `src/studio/` | the kit: timing maths (`kit.ts`), camera, cursor, captions, subtitles, frame + logo, end card, Max's face (`maxchar.tsx`), page hosts |
| `src/studio/ui/` | the look-D app parts: window, messages, cards, status, answer, source popover |
| `src/clips/` | one file per clip |
| `render.py` | frames → video (+ sound) |
| `tools/make_voice.py` | a clip's spoken lines or narration (one Kokoro voice per speaker) + the chime |
| `public/audio/` | generated sound files |
| `out/` | rendered files (work files are not kept) |
