# 14 · Max website on phones: plan (decide first, build later)

Date: 9 Dec 2026. Nothing in the site code was changed. Map: `pictures/website-6-mobile-map.excalidraw` (+ `-preview.png`).

## In short

- **The site already works on phones.** Nothing scrolls sideways, the menu is good, the form is good, and the FAQ is good. Most sections only need small fixes.
- **One real break: the meetings band.** The call window is pinned to the top of the screen and the step text scrolls underneath it.
  - On a small iPhone (375×667) only the step title shows and the rest is cut off.
  - On a phone turned sideways (844×390) the window is taller than the screen, so no step text ever shows.
- **The pause button on the hero scene is 22 px.** That is too small to hit, and it is the only way to stop a scene that plays by itself.
- **The home page is long:** about 22,100 px, or 26 screens at 390 px wide.
  - About 1,600 px can go without losing any message: Max's name badge (the "HELLO, I'M Max" card) appears 3 times, and the meeting steps are taller than they need to be.
  - We keep every section. Long pages are normal for this kind of site.
- **The /capabilities page repeats itself on phones.** The 7 family blocks list the same lines as the 36 cards above them. Hiding those repeated lines on phones saves about 3,500 px.
- **Some earlier findings were not bugs:**
  - The chips running off the right edge (agenda, /capabilities) are rows you swipe sideways on purpose.
  - The "18×18 checkbox" is a radio button inside a 52 px tappable row, which is fine.
  - The chat section is a tap-to-ask demo, not a scroll story, and it reads well on a phone.

Priority: **Must** = broken or fails accessibility · **Should** = clearly better, small work · **Nice** = polish · **OK** = keep as is.

## Home page, section by section (measured at 390×844)

| # | Section (height) | What a phone user sees now | Problem | Change | Priority | Files |
|---|---|---|---|---|---|---|
| 0 | Top bar + menu | Logo, Get Max and Menu. The bar hides when you scroll down and comes back when you scroll up. The menu is a side sheet with 4 links and Get Max. | None. Buttons are 44 px. | Keep. | OK | `kit/TopBar.tsx`, `kit.css` |
| 1 | Hero (1,708 px, 2 screens) | Headline, sub-line, 2 full-width buttons, 6 colour chips. Below them: the name badge on its lanyard, then the "Room 1" meeting scene. | The Get Max button ends at 566 px. A small iPhone with Safari bars shows about 550 px, so the button sits on the edge of the first screen; sideways it is below the screen. The badge appears again in Meet Max and Get Max. The scene keeps looping when it is off screen. The pause button is 22 px. The chips are 34 px. | Make the pause button's tap area 44 px; the icon can stay small. On ≤560 px: `.hero-copy` top padding 56→32 and `.hero-sub` 20→18 px, so the button ends near 500 px. Hide the lanyard badge on ≤560 px, so the meeting scene follows the chips (about −400 px). Pause the scene loop when the hero is off screen or the tab is hidden. Give `.track` chips `min-height: 44px`. | **Must** (pause button) · Should (rest) | `HeroStage.tsx`, `hero.css` |
| 2 | Day agenda (647 px) | A row of 5 time chips you swipe sideways, with snap and a fade edge. The open moment shows below. | This is a planned sideways row, not a bug. The `<time>` labels are 11 px. | `.da-slot time` 11→12 px. | Should | `day-agenda.css` |
| 3 | Meetings band (3,901 px, 4.6 screens) | The call window is pinned at the top (about 500 px tall) and 5 steps scroll underneath it. | On 375×667 only the step title shows and the text is cut off; with Safari bars even the title is hidden. Sideways, the window (532 px) is taller than the screen (390 px), so no step text is ever visible. Step heights use `vh`, which is too tall on iPhones. | On ≤960 px, pin a **caption with the window**: inside `.mframe-sticky`, show the active step's number, title and text. The `.mstep` items stay as invisible scroll triggers, and the existing `sr-only` line still reads to screen readers. Make the window fit **50svh** as well as the width: `scale = min(width/400, 0.5·svh/560)`. Steps become about 45svh each (about −800 px). Phones turned sideways (`landscape and max-height: 560px`) use the desktop side-by-side layout: steps left, window right, scaled to the height. | **Must** | `MeetingStory.tsx`, `meeting.css` |
| 4 | Chat (1,799 px) | Copy and 3 points, then the Ask Max chat. Tap a question and Max answers with sources. Tested: the answer shows after a tap. | The chat log is a scroll box inside the page with `overscroll-behavior: contain`, so once it fills, a swipe that starts on it may stop at its end instead of scrolling the page. Its height uses `vh`. "Start over" is 34 px. | On `(pointer: coarse)`: `overscroll-behavior: auto` and height in `svh`. `.am-reset` min-height 44 px. Check on a real phone. | Should | `ask-max.css`, `chat-section.css` |
| 5 | How it works (2,336 px) | The animated flow, 3 short caption lines, then the setup in 3 cards. | Clear, just long. Play/Pause is 34 px. | `.hiw-play` min-height 44 px. Nothing else changes. | Should | `how-it-works.css` |
| 6 | 7 family tiles (2,530 px) | 7 colour tiles stacked, then "See everything Max can do". | None. Stacking beats a carousel for 7 items. | Keep. | OK | – |
| 7 | You stay in control (2,112 px) | A sample approval card, then 6 house rules. | The "18×18 input" from the audit is a radio inside a 52 px label row, so it is tappable. | Keep. | OK | – |
| 8 | Meet Max (1,715 px) | Text, the big HELLO badge (tap Max to poke him), then 4 traits. | This is the right home for the badge. | Keep. Nice: badge `max-width: 300px`. | Nice | `max-follows.css` |
| 9 | Proof (1,671 px) | 5 number tiles stacked, then the honest note. | None. | Keep. | OK | – |
| 10 | FAQ (1,424 px) | 9 questions, the first one open, rows 72–86 px tall. | None. Opening a question does not jump the page. | Keep. | OK | – |
| 11 | Get Max (1,573 px) | Heading, a third HELLO badge, then the form. The form puts labels above fields and uses `type=email` and `autocomplete` (name, email, organization). Inputs are 17 px and errors show when you leave a field. | Every "Get Max" link lands on the heading, and the form starts about 1 screen lower, behind a decorative badge. | Hide `.gm-badge-wrap` on ≤520 px (about −420 px), so the form comes right after the heading. | Should | `getmax.css` |
| 12 | Footer (655 px) | Logo, 6 links (44 px), colour legend. | None. | Keep. | OK | – |
| – | Back to top (floating) | A round 48 px button at the bottom right after 2 screens. | While you read, it covers the ends of lines (seen in most screenshots). | On ≤900 px, show it only while scrolling up, using the same rule as the top bar. It never sits on text you are reading. | Should | `kit/BackToTop.tsx` |

Result: home goes from about 22,100 px to about 20,500 px (about 24 screens). Every section and message stays.

## /capabilities, section by section

| Section (height) | What a phone user sees now | Problem | Change | Priority | Files |
|---|---|---|---|---|---|
| Hero (237 px) | Title and one line. | None. | Keep. | OK | – |
| Filter + 36 cards (7,042 px, about 8 screens) | A chip row you swipe sideways ("Mer…" is cut at the edge), then the cards stacked. | The sideways row is planned, and the cut chip is the cue. But it has no fade edge like the agenda has. Chips are 35 px. The `.cf-fam` tag is 11 px. | Chips get `min-height: 44px` and the same fade edge as `.da-strip`. `.cf-fam` 11→12 px. Nice: tighter cards on phones (`padding: 18px 16px; gap: 6px`). | Should · Nice | `capability-filter.css`, `CapabilityFilter.tsx` |
| 7 family blocks (about 10,600 px) | Heading, lead, a short text, 3–6 ability lines, the "See all N in the list" link, and an illustration. | The ability lines repeat card titles already shown above, so a phone user reads them twice. | On ≤600 px hide `.cx-abil`. Keep the heading, lead, text, illustration and link (about −3,500 px). | Should | `capabilities.css` |
| CTA + footer | "Want Max on your team?", 2 buttons, footer. | None. | Keep. | OK | – |

Result: about 19,200 px down to about 15,700 px.

## Global phone rules (for this build and every later page)

1. **Tap targets ≥44×44 px** (Apple 44 pt, Google 48 dp). The hard floor is 24 px (WCAG 2.2, 2.5.8). Small icons keep their look and get an invisible hit area (`::before { inset: -11px }`).
2. **Text:**
   - Body text is 16 px or more.
   - Small labels are 12 px or more; no 11 px text anywhere.
   - Form inputs are 16 px or more; ours are 17, which also stops iOS from zooming in.
3. **Screen height: use `svh`, not `vh`, for anything that must fit the screen** (pinned windows, step heights, the chat box). `100vh` is too tall on iPhones while the toolbars are showing. We don't need `dvh`.
4. **One pinned thing at a time, and it leaves at least 40% of the screen for text.** No section may pin something taller than 60svh.
5. **Nothing floating covers text while you read.** The top bar hides when you scroll down. Back-to-top only appears when you scroll up.
6. **Safe areas:** we do not set `viewport-fit=cover`, so iOS keeps the page clear of the notch and the home bar. If we ever add it, `.kit-top`, `.kit-sheet` and `.kit-totop` need `env(safe-area-inset-*)` padding.
7. **Motion:**
   - Animate only `transform` and `opacity`.
   - Loops stop when off screen or when the tab is hidden.
   - Reduced motion shows still frames; this already works everywhere.
   - No scroll-jacking.
   - Hover effects only inside `@media (hover: hover)`.
8. **JavaScript:**
   - `client:load` only for the hero; everything else stays `client:visible` (already so).
   - Measure size on a **fresh** `astro build`; the current `dist/` is old.
   - Should: load Bricolage with the weight axis only, saving about 90 KB on every visit. Check the headings side by side first, because the current file also carries optical sizing.
9. **Sideways rows:** only short chip rows, with the next item half visible, `proximity` snap and a fade edge. No carousels for long lists.
10. **Test sizes:**
    - 360×780, 375×667 (small iPhone), 390×844, 430×932 and 844×390 (phone turned sideways).
    - One real iPhone and one real Android phone before "done".
    - Reduced motion on.

## Not doing (and why)

- **A sticky "Get Max" bar at the bottom.** The top bar's Get Max comes back on any scroll up. The only evidence for a sticky bar is one vendor case study with no sample size.
- **Carousels for the family tiles or the proof tiles.** People should reach the end in 3–4 swipes (NN/g); 7 items stack better.
- **A separate phone version, or hiding whole sections.** Every section carries a message. We trim repeats, not content.
- **New "Show more" or collapse features.** They add scope, and the fixes above shorten the pages enough.
- **Turning the meetings band into 5 static pictures.** Drawing the call window 5 times is heavy; one pinned window with its caption keeps the story and stays light.

## Must list (build first)

1. Meetings band: pin the caption with the window, fit the window to 50svh, use svh step heights, and the side-by-side layout when the phone is turned sideways.
2. Hero pause button (`.room-play`): 44 px tap area.

## Sources

- Apple HIG, Accessibility (44×44 pt default, 28 pt minimum): https://developer.apple.com/design/human-interface-guidelines/accessibility
- Apple HIG, Typography (17 pt default, 11 pt minimum): https://developer.apple.com/design/human-interface-guidelines/typography
- Google, touch targets 48×48 dp: https://support.google.com/accessibility/android/answer/7101858
- WCAG 2.2, 2.5.8 Target Size (Minimum) 24×24: https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- iOS zooms into inputs under 16 px: https://css-tricks.com/16px-or-larger-text-prevents-ios-form-zoom/
- svh / lvh / dvh: https://web.dev/blog/viewport-units
- Safe areas: https://webkit.org/blog/7929/designing-websites-for-iphone-x/
- `position: sticky` and overflow: https://developer.mozilla.org/en-US/docs/Web/CSS/position
- Scroll snap ("proximity" when unsure): https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_scroll_snap/Basic_concepts
- `@media (hover)`: https://developer.mozilla.org/en-US/docs/Web/CSS/@media/hover
- Core Web Vitals (LCP 2.5 s, INP 200 ms, CLS 0.1): https://web.dev/articles/vitals
- Astro client directives: https://docs.astro.build/en/reference/directives-reference/
- Animate transform and opacity only: https://web.dev/articles/animations-guide
- Reduced motion: https://web.dev/articles/prefers-reduced-motion
- Forms on mobile: https://web.dev/articles/sign-in-form-best-practices · https://www.nngroup.com/articles/web-form-design/ · https://baymard.com/blog/inline-form-validation
- Accordions on mobile: https://www.nngroup.com/articles/mobile-accordions/
- Sticky headers (hide on scroll down, show on scroll up): https://www.nngroup.com/articles/sticky-headers/
- Mobile carousels (3–4 swipes, half-visible next item): https://www.nngroup.com/articles/mobile-carousels/
- Scrollytelling on phones (px or svh, not vh; keep it short): https://pudding.cool/process/responsive-scrollytelling/
- Scroll-jacking is worse on mobile: https://www.nngroup.com/articles/scrolljacking-101/
- Line length 50–75 characters: https://baymard.com/blog/line-length-readability
- Seen on real sites (HTML read with an iPhone browser ID):
  - Vercel's hero uses `svh` and a 44 px menu button.
  - Stripe swaps its animated hero for a still image on phones.
  - Linear steps its headings down at each width.
  - We did not confirm how they shorten sections.

Evidence (scratchpad, not in git):

- `mob1/`: screenshots of every phone screen, plus `report.json`.
- `mob2/probe/probe.json`: sizes, the CTA position, the meeting caption check and the chat tap test.
