# 23 · Audit of `/capabilities` ("Everything Max can do")

11 Dec 2026. Read-only audit of our own code (no browser, one `curl` of the running page). Goal: find why the page
is so long and messy, so a **small** fix can make it compact. Animated demo tiles (doc 22) are out of scope.

**Short answer.** The page shows almost everything **twice**: a flat grid of **35 cards** (not 33), then **7 big
"deep blocks"** that list **29 of those same 35 titles and sentences again**, word for word, next to a 440 px+
illustration. The deep blocks are about **63% of the desktop height**; the card grid is about **26%**. "All" is a flat
list with **no group headings**, so the only grouping cue is a small pill on every card.

---

## 1. Page structure, top to bottom

Heights are estimates from the CSS (padding, line heights, grid columns), scaled to the measured totals
(10,970 px desktop at 1440 wide; 15,135 px phone at 390 wide).

| # | Block | What is in it | Desktop (3-col grid) | Share | Phone (1 col) | Share |
|---|---|---|---|---|---|---|
| 0 | Top bar | site nav | ~70 px | 1% | ~60 px | 0.5% |
| 1 | Hero `.cx-hero` | H1 "Everything Max can do." + one sentence; padding 72 px top, 0 bottom | ~260 px | 2% | ~300 px | 2% |
| 2 | Filter + grid `.cx-list` | 8 chips, a "Showing every track" line, **35 cards** in 12 rows; padding 56 top / **128 bottom** | **~2,900 px** | **26%** | **~6,500 px** | **43%** |
| 3 | 7 deep blocks `.cx-fam` | each: H2, lead, paragraph, list of 3-5 repeated capabilities, "Show this track in the list" link, a drawn illustration (`FamilyVisual`, min 440 px + 48 px padding); padding **128 px top and bottom** each | **~6,900 px** (≈ 985 px each) | **63%** | **~7,000 px** (≈ 1,000 px each; list hidden, picture stacks under text) | **46%** |
| 4 | CTA `.cx-cta` | orange band, Max character, "Want Max on your team?", 2 buttons; padding 128 px | ~500 px | 5% | ~750 px | 5% |
| 5 | Footer | links | ~350 px | 3% | ~550 px | 4% |

How one card adds up (`capability-filter.css`):

| Part | Desktop | Phone (≤600 px) |
|---|---|---|
| Card width | ~425 px (3 columns, 18 px gap) | ~358 px (1 column, 12 px gap) |
| Padding | 24 top + 22 bottom, 24 sides | 18 top/bottom, 16 sides |
| Title `h3` | 23 px, 1-2 lines (~26-52 px) | 21 px |
| Sentence `p` | 16.5 px / 1.5, usually 2-3 lines (~50-75 px) | 2-3 lines |
| Gaps inside | 10 px x 2 + 8 px foot padding | 6 px x 2 + 8 px |
| Track pill `.cf-fam` | ~23 px (11 px caps text + 12 px padding) | ~24 px |
| **Total** | **~180-220 px** per card, x 12 rows | **~165-180 px** per card, x 35 stacked |

One deep block on desktop: 256 px padding + the taller of the text column (H2 64 px, lead 26 px, paragraph 3-4 lines
at 19 px, then 3-5 list rows of ~85-100 px each, then a 44 px link: ~750-850 px) or the picture (~520 px).

## 2. Where the space goes (ranked)

| Rank | Cause | Evidence | Rough cost |
|---|---|---|---|
| 1 | **Everything is said twice.** The deep blocks repeat 29 of 35 cards (same title, same sentence, via `picksOf()`), plus a paragraph that again restates the cards | `capabilities.astro` renders `picksOf(f)` → `c.title` + `c.line`; the phone CSS even hides that list with the comment "the ability lines repeat the cards just above" | ~6,900 px desktop / ~7,000 px phone (the whole deep-block section) |
| 2 | **Huge section padding.** 128 px top + 128 px bottom on each of 7 blocks, plus 128 px under the grid | `.cx-fam-inner { padding: 128px 64px }`, `.cx-list-inner { padding: … 128px }` | ~1,900 px desktop (~1,100 px phone at 80 px) |
| 3 | **One idea = one big card.** 35 cards, each with 46 px padding, a 23 px heading and a full sentence; 12 rows of ~200 px | `.cf-card`, `.cf-grid` 3 columns | ~2,600 px desktop; ~6,300 px phone (1 column) |
| 4 | **Phone has one column of 35 cards** | `@media (max-width: 600px) .cf-grid { grid-template-columns: 1fr }` | the single biggest phone block (43%) |
| 5 | **Illustrations per family** (7 x min 440 px) | `.cx-stage { min-height: 440px; padding: 48px }` | sets the block height when the text is short; on phones they stack under the text (~450 px each, ~3,100 px total) |
| 6 | **Track pill on every card** | `.cf-fam` in `.cf-foot` (with 8 px padding-top and `margin-top: auto`) | ~35-40 px per card; in a filtered view it repeats the same name 3-9 times |
| 7 | **"All" has no group headings** | one flat `<ul class="cf-grid">`, ordered by family | not height, but the reason it feels unorganised |
| 8 | Long sentences | cards average **14 words / 77 characters** (range 7-23); 5 are over 95 characters (2-3 lines) | ~25 px per extra line |

Not a big cost, but worth cleaning: unused CSS from older versions (`.cf-section`, `.cf-head`, `.cf-n`, `.cf-soon`,
`.cf-status`, `.cx-ticket*`, `.cx-soon*`, `.cx-status`) and an empty line where a status pill used to be (in both
`CapabilityFilter.tsx` foot and the deep-block `<li>`).

## 3. Full content list (`src/components/capabilities/data.ts`)

35 capabilities, 139 title words, 488 sentence words. Deep-block paragraphs add 241 words (30-40 each).
"In deep block" = also listed again lower on the page.

| # | Track | Title | Sentence | Words (title / text) | In deep block |
|---|---|---|---|---|---|
| 1 | In the meeting | Joins the call, answers out loud | Add Max to a Teams meeting. Say his name and he answers in two short sentences. | 6 / 16 | yes |
| 2 | In the meeting | The full answer in the meeting chat | With sources to click, so anyone who missed a word can read it back. | 7 / 14 | yes |
| 3 | In the meeting | "Note that" and "What did I miss?" | Ask Max to note a point, or catch up privately after joining late. | 7 / 13 | yes |
| 4 | In the meeting | Pause, then a summary | Anyone can pause notes. After the call: decisions and to-dos, saved in one click. Audio is never kept. | 4 / 18 | yes |
| 5 | Answers | Ask anywhere in Teams | In a channel, a group chat or a 1:1. The answer comes first, then sources that open the exact message, rows or slide. | 4 / 23 | yes |
| 6 | Answers | See what Max is doing | A live line like "Working on it: reading a file…", with a Stop button. | 5 / 14 | yes |
| 7 | Answers | Numbers worked out, never guessed | Totals and dates are calculated from your files, not made up. | 5 / 11 | yes |
| 8 | Answers | Reads your team's files | Word, PDF, scans, Excel, PowerPoint and charts. | 4 / 7 | yes |
| 9 | Answers | Always up to date | A new post can be found about a second after it lands. | 4 / 12 | no |
| 10 | Answers | Honest when not sure | Max says so plainly, and never hints that private information exists. | 4 / 11 | yes |
| 11 | Answers | Follow-ups without @Max | Keep asking in the same thread. When people talk to each other, he stays quiet. | 3 / 15 | no |
| 12 | Answers | "Catch me up" | A short catch-up on a thread, or a quick check like "did we tell them?" | 3 / 15 | no |
| 13 | Answers | Thumbs up or down, with a reason | Feedback on any answer in one click, so the team can see what to improve. | 7 / 15 | no |
| 14 | Memory | Thread summaries | Max keeps a short summary of each conversation. | 2 / 8 | no |
| 15 | Memory | Who handles what | Work facts like "Praga handles the deck", each with a date and a source. The newest wins. | 3 / 17 | yes |
| 16 | Memory | "What do you know about me?" | See every work fact Max keeps about you, and correct or delete any of them. | 6 / 15 | yes |
| 17 | Memory | Lessons from feedback | A thumbs down can become a lesson. The team lead accepts it first. | 3 / 13 | yes |
| 18 | Memory | Forgetting, built in | Deleted messages are gone everywhere, people who leave are forgotten after 30 days, and memory stays on work. | 3 / 18 | yes |
| 19 | Keeps work moving | Reminders | Once or repeating, with a Later button. | 1 / 7 | yes |
| 20 | Keeps work moving | A decisions log with sources | Max asks "Log it?" and keeps each decision with the message it came from. | 5 / 14 | yes |
| 21 | Keeps work moving | A plan from a chat | "Make a plan from this chat": one approval, then a living plan card that keeps itself up to date. | 5 / 19 | yes |
| 22 | Keeps work moving | Plans tab | All of the team's plans in one list inside Teams. | 2 / 10 | no |
| 23 | Keeps work moving | Kind private reminders | Task owners get a friendly private note with Done, New date or Blocked. "Stop these" turns them off. | 3 / 18 | yes |
| 24 | Keeps work moving | Weekly digest | Monday at 9:00 in the channel: decided, done, late and coming up. | 2 / 12 | yes |
| 25 | Email & calendar | Email in your name | The card is the email. Only you can approve it, and only to people inside the company. | 4 / 17 | yes |
| 26 | Email & calendar | Find a time and book it | Three free times on different days. Book, move or cancel after one click. | 6 / 13 | yes |
| 27 | Email & calendar | Meeting brief | 15 minutes before a meeting: open items, recent decisions and files, with a countdown. | 2 / 14 | yes |
| 28 | Control | Clear levels | Reads and answers alone, asks before anything leaves the conversation, and keeps a never list. | 2 / 15 | yes |
| 29 | Control | Approval cards | Approve, Edit or Deny. The first click wins, and unanswered cards expire. | 2 / 12 | yes |
| 30 | Control | Stop any task | Stop at any moment. A long task asks "Continue?" instead of stopping silently. | 3 / 13 | yes |
| 31 | Control | Only what everyone may see | Answers use only what everyone in the conversation may see, late joiners included. | 5 / 13 | yes |
| 32 | Control | Guarded and logged | Instructions hidden in files are ignored, and every run is logged. | 3 / 11 | yes |
| 33 | Team leads & IT | Set up in six screens | IT installs Max once. The team lead picks places, approvers, hours and limits, with a change log. | 5 / 17 | yes |
| 34 | Team leads & IT | Cost you can see | A daily cost cap and a usage dashboard. Every limit is a setting. | 4 / 13 | yes |
| 35 | Team leads & IT | Your choice of AI model | The AI model can be swapped, for example for one running on your own servers. | 5 / 15 | yes |

Per track: Meetings 4 · Answers 9 · Memory 5 · Keeps work moving 6 · Email & calendar 3 · Control 5 · Leads 3.

### Overlaps (could merge; 35 → about 24)

| Overlap | Items | Possible merge |
|---|---|---|
| Two kinds of "reminders" in one track | 19 Reminders · 23 Kind private reminders | Rename one ("Your own reminders" vs "Owners get a kind nudge") or merge |
| Plans | 21 A plan from a chat · 22 Plans tab | One item: plan card + Plans tab |
| Catching up, three times in three tracks | 3 "What did I miss?" · 12 "Catch me up" · 14 Thread summaries | 12 + 14 into one |
| Feedback, two tracks | 13 Thumbs up or down · 17 Lessons from feedback | One item ("A thumbs down can become a lesson") |
| Stop button, two tracks | 6 See what Max is doing (with Stop) · 30 Stop any task | Keep Stop in Control only |
| Asking in Teams | 5 Ask anywhere · 11 Follow-ups without @Max | One item |
| Approvals | 28 Clear levels · 29 Approval cards (and 25 "only you can approve") | One item |
| Privacy | 10 "never hints that private information exists" · 31 Only what everyone may see | Keep the privacy half in 31 |
| Files and freshness | 7 Numbers · 8 Reads files · 9 Always up to date | Could be one "Reads files and new posts" + keep Numbers |
| Meeting answer | 1 Joins the call · 2 Full answer in the meeting chat | One item |
| Memory about people | 15 Who handles what · 16 "What do you know about me?" | Could be one |
| Setup and limits | 33 Six screens ("limits") · 34 "Every limit is a setting" | Could be one |

### Claims to check against the real product (flag only, not decided)

| Item | Why it may not be true today | Source |
|---|---|---|
| 4 "Pause, then a summary": "After the call: decisions and to-dos, saved in one click" | Summary after the call is **Step 14**: code uncommitted on `step-14`, its e2e test failed 8 Dec. Doc 22 already proposed "Pause any time" | `12-truth-sheet.md` (Step 14 row, M6/M7); `22-capabilities-options.md` "Copy fixes" |
| Meetings deep-block text "…and keeps what the team decided" | Same Step 14 dependency | as above |
| 3 "What did I miss?" | Built, but `test_catch_up_e2e` last run failed (8 Dec); it is **typed** only (said aloud, Max asks you to type it) | `12-truth-sheet.md` M5, 3.9 |
| 34 "Cost you can see": "a usage dashboard" | The real cost view is the **developer AI-usage web page**, not a Teams screen; the Teams "Costs" tab is a mock-up. Doc 22 proposed "Daily cap, usage page". Product label is "Daily AI budget", not "cost cap" | `12-truth-sheet.md` L2, C15 |
| 35 "Your choice of AI model" ("for example one running on your own servers") | A **design rule** only. No settings screen or product text; only one provider is used today (the company-server model has no access yet). The leads illustration draws a Setup row "AI model · Swappable" that does **not exist**; the deep-block text and illustration caption say it too | `01-what-max-can-do.md` ("Available (design rule)"); `12-truth-sheet.md` L2 + "Not in the product"; `FamilyVisual.astro:38, 182` |
| Leads illustration "Step 4 of 6 · Limits … Quiet hours" | In the real Setup, hours are step 3 "Working hours", not Limits | `12-truth-sheet.md` L1; `FamilyVisual.astro:178-181` |
| 33 "IT installs Max once" | Design rule; there is no real tenant yet (simulated Teams) | `01-what-max-can-do.md` |
| 27 Meeting brief "recent decisions" | Shows only **logged** decisions; nothing to say = no brief | `12-truth-sheet.md` M9 |
| Hero line "Every card says plainly what it does **and where it works**" | Cards no longer show where (or a status); the line is out of date | `capabilities.astro`; empty status slot in `CapabilityFilter.tsx:143` |
| Whole page | Everything is tested in a **simulated** Teams; the page makes no real-Teams claim, so fine, but keep it that way | `01-what-max-can-do.md` "Do not say" |

## 4. How the filter works now

| Topic | Now |
|---|---|
| Component | `CapabilityFilter.tsx`, React island `client:load`, uses `motion` (`AnimatePresence mode="popLayout"`, `layout="position"` on all 35 cards) |
| State | `useState` ("all" or a family id). Server HTML always shows All; the hash is read after mount, so `/capabilities#answers` first shows All, then switches |
| URL | Family in the **hash** (`#answers`), plus aliases (`#work`, `#email`, `#meeting` …) from `data.ts`. A click uses `history.replaceState` (no back-button entry). A hash on load or a `hashchange` selects the family and scrolls the filter into view if it is off screen. Pressing the active chip again = All |
| Who links in | Home hero track pills (`index.astro:38-43`: `#meetings #answers #memory #work #email #control`, no leads), home `FamiliesSection.astro` tiles (`#meetings #answers #memory #work #email #control #leads`), deep-block "Show this track in the list" links (`#<id>`, plus a page script that fakes `hashchange` when the hash is already set). Nav, footer, 404, /watch link to plain `/capabilities` |
| Counts | **None.** The line says "Showing every track" / "Showing Answers with sources". (`.cf-n` count-badge CSS exists but is unused) |
| Chips | 8 (All + 7). Chip labels differ from track names ("Answers" vs "Answers with sources", "Control" vs "You stay in control"); the home hero uses a third set ("Meetings", "Follow-through") |
| Keyboard / a11y | Good base: real `<button>`s with `aria-pressed`, in `role="group"` labelled "Filter by family", described by an `aria-live="polite"` line; focus ring is the global one (ink on a filled chip); 44 px chips on touch; reduced motion turns off all animation; phone chip row scrolls sideways with edge fades and keeps the pressed chip in view. Gaps: the "All capabilities" H2 is `sr-only`, and in All the cards have **no visible or heading-level grouping** (35 `h3`s straight under one H2); the deep blocks then use H2 + `<b>` (not headings) for the same items |
| Performance | Layout animation on 35 items every time a chip is pressed (heavier on slow laptops) |

### What a compact redesign would touch vs leave alone

| Touch | Why |
|---|---|
| `src/pages/capabilities.astro` | drop or shrink the 7 deep blocks; hero line copy |
| `src/components/CapabilityFilter.tsx` | grouped layout, fewer chips or counts, smaller card markup |
| `src/styles/capability-filter.css` | card size, grid, phone layout; remove dead rules |
| `src/styles/capabilities.css` | deep-block padding/visuals (or remove); dead rules (`.cx-ticket`, `.cx-soon`, `.cx-status`) |
| `src/components/capabilities/data.ts` | copy fixes, merges; `picks`/`heading`/`plain` only matter if deep blocks stay |
| `src/components/capabilities/FamilyVisual.astro` (189 lines) | reuse smaller, or stop using; fix the "AI model" row if kept |

| Leave alone (or keep compatible) | Why |
|---|---|
| `FAMILIES` fields `id`, `name`, `tone`, `chip`, `aliases` | used by `/watch` (`components/watch/data.ts:50-57`, `TrackJump.tsx:9`) and by every incoming hash link |
| Hash ids and aliases (`#work`, `#email`, `#leads` …) | home hero and `FamiliesSection` link to them |
| `src/sections/FamiliesSection.astro` (home) | has its **own hard-coded copy** of families, counts (4/9/5/6/3/5/3) and items; one item ("Approve, Edit or Deny") is not a title in `data.ts`; its comment points to `CapabilityFilter.tsx` but data now lives in `data.ts`. If item counts change on /capabilities, these counts must change too |
| Nav / footer / 404 / watch links | plain `/capabilities`, no change needed |
| CTA block and footer | not the problem (~8% together) |

## 5. Constraints a redesign must respect

| Area | Rule (from `src/styles/global.css` unless noted) |
|---|---|
| Track colours | `--t-meetings #f7630c` (ink text) · `--t-answers #2f5bea` (white) · `--t-memory #d6296f` (white) · `--t-follow #1fa463` (ink) · `--t-mail #ffc531` (ink) · `--t-control #14161b` (white) · `--t-leads #6a4fe0` (white, 5.6:1). Same colours on home tiles and `/watch` |
| Neutrals | `--ink #14161b`, `--ink-2 #3a3d46` (10:1), `--ink-3 #5b5f6b` (6:1), `--paper #fff`, `--mist #f3f4f7`, `--line #e4e5ea`, accent `--orange #f7630c` |
| Fonts | headings `--font-display` Bricolage Grotesque; body `--font-body` Hanken Grotesk |
| Radii | `--radius-s 8px`, `--radius-m 14px` (cards), `--radius-l 22px` (panels); chips are pills (999px) |
| Motion | site curve `--ease-out cubic-bezier(0.16, 1, 0.3, 1)`; respect `prefers-reduced-motion` (already done in the filter) |
| Layout | 1440 px max width, 64 px side padding desktop, 28 px tablet, 16-20 px phone; breakpoints 1080 / 960 / 600 px |
| Touch and text | 44 px tap targets on touch; no text under 12 px off desktop (rule written in both CSS files) |
| Copy | plain words, key words first (doc 21: people see the first ~2 words of a list item); never show unbuilt things as done (truth sheet); no demo framing |
| Reuse | chip styles `.cf-chip-*` (colour dot, filled when pressed, phone scroller with fades); `.cf-card-*` tone classes; `familyFromHash()` and aliases in `data.ts`; `MaxCharacter` for the CTA; `WatchLink` (home tiles) if a "watch" link per track is wanted |

### Lessons from docs 21 and 22 that still apply (no animation)

- 7 groups is fine; what matters is clear chunks with front-loaded headings. **All 7 group names should be visible
  without clicking**; only details may sit one step away (NN/g, via doc 21).
- A grouped catalog (Vercel / Fireflies style: group heading + short "name: one line" items, no pictures) proves
  breadth fast and is the most compact text-only pattern.
- Hidden tabs get missed; on phones, accordions per group work better than a long single column.
- Doc 22's copy fixes (#4 "Pause any time", #34 "Daily cap, usage page") were never applied to `data.ts`.
