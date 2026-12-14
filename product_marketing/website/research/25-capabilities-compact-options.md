# 25 · Compact "Everything Max can do": decided and built

11 Dec 2026. Follows `23-capabilities-page-audit.md` (our page) and `24-compact-capabilities-outside.md` (outside research).

## Decided (Karthi, 11 Dec 2026)

1. **Top of `/capabilities`:** the 8 filter chips and the 35-card grid are gone. In their place is sandbox **option B**
   ("Full list + one demo window", doc 22): all 35 capabilities as short labels with icons in 7 coloured groups
   (3 columns, colour square and count per group, a muted "Soon" note for the summary after a call), and on the right
   **one sticky demo window**: the current group's tiny animation, its title and one line, the 7 colour dots and a
   **Pause motion** button. Pointing at or focusing an item or group switches the window to it.
2. **Below:** the 7 deep blocks stay as they are. The only change: each drawn illustration (`FamilyVisual.astro`)
   is replaced by that group's **animated demo**, large, in the same coloured panel. Each plays once when scrolled
   into view, then rests on its end frame; click or tap plays it again.
3. **Nothing merged or deleted** (the 12 possible merges from doc 23 are still open).

The "List + demo" and "Overview + open" options from earlier in the day were dropped before they were finished. The
sandbox page and its files are deleted.

## Heights (measured, Edge headless, all demos hydrated)

| | Today (before) | Now | Change |
|---|---|---|---|
| Desktop 1440 px, whole page | 10,970 px | **9,014 px** | -18% |
| Phone 390 px, whole page | 15,135 px | **8,477 px** | -44% |
| Desktop, top list section | ~2,900 px (chips + 35 cards) | **735 px** | -75% |
| Phone, top list section | ~6,500 px | **961 px** (demo window + 7 closed groups) | -85% |

The deep blocks are still about 900 to 1,080 px each on desktop (Karthi keeps them), so most of the desktop page is
now those 7 blocks.

## How it behaves

| Topic | Now |
|---|---|
| One demo at a time | One player for the whole page (`demoPlayer` in `motion.ts`). The window's demo moves only for its 2.6 to 3.1 s timeline, then rests on a still end frame. Deep demos queue in page order and never start while the window's demo moves. Checked by scrolling the whole page: never more than 1 moving |
| Auto round | The window goes once round the 7 groups while on screen, then rests. Pause motion stops it (WCAG 2.2.2) |
| Reduced motion | End frames only, no Pause button, nothing moves (checked desktop and phone) |
| Hash links | `/capabilities#memory` marks Memory, shows its demo and scrolls to it. Aliases still work (`#work`, `#email`, `#meeting` ...). Phones open that group. Each group carries its FAMILIES id, so home and /watch links are unchanged. The deep blocks' "Show this track in the list" still jumps up to the group |
| Phone | Demo window on top, then 7 accordions (one open), 44 px targets, no text under 12 px |
| Accessibility | Groups are `h3` + buttons (`aria-expanded` on phones); the demo window is a labelled `aside`; demos are `aria-hidden` with a text line beside them (the caption in the window, the figure caption in the deep blocks) |
| Console | No errors or warnings on /capabilities (1440 and 390), / and /watch |

## Copy fixes (honest only)

- "Your choice of AI model" is now **"Not tied to one AI model"**: "Built so we or your IT can change the AI model,
  for example to one on your own servers." No settings screen is claimed, and the "AI model · Swappable" setup row is
  gone with the old illustration.
- "Pause, then a summary" is now **"Pause any time"** ("He keeps the call text for 30 days, never the audio"). The
  summary after a call shows as **Soon** (Step 14). The meetings deep-block text no longer says "keeps what the team
  decided".
- "Cost you can see": "a daily AI budget and a usage page" (it was "a usage dashboard").
- Meeting brief: "logged decisions" (it was "recent decisions"). "What did I miss?" is now said to be **typed**.
- Hero line: "One teammate, seven parts of the job. Point at anything to see it work." (The old line promised cards
  that show where each thing works.)
- **Not changed (outside this page):** the home page tiles (`sections/FamiliesSection.astro`) still list "Your choice
  of AI model". This needs the same fix.

## Files

| File | Change |
|---|---|
| `src/pages/capabilities.astro` | uses `CapabilityIndex` and `FamilyDemo`; new hero line |
| `src/components/capabilities/data.ts` | one data source: each capability gets `short` + `icon`; each family gets `promise`, `shows`, `soon`; copy fixes above. FAMILIES ids and aliases unchanged |
| `src/components/capabilities/CapabilityIndex.tsx` | new: list + sticky demo window (option B), hash handling |
| `src/components/capabilities/FamilyDemo.tsx` | new: a deep block's demo (plays once in view) |
| `src/components/capabilities/demos.tsx`, `motion.ts` | moved from the sandbox: the 7 scenes; timings, spotlight, page-wide player |
| `src/styles/capabilities.css` | added list, window and demo styles; removed the illustration, ticket and status CSS |
| Deleted | `CapabilityFilter.tsx`, `styles/capability-filter.css`, `capabilities/FamilyVisual.astro`, `pages/options/`, `components/options/`, `styles/options-caps.css` |

Bug fixed on the way: the demos never set `data-run`, so their small loops (typing dots, speaking ring, tap ring)
never played. They play now, but only while a demo is running.

## Still open: possible merges (doc 23, not built)

If merged, 35 becomes 24: Meetings 4→3, Answers 9→5, Memory 5→3, Follow-up 6→4, Email 3, Control 5→4, Leads 3→2.
The home tiles' counts would have to change too.

1. "Joins the call, answers out loud" + "The full answer in the meeting chat"
2. "Ask anywhere in Teams" + "Follow-ups without @Max"
3. "Catch me up" + "Thread summaries"
4. "Thumbs up or down" + "Lessons from feedback"
5. Stop button: keep it only in "Stop any task" (drop it from "See what Max is doing")
6. Privacy: move "never hints that private information exists" into "Only what everyone may see"
7. "Reads your team's files" + "Always up to date"
8. "Reminders" + "Kind private reminders" (or rename them)
9. "A plan from a chat" + "Plans tab"
10. "Clear levels" + "Approval cards"
11. "Who handles what" + "What do you know about me?"
12. "Set up in six screens" + "Cost you can see"

(The option pictures were look pickers and are not kept in the repo; the live site shows the result.)

## Changed (Karthi, 11 Dec 2026, after seeing it)
- The 7 long blocks below the list are removed: they repeated the list. The page is now hero, list + demo window, closing call to action (desktop 2,015 px, phone 2,530 px; was 10,970 / 15,135).
- Pointing no longer selects anything, and there is no auto round. A click (tap, Enter) on a group or an item selects it: the group gets its colour as a solid outline, a tint and a soft lift, and the window plays its demo once. The Pause button is gone (each demo plays under 5 s, once).
- Removed: FamilyDemo.tsx and the deep-block / illustration styles.
