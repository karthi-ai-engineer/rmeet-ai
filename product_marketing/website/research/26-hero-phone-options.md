# 26 · Hero on phones: 3 options (14 Dec 2026)

**Problem:** on phones (≤ 560 px) the first screen of the home page showed only text and buttons. Max's badge was left
out and the meeting scene came on the 2nd screen, after 6 big chips.

**Status (14 Dec 2026): A is live on the real home page, phones only.** The sandbox (options/hero-phone) was removed
after the choice. Real files: `src/components/HeroPhoneBadge.tsx` (the phone badge), `src/pages/index.astro` (badge
island + a phone-only copy of the text with "AI teammate" highlighted), `src/styles/hero.css` (phone block). Desktop and
tablet are pixel-identical (1440 and 900 px full-page diffs: no change outside the animated drawings, which also differ
between two runs of the same page).

Sandbox (removed): http://localhost:4321/options/hero-phone.
Wide screen: all three side by side in 390 × 844 phones (scroll inside a phone). Phone: one option at real size, switcher at
the bottom. `?o=a|b|c` picks one, `&bare` hides the switcher.
Files: `src/pages/options/hero-phone.astro`, `src/components/options/HeroPhone.tsx` + `HeroPhoneOption.astro`,
`src/styles/options-hero-phone.css`. The meeting scene is the real one (`Room` and `SCENE` are now exported from
`HeroStage.tsx`, an export-only change).

| Option | Order | First screen (390 × 844) | Get Max ends at |
|---|---|---|---|
| **A. Badge on top** (chosen) | badge in the top-right corner beside "Ask once.", headline, text, buttons, meeting scene, watch link, chips | badge with Max, headline, text, both buttons, top of the meeting | 670 px |
| B. Animation first | headline, meeting scene, buttons, text, watch link, chips (no badge) | headline, the whole meeting, both buttons | 764 px |
| C. Badge and animation | headline, meeting scene with the badge over its top-right corner, buttons, text, watch link, chips | headline, meeting with badge, both buttons | 766 px |

All three: the 6 chips are one swipe row (12 px pills, 44 px tap height, snap, fade on the right). No sideways page
scroll. Under reduced motion everything is still.

**Pick: A** (Karthi chose it, 14 Dec 2026). Max is the first thing you see, the main text still comes before the
buttons, and the meeting starts right under them. B and C push the text under the buttons to fit Get Max.

## A in detail (final, as on the home page)
- The headline stays in its usual place; the badge hangs in front of it in the top-right corner (it covers "the"). The
  first lines of the text below wrap short of the card. Tap / Enter / Space ("Lift Max's badge to read the headline"):
  the lanyard pulls the card up and it drops back with a soft bounce (about 1 s). Reduced motion: a fade to 15 % and back.
- "AI teammate" in the text: bold ink on a soft yellow marker stroke.
- Order on phones: headline, text, buttons, meeting scene, watch link, chips as one swipe row (32 px pills, 44 px tap area).

Earlier steps (superseded where they differ):
- Badge: 118 × 182 card ("Hello, I'm", Max's face, "Max", "AI teammate", "Microsoft Teams", colour strip; every line
  on one line, 12 px or more on screen) on a long, wide lanyard printed
  "MAX · TEAMMATE", hanging from the top bar. All sizes are in one place: `LOOK_A` in `HeroPhone.tsx` (the headline's top
  space in the CSS follows it: lanyard + card − one headline line).
- Max is alive: drops in and says hello (happy face + wave), then every 5–8 s a glance (left, right, up) or a wink;
  blinks and breathing are built in. Tap the badge: a small extra swing and a happy Max. The swing is kept small so
  the badge never touches the headline.
- Pauses when off screen or the tab is hidden. Reduced motion: no drop, no swing, no glances, Max still.
- Narrow phones (360 px): the badge shows at 86 % with 14 px lines (12 px on screen), and the headline starts 12 px lower,
  so the card never covers "once." (80 % would push the text under 12 px).

## Rule for the real build (Karthi, 14 Dec 2026)
- Every change here is for phones only (≤ 560 px, the existing phone query). Desktop and tablet stay pixel-identical,
  including the desktop badge text "Microsoft Teams · every channel". The real phone hero would also get the
  "AI teammate" highlight.

## Found, not fixed
- At 360 px the real site's top bar is 4 px too wide (the Menu button is cut off at the right edge). It happens on every
  page, so it's a TopBar fix of its own.
