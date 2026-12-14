# Research 13: how the UI itself should move in our DESIGNED videos (outside research)

**9 Dec 2026.** Outside research only (web pages, design-system tokens, library source code). Nothing in our code was
changed or run. Camera, cursor, motion blur, framing and export are already decided in `07-recording-style-outside.md`
and `09-video-plan.md` and are **not repeated** here. This file is about the components: messages, cards, menus,
toasts, edits, lists, the "lift", scene changes, timing, and how to render Motion/React frame by frame.

**Tags**
- **[source]** fact from the linked page or code.
- **[our suggestion]** a starting number we propose; no source gives it. Every number is a setting.
- **[uncertain]** sources disagree or we could not confirm; test first.

**Honest gap:** Linear, Stripe, Arc, Raycast, Vercel, Notion, Loom, Superhuman and Apple publish **no** numbers for
how their launch films animate UI. No breakdown with values was found. So the numbers below come from design-system
tokens (Material, Fluent, Carbon, Apple), motion designers' writing (Emil Kowalski, Jakub Krehel, Rauno Freiberg) and
library source code (Motion, Sonner). Product-video rules come from one practitioner guide plus our own reasoning.

---

## 0. Ground rules from the sources (read this first)

| Rule | Source |
|---|---|
| In-app UI motion stays **under 300 ms**; "a 180 ms dropdown feels more responsive than a 400 ms one". **Marketing/explanatory motion "can be longer"**. | [Emil: You don't need animations](https://emilkowal.ski/ui/you-dont-need-animations), [Emil skill file](https://tessl.io/registry/skills/github/emilkowalski/skill/emil-design-eng) |
| Enter = ease-out. **Never ease-in** for things appearing. Strong ease-out `cubic-bezier(0.23, 1, 0.32, 1)`; in-out `cubic-bezier(0.77, 0, 0.175, 1)`; drawer `cubic-bezier(0.32, 0.72, 0, 1)`. | [Emil skill file](https://tessl.io/registry/skills/github/emilkowalski/skill/emil-design-eng) |
| Never scale from 0: start at **0.9+** (example 0.93-0.95). Button press **0.97** (range 0.95-0.98). | [Emil: 7 practical tips](https://emilkowal.ski/ui/7-practical-animation-tips) |
| Popovers grow **from their trigger** (transform-origin), modals from the center. | same |
| Only animate `transform`, `opacity` (and `filter`). Blur **under 20 px**. Bounce only 0.1-0.3 and "avoid bounce in most UI". | [Emil skill file](https://tessl.io/registry/skills/github/emilkowalski/skill/emil-design-eng) |
| Apple: springs have **duration + bounce**. Bounce 0 = "great general purpose spring"; 0.15 = brisk, not bouncy; 0.3 = noticeably bouncy; **be cautious above 0.4**. Pick the duration first, then bounce. | [WWDC23 Animate with springs](https://developer.apple.com/videos/play/wwdc2023/10158/) |
| Material: enter 225 ms, exit 195 ms (exit shorter, needs less attention); over 400 ms feels slow in-app; bigger distance = longer. | [Material 1 duration](https://m1.material.io/motion/duration-easing.html) |
| Material 3 tokens: standard `cubic-bezier(0.2, 0, 0, 1)`, emphasized decelerate `(0.05, 0.7, 0.1, 1)`, emphasized accelerate `(0.3, 0, 0.8, 0.15)`; durations 50-1000 ms; springs: spatial damping ratio **0.9** (stiffness fast 1400 / default 700 / slow 300), effects ratio **1.0** (3800 / 1600 / 800). | [Material Motion tokens](https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md) |
| Fluent 2 (Teams' own design system): durations 50/100/150/200/250/300/400/500 ms; `curveDecelerateMax (0.1, 0.9, 0.2, 1)`, `curveDecelerateMid (0, 0, 0, 1)`, `curveEasyEase (0.33, 0, 0.67, 1)`, `curveAccelerateMid (1, 0, 1, 1)`. Top-level page change = "quick fade"; stagger with short offsets, larger gaps first then shorter. | [Fluent curves](https://github.com/microsoft/fluentui/blob/master/packages/tokens/src/global/curves.ts), [Fluent durations](https://github.com/microsoft/fluentui/blob/master/packages/tokens/src/global/durations.ts), [Fluent 2 motion](https://fluent2.microsoft.design/motion) |
| IBM Carbon: **productive** motion (buttons, dropdowns) 70-150 ms vs **expressive** (page open, alerts, "occasional, important moments") 240-400 ms; background dimming 700 ms. Curves: productive entrance `(0, 0, 0.38, 0.9)`, expressive entrance `(0, 0, 0.3, 1)`. | [Carbon motion](https://carbondesignsystem.com/elements/motion/overview/) |
| Product-video practice: one focus at a time, others calm; overlap moves so it flows; dim or blur the background to focus a card; glow or subtle zoom instead of arrows; readable text "at least a couple of seconds". | [UI animation for app promo videos](https://vaghelabhavesh.com/blog/ui-animation-for-app-promo-videos.html) |
| Spatial consistency: show where things come from; motion keeps "momentum"; high-frequency actions need little or no motion. | [Rauno: Invisible details of interaction design](https://rauno.me/craft/interaction-design) |

**What this means for video [our suggestion]:** the viewer is passive and sees the UI magnified (1.5x camera), so use
the **upper end** of in-app ranges: about **1.2-1.5x in-app durations** for UI parts (Carbon's "expressive" end),
still no bounce on normal UI, and one earned accent (the success tick) at most. Real clicks stay snappy (press 120 ms)
because the viewer must believe it is a real app.

### Motion (motion.dev) facts we rely on

| Fact | Source |
|---|---|
| Spring options: `visualDuration` (s, time to visually reach target), `bounce` (default 0.25 in docs; -1 to 1; 0 = critically damped, negative = no overshoot, flatter). Physics options (`stiffness`, `damping`, `mass`) override time options. | [Motion spring docs](https://motion.dev/docs/spring) |
| Code: `bounce` maps to damping ratio = **1 - bounce**; `stiffness = (2π / (1.2 × visualDuration))²`; `damping = 2 × ratio × √stiffness` (mass 1). | [motion-dom spring.ts](https://github.com/motiondivision/motion/blob/main/packages/motion-dom/src/animation/generators/spring.ts) |
| **Motion's defaults if you set no transition:** `x`, `y`, `rotate` use spring **stiffness 500 / damping 25** (damping ratio about 0.56, our calculation: **~12 % overshoot**); `scale` uses stiffness 550 / damping 30 (~7 % overshoot) unless going to 0; opacity and colors use a 0.3 s tween `ease [0.25, 0.1, 0.35, 1]`. So **always set transitions explicitly**, or every motion element wobbles. | [motion-dom default-transitions.ts](https://github.com/motiondivision/motion/blob/main/packages/motion-dom/src/animation/utils/default-transitions.ts) |
| Stagger: `delayChildren: stagger(0.1)`, `from: "last" / "center"`, grids. | [Motion transitions](https://motion.dev/docs/react-transitions) |
| `spring` can be sampled as a pure function: `spring({ keyframes: [0, 100] }).next(10)` gives the value at 10 ms. Also `cubicBezier`, `mix`, `transform` helpers. | [Motion spring](https://motion.dev/docs/spring), [Easing functions](https://motion.dev/docs/easing-functions), [mix](https://motion.dev/docs/mix), [transform](https://motion.dev/docs/transform) |

**Useful translations (our calculation from the formula above):**

| Known spring | Motion equivalent |
|---|---|
| Material 3 default spatial (700, ratio 0.9) | `visualDuration ≈ 0.20, bounce 0.1` |
| Material 3 slow spatial (300, ratio 0.9) | `visualDuration ≈ 0.30, bounce 0.1` |
| Cap camera (tension 200, friction 40, mass 2.25; ratio ≈ 0.94) | `visualDuration ≈ 0.55, bounce ≈ 0.06` (matches 07) |

Bounce 0.1 (ratio 0.9) has about 0.2 % overshoot, invisible; so **"bounce 0 to 0.1" both read as "no bounce"**.

---

## 1. Chat messages, typing indicator, typing text

| Move | Recommended values | Basis |
|---|---|---|
| **Message from someone else / from Max** | Bubble: opacity 0 → 1 over 200 ms ease-out; y +12 px → 0 and scale 0.98 → 1, spring `visualDuration 0.35, bounce 0`; origin **bottom-left** (incoming side). Messages above slide up by the new bubble's height **with the same spring, same start frame** (one movement, not two). | Emil scale 0.95+, ease-out; Rauno spatial origin; [our suggestion] values |
| **Own message sent** (Rachitaa) | Composer text fades out 120 ms; bubble appears in the list from the composer side, origin **bottom-right**, y +16 px → 0, same spring. "Sent" state on the bubble (small tick) 300 ms later. | [our suggestion] |
| **Max's reply streaming** | Only if the truth sheet says Max streams in Teams; otherwise the message arrives **whole** (honest). If streamed: reveal **by word**, 30-40 ms per word, each word opacity 0 → 1 in 150 ms (no per-letter). | [our suggestion]; Jakub splits titles into words ([details](https://jakub.kr/writing/details-that-make-interfaces-feel-better)) |
| **Typing indicator** ("Max is typing...") | Enter: fade 150 ms. Three dots, each cycles opacity 0.35 ↔ 1 (or y 0 ↔ -3 px), period **1.0-1.2 s**, phase offset **140-180 ms** between dots, ease-in-out sine. Show **0.8-1.5 s** in video (real wait would bore). Exit: crossfade (indicator 120 ms out while the message enters in the same spot). | Apple publishes no numbers; open-source replicas (e.g. [TypingIndicator](https://www.github.com/nathantannar4/TypingIndicator)) each pick their own, around 100-200 ms offsets [uncertain]. Values [our suggestion] |
| **Typing text in the composer** | Real people type about **4.3 characters/s** (52 wpm, 168,000 people). On video use **14-18 chars/s** (55-70 ms per char), **±30 % jitter**, extra pause **150-250 ms** after a comma/period and **before an @mention**, 300-400 ms think-pause before the first key. Long text: type the first 3-6 words, then the rest appears in one 150 ms fade. Text must not reflow: reserve the full width (hide untyped characters) when possible. | [Dhakal et al., 136M keystrokes](https://userinterfaces.aalto.fi/136Mkeystrokes/), [Aalto news (52 wpm)](https://aalto.fi/en/news/the-traits-of-fast-typists-discovered-by-analysing-136-million-keystrokes); slice vs hidden chars debate ([Remotion rules](https://docs.creem.io/.cursor/skills/remotion-best-practices/rules/text-animations), [community skill](https://skillselion.com/skills/norahe0304-art/remotion-video-skill/remotion-beautiful-videos)); speed [our suggestion], extends 07 |
| **Caret** | **Draw our own caret** (Playwright screenshots hide the real one by default: `caret: "hide"`). Solid while typing; blink **530 ms on / 530 ms off** when idle (Windows default). | [Playwright page.screenshot](https://playwright.dev/docs/api/class-page#page-screenshot), [Mozilla bug: Windows 530 ms](https://bugzilla.mozilla.org/show_bug.cgi?id=1518196) |
| **@mention popup** | Opens when "@Ma" is typed: scale 0.97 → 1 + opacity, **origin at the caret**, 150-180 ms ease-out; chosen name turns into a chip (background tint 150 ms). | Emil tooltip 125 ms / scale 0.97, origin-aware |

---

## 2. Cards: pop-in, update in place, press, success

| Move | Recommended values | Basis |
|---|---|---|
| **Card pop-in** (rich card as Max's message) | Whole card: opacity 0 → 1 in 180 ms ease-out; scale **0.96 → 1** + y 8 px → 0, spring `visualDuration 0.4, bounce 0`; origin bottom-left (it is a message). Inside: up to **3-4 groups** (title, body, buttons) stagger **50-60 ms**, each opacity + y 4 px, 250 ms ease-out `(0.23, 1, 0.32, 1)`. | Emil scale 0.95, stagger 30-80 ms; [our suggestion] |
| **Update in place** (pending → approved → sending → sent) | The card **stays still**; only the status area changes. Status chip: crossfade 200 ms with **2 px blur** on the outgoing/incoming text (Emil's blur trick); chip width follows with spring `visualDuration 0.3, bounce 0`; color tint 250 ms. Buttons row: buttons fade out 150 ms, then the row collapses 250 ms (standard curve), replaced by "Approved by Rachitaa · 14:22" (opacity + y 4 px, 200 ms). | [Emil 7 tips (blur 2 px)](https://emilkowal.ski/ui/7-practical-animation-tips); [our suggestion] |
| **State holds** | Each state readable: **≥ 1.2 s**, or 1 s + characters of the status line / 15 (07 rule). "Sending..." at least **0.6 s** even if fake-instant. | 07 reading rule; [our suggestion] |
| **Button press** | Cursor arrives and **rests 200-300 ms**, then press: scale **0.97**, background 6-8 % darker, **120 ms** ease-out; release: spring back `visualDuration 0.2, bounce 0`. Same frame as the cursor's own click shrink (07: 0.8x in 130 ms) and ripple. | Emil 0.97 / 100-160 ms; Carbon fast-01 70 ms; 07 cursor |
| **Success tick / "Sent"** | Circle: scale 0.85 → 1 + opacity, 160 ms; check mark **draws** (pathLength 0 → 1) 250-300 ms ease-out, starting 80 ms after the circle. This is the **one** place a small bounce is allowed: `bounce 0.15-0.2` on the circle. Label "Sent" fades in 200 ms after the tick ends. | Apple bounce 0.15 "brisk"; Emil bounce 0.1-0.3 when used; [our suggestion] |

---

## 3. Popups, dialogs, menus, toasts, notifications

| Move | Recommended values | Basis |
|---|---|---|
| **Menu / popover / dropdown** | Open: scale **0.96-0.97 → 1** + opacity 0 → 1, **origin at the trigger**, 180-220 ms ease-out `(0.23, 1, 0.32, 1)` (in-app 150-250 ms; video upper end). Close: opacity only, 120-150 ms. Hover moves between items: **no animation** (highlight jumps). | [Emil skill](https://tessl.io/registry/skills/github/emilkowalski/skill/emil-design-eng), [Emil 7 tips](https://emilkowal.ski/ui/7-practical-animation-tips) |
| **Dialog / modal** | Open: scale 0.96 → 1 + opacity, **origin center**, 250-300 ms; or spring `visualDuration 0.35, bounce 0`. Close: 180-200 ms, opacity + scale 0.98. **Backdrop:** dim 0 → 30-40 % black (or our ink color), 300-400 ms; enters with the dialog, leaves after it. | Emil modals 200-500 ms, center origin; Material enter 225 / exit 195; Carbon dimming up to 700 ms |
| **Toast** | Sonner: enters `translateY(100%) → 0`, **400 ms `ease`**; auto-dismiss 4 s in-app; stacked toasts: offset -14 px and scale -0.05 per step. In video: hold by the reading rule (usually 2-3 s), exit 200 ms opacity + y 8 px. | [Emil: Building a toast](https://emilkowal.ski/ui/building-a-toast-component) |
| **Notification / activity item** (Teams-style corner toast, unread badge) | Corner toast: from its corner, x 24 px → 0 + opacity, 300 ms emphasized decelerate `(0.05, 0.7, 0.1, 1)`. Badge: scale **0.5 → 1** (never from 0), spring `visualDuration 0.25, bounce 0.15`; count change = digit roll (section 4). | Material tokens; Emil "never from 0"; [our suggestion] |
| **Exit is quieter than enter** | Exits are shorter and simpler (fade, small move). | [Jakub](https://jakub.kr/writing/details-that-make-interfaces-feel-better), Material 1 |

---

## 4. Inline edit, lists, counters, progress

| Move | Recommended values | Basis |
|---|---|---|
| **Strike-through** (e.g. "~~not confirmed yet~~" in the lift image) | Line draws left → right (scaleX 0 → 1, origin left) **300 ms** ease-in-out `(0.77, 0, 0.175, 1)`; at the same time text color goes to muted/red and a soft red highlight fades in (200 ms). Then hold ≥ 0.8 s before removing. | [our suggestion]; Emil in-out curve |
| **Text replace** | Old text: strike, hold, then collapses (width → 0, 250 ms, standard curve) with opacity. New text: typed at the composer speed (section 1) **or** fades in per word (opacity + 2 px blur → 0, 200 ms). Grow the inserted span's width ourselves so the rest of the line slides, never jumps. Prefer edits at the **end of a line** (less reflow). | [our suggestion] |
| **Highlight** (draw the eye to a fact) | Marker sweep: background scaleX 0 → 1 from left, 350 ms ease-out, ~25 % opacity of the track color; fades away after the hold (400 ms). Use instead of arrows. | "Soft glow or subtle zoom, not a flashing arrow" ([promo video guide](https://vaghelabhavesh.com/blog/ui-animation-for-app-promo-videos.html)) |
| **List items stagger** | Each item: opacity + y 8 px, 300 ms ease-out; gap **40-60 ms**; animate at most **~6 items**, the rest appear together with the last. Option (Fluent): first gaps larger, then shorter. | Emil 30-80 ms; [Fluent 2](https://fluent2.microsoft.design/motion) |
| **Counters** | Always `font-variant-numeric: tabular-nums`. Small change (3 → 4): digit roll, old digit y 0 → -100 % + fade, new from +100 %, **300 ms** ease-out. Big count-up (e.g. cost): 600-900 ms ease-out, stop on the exact final value and hold. | [Jakub (tabular nums)](https://jakub.kr/writing/details-that-make-interfaces-feel-better); NumberFlow examples use 750 ms transform / 350 ms opacity ([NumberFlow](https://number-flow.barvian.me/)) |
| **Progress / status line** | Steps ("Reading the call... Writing summary... Done"): each step shown **≥ 0.7-0.9 s**; text swaps with crossfade 200 ms + 2 px blur; check icon as in section 2. Bars: linear only for truly constant progress, else ease-in-out; spinner 0.8-1 s per turn, linear. | Emil: linear only for constant motion; [our suggestion] |

---

## 5. The "lift" moment

Goal (image `pictures/designed-look-d-lift.png`): the key card rises out of the app, floats big with a deep
shadow, the app blurs behind, the cursor acts on the card, the card settles back.

| Part | Recommended values | Basis |
|---|---|---|
| **When** | Only after the camera has **settled** on the card (camera and lift never start together). One lift per clip, maximum two. | [our suggestion], one focus rule |
| **Card rise** | Scale so the card's visual width becomes about **60-70 % of the frame** (typically **1.06-1.15x** on top of the 1.5x camera); y -8 to -16 px; spring **`visualDuration 0.6, bounce 0`** (same family as the camera, 07). | 07 camera spring; [our suggestion] |
| **Shadow** | From the card's normal level-1 shadow to a **deep layered shadow**: 4-5 layers, each doubling offset and blur (e.g. 1/2/2 → 16/32/32 px), low opacity each, **tinted** with the background hue (not grey black), light from above. **Animate the opacity of a pre-made shadow layer**, not the `box-shadow` value. | [Josh Comeau: Designing shadows](https://www.joshwcomeau.com/css/designing-shadows) (higher = bigger offset + blur, lower opacity; layered; tinted; don't animate layered shadows) |
| **App behind** | `filter: blur` 0 → **8-12 px** (under Emil's 20 px limit), dim/brightness 1 → 0.9 (or a 15-25 % ink overlay), scale 1 → **0.98** (pushed back). 500-600 ms ease-out, starting **0-80 ms after** the card. Use `filter` on the app layer, not `backdrop-filter` [uncertain: both should work offline; `filter` is simpler]. | Emil blur < 20 px; promo guide "dim or blur the background" |
| **Tilt** | Perspective **1200-1600 px**. While rising: rotateX **2-3°** (top edge away) easing to **0-1°** at rest; optional rotateZ ≤ **0.5-1°** (the image shows about 1°). Never more than 3°: text must stay crisp and readable. For reference, Motion's interactive tilt demo uses up to 15° and 500-1000 px perspective, far too strong for reading. | [Motion 3D transforms](https://motion.dev/docs/3d-transforms); "overusing glows, parallax and 3D tilts" looks cheap ([promo guide](https://vaghelabhavesh.com/blog/ui-animation-for-app-promo-videos.html)) |
| **While lifted** | Only the card's inner motion (press, status, strike) and the cursor move. No idle "floating" bob (reads as AI-made); if used at all, ≤ 2 px over 4-6 s. | [our suggestion] |
| **Settle back** | Reverse at about **0.8x** the rise time (spring `visualDuration 0.5, bounce 0`), shadow fades first, app unblurs with it. The card lands **in its new state** (e.g. "Sent"), which shows continuity. Or end the clip on the lifted card and go to the end card. | Material: exits shorter; [our suggestion] |

---

## 6. Scene transitions and holding times

| Topic | Recommended values | Basis |
|---|---|---|
| **Same app, different place** | No cut: the camera pans (07). | 07 |
| **Different screen** (chat → email preview → calendar) | **Fade-through**: outgoing fades out (100 ms in-app, **150 ms** in video), then incoming fades in and scales **0.92 → 1** (200 ms in-app, **300 ms** in video). Fluent: top-level change = "quick fade". | [Material fade-through](https://blog.stylingandroid.com/material-motion-fade-through/), [Fluent 2](https://fluent2.microsoft.design/motion) |
| **Object becomes another** (card → sent email) | Container transform (shared element): the card's box morphs to the new box, content crossfades in the middle third, **400-500 ms**, emphasized curve. Morphing beats cutting for continuity. | Material container transform; [open-design: morph instead of cut](https://open-design.ai/blog/product-launch-video-storytelling/) |
| **Time jump** ("next morning") | Cross-dissolve 300-400 ms + caption. No wipes, spins, page curls or 3D flips. | [our suggestion] |
| **Reading speed** | Adults read **238 words/min** silent non-fiction (about 4 words/s). Subtitles: max **17-20 chars/s**, minimum **5/6 s** on screen (in 07). | [Brysbaert 2019](https://www.Gwern.net/doc/psychology/linguistics/2019-brysbaert.pdf), 07 |
| **Hold rule** | Hold = **1 s + key characters / 15**, at least 1.5 s; count only the **key line** the caption points at (a whole card is too much to read in a 6-20 s clip). Add **0.5 s** "find it" time after the camera settles before the next change in that area. Final state: hold **≥ 2 s** before the end card. | 07 rule; [our suggestion] |
| **Rhythm** | A visible change every **1-3 s**; never two text changes in the same spot within **1.2 s**. | [promo tips](https://www.aicoursify.com/blog/creating-engaging-animations-for-explanations) (1-3 s), [our suggestion] |

---

## 7. Choreography rules

1. **One focus at a time.** Everything else is still. ([promo guide](https://vaghelabhavesh.com/blog/ui-animation-for-app-promo-videos.html))
2. **Camera first, then UI.** The camera finishes (settles) **≥ 150 ms before** the click or the UI change it points at;
   UI never starts mid camera move. (Differs from Cap's "zoom starts 300 ms before the click" in 07: Cap reacts to a
   real recording; we design every frame, so we can keep them apart.) [our suggestion]
3. **Overlap a little, not a lot.** The next step starts when the previous one is about **70-80 % done**
   (flows, but each step is still readable). Never more than **2-3 things moving** at once, and those 2-3 belong to
   one group (e.g. card + its shadow + background blur).
4. **Cause before effect.** Cursor rest → press → result. Leave 100-200 ms between the press and the result.
5. **Origin = logic.** Replies come from the bottom of the chat, menus from their trigger, toasts from their corner,
   the lifted card rises from its own slot. ([Rauno](https://rauno.me/craft/interaction-design))
6. **Enter slower than exit**, about 0.8x for exits. (Material)
7. **Same move = same token** in all 31 clips (one motion kit, below). Consistency reads as quality.
8. **Captions change between actions**, when the camera is still, never during a lift or a pan.
9. **Motion blur only on the camera** (07), never on UI parts.
10. **Different speeds for different sizes**: small parts fast (120-250 ms), cards medium (350-450 ms), big moves
    (lift, camera) slow (550-700 ms). "Everything moving at the same speed" looks cheap. (Carbon, Material, promo guide)

---

## 8. What makes it look cheap or AI-made (don'ts)

| Don't | Why / source |
|---|---|
| Bounce/overshoot on everything (incl. Motion's **default** springs for x/y/scale) | Apple: cautious above 0.4, bounce 0 as default; Emil: avoid bounce in most UI; Motion defaults overshoot ~7-12 % (source code above) |
| Scale from 0, or big "zoom pop" entrances | Emil: start at 0.9+ |
| Everything moving at once, or at the same speed | promo guide |
| Text that leaves before it can be read; too-fast pacing | promo guide; reading rule |
| Linear easing on movement (robotic) | promo guide, Emil |
| Ease-in on entrances (feels sluggish) | Emil |
| Center-origin popovers | Emil |
| Heavy 3D tilts, parallax, glows, lens flares, gradient sweeps, shimmer on text | promo guide ("overusing glows, parallax and 3D tilts") |
| Idle floating/bobbing, pulsing buttons, confetti | [our suggestion]: reads as template motion |
| Fake speed: typing at 60+ chars/s, instant "AI" answers with sparkles | [our suggestion]; honesty rule in 09 |
| Showing features Max doesn't have | promo guide: "animations that suggest features the app doesn't have"; 09 truth sheet |
| Tiny text animating (unreadable on a phone) | promo guide |
| Blur over 20 px, or blur on text the viewer must read | Emil |
| Animating `box-shadow` stacks, width/height/padding (jank, reflow jumps) | Emil, Josh Comeau |
| Different curves for the same move across clips | consistency (Fluent, Material tokens) |

---

## 9. Rendering Motion/React frame by frame, deterministically

### 9.1 Facts

| Fact | Source |
|---|---|
| Playwright's clock fakes `Date`, `setTimeout`, `setInterval`, `requestAnimationFrame`, `requestIdleCallback`, `performance`, `Event.timeStamp`; `install()` must come **before any other clock call**; `pauseAt`, `runFor(ms)` fires timers and animation frames. | [Playwright clock](https://playwright.dev/docs/clock) |
| It does **not** control CSS animations, CSS transitions or WAAPI (they run on the browser's own animation clock). | 07; [Playwright clock](https://playwright.dev/docs/clock) lists no CSS; [uncertain: secondary blog says the same](https://qaskills.sh/blog/playwright-page-clock-waitfortimeout-reference) |
| Known bug: after `fastForward()`, some rAF callbacks don't run for the skipped time (Playwright 1.55.1). | [Playwright issue #37635](https://github.com/microsoft/playwright/issues/37635) |
| **Motion hands `opacity`, `transform`, `filter`, `clipPath` to WAAPI** (browser clock) when it can. So `motion.div animate={...}` is **not** frozen by Playwright's clock. | [accelerated-values.ts](https://github.com/motiondivision/motion/blob/main/packages/motion-dom/src/animation/waapi/utils/accelerated-values.ts) |
| Motion **14.6.0 (22 Oct 2026)** added `processFrame(t)` ("manually process the frameloop at t") and `stepFrames` (tests). With **`MotionGlobalConfig.useManualTiming = true`** (set **before** animations start), Motion runs those values in JS instead of WAAPI, except `motion/mini`, view transitions, optimized appear, and browser-only colors like `oklch()`. Not on motion.dev docs; changelog: "Undocumented APIs should be considered internal and may change." Current version 15.0.2. | [CHANGELOG](https://github.com/motiondivision/motion/blob/main/CHANGELOG.md), [process-frame.ts](https://github.com/motiondivision/motion/blob/main/packages/motion-dom/src/frameloop/process-frame.ts), [waapi.ts](https://github.com/motiondivision/motion/blob/main/packages/motion-dom/src/animation/waapi/supports/waapi.ts), [PR #3960](https://github.com/motiondivision/motion/pull/3960) |
| `document.getAnimations()` returns CSS animations, CSS transitions and Web Animations; `Animation.currentTime` (ms) can be set "whether running or paused". | [MDN getAnimations](https://developer.mozilla.org/en-US/docs/Web/API/Document/getAnimations), [MDN currentTime](https://developer.mozilla.org/en-US/docs/Web/API/Animation/currentTime) |
| CDP `Animation.setPlaybackRate` (whole page timeline), `seekAnimations`, `setPaused` (experimental). | [CDP Animation.pdl](https://github.com/ChromeDevTools/devtools-protocol/blob/master/pdl/domains/Animation.pdl) |
| Remotion's rule: **every** animation must be driven by the current frame; libraries on their own clock have no integration. HyperFrames: "seek, don't play"; `window.__hf.seek(t)`; quantize `Math.round(t × fps) / fps`; **no `Date.now()`, no unseeded `Math.random()`, no network** in composition code; fonts embedded; `Page.captureScreenshot` can race the renderer (missing text) on Windows/macOS. | [Remotion third-party](https://www.remotion.dev/docs/third-party), [HeyGen HyperFrames](https://www.heygen.com/research/html-to-video) |
| Playwright `page.screenshot`: `animations: "disabled"` stops CSS animations/transitions/WAAPI (default `"allow"`); `caret` default `"hide"`; `scale` default `"device"`. | [Playwright page.screenshot](https://playwright.dev/docs/api/class-page#page-screenshot) |

### 9.2 Recommended technique [our suggestion, built on the facts above]

**Main: "time is an input" (Remotion/HyperFrames style), Motion used as a math library.**
1. The player page exposes `window.seek(ms)` and `window.duration`. A clip = a list of cues
   (`{ id, start, kind: "spring" | "tween", from, to, visualDuration, bounce | ease }`) from the motion kit.
2. Every animated style is a **pure function of `t`**: for springs, sample Motion's documented
   `spring({ keyframes: [0, 1], visualDuration, bounce }).next(t - start).value` (create each generator once per cue);
   for tweens, `cubicBezier(...)` + `mix`/`transform`. Write results into `style` (React state `t`, committed with
   `flushSync`) or into motion values with `.set()` (no animation engine involved).
3. **Ban clocks in clip code:** no `animate` / `transition` / `whileHover` props, no `AnimatePresence` exit timing, no
   `layout` FLIP (it measures the DOM and runs on Motion's loop): compute positions and heights ourselves. Global CSS
   in render mode: `*, *::before, *::after { transition: none !important; animation: none !important; }`.
   No `Date.now()`, `Math.random()` (use a seeded random for typing jitter), no fetches.
4. Frame loop (Node + Playwright): for frame `i`, `t = i × 1000 / 60`; `await page.evaluate(t => window.seek(t), t)`;
   inside `seek`, after commit, wait two real `requestAnimationFrame`s (do **not** install the fake clock in this mode,
   so rAF still paints) to avoid the screenshot-before-paint race; then `page.screenshot({ type: "png", animations:
   "allow", caret: "hide" })` and pipe to ffmpeg (07).
5. **Start-up readiness:** self-host and preload fonts (`document.fonts.ready` once before frame 0), `await img.decode()`
   for every image, warm up by seeking to frame 0 twice.
6. **Parallel:** because each frame depends only on `t`, split the frame range over 2-4 pages/workers (light mode,
   per our test rules) and concatenate.
7. **Motion blur (camera only, 07):** render sub-frames `seek(t + k × shutter / n)` and average them (ffmpeg `tmix`
   or in Node).
8. **Determinism test:** render a clip twice (or one frame range on two workers) and compare SHA-256 of each PNG;
   must be identical. Every clip passes this before export.

**Fallback (only if we want Motion's own components, e.g. a prebuilt animated part):** pin Motion ≥ 14.6, set
`MotionGlobalConfig.useManualTiming = true` before the app mounts, and call `processFrame(t)` per frame (it sets the
frame data, `time.set`, and runs every frame step). Risks: undocumented API; WAAPI exceptions listed above; jobs
scheduled inside a frame wait for the next one. Needs a small test before we rely on it. [uncertain]

**Safety net for stray CSS/WAAPI animations** (third-party widgets): before each screenshot run
`document.getAnimations().forEach(a => { a.pause(); a.currentTime = t - a.startOffsetWeKnow; })`, or CDP
`Animation.setPlaybackRate(0)` + `seekAnimations`. Better: avoid such widgets.

**Known pitfalls:**
- Playwright clock + rAF: `fastForward` can skip rAF callbacks (issue #37635); `waitForFunction` polls via rAF by
  default and can hang when frames don't tick (HyperFrames note). Hence: no fake clock in the pure-time mode.
- `will-change: transform` / layer promotion can rasterize text at the starting scale and then stretch it, so scaled-up
  text (the lift) looks soft [uncertain: test]. Offline rendering needs no `will-change`; leave it off.
- Same Chrome build, same machine type, same fonts for every render (GPU and font differences change pixels).
- Screenshots hide the caret by default: draw our own (section 1).
- `animations: "disabled"` would jump finite CSS animations to their end: keep the default `"allow"`.
- Colors: keep animated colors in hex/rgb, not `oklch()` (Motion cannot run those in JS under manual timing).

---

## Recommended motion kit (starting defaults, all settings)

Distances are CSS px at the composition's 1x scale (before the 1.5x camera). "Spring" = Motion
`{ type: "spring", visualDuration, bounce }`. Curves: **out** = `(0.23, 1, 0.32, 1)`, **in-out** =
`(0.77, 0, 0.175, 1)`, **std** = `(0.2, 0, 0, 1)`, **decel** = `(0.05, 0.7, 0.1, 1)`.

| Move | Duration / spring | Easing | Notes |
|---|---|---|---|
| message.in (other / Max) | spring 0.35 s, bounce 0; opacity 200 ms | out | y +12 → 0, scale 0.98 → 1, origin bottom-left; list shifts up on the same spring |
| message.out (own, sent) | spring 0.35 s, bounce 0 | out | y +16 → 0, origin bottom-right; composer text fades 120 ms |
| message.stream (if real) | 30-40 ms / word, 150 ms fade each | out | words, never letters |
| typing.dots | cycle 1.1 s, offset 160 ms | sine in-out | opacity 0.35 ↔ 1; shown 0.8-1.5 s; crossfade 120 ms into the message |
| type.text | 14-18 chars/s, ±30 % jitter (seeded) | - | +150-250 ms after punctuation / before @; own caret, blink 530 ms when idle |
| mention.popup | 160 ms in / 120 ms out | out | scale 0.97 → 1, origin at caret |
| card.in | spring 0.4 s, bounce 0; opacity 180 ms | out | scale 0.96 → 1, y +8; inner groups stagger 55 ms (max 4) |
| card.status | 200 ms crossfade; width spring 0.3 s | out | 2 px blur on swapping text; hold each state ≥ 1.2 s |
| card.buttons.collapse | 150 ms fade, then 250 ms height | std | replaced by "Approved by ..." line, 200 ms |
| button.press | 120 ms down; spring 0.2 s back | out | scale 0.97, bg 6-8 % darker; cursor rests 200-300 ms first; synced with cursor click (07) |
| success.tick | circle 160 ms (spring bounce 0.15); check draw 280 ms | out | only allowed bounce in the kit |
| menu.open / close | 200 ms / 130 ms | out / opacity only | scale 0.97 → 1, origin at trigger |
| dialog.open / close | 280 ms (or spring 0.35, bounce 0) / 190 ms | out / std | scale 0.96 → 1, origin center |
| backdrop.dim | 350 ms in, 250 ms out | std | 30-40 % ink |
| toast.in / out | 400 ms / 200 ms | `ease` / std | from its edge, y 100 % → 0; hold by reading rule |
| notification.in | 300 ms | decel | x 24 → 0 from its corner |
| badge.in | spring 0.25 s, bounce 0.15 | - | scale 0.5 → 1, never from 0 |
| strike.draw | 300 ms | in-out | scaleX 0 → 1 from left + red tint 200 ms; hold ≥ 0.8 s |
| text.replace | collapse 250 ms; new words 200 ms each | std / out | 2 px blur → 0; grow the span width, no jumps |
| highlight.sweep | 350 ms in, 400 ms out | out | ~25 % track color, from left |
| list.stagger | 300 ms each, gap 50 ms | out | opacity + y 8; max ~6 animated |
| counter.roll / countup | 300 ms / 600-900 ms | out | tabular numbers; land exactly on the final value |
| status.step | each step ≥ 0.8 s; swap 200 ms | out | spinner 0.9 s/turn linear |
| lift.up | spring 0.6 s, bounce 0 | - | to 60-70 % frame width (~1.06-1.15x), y -8 to -16, rotateX 3° → 0.5°, perspective 1400 px |
| lift.shadow | 450 ms opacity of a pre-made layered shadow | out | 5 layers, doubling offsets, tinted |
| lift.background | 550 ms, starts +50 ms | out | blur 0 → 10 px, scale 0.98, dim 20 % |
| lift.settle | spring 0.5 s, bounce 0 | - | shadow fades first; card lands in its new state |
| screen.fadeThrough | out 150 ms, in 300 ms | std / out | incoming scale 0.92 → 1 |
| screen.morph | 450 ms | decel | shared box morph, content crossfade in middle third |
| time.jump | 350 ms dissolve | std | with a caption |
| caption.in / out | (from 07) 450 ms / 275 ms | decel / std | fade + 10 px rise; only while the camera is still |
| hold.read | 1 s + key chars / 15 (min 1.5 s) | - | + 0.5 s after camera settles; final hold ≥ 2 s |
| gap.overlap | next starts at 70-80 % of previous | - | max 2-3 moving parts, one focus |
| camera ↔ UI | camera settles ≥ 150 ms before the UI acts | - | camera numbers stay as in 07 |
