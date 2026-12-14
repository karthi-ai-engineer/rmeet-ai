# Research 15: open-source animation options for our videos and the website

**9 Dec 2026.** Outside research (npm registry, GitHub, official docs and licence pages, checked 9 Dec 2026) plus a
working test in the lab: `lab/src/pages/animation-options.astro` (http://localhost:4400/animation-options).
Builds on `07-recording-style-outside.md`, `09-video-plan.md` and `13-ui-motion-outside.md` (the motion kit).

**Tags:** **[unverified]** = we could not confirm it from a primary source. Test it before we rely on it.

---

## 1. The answer first

| For | Recommendation | Why |
|---|---|---|
| **Video clips (31)** | **Our own player:** React + **Motion's free maths** (`spring`, `cubicBezier`, `mix`, `clamp`). Every style is a pure function of time t. Playwright seeks to t, takes a screenshot, and ffmpeg encodes it. | Free (MIT). It is already in our stack. The lab demo shows it works: the same t gives the same frame, byte for byte (section 4). |
| **Website** | **Motion as today** (`motion/react`), using the **same kit numbers** (curves, springs, durations). Use the View Transitions API only for page-to-page fades, if wanted. | Best React fit, hardware-accelerated, nothing new to learn. One set of numbers for the videos and the site. |
| **Fallback (videos)** | **HyperFrames + GSAP** | Turnkey seek-and-capture and very active. But it has no Motion/React adapter, GSAP's licence is not open source, and it means two animation libraries. |

**The one rule:** in clip code, nothing animates on its own. Don't use Motion's `animate`, `transition`,
`AnimatePresence` or `layout`, and don't use CSS transitions. Those run on the browser's own clock (WAAPI), and a
renderer cannot freeze them. We use Motion only as a calculator.

---

## 2. Licences (free for a company?)

| Option | Licence | Free for our company? | Catch |
|---|---|---|---|
| **Motion** 15.0.2 (8 Dec 2026; lab pins 15.0.1) | MIT | **Yes** | Motion+ ($399 one-time per developer; teams pay yearly per seat) adds examples, Studio and an AI kit. **We need none of it.** |
| **GSAP** 3.15.1 (4 Nov 2026) | "Standard no-charge licence" (Webflow) | Yes, for websites and apps, all plugins included | **Not open source.** Webflow can end the licence "at its discretion". Tools that compete with Webflow need written consent. The licence doesn't mention videos **[unverified]**, though most likely fine. |
| anime.js **v5.0.1** (8 Dec 2026; v4 is old) | MIT | Yes | none |
| React Spring 10.1.2 | MIT | Yes | none |
| Motion Canvas 3.17.2 (Dec 2024) | MIT | Yes | **Dormant** (no release in 2 years) |
| Revideo 0.11.0 (Jul 2026, now midrender/revideo) | MIT | Yes | Slow-moving |
| Theatre.js 0.7.2 (May 2024) | Core Apache-2.0, editor AGPL-3.0 | Core yes | **Stalled**; development moved to a private repo |
| lottie-web 5.13.0 / dotlottie-web 0.83.2 | MIT | Runtime yes | You author in After Effects or Lottie Creator. Lottie Creator's free tier gives 5 exports, paid is about $20+ per user per month **[unverified]** |
| Rive runtime 2.58.0 | Runtime MIT | Runtime yes | The **editor** is paid for clean exports: free exports carry a Rive splash; Cadet costs $9 per seat per month |
| View Transitions API | Web standard | Yes | Cross-document transitions are still partial in Firefox |
| **HyperFrames** v0.10.25 (8 Dec 2026) | Apache-2.0 | **Yes** | No Motion/React adapter. Its exact capture mode (`beginFrame`) needs Linux or Docker **[unverified for Windows]** |
| Remotion 4.0.549 | Own licence | **No** | Free only up to 3 people. Companies pay $25 per seat per month, or $0.01 per render with a $100/month minimum. **Rejected** |
| timecut / timesnap 0.3.3 | BSD-3 | Yes | Stale (2022). Fakes JavaScript time but **not** CSS/WAAPI animations |
| Twick 0.15.x | Custom | Unclear | Vague revenue clauses. Avoid |
| Etro | GPL-3.0 | Not for us | Copyleft. Avoid |

Sources: [motion npm](https://www.npmjs.com/package/motion), [Motion+](https://motion.dev/plus),
[GSAP licence](https://gsap.com/community/standard-license/), [GSAP free (Webflow)](https://webflow.com/blog/gsap-becomes-free),
[anime.js releases](https://github.com/juliangarnier/anime/releases), [Motion Canvas](https://github.com/motion-canvas/motion-canvas),
[Revideo](https://github.com/midrender/revideo), [Theatre.js](https://github.com/theatre-js/theatre),
[Lottie Creator free?](https://help.lottiefiles.com/hc/en-us/articles/15418024472345-Is-Lottie-Creator-free),
[Rive pricing](https://rive.app/pricing), [HyperFrames](https://github.com/heygen-com/hyperframes),
[Remotion pricing](https://www.remotion.dev/docs/license/pricing), [timecut](https://github.com/tungs/timecut).

---

## 3. What each option is good at

"Seek to t" means you can show the exact frame at any time t. A frame-by-frame video render needs this.

| Option | Best at | Seek to t? | React / our stack | Learning | Verdict |
|---|---|---|---|---|---|
| **Motion** | UI motion in React: springs, gestures, layout, exit animations | **Yes, as maths:** `spring({...}).next(ms)` is a closed formula (we tested it: any order, same value). `animate()` controls have a `.time` setter; timelines have `seek()`. Components hand opacity/transform to WAAPI, so they are **not** frozen by a fake clock | Already in use | Low | **Pick** (maths for videos, components for the site) |
| GSAP | Timelines, scroll effects, SVG; award-site favourite | Yes: `timeline.pause().seek(t)` / `.progress(p)` | Good (`useGSAP`) | Medium | Strong, but not open source and a second library |
| anime.js v5 | Light timelines, SVG; new visual editor | Yes: `.seek()`; v5 adds `engine.update(time)` (own clock) | No React bindings | Low | OK; no reason to switch |
| React Spring | Physics springs in React | **No seek** (physics steps; `advance(dt)` **[unverified]**) | Good | Medium | Poor fit for video |
| Motion Canvas | Code-driven explainer videos (canvas) | Yes, built-in exporter | **Not DOM:** we'd redraw our UI on a canvas | High | No (dormant) |
| Revideo | Motion Canvas fork with headless `renderVideo()` | Yes | Not DOM | High | No |
| Theatre.js | Visual timeline editor for web/3D | Yes (`sequence.position` **[unverified]**) | OK | Medium | No (stalled) |
| Lottie / dotLottie | Designer-made vector animations (icons, mascots) | Yes: `goToAndStop(frame)` / `setFrame()` | Player only | High (After Effects) | Not for chat UI; maybe small icons later |
| Rive | Interactive vector state machines (canvas) | State-machine time; `scrub` **[unverified]** | Player only | High (editor) | No |
| View Transitions API | Page-to-page and state-to-state crossfades in the browser | Can be paused via `document.getAnimations()`. Firefox can jump to the end (open bug) | Astro `<ClientRouter/>` | Low | Website page changes only |
| HyperFrames | HTML to video: seek every frame, capture, encode | Yes, its core idea (`window.__hf.seek(t)`) | Adapters: GSAP, CSS, anime.js, Lottie, WAAPI; **no Motion/React** | Medium | Fallback |

Notable users: Motion is used by Framer and many React design systems. GSAP is on most award sites (Awwwards).
HyperFrames is HeyGen's own video pipeline. Motion Canvas made many YouTube explainer channels.

---

## 4. What the lab demo proved

Page: **http://localhost:4400/animation-options**. Files: `lab/src/components/anim/` (`kit.ts` = the motion kit as
maths, `Stage.tsx` = 16:9 stage + clock + scrubber, `parts.tsx` = look D pieces, `moves.tsx` = 12 moves,
`ClipC1.tsx` = 10 s clip). **No new dependency:** only `motion` (already there) and its exported maths.

| Check | Result |
|---|---|
| 12 moves + a 10 s C1 clip, each with Replay (or Play) and a scrubber | Works. Texts are from the truth sheet (C1 row, Working card, answer, popover, email card, plan card). |
| Same t, two separate browser pages, shuffled order, plus after live playback | **27 of 27 frames byte-identical** with software rendering (`--disable-gpu`). |
| Same with GPU rendering | C1 is identical. Some small stages differ by **at most 2 of 255** in colour (invisible GPU noise). **Render videos with software rendering.** |
| Real scrubber: C1 at 6.9 s, then 2 s, 6.9 s, 9.5 s, 6.9 s | Same hash all 3 times. |
| Reduced motion | Every stage shows its end state, and Replay jumps to the end. |
| Console errors | None. |
| **Bug found and fixed** | A spinner drawn as a CSS-rotated box left stale edge pixels after a seek (a Chrome partial-repaint effect; up to 30/255). The fix draws the angle into the SVG instead. **Rule: no CSS `rotate` on small elements in clip code.** |

How a clip is built (the pattern the demo uses):
1. A clip is a list of times (cues) and kit values. Each style = `spring(...).next(t - start)` or
   `cubicBezier(...)(progress)`, mixed with `mix(from, to, p)`.
2. Typing jitter uses a **seeded** random. There is no `Date.now()` and no `Math.random()`.
3. Layout heights are fixed, or measured **once** after fonts load (never per frame).
4. The renderer calls `window.__anim[id].seek(t)`, waits 2 animation frames, and takes a screenshot.

---

## 5. Risks

| Risk | What we do |
|---|---|
| GPU rendering is not byte-exact | Render with `--disable-gpu` (proved exact). It is slower; frames can be split over 2-4 workers because each frame depends only on t. |
| Chrome partial repaint with rotated elements | No CSS `rotate` on small parts; draw angles in SVG. The determinism test (render twice, compare hashes) runs before every export. |
| Screenshot speed (one PNG per frame, 60 fps) | 31 short clips × 6-20 s ≈ 25,000 frames. Heavy renders only on the home PC or a server, with Karthi's OK. |
| Motion maths API changes | `spring`, `cubicBezier`, `mix` and `clamp` are exported and documented. Pin the version (`motion` 15.0.x). Our `kit.ts` wraps them, so a swap touches one file. |
| Fonts or images not ready | Wait for `document.fonts.ready` and decode images before frame 0; same Chrome build and fonts for every render. |
| Someone uses Motion components in a clip | Code review rule plus the hash test (WAAPI-driven parts would break it at once). |
| Website and video drift apart | One kit file with the numbers; the site's Motion transitions read the same values. |

---

## 6. Decisions for Karthi

1. **Videos:** our own player with Motion's maths (as in the demo), HyperFrames + GSAP only as a fallback. OK?
2. **Website:** keep Motion and use the same kit numbers. Use the View Transitions API for page changes, or no page transitions at all?
3. **Render rule:** software rendering for byte-identical frames, accepting slower renders. OK?
4. **Look of the moves:** any move on the page that feels too slow, too fast or too much (lift, camera, toast)?
