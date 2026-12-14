# Research 18: components, build contract and motion spec for the "Watch Max" page (options B and C)

Status (10 Dec 2026): **spec for the builders.** No site code was changed. Builds on `17-watch-page-plan.md` (the
options and wireframes), `13-ui-motion-outside.md` (the motion rules) and `15-animation-open-source.md` (Motion on the site).

Karthi's decisions this spec follows (10 Dec 2026):
1. Build **B** (player + playlist) and **C** (wall + theatre), with a small switch to flip between them.
2. **"Up next" card** when a clip ends: a 5 s ring fills around a play button. Clicking it plays the next clip at once.
   **Cancel** animates the card out and nothing plays. The same card works at the end of a topic.
3. A **one-line description** per clip under its title, in a thin, pale font.
4. **Rich, smooth, calm motion.** Professional, never gimmicky.

**Tags:** **[source]** = from the linked page or code. **[observed]** = what we saw, no published numbers.
**[ours]** = our pick; every number is a starting value, kept in one file (`motion.ts`).

---

## 1. The short answer

| Part | Pick | New dependency? |
|---|---|---|
| Video player | **Native `<video>` + our own controls** (today's `WatchHero` logic, moved into a shared hook) | No |
| Countdown ring | **SVG circle with `pathLength="1"`**, filled by a Motion value that a pausable `animate()` drives, linear | No |
| Playlist (B) | **Native scroll box** (`overflow-y: auto`, sticky group headers, `overscroll-behavior: contain`). No Radix ScrollArea. | No |
| Theatre (C) | **Radix Dialog** (already installed) for focus, Esc and screen readers, **plus Motion `layoutId`** so the poster grows into the player | No |
| Hover previews (C) | **Muted video after a 300 ms hover pause**, mouse only, one at a time. It uses a small 6 s preview file that `sync-videos` makes. | No |
| B/C switch | **Two links** (`?layout=b`, `?layout=c`) in a small floating pill. A Motion `layoutId` pill slides between them. | No |

**Zero new dependencies.** Everything uses `motion` 15, `@radix-ui/react-dialog` and React 19, which are already in
`package.json`.

---

## 2. Research: the options for each part

### 2.1 Video player

| Option | Quality / a11y | React 19 + Astro | Size | Licence, upkeep | Verdict |
|---|---|---|---|---|---|
| **Native `<video>` + our buttons** | As good as we make it. Today's hero already has real buttons, Sound on, Full screen, reduced motion and Save-Data. | Perfect (plain DOM) | 0 kB | n/a | **Pick.** Our clips are short MP4/WebM files with no streaming, no ads and captions burned in. A player library would add weight and fight our styling. |
| Video.js v10 (`@videojs/react`) | Strong. It is a joint rewrite of Video.js, Plyr, Vidstack, Media Chrome and Mux Player. | Yes | about 51 kB on its own site; 164-316 kB with Mux engines | Open source. GA on 1 Oct 2026 [source], but the React docs still say beta [source]. | **Later, only if** we need streaming (HLS), caption tracks or analytics. Too young and too much for 27 short MP4s. |
| Vidstack | Was excellent | Yes | — | Its team moved to Video.js v10, and Vidstack is in **security-only maintenance** [source] | No (frozen) |
| Media Chrome | Good, web components | React wrappers in the same package | about 41 kB gzip [source] | MIT. The team is also on v10 now. | No (web components plus our React state means two sources of truth) |
| Plyr | OK | Wrapper needed | — | MIT; folded into v10 | No |

### 2.2 Countdown ring

| Option | Verdict |
|---|---|
| **SVG `<circle pathLength="1">` + `strokeDasharray: 1` + `strokeDashoffset = 1 - p`**, with `p` a Motion value driven by `animate(p, 1, { duration: remaining, ease: "linear" })`. The controls give `.pause()`, `.play()` and `.stop()`. | **Pick.** It is about 30 lines with nothing new. It pauses and resumes exactly, and it runs on Motion's frame loop. **Linear** is right here: a countdown is constant progress (Emil: linear only for constant motion) [source: 13 §4]. |
| Drive it from `video.currentTime` | No. The video has ended when the card shows, so there is no media time to follow. |
| CSS `@keyframes` + `animation-play-state` | Works, but it can't report the remaining time or fire "done" reliably when the tab is hidden. |
| Libraries (react-countdown-circle-timer etc.) | No. It is an extra dependency for 30 lines, and those libraries re-render React every frame. |

### 2.3 Playlist (option B)

| Option | Verdict |
|---|---|
| **Native `overflow-y: auto` box** with `scrollbar-gutter: stable`, `overscroll-behavior: contain`, sticky group headers, and our scrollbar style from `global.css` | **Pick.** Wheel, trackpad, touch, keyboard and screen readers all work natively. Edge fades use CSS scroll-driven animations where supported (Chrome and Safari 26) and stay static elsewhere. |
| Radix ScrollArea | It keeps native scrolling and keyboard support [source], but it only adds custom-drawn scrollbars, and it would be a new dependency. Not worth it. |
| Virtual list | No. 31 rows is tiny. |

### 2.4 Theatre (option C)

| Option | Good | Bad | Verdict |
|---|---|---|---|
| **Radix Dialog + Motion `layoutId`** | Radix gives focus trap, Esc, `aria-modal`, scroll lock and focus return [source: Radix]. `layoutId` animates the tile's poster into the theatre frame and back. When the modal is wrapped in `AnimatePresence` it "animates back to its origin", and the shared transition uses the timing of the element being animated **to** [source: Motion docs]. **Springs can be interrupted**: Esc mid-open reverses smoothly. | Needs `forceMount` on the Radix parts inside `AnimatePresence`. | **Pick** |
| View Transitions API (React 19.3 `<ViewTransition>`, stable since Sept 2026 [source]; same-document in Chrome, Safari 18 and Firefox 144 [source]) | Native and cheap | It morphs **screenshots**, so the page can't be clicked during the change. It **can't be interrupted**: a new transition skips the old one. It also clashes with the site's own `@view-transition { navigation: auto }` page fade. | No, keep it for page-to-page fades only |
| Motion Primitives "Morphing Dialog" (MIT) | Same `layoutId` idea, a good reference | Its focus trap is hand-made, and the trigger's label is "Open dialog <id>" [source: its code] | Copy the **pattern**, not the code |
| Magic UI "Hero Video Dialog" (MIT) | — | It uses an iframe. Its backdrop is a `role="button"`, it has no focus trap, its play dot grows 1.2x on hover, and it uses heavy backdrop blur [source: its code] | Don't copy. It is the slop example. |

**Why the morph looks clean here:** the tile poster and the theatre frame are both **16:9**, so the shared-layout
animation is a pure move and scale with no stretching. Motion also corrects `borderRadius` and `boxShadow` during the
scale, but only when they are set through `style` or `animate`, not through a CSS class [source].

### 2.5 Card hover previews (option C)

| Option | Verdict |
|---|---|
| **Muted `<video>` on hover after a 300 ms pause**, from a small preview file | **Pick.** It is the real clip and costs little data. A full clip is about 2.3 MB for 17 s (C1); a 6 s, 640 px, silent preview is about 150-250 kB [ours, to measure]. The pause skips previews when the mouse only passes over a tile. |
| Full MP4 as the preview | This is the fallback when there is no preview file. It is heavy across 27 tiles. |
| Animated poster (WebP/AVIF loop or sprite sheet) | It needs a new asset pipeline, it is lower quality, and it still costs bytes. No. |
| Preview on keyboard focus | Yes, but only after **600 ms** of focus, so Tab-ing across 27 tiles doesn't start 27 videos. |

### 2.6 B/C switch

**Pick: a two-link segmented control** (`<a href="?layout=b">` and `<a href="?layout=c">`). With JavaScript it changes
the URL in place (`history.replaceState`, hash kept) and swaps the layout; without it, the links still work. The active
pill is a `motion.span layoutId` with the same spring as `KitTabs`. It is not a Radix ToggleGroup (that would be new) and
not Tabs (there is no tab panel next to it).

### 2.7 Component galleries: what to take, what to leave

| Gallery | Licence | Worth adapting | Slop to leave |
|---|---|---|---|
| **Motion's own examples** (motion.dev "Modal: shared layout", App Store cards) | Docs examples | The **reference** for the theatre morph | — |
| Motion Primitives | **MIT** [source] | Morphing Dialog pattern; "Transition Panel" (crossfade between panels) | Hand-made focus traps; text-shimmer and spotlight effects |
| shadcn/ui | MIT | Behaviour of Dialog and Toggle Group (they wrap Radix, which we already use) | Its Tailwind classes (we use plain CSS) |
| Origin UI | MIT [unverified] | Small segmented-control and switch patterns | — |
| Magic UI | **MIT** [source] | Nothing for this page | Hero Video Dialog (see above), border beams, shine borders, meteors, "magic card" glow |
| Aceternity UI | **Own licence, not open source** [source] | "Expandable card" idea only (same `layoutId` trick; don't copy code) | Spotlight, background beams, 3D card tilt, glowing borders, "lamp" effects |
| Cult UI | MIT [unverified] | Nothing needed | Dynamic-island and texture effects |

### 2.8 How the best do it

| Who | What they do | Numbers |
|---|---|---|
| **YouTube "Up next"** | When a video ends: the next video's card, Cancel and Play now. On desktop the countdown is a **ring around the play button**. A 2019 Android test switched to a number in the corner with "Cancel" and "Play now" buttons and an X [source]. Cancel stops the next video [source: YouTube help]. | **8 s** countdown in that test [source]. Ours is 5 s (Karthi). |
| **Netflix** tiles | Hovering a tile waits a moment, then the tile grows into a bigger card with a muted preview, overlapping its neighbours. Clicking opens a "preview modal" that grows out of the tile. | **No published numbers** [observed]. Teardowns animate only `transform` and `opacity` [source: Wealthfront]. |
| **Apple TV+ (web)** | Posters lift with a soft shadow on hover; the title page opens as its own page. | No numbers [observed] |
| **Apple product pages** | "Get the highlights": muted inline clips with a pill control and a visible pause button | See 17 §2 |
| **Linear changelog** | Inline video, click to play, calm, no hover tricks | No numbers [observed] |
| **Raycast, Arc** | Plain thumbnails or links (Raycast's go to YouTube) | — |
| **Sonner (Emil Kowalski)** | Toast timers **pause when the tab is hidden**; the toast stays while hovered; enter uses `transform 400ms ease` [source] | We use the same pause rules for the ring. |

**Honest gap:** none of these products publish their durations or easings. Our numbers come from the site's motion
kit (13), Motion's spring maths and Material/Apple guidance, as in research 13.

---

## 3. Build contract (3 builders in parallel)

### 3.1 Who owns which file

| Owner | Files | Class prefix |
|---|---|---|
| **Shared** (builder S, or the lead) | `src/pages/watch.astro` · `src/components/watch/WatchApp.tsx` · `state.ts` · `data.ts` · `motion.ts` · `usePlayer.ts` · `Player.tsx` · `UpNext.tsx` · `useCountdown.ts` · `LayoutSwitch.tsx` · `Icons.tsx` · `src/styles/watch.css` · `src/data/video-notes.json` · `scripts/sync-videos.mjs` · `src/data/videos.json` (generated). Deletes `WatchHero.tsx` and `ClipGrid.tsx`. | `wt-` |
| **Option B** | `src/components/watch/b/OptionB.tsx` · `b/Playlist.tsx` · `b/PlaylistRow.tsx` · `b/TrackJump.tsx` · `b/NowPlaying.tsx` · `src/styles/watch-b.css` | `wb-` |
| **Option C** | `src/components/watch/c/OptionC.tsx` · `c/Wall.tsx` · `c/TrackRow.tsx` · `c/ClipTile.tsx` · `c/usePreview.ts` · `c/Theatre.tsx` · `c/FilterChips.tsx` · `src/styles/watch-c.css` | `wc-` |

Rules:
- B and C **never edit shared files.** If they need a change there, they ask the lead.
- **Order:** builder S writes the interface files first: `data.ts` types, `state.ts`, `motion.ts`, and a stub of
  `Player`, `UpNext` and `usePlayer` with the exact props below. B and C start once those exist. S then fills in the
  real behaviour behind the same props.
- `watch.astro` imports all three CSS files. Because each option's CSS uses only its own prefix, they never clash.
- B and C read motion values **only** from `motion.ts`. They must not write raw numbers in their own files, except
  CSS hover transitions, which use the `--wt-*` variables from `watch.css`.

### 3.2 Data

**New file `src/data/video-notes.json`**, written by hand and keyed by clip id:

```json
{
  "M1": { "description": "Rachitaa asks Max out loud in a call. He answers in two sentences, with the source in the chat." },
  "C1": { "description": "Ask in chat, get the answer with a numbered source that opens the exact message." }
}
```

- One sentence, **at most 90 characters**, plain words. It must match `12-truth-sheet.md`: no feature Max doesn't have.
- Builder S writes all 31 lines from `10-video-scripts.md` and checks them against the truth sheet (Karthi reviews them).

**`scripts/sync-videos.mjs` changes:**
1. Read `video-notes.json`. If the file is invalid, stop with an error. Add `description: notes[id]?.description ?? null`
   to each clip. Log a warning for a listed clip with no description, and for a note whose id is not in the table.
2. When ffmpeg is installed, write `public/videos/<ID>/<ID>-preview.mp4`: the first 6 s, 640 px wide, no audio,
   `-crf 30 -movflags +faststart`. Set `preview: "/videos/<ID>/<ID>-preview.mp4"`, or `null` without ffmpeg. The
   `.gitignore` already leaves out `public/videos/**/*.mp4`.

**`data.ts` (shared) exports:**

```ts
export type TrackId = "meetings" | "answers" | "memory" | "follow" | "mail" | "control" | "leads";
export type GroupId = TrackId | "start";                 // "start" = B1 "Meet Max", outside the tracks
export type Layout = "b" | "c";

export type Clip = {                                      // from videos.json
  id: string; title: string; track: string; bestOf: boolean; seconds: number; sound: boolean;
  width: number; height: number; mp4: string; webm: string | null; poster: string; thumb: string;
  description: string | null;                             // new
  preview: string | null;                                 // new
};

export type Group = {
  id: GroupId; name: string; line: string;                // "start": name "Start here", line ""
  tone: string; on: string;                               // CSS values, as today
  clips: Clip[]; seconds: number;                         // total length, for "3 clips · 0:44"
};

export const CLIPS: Clip[];                               // as today
export const GROUPS: Group[];                             // "start" first (if B1 exists), then the 7 tracks in page order; empty groups left out
export const LIBRARY: Clip[];                             // GROUPS.flatMap(g => g.clips): the play order
export const HIGHLIGHTS: Clip[];                          // M5, M6, E3, M1, C1, W3, E2, C2 (live ones only); C15 as spare while fewer than 6 are live
export function groupOf(clipId: string): Group;
export function indexIn(queue: Clip[], clipId: string): number;
export function nextIn(queue: Clip[], clipId: string): { clip: Clip; newGroup: Group | null } | null;
                                                          // newGroup is set when the next clip is in a different group; null at the end of the queue
export type Target = { kind: "clip"; clipId: string } | { kind: "group"; groupId: GroupId } | { kind: "highlights" };
export function resolveHash(hash: string): Target | null; // "#C1" → clip, "#answers" → group, "#highlights" → highlights, unknown → null
export function clock(s: number): string;                 // as today
export function spoken(s: number): string;                // as today
export const DEFAULT_LAYOUT: Layout = "b";                // Karthi's choice later: one line
export const SHOW_LAYOUT_SWITCH = true;                   // internal review: switch off when one option is chosen
export const UP_NEXT_SECONDS = 5;                         // Karthi, 10 Dec 2026
```

### 3.3 Shared state (`state.ts`, provided by `WatchApp`)

```ts
export type Queue = "library" | "highlights";
export type WatchState = {
  layout: Layout;
  clipId: string;             // the current clip (B: in the player; C: in the theatre, or the last one played)
  queue: Queue;
  theatreOpen: boolean;       // C only
  chainStopped: boolean;      // true after the viewer presses Pause, or Cancel on Up next; Play sets it to false
  autoplay: boolean;          // B's Autoplay switch; default true; kept in sessionStorage
  heard: boolean;             // sound was turned on once in this visit (then it stays on)
  muted: boolean;
  noAuto: boolean;            // reduced motion OR Save-Data: nothing starts by itself, no countdown
  resumeAt: number | null;    // seconds, carried across a layout switch
};
export type WatchActions = {
  select(clipId: string, how: "user" | "chain" | "hash"): void;  // updates clipId, replaceState("#id"), announces "Now playing"
  setQueue(q: Queue): void;
  setLayout(l: Layout): void;           // replaceState("?layout=l" + hash), keeps clipId, sets resumeAt
  openTheatre(clipId: string, via: "tile" | "hash"): void;
  closeTheatre(): void;
  stopChain(): void; resumeChain(): void;
  setAutoplay(on: boolean): void;
  setSound(on: boolean): void;
  announce(text: string): void;         // writes into the one aria-live region
};
export const WatchContext: React.Context<{ state: WatchState; act: WatchActions } | null>;
export function useWatch(): { state: WatchState; act: WatchActions };
```

### 3.4 `watch.astro`, `WatchApp` and the switch

- **Page:** the compact heading (as on the wireframes), then `<div class="wt-app" id="watch-app">`, then the CTA and the
  footer.
  - Inside the app div sits a **no-JS list**, built in Astro: every group as a heading plus a list of links to the MP4,
    with title, length and description. It stays useful for search engines.
  - Then `<WatchApp client:only="react" />`.
- **No flash and no jump:** a tiny inline script in the page head runs before paint:
  - It sets `document.documentElement.dataset.watchLayout` from `?layout`, or `b` when the value is missing or invalid.
  - It adds the class `js`.
  - CSS then hides the no-JS list under `.js` and gives `.wt-app` a `min-height` for that layout, so the footer doesn't
    jump when the island mounts:
    - B: `clamp(560px, 52vw, 760px)`
    - C: `1400px`
    - Phones: B `auto`; C `1200px`
  - `client:only` means no hydration mismatch, because the server never renders the island.
- **WatchApp** (one React island):
  - It wraps everything in `<MotionConfig reducedMotion="user">`.
  - It reads `?layout` and `location.hash` once on mount and listens for `hashchange`.
  - It holds `WatchState` and renders `<LayoutSwitch/>` (when `SHOW_LAYOUT_SWITCH` is on) and the chosen option.
  - Each option loads lazily (`React.lazy(() => import("./b/OptionB"))`), so each one is its own chunk.
  - It keeps one `<p class="sr-only" aria-live="polite">` for announcements.
- **Deep links:**

| Link | Option B | Option C |
|---|---|---|
| `#<clipId>` (e.g. `#C1`) | Load that clip in the player and play it muted when it is in view. Scroll the player into view, and scroll its row to the top of the playlist. | **Open the theatre with that clip** (fade-scale, no morph, because no tile was clicked), muted autoplay. Closing it scrolls the tile into view and focuses it. |
| `#<trackId>` (e.g. `#answers`) | First clip of that group, as above | Scroll to that row. Its heading gets a one-time tone underline sweep. No theatre. |
| `#highlights` | `queue = "highlights"`, play its first clip | Open the theatre with the highlights queue |
| unknown / not live yet | The default (first clip of the library, paused until in view) | The top of the wall |

- **Address bar:** every clip change calls `history.replaceState` with `#<clipId>`, so the back button gets no extra
  steps. The `?layout=` part stays.
- **LayoutSwitch:**
  - `<nav class="wt-switch" aria-label="Review: page layout">` with two links, "B · Playlist" and "C · Wall", using
    `aria-current="page"` on the active one.
  - It is fixed bottom-left (16 px from both edges; 12 px on phones) with a small "Review" label, so it reads as an
    internal tool.
  - It sits on a z-index below the Radix overlay, so while the theatre is open, Radix makes the rest of the page inert.
  - Each link is 36 px tall (44 px on phones).
  - A click calls `setLayout` and doesn't reload the page.

### 3.5 Shared player (`usePlayer.ts` + `Player.tsx`)

```ts
type PlayerOptions = {
  clip: Clip;
  start: "in-view" | "now" | "never";   // B: "in-view"; C theatre: "now"; noAuto: "never"
  resumeAt?: number | null;
  onEnded(): void;
};
type PlayerApi = {
  videoRef: React.RefObject<HTMLVideoElement>;
  playing: boolean; ended: boolean; muted: boolean; still: boolean;
  progress: MotionValue<number>;        // 0..1, updated every animation frame while playing (smooth bar, no React re-render)
  play(fromTop?: boolean): void; pause(): void; toggle(): void;
  soundOn(): void; soundOff(): void; fullscreen(): void;
};
export function usePlayer(o: PlayerOptions): PlayerApi;

type PlayerProps = PlayerOptions & {
  variant: "inline" | "theatre";
  overlay?: React.ReactNode;            // UpNext goes here, inside the frame, before the control bar in DOM order
  frameLayoutId?: string;               // C: "wc-frame-<clipId>" for the morph
  frameRadius?: number;                 // set through style (so Motion corrects it during the morph): 22 inline, 18 theatre
  showInfo?: boolean;                   // title + description + chip under the frame (B yes; C theatre renders its own header)
};
export default function Player(p: PlayerProps): JSX.Element;
```

Behaviour (kept from `WatchHero`, plus the new parts):
- **One `<video>` element for the whole visit.** A new clip changes the `src`; the element is not remounted. This keeps
  the browser's "the viewer allowed sound" state, so the next clip may play with sound.
  - If `play()` with sound is refused anyway, the player mutes, plays, and shows "Sound on" again.
- **Autoplay** is muted. In B it plays while at least 50 % of the player is on screen. It pauses when the tab is hidden
  (`visibilitychange`).
- **Sound on:** the first time, the clip restarts from the beginning. After that, sound stays on across clips.
- **Pause** calls `stopChain()`. **Play** calls `resumeChain()`.
- **Progress bar:**
  - A `scaleX` driven by `progress`, read from `video.currentTime` in a `requestAnimationFrame` loop while playing.
    This replaces today's 0.26 s CSS transition, which lagged.
  - When the clip changes, the bar resets to 0 with no animation.
- **Changing clips:**
  - The new poster is set as the `poster` attribute.
  - A poster layer (an `<img>` over the video) fades in at once and fades out when `playing` fires. This avoids a
    black flash between clips.
- **`data-state`** on the frame (`idle|playing|paused|ended`), for browser tests.

### 3.6 Up next (`UpNext.tsx` + `useCountdown.ts`)

```ts
type UpNextProps = {
  next: Clip;
  newGroup: Group | null;               // set = topic change → eyebrow "Next topic", the topic chip in its tone
  mode: "count" | "manual";             // manual = autoplay off (B switch), noAuto, or chainStopped
  seconds?: number;                     // default UP_NEXT_SECONDS
  hold?: boolean;                       // the parent's extra pause (B: player < 50 % in view)
  compact?: boolean;                    // phones / small frames: no thumbnail, smaller ring
  onPlay(via: "click" | "key" | "timer"): void;
  onCancel(): void;
};
export function UpNext(p: UpNextProps): JSX.Element;    // rendered inside <AnimatePresence> by the option
export function EndCard(p: { onReplay(): void }): JSX.Element;  // after the last clip of the queue: "That's every clip." + Get Max + Watch again (no countdown)

export function useCountdown(seconds: number, running: boolean, onDone: () => void):
  { progress: MotionValue<number>; remaining(): number };
```

Details are in section 5.

### 3.7 Which queue and when the card shows

| | Option B | Option C |
|---|---|---|
| Queue | `LIBRARY` (B1 first, then every track in order). `HIGHLIGHTS` if opened from `#highlights`. | In the theatre: `LIBRARY` from the clicked clip. "Play the highlights" button: `HIGHLIGHTS`. |
| A clip ends | The Up-next card shows over the frame: `mode = autoplay && !noAuto && !chainStopped ? "count" : "manual"` | Same card, inside the theatre frame. No Autoplay switch in C; Cancel is enough. |
| The next clip is in another group | The same card with `newGroup` set ("Next topic · Answers with sources") | Same |
| The queue ends | `EndCard` | `EndCard` inside the theatre |

---

## 4. Motion spec

### 4.1 Tokens (`motion.ts`, the only place with numbers)

Springs are given as Motion physics (`mass: 1` everywhere). The `≈` column shows the same spring as Motion's
`visualDuration`/`bounce` (formula in 13 §0). Every spring below has **no visible overshoot** (damping ratio 0.92 to 1).

| Token | Value | ≈ | Used for |
|---|---|---|---|
| `EASE_OUT` | `[0.16, 1, 0.3, 1]` | the site's existing curve (TopBar, CapabilityFilter, AskMax) | entrances, crossfades |
| `EASE_STD` | `[0.2, 0, 0, 1]` | Material standard | exits, colour changes |
| `LINEAR` | `"linear"` | — | the countdown ring, the progress bar |
| `SPRING_PILL` | stiffness 520, damping 42 | ≈ 0.23 s, ratio 0.92 | every sliding indicator (switch pill, active row, chips). Same as `KitTabs`. |
| `SPRING_UI` | stiffness 440, damping 42 | ≈ 0.25 s, bounce 0 | small parts: Up-next buttons, chips |
| `SPRING_CARD` | stiffness 224, damping 30 | ≈ 0.35 s, bounce 0 | the Up-next card, filter rows moving |
| `SPRING_STAGE` | stiffness 135, damping 23 | ≈ 0.45 s, bounce 0 | page-load player/wall entrance |
| `SPRING_THEATRE_OPEN` | stiffness 110, damping 21 | ≈ 0.50 s, bounce 0 | poster → theatre morph |
| `SPRING_THEATRE_CLOSE` | stiffness 171, damping 26 | ≈ 0.40 s, bounce 0 | theatre → poster (exits are about 0.8x) |
| `DUR` | `fast 0.12 · short 0.18 · base 0.24 · medium 0.3 · slow 0.45` (s) | — | tweens |
| `STAGGER` | `rows 0.035 · groups 0.06 · inner 0.04` (s) | — | lists |
| `HOVER_INTENT` | 0.3 s (mouse) · 0.6 s (keyboard focus) | — | previews |

CSS mirrors in `watch.css`: `--wt-ease-out`, `--wt-ease-std`, `--wt-fast: 120ms`, `--wt-short: 180ms`,
`--wt-base: 240ms`, `--wt-medium: 300ms`, `--wt-slow: 450ms`.

**Motion vs CSS:** hover, press and colour changes are **CSS transitions** (cheap, no React). Anything that enters,
leaves, morphs, slides between places or counts down is **Motion**.

### 4.2 Every moment

"What moves" lists only what changes. Everything else stays still (one focus at a time).

| # | Moment | What moves and how | Reduced motion | Phone (390 px) |
|---|---|---|---|---|
| 1 | **Page load** | 1. h1: opacity 0→1, y 12→0, `slow` `EASE_OUT`. 2. Side copy +60 ms, same. 3. B: player frame opacity 0→1, scale 0.985→1, y 16→0, `SPRING_STAGE`, +120 ms; playlist rows (only the first 8) opacity + y 6→0, `base`, stagger `rows`, starting +200 ms. C: filter chips +120 ms (opacity, `base`); the **first two track rows** opacity + y 10→0, `medium`, rows `groups` apart, tiles inside `inner` apart (at most 6). Rows below the fold get **no** scroll-reveal. The first poster is preloaded so the frame never animates empty. | Everything simply appears (opacity 0→1, `short`, no y and no scale) | Same, with y distances halved |
| 2 | **Switching layouts** | Pill slides `SPRING_PILL`. Old layout: opacity →0, y →−8, `short` `EASE_STD`. New: opacity 0→1, y 8→0, `medium` `EASE_OUT` (`AnimatePresence mode="wait"`). The page scroll is kept at the top of `.wt-app`. **The clip carries over:** B→C marks the current tile "Last played" (a small tone dot, no auto-open); C→B loads the theatre's clip at `resumeAt` and keeps playing if it was playing. | Pill jumps; layouts swap instantly | Same |
| 3a | **Pick a clip (B row)** | Active indicator slides to the row (moment 4). Player: the new poster layer fades in, `short`, then the video plays and the poster fades out. Info under the player: old title/description opacity →0, y →−6, `fast`; new title opacity 0→1, y 6→0, blur 2→0 px, `base`; description follows +80 ms (moment 9). Track chip background colour, `medium` CSS. If the player is off screen (phones), `scrollIntoView({ block: "start", behavior: "smooth" })`. | Poster swap with no fade; text swaps instantly | Smooth scroll up to the player |
| 3b | **Pick a topic (B jump chips)** | Chip pill slides `SPRING_PILL`. The list scrolls to the group header (`scrollTo` smooth, native). Nothing plays until a row is clicked: jumping only moves the list. | List jumps | The chips are one sideways row (the only sideways scroll); the chosen chip scrolls into view |
| 3c | **Pick a topic (C filter chips)** | Chip pill slides `SPRING_PILL`. Rows that leave: opacity →0, scale →0.98, `short` `EASE_STD`. Rows that stay move up with `layout`, `SPRING_CARD`. Rows that come back: opacity 0→1, y 8→0, `base`. "All 27" brings every row back. | Rows hide and show with no movement (opacity, `fast`) | Same |
| 4 | **Playlist active-row indicator (B)** | One `motion.span layoutId="wb-now"` inside the active row: a 3 px tone bar on the left plus an 8 % tone tint over the row. It slides with `SPRING_PILL`. The scroll box has `layoutScroll` (needed, or the slide jumps by the scroll offset [source]). The "now playing" glyph: 3 small bars (scaleY 0.35↔1, 1.1 s loop, 160 ms phase gap, sine in-out) **while playing only**; they freeze when paused. The list auto-scrolls the new active row into view (`block: "nearest"`, smooth) unless the viewer scrolled the list in the last 3 s. | The bar and tint jump; a static ▶ replaces the moving bars | No scroll box: the list is in the page flow, so the indicator just slides |
| 5a | **Poster → theatre (C)** | Overlay: opacity 0→1, `medium` `EASE_OUT` (ink at 55 %, with a fixed `backdrop-filter: blur(6px)` that is not animated; no blur on phones). Frame: the tile's poster frame (`layoutId="wc-frame-<id>"`) grows into the theatre frame, `SPRING_THEATRE_OPEN`; radius 14→18 px through `style`. The theatre header (chip, "clip 1 of 6", close) and footer (title, description, controls) enter **after about 70 % of the morph**: opacity + y 8→0, `base`, delay 0.18 s, header then footer `inner` apart. The morph layer uses the **thumb** (the same image as the tile); the video fades in over it, `short`, when `playing` fires. The wall behind does **not** scale or move. | Overlay + theatre fade in, `short`, no morph | The theatre is a full-screen sheet (frame full width at the top, chrome below). The morph still runs (it is just a transform). Close button 44 px. |
| 5b | **Theatre → poster** | Chrome: opacity →0, `fast`. Frame morphs back to the **current** clip's tile (that may differ from the one clicked if the chain moved on), `SPRING_THEATRE_CLOSE`. Overlay fades out, `base` `EASE_STD`, finishing with the frame. If that tile is less than 50 % on screen, scroll it to the centre **instantly** first (hidden behind the still-dark overlay), then morph. Focus goes to that tile (`onCloseAutoFocus`: prevent the default, then focus it). Opened from a deep link: fade-scale 1→0.98 out instead of the morph. Pressing Esc mid-open reverses the spring smoothly. | Fade out, `fast` | Same |
| 6a | **Hover or focus on a tile (C)** | Mouse only (`(hover: hover) and (pointer: fine)`): the poster image (not the frame) scales 1→1.03 inside the clipped frame, `slow` CSS ease-out; a ready-made shadow layer goes opacity 0→1, `base`; the title colour goes `--ink-2`→`--ink`, `base`. After `HOVER_INTENT` the preview `<video>` (muted, `playsinline`, `preload="none"`, src set only now) fades in, `base`, once `playing` fires. A "Preview · muted" label fades in, `short`, and a 2 px tone line at the bottom tracks the preview's time. Leaving: video opacity →0, `fast`, then pause, reset, and drop the src. **Only one preview at a time** (one module-level owner in `usePreview`). Press: tile scale 0.98, `fast`. Keyboard: focus ring at once (no animation), same lift, preview after 0.6 s. | No zoom and no preview; shadow and colour only, `fast` | No hover. No preview. Press only. Tiles in a 2-column grid. |
| 6b | **Hover on a playlist row (B)** | Row background → `--mist`, `fast` CSS; thumb image 1→1.04 inside its frame, `base`. Press: row scale 0.985, `fast`. No preview (the player is right there). | Background only | Press only |
| 7a | **Up-next in** | A scrim on the frame (bottom-to-top gradient, ink 0→55 %) fades in, `medium`. Card (bottom-right of the frame on desktop): opacity 0→1, y 12→0, scale 0.97→1, `SPRING_CARD`, transform-origin bottom right. Inside, eyebrow → thumb + title + description → buttons, `inner` stagger. **The ring starts filling 0.25 s after the card lands**, so it is seen starting from empty. | Card fades in, `short`, no scale and no y. **No countdown** (`mode: "manual"`). | **Compact:** card centred over the frame, no thumbnail, title on 2 lines max, ring button 56 px, Cancel 44 px tall |
| 7b | **Ring fill** | `progress` 0→1 over 5 s, `LINEAR`. Ring: 3 px stroke in the track tone over a 3 px track at 25 % white, round caps, starting at 12 o'clock (`rotate(-90deg)` on the SVG). **Held** (hover, focus inside, tab hidden, B player out of view): the ring stops and its stroke dims to 60 %, `short`. Resuming continues from the same point. | No ring; a plain Play button | Same as desktop |
| 7c | **Cancel out** | Card: opacity →0, y →8, scale →0.98, `short` `EASE_STD`. Scrim fades out, `medium`. Then the big "Play again" button fades in, +0.1 s, `short`. Nothing plays. The bar's Play button stays. | Fade, `fast` | Same |
| 7d | **Play now / timer done** | Clicked early: the ring finishes to full, `fast` linear (closure). Card: opacity →0, scale →0.98, `short`. In the same frame the next clip's poster fades in on the frame, `short`, and the video starts. The scrim leaves with the card. | Instant swap | Same |
| 8 | **Topic change** (the chain crosses into a new group) | B: the active indicator slides into the new group (moment 4); the list scrolls that group's sticky header to the top; the jump-chip pill slides to the new topic, `SPRING_PILL`; the player chip's colour and the frame's background tone change, `medium` CSS. C theatre: the header chip swaps text with a blur crossfade (old out `fast`, new in `base`, 2 px blur → 0); the "clip 3 of 6" → "clip 1 of 4" numbers roll (old y 0→−100 %, new +100 %→0, `medium` `EASE_OUT`, tabular numbers). | Text swaps instantly; colours change, `fast` | Same |
| 9 | **Description reveal** | It appears 80 ms after the title: opacity 0→1, y 4→0, blur 2→0 px, `base` `EASE_OUT`. It plays only when the clip changes in the B info area and the C theatre footer. Tiles and rows show it statically (no motion). | Opacity only, `fast` | Same; 2 lines max |

**Description style ("thin and pale"):** `font: 360 15px/1.45 var(--font-body)` (Hanken Grotesk is variable, so 360
works), `color: var(--ink-3)` (#5b5f6b, 6:1 on white, still AA), `text-wrap: pretty`, at most 2 lines
(`line-clamp: 2`). In C tiles it is 14 px and 1 line. In the theatre it is 15 px on white. **Don't go lighter than
`--ink-3` or below weight 340**: thin grey text at 14 px turns blurry on Windows and fails contrast.

---

## 5. Up next: the full spec

### 5.1 Look (desktop)

The card sits inside the frame, 24 px from the bottom-right corner, 360 px wide. It has a white background, 16 px radius and the site's lift shadow.

| Row | Content |
|---|---|
| Eyebrow | "Up next" (or "Next topic", with a chip in the new topic's tone), 13 px, weight 700, `--ink-3` |
| Body | 96×54 thumb (radius 8) · title (16 px, weight 700, 2 lines max) · description (14 px, weight 360, `--ink-3`, 1 line) |
| Buttons | **Ring button** (52 px circle: tone ring around an ink disc with a white ▶; name "Play now: <title>") · **Cancel** (text button, 40 px tall, `--ink-2`) |

The ring button is the main action, as on YouTube. Cancel is quieter but always visible: never shown only on hover.

### 5.2 States

| State | Enters when | What shows | Leaves to |
|---|---|---|---|
| `hidden` | — | Nothing | `counting` (clip ended, mode count) · `waiting` (clip ended, mode manual) |
| `counting` | The clip ended and autoplay is allowed | Card + ring filling | `held` · `playing-next` · `cancelled` |
| `held` | **Any** of: pointer over the card, focus inside the card, `document.hidden`, B player < 50 % in view | Ring stopped and dimmed | `counting` when every hold condition is gone (it continues with the remaining time) |
| `waiting` | Manual mode (autoplay off, reduced motion, Save-Data, or the viewer pressed Pause before the end) | Card with a still ring (empty) and the same buttons | `playing-next` · `cancelled` |
| `playing-next` | Ring done, Play now clicked, or Enter | Card exits; the next clip loads | `hidden` |
| `cancelled` | Cancel, Esc, or the X of the theatre while counting (that only cancels; a second X closes) | Card exits; "Play again" over the frame | `hidden`. The chain is stopped until the viewer presses Play. |

`data-state` on the card carries these names, for tests.

Pausing on hover is deliberate. It follows Sonner, and WCAG 2.2.1 wants a timer that the viewer can turn off or extend
[source]. Cancel turns it off, B's Autoplay switch turns it off for good, and hold extends it.

### 5.3 Keyboard

| Key | Where focus is | Does |
|---|---|---|
| **Esc** | Anywhere in the player area, on the card, on `<body>`, or in the theatre | **Cancel** (counting or waiting). In C, the theatre's Esc handler calls `preventDefault()` while the card is visible, so the **first Esc cancels and the second closes the theatre**. |
| **Enter** | On `<body>`, on the frame, or on the ring button | **Play now.** Enter on another focused button keeps doing that button's own job (we never take over Enter on other controls). |
| Tab | — | The card's buttons come right after the frame in DOM order, so one Tab from the frame reaches "Play now", then Cancel. |
| Space | On the player | Pause or play, as today |

**Focus is never moved to the card when it appears** (moving focus by itself would be disruptive). When the card
leaves while focus is inside it: after Play now, focus goes to the frame; after Cancel, to the big "Play again" button.

### 5.4 Screen readers (one `aria-live="polite"` region, shared)

| When | Announced once (never every second) |
|---|---|
| Card shows, counting | "Up next: <title>. Plays in 5 seconds. Press Escape to cancel." |
| Card shows, topic change | "Next topic, <topic name>: <title>. Plays in 5 seconds. Press Escape to cancel." |
| Card shows, manual | "Up next: <title>. Press Enter to play." |
| Cancelled | "Autoplay cancelled." |
| Next clip starts | "Now playing: <title>, <spoken length>." (this already happens in `select`) |

The card is `role="group"` with `aria-labelledby` (eyebrow + title). The ring SVG is `aria-hidden`. The ring button's
name stays fixed, so screen readers don't repeat it.

### 5.5 Timing rules

- `useCountdown` uses Motion's `animate()` controls (`pause`, `play`, `stop`) on a Motion value. Remaining time =
  `seconds × (1 − progress)`.
- **Tab hidden** (`visibilitychange`): hold. Back: resume from the same point. Browsers slow timers in hidden tabs, so
  we never count wall-clock time while hidden.
- When `progress` reaches 1, `onDone` fires **once**: a guard blocks a double play when a click and the timer arrive
  together.
- The video stays paused on its last frame under the card. We never loop or restart it behind the card.

---

## 6. Phones (390 px), all in one place

| Part | B | C |
|---|---|---|
| Layout | Player full width (radius 14), then info, then the playlist **in the page flow** (no scroll box; sticky group headers under the top bar), then the CTA | Track rows become a **2-column grid** of tiles (no sideways rows). The filter chips are one sideways row. |
| Touch targets | Rows at least 64 px tall; buttons 44 px | Tiles are big; chips 44 px |
| Hover | None; press states only | No previews |
| Theatre | — | Full-screen sheet. The morph is kept. The close button sits top-right at 44 px. |
| Up next | Compact card | Compact card |
| Switch | Bottom-left, 44 px | Same |

---

## 7. Do not (slop list)

| Don't | Why |
|---|---|
| Glows, neon outlines, spotlight blobs, "border beams", spinning or moving gradients, shimmer on text | Template look (Magic UI, Aceternity); takes the eye off the clips |
| Overshoot or bounce on content (cards, tiles, theatre, text) | Every spring here has a damping ratio of 0.92 or more. Motion's **default** springs overshoot 7-12 %, so always pass a token [source: 13 §0]. |
| 3D tilt on tiles, parallax, a page that scales back behind the theatre | It harms reading, and repainting a big page is costly |
| Netflix-style tiles growing over their neighbours | It hides the next titles and makes the wall jump while scanning |
| Sideways-scrolling rows for clips | NN/g: people miss sideways content (17 §2). The only sideways scroll is the chip row on phones. |
| Controls only visible on hover | Phones have no hover. Cancel, Pause, Sound and Close are always visible. |
| Scroll-reveal on every section, or scroll-jacking | Slows scanning; reads as a template |
| Autoplay with sound; a preview that keeps playing after the pointer leaves | Browser policy and courtesy |
| A ticking number ("5, 4, 3…") in text or read aloud each second | Noisy. The ring shows time, and the announcement happens once. |
| Moving focus to the Up-next card by itself | Disorienting for keyboard and screen-reader users |
| Animating `box-shadow`, `height`, `width`, `top` or the blur radius | Jank. Animate `transform`, `opacity` and a ready-made shadow layer. |
| View Transitions or remounting the `<video>` for clip changes | Can't be interrupted; loses the sound permission |
| Skeleton shimmer loaders | We have posters: show them |
| Equalizer bars or any loop that keeps moving while the clip is paused | Motion must mean something |
| More than 2-3 parts moving at once, or the same duration everywhere | Small things fast, cards medium, the theatre slow (13 §7) |
| Sparkle or "AI magic" icons, confetti, cursor followers, magnetic buttons | Gimmicks |

---

## 8. Checks for the builders (on top of 17 §5)

1. Both layouts at 1440, 1024 and 390 wide, with **only M1 and C1 live** (today's data) and with stand-in data for 27
   clips.
2. Every deep link in §3.4, in both layouts, with and without `?layout=`.
3. Up next:
   - Every state.
   - Esc and Enter.
   - Hover and focus hold.
   - Hidden tab (switch tabs mid-count, come back, check it continues).
   - Theatre Esc order.
   - A double click on Play now plays once.
4. Reduced motion: nothing starts by itself, no countdown, no morph.
5. Sound carries to the next clip, or falls back to muted with "Sound on" shown again.
6. Keyboard only, through both layouts. Screen-reader announcements are read once each.
7. No console errors. Layout shift at load (CLS) is under 0.05 in both layouts.

## Sources

- Video.js v10 GA, Vidstack and Media Chrome folded in: https://www.mux.com/blog/video-js-v10-is-ready-for-your-mux-videos ·
  https://www.mux.com/blog/five-players-one-future-how-we-re-building-video-js-v10 · https://videojs.org/ ·
  React install docs (beta label, Vidstack security-only): https://videojs.org/docs/framework/react/how-to/installation.md
- Media Chrome (MIT, about 41 kB gzip): https://github.com/muxinc/media-chrome · https://videojs.org/blog/videojs-v10-beta-hello-world-again
- Radix ScrollArea (native scrolling kept): https://www.radix-ui.com/primitives/docs/components/scroll-area
- Radix Dialog: https://www.radix-ui.com/primitives/docs/components/dialog
- Motion layout animations (`layoutId`, `AnimatePresence` back to origin, scale correction, `layoutScroll`, `layoutRoot`):
  https://motion.dev/docs/react-layout-animations · shared-layout modal example: https://motion.dev/examples/react-modal-shared-layout
- Motion `reducedMotion="user"` (turns off transform/layout, keeps opacity): https://motion.dev/docs/react-motion-config
- React 19.3 `<ViewTransition>` stable: https://react.dev/blog/2026/09/09/react-19-3 · browser support:
  https://developer.chrome.com/blog/view-transitions-in-2025
- Motion Primitives (MIT) Morphing Dialog source: https://github.com/ibelick/motion-primitives/blob/main/components/core/morphing-dialog.tsx
- Magic UI (MIT) Hero Video Dialog source: https://github.com/magicuidesign/magicui/blob/main/apps/www/registry/magicui/hero-video-dialog.tsx
- Aceternity UI licence: https://ui.aceternity.com/licence
- YouTube autoplay and Cancel: https://support.google.com/youtube/answer/6327615 · Up-next countdown test (8 s, ring → number):
  https://9to5google.com/2019/08/03/youtube-up-next-larger/
- Netflix-style tiles (transform and opacity only): https://eng.wealthfront.com/2015/06/30/implementing-netflix-redesign/ ·
  https://css-tricks.com/?p=305681
- Sonner (pause when the tab is hidden, stays while hovered, 400 ms ease): https://emilkowal.ski/ui/building-a-toast-component
- WCAG 2.2.1 Timing Adjustable: https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html ·
  2.2.2 Pause, Stop, Hide: https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html
- Motion rules, springs and slop list: `13-ui-motion-outside.md` (Emil Kowalski, Apple WWDC23, Material, Fluent, Carbon)
