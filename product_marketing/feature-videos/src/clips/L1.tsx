// L1 · Set up in six screens · library · For team leads & IT (scripts v4, 10-video-scripts.md).
// Prince, the team lead, sets Max up in the Max app's Setup tab: six steps; a change is saved, works at once and is
// logged in "Recent changes".
//
// Truth (12-truth-sheet rule 3, §4 row L1), checked in the code (read only): teams_sim/web/src/SetupTab.tsx (the
// wizard, its six steps, screens, footer, "not saved", "Saved.", Review summary() and the change list) and
// max/setup/service.py (admins only; labels; FIXED rows; the change log stores "what" = "Posts in another place" and the
// raw values). Texts and layout: src/studio/ui/l1-setup.tsx (copied from L2's Setup › Limits and C15's Setup › Review).
// - The places are the world's (world/facts.yaml): Product Planning, Procurement, Sales channels and the group chat
//   "New model sync"; Prince is in the private Budget channel. All on, 30 days (defaults).
// - The one change: "Post in a different channel or chat" from "The person who asked" (the default, limits.toml) to
//   "Either of them". The step shows "not saved" until "Save and continue"; the next step opens with "Saved." (the
//   approvals save has no note). Review then reads "Posting elsewhere: either of them", and the change log's line is
//   the real one: "Prince changed Posts in another place (Approvals) from asker to either" · 10:12 (today: bare time).
// - Every limit and price is the team's own setting (L2's boxes, the defaults). No key or secret anywhere.
// - The time zone box on "Working hours" is drawn empty and soft (scripts v4: never on screen); Review's summary
//   leaves it out (as C15). Review's line under the title mentions the Health tab (a mock-up): soft.
//
// Changes from the script, with reasons:
// - One walk, in order (1 → 6), not a cold open on Approvals and a second visit later (viewer review 16: confirm
//   things once). The hook is the readable six-step list itself ("six screens"), with step 1 open.
// - The log line keeps the code's words ("Posts in another place", "from asker to either"), not the script's "Post in
//   a different channel or chat … from The person who asked to Either of them" (the truth sheet wins). The plain words
//   carry the payoff: the Approvals row above it, lit first, reads "Posting elsewhere: either of them"; the camera
//   frames the row and the log together (never the raw limits list: the other summaries are soft).
// - Length 27 s (script 22 s): six screens, each with a real reading hold, and every click shown (viewer review 16:
//   "clicks that never happen").
// - Corner: the logo is held on the frame (as C6) and sits on the track colour in the wide shots; in the close shots the
//   frame's corner is over the page, so it fades out with the camera move instead of covering the page's text. Prince's
//   chip ("Prince · team lead") sits beside it for the opening only.
//
// Narration (research 19; L1.audio.json, tools/make_voice.py): Max's voice (first person), one line per beat, each
// starting at its AT time (the captions are their short form, "Max" for "I"); the end card is silent:
//   AT.open     "Set me up for your team, in six screens."
//   AT.read     "Pick where I may read."                           ("Pick" on the click on the Budget channel's switch)
//   AT.approve  "Choose who approves what."                        (on the click on "Either of them")
//   AT.hours    "Set my working hours."                            (the days and times light)
//   AT.budget   "Set a daily AI budget."                           (the budget box lights on "budget")
//   AT.logged   "Every change works straight away, and it's logged."  ("straight away" ≈ the Approvals row lights,
//                                                                    "logged" ≈ the marker on the change line)
// Silence: the cursor's trips, the "Saving…" moment, Style (a quick look) and the calm hold on the log.
//
// Tenth review (must-fix): "Pick where I may read." showed no pick, and the private Budget channel read as "Max reads
// it". Now, on "Pick", Prince clicks that channel's real switch off (PlacesScreen: one switch per place), saves, and
// Approvals opens with the save's real note; Review shows "8 on · 1 off" and both log lines (truth: service.py
// _save_places logs "Reading: {place}" from on to off).
//
// Beats (ms): 0 the six steps and "Departments and chats" (the wide shot; the page settles up a little) · 3000 the
// marker behind "History to read" and "Max reads it" · 4300 click the Budget channel's switch: off, "Max will forget
// what it read here.", "not saved" · 5450 down to the button · 6400 "Save and continue" → "Saving…" · 6900
// Approvals opens with "Saved. Max stops reading Product Planning > Budget and forgets what he read there" · 7000 push
// in on the bar and the choices · 8300 click "Either of them" ("not saved") · 9600 down to the button · 10650 "Save
// and continue" → "Saving…" · 11150 Working hours opens with "Saved." (wide shot) · 12250 its days and times light ·
// 14750 click "Limits" · 14950 in on the steps list and the budget box · 16600 it lights · 18400 click "Style" (wide
// shot) · 19600 click "Review" · 19800 push in on the rows and Recent changes · 21850 the Approvals row lights · 22850
// the marker on both change lines · 24800 end card (silent) · 27400 clip end.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, toWorld, unionBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { Cursor, cursorAt, type Pt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, buttonPress, clamp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./L1.audio.json";
import { AppWindow, Avatar, WIN, defocus, feedBox } from "../studio/ui";
import { L1Approvals, L1Hours, L1Limits, L1Nav, L1Places, L1Review, L1Style } from "../studio/ui/l1-setup";
import "./L1.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  // 1 Departments and chats: the hook, then the private Budget channel switched off and saved (tenth review)
  DRIFT: 0,            // the page settles up a little into place (≈ 3 s)
  HL_P: 3000,          // the marker behind "History to read" and "Max reads it"
  CUR_IN: 3300, GO_B: 3350, CLICK_B: 4300,   // the Budget channel's switch, on "Pick" (read.wav: "Pick" ≈ 50-250 ms)
  CAM_PS: 5450,        // down to the switched-off row, the note and the button (settles ≈ 6.25 s)
  GO_PS: 5500, CLICK_PS: 6400,        // "Save and continue" (then "Saving…" until SWAP[1])
  // 2 Approvals: opens with "Saved. Max stops reading Product Planning > Budget and forgets what he read there"
  CAM_A: 7000,         // push in on the bar, the title and the two choice rows (settles ≈ 7.85 s)
  GO_E: 7250, CLICK_E: 8300,          // "Either of them"
  CAM_S: 9600,         // down to the whole table and the button (settles ≈ 10.4 s)
  GO_S: 9700, CLICK_S: 10650,         // "Save and continue" (then "Saving…" until SWAP[2])
  // 3 Working hours: the wide shot, the steps list and the step
  CAM_M: 11200,        // out to the steps list and the step (settles ≈ 12.05 s)
  REST: 11300,         // the hand leaves the button and rests at the end of the next step's row
  HL_H: 12250,
  GO_L: 14050, CLICK_L: 14750,
  // 4 Limits: in on the steps list and the budget box
  CAM_L: 14950,        // (settles ≈ 15.75 s)
  HL_L: 16600,         // on "daily AI budget" (budget.wav ≈ 600-1650 ms from AT.budget)
  GO_Y: 17800, CLICK_Y: 18400,
  // 5 Style (a quick look): the wide shot again
  CAM_M2: 18600,       // (settles ≈ 19.4 s)
  GO_R: 19050, CLICK_R: 19600,
  // 6 Review
  CAM_R: 19800,        // in on the rows and Recent changes (settles ≈ 20.65 s)
  HL_ROW: 21850, HL_R: 22850,   // on "straight away" and on "logged" (logged.wav ≈ 1110-1660 / 2110-2660 ms)
  END: 24800,
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)
const PRESS = 100;                             // cause before effect: the press, then the result
/** When each step opens (the click + PRESS; Approvals' save waits for "Saving…"). */
const SWAP = [-1e9, T.CLICK_PS + PRESS + 400, T.CLICK_S + PRESS + 400, T.CLICK_L + PRESS, T.CLICK_Y + PRESS, T.CLICK_R + PRESS];
/** The places save's note, as the next step's bar shows it (service.py _save_places). */
const PLACES_NOTE = "Max stops reading Product Planning > Budget and forgets what he read there";

// ---------------------------------------------------------------- captions (narration lines start at the same times)
const AT = { open: 300, read: 4200, approve: 8300, hours: 12200, budget: 15900, logged: 20800 };
// Max's narration (L1.audio.json, tools/make_voice.py): one line per caption, each from its AT time
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "open", at: AT.open },         // "Set me up for your team, in six screens."
  { id: "read", at: AT.read },         // "Pick where I may read."
  { id: "approve", at: AT.approve },   // "Choose who approves what."  (on the click on "Either of them")
  { id: "hours", at: AT.hours },       // "Set my working hours."
  { id: "budget", at: AT.budget },     // "Set a daily AI budget."  (the team's own setting: no amount said)
  { id: "logged", at: AT.logged },     // "Every change works straight away, and it's logged."
];
const CUES: Cue[] = [
  { text: "Set Max up for your team in six screens.", from: AT.open, to: AT.read },
  { text: "Pick where Max may read.", from: AT.read, to: SWAP[1] },
  { text: "Choose who approves what.", from: AT.approve, to: SWAP[2] },
  { text: "Set Max’s working hours.", from: AT.hours, to: SWAP[3] },
  { text: "Set a daily AI budget.", from: AT.budget, to: SWAP[4] },
  { text: "Changes work straight away, and are logged.", from: AT.logged, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// Max app › Setup: no composer; the window runs on below the frame (the camera never shows its bottom), so the long
// steps are never cut by it; a little wider than look D's, so the close shots never reach its right edge
const W = { ...WIN, w: 830, h: 640, composer: 0 };
/** Every close shot fits its part between the corner (logo, voice label) and the caption: stage units. */
const BAND = { top: 62, bottom: 458 };
/** The wide shots: the window's top edge sits this low on the stage, so the logo and the chip are on the track colour. */
const TOP = 58;
const FEED = feedBox(W);
const PAN = { vd: 0.8, bounce: 0 };

/** A content step's look at t: the real page swaps at once and fades the new step in (4 px, 200 ms); here the old
 *  step leaves in 90 ms and the new one comes in 250 ms. */
function stepStyle(t: number, i: number): CSSProperties | null {
  const inP = i === 0 ? 1 : at(t, SWAP[i], 250, EASE.out);
  const outP = i === SWAP.length - 1 ? 0 : at(t, SWAP[i + 1], 90, EASE.std);
  const o = Math.min(inP, 1 - outP);
  if (o <= 0) return null;
  return { opacity: o, transform: inP < 1 ? `translateY(${4 * (1 - inP)}px)` : undefined };
}

function L1Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured boxes (feed-local → world), once
  const b = (k: string, fb: Box): Box => { const x = m.get(k, fb); return { x: FEED.x + x.x, y: FEED.y + x.y, w: x.w, h: x.h }; };
  const nav = b("nav", { x: 18, y: 16, w: 172, h: 240 });
  const st = [0, 1, 2, 3, 4, 5].map((i) => b(`st${i}`, { x: 26, y: 50 + 35 * i, w: 156, h: 29 }));
  const plH2 = b("pl_h2", { x: 220, y: 32, w: 474, h: 20 });
  const plR6 = b("pl_r6", { x: 220, y: 280, w: 474, h: 28 });
  const plRead = b("pl_read_h", { x: 630, y: 120, w: 64, h: 18 });
  const plHist = b("pl_hist_h", { x: 546, y: 120, w: 84, h: 18 });
  const plR8 = b("pl_r8", { x: 220, y: 330, w: 474, h: 28 });
  const plR3 = b("pl_r3", { x: 220, y: 200, w: 474, h: 28 });
  const plSw = b("pl_sw3", { x: 650, y: 205, w: 26, h: 14 });
  const plSave = b("pl_save", { x: 574, y: 420, w: 120, h: 24 });
  const plFoot = b("pl_foot", { x: 220, y: 410, w: 474, h: 36 });
  const apSaved = b("ap_saved", { x: 220, y: 20, w: 474, h: 40 });
  const apR0 = b("ap_r0", { x: 220, y: 120, w: 474, h: 40 });
  const apR1 = b("ap_r1", { x: 220, y: 160, w: 474, h: 40 });
  const apH2 = b("ap_h2", { x: 220, y: 32, w: 474, h: 20 });
  const apE = b("ap_o2", { x: 600, y: 130, w: 80, h: 14 });
  const apSave = b("ap_save", { x: 574, y: 330, w: 120, h: 24 });
  const apFoot = b("ap_foot", { x: 220, y: 320, w: 474, h: 36 });
  const liH2 = b("li_h2", { x: 220, y: 32, w: 474, h: 20 });
  const liBudget = b("li_budget", { x: 220, y: 90, w: 250, h: 70 });
  const rvPlaces = b("rv_places", { x: 220, y: 100, w: 474, h: 22 });
  const rvChanges = b("rv_changes", { x: 220, y: 260, w: 474, h: 50 });

  // ------------------------------------------------ cameras and cursor targets (fixed, not from t)
  const g = useMemo(() => {
    /** A shot that fits `box` in the band (width: `fillW` of the frame), at most `maxZ`. */
    const fit = (box: Box, maxZ = 1.9, fillW = 0.94, pin?: number): Cam => {
      const z = Math.min(maxZ, (stage.uw * fillW) / box.w, (BAND.bottom - (pin ?? BAND.top)) / box.h);
      const hw = stage.uw / 2 / z, hh = stage.uh / 2 / z;
      // `pin`: the box's top edge sits this low on the stage (else the box is centred in the band); never past the
      // window's right edge, never up into its top bar (a close shot stays inside the page)
      const cx = Math.min(box.x + box.w / 2, W.x + W.w - 2 - hw);
      const cy0 = pin === undefined ? box.y + box.h / 2 + (stage.uh / 2 - (BAND.top + BAND.bottom) / 2) / z : box.y - pin / z + hh;
      return { z, cx, cy: Math.max(cy0, W.y + W.top + 2 + hh) };
    };
    /** The wide shot: the steps list and the whole step, the window's top edge at TOP (the corner on the track colour). */
    const right = plH2.x + plH2.w + 18;   // the step card's right edge
    const home = (z: number): Cam => ({ z, cx: (nav.x + right) / 2, cy: W.y + (stage.uh / 2 - TOP) / z });
    const zHome = (stage.uw * 0.96) / (right - nav.x);
    // hook: the steps list and step 1 (title, every column, the first places); the page settles up a little into place
    const camP = home(zHome);
    const camHook0: Cam = { ...camP, cy: camP.cy - 11 };
    // Approvals: the title and the two choice rows, close
    const camA = fit(unionBox(apSaved, apH2, apR1));
    // Places, after the switch: the switched-off row (and its new hint line, +13) down to "Save and continue"
    const camPS = fit(unionBox(plR3, { ...plFoot, h: plFoot.h + 13 }), 1.9, 0.94, 6);
    // the new choice on top, down to "Save and continue"; the frame's top edge just above that row (the table's head
    // and the line under the title stay out of the shot, never cut through)
    const camS = fit(unionBox(apR0, apFoot), 1.9, 0.94, 6);
    // Working hours and Style: the wide shot again (Limits, Style and Review are clicked in the steps list)
    const camM = camP;
    // Limits: the steps list (Style is clicked there), the title and the budget box; the frame's left edge just left of
    // the steps list (the rail stays out); the line under the title and the other boxes are soft (cut by the edge)
    const lBox = unionBox(nav, liH2.w > 0 ? { ...liH2, w: liBudget.x + liBudget.w - liH2.x } : liH2, liBudget);
    const lz = Math.min(1.9, (BAND.bottom - BAND.top) / lBox.h, (stage.uw * 0.94) / lBox.w);
    const camL: Cam = { z: lz, cx: nav.x - 14 + stage.uw / 2 / lz,
      cy: Math.max(lBox.y + lBox.h / 2 + (stage.uh / 2 - (BAND.top + BAND.bottom) / 2) / lz, W.y + W.top + 2 + stage.uh / 2 / lz) };
    // Review: the five rows and Recent changes (the title is just above, out of the shot; the steps list showed it)
    const camR = fit(unionBox(rvPlaces, rvChanges));
    // the marker behind "History to read" and "Max reads it", head to the last place
    const hlP: Box = { x: plHist.x - 6, y: plHist.y - 4, w: plRead.x + plRead.w - plHist.x + 12, h: plR8.y + plR8.h - plHist.y + 6 };
    const onStep = (i: number): Pt => ({ x: st[i].x + 64, y: st[i].y + st[i].h * 0.62 });
    const either: Pt = { x: apE.x + 6, y: apE.y + apE.h * 0.62 };
    const save: Pt = { x: apSave.x + apSave.w * 0.58, y: apSave.y + apSave.h * 0.66 };
    const sw: Pt = { x: plSw.x + plSw.w * 0.55, y: plSw.y + plSw.h * 0.62 };
    const saveP: Pt = { x: plSave.x + plSave.w * 0.58, y: plSave.y + 13 + plSave.h * 0.66 };   // +13: the hint line above it
    // after the save the hand leaves the button and rests at the end of the next step's row, then clicks Limits
    const rest: Pt = { x: st[3].x + st[3].w - 22, y: st[3].y + st[3].h * 0.62 };
    return { camHook0, camP, camPS, camA, camS, camM, camL, camR, hlP, onStep, either, save, rest, sw, saveP };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  const shots: Shot[] = [
    { at: T.DRIFT, cam: g.camP, s: { vd: 3.0, bounce: 0 } },
    { at: T.CAM_PS, cam: g.camPS, s: PAN },
    { at: T.CAM_A, cam: g.camA, s: PAN },
    { at: T.CAM_S, cam: g.camS, s: PAN },
    { at: T.CAM_M, cam: g.camM, s: PAN },
    { at: T.CAM_L, cam: g.camL, s: PAN },
    { at: T.CAM_M2, cam: g.camM, s: PAN },
    { at: T.CAM_R, cam: g.camR, s: PAN },
  ];
  const cam: Cam = camAt(t, g.camHook0, shots);
  setMotion((tt) => camSpeed(tt, g.camHook0, shots, stage));

  // ------------------------------------------------ the steps list
  const on = SWAP.map((s, i) => (i === 0 ? 1 : at(t, s, 150, EASE.out)) * (i === SWAP.length - 1 ? 1 : 1 - at(t, SWAP[i + 1], 150, EASE.std)));
  const done = SWAP.map((_, i) => (i === SWAP.length - 1 ? 0 : at(t, SWAP[i + 1], 200, EASE.out)));
  const notSaved = at(t, T.CLICK_E + PRESS + 60, 200, EASE.out) * (1 - at(t, SWAP[2], 150, EASE.std));
  const notSaved0 = at(t, T.CLICK_B + PRESS + 60, 200, EASE.out) * (1 - at(t, SWAP[1], 150, EASE.std));

  // ------------------------------------------------ the steps' insides
  const hlP = at(t, T.HL_P, KIT.highlight.inMs, EASE.out) * (1 - at(t, T.CLICK_B - 250, 200, EASE.std));   // gone before the click
  const off = at(t, T.CLICK_B + PRESS, 200, EASE.out);
  const bpP = buttonPress(t, T.CLICK_PS);
  const savingP = t >= T.CLICK_PS + PRESS ? 1 : 0;
  const pick = at(t, T.CLICK_E + PRESS, 180, EASE.out);
  const bp = buttonPress(t, T.CLICK_S);
  const saving = t >= T.CLICK_S + PRESS ? 1 : 0;
  const hlH = { days: 0, start: 0, end: 0 } as Record<string, number>;
  (["days", "start", "end"] as const).forEach((k, i) => { hlH[k] = at(t, T.HL_H + i * KIT.cardIn.staggerMs, KIT.highlight.inMs, EASE.out); });
  const hlL = at(t, T.HL_L, KIT.highlight.inMs, EASE.out);
  const hlRow = at(t, T.HL_ROW, KIT.highlight.inMs, EASE.out);
  const hlR = [at(t, T.HL_R, KIT.highlight.inMs, EASE.out), at(t, T.HL_R + 250, KIT.highlight.inMs, EASE.out)];
  const SOFT: Record<string, number> = { hr_tz: 1, rv_sub: 1, rv_sum: 1, rv_places: 1 };
  // the steps list softens in the close shots (only its edge is in them), and turns sharp before the camera comes back
  const navSoft = at(t, T.CAM_A + 750, KIT.focus.ms, EASE.std) * (1 - at(t, T.CAM_M - 250, 250, EASE.std))
    + at(t, T.CAM_R + 750, KIT.focus.ms, EASE.std);
  const limSoft = at(t, T.CAM_L + 750, KIT.focus.ms, EASE.std);   // Limits leaves the shot at SWAP[4]
  SOFT.li_sub = limSoft; SOFT.li_rest = limSoft;
  const soft = (k: string) => defocus(SOFT[k] ?? 0, cam.z);

  // ------------------------------------------------ cursor: in below the steps list, then one trip per click
  const legs = [
    { at: T.GO_B, dur: 800, to: g.sw },
    { at: T.GO_PS, dur: 700, to: g.saveP },
    { at: T.GO_E, dur: 800, to: g.either },
    { at: T.GO_S, dur: 700, to: g.save },
    { at: T.REST, dur: 1000, to: g.rest },
    { at: T.GO_L, dur: 550, to: g.onStep(3) },
    { at: T.GO_Y, dur: 420, to: g.onStep(4) },
    { at: T.GO_R, dur: 420, to: g.onStep(5) },
  ];
  const curFrom: Pt = { x: g.sw.x + 60, y: g.sw.y + 150 };   // in from below the table, right
  const cur = cursorAt(t, curFrom, legs);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.CAM_R + 250, KIT.cursor.fadeMs, EASE.std));
  const presses = [T.CLICK_B, T.CLICK_PS, T.CLICK_E, T.CLICK_S, T.CLICK_L, T.CLICK_Y, T.CLICK_R];

  // ------------------------------------------------ the frame's corner (top left): logo, and Prince's chip at the start
  // the logo sits on the track colour in the wide shots; in the close shots the corner is over the page, and the logo
  // steps aside (fades with the camera move) rather than sit on the page's text
  const corner = [toWorld(cam, { x: 14, y: 12 }, stage), toWorld(cam, { x: 108, y: 50 }, stage)];
  const ox = Math.max(0, Math.min(corner[1].x, W.x + W.w) - Math.max(corner[0].x, W.x));
  const oy = Math.max(0, Math.min(corner[1].y, W.y + W.h) - Math.max(corner[0].y, W.y));
  const over = (ox * oy) / ((corner[1].x - corner[0].x) * (corner[1].y - corner[0].y));
  const logoA = 1 - clamp(0, 1, over * 2.2);
  const chipA = at(t, 350, 300, EASE.decel) * (1 - at(t, T.CUR_IN - 300, 220, EASE.std));

  const steps = [
    (s: CSSProperties) => <L1Places key="pl" style={s} off={off} primary={{ scale: bpP.scale, dark: bpP.dark, saving: savingP, t }} />,
    (s: CSSProperties) => <L1Approvals key="ap" style={s} pick={pick} saved={1} savedNote={PLACES_NOTE}
      primary={{ scale: bp.scale, dark: bp.dark, saving, t }} />,
    (s: CSSProperties) => <L1Hours key="hr" style={s} saved={1} hl={hlH} soft={soft} />,
    (s: CSSProperties) => <L1Limits key="li" style={s} hl={hlL} soft={soft} />,
    (s: CSSProperties) => <L1Style key="sy" style={s} />,
    (s: CSSProperties) => <L1Review key="rv" style={s} hl={hlR} hlRow={hlRow} soft={soft} />,
  ];

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <div className="l1-nocomp st-abs">
            <AppWindow title="Max" tabs={["Knowledge", "Setup"]} on={1} win={W} z={cam.z} composer={<></>}>
              <div className="st-abs" style={{ width: FEED.w, height: FEED.h }}>
                <div className="l1s">
                  <L1Nav on={on} done={done} notSaved={notSaved} notSaved0={notSaved0} style={defocus(navSoft, cam.z)} />
                  <div className="l1s-slot">
                    {steps.map((draw, i) => { const s = stepStyle(t, i); return s ? draw(s) : null; })}
                  </div>
                </div>
                {hlP > 0 && <span className="st-hl l1-hlp" style={{
                  left: g.hlP.x - FEED.x, top: g.hlP.y - FEED.y, width: g.hlP.w, height: g.hlP.h, borderRadius: 10,
                  transform: `scaleX(${hlP})`,
                }} />}
              </div>
            </AppWindow>
          </div>
          <Cursor p={cur} t={t} opacity={curA} pressAt={presses} />
        </Camera>

        {/* the corner (top left; top right is the voice label's): the logo held on the frame (as C6), Prince's chip */}
        {logoA > 0 && <Logo x={22} y={19} track="leads" style={{ transform: "scale(1.2)", transformOrigin: "0 0", opacity: logoA }} />}
        {chipA > 0 && (
          <p className="l1-chip" style={{ opacity: chipA, transform: `translateY(${-6 * (1 - chipA)}px)` }}>
            <Avatar who="P" />Prince<span>· team lead</span>
          </p>
        )}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="leads" line="Your team, your rules." />
      <VoiceNote stage={stage} />

      {/* layout probe: the page with every step in its final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: FEED.w, height: FEED.h }}>
        <div className="l1s">
          <L1Nav on={[1, 0, 0, 0, 0, 0]} done={[0, 0, 0, 0, 0, 0]} mk={m.mark} />
          <div className="l1s-slot">
            <L1Places mk={m.mark} />
            <L1Approvals mk={m.mark} pick={1} saved={1} savedNote={PLACES_NOTE} />
            <L1Hours mk={m.mark} saved={1} />
            <L1Limits mk={m.mark} />
            <L1Style mk={m.mark} />
            <L1Review mk={m.mark} />
          </div>
        </div>
      </div>
    </>
  );
}

export const L1: ClipDef = {
  id: "L1",
  title: "Set up in six screens",
  track: "leads",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Hook: the six steps, “Departments and chats” open" },
    { at: T.HL_P, name: "“Max reads it” lit" },
    { at: T.CLICK_B, name: "Budget channel switched off (not saved)" },
    { at: T.CLICK_PS, name: "Save and continue → Saving…" },
    { at: SWAP[1], name: "Approvals, “Saved. Max stops reading … Budget …”" },
    { at: T.CLICK_E, name: "“Either of them” (not saved)" },
    { at: T.CLICK_S, name: "Save and continue → Saving…" },
    { at: SWAP[2], name: "Working hours, “Saved.”" },
    { at: T.HL_H, name: "Days and times lit" },
    { at: T.CLICK_L, name: "Click Limits" },
    { at: T.HL_L, name: "Daily AI budget lit" },
    { at: T.CLICK_Y, name: "Click Style" },
    { at: T.CLICK_R, name: "Click Review" },
    { at: T.HL_ROW, name: "“Posting elsewhere: either of them” lit" },
    { at: T.HL_R, name: "Recent changes: both lines lit" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 2500, 4600, 7400, 8600, 10500, 12600, 16200, 18900, 20900, 22800, 26000],
  poster: 22800,
  Scene: L1Scene,
};
