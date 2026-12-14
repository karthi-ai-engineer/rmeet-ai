// HOLD (Karthi, 10 Dec 2026): this clip shows Step 14 (the summary after the call), which is built but not committed and
// whose tests have not all passed (test_summary_after_call_e2e failed 8 Dec). Build it now; RENDER AND PUBLISH IT ONLY
// AFTER STEP 14'S TESTS PASS.
//
// M6 · Who does what, right after the meeting · best-of · In the meeting (scripts v4, 10-video-scripts.md).
// After the call Max posts one summary card in the meeting chat: what was decided, who does what by when, what is still
// open. A time link opens the exact words; Save decisions in one click; each owner confirms their task in private.
//
// Truth (12-truth-sheet 1.7, 3.10-3.12, 3.14; §4 row M6), checked in the code (read only, branch step-14):
// - The card (max/teams/call_cards.py summary): accent title bar "**Pricing weekly**" + tag "AI summary" · "Wed 9 Dec ·
//   14:00–14:20 · 3 people" · recap · "✅ Decided" · "📌 Next steps" What / Who / By (weights 5 : 2 : 2) · "❓ Still open" ·
//   each item ends "14:03 ▸" (accent, Action.ToggleVisibility) which opens the cited line ± 1 inside the card (an
//   emphasis box, the cited line bold, the others subtle) · Save decisions (primary, only while something decided is
//   not saved) · Forget a part. Saved: the card redraws with "✅ Saved by Rachitaa at 14:23 (1 decision)" and no Save
//   button (call_cards.py SAVED). A redraw is a new card, so the opened lines close (out of the shot here).
// - The summary waits summary_wait_s = 120 s for a rejoin (limits.toml), so the card comes ~2 min after the call: 14:22.
// - Owners' cards (max/agent/plan_cards.py tasks_from_call → max/teams/plan_cards.py my_tasks): sent with the summary
//   (not by Save), one private card per owner in their 1:1 with Max: "📋 Your tasks in "Pricing weekly · 2026-12-09""
//   (quiet plan "{subject} · {ISO day}", owner = the organizer Prince, no plan card) · "Prince's plan in Pricing weekly."
//   · "• **Send Northwind the quote** · Rachitaa · due Fri 11 Dec · not confirmed yet" · Change date · Not mine ·
//   "Please confirm or change the date." (call tasks are never OK'd by silence) · OK, they're mine. After OK the card
//   redraws: the line loses "not confirmed yet", the buttons and the ask go, note "Thanks, confirmed."
// - AI words (expected): the recap, the items and the call lines; Karthi's 14:02 line is written here (the script has "…").
//
// Changes from the script, with reasons:
// - 23.3 s, not 19 s: two places, each with a reading hold and its click (viewer review 16: never rush the payoff).
// - Beat 2 has no pans: at the table's zoom (1.9×, the card's width fills the frame) Decided and Still open are already
//   in the shot, so the camera only re-centres and the focus moves (Decided sharp, then Still open). Fewer moves.
// - The 1:1 card is clicked in place with the camera close on it, not lifted (a lifted card would be pressed out of its
//   chat); the chat around it is the proof it is private.
// - Caption 4 "One click saves what you agreed." (the script's "Save what you agreed." + the click it shows), the same
//   words as the voice line.
// - Times consistent: call 14:00–14:20, card "Max · 14:22", saved 14:23 (as scripts v4; the truth row's 14:21 is older).
//
// Sound (M6.audio.json, tools/make_voice.py M6; LINES below, `audio: cuesOf(V, LINES)`). M6 is after the meeting, so there is
// no in-call voice: only Max narrates (af_heart, NARRATION_SPEED, first person; captions say the short form). No mic
// bars or mouth move in this clip (no call is shown). The end card is silent. Lines (id · voice · at ms · words):
//   l1   af_heart  300    "The meeting's over. Here's who does what, and by when."   (the table, sharp, from frame 0)
//   l2a  af_heart  4650   "What you agreed,"                                          (Decided sharp)
//   l2b  af_heart  6100   "and what's still open."                                    (Still open sharp)
//   l3   af_heart  8950   "Tap a time to see the exact words."                       ("Tap" ≈ the click at 9000)
//   l4   af_heart  13400  "One click, and it's in the decisions log."                ("click" ≈ the press at 13800)
//   l5   af_heart  17000  "You get your own tasks, and you confirm them."           ("confirm" ≈ the press at 18600)
// Silence: the opened lines (≈10.6-12.3 s, a reading hold) and "Thanks, confirmed." before the end card.
//
// Beats (ms): 0 the Next steps table, sharp, the rest of the card soft (slow drift in), chip "2 min after the call" ·
// 3700 re-centre on Decided..Still open · 4500 Decided in focus · 5950 Still open in focus · 7500 camera to the Decided
// row · 9000 click "14:03 ▸" · 9050 three lines open inside the card (the camera follows the row) · 9700 sweep on the cited
// line · 12300 camera to the buttons · 13800 Save decisions · 13950 the card redraws: "✅ Saved by Rachitaa at 14:23
// (1 decision)", Save gone · 15900 fade through to her 1:1 chat with Max · 18600 OK, they're mine · 18750 "Thanks,
// confirmed." · 20700 end card (silent) · 23300 clip end.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, toWorld, unionBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, mix, sp, type Spring } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./M6.audio.json";
import { AppWindow, DayLine, Msg, WIN, defocus, feedBox } from "../studio/ui";
import { SummaryCard, useSummaryLayout, type SummaryData, type SummaryState } from "../studio/ui/m6-summary";
import { OwnerTasksCard, useOwnerTasksLayout, type OwnerTasksData } from "../studio/ui/m6-tasks";
import "./M6.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  CHIP: 150, CHIP_OUT: 3450,
  SHARP_D: 3400,                 // Decided turns sharp before the camera re-centres on it
  CAM_OV: 3700,                  // re-centre on Decided..Still open (settles ≈ 4450)
  SOFT_T: 4450,                  // the table softens once the camera is there
  FOCUS_O: 5950,                 // the focus moves to Still open
  SHARP_D2: 7200, CAM_D: 7500,   // camera to the Decided row (settles ≈ 8250)
  CUR_GO: 8250, HOVER: 8780, PRESS_T: 9000, OPEN: 9050, HL_LINE: 9700,
  SHARP_S: 12000, CAM_S: 12300,  // camera to the buttons (settles ≈ 13050)
  CUR2_GO: 13050, PRESS_S: 13800, SAVED: 13950,
  FADE: 15900,                   // screen.fadeThrough to her 1:1 chat (the camera cuts while nothing shows)
  CUR3_GO: 17750, PRESS_OK: 18600, DONE: 18750,
  END: 20700,
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)
const CUT = T.FADE + KIT.fadeThrough.outMs;
const OPEN_S: Spring = { vd: 0.45, bounce: 0 }; // the lines open; the camera follows the row on the same spring
const DONE_S: Spring = { vd: 0.45, bounce: 0 }; // the owner's card redraws; the camera follows its top

// ---------------------------------------------------------------- narration (M6.audio.json, tools/make_voice.py M6)
// Max (af_heart, NARRATION_SPEED) for every line; each start puts its key word on its visual (word times read from the
// files' level envelopes): "Tap" ≈ +30 ms (8980, the click 9000) · "One click" ≈ +50 / +400 ms ("click" 13800 = the
// Save press) · "your own tasks" ≈ +500 ms (her task line lights) · "confirm" ≈ +1600 ms (18600 = the OK press).
// Captions start with their line.
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "l1", at: 300 },     // "The meeting's over. Here's who does what, and by when."  (to ≈ 3160)
  { id: "l2a", at: 4650 },   // "What you agreed,"  (to ≈ 5520)
  { id: "l2b", at: 6100 },   // "and what's still open."  (to ≈ 7320)
  { id: "l3", at: 8950 },    // "Tap a time to see the exact words."  (to ≈ 11080)
  { id: "l4", at: 13400 },   // "One click, and it's in the decisions log."  (to ≈ 15710; "saves where?": eleventh review)
  { id: "l5", at: 17000 },   // "You get your own tasks, and you confirm them."  (to ≈ 19330)
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at])) as Record<"l1" | "l2a" | "l2b" | "l3" | "l4" | "l5", number>;

const CUES: Cue[] = [
  { text: "The meeting's over. Here's who does what.", from: AT.l1, to: AT.l2a },
  { text: "What you agreed, and what's still open.", from: AT.l2a, to: AT.l3 },
  { text: "Tap a time to see the exact words.", from: AT.l3, to: AT.l4 },
  { text: "One click, and it's in the decisions log.", from: AT.l4, to: T.FADE },
  { text: "You get your own tasks, and confirm them.", from: AT.l5, to: T.END },
];

// ---------------------------------------------------------------- words (code texts; recap, items and lines = AI words)
const SUMMARY: SummaryData = {
  subject: "Pricing weekly",
  sub: "Wed 9 Dec · 14:00–14:20 · 3 people",
  recap: "The team went through the new price list. Northwind stays on its old price; Rachitaa sends the quote and Prince updates the slides.",
  decided: [{
    text: "Northwind keeps the old price.", at: "14:03",
    lines: [
      { at: "14:02", who: "Karthi", text: "Do we move Northwind to the new price?" },
      { at: "14:03", who: "Prince", text: "We keep the old price for Northwind.", cited: true },
      { at: "14:03", who: "Rachitaa", text: "OK, I'll tell them." },
    ],
  }],
  steps: [
    { text: "Send Northwind the quote", who: "Rachitaa", by: "Fri 11 Dec", at: "14:04" },
    { text: "Update the price list slides", who: "Prince", by: "Mon 14 Dec", at: "14:09" },
  ],
  open: [{ text: "Who checks the new price list?", at: "14:12" }],
  saved: "Saved by Rachitaa at 14:23 (1 decision)",
  save: true,
  forget: true,
};
const OWNER: OwnerTasksData = {
  title: "Pricing weekly · 2026-12-09",
  place: "Prince's plan in Pricing weekly.",
  task: "Send Northwind the quote", owner: "Rachitaa", due: "Fri 11 Dec",
  ok: "Please confirm or change the date.",
  note: "Thanks, confirmed.",
};
const HL = "rgb(247 99 12 / 0.22)";              // highlight.sweep in the meetings orange

// ---------------------------------------------------------------- layout (units)
// A: the meeting chat. Taller than the stage: every shot is close (1.9-2×), so only the card and its neighbours show.
const WINM = { ...WIN, h: 700 };
const FEED_A = feedBox(WINM);
// B: her 1:1 chat with Max (the usual window)
const FEED_B = feedBox(WIN);
const PADX = 22, BODY_X = 40, NAME_H = 20, GAP = 12;
const CARD_W = 470;
const OWN_W = 500;
const BOTTOM_A = FEED_A.h - 14;                  // the newest message's bottom (a chat is pinned to its newest message)
const BOTTOM_B = FEED_B.h - 14;
const CX = FEED_A.x + PADX + BODY_X;             // the summary card's left edge (world)
const OX = FEED_B.x + PADX + BODY_X;             // the owner's card's left edge (world)
// zooms: the card as an object (its edges and shadow in the shot, the window's rail just out of it), large type
const Z_A = 1.6, Z_OV = 1.2, Z_CLOSE = 1.75, Z_B = 1.6;

/** soft focus that steps from value to value (each step eases over `ms`) */
function focusAt(t: number, from: number, steps: [number, number][], ms: number = KIT.focus.ms): number {
  let v = from;
  for (const [a, to] of steps) { if (t <= a) break; v = mix(v, to, at(t, a, ms, EASE.std)); }
  return v;
}

/** The small logo's box on the stage (Logo at 12, 14: the face 22 + "Max"). It shows only where nothing of the app is
 *  under it (the orange, or the chat's empty background), so it never sits on a card, an avatar or the dark rail. */
const LOGO = { x: 12, y: 14, w: 68, h: 24 };
function logoFree(c: Cam, stage: { uw: number; uh: number }, boxes: Box[]): number {
  const a = toWorld(c, { x: LOGO.x, y: LOGO.y }, stage), b = toWorld(c, { x: LOGO.x + LOGO.w, y: LOGO.y + LOGO.h }, stage);
  const area = (b.x - a.x) * (b.y - a.y);
  let over = 0;
  for (const r of boxes) {
    const ix = Math.max(0, Math.min(b.x, r.x + r.w) - Math.max(a.x, r.x)), iy = Math.max(0, Math.min(b.y, r.y + r.h) - Math.max(a.y, r.y));
    over = Math.max(over, (ix * iy) / area);
  }
  return 1 - clamp(0, 1, over * 6);
}

const Composer = () => <div className="st-compose-box"><span className="st-ph">Type a message</span></div>;

// ---------------------------------------------------------------- the scene
function M6Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();
  const sum = useSummaryLayout(SUMMARY, CARD_W);
  const own = useOwnerTasksLayout(OWNER, OWN_W);
  const endedH = m.get("ended", { x: 0, y: 0, w: 200, h: 62 }).h;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const g0 = sum.geo({});
    const gOpen = sum.geo({ open: { d0: 1 } });
    const gSaved = sum.geo({ saved: 1, saveGone: 1 });
    const boxH = gOpen.h - g0.h;
    /** a part's world box in a state (the card is pinned at its bottom) */
    const wb = (geo: typeof g0, k: string): Box => ({ x: CX, y: FEED_A.y + BOTTOM_A - geo.h + geo.y[k], w: CARD_W, h: geo.full[k] });
    // HOOK: the Next steps table, the card's width filling the frame (a slow drift in from a hair wider)
    const table = unionBox(wb(g0, "sh"), wb(g0, "s1"));
    // close shots keep the frame's left edge just inside the feed: the dark rail stays out, the logo sits on the chat's
    // empty background beside the card
    const leftIn = (c: Cam): Cam => ({ ...c, cx: FEED_A.x + 2 + stage.uw / 2 / c.z });
    const camT = leftIn(frameBox(table, stage, { z: Z_A, screenY: 0.45 }));
    const camT0: Cam = leftIn({ ...camT, z: camT.z * 0.965 });
    // OV: the reveal: the whole card from its title bar ("Pricing weekly" · AI summary) to Still open, in its chat
    const ov = unionBox(wb(g0, "head"), wb(g0, "o0"));
    const camOV = frameBox(ov, stage, { fill: 0.96, maxZ: Z_OV, screenY: 0.45 });
    // D: the Decided row high in the frame, room below for its three lines (they open downwards on screen: the chat
    // keeps its newest message pinned, so the row rises and the camera rises with it on the same spring)
    const dTop = wb(g0, "dh").y;
    const dRoom: Box = { x: CX, y: dTop, w: CARD_W, h: gOpen.y.d0x + gOpen.full.d0x - gOpen.y.dh + 70 };
    const camD = leftIn(frameBox(dRoom, stage, { z: Z_CLOSE, screenY: 0.47 }));
    const camDOpen: Cam = { ...camD, cy: camD.cy - boxH };
    // S: Still open, the saved line and the buttons (all pinned to the bottom: nothing in the shot jumps at the redraw)
    const sBox = unionBox(wb(gSaved, "oh"), wb(gSaved, "acts"));
    const camS = leftIn(frameBox(sBox, stage, { z: Z_CLOSE, screenY: 0.42 }));
    // the cursor's targets: "14:03 ▸" (before it opens), Save decisions (any state before the save: pinned)
    const tg = g0.toggle("d0");
    const tgW = { x: CX + tg.x + tg.w * 0.42, y: FEED_A.y + BOTTOM_A - g0.h + tg.y + tg.h * 0.62 };
    const sv = g0.button("save");
    const svW = { x: CX + sv.x + sv.w * 0.55, y: FEED_A.y + BOTTOM_A - g0.h + sv.y + sv.h * 0.6 };

    // B: her 1:1 chat, close on the card (its name line and the chat around it in the shot)
    const o0 = own.geo(0), o1 = own.geo(1);
    const oTop = FEED_B.y + BOTTOM_B - o0.h;
    // the frame's left edge just inside the feed (the rail out of the shot); once the card has redrawn (the camera follows
    // its top), the window's bottom edge sits at 85.5 % of the frame, the caption on the orange below (look D)
    const cxB = FEED_B.x + 2 + stage.uw / 2 / Z_B;
    const camBDone: Cam = { z: Z_B, cx: cxB, cy: WIN.y + WIN.h - (0.855 * stage.uh - stage.uh / 2) / Z_B };
    const camB: Cam = { ...camBDone, cy: camBDone.cy - (o0.h - o1.h) };
    const camB0: Cam = { ...camB, z: camB.z * 0.95 };
    const okW = { x: OX + o0.ok.x + o0.ok.w * 0.55, y: oTop + o0.ok.y + o0.ok.h * 0.6 };
    return { g0, boxH, camT, camT0, camOV, camD, camDOpen, camS, tgW, svW, camB, camB0, camBDone, okW };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, sum.ready, own.ready, format]);

  // ------------------------------------------------ camera: the meeting chat, then (a cut while nothing shows) her 1:1
  const shotsA: Shot[] = [
    { at: 0, cam: g.camT, s: { vd: 3, bounce: 0 } },                // a slow drift in on the table
    { at: T.CAM_OV, cam: g.camOV, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_D, cam: g.camD, s: { vd: 0.75, bounce: 0 } },
    { at: T.OPEN, cam: g.camDOpen, s: OPEN_S },                     // follows the row as its lines open (no motion)
    { at: T.CAM_S, cam: g.camS, s: { vd: 0.75, bounce: 0 } },
  ];
  const shotsB: Shot[] = [
    { at: CUT, cam: g.camB, s: { vd: 1.6, bounce: 0 } },            // a short settle in on the card
    { at: T.DONE, cam: g.camBDone, s: DONE_S },                     // follows the card's top as it redraws (no motion)
  ];
  const camOf = (tt: number) => (tt < CUT ? camAt(tt, g.camT0, shotsA) : camAt(tt, g.camB0, shotsB));
  const cam: Cam = camOf(t);
  setMotion((tt) => {
    if (tt < CUT && tt + 1000 / 60 >= CUT) return 0;                // the cut itself is not motion
    if ((tt >= T.OPEN && tt < T.OPEN + 1000) || (tt >= T.DONE && tt < T.DONE + 1000)) return 0;  // UI motion, not camera
    return tt < CUT ? camSpeed(tt, g.camT0, shotsA, stage) : camSpeed(tt, g.camB0, shotsB, stage);
  });

  // ------------------------------------------------ A: the summary card at t
  const pOpen = sp(t, T.OPEN, OPEN_S);
  const pRedraw = at(t, T.SAVED, 300, EASE.std);                    // the redraw closes the opened lines (out of shot)
  const soft = {
    head: focusAt(t, 1, [[T.SHARP_D, 0], [T.CAM_D + 750, 1]], 300), recap: 1, foot: 1, saved: 0,
    decided: focusAt(t, 1, [[T.SHARP_D, 0], [T.FOCUS_O, 1], [T.SHARP_D2, 0], [T.CAM_S + 750, 1]], 300),
    steps: focusAt(t, 0, [[T.SOFT_T, 1]]),
    open: focusAt(t, 1, [[T.FOCUS_O, 0], [T.CAM_D + 750, 1], [T.SHARP_S, 0]], 300),
    acts: focusAt(t, 1, [[T.SHARP_S, 0]], 300),
  };
  const s: SummaryState = {
    open: { d0: pOpen * (1 - pRedraw) },
    saved: sp(t, T.SAVED + 40, { vd: 0.35, bounce: 0 }),
    tickAt: T.SAVED + 220,
    saveGone: at(t, T.SAVED, 320, EASE.std),
    savePressAt: T.PRESS_S,
    hot: { d0: at(t, T.HOVER, 150) * (1 - at(t, T.OPEN + 350, 300, EASE.std)) },
    hl: { d0x: at(t, T.HL_LINE, 700, EASE.inOut) * (1 - at(t, T.SAVED, 200, EASE.std)) },
    hlColor: HL,
    soft, z: cam.z,
  };
  const geo = sum.geo(s);
  const cardTop = BOTTOM_A - geo.h;                                  // feed-local
  const endedTop = cardTop - NAME_H - GAP - endedH;
  const aOp = 1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);
  const quiet = (f: number): CSSProperties => ({ filter: `blur(${(KIT.focus.blurPx * f) / cam.z}px)`, opacity: mix(1, 1 - KIT.focus.dim, f) });

  // cursors: "14:03 ▸" (it moves up with the row as the lines open), then Save decisions
  const cur1p = cursorAt(t, { x: g.tgW.x + 120, y: g.tgW.y + 75 }, [{ at: T.CUR_GO, dur: 520, to: g.tgW }]);
  const cur1 = { x: cur1p.x, y: cur1p.y - g.boxH * pOpen };
  const cur1A = at(t, T.CUR_GO, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS_T + 380, 200, EASE.std));
  const cur2 = cursorAt(t, { x: g.svW.x + 140, y: g.svW.y + 55 }, [{ at: T.CUR2_GO, dur: 560, to: g.svW }]);
  const cur2A = at(t, T.CUR2_GO, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS_S + 320, 200, EASE.std));

  // ------------------------------------------------ B: her 1:1 chat at t
  const bIn = at(t, CUT, KIT.fadeThrough.inMs, EASE.out);
  const bScale = mix(0.96, 1, bIn);
  const done = sp(t, T.DONE, DONE_S);
  const og = own.geo(done);
  const ownTop = BOTTOM_B - og.h;                                    // feed-local
  const cur3 = cursorAt(t, { x: g.okW.x + 150, y: g.okW.y + 60 }, [{ at: T.CUR3_GO, dur: 600, to: g.okW }]);
  const cur3A = at(t, T.CUR3_GO, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS_OK + 300, 200, EASE.std));
  const ownS = { okAt: T.PRESS_OK, done, swapAt: T.DONE + 60, noteHl: at(t, T.DONE + 550, 650, EASE.inOut), hlColor: HL,
    taskHl: at(t, AT.l5 + 500, 650, EASE.inOut) * (1 - at(t, T.DONE - 100, 200, EASE.std)) };
  // her task card's heading is the product's own text (plan title "{subject} · {team day}", "{organizer}'s plan in
  // {place}.": max/teams/plan_cards.py my_tasks; eleventh review): kept, but soft once the camera is in, so the focus is
  // her task line and OK
  const headSoft = at(t, CUT + 700, KIT.focus.ms, EASE.std);
  const ownPart = (k: string) => (k === "title" || k === "sub" ? defocus(headSoft, cam.z) : undefined);

  // the logo: free of the app's parts (A: rail, top bar, the two messages; B: rail, top bar, Max's card)
  const logoA = t < CUT
    ? logoFree(cam, stage, [
      { x: WINM.x, y: WINM.y, w: WINM.rail, h: WINM.h }, { x: WINM.x, y: WINM.y, w: WINM.w, h: WINM.top },
      { x: FEED_A.x + PADX, y: FEED_A.y + cardTop - NAME_H, w: 30, h: 30 },
      { x: CX - 4, y: FEED_A.y + cardTop - NAME_H, w: CARD_W + 8, h: geo.h + NAME_H + 4 },
      { x: FEED_A.x + PADX, y: FEED_A.y + endedTop, w: BODY_X + 160, h: NAME_H + endedH }])
    : logoFree(cam, stage, [
      { x: WIN.x, y: WIN.y, w: WIN.rail, h: WIN.h }, { x: WIN.x, y: WIN.y, w: WIN.w, h: WIN.top },
      { x: FEED_B.x + PADX, y: FEED_B.y + ownTop - NAME_H, w: 30, h: 30 },
      { x: OX - 4, y: FEED_B.y + ownTop - NAME_H, w: OWN_W + 8, h: og.h + NAME_H + 4 }]);

  // the corner chip: when this is (the card comes 2 min after the call); it leaves before the camera moves
  const chip = at(t, T.CHIP, 300, EASE.decel) * (1 - at(t, T.CHIP_OUT, 250, EASE.std));
  const blk = (top: number, extra?: CSSProperties): CSSProperties => ({ position: "absolute", left: PADX, top: 0, right: PADX, transform: `translateY(${top}px)`, ...extra });

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* ---------------- A: the meeting chat ---------------- */}
          {aOp > 0 && (
            <div className="st-abs" style={{ width: stage.uw, height: stage.uh, opacity: aOp < 1 ? aOp : undefined }}>
              <AppWindow title="Pricing weekly" tabs={["Chat", "Files"]} win={WINM} z={cam.z} composer={<Composer />}>
                <div style={blk(endedTop - 36, quiet(1))}><DayLine>Today</DayLine></div>
                <div style={blk(endedTop, quiet(1))}>
                  <Msg who="M" name="Max · 14:00"><p className="m6x-ended">The call ended.</p></Msg>
                </div>
                <div style={blk(cardTop - NAME_H)}>
                  <Msg who="M" name="Max · 14:22" style={quiet(soft.head)}><div style={{ height: geo.h }} /></Msg>
                  <div style={{ position: "absolute", left: BODY_X, top: NAME_H }}>
                    <SummaryCard t={t} d={SUMMARY} width={CARD_W} geo={geo} s={s} />
                  </div>
                </div>
              </AppWindow>
              <Cursor p={cur1} t={t} pressAt={[T.PRESS_T]} opacity={cur1A} />
              <Cursor p={cur2} t={t} pressAt={[T.PRESS_S]} opacity={cur2A} />
            </div>
          )}

          {/* ---------------- B: her 1:1 chat with Max ---------------- */}
          {bIn > 0 && (
            <div className="st-abs" style={{ width: stage.uw, height: stage.uh, opacity: bIn < 1 ? bIn : undefined,
              transform: bScale !== 1 ? `scale(${bScale})` : undefined, transformOrigin: `${OX + OWN_W / 2}px ${FEED_B.y + BOTTOM_B - 100}px` }}>
              <AppWindow team="Chat" title="Max" tabs={["Chat", "Files"]} win={WIN} z={cam.z} composer={<Composer />}>
                <div style={blk(ownTop - NAME_H - GAP - 30)}><DayLine>Today</DayLine></div>
                <div style={blk(ownTop - NAME_H)}>
                  <Msg who="M" name="Max · 14:22"><div style={{ height: og.h }} /></Msg>
                  <div style={{ position: "absolute", left: BODY_X, top: NAME_H }}>
                    <OwnerTasksCard t={t} d={OWNER} width={OWN_W} g={og} s={ownS} partStyle={ownPart} />
                  </div>
                </div>
              </AppWindow>
              <Cursor p={cur3} t={t} pressAt={[T.PRESS_OK]} opacity={cur3A} />
            </div>
          )}
        </Camera>

        {/* the small logo, top left of the frame, held on the stage (C6); top right is the voice label's */}
        {logoA > 0.001 && <Logo x={LOGO.x} y={LOGO.y} track="meetings" style={{ opacity: logoA < 1 ? logoA : undefined }} />}
        {chip > 0 && <p className="st-when m6x-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>2 min after the call</p>}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="meetings" line="The meeting ends. The follow-up is done." />
      <VoiceNote stage={stage} />

      {/* layout probes: measured once */}
      {sum.probe}
      {own.probe}
      <div ref={m.root} className="st-probe" aria-hidden="true">
        <div ref={m.mark("ended")} style={{ width: 400 }}><Msg who="M" name="Max · 14:00"><p className="m6x-ended">The call ended.</p></Msg></div>
      </div>
    </>
  );
}

export const M6: ClipDef = {
  id: "M6",
  title: "Who does what, right after the meeting",
  track: "meetings",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Next steps table (2 min after the call)" },
    { at: T.CAM_OV, name: "Decided, then Still open" },
    { at: T.CAM_D, name: "Camera: the Decided row" },
    { at: T.PRESS_T, name: "Click “14:03 ▸”: the exact words" },
    { at: T.CAM_S, name: "Camera: the buttons" },
    { at: T.PRESS_S, name: "Save decisions" },
    { at: T.SAVED, name: "✅ Saved by Rachitaa (1 decision)" },
    { at: T.FADE, name: "Fade through: her 1:1 chat" },
    { at: T.PRESS_OK, name: "OK, they're mine" },
    { at: T.DONE, name: "Thanks, confirmed." },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 2500, 5000, 6800, 9600, 11200, 13300, 14600, 16600, 18200, 19600, 22000],
  poster: 11200,
  Scene: M6Scene,
};
