# 21 · Showing "everything Max can do" at a glance

Outside research (11 Dec 2026). Question: how do we show 7 groups and about 35 capabilities so a busy team lead
or IT person gets it in one look, with very small explaining animations instead of big cards or videos?

**Short answer.** Show all 7 groups on one screen, each with a short, front-loaded heading and 3 to 6 one-line items.
Let **one** small demo play at a time (a "spotlight"), each 2 to 4 seconds, playing once and then holding on its end
frame. Build the demos as real HTML/SVG with the `motion` library we already ship, not Rive or Lottie.

How sure we are: the reading and accessibility rules come from NN/g and W3C (strong). What competitor pages do comes
from fetching their pages this week (medium: page text only, motion often not visible in fetched text). Sizes of
libraries come from vendor docs (medium; check in our own build).

---

## 1. How top product sites show many features compactly

### 1a. What we saw on real pages (fetched 11 Dec 2026)

| Site | What they do | Count shown |
|---|---|---|
| **Linear** | Short "Name. One line of 6 to 12 words." items under 4 numbered stages (Intake, Plan, Build, Review); 2-up cards; 3-column platform grid | ~10 items, grouped in 4 stages |
| **Vercel** | A plain product **catalog**: 4 groups x ~12 items, each "Name: one verb-first sentence", tags like "(beta)" | ~46 items |
| **Stripe** | Bento of big product cards with live mini UIs (for example a usage-billing card), plus a flat tag-like index of ~30 products, name only | ~30 |
| **Superhuman** | Tabs ("Featured", "Prep for meetings", "Write and edit"...) over a **15-card grid**: small gradient icon + title + one sentence | 18 |
| **Raycast** | Category tabs over 17 extension cards; 3 bento panels with keycap graphics; then a run-on sentence naming 11 more abilities | 30+ |
| **Notion AI** | 4 tabs switching screenshots; 4 stacked blocks each with a **small looping demo**; icon + heading lists for trust points | 4 big + 16 small |
| **Granola** | 3 tabs on the meeting life cycle (Before / In the meeting / After); 5 feature blocks titled as benefits ("Private by default") | 8 |
| **Fathom** | Auto-advancing 4-slide carousel; per-audience lists of 4 icon benefits; 3 pillars; role slider | ~27 (with repeats) |
| **Otter** | Bento of 7 screenshot cards, bold headline + 1 to 2 lines each; use-case tabs | 7 |
| **Fireflies** | 14 features as title + one-line benefit, split into 2 groups (assistants, automation) | 14 |

Seen often but not re-checked this session: Apple's "Get the highlights" gallery (auto-playing short clips with a
visible pause button), Apple's bento summary tiles (iPhone pages since 2022), Slack's and Loom's tabbed feature
panels, Arc's and Raycast's scroll-pinned demos.

### 1b. The patterns, and why each works

| Pattern | What it is | Used by | Why it works | Watch out |
|---|---|---|---|---|
| **Bento grid** | One section, tiles of different sizes; big tile = main point | Apple, Stripe, Otter, Raycast, Linear | Shows uneven importance in one look; each tile = one idea | Best for 4 to 8 ideas; a "hero" pattern, not a whole-site system; tiles fight if they all move |
| **Tabbed / auto-cycling panel** | Tabs (or pills) swap one shared stage | Notion, Granola, Superhuman, Slack, Loom | Very compact; one demo at a time | Hidden tabs get missed (NN/g); auto-advance takes control away |
| **Capability matrix / catalog** | Many small items in groups, name + one line, no pictures | Vercel, Stripe index, Fireflies | Proves breadth fast; easy to scan by group heading | Little "wow"; needs strong group headings |
| **Icon + one-line list** | Small icon, 2 to 4 word title, one sentence | Superhuman (15 cards), Fathom, Notion trust list | Dense but readable; layer-cake friendly | Icons alone are often ambiguous; the label does the work |
| **Hover-to-expand card** | Card shows title, reveals detail or demo on hover/focus | common in bento sites | Keeps the resting view calm | Hover does not exist on phones; must also work on focus and tap |
| **Scroll-pinned stage** | A stage stays fixed while text steps scroll past and swap the demo | Apple, Arc, Raycast | Strong storytelling, one demo at a time | Tall (2 to 5 screens); scroll-jacking feel; heavy on phones |
| **Marquee** | Endless sideways strip | logo strips (Granola, many SaaS) | Says "lots of these" with no reading | Nobody reads moving text; needs a pause control (WCAG 2.2.2) |
| **"One sentence + tiny loop" tile** | Tile = heading, one line, a 2 to 4 s mini UI loop | Notion AI, Stripe cards | Explains *how*, not just *what*; small | Many loops at once = noise |

---

## 2. What the evidence says about scanning

| Finding | Number / rule | Source |
|---|---|---|
| People read little | About **20%** of the words on an average page (upper bound 28%) | NN/g, How Little Do Users Read |
| Default reading without help is the **F-pattern** (top line, shorter second line, left edge) | NN/g calls it bad for users and business; good design prevents it | NN/g, F-shaped pattern |
| **Layer-cake** scanning (headings first, body only where relevant) is the best scan | "By far the most effective way to scan pages" | NN/g, layer-cake |
| Headings: lead with the important words; style them consistently; too flashy looks like an ad | Make clear which text belongs to which heading | NN/g, layer-cake |
| In lists, people see the **first ~2 words** of each item | ~11 characters is a common secondary estimate | NN/g, First 2 Words |
| "7 ± 2" is about short-term memory, **not** a cap on menu items | Good **chunks** matter, not the count; other research says 3 to 6 chunks | NN/g, Chunking; Magical Number 7 |
| **Progressive disclosure**: show the main things first, details one step away | Anything on the first view signals "this matters" | NN/g, Progressive Disclosure |
| **Hick's law**: choice time grows with options, but only logarithmically | Doubling options does not double time; weak for structured, scanned lists | Laws of UX; Wikipedia (Hick's law) |
| Auto-rotating carousels: users miss content, even slide 1 | If used: ~1 s per 3 words, pause on hover | NN/g carousel research (via Yale, Smashing) |
| Tabs vs accordions | Accordions suit phones; tabs suit longer content on desktop; don't hide must-see info | NN/g, Tabs Used Right |

**What this means for Max.** 7 groups is fine (it is about chunks, not the number 7). Every group heading and item
must start with the key words ("Joins the call", not "Max can also join..."). All 7 group names should be visible
without clicking; only the detail and demo may sit one step away.

---

## 3. Micro-animation best practice

| Topic | Recommendation | Why / source |
|---|---|---|
| Single moves inside a demo | 150 to 400 ms each (100 to 500 ms range) | NN/g, Animation Duration |
| Whole demo | **2 to 4 s of action + about 1 s hold on the end frame**; end frame must explain the feature alone | So it reads in one glance; keeps under the 5 s line |
| Looping | **Play once, stop on the end frame.** Replay on hover, focus or tap. | WCAG 2.2.2: moving content that starts by itself, runs >5 s, next to other content, needs pause/stop/hide. Stopping within 5 s avoids that. |
| If it must loop | Add a visible, keyboard-reachable **pause** control (one global "Pause motion" is fine) | WCAG 2.2.2; Section 508; UW guidance |
| Start trigger | **On view** (about half visible), not on page load; pause when off screen | Repeated animations become roadblocks (NN/g, Animation Usability) |
| How many at once | **One** playing demo per screen; others rest on a still frame. If several, stagger them | Atlassian, Firefox Acorn, IBM, Material motion guides; NN/g: motion grabs peripheral attention |
| Kind of motion | Calm fades and small moves for things the visitor did not trigger; no parallax, no big zooms | NN/g (slow fades distract least); web.dev (parallax and vestibular issues) |
| Reduced motion | `prefers-reduced-motion: reduce` -> show the **end frame**, still; keep all text | WCAG 2.3.3 (AAA) techniques C39 / SCR40; web.dev; WebKit |
| Text in demos | Real HTML text, 6 to 10 words, readable at rest; not baked into pictures | Translatable, crisp, screen readers can skip with `aria-hidden` on the demo and a text line beside it |
| Purpose | Each demo shows **one cause -> effect** (question -> sourced answer; "note that" -> note card) | NN/g: animate only when it adds meaning |

---

## 4. Tools for tiny product animations (our stack: Astro 7 + React 19 + motion 15)

| Tool | Extra weight on the page | Good for | Trade-off for us |
|---|---|---|---|
| **CSS keyframes / transitions** | 0 KB | Fades, slides, typing dots, highlights | Sequencing many steps gets messy |
| **motion (already installed)** | 0 KB new. `LazyMotion` + `m` about 4.6 KB start; `animate` mini about 2.3 KB (WAAPI) | Step-by-step mini UIs built from real HTML/SVG; `useInView`; `useReducedMotion` | Sizes are from motion docs for earlier majors; check our build |
| **Rive** (`canvas-lite`) | **222 KB** brotli runtime (WASM), plus files | Rich, interactive, state-machine art (characters) | Too heavy for 7 small UI loops; text drawn on canvas; needs Rive editor |
| **Lottie / dotLottie** | lottie-web about 60 KB+ gzip; dotLottie WASM engine **about 500 KB** compressed | Designer-made vector loops from After Effects | Heavy, text inside is not real text, needs a designer pipeline |
| **CSS scroll-driven animations** | 0 KB | Progress bars, reveal on scroll | Chrome 115+, Safari 26+, Firefox 159 just shipped it; use only as extra polish |
| **View Transitions (same page)** | 0 KB | Smooth swap when a tab or spotlight changes | Same-document is Baseline since Oct 2025; cross-page not in Firefox |
| **Short video (MP4/WebM)** | 100 KB to 1 MB per clip | Real footage | We already have the /watch clips; too heavy and too long for tiles |

**Recommendation:** build micro-demos as small React islands with `motion` (`m` + `LazyMotion`, `useInView`,
`useReducedMotion`), using our real Teams-style UI pieces. Load each with `client:visible`. No new library.

---

## 5. Four layout concepts for Max (7 groups, ~35 items)

Desktop sizes assume 1440 x 900 with a ~64 px top bar (about 836 px visible).

### A. "Seven-tile board with one spotlight" (bento)
- **Sketch:** one section, 7 colour tiles in a 4 + 3 bento (Answers tile wider). Each tile: group name, count
  ("9 things"), 3 one-liners, and a small still demo frame. One tile at a time is the **spotlight**: its demo plays
  once (3 s), then the spotlight moves to the next tile after a pause. Hover or focus moves the spotlight. A small
  "Pause motion" button. "See all 35" opens /capabilities.
- **Height:** about 1 screen (800 to 880 px).
- **Phone:** 1 column of short tiles (or a 2-column grid of names with the demo only in the open tile); demo plays
  when the tile is in view; one at a time.
- **Pros:** all 7 groups seen at once; calm (one motion); close to what our FamiliesSection already does.
- **Cons:** only ~3 of 35 items per group visible; auto-moving spotlight must be pausable and not too fast.

### B. "Capability index + one live stage" (catalog with a sticky demo)
- **Sketch:** left two-thirds: all 35 items in 7 labelled columns/blocks, each item a 2 to 4 word label + small icon
  (Vercel-style catalog). Right third: one stage. Hover/focus/tap an item -> its 3 s demo plays in the stage with a
  one-sentence caption. Resting state shows the end frame of a "hero" demo.
- **Height:** about 1 to 1.15 screens (850 to 950 px).
- **Phone:** 7 accordions (group name + count); opening one lists its items; tapping an item shows its demo inline
  under it.
- **Pros:** truly "everything" in one look; only one motion ever; great for IT people checking for a feature.
- **Cons:** 35 demos to build (or reuse one per group); less emotional; dense on smaller laptops.

### C. "Seven tabs, one stage" (tabbed families)
- **Sketch:** a row of 7 colour pills (name + count). Below: left a 3 s demo for that group, right its 3 to 9 items as
  icon + one-liners. First tab open by default. No auto-advance (or a slow one with pause).
- **Height:** the most compact: about 650 to 720 px.
- **Phone:** pills scroll sideways, or the section becomes 7 accordions (NN/g: accordions suit phones).
- **Pros:** smallest; uses Radix Tabs we already have; one demo at a time.
- **Cons:** 6 of 7 groups' items are hidden; people miss tab content; weak "at a glance".

### D. "Capability periodic table" (matrix)
- **Sketch:** 7 colour columns, each a stack of small cells (icon + 2 to 4 words), 35 cells total, like a periodic
  table. A single caption bar under the table shows one sentence + tiny demo for the hovered/focused cell; at rest it
  cycles slowly through one example per group (pausable).
- **Height:** about 560 to 650 px.
- **Phone:** becomes grouped chip lists (7 headings, chips wrap); tapping a chip opens a small sheet with the
  sentence and demo.
- **Pros:** the strongest "look how much it does" picture; very compact; memorable.
- **Cons:** cells are too small to explain; depends on hover (needs tap/focus versions); risk of looking like a
  feature checklist.

### Comparison

| | A Board + spotlight | B Index + stage | C Tabs | D Periodic table |
|---|---|---|---|---|
| All groups visible | yes | yes | names only | yes |
| All 35 items visible | no (~21) | yes | no | yes |
| Explains *how* | good | good | good | weak |
| Height (1440 x 900) | ~1 screen | ~1 to 1.15 | ~0.8 | ~0.7 |
| Demos to build | 7 | 7 to 35 | 7 | 7 to 35 |
| Phone fit | good | good | good | medium |

**Suggested direction (for discussion):** A on the home page (calm, emotional, all 7 groups), B on /capabilities
(complete index with one stage). Both use the same 7 group demos.

---

## Sources

Scanning and reading
- NN/g, F-Shaped Pattern of Reading on the Web: https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/
- NN/g, Text Scanning Patterns: Eyetracking Evidence: https://www.nngroup.com/articles/text-scanning-patterns-eyetracking/
- NN/g, The Layer-Cake Pattern of Scanning: https://www.nngroup.com/articles/layer-cake-pattern-scanning/
- NN/g, How Little Do Users Read?: https://www.nngroup.com/articles/how-little-do-users-read/
- NN/g, First 2 Words: A Signal for Scanning: https://www.nngroup.com/articles/first-2-words-a-signal-for-scanning/
- NN/g, Chunks and Chunking: https://www.nngroup.com/articles/chunking/
- NN/g, The Magical Number 7 and UX (video): https://www.nngroup.com/videos/magical-number-7-ux/
- NN/g, Progressive Disclosure: https://www.nngroup.com/articles/progressive-disclosure/
- NN/g, Tabs, Used Right: https://www.nngroup.com/articles/tabs-used-right/
- Laws of UX, Hick's Law: https://lawsofux.com/hicks-law/
- Wikipedia, Hick's law: https://en.wikipedia.org/wiki/Hick%27s_law
- Yale Usability, Hero images / carousels (summarises NN/g carousel findings): https://usability.yale.edu/usability-best-practices/hero-imagescarousels
- Smashing Magazine, Better Carousel UX: https://www.smashingmagazine.com/2022/04/designing-better-carousel-ux

Animation and accessibility
- NN/g, Executing UX Animations: Duration and Motion: https://www.nngroup.com/articles/animation-duration/
- NN/g, Animation for Attention and Comprehension: https://www.nngroup.com/articles/animation-usability/
- NN/g, The Role of Animation and Motion in UX: https://www.nngroup.com/articles/animation-purpose-ux/
- W3C, Understanding SC 2.2.2 Pause, Stop, Hide: https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide
- W3C, Understanding SC 2.3.3 Animation from Interactions: https://www.w3.org/WAI/WCAG21/Understanding/animation-from-interactions
- W3C, Technique C39 (prefers-reduced-motion): https://www.w3.org/WAI/WCAG22/Techniques/css/C39
- Section508.gov, Avoid auto-playing content: https://www.section508.gov/blog/avoid-auto-playing-content/
- University of Washington, Dynamic content: https://www.washington.edu/accesstech/websites/dynamic-content
- web.dev, Animation and motion: https://web.dev/learn/accessibility/motion
- web.dev, prefers-reduced-motion: https://web.dev/prefers-reduced-motion
- WebKit, Responsive Design for Motion: https://webkit.org/blog/7551/responsive-design-for-motion/
- Atlassian Design, Motion: https://atlassian.design/foundations/motion
- IBM Design, Animation tips and techniques: https://www.ibm.com/design/language/animation/tips-and-techniques
- Firefox Acorn, Motion: https://acorn.firefox.com/latest/foundations/styles/motion-YsUZhS6a

Tools
- Motion, Reduce bundle size: https://motion.dev/docs/react-reduce-bundle-size
- Motion, LazyMotion: https://motion.dev/docs/react-lazy-motion
- Rive, Runtime sizes: https://rive.app/docs/runtimes/runtime-sizes
- Rive, Rive as a Lottie alternative: https://rive.app/blog/rive-as-a-lottie-alternative
- LottieFiles, dotlottie-web (README, WASM ~500 KB): https://github.com/LottieFiles/dotlottie-web
- WebKit, Scroll-driven animations with just CSS: https://webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/
- InfoQ, Firefox 159 ships scroll animations: https://infoq.com/news/2026/12/firefox-159-scroll-animations
- Can I use, animation-timeline scroll(): https://caniuse.com/mdn-css_properties_animation-timeline_scroll
- web.dev, Same-document view transitions are Baseline: https://web.dev/blog/same-document-view-transitions-are-now-baseline-newly-available
- Can I use, cross-document view transitions: https://caniuse.com/cross-document-view-transitions

Product pages (fetched 11 Dec 2026)
- Linear: https://linear.app/
- Vercel: https://vercel.com/
- Stripe: https://stripe.com/
- Superhuman: https://superhuman.com/
- Raycast: https://www.raycast.com/
- Notion AI: https://www.notion.com/product/ai
- Granola: https://www.granola.ai/
- Fathom: https://fathom.ai/
- Otter: https://otter.ai/
- Fireflies: https://fireflies.ai/
- Bento background: SaaSFrame, The bento layout trend: https://www.saasframe.io/blog/the-bento-layout-trend
- Bento examples: One Page Love, Bento grid sections: https://onepagelove.com/section/bento-grid
- Microsoft 365 Copilot business page did not load (timed out); not used.
