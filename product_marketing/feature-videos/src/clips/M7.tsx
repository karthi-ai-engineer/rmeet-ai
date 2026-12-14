// HOLD (Karthi, 10 Dec 2026): this clip shows Step 14 (the summary after the call: Forget a part, short call + Make one
// anyway), which is built but uncommitted and not fully tested. It is built now, but RENDERED AND PUBLISHED ONLY AFTER
// STEP 14'S TESTS PASS. No full render, no --check before then.
//
// M7 · Your summary, your call · library · In the meeting (scripts v4, 10-video-scripts.md).
// You decide what the summary keeps: take back a line you said, and get a summary of a short call only if you want one.
//
// Truth (12-truth-sheet 3.11, 3.13, 3.15, §2 "summary short card", §4 row M7), checked in the code (read only):
// - max/teams/call_cards.py summary(): one card for everyone in the meeting chat: accent band "**Pricing weekly**" +
//   tag "AI summary" · "Wed 9 Dec · 14:00–14:20 · 3 people" · recap · ✅ Decided · 📌 Next steps (What / Who / By) ·
//   ❓ Still open · each row ends "14:03 ▸" · [Save decisions] (something decided, not saved) · [Forget a part]
//   (Action.ShowCard). Its card: "Remove one line from the call text. Only its speaker or the organizer can." (small,
//   subtle) · "Which line?" a compact choice set listing ONLY lines cited by an item, "{14:04} {Rachitaa}: {text}"
//   (≤ 80 chars), sorted by time · [Forget].
// - max/calls/summary_card.py _forget: the line's speaker or the organizer (others get "Only the speaker or the
//   organizer can remove this line."); max/memory/forget.py forget_call_line deletes the line everywhere it was copied
//   (call text, decision quotes said in it, task quotes from it, a note card); the card is drawn again: an item stays
//   while one of its cited lines is left.
// - The story (viewer review 16, eleventh: forgetting her own promise read as hiding work): she removes a private aside
//   that slipped into the call text, "Fine by me. Sorry, my kid's school called." The choice list holds ONLY lines cited
//   by an item, so the aside is a cited line: the AI cited her "Fine by me" for the decision, next to Prince's line.
//   Forgetting it changes on screen exactly this: the card is drawn again (the Forget panel and the opened "14:03 ▸"
//   close: a redrawn card starts with its toggles shut), and "14:03 ▸" now opens without her line (cited lines still
//   there ± summary_context_lines = 1: 14:02 Karthi, 14:03 Prince, then her 14:04 promise). The decision stays (Prince's
//   line still backs it); the saved decision quotes cites[0] = Prince's line (summary_card save), so its quote stays
//   too; no task came from her aside, so every next step and the recap are untouched.
// - call_cards.short(): "**Pricing weekly**" (small, subtle) · "This call was too short for a summary." · [Make one
//   anyway] (fewer than `summary_min_lines` = 6 people's lines, a setting; time does not count). Click (anyone from the
//   meeting) → "Being made by Rachitaa…" (no button) → a NEW summary card is posted below → the short card says "Made by
//   Rachitaa, see below." (step-14.md "Make one anyway").
// - Recaps, items and lines are AI / call words (expected). World: Pricing weekly, organizer Prince, people Prince,
//   Rachitaa, Karthi (world/facts.yaml k103, as M9). Times as M6: call 14:00–14:20, card 14:22.
//
// Changes from the script, with reasons:
// - About 23 s, not 14.5 s: real reading holds (the dropdown list, the reopened lines, the new summary), one more line
//   on who may remove a line (the panel's own rule, a real promise shown on screen), and "14:03 ▸" opened before and
//   after, so the viewer sees the aside and then sees it gone.
// - Caption 2 "Only you or the organizer can remove it." added (the panel's rule, lit while it is said).
// - The "Another day" chip shows the real next meeting day instead ("Wed 16 Dec, 14:08 · sped up", the weekly series,
//   the same meeting chat): the short card itself says why there is no summary. Scene 1 has no chip (its day is on the
//   card).
// - Shot B softens the card's top half (rack focus) while the panel and the list are read.
// - A marker (clip device, the track's orange) on the chosen line in the dropdown.
// - The summary cards are M6's (studio/ui/m6-summary.tsx), the card as M6 leaves it (decision saved, so only Forget a
//   part is left), with a recap that names no one and her aside in the decision's opened lines. The panel, its dropdown and the short
//   card are M7's own (studio/ui/m7-summary.tsx).
//
// Voice-over (tools/make_voice.py M7 -> M7.audio.json). Max narrates in first person, voice Kokoro `af_heart`,
// NARRATION_SPEED; nobody speaks in a call. Timed from the real lengths (speech in the files: say1 50-1710 · say2
// 110-3000 · say3 40-2250 · say4 100-2690 · say5 110-1200 ms); captions start with their line:
//   say1  T.SAY1  Max: "Said something you'd rather not keep?"               (14:03 ▸ opens: her aside in the lines)
//   say2  T.SAY2  Max: "Only you, or the organizer, can remove your line."   (the panel's rule lit; ends ≈ 5450, before
//                                                                              the list opens)
//   say3  T.SAY3  Max: "Remove it, and it's gone, for everyone."             ("re-MOVE" ≈ 200 ms in = the press, T.FORGET;
//                                                                              "gone" ≈ 14:03 ▸ reopened without it)
//   say4  T.SAY4  Max: "Only a few lines said? I skip the summary,"          (the short card; its line lit)
//   say5  T.SAY5  Max: "unless you want one."                               ("want" ≈ 550 ms in = the press, T.MAKE)
// Silence: the dropdown list (reading), the new summary landing (calm payoff). The end card is silent.
//
// Beats (ms): 0 the summary card, cursor on the decision's "14:03 ▸" · 600 it opens: 14:02 Karthi, 14:03 Prince, 14:03
// Rachitaa "Fine by me. Sorry, my kid's school called.", 14:04 Rachitaa · 2300 Forget a part → the panel opens · 2850
// camera on Next steps → panel · 4100 the rule lit · 7100 "Which line?" opens (upward), once line 2 has ended · 8350
// her aside picked (marker) · 9100 Forget · 9250 the card is drawn again (the panel and the opened lines close) · 9750
// camera out to the whole card · 10550 "14:03 ▸" again: her aside is gone, the decision and her promise stay · 12350
// time jump (fade through), Wed 16 Dec · 13250 "This call was too short for a summary." lit · 16350 Make one anyway ·
// 16500 "Being made by Rachitaa…" · 17000 camera down · 17900 the new summary card lands · 18350 "Made by Rachitaa,
// see below." · 20500 end card (silent) · 23100 end.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { Cursor, cursorAt, type Pt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, enter, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, speechOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./M7.audio.json";
import { AppWindow, DayLine, Msg, Swap, defocus, feedBox } from "../studio/ui";
import { SummaryCard, useSummaryLayout, type SumLine, type SummaryData, type SummaryState } from "../studio/ui/m6-summary";
import { M7ForgetPanel, M7Menu, M7ShortCard, m7Mark } from "../studio/ui/m7-summary";
import "./M7.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  SAY1: 250,                    // line 1 / caption 1 (speech ≈ 300-1960)
  TOG1: 600,                    // the decision's "14:03 ▸" pressed: its lines open (her aside among them)
  FAP: 2300,                    // Forget a part pressed: its panel opens under the buttons
  CAM_B: 2850,                  // camera on Next steps → the panel, once the panel is in (settles ≈ 3600)
  SAY2: 3950,                   // line 2 / caption 2 (speech ≈ 4060-6950)
  HL_RULE: 4100,                // the panel's rule lit ("Only its speaker or the organizer can.")
  CUR_SEL: 6350, SEL_OPEN: 7100,   // cursor to "Which line?"; the list opens (upward) once line 2 has ended (reading: silent)
  CUR_ITEM: 7600, PICK: 8350,   // cursor up to her aside (the hover jumps row to row); picked
  MARK: 8450,                   // marker on the chosen line
  CUR_FORGET: 8600,             // cursor to Forget
  SAY3: 8900,                   // line 3 / caption 3 (speech ≈ 8940-11150; "Remove" ≈ the press)
  FORGET: 9100,                 // Forget pressed (SAY3 + 200: the stressed "-move")
  REDRAW: 9250,                 // the card is drawn again: the panel and the opened lines close (400)
  CAM_C: 9750,                  // camera eases out to the whole card (settles ≈ 10650)
  CUR_TOG: 9900,                // cursor back to "14:03 ▸"
  TOG2: 10550,                  // pressed again: the lines open without her aside ("gone" in line 3)
  JUMP: 12350,                  // time.jump: the window fades through (out 150, in 300); the chip says Wed 16 Dec
  SAY4: 12950,                  // line 4 / caption 4 (speech ≈ 13050-15640)
  HL_SHORT: 13250,              // "This call was too short for a summary." lit
  CUR_MAKE: 15000,              // cursor to Make one anyway (rests 300 ms)
  SAY5: 15800,                  // line 5 / caption 5 (speech ≈ 15910-17000; "want" ≈ the press)
  MAKE: 16350,                  // Make one anyway pressed (SAY5 + 550: "want")
  STATUS: 16500,                // the button goes (150 + 250); "Being made by Rachitaa…" comes in
  CAM_E: 17000,                 // camera down, once line 5 has ended: the short card and the room below (settles ≈ 17750)
  NEW: 17900,                   // the new summary card lands under it (card.in)
  MADE: 18350,                  // the short card: "Made by Rachitaa, see below."
  END: 20500,                   // the new card read ~2.5 s
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)
const CUT = T.JUMP + KIT.fadeThrough.outMs;    // nothing shows: the camera cuts to scene 2 here

// ---------------------------------------------------------------- voice-over (M7.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "say1", at: T.SAY1 },   // "Said something you'd rather not keep?"
  { id: "say2", at: T.SAY2 },   // "Only you, or the organizer, can remove your line."
  { id: "say3", at: T.SAY3 },   // "Remove it, and it's gone, for everyone."
  { id: "say4", at: T.SAY4 },   // "Only a few lines said? I skip the summary,"
  { id: "say5", at: T.SAY5 },   // "unless you want one."
];
// lines never overlap (150 ms apart) and the list opens only after line 2 (checked once, at load)
LINES.forEach((l, i) => {
  const a = speechOf(V, l), next = LINES[i + 1];
  if (next && a.to + 150 > speechOf(V, next).from) console.error(`M7: line ${l.id} runs into ${next.id}`);
});
if (speechOf(V, LINES[1]).to + 100 > T.SEL_OPEN) console.error("M7: line 2 runs over the list (a reading hold)");

const CUES: Cue[] = [
  { text: "Said something you'd rather not keep?", from: T.SAY1, to: T.SAY2 },
  { text: "Only you or the organizer can remove it.", from: T.SAY2, to: T.SAY3 },
  { text: "Remove it. Gone for everyone.", from: T.SAY3, to: T.JUMP },
  { text: "Only a few lines? No summary…", from: T.SAY4, to: T.SAY5 },
  { text: "…unless you want one.", from: T.SAY5, to: T.END },
];

// ---------------------------------------------------------------- words (code texts; recap, items and lines = AI / call words)
// M6's card as M6 leaves it (decision saved, so only Forget a part is left). The decision cites Prince's line and her
// "Fine by me" (which carries the aside); its toggle opens the cited lines ± 1 (summary_context_lines).
const ASIDE = "Fine by me. Sorry, my kid's school called.";
const D0_BEFORE: SumLine[] = [
  { at: "14:02", who: "Karthi", text: "Do we move Northwind to the new price?" },
  { at: "14:03", who: "Prince", text: "We keep the old price for Northwind.", cited: true },
  { at: "14:03", who: "Rachitaa", text: ASIDE, cited: true },
  { at: "14:04", who: "Rachitaa", text: "I'll send Northwind the quote on Friday." },
];
/** After Forget: her line is gone from the call text; Prince's line still backs the decision, the next line moves up. */
const D0_AFTER: SumLine[] = [D0_BEFORE[0], D0_BEFORE[1], D0_BEFORE[3]];
const SUM1: SummaryData = {
  subject: "Pricing weekly",
  sub: "Wed 9 Dec · 14:00–14:20 · 3 people",
  recap: "The team went through the new price list and agreed who does what before the price change.",
  decided: [{ text: "Northwind keeps the old price.", at: "14:03", lines: D0_BEFORE }],
  steps: [
    { text: "Send Northwind the quote", who: "Rachitaa", by: "Fri 11 Dec", at: "14:04" },
    { text: "Update the price list slides", who: "Prince", by: "Mon 14 Dec", at: "14:09" },
  ],
  open: [{ text: "Who checks the new price list?", at: "14:12" }],
  saved: "Saved by Rachitaa at 14:23 (1 decision)",
  save: false,
  forget: true,
};
/** "Which line?": only lines cited by an item, by time ("{HH:MM} {name}: {text}"). */
const CHOICES = [
  "14:03 Prince: We keep the old price for Northwind.",
  `14:03 Rachitaa: ${ASIDE}`,
  "14:04 Rachitaa: I'll send Northwind the quote on Friday.",
  "14:09 Prince: I'll update the price list slides by Monday.",
  "14:12 Karthi: Who checks the new price list?",
];
const HERS = 1;
/** SUM1 with the panel part, for measuring (the live card passes the panel drawn at t) */
const SUM1_LAYOUT: SummaryData = { ...SUM1, panel: <M7ForgetPanel t={0} chosen={CHOICES[HERS]} /> };
/** The card drawn again after Forget: the same items, the decision's lines without her aside, the panel closed. */
const SUM1B: SummaryData = { ...SUM1, decided: [{ ...SUM1.decided[0], lines: D0_AFTER }] };
const SHORT_SUBJ = "Pricing weekly";
const SHORT_WHY = "This call was too short for a summary.";
const MAKING = "Being made by Rachitaa…";
const MADE = "Made by Rachitaa, see below.";
const SUM2: SummaryData = {
  subject: "Pricing weekly",
  sub: "Wed 16 Dec · 14:00–14:05 · 2 people",
  recap: "A quick check-in on the new price list.",
  decided: [],
  steps: [{ text: "Check the new price list", who: "Karthi", by: "Fri 18 Dec", at: "14:02" }],
  open: [],
  forget: true,
};
const HL = "rgb(247 99 12 / 0.22)";              // highlight.sweep in the meetings orange (as M6)

// ---------------------------------------------------------------- layout (units)
// A tall meeting-chat window (as M9): the camera never shows its composer. Scene 1: the summary card; scene 2 (a week
// later, the same chat): the short card, then the new summary under it. Top-anchored: the chat's newest message sits
// under the frame's middle and new things come in below it.
const WIN7 = { x: 150, y: 24, w: 660, h: 840, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN7);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + the card's margin 4
const CARD_W = 470;               // M6's card width
const SHORT_W = 330;
const PANEL_W = CARD_W - 32;     // the panel's width (M6's panel part: 16 each side)
const SEL_W = PANEL_W - 24;      // the dropdown box (the panel's padding 12 each side)
const DAY_TOP = 8;
const MSG_TOP = DAY_TOP + 30 + 8;
const GAP = 14;
const CARD_X = FEED.x + PADX + BODY_X;          // every card's left edge (world)
const CARD_Y = FEED.y + MSG_TOP + NAME_H;      // scene 1's card top / scene 2's short card top (world)
const SCENE2_CX = { d: 435, e: 462 };          // scene 2's camera centre x: the window's left edge right of the logo

const inBox = (p: Pt, b: Box) => p.x >= b.x && p.x <= b.x + b.w && p.y >= b.y && p.y <= b.y + b.h;
const off = (b: Box, dx: number, dy: number): Box => ({ x: b.x + dx, y: b.y + dy, w: b.w, h: b.h });
const ctr = (b: Box, fx = 0.5, fy = 0.6): Pt => ({ x: b.x + b.w * fx, y: b.y + b.h * fy });

// ---------------------------------------------------------------- the scene
function M7Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();
  const mk = (p: string) => (k: string) => m.mark(p + k);
  const sum1 = useSummaryLayout(SUM1_LAYOUT, CARD_W);   // M6's card (with the panel part): every part measured once
  const sum1b = useSummaryLayout(SUM1B, CARD_W);        // the card drawn again after Forget
  const sum2 = useSummaryLayout(SUM2, CARD_W);

  // ------------------------------------------------ measured (each probe sits at 0, 0: boxes are part-relative)
  const base: SummaryState = { saved: 1 };
  const geoBase = sum1.geo({ ...base, open: { d0: 1 } });      // the hook: 14:03 ▸ open, panel closed
  const geoOpen = sum1.geo({ ...base, open: { d0: 1 }, panel: 1 });   // the panel open too
  const geoAfter = sum1b.geo({ ...base, open: { d0: 1 } });    // drawn again, 14:03 ▸ opened again (one line fewer)
  const card = { h: geoBase.h };
  const stepsTop = geoOpen.y.sh ?? 150;
  const fap = geoBase.button("forget");
  const tog = geoBase.toggle("d0");
  const panelY = geoOpen.y.panel ?? card.h;
  const sel = m.get("p_select", { x: 12, y: 52, w: SEL_W, h: 30 });
  const fgt = m.get("p_forget", { x: 12, y: 102, w: 64, h: 27 });
  const menu = m.get("m_menu", { x: 0, y: 0, w: SEL_W, h: 128 });
  const items = CHOICES.map((_, i) => m.get(`m_mi${i}`, { x: 4, y: 4 + 30 * i, w: SEL_W - 8, h: 30 }));
  const shortA = m.get("s_short", { x: 0, y: 0, w: SHORT_W, h: 100 });
  const make = m.get("s_make", { x: 16, y: 62, w: 120, h: 27 });
  const shortB = m.get("t_short", { x: 0, y: 0, w: SHORT_W, h: 78 });
  const card2 = { h: sum2.geo({}).h };
  const REMOVED = geoBase.h - geoAfter.h;      // the room her line leaves

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const W = (b: Box): Box => off(b, CARD_X, CARD_Y);
    const panelAt = (b: Box): Box => W(off(b, 16, panelY));     // a panel part (M6's panel part: 16 in) → world
    const selW = panelAt(sel), fgtW = panelAt(fgt), fapW = W(fap), togW = W(tog);
    const menuY = selW.y - 4 - menu.h;                           // the list opens upward (newest message)
    const menuW: Box = { x: selW.x, y: menuY, w: menu.w, h: menu.h };
    const itemW = items.map((b) => off(b, menuW.x, menuW.y));
    // A: the whole card with its name line (the hook)
    const msgA: Box = { x: CARD_X - BODY_X, y: CARD_Y - NAME_H, w: CARD_W + BODY_X, h: card.h + NAME_H };
    // the card with 14:03 ▸ open is tall: fit it between the logo / voice label (top) and the caption (bottom),
    // zooming out a little below 1 if it must
    const FIT = { fill: 0.97, freeH: 428, screenY: 0.455, minZ: 0.8, maxZ: 1.5 };
    const camA = frameBox(msgA, stage, FIT);
    // B: Next steps down to the open panel (the list opens over Still open, inside this frame)
    const bTop = Math.min(CARD_Y + stepsTop - 6, menuY - 6);
    const bBox: Box = { x: CARD_X - 10, y: bTop, w: CARD_W + 20, h: CARD_Y + geoOpen.h + 6 - bTop };
    const camB = frameBox(bBox, stage, { fill: 0.94, screenY: 0.455, maxZ: 1.7 });
    // C: the whole card again, drawn again (14:03 ▸ reopened, a line shorter, the panel closed), framed like the hook
    // (the logo sits on the orange again)
    const camC: Cam = frameBox({ ...msgA, h: msgA.h - REMOVED }, stage, FIT);
    // D: the same chat a week later, its top bar ("Pricing weekly") in view under the logo and the chip, the short card
    // below it; the window's left edge clear of the logo. E: the short card (with its status) and the new summary under
    // it, the same left edge so the logo stays on the orange
    const camD: Cam = { z: 1.4, cx: SCENE2_CX.d, cy: WIN7.y + (stage.uh / 2 - 48) / 1.4 };
    const newTop = CARD_Y + shortB.h + GAP + NAME_H;             // the new card's top (world), once it has landed
    const eBox: Box = { x: CARD_X - BODY_X, y: CARD_Y - NAME_H, w: CARD_W + BODY_X, h: newTop + card2.h - (CARD_Y - NAME_H) };
    const camE: Cam = { ...frameBox(eBox, stage, { fill: 0.9, screenY: 0.45, maxZ: 1.5 }), cx: SCENE2_CX.e };
    const makeW = off(make, CARD_X, CARD_Y);
    return { selW, fgtW, fapW, togW, menuW, itemW, camA, camB, camC, camD, camE, makeW };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, sum1.ready, sum1b.ready, sum2.ready, format]);

  // ------------------------------------------------ camera: scene 1, then (a cut while nothing shows) scene 2
  const shots1: Shot[] = [
    { at: T.CAM_B, cam: g.camB, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_C, cam: g.camC, s: { vd: 0.9, bounce: 0 } },
  ];
  const shots2: Shot[] = [{ at: T.CAM_E, cam: g.camE, s: { vd: 0.75, bounce: 0 } }];
  const camOf = (tt: number) => (tt < CUT ? camAt(tt, g.camA, shots1) : camAt(tt, g.camD, shots2));
  const cam: Cam = camOf(t);
  setMotion((tt) => {
    if (tt < CUT && tt + 1000 / 60 >= CUT) return 0;            // the cut itself is not motion
    return tt < CUT ? camSpeed(tt, g.camA, shots1, stage) : camSpeed(tt, g.camD, shots2, stage);
  });

  // ------------------------------------------------ the cursor (one path through both scenes; hidden over the jump)
  const cur = t < CUT
    ? cursorAt(t, ctr(g.togW, 0.5, 0.62), [
      { at: T.FAP - 650, dur: 550, to: ctr(g.fapW, 0.56, 0.62) },
      { at: T.CUR_SEL, dur: 600, to: ctr(g.selW, 0.62, 0.62) },
      { at: T.CUR_ITEM, dur: 550, to: ctr(g.itemW[HERS], 0.55, 0.62) },
      { at: T.CUR_FORGET, dur: 450, to: ctr(g.fgtW, 0.55, 0.62) },
      { at: T.CUR_TOG, dur: 600, to: ctr(g.togW, 0.5, 0.62) },
    ])
    : cursorAt(t, { x: g.makeW.x + g.makeW.w + 120, y: g.makeW.y + 70 }, [
      { at: T.CUR_MAKE, dur: 600, to: ctr(g.makeW, 0.55, 0.62) },
    ]);
  const curA = t < CUT
    ? 1 - at(t, T.TOG2 + 450, 200, EASE.std)
    : at(t, T.CUR_MAKE - 50, KIT.cursor.fadeMs) * (1 - at(t, T.MAKE + 420, 200, EASE.std));

  // ------------------------------------------------ scene 1: the summary card at t (M6's card, its state from t)
  const pOpen = sp(t, T.FAP + 40, { vd: 0.35, bounce: 0 });      // the panel opens under the actions
  const close = at(t, T.REDRAW, 400, EASE.std);                   // drawn again: the panel and the opened lines close
  const after = t >= T.REDRAW + 400;                              // from here the card is the redrawn one (identical while closed)
  const open1 = sp(t, T.TOG1 + 40, { vd: 0.35, bounce: 0 }) * (1 - close);
  const open2 = sp(t, T.TOG2 + 40, { vd: 0.35, bounce: 0 });
  const markP = at(t, T.MARK, 450, EASE.out);
  // rack focus in shot B: the card's top half (above Next steps) soft once the camera has arrived, sharp again before
  // the camera pulls back to the whole card
  const softTop = at(t, T.CAM_B + 750, KIT.focus.ms, EASE.std) * (1 - at(t, T.CAM_C - 350, 300, EASE.std));
  const togHot = inBox(cur, g.togW) ? 1 : 0;
  const s1: SummaryState = {
    ...base, panel: after ? 0 : pOpen * (1 - close), open: { d0: after ? open2 : open1 }, forgetPressAt: T.FAP,
    hot: { d0: togHot }, hlColor: HL, z: cam.z,
    soft: { head: softTop, recap: softTop, decided: softTop, saved: softTop },
  };
  const geo1 = after ? sum1b.geo(s1) : sum1.geo(s1);
  // the panel's parts come in one after the other (they also fade with M6's panel part when it closes)
  const pp = (i: number) => enter(t, T.FAP + 120 + i * KIT.cardIn.staggerMs);
  const ruleHl = m7Mark(at(t, T.HL_RULE, 700, EASE.inOut), 1 - at(t, T.SEL_OPEN, KIT.highlight.outMs, EASE.std));
  const chosen = t >= T.PICK + 60 ? CHOICES[HERS] : undefined;
  const menuOpen = at(t, T.SEL_OPEN, KIT.menu.openMs, EASE.out);
  const menuA = menuOpen * (1 - at(t, T.PICK + 80, KIT.menu.closeMs, EASE.std));
  const selFocus = Math.max(menuA, inBox(cur, g.selW) ? 1 : 0);
  const hover = g.itemW.map((b) => (menuA > 0 && inBox(cur, b) ? 1 : 0));
  const forgetHover = inBox(cur, g.fgtW) && t < CUT ? 1 : 0;
  const panel = (
    <M7ForgetPanel t={t} chosen={chosen} selHover={selFocus} chosenHl={m7Mark(markP)} forgetAt={T.FORGET}
      forgetHover={forgetHover} textHl={ruleHl} parts={(k) => pp(k === "text" ? 0 : k === "pick" ? 1 : 2)} />
  );

  // ------------------------------------------------ the window: fades through at the jump (time.jump)
  const winA = t < CUT ? 1 - at(t, T.JUMP, KIT.fadeThrough.outMs, EASE.std) : at(t, CUT, KIT.fadeThrough.inMs, EASE.out);
  const winS = t < CUT ? 1 : mix(KIT.fadeThrough.scaleFrom, 1, winA);

  // ------------------------------------------------ scene 2: the short card and the new summary at t
  const btnOut = at(t, T.STATUS, 150, EASE.std);
  const shrink = at(t, T.STATUS + 150, 250, EASE.std);
  const shortH = mix(shortA.h, shortB.h, shrink);
  const statusIn = at(t, T.STATUS + 110, 220, EASE.out);
  const shortHl = m7Mark(at(t, T.HL_SHORT, 700, EASE.inOut), 1 - at(t, T.CUR_MAKE + 200, KIT.highlight.outMs, EASE.std));
  const makeHover = inBox(cur, g.makeW) && t >= CUT ? at(t, T.CUR_MAKE + 450, 100, EASE.out) * (1 - btnOut) : 0;
  const newTopFeed = MSG_TOP + NAME_H + shortH + GAP;              // the new message block's top (feed-local)
  const pNew = sp(t, T.NEW, KIT.cardIn.spring), newA = at(t, T.NEW, KIT.cardIn.fadeMs, EASE.out);
  const st2Soft: Partial<Record<string, number>> = {};              // (no soft focus on the new card)

  // ------------------------------------------------ the logo and the chip: on the frame, top left (top right is the
  // voice label's). The logo only while the window leaves that corner free (shots A, C, E); the chip only for the jump
  // (scene 1's day is on the card itself)
  const logoA = Math.min(1 - at(t, T.CAM_B, 250, EASE.std) + at(t, T.CAM_C + 300, 300, EASE.out), 1);
  const chip = at(t, CUT, 300, EASE.decel) * (1 - at(t, T.CAM_E, 250, EASE.std));
  const fast = at(t, CUT + 300, 250, EASE.out);

  const blk = (y: number, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${y}px)${more ? " " + more : ""}`,
  });

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {winA > 0 && (
            <div className="st-abs" style={{ width: stage.uw, height: stage.uh, opacity: winA,
              transform: winS !== 1 ? `scale(${winS})` : undefined, transformOrigin: `${WIN7.x + WIN7.w / 2}px ${CARD_Y + 120}px` }}>
              <AppWindow title="Pricing weekly" tabs={["Chat", "Files"]} win={WIN7} z={cam.z}
                composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
                <div style={blk(DAY_TOP)}><DayLine>Today</DayLine></div>

                {t < CUT ? (
                  // ---------------- scene 1: the summary card (Wed 9 Dec)
                  <div style={blk(MSG_TOP)}>
                    <Msg who="M" name="Max · 14:22">
                      <div style={{ marginTop: 4 }}>
                        <SummaryCard t={t} d={after ? SUM1B : { ...SUM1, panel }} width={CARD_W} geo={geo1} s={s1} />
                      </div>
                    </Msg>
                  </div>
                ) : (
                  // ---------------- scene 2: a week later, the short card, then the new summary (Wed 16 Dec)
                  <>
                    <div style={blk(MSG_TOP)}>
                      <Msg who="M" name="Max · 14:07">
                        <div style={{ marginTop: 4 }}>
                          <M7ShortCard t={t} subject={SHORT_SUBJ} width={SHORT_W} boxH={shortH} makeAt={T.MAKE} makeHover={makeHover}
                            text={SHORT_WHY} textHl={shortHl}
                            btnStyle={{ opacity: 1 - btnOut, visibility: btnOut >= 1 ? "hidden" : undefined }}
                            status={t >= T.STATUS + 110 ? <Swap t={t} items={[{ at: -1, node: MAKING }, { at: T.MADE, node: MADE }]} /> : undefined}
                            statusStyle={{ opacity: statusIn, transform: `translateY(${4 * (1 - statusIn)}px)` }} />
                        </div>
                      </Msg>
                    </div>
                    {t >= T.NEW && (
                      <div style={blk(newTopFeed, { opacity: newA, transformOrigin: "0 0" },
                        `translateY(${KIT.cardIn.dy * (1 - pNew)}px) scale(${mix(KIT.cardIn.scaleFrom, 1, pNew)})`)}>
                        <Msg who="M" name="Max · 14:08">
                          <div style={{ marginTop: 4 }}>
                            <SummaryCard t={t} d={SUM2} width={CARD_W} geo={sum2.geo({})} s={{ soft: st2Soft }} />
                          </div>
                        </Msg>
                      </div>
                    )}
                  </>
                )}
              </AppWindow>

              {/* "Which line?": the open list, over the card (upward from the box) */}
              {t < CUT && menuA > 0 && (
                <M7Menu t={t} items={CHOICES} width={g.menuW.w} hover={hover} press={HERS} pressAt={T.PICK} style={{
                  position: "absolute", left: g.menuW.x, top: g.menuW.y, zIndex: 5, opacity: menuA,
                  transformOrigin: `${g.menuW.w / 2}px ${g.menuW.h + 4}px`, transform: `scale(${mix(KIT.menu.scaleFrom, 1, menuOpen)})`,
                }} />
              )}
            </div>
          )}
          <Cursor p={cur} t={t} pressAt={t < CUT ? [T.TOG1, T.FAP, T.SEL_OPEN, T.PICK, T.FORGET, T.TOG2] : [T.MAKE]} opacity={curA} />
        </Camera>

        {/* the small logo and the corner chip, top left of the frame (top right is the voice label's) */}
        {logoA > 0.001 && <Logo x={12} y={14} track="meetings" style={{ opacity: logoA }} />}
        {chip > 0 && (
          <p className="st-when m7-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>
            <span>Wed 16 Dec, 14:08</span>
            {fast > 0 && (
              <span className="m7-fast" style={{ opacity: fast }}>
                <svg width="13" height="9" viewBox="0 0 13 9" aria-hidden="true"><path d="M0 0 L6 4.5 L0 9 Z M6.5 0 L12.5 4.5 L6.5 9 Z" fill="currentColor" /></svg>
                sped up
              </span>
            )}
          </p>
        )}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="meetings" line="Your meeting, your summary." />
      <VoiceNote stage={stage} />

      {/* layout probe: every part in its final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true">
        <div className="m7-flow" style={{ width: PANEL_W }}><M7ForgetPanel t={0} chosen={CHOICES[HERS]} mk={mk("p_")} /></div>
        <div style={{ width: SEL_W }}><M7Menu t={0} items={CHOICES} width={SEL_W} mk={mk("m_")} /></div>
        <div style={{ width: SHORT_W }}>
          <M7ShortCard t={0} subject={SHORT_SUBJ} text={SHORT_WHY} width={SHORT_W} btnStyle={{}} mk={mk("s_")} />
        </div>
        <div style={{ width: SHORT_W }}>
          <M7ShortCard t={0} subject={SHORT_SUBJ} text={SHORT_WHY} width={SHORT_W} status={MADE} flow mk={mk("t_")} />
        </div>
      </div>
      {sum1.probe}
      {sum1b.probe}
      {sum2.probe}
    </>
  );
}

export const M7: ClipDef = {
  id: "M7",
  title: "Your summary, your call",
  track: "meetings",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Summary card, cursor on 14:03 ▸" },
    { at: T.TOG1, name: "14:03 ▸: the lines, her aside among them" },
    { at: T.FAP, name: "Forget a part: the panel opens" },
    { at: T.CAM_B, name: "Camera: Next steps → panel" },
    { at: T.HL_RULE, name: "Lit: only its speaker or the organizer" },
    { at: T.SEL_OPEN, name: "“Which line?” opens" },
    { at: T.PICK, name: "Her aside picked (marker)" },
    { at: T.FORGET, name: "Forget" },
    { at: T.REDRAW, name: "The card is drawn again (panel and lines close)" },
    { at: T.CAM_C, name: "Camera: the whole card" },
    { at: T.TOG2, name: "14:03 ▸ again: the aside is gone, the rest stays" },
    { at: T.JUMP, name: "Jump: Wed 16 Dec, a short call" },
    { at: T.HL_SHORT, name: "Lit: too short for a summary" },
    { at: T.MAKE, name: "Make one anyway" },
    { at: T.STATUS, name: "Being made by Rachitaa…" },
    { at: T.NEW, name: "The new summary lands" },
    { at: T.MADE, name: "Made by Rachitaa, see below." },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1300, 4300, 7600, 8700, 9600, 11300, 13600, 15400, 16800, 18700, 21300],
  poster: 1300,
  Scene: M7Scene,
};
