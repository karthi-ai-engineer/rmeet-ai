# Research 17: a new layout for the "Watch Max" page

Status (10 Dec 2026): **plan only, waiting for Karthi's OK.** No site code was changed.

The wireframes were greyscale plus the track colours, with real titles and real posters for M1 and C1. (The option pictures were look pickers and are not kept in the repo; the live site shows the result.)

## The short answer

**Pick option A: one big player, topic tabs, and the topic's clips listed under the player.**

- The page shrinks from about 6,800 px to **about 1,550 px**, and everything you need fits on one screen.
- The highlights **start playing on their own**, so watching needs 0 clicks.
- **Any clip takes 2 clicks**: pick the topic, then pick the clip. A "Watch it" link from the home page takes 0.
- When a clip ends, the next one plays. When a topic ends, a card offers the next topic.
- There are no pop-ups, no sideways rows and no scroll boxes inside the page.

## 1. The problem in numbers

| | Today's layout |
|---|---|
| Layout | A big M1 hero, then 7 track sections stacked down the page, each with a heading and big cards |
| Height at 1440 wide | **≈ 6,800 px with only 13 stand-in clips**. With 27 clips it gets taller. |
| To watch one clip | Scroll to find it, click (a pop-up opens), watch, close |

The clips at launch:

- **27 clips, about 7 minutes in all.** M5, M6, M7 and E3 wait for Step 14.
- **Clips per track:** In the meeting 3 · Answers 6 · Memory 4 · Keeps work moving 5 · Email & calendar 3 · Control 3 · Team leads & IT 2.
- **B1 "Meet Max"** sits outside the tracks.
- **No track has more than 6 clips.** That number shapes every option below.

## 2. What the best sites do (short)

| Site or pattern | What they do | Easy for normal people | Hard for normal people |
|---|---|---|---|
| **Apple "Get the highlights"** (iPhone, MacBook Air) | 5–6 captioned clips in one gallery. They play muted inline and move on by themselves. A pill-shaped control shows progress and has a pause button. | Few clips, the words are on the clip, pausing takes one click | The dots have no names, so you can't jump to a topic |
| **Linear** changelog | One video per entry, click to play, own player | Calm; you decide what plays | You can't browse many videos |
| **Notion** product tours | A list of 10 cards (title, one line, "Start tour"). Home page animations have a "Pause animation" button. | Titles describe tasks | You leave the page to watch; no lengths shown |
| **Framer Academy** | One featured lesson, topic filters, search, a length on every lesson | Topics and lengths help people find things | Their home-page video has no pause |
| **Raycast** | A grid of 18 YouTube thumbnails | Clear titles | Every click leaves the site |
| **Loom, Arc, Stripe** | No clip galleries: links, static blocks, single "Watch video" links | – | – |
| **YouTube "Up next"** | When a video ends, the next one starts; you can cancel | People keep watching without doing anything | Feels pushy if the next clip doesn't fit |
| **Netflix rows** | Each row scrolls sideways, with arrows that show only on hover | Many items in little height | Users react badly to sideways scrolling; nobody looked at the arrows on Apple's filmstrip (NN/g eye tracking) |

Rules we take from the research (sources at the end):

1. **Autoplay must be muted and must have a visible pause button.** Muted autoplay is always allowed in Chrome and Safari; sound needs a click. Motion longer than 5 s needs pause, stop or hide (WCAG 2.2.2).
2. **Show the length of every clip** and where the viewer is ("clip 2 of 7"). Never end on a dead end; offer a next step (NN/g).
3. **Move on only when a clip ends, never on a timer.** Stop the chain for good once the viewer presses Pause or Stop (NN/g, Baymard).
4. **Keep important content out of sideways scrolling,** and never hide controls behind hover. Phones have no hover (NN/g, MDN).
5. **Tabs:** the arrow keys move between tabs. When choosing a tab starts something heavy (here, a video), the choice is made with Enter or Space (WAI-ARIA tabs pattern).
6. **Reduced motion and Save-Data:** nothing plays by itself; show a poster with a Play button.

## 3. Three options

All heights are measured from the wireframes at 1440 wide (CTA and footer included). "Clicks" means clicks to watch
one chosen clip, for example "Find a time and book it".

### Option A: one stage plus topic tabs (recommended)

| Part | What it is |
|---|---|
| Tabs | ★ Highlights (opens first) plus the 7 topics, with the same names and colours as `/capabilities`. Each tab shows how many clips it has. |
| Player | One big player, 920 px wide. Beside it: the clip title, the topic, "clip 2 of 7", Sound on, Pause, Full screen, and "Up next". |
| Clip list | The clips of the chosen topic, 4 per row with titles and lengths. A topic has at most 6 clips at launch, so the list is never more than 2 rows. Clicking one plays it in the big player. |
| Height | **≈ 1,550 px.** Tabs, player and clip list together are about 800 px tall, so they fit in one 900 px screen. |
| Clicks | **0** for the highlights. **2** for any clip (topic, then clip). **0** from a "Watch it" link. |
| End of a clip | The next clip of the topic plays. |
| End of a topic | The player shows "Next topic: Answers with sources" with a 5-second ring and three buttons: Play now, Stop, Watch again. After the last topic it shows "Want Max on your team?" with Get Max. |
| Good | The viewer starts from a topic ("can it do email?"). The page is short, with no scroll inside a scroll and no pop-up. It reuses today's player code. |
| Weak | The viewer can't see all 27 titles at once and has to guess the topic. With 7 plain topic names plus counts, that is a small step. |

### Option B: player plus playlist (YouTube or course style)

| Part | What it is |
|---|---|
| Player | 880 px wide, with the title and controls under it |
| Playlist | A box beside the player with all 27 titles grouped by track. The group headers stay in view while the list scrolls. Track shortcuts at the top jump within the list. There is an Autoplay switch. |
| Height | **≈ 1,390 px** (the shortest) |
| Clicks | **0** to start. **1** for any clip, but you often have to scroll the list first. |
| End of a clip | The next row plays, across tracks, through the whole library (about 7 min) |
| Good | Every title is in one list, a pattern everyone knows from YouTube |
| Weak | Only about 8 rows show at a time, so finding a clip means scrolling inside a box on top of the page scroll (awkward with a mouse wheel). Titles are small. On a phone the list becomes about 35 rows under the player. |

### Option C: see-all wall plus theatre

| Part | What it is |
|---|---|
| Wall | One row per track, with all 27 posters and titles on the page. No sideways scrolling, because the biggest track has 6. Hovering or keyboard focus plays a muted preview. |
| Player | A click opens a large player over the page (a "theatre"). The rest of that track plays inside it. Esc closes it. |
| Height | **≈ 2,050 px** |
| Clicks | **1** to watch, plus closing the theatre afterwards |
| End of a clip | The next clip of that track plays inside the theatre |
| Good | Everything is visible at a glance |
| Weak | It is the tallest option. Nothing plays when the page opens. The theatre is a pop-up. Hover previews don't exist on phones, and loading 27 previews uses a lot of data. With 27 small posters moving, the page feels busy. |

### Side by side

| | Today | **A** | B | C |
|---|---|---|---|---|
| Height at 1440 | ≈ 6,800+ | **≈ 1,550** | ≈ 1,390 | ≈ 2,050 |
| Plays on arrival | M1 only | **Highlights** | Whole library | Nothing |
| Clicks to a chosen clip | scroll + 1 + close | **2** | 1 + scrolling the list | 1 + close |
| Pop-up | yes | **no** | no | yes |
| Scroll inside a scroll | no | **no** | yes | no |
| Works the same on phones | partly | **yes** | the list gets long | no hover previews |

## 4. Recommendation: option A

Why:
1. **It starts from the viewer's question.** A Teams user thinks "does it do email?", not "show me clip E2". Seven plain topic names answer that at a glance. These are the same names and colours as `/capabilities` and the home-page tiles.
2. **The shortest page that still has no tricks.** B is about 160 px shorter, but only because its list scrolls inside a box.
3. **Zero clicks to start, two for anything.** The highlights already decided in `09-video-plan.md` ("best of" plus the full library by track) become the first tab.
4. **It is easy to build from today's code.** The hero player's autoplay, sound and reduced-motion logic stays. The clip pop-up goes away.
5. **Deep links map one to one.** `/watch#answers` opens the Answers tab. `/watch#C1` opens Answers and plays C1.

### How option A behaves

| Situation | What happens |
|---|---|
| Page opens | The Highlights tab, in this order: B1 "Meet Max", then the live best-of clips (M1, C1, W3, E2, C2, plus C15 as the spare). Playback is muted while at least half the player is on screen. It pauses when scrolled away or when the browser tab is hidden. |
| Sound | Only meeting clips have voice. Their "Sound on" button restarts the clip from the start the first time (as today). Once sound is on, it stays on for the visit. |
| Pick a topic | The player loads that topic's first clip and plays it. The clip list keeps 2 rows of space, so the page doesn't jump. |
| Pick a clip | It plays in the big player, and the page scrolls the player into view if it is off screen. |
| Address bar | The address follows the chosen clip (`/watch#E2`) without adding back-button steps, so a link can be copied and shared. |
| End of a clip | The next clip in the topic plays. |
| End of a topic | Desktop: the "Next topic" card with a 5-second ring; Stop cancels it. Phone: the same card, but without the countdown (tap to go on), to save data. |
| Pause or Stop pressed | Nothing moves on by itself after that, until the viewer presses Play. |
| Reduced motion or Save-Data | Nothing starts by itself: a poster and a big Play button. After a clip ends, a "Next: <title> ▶" button appears instead of autoplay. Tabs switch with no slide or fade. |
| Keyboard | Tabs use ← → (plus Home and End) to move, and Enter or Space to choose. Tab moves on to the player buttons, then the clip list. Clips are real buttons, and the playing one is marked. Space pauses when the player has focus. Focus rings are always visible. Screen readers hear "Now playing: <title>, 17 seconds" when the clip changes. |
| Without JavaScript | All topic lists show as plain lists, and each clip links to its MP4 file. |

### Phones (390 px)

The phone page is ≈ 2,000 px tall.

- **Tabs:** one row that slides sideways. The next tab peeks in at the edge, and the chosen tab always slides into view. This is the only sideways scroll on the page.
- **Player:** full width, playing inline and muted (no surprise full screen on iPhone). Full screen, or turning the phone sideways, makes it big.
- **Buttons:** 44 px tall.
- **Clip list:** rows under the player. Tapping a row slides the page back up to the player.
- **Touch:** no hover anywhere.

### Deep links (must keep working)

| Link | What happens in option A |
|---|---|
| `/watch#M1`, `#C1`, `#C2` (the home-page "Watch it" links) | The clip's own topic tab opens, the clip loads in the player and plays muted, and the player scrolls into view. |
| `/watch#meetings`, `#answers`, `#memory`, `#follow`, `#mail`, `#control`, `#leads` (the 7 home-page tiles) | That tab opens with its first clip. |
| `/watch#highlights` (new, optional) | The Highlights tab opens. |
| A clip that isn't live yet, or an unknown id | Its topic opens, otherwise Highlights. (`WatchLink.astro` already hides links to clips that aren't rendered.) |

## 5. Build list (after Karthi's OK)

| File | Change |
|---|---|
| `site/src/pages/watch.astro` | New layout: a compact heading, one stage island, then the CTA. The 7 group sections go. |
| `site/src/components/watch/WatchHero.tsx` → `WatchStage.tsx` | Tabs, player, side panel and clip list in one React island. It keeps today's autoplay, in-view, sound, reduced-motion and Save-Data logic, and adds reading the address hash, the clip chain and the end-of-topic card. |
| `site/src/components/watch/ClipGrid.tsx` | Removed (the clip list lives in the stage). The Radix pop-up goes away. |
| `site/src/components/watch/data.ts` | Adds the Highlights order (B1, M5, M6, E3, M1, C1, W3, E2, C2, with C15 as the spare), filtered to live clips, plus one function that turns a hash into a tab and clip. |
| `site/src/styles/watch.css` | Styles for the stage. Today's group, grid and pop-up styles are dropped. |
| `site/src/components/watch/Icons.tsx` | Maybe a "next" icon (Replay already exists). |

**What stays unchanged:**
- `scripts/sync-videos.mjs` and the format of `src/data/videos.json` (they already have `bestOf`, `sound` and `seconds`)
- `WatchLink.astro` and every "Watch it" link
- the top-bar "Watch Max" link, the footer, posters, and the MP4 and WebM files

**Checks after the build:**
1. 1440, 1024 and 390 wide
2. every deep link above
3. reduced motion
4. keyboard only
5. sound on and off across clips
6. today's 2 live clips (the page must look fine with only M1 and C1, as it does now)

## 6. Questions for Karthi

1. Is **option A** OK, or do you prefer B (every title in one list beside the player)?
2. When a topic ends, should the next topic **start by itself after 5 s** (my pick, desktop only), or should it simply stop?
3. After Step 14 the Highlights tab grows to 9 clips (3 rows in the list). Is that OK, or should Highlights stay at 8?
4. Should we add a **one-line "what you see" text** per clip under the title? It helps screen-reader users and search, but it means writing 31 lines from the scripts.

## Sources

- Apple, "Get the highlights": https://www.apple.com/iphone-18-pro/ , https://www.apple.com/macbook-air/ (checked live, 10 Dec 2026)
- Linear: https://linear.app/ , https://linear.app/changelog
- Notion: https://www.notion.com/ , https://www.notion.com/product/demos
- Framer: https://www.framer.com/ , https://www.framer.com/academy/
- Raycast: https://www.raycast.com/ · Loom: https://www.loom.com/ · Arc: https://arc.net/ · Stripe: https://stripe.com/payments
- YouTube autoplay: https://support.google.com/youtube/answer/6327615 · chapters: https://support.google.com/youtube/answer/9884579
- NN/g, video usability: https://www.nngroup.com/articles/video-usability/
- NN/g, carousels: https://www.nngroup.com/articles/designing-effective-carousels/
- NN/g, auto-forwarding: https://www.nngroup.com/articles/auto-forwarding/
- NN/g, horizontal scrolling: https://www.nngroup.com/articles/horizontal-scrolling/
- Baymard, homepage carousels: https://baymard.com/blog/homepage-carousel
- WCAG 2.2.2 Pause, Stop, Hide: https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html
- WAI-ARIA tabs pattern: https://www.w3.org/WAI/ARIA/apg/patterns/tabs/
- Chrome autoplay policy: https://developer.chrome.com/blog/autoplay
- WebKit video policies for iOS: https://webkit.org/blog/6784/new-video-policies-for-ios/
- MDN, `prefers-reduced-motion`: https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion
- MDN, `hover`: https://developer.mozilla.org/en-US/docs/Web/CSS/@media/hover
