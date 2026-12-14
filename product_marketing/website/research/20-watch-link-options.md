# 20 · "Watch Max" link in the top bar: options

**Decided: F (Karthi, 11 Dec 2026). Built into the live top bar.**

New order: In meetings · In chat · **Watch Max** · What Max can do · Trust · [Get Max].

## What was built

| Part | File |
|---|---|
| The pill (desktop) and the menu row (phone) | `site/src/components/kit/WatchNavLink.tsx` (`WatchPill`, `WatchRow`) |
| Their styles (`kit-watch-*`) | `site/src/styles/watch-nav.css`, imported by TopBar |
| Placement: 3rd, after "In chat" | `site/src/components/kit/TopBar.tsx` (`withWatch()`; the phone row's line comes in through the new `watchMeta` prop) |
| Phone row line ("19 clips · about 7 min"), built from `videos.json` | `site/src/layouts/Layout.astro`, so the JSON stays out of the island |
| Narrow desktops (901–1100 px): tighter padding, labels never wrap | `site/src/styles/kit.css` |
| Preview files | `site/public/videos/nav/`: `watch-nav.webm` (VP9, 17.1 KB), `watch-nav.mp4` (H.264, 18.0 KB), `watch-nav-poster.jpg` (4.4 KB) |

**The preview:** 224 × 126 px (2× the phone row, about 4× the desktop pill), 30 fps, no audio. It is M1 from 6.0 s to 8.6 s,
cropped to the 640 × 360 region at x 294, y 209 (Max's call tile, 3× zoom). The still is the 8.55 s frame, the same as the
video's last frame. The real clip files were not touched. Made at idle priority:

```
ffmpeg -ss 6.0 -t 2.6 -i M1/M1-16x9.mp4 -an -vf "crop=640:360:294:209,scale=224:126:flags=lanczos,fps=30" -c:v libvpx-vp9 -b:v 0 -crf 40 -row-mt 1 -pix_fmt yuv420p nav/watch-nav.webm
ffmpeg -ss 6.0 -t 2.6 -i M1/M1-16x9.mp4 -an -vf "crop=640:360:294:209,scale=224:126:flags=lanczos,fps=30" -c:v libx264 -preset slow -crf 27 -profile:v main -pix_fmt yuv420p -movflags +faststart nav/watch-nav.mp4
ffmpeg -ss 8.55 -i M1/M1-16x9.mp4 -frames:v 1 -vf "crop=640:360:294:209,scale=224:126:flags=lanczos" -q:v 4 nav/watch-nav-poster.jpg
```

**How it behaves:**
- The still image is in the server HTML.
- The video loads only after the bar hydrates (`client:idle`). It never loads under reduced motion or Save-Data. On phones, the desktop pill never loads it; the menu row loads its own when the menu opens.
- The pill plays 2.6 s **once per visit** (`sessionStorage` key `max-watch-greeted`), and only while the tab is visible. Later pages in the visit show the still.
- Hover (mouse) or keyboard focus replays it in a loop. On leave, the current pass finishes and stops on the still.
- The phone row plays once each time the menu opens.
- On /watch the pill keeps `aria-current="page"`, shown as a 2 px ink ring on the pill.

**Checked in the browser (live home page and /watch, msedge):**

| Check | Result |
|---|---|
| Order | In meetings · In chat · Watch Max · What Max can do · Trust |
| One-time play | Plays at 1 s, then rests at 2.6 s (paused) |
| Hover | Replays |
| Next page in the same visit | Rests on the still |
| /watch | `aria-current="page"` |
| Reduced motion | No video at all, even on hover |
| Phone | The desktop pill loads no video; the menu row plays once, then rests |
| Height | Pill 44 px, phone row 82 px |
| Fit | No overflow or wrapped label at 1440, 1101, 1024, 960 and 901 px |
| Types | `npx tsc --noEmit` passes |

(The option pictures were look pickers and are not kept in the repo; the live site shows the result.)

---

The rest of this note is the option round that led to the decision.

## Recommendation: F · Live thumbnail (yellow pill + a tiny moving crop of a real clip)

| Why | |
|---|---|
| Gets noticed | Solid yellow is the only bright fill in the bar, so the eye finds it first (Karthi's ask). |
| Says "video of the real product" | The moving crop is Max himself in a Teams call, from clip M1. Visitors don't have to guess what's behind the link. |
| Calm | It plays 2.6 s once and then holds a still frame. It only moves again when someone points at it. No loop, no blinking. |
| Honest | It needs no "New" tag (that would be untrue in a month). The site's own yellow (`--t-mail`) keeps the palette. |
| Doesn't fight Get Max | Get Max stays the darkest, solid black block at the far right. Yellow is light in value, so the CTA still reads as the main button. |

**If the extra preview file is unwanted, use D** (the same yellow pill with an ink ▶). It still gets most of the effect.

## Round 2 (bold): the 3 options

| | Look | At rest | Hover / focus |
|---|---|---|---|
| **D · Yellow pill** | Solid `#ffc531` pill, ink text, ink ▶ circle with a yellow glyph | Bright, steady | Darker yellow `#ffb81c`, lifts 1 px, soft shadow |
| **E · Red play** | No pill; a red `#e5172f` ▶ circle (white glyph) beside a bold ink label | Red dot, plain text | Grey pill appears, ▶ grows 10 % |
| **F · Live thumbnail** ★ | The D pill, with a 56 × 32 moving crop of M1 (Max's call tile, zoomed 3×) in place of the ▶ | Still frame (Max answering) | Crop loops, thumbnail grows 4 %, pill lifts |

Notes on E: red marks video everywhere because of YouTube, which is why it works, and also its risk. It can read as "opens YouTube", and the red sits right beside Max's orange logo (only 1.5 : 1 between them). That is why it is not my pick.

Yellow: `#ffc531` is the site's own yellow (the Mail track). Karthi's brighter `#ffd60a` also passes (ink 12.8 : 1) if he wants it lemon rather than gold.

## What other sites do (research, Dec 2026)

| Site | Finding | Why it matters |
|---|---|---|
| [linear.app](https://linear.app/) | The "New · Workbench →" pill sits in the hero, not in the top bar. The nav stays plain. | Leading sites rarely highlight a nav item. If we do it, it must be one item only, and it must earn it. |
| [framer.com](https://www.framer.com/) | Has a "New: Workspace Skills" pill, plus "(New)" tags on about 10 menu items. It shows the video length ("0:36") as plain text. | Tags on many items stop meaning anything. A length or count tells people the cost is small: we show "18 clips · about 6 min" in the phone row. |
| [notion.com](https://www.notion.com/) | "New" shows only inside the Resources dropdown, never in the top bar. | Supports keeping out any "New" tag. |
| [raycast.com](https://www.raycast.com/) | No nav item is highlighted. Its promo ("Introducing Raycast MCP") is a banner under the header. | Same pattern: loud things go outside the menu. We are deliberately breaking that, so we use one item only. |
| [Shopify Polaris PR #8110](https://github.com/Shopify/polaris-react/pull/8110) | Design-system rule: "Not use the New badge in navigation items." | It reads as a status or notification, and it goes stale. This is why none of the options uses "New". |
| [WCAG 2.2.2 Pause, Stop, Hide](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html) | Movement that starts on its own and lasts **more than 5 s** needs a way to pause it. | Sets F's rule: it plays 2.6 s once and then stops. Under 5 s, so no pause button is needed. |

I could not verify two cases from the brief. I found no current Apple "Watch the film" link to check the styling, and loom.com has no "Watch demo" in its nav. The YouTube brand page gave no usage rules for the red ▶. The point that a red ▶ means YouTube is my own judgement.

## Motion specs (round 2)

The site's ease is `--ease-out` = `cubic-bezier(0.16, 1, 0.3, 1)`. One-time effects run **once per visit**: the real bar sets the `sessionStorage` key `max-watch-greeted`. The options page replays them on every load.

| Option | Moment | Spec |
|---|---|---|
| D | Page opens | A light sheen crosses the pill once: 1.1 s, `cubic-bezier(.45,0,.2,1)`, 0.8 s delay. Then the ▶ nudges (scale 1 → 1.12 → 1) once: 0.6 s, `--ease-out`, 1.2 s delay. |
| D, F | Hover | Background moves to `#ffb81c`, the pill rises 1 px and gets a soft shadow: 0.2 s `--ease-out`. The ▶ grows to 1.08 (0.25 s). Press: scale 0.97. |
| E | Page opens | One red ring leaves the ▶ (scale 1 → 2, opacity 0.7 → 0): 1.6 s `--ease-out`, 0.9 s delay, together with the nudge. |
| E | Hover | A mist pill fades in and the ▶ grows to 1.1: 0.2–0.25 s `--ease-out`. |
| F | Page opens | The crop plays 6.0 s → 8.6 s of M1 at normal speed (Max thinks, then answers). It then pauses on the 8.55 s frame. |
| F | Hover / keyboard focus | The crop loops while the pointer or focus stays. On leave, it finishes the current pass and rests. The thumbnail grows to 1.04 (0.25 s). |
| F phone | Menu opens | The bigger crop (104 × 58) in the Watch row plays its 2.6 s once, then rests. |
| All | **Reduced motion** | No sheen, ring or nudge, and no video playback: F shows the still frame, also on hover. Hover changes still happen, but instantly (the site-wide rule shortens every transition to 0.01 ms). |

## Accessibility

- **Name:** the link reads "Watch Max". Thumbnails and ▶ circles are `aria-hidden`. The video is muted, has no controls and holds nothing focusable, so there is one tab stop per option.
- **Contrast:** ink on `#ffc531` is 11.5 : 1 (hover `#ffb81c`: 10.5 : 1). The phone meta line uses `--ink-2` on yellow (6.9 : 1). On E, the white glyph on red and the red on white are both 4.7 : 1. Colour is never the only cue: the label always says "Watch".
- **Keyboard:** the site's own focus ring (3 px `#2f5bea`, 3 px offset, follows the pill's round shape). F starts its loop on keyboard focus too, not only on mouse hover. Touch never triggers hover play.
- **Moving content:** F stays under the 5 s of WCAG 2.2.2. Hover playback is started by the user, so it is allowed.
- **Targets:** the desktop pill is 44 px high. The phone rows are at least 64 px high.
- **Fit:** every option fits the bar at 1024, 960 and 901 px (0 px overflow measured). Under 900 px the links move into the menu sheet.

## Production notes (all done 11 Dec 2026, see "What was built")

1. A tiny preview file instead of the 5 MB clip (17–18 KB).
2. Still only under Save-Data. The one-time play waits for a visible tab.
3. `aria-current="page"` shown as a 2 px ink ring.
4. "Watch Max" moved to 3rd place in `TopBar.tsx`.

## Round 1 (calm): Karthi says "not eye-catching enough"

Kept on the options page for comparison.

| | Look |
|---|---|
| A · Play pill | Soft orange-tinted pill with the site's orange ▶ circle; one glow ring when the page opens |
| B · Pill + live preview | A, plus a hover/focus card with a silent 3 s loop of M1 and "18 short clips · about 6 min"; Esc closes it (WCAG 1.4.13); tested with the keyboard and reduced motion |
| C · Thumbnail chip | A still M1 frame in a grey pill |

**Changed (Karthi, 11 Dec 2026):** the tiny video crop looked odd (and its files were deleted by `sync-videos`, which removes any `public/videos/` folder that is not a clip, so it showed an empty picture). The pill now has a round ink play icon instead; no media files. "Trust" removed from the top bar (still in the footer).
