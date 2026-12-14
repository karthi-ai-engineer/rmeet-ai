# Research 3: look, animation and tech for the website (outside)

**7 Dec 2026.** Sources: motion.dev docs, web.dev, W3C WCAG, NN/g, design breakdowns of Anthropic, Granola, Arc,
Linear (trend sources are mostly agency blogs; W3C / web.dev / motion.dev are authoritative).

## Look
- **Warm light canvas is the premium look now** (Anthropic cream + clay accent + serif; Granola off-white + one
  accent; Arc cream + one bold band). The dark "Linear glow" look has become the generic one.
- For Max: warm off-white, **orange `#F7630C` as the only accent** (already the character's colour), near-black
  text, one dark band for the meeting story, one characterful display font (free licence) + a calm body font.
- **AI-slop tells to avoid:** purple/indigo gradients, gradient text, glowing orbs, Inter for everything, three
  icon cards in a row, soft-shadow cards everywhere.

## Animation that explains
- **Sticky product frame:** the Teams window stays pinned while text steps scroll beside it; each step changes the
  frame (Apple / Linear pattern). Native scroll only.
- Short loops (3-8 s) that start when visible: typed question → status line → answer with sources → card.
- Max's cloud reacts to real product states (thinking, answered, needs approval, celebrating), max one cloud moment
  per section; never pop-ups or cursor-chasing (the Clippy lesson).
- Motion `useScroll` + `useTransform` on transform/opacity runs on the browser's scroll timeline (smooth).
  CSS scroll-driven animations are now in every major browser for simple reveals.

## Accessibility and speed (must)
- `<MotionConfig reducedMotion="user">` at the root; still pose for the cloud when reduced motion is on.
- Anything that moves by itself for more than 5 s gets a visible pause button (WCAG 2.2.2).
- **No GIFs on the site** (a 3.7 MB GIF = 0.55 MB MP4 / 0.34 MB WebM): `<video autoplay loop muted playsinline>`,
  WebM/AV1 + MP4 fallback, poster image; hero poster preloaded; videos below the fold `preload="none"`.
  GIFs only for social, email, README.
- Animate only transform and opacity. Target LCP under 2.5 s on mobile.

## Showing the chat product
| Option | Good | Bad |
|---|---|---|
| **Live React UI with scripted conversations** (reuse `teams_sim` components) | Tiny, crisp, responsive, can react to scroll, always matches the product | Must share components with the product |
| Screen recordings (ffmpeg) | Exact | Heavy, blurry text on phones |
| Stylised mock-ups | Simple | Can look fake |
→ Live React frames on the site; recordings for feature videos and social. Only script things Max really does.

## Recommended stack
Astro (static pages) + React islands only for demos and the character · Motion with `LazyMotion` (~6 KB start) ·
native scroll (no Lenis) · plain CSS with design tokens · self-hosted video made with ffmpeg · diagrams drawn in
Excalidraw → SVG → line-draw animation.
