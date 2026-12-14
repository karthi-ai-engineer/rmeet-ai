# 22 · "Everything Max can do": 3 options with tiny demos

11 Dec 2026. Built from `21-glanceable-capabilities-research.md`. Sandbox: **http://localhost:4321/options/capabilities**
(switch A / B / D at the top; tick "Preview reduced motion" to see the still version). The live home page and
`/capabilities` are not changed.

**Short answer.** Use **A on the home page** and **B on `/capabilities`**. Both share the same 7 tiny demos.
D is the best "it does a lot" picture, but its demo is too small to read and it is long on phones.

## The 3 options

| | A · Seven tiles, one spotlight | B · Full list + one demo window | D · Periodic table |
|---|---|---|---|
| For | Home page | `/capabilities` | Either (alternative) |
| What you see | 7 colour tiles + a "See all 35" tile (4 + 4). Each tile: name, 3-word promise, its demo's end frame, 3 one-liners (key words in bold) | All 35 items as 2-5 word labels with icons, in 7 coloured groups (3 columns). One demo window on the right | 35 numbered cells (icon + 2-3 words) in 7 colour columns. The caption bar with the demo sits in the empty block under the short columns |
| What plays | The spotlit tile's demo; then the spotlight moves on | The demo of the group you point at; the caption shows the item's own sentence | The demo of the cell's group; the bar shows the cell's sentence |
| Desktop height (1440 x 900) | **857 px** (about 1 screen) | **760 px** | **656 px** |
| Phone height (390) | **1,882 px**: 8 stacked tiles, only the chosen tile shows its demo | **1,057 px** closed (1,444 px with "Answers" open): demo window on top, 7 accordions | **about 1,730 px**: caption bar on top, 7 headings with wrapping chips |
| All 35 visible | No (21 lines; the rest one click away) | Yes | Yes |
| Demo size on desktop | 284 px wide | 404 px wide (easy to read) | 216 px wide (text about 8 px, hard to read) |
| Weak point | Only 3 of each group's items show | Less "wow" than A; 3 columns of text | Cells are labels, not explanations; depends on pointing |

## Recommendation, and why

1. **Home: A.** A busy visitor sees all 7 colours and 21 key lines in one screen, and every tile already explains
   itself through its still end frame. Only one thing moves. It is closest to today's section, so the change is small.
2. **`/capabilities`: B.** People who reach that page want to check "can it do X?". B shows all 35 by name, and the
   big demo window is the most readable of the three. On phones it is the shortest (accordions, demo on top).
3. **Not D**, for now. It makes the strongest first picture, but the 216 px demo cannot be read, 35 equal cells look
   like a checklist, and on phones it is nearly 2 screens of chips. Its one good idea (the caption bar in the empty
   space under short columns) is worth keeping in mind.

(The option pictures were look pickers and are not kept in the repo; the live site shows the result.)

## Copy fixes (truth sheet, `12-truth-sheet.md`)

- **Summary after the call** is Step 14, not done: it is **not** one of the 35. It shows as a muted "Soon" note.
  "Pause, then a summary" became **"Pause any time"** (text kept 30 days, never the audio).
- **"Cost you can see"** became **"Daily cap, usage page"**: a daily AI budget plus a usage page, not a tab in Teams.
- Every demo text is a real product text (card titles, buttons, "Handed to Outlook", "Changed by Prince · 10:12",
  "Max will read back 30 days.") or an AI answer in the style the prompt asks for.

## The 7 tiny demos (shared by A, B and D)

Each is a 300 x 188 scene in real HTML/SVG, scaled to fit. It plays **once**, then rests on an **end frame that
explains itself**.

| Group | Story (steps) | Step start times (ms) | End frame |
|---|---|---|---|
| In the meeting | Max listening → Rachitaa: "Max, when is the launch?" → Max speaks two sentences (face + ring) → the answer with [1] lands in the meeting chat | 0 · 200 · 1300 · 2300 | Max speaking, subtitle, chat line with [1] |
| Answers with sources | "When do we launch?" → typing dots → "Launch is Fri 14 March." [1] → orange light pulse runs from [1] to the source → source lights up | 0 · 450 · 1050 · 1650 · 2450 | Answer, [1], lit wire, "Launch plan.xlsx › sheet Dates" |
| Memory you control | "What I know about you (work only)", 2 facts → pointer to Delete → press → the fact slides out, "Deleted. I won't learn it again unless you say it yourself." | 0 · 700 · 1250 · 1500 | One fact left + the Deleted note |
| Keeps work moving | Two promises in chat → pulse → plan card "Launch to-dos, 0 of 2 done" → pointer on Done → press → row leaves, "1 of 2 done", "+ 1 done" tick | 0 · 900 · 1450 · 2050 · 2350 | Faded chat above, plan card with "+ 1 done" |
| Email & calendar | "Send this email?" card writes its body → pointer to "Approve and send" → press → green, "Handed to Outlook", "Sent from Rachitaa's mailbox" | 0 · 120 · 1300 · 1750 · 2000 | The sent card |
| You stay in control | "Post this in Sales › General?" → pointer → press "Approve and post" → card turns green → pulse carries the post to the channel → channel "posted" | 0 · 800 · 1350 · 1550 · 2400 | Green card + lit channel |
| For team leads & IT | "Setup · Departments and chats, step 1 of 6" → pointer → switch a channel on → "Max will read back 30 days." → "Changed by Prince · 10:12" | 0 · 750 · 1150 · 1650 · 2250 | Both switches on, the change-log line |

## Motion and accessibility spec

| Topic | Rule (all numbers in `components/options/caps-motion.ts`) |
|---|---|
| Length | 2.1-2.5 s of action + 0.6 s settle = **2.6-3.1 s** per demo |
| Single moves | 320 ms fades, 400 ms moves, pointer glide 500 ms; light pulse 760 ms (480 ms in "follow") |
| Easing | Site curve `cubic-bezier(0.16, 1, 0.3, 1)`; pointer `cubic-bezier(0.45, 0, 0.2, 1)`; pulse ease-in-out (as `HowItWorks`) |
| What moves | Only `transform` and `opacity`. One exception, copied from `HowItWorks`: the light pulse moves `stroke-dashoffset` on one short SVG path. Max's face runs only while the meeting demo plays, then freezes |
| One at a time | Only the spotlit demo runs; every other demo shows its still end frame. Only one option is on the page |
| Start | When the section is 45% on screen (B 30%, D 40%); stops when off screen or the tab is hidden |
| Auto cycle | Demo, then a **3.2 s** hold, then the next group; **one round only**, then it rests (Play starts another round) |
| Replay | Hover (after 140 ms, so passing over does nothing), keyboard focus, or a click / tap on the demo |
| Pause | Visible "Pause motion" button (same look as `HowItWorks`, 44 px tap target on phones). Pause stops the cycle and jumps the running demo to its end frame (WCAG 2.2.2) |
| Phones | A: no auto cycle at all (the demo would jump between tiles and shift the page); tap a tile to move the demo there, so no Pause is needed. B and D: cycle as on desktop, with Pause |
| Reduced motion | End frames only, no cycle, no Pause button; pointing still changes the caption and spotlight (checked: no demo ever runs) |
| Screen readers | Demos are `aria-hidden`; each demo button has a label with the demo sentence; the item lines and captions are real text |
| Keyboard | Tile headings are links; demos, group heads, items and cells are buttons; focus picks and plays |

## Files (sandbox only; delete after the pick)

`site/src/pages/options/capabilities.astro` · `site/src/components/options/caps-*.ts(x)` (data, motion, demos, parts,
a, b, d, sandbox) · `site/src/styles/options-caps.css`.

## Open questions for Karthi

1. A on the home page and B on `/capabilities`: agreed?
2. Should A's auto cycle run one round and stop (as built), or not cycle at all until someone points at a tile?
3. The 35 labels and the 7 three-word promises: any wording you want changed?
