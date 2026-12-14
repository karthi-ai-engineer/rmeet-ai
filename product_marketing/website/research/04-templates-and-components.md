# Research 4: free templates, component libraries and design guides

**7 Dec 2026.** Three researchers: Karthi's 5 links, free animated component libraries, free full templates.
Licences checked on GitHub (LICENSE files) and pricing pages.

## Karthi's 5 links
| Link | What it is | Price | Licence | Verdict |
|---|---|---|---|---|
| portfolio-magicui.vercel.app | A developer's personal portfolio (Next.js, Magic UI) | Free | MIT | Skip (ideas only: blur-fade reveals) |
| usehallmark.com | Design skill for coding agents + "sloplint" browser checker, 50 themes | Free | MIT (photos need credits) | Use parts: sloplint as a 2nd check; not its themes |
| impeccable.style | Design-quality skill for AI agents: `init` (DESIGN.md), `audit`, `polish`, `animate` + a 62-rule slop detector | Free | Apache 2.0 | **Use** as our design guide + quality gate (already available as an agent skill) |
| Aceternity studio template | Paid Next.js template | $169-199 (All-Access) | Own licence, no resale | Skip: paid, dark "AI startup" look; never copy its design |
| reactbits.dev | Animated React components | Free (Pro paid) | MIT + Commons Clause (use on our site OK, no reselling) | Use parts: text effects only; not the WebGL backgrounds |

## Free animated component libraries (best)
| Library | Licence | Best parts for Max |
|---|---|---|
| **Magic UI** | MIT | Animated Beam (Teams → Max → answer), Bento Grid, Marquee, Number Ticker, Safari/iPhone frames, Animated List, Typing Animation, Hero Video Dialog |
| **motion-primitives** | MIT | Text Effect / Text Morph (hero), In View reveals, Morphing Dialog (feature cards), Infinite Slider; quiet Apple/Linear feel |
| **Aceternity (free components only)** | Own licence: use on our site OK, never redistribute | Sticky Scroll Reveal, Container Scroll (restyle; swap `next/*`) |
| Animate UI | MIT + Commons Clause | Accessible animated FAQ accordion, tabs, counting numbers |
| Tailark (OSS blocks) | MIT | Most premium free marketing blocks (hero, features, footer) |
| Cult UI, Animata, Kokonut UI | MIT | Mac screen frame, AI-chat parts (approval, citations) as reference |

Traps: "free" items that are Pro (Aceternity blocks, Magic UI templates, Skiper UI, Motion+ Ticker/Typewriter);
Commons Clause / Aceternity forbid redistributing the source (fine for our own site, not for an open-source repo);
React Bits backgrounds pull in three.js / WebGL; default purple gradients (Magic UI beams `#9c40ff`) must become a
single `#F7630C` fade. Keep MIT notices in a credits file.

## Free full templates
No free template fits Max (warm light, orange, sticky product frame, video cards). All look generic.
| Template | Stack | Licence | Note |
|---|---|---|---|
| ScrewFast | Astro, Tailwind | MIT | Best free Astro skeleton (already orange accent, maintained); structure reference only |
| AstroWind | Astro, Tailwind | MIT | Many widgets, generic blue |
| Launch UI | Next.js, shadcn | MIT | Next.js fallback |
| Cruip, Astroship | Next.js / Astro | GPL | OK for our site, messier licence |
Excluded: Once UI (non-commercial), Tailwind Plus (paid), HTML5 UP (credit link, dated), Framer / Webflow (no clean code).

Inspiration only (never copy): saaslandingpage.com, recent.design (ex-Godly), Awwwards, Land-book (free limited);
Mobbin and Refero need an account.

## Recommendation
Own design, built from MIT blocks (Magic UI + motion-primitives + Tailark) with our own design tokens, in Astro +
React islands + Motion. Impeccable as the design rulebook (DESIGN.md) and the quality gate (audit + slop detector)
before Karthi sees a page. Looks are chosen by Karthi from an options page with pictures.
