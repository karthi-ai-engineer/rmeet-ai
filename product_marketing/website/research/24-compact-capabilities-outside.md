# 24 · Compact "Everything Max can do": outside research

Date: 11 Dec 2026. Outside research only (web pages and UX research). Our own page is audited in `23-capabilities-page-audit.md`.
Brief: 33 items in 7 groups. Today: 8 chips (All + 7), 3-column grid of big cards, and the same cards repeated in 7 sections.
About 11,000 px tall on desktop and 15,000 px on a phone. Goal: people see what Max does **at a glance**, with a small fix and **no animation**.

**Short answer:** strong product sites don't put 30+ features in big boxes. They use **group headings with short one-line items in columns, without boxes** (Apple, GitHub, Fireflies, Otter).
A few jump links can sit on top. Filters that hide content are rare on these pages. Cards are less scannable and take more space than lists (NN/g).

---

## 1. Reference examples (fetched 11 Dec 2026)

| # | Site and page | Pattern | Why it is compact | What we could copy |
|---|---|---|---|---|
| 1 | **Apple, "All New Features iOS 26"** ([PDF](https://www.apple.com/os/pdf/All_New_Features_iOS_26_Sept_2025.pdf)) | Dense grouped list. A big section heading (e.g. "Design"), small sub-group labels ("New Design", "Home Screen") in a side column, then bold item titles each followed by 1 to 4 lines, in several columns. **No boxes, no icons.** About 200 items on 19 pages. | Lines of text in columns, held together by headings and white space, not by containers. | The whole idea: group label on the left, items in 2 to 3 columns on the right, bold title + one line. Note: Apple's lines are longer than ours should be. Today this exists as a PDF; Apple used to publish it as a web page too. |
| 2 | **GitHub features** ([github.com/features](https://github.com/features)) | 27 features in 5 themed sections (Plan, Code, Review, Secure, Ship), each with a heading and a one-line tagline. Each feature is a title + one sentence + docs link. **No cards.** Only one feature gets a screenshot. | Nearly our size (27 items in 5 groups), with no boxes and one hero item. | Group heading + one tagline + plain title/sentence items. Promote only one item per page, if any. |
| 3 | **Fireflies.ai product** ([fireflies.ai/product](https://fireflies.ai/product)) | About 23 items in 5 groups ("Fred Remembers", "Fred Finds Answers"...), 4 to 5 items each. Short title + one sentence that starts with a verb. | Groups of 4 to 5 items, one sentence each. A direct competitor. | Same size of groups as ours. Their one-liners are a good length guide ("Tag Fred in Slack. He answers, catches people up, and suggests next steps."). |
| 4 | **Otter.ai features** ([otter.ai/features](https://otter.ai/features)) | "All our features": about 25 rows of icon + short label, most with **no description**. Only one clear sub-group. | As compact as it gets: one line per feature. | Proof that a competitor shows its full list as labels. Its weakness is little grouping, so it reads like a pile. We should keep our 7 groups. |
| 5 | **Raycast home** ([raycast.com](https://www.raycast.com/)) | Key extensions as cards in 4 tabs, then "What else can Raycast do?", **one paragraph** listing about a dozen capabilities as short fragments, then a link to the full store. | Big visuals for the few, plain text for the many. | A "long tail" line per group: if a group has minor items, list them inline ("Also: …") instead of giving each a box. |
| 6 | **Slack features** ([slack.com/features](https://slack.com/features)) | 4 **anchor links** at the top jump to 4 sections (not filters). In each section the key items are bigger cards with a sentence and the rest are **title-only tiles**. | Jump links give the overview, and secondary items get only a title. | Jump links instead of filter chips. Two levels of emphasis inside a group. |
| 7 | **Things 3 features** ([culturedcode.com/things/features](https://culturedcode.com/things/features/)) | 12 large feature blocks, then "All the Small Things": a **bulleted list of 8 items**, bold title + one sentence (about 100 characters). | A list mops up the minor features. | A list with bold titles, about 100 characters each, is enough. |
| 8 | **Linear changelog** ([linear.app/changelog](https://linear.app/changelog)) | Small improvements as bullets: a bold area label, then one sentence, usually under about 125 characters. | One label + one line, repeated. Very easy to scan. | A format and length cap for our one-liners. |
| 9 | **Linear features** ([linear.app/features](https://linear.app/features)) | "**Title.** one-line description." e.g. "Documents. Turn ideas into concrete specs, PRDs, and shared context." Two-up cards per section. | The title and sentence sit in one line of thought. | The "Title. Sentence." writing style. Their 2-up cards don't scale to 33 items. |
| 10 | **Granola home** ([granola.ai](https://www.granola.ai/)) | Small icon + one sentence rows, key phrase in **bold**, for the light features. Screenshots only for 5 main ones. | Rows, not boxes, for anything secondary. | Bold the key words inside a one-liner. |
| ✗ | **Counter-example: Fin.ai** ([fin.ai](https://fin.ai/)) | 22 numbered sections, each with text + screenshot or video. | Not compact: a very long page, like ours today. | What to avoid. |

Honest notes: Microsoft Teams Premium and Superhuman pages did not load (timeout / 404), so they are not used. The Slack page came back in its Japanese edition, but only its layout is used here. Notion's product page has just 2 groups of 3 text items, which is too small to be a useful model.

---

## 2. Evidence-backed rules

| Topic | Rule | Source |
|---|---|---|
| **Scanning** | People scan headings and read a little under each one (the "layer-cake" pattern), which NN/g calls "by far the most effective way to scan". Make group headings stand out, keep them descriptive, and front-load the key words. | [NN/g, layer-cake](https://www.nngroup.com/articles/layer-cake-pattern-scanning/) |
| **Scanning** | Without clear headings people fall into the F-pattern and miss things lower down and to the right. | [NN/g, F-pattern](https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/) |
| **Scroll budget** | In 2018, 57% of viewing time was spent in the first screen and 74% in the first two. So a short page has a real advantage. | [NN/g, scrolling and attention](https://www.nngroup.com/articles/scrolling-and-attention/) |
| **Card vs list** | "Card layouts are less scannable than lists." "Cards take more space." Cards suit browsing *mixed* content, and a list suits similar items. Our 33 items are similar (title + line), so a list fits. | [NN/g, cards](https://www.nngroup.com/articles/cards-component/) |
| **Grouping** | Group like content, separate chunks with space, borders or background, and label each chunk with a clear heading. One container per **group** is fine. One per **item** is what costs space. | [NN/g, layer-cake](https://www.nngroup.com/articles/layer-cake-pattern-scanning/) |
| **Number of filters** | A horizontal filter bar gets "troublesome" above **6 to 8** filter types. We have 8 (All + 7), right at the limit. | [Baymard, horizontal filtering](https://baymard.com/blog/horizontal-filtering-sorting-design) |
| **Tabs/filters hide content** | On phones, horizontal tabs scroll out of view and some are hidden off-screen. Baymard recommends expanded sections + a sticky table of contents on desktop, and collapsed sections on phones *for long pages*. | [Baymard, avoid horizontal tabs](https://baymard.com/research-articles/avoid-horizontal-tabs) |
| **Jump links** | Jump links help on long pages and help **more on small screens**. Put them at the top of the content and give them a label ("On this page"). If they are sticky, show the current section and don't let them cover the heading after a jump. | [NN/g, in-page links](https://www.nngroup.com/articles/in-page-links/) |
| **Accordions** | Avoid them when people need most of the content (as on an overview page). Use them for long content on small screens. If used: a caret or plus icon, several open at once, the header is a button, and the hidden content is really hidden. | [NN/g, accordions on desktop](https://www.nngroup.com/articles/accordions-on-desktop/) |
| **Progressive disclosure** | Show the few most important things first. Keep to **at most 2 levels**. Label the "more" trigger so people know what they'll get. | [NN/g, progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/) |
| **One-liners** | Front-load the information-carrying words. Real sites keep each item to **one sentence of about 80 to 125 characters** (Linear, Things, Fireflies). *Weak evidence:* that range comes from looking at sites, not from a study. | [NN/g, layer-cake](https://www.nngroup.com/articles/layer-cake-pattern-scanning/), refs 3, 7, 8 above |
| **Phone chips** | Chips should be 1 to 3 words, in one row, not wrapped (eBay). Firefox's system also allows a horizontal scroll row. Desktop users often miss sideways scrolling. *Conflicting sources:* one row vs wrapping is a judgement call. | [eBay Playbook](https://playbook.ebay.com/design-system/components/filter-chip), [Firefox Acorn](https://acorn.firefox.com/latest/mobile/components/chips/android-ZX1gImzt), [NN/g, horizontal scrolling](https://www.nngroup.com/articles/horizontal-scrolling/) |

**Accessibility (WCAG 2.2) for these patterns**

| Pattern | What to do | Source |
|---|---|---|
| Grouped list | Real `h2`/`h3` per group, `ul`/`li` for items. Screen-reader users jump by heading, so this is the same "at a glance" view for them. | [WCAG 1.3.1 Info and Relationships](https://www.w3.org/WAI/WCAG22/Understanding/info-and-relationships.html) |
| Jump links | `nav` with a label, `aria-current` on the active link, and `scroll-margin-top` so the sticky bar doesn't cover the heading. Turn off smooth scroll when `prefers-reduced-motion` is set. | [NN/g, in-page links](https://www.nngroup.com/articles/in-page-links/), [WCAG 2.4.11 Focus Not Obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) |
| Chips / links | Targets at least **24×24 CSS px** (44 px is better on touch). Visible focus. | [WCAG 2.5.8 Target Size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) |
| Filters (if kept) | Buttons with `aria-pressed`, plus a polite status line ("Showing 5 of 33") announced without moving focus. | [WCAG 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html), [APG button](https://www.w3.org/WAI/ARIA/apg/patterns/button/) |
| Expand / collapse | A `button` with `aria-expanded` and `aria-controls`. Collapsed content uses `hidden`, not just visual hiding. | [APG disclosure](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/), [NN/g, accordions](https://www.nngroup.com/articles/accordions-on-desktop/) |
| Sideways chip row on a phone | Allowed if it scrolls one way only and every chip is reachable at 320 px and 400% zoom. Wrapping is the safer choice. | [WCAG 1.4.10 Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) |

---

## 3. Candidate layouts for 33 items in 7 groups

Heights are rough estimates (title 20 px + one line 22 px + gap ≈ 56 px per item row), assuming the 33 items appear **once**.

### A. Apple-style dense grouped list (no boxes)
- **Desktop:** one block per group. On the left (about 25% width), the group name, a one-line tagline and a small coloured dot. On the right, the items in **2 columns**: bold title + one line (80 to 110 characters). A thin divider line between groups. No cards, no tag pills (the heading already says the group). Optional: one small line icon per group, none per item.
- **Phone:** the group heading sits above its items, items in 1 column, everything open.
- **Height:** desktop about **1,500 to 1,800 px** (each group is about 3 rows of 2 items plus spacing). Phone about **2,600 to 3,000 px**.
- **Pros:** the most at-a-glance option (everything visible, nothing to click). Cheapest to build. Best for scanning (lists beat cards), screen readers and SEO. Matches Apple, GitHub and Fireflies.
- **Cons:** less "designed" than cards and can look like a document if the type is weak. Still 3 to 4 screens on a phone. Long one-liners would ruin it, so copy discipline is needed.

### B. Group overview + expand
- **Desktop:** 7 group tiles in a 4 + 3 or 3-column grid. Each tile has the group name, one tagline and the item **titles only** as a short comma list ("Joins and listens · Answers when called · Live notes …"). Clicking opens a panel under the row with the one-liners. Several can be open at once, plus "Show all details".
- **Phone:** 7 stacked rows (name + tagline + item count), each a disclosure button. Open = the item list for that group.
- **Height:** collapsed, desktop about **700 to 900 px** and phone about **900 to 1,100 px**. Each open group adds about 250 to 350 px.
- **Pros:** the shortest view. The titles alone already say what Max does. Two levels exactly (NN/g limit).
- **Cons:** the one-liners are hidden by default, and NN/g warns against hiding content people need on an overview page. More states to build and test. Search engines and "Ctrl+F" see less unless you use `<details>`.

### C. Keep filters, but fixed
- Remove the 7 repeated sections (the single biggest saving). Turn cards into **compact rows** (title + one line, no pill) in 2 to 3 columns.
- Chips: drop "All" as the default and show "In the meeting" first? *Not advised*: it hides 85% of the list. Better: keep "All" but make the chips **jump links, not filters**. The chip bar sticks under the header and highlights the group in view (scroll-spy). Everything stays on the page, grouped, and a tap scrolls to it.
- **Phone:** the chips wrap into 2 rows (safer for reflow), or one sideways-scrolling row with a fade edge. The bar is sticky and short.
- **Height:** desktop about **1,800 to 2,100 px** (the list from A plus a 60 px bar). Phone about **2,800 to 3,200 px**.
- **Pros:** looks familiar and keeps today's chips (smallest visual change). Jump links help more on phones (NN/g).
- **Cons:** 8 chips is at Baymard's limit. A sticky bar costs about 56 px of phone screen. Scroll-spy is extra code. If the chips stay as *filters*, the gain is much smaller and the a11y rules above apply.

### D. One-glance index on top, details below
- **Top block (desktop and phone):** a "Max at a glance" panel with 7 lines: group name in bold, then the item titles inline, separated by dots (Raycast "What else…" / Otter style). It fits in about **350 to 450 px** desktop and about 700 px phone. Each group name links down.
- **Below:** layout A (the dense list) as the detail.
- **Height:** desktop about **2,000 to 2,300 px**. Phone about **3,400 to 3,800 px**.
- **Pros:** a true one-screen answer to "what can Max do?", with depth for those who want it.
- **Cons:** the item titles appear twice (index + list). That duplication is what the owner complained about, though here it is text, not boxes. A longer page than A.

| | A dense list | B overview + expand | C jump-chips | D index + list |
|---|---|---|---|---|
| Desktop height | ~1.6k px | ~0.8k (closed) | ~2k | ~2.2k |
| Phone height | ~2.8k | ~1k (closed) | ~3k | ~3.6k |
| See all at a glance | yes, by scrolling | titles yes, details no | yes, by scrolling | yes, in one screen |
| Hidden content | none | one-liners | none | none |
| Build effort | lowest | medium | medium | low-medium |
| Evidence fit | strong (NN/g lists, layer-cake, Apple/GitHub) | medium (NN/g: don't hide needed content) | medium (Baymard 6–8 limit, NN/g sticky links) | medium (duplication) |

---

## 4. Recommendation

**A (Apple-style dense grouped list) plus a light version of C's jump links**:
- No cards and no tag pills. 7 group headings, items as bold title + one line in 2 columns (1 on a phone), each item shown **once**.
- On top, one short row of 7 **jump links**, not filters, with no "All" (everything is already shown). It sticks under the header on desktop. On a phone it wraps or scrolls sideways, and it either sticks or sits only at the top. The active group is highlighted.
- On a phone, if 2,800 px still feels long, the one fallback is B's disclosure on the phone only: groups 2 to 7 start collapsed, with headings and item titles visible. Baymard supports collapsing on phones for long pages. Try it open first.

**Why:**
1. It cuts the height by about 85% (11k → about 1.6k desktop, 15k → about 2.8k phone), mainly by dropping the repeated sections and per-item boxes.
2. Lists are more scannable than cards (NN/g), and heading-plus-short-line is the layer-cake pattern people use to scan.
3. Nothing is hidden: no "All" overload and no filter guessing, which suits an overview page where people want the whole picture (NN/g, accordions).
4. Jump links do the job the chips were meant to do (get to a group fast) without hiding content, and NN/g says they help most on phones.
5. Peers with similar feature counts do this (GitHub 27 in 5, Fireflies 23 in 5, Apple about 200), and it is the smallest, cheapest change.

**What the evidence does *not* settle:** exact one-liner length (80 to 125 characters is observed, not tested); whether 2 or 3 columns read better (2 keeps lines readable at our width, which is a judgement); sideways chip row vs wrapping on phones (sources conflict). A quick look at a mock settles all three.

### Sources
NN/g: [layer-cake](https://www.nngroup.com/articles/layer-cake-pattern-scanning/) · [F-pattern](https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/) · [scrolling and attention](https://www.nngroup.com/articles/scrolling-and-attention/) · [cards](https://www.nngroup.com/articles/cards-component/) · [accordions on desktop](https://www.nngroup.com/articles/accordions-on-desktop/) · [in-page links](https://www.nngroup.com/articles/in-page-links/) · [progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/) · [horizontal scrolling](https://www.nngroup.com/articles/horizontal-scrolling/) · [mobile carousels](https://www.nngroup.com/articles/mobile-carousels/)
Baymard: [horizontal filtering](https://baymard.com/blog/horizontal-filtering-sorting-design) · [avoid horizontal tabs](https://baymard.com/research-articles/avoid-horizontal-tabs)
W3C: [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) · [Target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) · [Status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) · [Focus not obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) · [APG disclosure](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/) · [APG button](https://www.w3.org/WAI/ARIA/apg/patterns/button/)
Chips: [eBay Playbook](https://playbook.ebay.com/design-system/components/filter-chip) · [Firefox Acorn](https://acorn.firefox.com/latest/mobile/components/chips/android-ZX1gImzt)
Sites: [Apple iOS 26 all new features (PDF)](https://www.apple.com/os/pdf/All_New_Features_iOS_26_Sept_2025.pdf) · [GitHub](https://github.com/features) · [Fireflies](https://fireflies.ai/product) · [Otter](https://otter.ai/features) · [Raycast](https://www.raycast.com/) · [Slack](https://slack.com/features) · [Things 3](https://culturedcode.com/things/features/) · [Linear changelog](https://linear.app/changelog) · [Linear features](https://linear.app/features) · [Granola](https://www.granola.ai/) · [Fin](https://fin.ai/)
