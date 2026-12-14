# Research 7: premium product-video recording style (outside research)

**9 Dec 2026.** Outside research only (web pages, tool docs, open-source code). Nothing in our code was changed or run.
Goal: short, very smooth product videos of the simulated Teams + Max, recorded with Playwright, cropped, with a virtual
camera (zoom, pan) and brand captions. Look: Apple, Linear, Arc, Raycast, Vercel, Screen Studio.

**Tags used below**
- **[source]** = a fact from the linked page or code.
- **[our suggestion]** = a starting number we propose; no source gives it. Every number is a setting, not fixed.
- **[uncertain]** = sources disagree, are old, or we could not confirm. Test before relying on it.

Best numeric sources found: the **open-source code** of Cap and OpenScreen (two Screen Studio-style tools). Screen
Studio itself documents its settings but publishes no numbers.

---

## 1. What makes product videos feel premium

### 1.1 Camera (zoom and pan)

| Topic | What the sources say | Source |
|---|---|---|
| Default zoom | Cap auto-zoom default **1.5x**. OpenScreen default **1.8x** ("depth 3"). OpenScreen's depth scale: 1.25x, 1.5x, 1.8x, 2.2x, 3.5x, 5.0x. | [Cap physics.ts](https://github.com/CapSoftware/Cap/blob/main/apps/web/components/pages/HomeTwo/showcase/physics.ts), [OpenScreen setZoom](https://github.com/getopenscreen/openscreen/blob/main/plugin/evals/mocks/openscreen/setZoom.md) |
| Big zooms | 200-300% only on one small button or field; needs a high-res source. Keep zooms restrained. | [createademo](https://createademo.com/blog/screen-recording-best-practices), [open-design](https://open-design.ai/blog/product-demo-zoom-effects/) |
| When the zoom starts | Cap starts the zoom **300 ms before** the click and holds **2.5 s after** it. Another guide says start about 0.5 s before the click. | Cap physics.ts, [createademo](https://createademo.com/blog/how-to-add-a-zoom-effect-to-a-video) |
| How long a zoom lasts | Keep each zoom **under 5 s**, zoom out once the action is done. | [createademo](https://createademo.com/blog/how-to-add-a-zoom-effect-to-a-video) |
| Move duration | OpenScreen: move time = 600 ms + 550 ms x ln(zoom). So **0.72 s at 1.25x, 0.82 s at 1.5x, 0.92 s at 1.8x, 1.03 s at 2.2x**. Bigger zoom = longer move. | [OpenScreen constants.ts](https://github.com/getopenscreen/openscreen/blob/main/src/lib/zoomMath/constants.ts) |
| Chain, don't bounce | If two zooms are **1.5 s or less** apart, OpenScreen does not zoom out and in again: it **pans** from one to the next over **1.0 s**. | [OpenScreen zoom-transitions.ts](https://github.com/getopenscreen/openscreen/blob/main/src/lib/ai-edition/timeline/zoom-transitions.ts) |
| Larger moves take longer | Material: duration should grow with the size and distance of the motion. Extra-long tokens are 700-1000 ms. | [Material motion tokens](https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md) |
| Readability | Screen Studio offers a "Focused" camera style that "stabilizes quickly, making it easier to read", and a "Smooth" one for creative content. | [Screen Studio Look & Feel](https://screen.studio/guide/animations) |

### 1.2 Spring or bezier?

| Option | Facts | Use it for |
|---|---|---|
| **Spring** (Cap's choice) | Cap replaced fixed-duration easing with a spring-mass-damper for zoom amount and zoom center. A new target keeps the current speed, so chained moves never jerk. Defaults: **tension 200, friction 40, mass 2.25**. Cursor spring ("Mellow"): **tension 470, friction 70, mass 3**. [source: [Cap zoom_spring.rs](https://github.com/CapSoftware/Cap/blob/main/crates/rendering/src/zoom_spring.rs), [Cap configuration.rs](https://github.com/CapSoftware/Cap/blob/main/crates/project/src/configuration.rs)] | Camera zoom and pan, cursor. |
| What that spring means | Our calculation: damping ratio about 0.94 (almost no overshoot), settles in about **0.5-0.6 s**. In Motion, the same feel is a spring with `bounce: 0` and `visualDuration` around 0.6 s ([Motion spring docs](https://motion.dev/docs/spring) list `visualDuration` and `bounce`). [our suggestion for the Motion mapping] | |
| **Bezier** | Material: emphasized decelerate `cubic-bezier(0.05, 0.7, 0.1, 1)` for things entering; emphasized accelerate `cubic-bezier(0.3, 0, 0.8, 0.15)` for things leaving; standard `cubic-bezier(0.2, 0, 0, 1)`. [source: Material tokens above] | Captions, titles, cards entering or leaving. |
| Cursor path | Cap's demo moves the cursor between points with a **minimum-jerk** curve `x^3(10 - 15x + 6x^2)` (soft start, soft stop). | Our drawn cursor. |

### 1.3 Cursor

| Topic | What sources say | Source |
|---|---|---|
| Replace the real cursor | Screen Studio records with the cursor hidden and **re-adds it in post**, so size and smoothing can change later. Cap does the same (size, type, smoothing presets, hide, hide when idle). | [Screen Studio cursor size](https://screen.studio/guides/custom-macos-cursor-size), [Cap docs](https://cap.so/llms-full.txt) |
| Size | "Slightly larger than default" so clicks are easy to follow. **[our suggestion]** 1.4-1.6x the normal size at 1080p. | [createademo](https://createademo.com/blog/screen-recording-best-practices) |
| Click effect | Cap: cursor shrinks to **0.8x over 130 ms**, then springs back. **[our suggestion]** add a soft ring ripple of about 300-400 ms in brand color. | Cap physics.ts |
| Hide when idle | Screen Studio and Cap both offer "hide when idle". **[our suggestion]** fade out after 1.5-2 s without movement, fade in 150 ms. | [Screen Studio cursor](https://screen.studio/guide/cursor) |
| Move speed | Move deliberately, pause before important clicks, no frantic movement. | [createademo](https://createademo.com/blog/screen-recording-best-practices) |

### 1.4 Motion blur

| Fact | Source |
|---|---|
| Screen Studio has a blur strength slider and separate switches for cursor moves, zoom in/out and pans. | [Screen Studio Look & Feel](https://screen.studio/guide/animations) |
| Film rule: shutter open half of each frame ("180 degree shutter") looks natural. | [StudioBinder](https://www.studiobinder.com/blog/what-is-the-180-degree-shutter-rule/) |
| Remotion's `CameraMotionBlur`: shutter angle default **180**, **5-10 samples** (sub-frames averaged per frame). Render time grows with samples; can dull colors. | [Remotion docs](https://www.remotion.dev/docs/motion-blur/camera-motion-blur) |
| **[our suggestion]** Blur only during camera moves and fast cursor moves, never on still text. 5 samples. Skip it on the i5 laptop if renders get too slow. | |

### 1.5 Framing

| Topic | Notes |
|---|---|
| Background + padding | Screen Studio and Cap both put the recording on a background (color, gradient, image) with padding, rounded corners, shadow. [source: [Cap docs](https://cap.so/llms-full.txt), [Screen Studio help](https://www.screen.studio/help)] |
| Numbers | No source gives pixel values. **[our suggestion]** at 1920x1080 output: window fills about 85% of width at zoom 1x; corner radius 12-16 px; one soft shadow (large blur, low opacity); brand gradient background, calm (no busy patterns). |
| Crop | Show only the part that matters (one pane, one card), never the whole desktop. Check zoomed frames at the real small player size, not only full screen. [source: [open-design](https://open-design.ai/blog/product-demo-zoom-effects/)] |

### 1.6 Pacing, typing, captions, length, sound

| Topic | Facts | Our starting number |
|---|---|---|
| Hold on a result | Netflix subtitle rule: minimum on screen **5/6 s**; adult English max reading speed **20 characters/s** (17 for children). [source: [Netflix marketing timed text](https://backlothelp.netflix.com/hc/en-us/articles/115000239632-Timed-Text-Style-Guide-Supplementals-Marketing-Assets), [Szarkowska et al.](https://ueaeprints.uea.ac.uk/id/eprint/100082/1/6_Szarkowska_et_al.pdf)] | **[our suggestion]** hold = 1 s (to find it) + characters / 15, at least 1.5 s. A 60-character answer = about 5 s. |
| Typing speed | No source. Real typing (about 3-5 characters/s) looks slow on video. | **[our suggestion]** 12-20 characters/s (Playwright key delay 50-80 ms), slight random jitter; long text: type the first words, then let the rest appear. |
| Clip length | Wistia (2016, 564k videos): engagement holds up to about **2 minutes**, then drops. Wistia 2024: little difference between 1 and 5 minutes, drop after 5. [source: [Wistia](https://wistia.com/blog/optimal-video-length), [Wistia 2024](https://wistia.com/blog/insights-state-of-video-report)] [uncertain: 2016 numbers come from summaries] | **[our suggestion]** one feature = one clip of 6-20 s; overview video under 60-90 s. |
| Sound off by default | LinkedIn's own 2017 research: only **37%** of mobile B2B viewers usually have sound on; 21% keep it off. Feed videos autoplay muted. The popular "79-80% muted" number is unverified. [source: [LinkedIn 2017](https://business.linkedin.com/en-uk/marketing-solutions/blog/posts/content-marketing/2017/Breaking-the-sound-barrier-for-B2B-video-content), [LinkedIn help](https://www.linkedin.com/help/linkedin/answer/a565326)] | Every clip must work **muted**: burned-in captions carry the story. |
| Captions / titles | No numeric source. | **[our suggestion]** one short line (up to about 8 words), brand font, outside or below the app window, enters with emphasized decelerate 400-500 ms (fade + 8-12 px rise), leaves faster (250-300 ms). |
| Sound (when on) | No numeric source. | **[our suggestion]** subtle UI sounds on clicks and on Max's arrival, quiet; Max's own voice (Kokoro) where he speaks in a call; music optional and low, or none. Loudness target for web around -16 to -14 LUFS [uncertain: common practice, not checked]. |

---

## 2. Technical capture quality

### 2.1 The capture options

| Method | Quality | Smoothness | Audio | Notes |
|---|---|---|---|---|
| **Playwright `recordVideo`** | Poor for marketing: **VP8 at 1 Mbit/s hardcoded**, realtime, 1 thread; size defaults to viewport fit into **800x800**. No quality option; requests to add one were closed or are unanswered. | Realtime, drops frames | None | [Playwright videos](https://playwright.dev/docs/videos), [dev.to deep dive](https://dev.to/mutsuntsai/replacing-playwrights-hardcoded-vp8-encoder-a-deep-dive-into-pagescreencast-43ee), [issue #31424](https://github.com/microsoft/playwright/issues/31424) |
| **Playwright `page.screencast`** (v1.59+) | JPEG frames to an `onFrame` callback with `size` and `quality`; `fps` option (v1.64, default 25) only applies when saving to `path`. Also has `showActions`, `showChapter`, `showOverlay` annotations. | Frames come **only when the page repaints**; one test on Windows delivered about 19 of 25 fps with naive timing. Fix: stamp frames by wall clock, duplicate the last frame to fill gaps. | None | [Playwright Screencast](https://playwright.dev/docs/api/class-screencast), dev.to above |
| **CDP `Page.startScreencast`** (raw) | `format` jpeg **or png**, `quality`, `maxWidth/maxHeight`, `everyNthFrame`, needs an ack per frame. | Same repaint-driven timing. | None | [CDP Page.pdl](https://github.com/ChromeDevTools/devtools-protocol/blob/master/pdl/domains/Page.pdl) |
| **Frame by frame ("seek, then shoot")** | Best: every frame is a full screenshot (PNG) at any size. | **Perfect and repeatable**, because time is frozen between shots. Slow to render, but never drops a frame. | None (add later) | [HeyGen HyperFrames article](https://www.heygen.com/research/html-to-video), [timecut](https://github.com/tungs/timecut) |
| **OS screen recording** (OBS, ffmpeg `ddagrab`) | High (60 fps, choose codec and CRF). | Smooth if the PC keeps up. | **Yes** (WASAPI loopback) | [ffmpeg ddagrab](https://ayosec.github.io/ffmpeg-filters-docs/7.1/Sources/Video/ddagrab.html). Limit: a headed window cannot be bigger than the monitor, so a 2x-sharp capture needs a large high-res screen (the home PC, not the laptop). |

### 2.2 How "frame by frame" works on a live app (and its limits)

- **Time control.** Playwright's clock fakes `Date`, `setTimeout`, `setInterval`, `requestAnimationFrame`, `performance`
  and more, so JS-driven animation can be stepped: run 16.7 ms, screenshot, repeat. **It does not control CSS
  animations** ([Playwright clock](https://playwright.dev/docs/clock)). timecut has the same limit: CSS transitions
  and video "will likely not render as intended" ([timecut](https://github.com/tungs/timecut)).
  [uncertain] Motion runs some animations through the browser's own animation engine (WAAPI), which the fake clock
  probably does not drive. Needs a short test on our app.
- **Chrome's true frame control** (`HeadlessExperimental.beginFrame`) needs `chrome-headless-shell` and special flags.
  HeyGen says it works on Linux; on Windows and macOS they fall back to plain screenshots, which they call "less
  robust" ([HeyGen](https://www.heygen.com/research/html-to-video)). puppeteer-capture lists Linux and Windows and
  calls the API a moderate-high long-term risk ([puppeteer-capture](https://github.com/alexey-pelykh/puppeteer-capture)).
- **Video inside the page** is unreliable under capture; HyperFrames extracts video to numbered images and swaps an
  `<img>` per frame. Lesson for us: feed recorded footage to our editor as **image frames, not a `<video>` tag**.
- **Practical split for our app** [our suggestion]:
  - Scenes with Max's **voice** (calls) must run in **real time** (audio and mouth sync), so: realtime screencast.
  - The **camera, cursor, captions and background** are drawn later in a separate player page that is rendered
    frame by frame. So camera moves are perfectly smooth even if the source app was captured at 25-30 fps.

### 2.3 Sharpness, fps, sound

| Topic | Facts and advice |
|---|---|
| deviceScaleFactor 2 | Doubles source pixels so zoomed text stays crisp. Our calculation, with a 1440x900 CSS viewport (2880 px wide source) and the window at 85% of the output width: a **1080p output stays sharp up to about 1.75x zoom**; a 1440p output only up to about 1.3x. For 2.2x zooms at 1080p use deviceScaleFactor 2.5-3 or a smaller viewport. |
| 60 vs 30 fps | Cap Studio records at 60 fps by default and exports 15/30/60 ([Cap docs](https://cap.so/llms-full.txt)). Pans and zooms look clearly smoother at 60. **[our suggestion]** render website clips at 60 fps; LinkedIn MP4 and GIF at 30 (or lower for GIF) to save size. |
| Smooth frames from a live app | Use wall-clock timestamps and fill gaps by repeating frames (constant frame rate); first encode fast and near-lossless (libx264 ultrafast CRF 18 or lower), final encode in a second pass, so slow encoding never shortens the recording ([dev.to](https://dev.to/mutsuntsai/replacing-playwrights-hardcoded-vp8-encoder-a-deep-dive-into-pagescreencast-43ee)). Run capture on the stronger home PC when possible. |
| Sound | Playwright and CDP capture **no page audio** (dev.to above). Options: (1) **[our suggestion, preferred]** log every sound the page plays (file, time) and rebuild a clean track with ffmpeg; Kokoro voice clips can be saved as files from our voice server; (2) OS loopback capture (OBS, Cap, ffmpeg) during a headed run; (3) separate Kokoro narration, mixed in with ffmpeg. |

---

## 3. Tools to build the edit

| Tool | Camera keyframes / auto-zoom | Licence (checked Dec 2026) | Windows | Status | Quality | Effort |
|---|---|---|---|---|---|---|
| **Custom React + Motion player, rendered frame by frame with Playwright** | We write it: camera = pure function of time (spring or bezier) driven by our event log (clicks, element boxes). | Ours (Motion is MIT). | Yes | n/a | As good as we make it; full brand control. | Medium-high once; then cheap per clip. |
| **Remotion** | React; `interpolate`/`spring` per frame; `CameraMotionBlur`. Mature. | **Not free for us.** Free only for individuals and companies of **up to 3 people**; headcount of the whole company counts. Otherwise a Company License: Creators **$25 per person per month**, Automators $0.01/render with **$100/month minimum**, Enterprise from $500/month. Remotion 5.0 makes telemetry mandatory for Automators. ([FAQ](https://www.remotion.dev/docs/license/faq), [pricing](https://www.remotion.dev/docs/license/pricing)) | Yes (Windows x64, [docs](https://www.remotion.dev/docs/chrome-headless-shell)) | Very active | Very high | Medium |
| **HyperFrames** (HeyGen) | Plain HTML + GSAP/CSS/WAAPI, seek-then-capture; about 450 ready blocks incl. camera moves; Studio app. | **Apache 2.0**, no fees or thresholds. | Yes (app + CLI), but frame-exact mode is Linux; Windows uses a less robust fallback ([HeyGen](https://www.heygen.com/research/html-to-video)) | Very active (pushed 9 Dec 2026, ~97k stars) | High | Medium; not React/Motion. Needs Node 22.19+ and FFmpeg. |
| **Revideo** | TypeScript generator functions, `renderVideo()`, React `<Player/>`, audio export. | MIT | Not stated [uncertain] | Last commit 15 Jul 2026, v0.11.0; small team ([repo](https://github.com/midrender/revideo)) | High | Medium |
| **Motion Canvas** | Generator-function timelines, editor UI. | MIT | Yes | **Stale:** last release v3.17.2 (Dec 2024), last code commit Feb 2025 ([repo](https://github.com/motion-canvas/motion-canvas)) | High | Medium |
| **Plain ffmpeg** (`crop`, `zoompan`, `scale`) | Expressions per frame. | LGPL/GPL | Yes | Active | **zoompan jitters**: bug #4298 open about 10 years; upscaling first only partly helps and costs memory and time ([trac #4298](https://trac.ffmpeg.org/ticket/4298)). | Low for static crops; bad for smooth camera. Use ffmpeg for crops, encodes, GIFs, audio mixing. |
| **Cap** (desktop app) | Auto-zoom from clicks, spring camera, cursor effects, motion blur. | Core **AGPLv3**; their app: personal use free, **commercial use needs a paid plan** ($29/yr or $58 one-time per license) ([Cap docs](https://cap.so/llms-full.txt), [LICENSE](https://github.com/CapSoftware/Cap/blob/main/LICENSE)) | Yes (Win 10 1903+) | Active, v0.6.3 Nov 2026 | Very high | Low (GUI) |
| **OpenScreen** | Auto-zoom from clicks, follows cursor; manual zooms; background, padding. | MIT, free commercial use | Yes | Original repo **archived** (Oct 2026); continued at [getopenscreen/openscreen](https://github.com/getopenscreen/openscreen) (v2.4.0, 23 Nov 2026). README warns "not production grade". | Good | Low (GUI) |
| **Screenity** | Chrome extension, smooth zoom; zoom keyframes are in paid "Pro". | GPL-3.0 (v3+) | Yes (Chrome) | Active ([repo](https://github.com/alyssaxuu/screenity)) | Medium | Low |
| **FlowCap, CloseScreen** | Small forks or clones with spring zoom. | MIT | Yes | 0-1 stars, single maintainers. Not recommended. | ? | - |

Note: GUI recorders (Cap, OpenScreen) record the real screen with a human or a script moving the real mouse. They are
great for a quick look or as a quality benchmark, but they are not scriptable end to end and not repeatable.

---

## 4. Export settings for the web

| Output | Settings | Source / tag |
|---|---|---|
| **H.264 MP4** (plays everywhere) | `libx264 -preset slow -crf 18-20 -pix_fmt yuv420p -movflags +faststart`. CRF 23 is default; 17-18 is "visually lossless". No x264 tune is made for UI text; `-tune stillimage` is worth one test. | [ffmpeg H.264 wiki](https://trac.ffmpeg.org/wiki/Encode/H.264?version=87); CRF 18-20 for sharp text: third-party [uncertain] |
| **VP9 WebM** | Google VOD table: 1080p CRF **31**, target 1.8 Mbit/s (30 fps) or **3 Mbit/s (60 fps)**; 1440p CRF 24, 6-9 Mbit/s. Two-pass. For small UI text start lower (CRF 28-31) and compare. | [Google VP9 settings](https://developers.google.com/media/vp9/settings/vod) |
| **AV1** | Smallest files, but Safari decodes AV1 **only with a hardware decoder** (iPhone 15 Pro+, M3 Macs+). Always keep an H.264 fallback. | [Bitmovin](https://bitmovin.com/blog/apple-av1-support/) |
| Source order | `<source>` AV1 or VP9 WebM first with a `type` codecs string, MP4 last. | [our suggestion] |
| Autoplay loop | `<video autoplay loop muted playsinline poster="...">`. Chrome always allows muted autoplay; iPhone needs `playsinline` to play inline. | [web.dev](https://web.dev/articles/replace-gifs-with-videos), [Chrome autoplay](https://developer.chrome.com/blog/autoplay) |
| Poster | A clean, meaningful frame (the result, not frame 0) as WebP/AVIF; `preload="metadata"` or lazy-load below the fold. | [our suggestion] |
| Reduced motion | With `prefers-reduced-motion: reduce`, do not autoplay; show the poster with a play button. | [MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion) |
| Size targets | web.dev example: same clip as GIF 3.7 MB, MP4 551 KB, WebM 341 KB. **[our suggestion]** hero loop under about 2-4 MB, small feature loops under 1 MB. | [web.dev](https://web.dev/articles/replace-gifs-with-videos) |
| **GIF** | Two passes: `palettegen` (use `stats_mode=diff` when only part of the frame moves) then `paletteuse` (`dither=bayer:bayer_scale=3-5`, `diff_mode=rectangle`), `lanczos` scaling, about 15 fps. | [pkh.me GIF guide](https://blog.pkh.me/p/21-high-quality-gif-with-ffmpeg.html) |
| GIF on LinkedIn | Sources disagree: some say upload through the photo button keeps animation, others say LinkedIn shows GIFs as still images. Size limit cited as 5 MB (some say 2 MB). [uncertain] | [AuthoredUp](https://authoredup.com/blog/how-to-post-a-gif-to-linkedin), [TechSmith](https://www.techsmith.com/blog/how-to-post-animated-gifs-on-social-media/) |
| **LinkedIn video** (safer than GIF) | MP4 H.264, at least 3 s, up to 5 GB, aspect 1:2.4 to 2.4:1; 1:1 or 4:5 suits the mobile feed. Plays muted, so burn in captions. TechSmith says MP4 under 15 s autoplays and loops [uncertain]. | [LinkedIn video ad specs](https://www.linkedin.com/help/linkedin/answer/85306), [Brandwatch](https://www.brandwatch.com/blog/linkedin-video-specs/) |
| Animated WebP | Fine for the website if a video tag is not possible; LinkedIn's listed formats do not include WebP [uncertain]. Prefer `<video>` on our site. | [our suggestion] |

---

## 5. Recommendation

### Main pick: our own two-stage pipeline (Playwright capture, then a React + Motion "camera player" rendered frame by frame)

| Stage | What happens |
|---|---|
| **1. Capture** | A Playwright script drives the live simulator in headless Chromium: viewport about 1440x900, **deviceScaleFactor 2**, real cursor hidden. Frames: CDP/`page.screencast` stamped by wall clock, filled to a constant 30-60 fps, saved near-lossless. Alongside: an **event log** (JSON) with every click point, target element box (`boundingBox()`), typed text and every sound played (file + time). Calls with Max's voice run in real time. |
| **2. Compose** | A small React + Motion page (in `product_marketing/`) reads the frames (as images), the event log and a short shot list (which zooms, which captions). It draws: brand background, rounded window, shadow, our own cursor (min-jerk path, click shrink 0.8x / 130 ms, ripple, hide when idle), camera (spring like Cap's 200/40/2.25, zoom 1.5x default, start 300 ms before a click, chain zooms under 1.5 s apart with a 1 s pan), captions, optional motion blur on moves only. Time is a pure input: `seek(t)`. |
| **3. Render** | Playwright opens the player, for each frame calls `seek(t)`, takes a screenshot, pipes it to ffmpeg. Output 60 fps masters, then H.264 / VP9 (/ AV1) / GIF / LinkedIn MP4 with the settings above. |
| **4. Sound** | ffmpeg builds the track from the event log: Kokoro voice clips, subtle UI sounds, optional Kokoro narration, optional quiet music. Every clip must also work muted. |

**Why:** free (only our code + MIT/Apache parts), runs on Windows, uses our exact stack (React, Motion, Node, ffmpeg),
repeatable (re-run the script after a UI change and get the same video), camera smoothness does not depend on the
laptop's capture speed, and the camera and cursor numbers above come straight from proven tools.

**Risks:**
- Building the player is real work; first clip is slow, later clips are cheap.
- Live capture at 2x on the i5 laptop may drop frames: use the home PC for capture, or capture scenes without audio
  with the fake clock (needs a test, because CSS and WAAPI animations may not follow the fake clock).
- Rendering frame by frame is slow on the laptop, worse with motion blur (5 samples = about 5x the work). Fine for
  short clips; heavy renders on the home PC.
- Auto-zoom from clicks is only a starting point; a human still tunes each shot list.

### Fallback: HyperFrames for stage 2 (keep our Playwright capture and event log)

Apache 2.0, no fees, very active, made for "HTML to deterministic MP4", ready camera-move blocks, local render.
**Risks:** authoring is HTML + GSAP, not React + Motion; its frame-exact mode is Linux-only, Windows uses a weaker
fallback (could use Docker or WSL on the home PC [uncertain how well this works]).

**Not chosen:** Remotion (best-in-class, but needs a paid Company License for a company of more than 3 people);
Cap (commercial use needs a paid plan); OpenScreen (free and quick for a look or benchmark, but GUI, not scriptable,
"not production grade"); Motion Canvas (stale); plain ffmpeg zoompan (jitter bug); Playwright `recordVideo` (1 Mbit/s VP8).

---

## Summary

**Top 8 premium techniques (numbers are starting defaults, all settings):**
1. Zoom on the action: **1.5x** default (1.25-2.2x range), start **300 ms before** the click, hold about **2.5 s**, each zoom under 5 s.
2. Spring camera, no overshoot: Cap's **tension 200 / friction 40 / mass 2.25** (settles in about 0.5-0.6 s); moves of **0.7-1.0 s**, longer for bigger zooms.
3. Chain nearby zooms (**1.5 s or less** apart) with a **1 s pan** instead of zooming out and back in.
4. Own cursor: bigger (about **1.5x**), min-jerk path, click shrink to **0.8x in 130 ms** plus ripple, hidden when idle.
5. Motion blur only during moves: **180 degree** shutter, **5-10** samples.
6. Framing: crop to what matters, brand background, rounded window (**12-16 px**), soft shadow, about **85%** width.
7. Pacing for muted viewing: hold results **1 s + characters/15** (Netflix max 20 chars/s), clips **6-20 s**, burned-in one-line captions.
8. Crisp output: **deviceScaleFactor 2** (sharp to about 1.75x zoom at 1080p), **60 fps** masters, H.264 **CRF 18-20** + VP9 WebM, `autoplay muted loop playsinline`, GIFs via palettegen/paletteuse.

**Pipeline:** Playwright captures the live app (2x, hidden cursor, event log) then a React + Motion camera player, rendered frame by frame with Playwright, feeds ffmpeg; sound rebuilt from the log with Kokoro. Fallback: HyperFrames (Apache 2.0) for the compose stage.
