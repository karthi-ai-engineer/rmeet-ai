// W4 · Decisions: say it or type it, ask later · library · Keeps work moving (scripts v4, 10-video-scripts.md).
// Tell Max a decision in a meeting ("Max, note that…") or in any chat; ask later and get it back with where it was said.
//
// Truth (12-truth-sheet 1.1, 1.8, 3.5, §4 row W4), checked in the code (read only):
// - "Max, note that …" is Step 13b (committed), NOT Step 14: max/calls/called.py said_note (code, no AI) → max/calls/
//   service.py _note/_post_note: the note card is posted in the meeting chat FIRST, then Max says "Noted. It's in the
//   chat to confirm." (notes.NOTED). A note never goes through "was Max called?": no "heard" face, no chime; his face
//   only speaks the short line. So the call beat is shown, with no Step 14 part (no summary, no Save decisions).
// - The card (max/teams/call_cards.py note()): the speaker's own view "📌 Decision said in the call" · emphasis box with
//   the WHOLE heard line in quotes · "— Rachitaa, 14:06 in the call" · "Confirm to add it to the decisions log." ·
//   Confirm · Edit · Dismiss. Confirm (max/calls/notes.py note_action) logs it (decisions log, source "call") and
//   updates the same card in place: "📌 Decision logged" · what ("Northwind keeps the old price.", the words after
//   "note that", as said) · "— Rachitaa, 14:06 in the call" · "Logged by Rachitaa, 14:06". No reply message.
// - Typed (max/agent/plan_cards.py record_decision): the tool text Max must repeat, "📌 Recorded as a decision: {what}
//   (said by Rachitaa, Wed 09 Dec 2026)." In a channel the Working card shows first (after 1 s, its first line
//   "Working on it: thinking…"), then turns into the answer (AI generated, 👍 / 👎).
// - Asked later (max/agent/plan_tools.py list_decisions): answer = AI words (expected, as the script); the call
//   decision's source: title "Decision: {what}", quote = the heard line, chips [the meeting chat's name "Pricing weekly",
//   "said in the call Pricing weekly, Wed 09 Dec 2026, 14:06" cut at 28 by max/teams/answer.py = "said in the call
//   Pricing we…"], no link so no Open, the sim's plain document icon.
//
// Changes from the script, with reasons:
// - 27.9 s, not 19 s: three places (call, channel, 1:1) each get a real reading hold (viewer review 16).
// - The decision's title keeps its full stop ("Decision: Northwind keeps the old price."): `what` is the words after
//   "note that" as said, and the title is "Decision: " + what.
// - Caption 4 "Two weeks later, just ask." (the script's "Ask any time." + the jump the chip shows).
// - Corner chips: "Wed 9 Dec, 14:06" (call), "Wed 9 Dec, 15:10 · sped up" (channel), "Wed 23 Dec, 10:00 · sped up" (1:1).
// - The channel reply carries no [n] marker (truth row W4 gives the text without one).
//
// Sound (W4.audio.json; tools/make_voice.py). Meeting moment (research 19 §8, no narration over it): Rachitaa says
// "Max, note that Northwind keeps the old price." from T.R_AT (Kokoro bf_emma); Max says "Noted. It's in the chat to
// confirm." from T.SAY (af_heart, the code's NOTED). Her mic bars, his mouth and the subtitles follow the real audio.
// Narration after the meeting moment, first person, one per beat (captions are their short form, "Max" for "I"); the
// end card is silent:
//   T.CAP2   "You confirm it, and it's in the decisions log."     ("confirm" ≈ the press, T.PRESS)
//   T.CAP3   "Or just type it, in any chat."                      (her post rises in; silence while the reply is read)
//   T.CAP4   "Weeks later, just ask me."                          (her question; silence over the answer)
//   T.CAP5   "Each one shows where it was said."                  (the source has just opened)
// Silence: the channel reply (12.6-16.8 s), the 1:1 answer (18.6-21.2 s) and the lifted source (the calm payoff).
//
// Beats (ms): 0 the call, Rachitaa talking (subtitle) · 2700 camera to Max and the chat · 3550 the note card lands ·
// 3750 Max: "Noted. It's in the chat to confirm." · 6200 camera in on the card · 6950 cursor to Confirm · 7800 Confirm ·
// 7950 "📌 Decision logged" · 10400 fade through to Product Planning › New models (15:10 · sped up) · 10800 her post ·
// 11700 Working card · 12600 it turns into "📌 Recorded as a decision: …" · 13300 sweep · 16800 fade through to her 1:1
// chat (Wed 23 Dec · sped up) · 17250 "What have we decided lately?" · 17750 typing dots · 18600 the answer · 19700 a
// gentle push in · 21400 [1] opens · 21800 lift · 25250 end card (silent) · 27850 clip end.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, enter, mix, sp } from "../studio/kit";
import { MaxCharacter, type MaxScript } from "../studio/maxchar";
import { useMeasure } from "../studio/measure";
import { Subtitles, VoiceNote, type Sub } from "../studio/subtitle";
import { cuesOf, levelAt, mouthOf, speechOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./W4.audio.json";
import {
  AnswerContent, AppWindow, Bubble, Cite, DayLine, Mention, Msg, SourcePopover, Swap, WorkingCard, defocus, feedBox,
  type Source, type WorkStep,
} from "../studio/ui";
import { OwnMsg, TypingDots } from "../studio/ui/dm";
import {
  W4From, W4IconCam, W4IconChat, W4IconMic, W4IconPhone, W4IconShare, W4Listening, W4NoteDraft, W4NoteLogged, W4Person,
  W4Swap, sylLevel, syllables,
} from "../studio/ui/w4-decisions";
import "./W4.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  R_AT: 120,                                   // her line starts (her subtitle is on from frame 0: the hook)
  CAP1: 900,                                   // caption 1, a beat after her subtitle
  CAM_DUO: 2700,                               // camera to Max and the meeting chat, once her line is over (settles ≈ 3450)
  CARD: 3550,                                  // the note card lands in the meeting chat (posted first)...
  SAY: 3750,                                   // ...then Max says "Noted. It's in the chat to confirm."
  CAM_CARD: 6200,                              // camera in on the card, once he is done (settles ≈ 6950)
  CUR_GO: 6950,                                // the cursor comes in and goes to Confirm (rests 250 ms)
  CAP2: 7000,                                  // caption 2 (camera still)
  PRESS: 7800, LOGGED: 7950,                   // Confirm; the card turns into "📌 Decision logged"
  FADE: 10400,                                 // screen.fadeThrough to the channel (the camera cuts while nothing shows)
  POST: 10800, CAP3: 10850,                    // her post rises in; caption 3
  WORK: 11700,                                 // Max's Working card (a channel: after 1 s)
  ANSWER: 12600, HL: 13300,                    // the card turns into the reply; the sweep over "Recorded as a decision"
  FADE2: 16800,                                // fade through to her 1:1 chat; the chip jumps two weeks
  Q: 17250, CAP4: 17300,                       // her question; caption 4
  DOTS: 17750, ANS2: 18600,                    // typing dots grow into the answer
  CAM_POP: 19700,                              // a gentle push in on the window (settles ≈ 20450)
  CUR2_GO: 20450, HOVER: 21250, POP: 21400, CAP5: 21450, LIFT: 21800,
  END: 25250,
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)
const CUT = T.FADE + KIT.fadeThrough.outMs;    // the call is gone: the camera switches to the Teams window here

// ---------------------------------------------------------------- words (code texts; Max's answers = AI words, expected)
const HEARD = "Max, note that Northwind keeps the old price.";
const WHAT = "Northwind keeps the old price.";
const SAID = "— Rachitaa, 14:06 in the call";
const NOTED = "Noted. It's in the chat to confirm.";
const POST = "we decided: the launch post goes out one week before launch";
const CTX = "Launch to-dos: I send Northwind the new launch date by Fri 11 Dec. Prince signs off the launch deck by Fri 18 Dec. I finish the launch post by Thu 17 Dec.";
const HL_GREEN = "rgb(31 164 99 / 0.26)";
/** Max's channel reply (the tool's words); `p` sweeps the track's green over "Recorded as a decision" (highlight.sweep). */
const Recorded = ({ p = 0 }: { p?: number }) => (
  <><span className="st-emoji">📌</span> <span className="w4x-hl" style={{ backgroundImage: `linear-gradient(${HL_GREEN}, ${HL_GREEN})`, backgroundSize: `${100 * p}% 100%` }}>Recorded as a decision</span>: the launch post goes out one week before launch (said by Rachitaa, Wed 09 Dec 2026).</>
);
const ASK = "What have we decided lately?";
const STEPS: WorkStep[] = [{ at: T.WORK, doing: "thinking…", n: 1 }];
const SOURCE: Source = {
  n: 1, icon: "📄",
  title: `Decision: ${WHAT}`,
  quote: HEARD,
  chips: ["Pricing weekly", "said in the call Pricing weekly, Wed 09 Dec 2026, 14:06"],
  open: false,
};
/** The 1:1 answer (expected, AI words: the script's), `citeRef` marks [1]. */
const Decided = ({ hot = 0, citeRef }: { hot?: number; citeRef?: (el: HTMLElement | null) => void }) => (
  <>
    <span className="w4x-li">• <b>Northwind keeps the old price</b> (said in the Pricing weekly call, Wed 9 Dec, 14:06) <Cite n={1} hot={hot} innerRef={citeRef} /></span>
    <span className="w4x-li">• <b>The launch post goes out one week before launch</b> (New models, Wed 9 Dec) <Cite n={2} /></span>
  </>
);

// ---------------------------------------------------------------- the voices (W4.audio.json, tools/make_voice.py)
// In the call: Rachitaa (bf_emma) and Max's spoken note line (max/calls/notes.py NOTED), speed 1.0, no narration over
// them. After the call: Max's narration (NARRATION_SPEED). Her mic bars, his mouth and the subtitles follow the real
// audio (as M1).
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "heard", at: T.R_AT },   // Rachitaa: "Max, note that Northwind keeps the old price."
  { id: "noted", at: T.SAY },    // Max: "Noted. It's in the chat to confirm."
  { id: "cap2", at: T.CAP2 },    // "You confirm it, and it's in the decisions log."  ("confirm" ≈ the press)
  { id: "cap3", at: T.CAP3 },    // "Or just type it, in any chat."
  { id: "cap4", at: T.CAP4 },    // "Weeks later, just ask me."
  { id: "cap5", at: T.CAP5 },    // "Each one shows where it was said."
];
const R_END = speechOf(V, LINES[0]).to;
const SAY_END = speechOf(V, LINES[1]).to;
const rLevel = (t: number) => mouthOf(levelAt(t, T.R_AT, V.heard));
const mLevel = (t: number) => mouthOf(levelAt(t, T.SAY, V.noted));
const rTalk = (t: number) => at(t, T.R_AT - 300, 140, EASE.out) * (1 - at(t, R_END + 60, 220, EASE.std));
const SUBS: Sub[] = [
  { who: "Rachitaa", text: HEARD, from: -400, to: R_END + 200 },
  { who: "Max", text: NOTED, from: T.SAY - 40, to: SAY_END + 160 },
];
const FACE: MaxScript["events"] = [
  { at: 0, state: "listening" },
  { at: T.SAY / 1000, state: "speaking" },
  { at: SAY_END / 1000 + 0.1, state: "listening" },
];
const FACE_UNTIL = CUT / 1000;
const faceLevel = (s: number) => {
  const t = s * 1000;
  return t >= T.SAY && t <= SAY_END ? mLevel(t) : Math.min(1, rLevel(t) * 1.4);
};
const STATE_WORDS = [{ at: -1, word: "Listening" }, { at: T.SAY, word: "Speaking" }, { at: SAY_END + 100, word: "Listening" }];
/** Teams' lit tile while Max speaks (the sim lights it for heard / thinking / speaking; a note has only speaking). */
const litAt = (t: number) => at(t, T.SAY - 80, 180, EASE.out) * (1 - at(t, SAY_END + 100, 400, EASE.std));

const CUES: Cue[] = [
  { text: "Decided something? Tell Max.", from: T.CAP1, to: T.SAY },
  { text: "Confirm it, and it's in the decisions log.", from: T.CAP2, to: T.FADE },
  { text: "Or type it in any chat.", from: T.CAP3, to: T.FADE2 },
  { text: "Two weeks later, just ask.", from: T.CAP4, to: T.CAP5 },
  { text: "Each with where it was said.", from: T.CAP5, to: T.END },
];

// ---------------------------------------------------------------- layout (units): the call (as M1)
const CALL = { x: 86, y: 27, w: 788, h: 421, bar: 40, tools: 50, chat: 280 };
const BODY_Y = CALL.y + CALL.bar;
const BODY_H = CALL.h - CALL.bar - CALL.tools;
const PAD = 12, GAP = 8;
const IN_X = CALL.x + PAD, IN_Y = BODY_Y + PAD, IN_W = CALL.w - CALL.chat - PAD * 2, IN_H = BODY_H - PAD * 2;
const C1W = 128, CW = (IN_W - C1W - GAP * 2) / 2, RH = (IN_H - GAP) / 2;
const TILES: Record<"P" | "K" | "R" | "M", Box> = {
  P: { x: IN_X, y: IN_Y, w: C1W, h: RH },
  K: { x: IN_X, y: IN_Y + RH + GAP, w: C1W, h: RH },
  R: { x: IN_X + C1W + GAP, y: IN_Y, w: CW, h: IN_H },
  M: { x: IN_X + C1W + GAP + CW + GAP, y: IN_Y, w: CW, h: IN_H },
};
const CHAT = { x: CALL.x + CALL.w - CALL.chat, y: BODY_Y, w: CALL.chat, h: BODY_H, head: 36 };
const LIST = { x: CHAT.x, y: CHAT.y + CHAT.head, w: CHAT.w, h: CHAT.h - CHAT.head };
const NOTE_W = CHAT.w - 24;
const FROM_H = 22;                 // "Max · 14:06" line (18) + card margin (4)
const MSG_GAP = 12;
const MAX_SIZE = 150;

// ---------------------------------------------------------------- layout (units): the Teams window (as W2)
const WIN4 = { x: 180, y: 36, w: 600, h: 336, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN4);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;                 // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;                 // name line 16 + card / bubble margin 4
const CARD_W = 430;                // Max's channel message box (Working card → reply)
const ANS_MAX = 430;               // Max's 1:1 answer bubble, widest
const DOTS = { w: 64, h: 36 };
const BOTTOM = FEED.h - 12;
const POP_W = 372;

type KB = "d0" | "ctx" | "post" | "slot";
const ORDER_B: KB[] = ["d0", "ctx", "post", "slot"];
type KC = "d1" | "q" | "a";
const ORDER_C: KC[] = ["d1", "q", "a"];

/** Feed-local tops, bottom-anchored (a chat sits at its newest message); `pres` 0..1 = a message rising in from below,
 *  the list above shifting up on the same spring. */
function stack<K extends string>(order: K[], h: Record<K, number>, pres: Partial<Record<K, number>>) {
  const top = {} as Record<K, number>;
  let bottom = BOTTOM;
  for (let i = order.length - 1; i >= 0; i--) {
    const k = order[i];
    const p = pres[k] ?? 1;
    top[k] = bottom - h[k] + (1 - p) * (h[k] + 12);
    bottom -= (h[k] + 12) * p;
  }
  return top;
}

const Composer = ({ text }: { text: string }) => <div className="st-compose-box"><span className="st-ph">{text}</span></div>;
const MaxBubble = ({ children, w, h, style }: { children: ReactNode; w?: number; h?: number; style?: CSSProperties }) =>
  <div className="w4x-bub" style={{ width: w, height: h, maxWidth: w === undefined ? ANS_MAX : undefined, ...style }}>{children}</div>;
const rgbMix = (a: number[], b: number[], k: number) => `rgb(${a.map((v, i) => Math.round(mix(v, b[i], k))).join(" ")})`;

// ---------------------------------------------------------------- the scene
function W4Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const hiH = m.get("hi", { x: 0, y: 0, w: NOTE_W, h: 110 }).h;
  const ndH = m.get("nd", { x: 0, y: 0, w: NOTE_W, h: 150 }).h;
  const nlH = m.get("nl", { x: 0, y: 0, w: NOTE_W, h: 96 }).h;
  const ndBox = m.get("nd", { x: 0, y: 0, w: NOTE_W, h: 150 });
  const conf = m.get("conf", { x: 12, y: 120, w: 70, h: 24 });
  const ctxH = m.get("ctx", { x: 0, y: 0, w: COL, h: 100 }).h;
  const postH = m.get("post", { x: 0, y: 0, w: COL, h: 80 }).h;
  const workH = m.get("work", { x: 0, y: 0, w: CARD_W, h: 64 }).h;
  const ansH = m.get("ans", { x: 0, y: 0, w: CARD_W, h: 104 }).h;
  const qH = m.get("q", { x: 0, y: 0, w: COL, h: 50 }).h;
  const ans2 = m.get("ans2", { x: 0, y: 0, w: ANS_MAX, h: 130 });
  const cite = m.get("cite", { x: 200, y: 40, w: 18, h: 18 });
  const popH = m.get("pop", { x: 0, y: 0, w: POP_W, h: 150 }).h;

  // the meeting chat: the 👋 card, then the note (rises in from below and pushes the 👋 card up)
  const callStack = (pIn: number, noteH: number) => {
    let bottom = LIST.h - 12;
    const note = bottom - (FROM_H + noteH) + (1 - pIn) * (FROM_H + noteH + MSG_GAP);
    bottom -= (FROM_H + noteH + MSG_GAP) * pIn;
    return { note, hi: bottom - (FROM_H + hiH) };
  };

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    // A: the whole call, its bottom edge just above her subtitle (as M1), a little smaller so the chip and the voice
    // label sit on the green above it
    const zA = 0.85, edgeA = 400;
    const camA: Cam = { z: zA, cx: CALL.x + CALL.w / 2, cy: CALL.y + CALL.h - (edgeA - stage.uh / 2) / zA };
    // DUO: Max's tile and the meeting chat side by side: he speaks on the left while the card lands on the right
    const duo: Box = { x: TILES.M.x - 6, y: TILES.M.y, w: CHAT.x + CHAT.w - TILES.M.x + 6, h: TILES.M.h };
    const camDuo = frameBox(duo, stage, { z: 1.28, screenY: 0.385 });
    // CARD: the note card big, with Max's whole tile beside it (his badge and face never cut)
    const s1 = callStack(1, ndH);
    const noteTop = LIST.y + s1.note + FROM_H;                         // the card box's top (world)
    const cardBox: Box = { x: TILES.M.x - 8, y: noteTop - FROM_H - 8, w: CHAT.x + CHAT.w - TILES.M.x + 16, h: ndH + FROM_H + 16 };
    const camCard = frameBox(cardBox, stage, { fill: 0.94, maxZ: 1.72, screenY: 0.42 });
    const confC = { x: LIST.x + 12 + (conf.x - ndBox.x) + conf.w * 0.5, y: noteTop + (conf.y - ndBox.y) + conf.h * 0.6 };

    // B / C: the Teams window, whole: top edge under the chip, bottom edge at 85.5 % (the caption on the green below)
    const onEdge = (z: number): Cam => ({ z, cx: WIN4.x + WIN4.w / 2, cy: WIN4.y + WIN4.h - (0.855 * stage.uh - stage.uh / 2) / z });
    const zW = (0.775 * stage.uh) / WIN4.h;
    const camW0 = onEdge(zW * 0.975), camW = onEdge(zW);
    // C: the 1:1 answer, final, and the source above [1]
    const hC: Record<KC, number> = { d1: 30, q: qH, a: NAME_H + ans2.h };
    const topC = stack(ORDER_C, hC, {});
    const ansW: Box = { x: FEED.x + PADX + BODY_X, y: FEED.y + topC.a + NAME_H, w: ans2.w, h: ans2.h };
    const marker = { x: ansW.x + (cite.x - ans2.x) + cite.w / 2, y: ansW.y + (cite.y - ans2.y) + cite.h / 2 };
    const popLeft = clamp(FEED.x + 8, FEED.x + FEED.w - POP_W - 8, marker.x - POP_W * 0.4);
    const pop: Box = { x: popLeft, y: marker.y - cite.h / 2 - 8 - popH, w: POP_W, h: popH };
    // a gentle push: the window stays whole across, its bottom edge above the caption (the source lifts to the middle)
    const camPop = onEdge(1.36);
    // the lift: the source rises to ~64 % of the frame width, a little towards the middle of the free area
    const liftS = clamp(1.04, 1.18, (KIT.lift.frameWidth * stage.uw) / (POP_W * camPop.z));
    const popC = { x: pop.x + pop.w / 2, y: pop.y + pop.h / 2 };
    const liftDx = (camPop.cx - popC.x) * 0.5;
    const liftDy = 0.5 * (camPop.cy + (0.43 - 0.5) * stage.uh / camPop.z - popC.y) + KIT.lift.dy;
    return { camA, camDuo, camCard, confC, camW0, camW, camPop, marker, pop, popC, liftS, liftDx, liftDy };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera: the call, then (a cut while nothing shows) the Teams window
  const callShots: Shot[] = [
    { at: T.CAM_DUO, cam: g.camDuo, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_CARD, cam: g.camCard, s: { vd: 0.8, bounce: 0 } },
  ];
  const teamsShots: Shot[] = [
    { at: CUT, cam: g.camW, s: { vd: 3, bounce: 0 } },             // a slow drift in on the whole window
    { at: T.CAM_POP, cam: g.camPop, s: { vd: 0.8, bounce: 0 } },
  ];
  const camOf = (tt: number) => (tt < CUT ? camAt(tt, g.camA, callShots) : camAt(tt, g.camW0, teamsShots));
  const cam: Cam = camOf(t);
  setMotion((tt) => {
    const next = tt + 1000 / 60;
    if (tt < CUT && next >= CUT) return 0;                          // the cut itself is not motion
    return tt < CUT ? camSpeed(tt, g.camA, callShots, stage) : camSpeed(tt, g.camW0, teamsShots, stage);
  });
  const fs = (f: number) => defocus(f, cam.z);

  // ------------------------------------------------ A: the call at t
  const aOp = 1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);
  const lit = litAt(t);
  const voice = t >= T.SAY && t <= SAY_END ? mLevel(t) : 0;
  const elapsed = 5 * 60 + 52 + Math.floor(t / 1000);                // the call has run ~6 min (14:00 → 14:06)
  const pN = sp(t, T.CARD, KIT.cardIn.spring), nA = at(t, T.CARD, KIT.cardIn.fadeMs, EASE.out);
  const morph = at(t, T.LOGGED, KIT.morph.ms, EASE.decel);
  const noteH = mix(ndH, nlH, morph);
  const cs = callStack(pN, noteH);
  const draftA = 1 - at(t, T.LOGGED, 150, EASE.std);
  const logGroups = [0, 1].map((i) => enter(t, T.LOGGED + 140 + i * KIT.cardIn.staggerMs));
  const softCall = at(t, T.CAM_CARD + 800, KIT.focus.ms, EASE.std);  // the 👋 card and her tile soften once the camera is in
  const local = (b: Box) => ({ left: b.x - CALL.x, top: b.y - CALL.y, width: b.w, height: b.h });
  const faceKey = Math.round(Math.min(t, FACE_UNTIL * 1000));
  const cur1 = cursorAt(t, { x: g.confC.x + 120, y: g.confC.y + 70 }, [{ at: T.CUR_GO, dur: 600, to: g.confC }]);
  const cur1A = at(t, T.CUR_GO, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 350, 200, EASE.std));

  // ------------------------------------------------ B / C: the Teams window (one shell; the two screens fade through)
  const winIn = at(t, CUT, KIT.fadeThrough.inMs, EASE.out);
  const winScale = mix(0.96, 1, winIn);
  const bOp = 1 - at(t, T.FADE2, KIT.fadeThrough.outMs, EASE.std);
  const cIn = at(t, T.FADE2 + KIT.fadeThrough.outMs, KIT.fadeThrough.inMs, EASE.out);
  const mi = KIT.messageIn;

  // B: the channel
  const pPost = sp(t, T.POST, mi.spring), postA = at(t, T.POST, mi.fadeMs, EASE.out);
  const pSlot = sp(t, T.WORK, KIT.cardIn.spring), slotA = at(t, T.WORK, KIT.cardIn.fadeMs, EASE.out);
  const pM = at(t, T.ANSWER, KIT.morph.ms, EASE.decel);
  const boxH = mix(workH, ansH, pM);
  const hB: Record<KB, number> = { d0: 30, ctx: ctxH, post: postH, slot: NAME_H + boxH };
  const topB = stack(ORDER_B, hB, { post: pPost, slot: pSlot });
  const workOut = 1 - at(t, T.ANSWER, 150, EASE.std);
  const ansIn = at(t, T.ANSWER + 140, 300, EASE.out), aiIn = at(t, T.ANSWER + 195, 300, EASE.out);
  const hl = at(t, T.HL, 700, EASE.inOut);
  const shadow = `0 ${mix(10, 1, pM)}px ${mix(26, 2, pM)}px ${mix(-16, 0, pM)}px rgb(20 22 27 / ${mix(0.4, 0.07, pM)})`;

  // C: the 1:1 chat
  const pQ = sp(t, T.Q, mi.spring), qA = at(t, T.Q, mi.fadeMs, EASE.out);
  const pA = sp(t, T.DOTS, mi.spring), aA = at(t, T.DOTS, mi.fadeMs, EASE.out);
  const pG = sp(t, T.ANS2, mi.spring);
  const bw = mix(DOTS.w, ans2.w, pG), bh = mix(DOTS.h, ans2.h, pG);
  const dotsA = 1 - at(t, T.ANS2, 120, EASE.std);
  const txtA = at(t, T.ANS2 + 150, mi.fadeMs, EASE.out), aiA = at(t, T.ANS2 + 220, mi.fadeMs, EASE.out);
  const hC: Record<KC, number> = { d1: 30, q: qH, a: NAME_H + bh };
  const topC = stack(ORDER_C, hC, { q: pQ, a: pA });

  // the source: hover on [1], it opens from it and lifts (the chat blurs and dims behind), held into the end card
  const hot = at(t, T.HOVER, 150);
  const popOpen = at(t, T.POP, KIT.menu.openMs, EASE.out);
  const up = sp(t, T.LIFT, KIT.lift.up);
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs);
  const bg = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs);
  const rx = KIT.lift.tiltRest * up + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up));
  const originX = g.marker.x - g.pop.x;
  const cur2 = cursorAt(t, { x: g.marker.x + 140, y: g.marker.y + 80 }, [{ at: T.CUR2_GO, dur: 550, to: { x: g.marker.x + 1, y: g.marker.y + 2 } }]);
  const cur2A = at(t, T.CUR2_GO, KIT.cursor.fadeMs) * (1 - at(t, T.LIFT + 300, 250, EASE.std));

  const blk = (topY: number, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${topY}px)${more ? " " + more : ""}`,
  });
  const rise = (p: number, dy: number, s0: number = mi.scaleFrom) => `translateY(${dy * (1 - p)}px) scale(${mix(s0, 1, p)})`;

  // ------------------------------------------------ the logo and the corner chip (on the frame, top left)
  // the logo sits on the green in the wide shots; zoomed in it would sit on the window, so it steps out (as the chip)
  const logoA = Math.min(1 - at(t, T.CAM_DUO, 250, EASE.std) + at(t, CUT, 300, EASE.out), 1 - at(t, T.CAM_POP, 250, EASE.std));
  const chip = Math.min(
    at(t, 150, 300, EASE.decel),
    1 - at(t, T.CAM_DUO, 250, EASE.std) + at(t, CUT + 200, 300, EASE.out),
    1 - at(t, T.CAM_POP, 250, EASE.std),
  );
  const fast = at(t, CUT + 450, 250, EASE.out);

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* ---------------- A: the call ---------------- */}
          {aOp > 0 && (
            <div className="st-abs" style={{ width: stage.uw, height: stage.uh, opacity: aOp }}>
              <div className="mt-shadow" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }} />
              <div className="mt-call" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }}>
                <div className="mt-bar" style={{ height: CALL.bar }}>
                  <span className="mt-dot" />
                  <strong>Pricing weekly</strong>
                  <span className="mt-time">{String(Math.floor(elapsed / 60)).padStart(2, "0")}:{String(elapsed % 60).padStart(2, "0")}</span>
                </div>

                <W4Person who="P" box={local(TILES.P)} />
                <W4Person who="K" box={local(TILES.K)} />
                <W4Person who="R" box={local(TILES.R)} micOn level={rLevel(t)} talk={rTalk(t)} style={fs(softCall)} />

                {/* Max's tile: lit orange while he speaks, his mouth with his voice */}
                <div className="mt-tile" style={{ ...local(TILES.M), overflow: "visible" }}>
                  <div style={{ marginTop: -26 }}>
                    <MaxCharacter key={faceKey} size={MAX_SIZE} onDark interactive={false} reducedMotion={false} listenStyle="ripple"
                      script={{ t: Math.min(t, FACE_UNTIL * 1000) / 1000, events: FACE, level: faceLevel, until: FACE_UNTIL, preroll: 2 }} />
                  </div>
                  <W4Swap t={t} className="mt-state" style={{
                    transform: "translateX(-50%)",
                    background: rgbMix([46, 50, 60], [247, 99, 12], lit), color: rgbMix([233, 234, 238], [20, 22, 27], lit),
                  }} items={STATE_WORDS.map((s) => ({ at: s.at, node: s.word }))} />
                  <span className="mt-name"><span className="mt-tag">AI</span> Max</span>
                  <span className="mt-ring" style={{
                    opacity: lit,
                    boxShadow: `inset 0 0 0 3px var(--orange), 0 0 0 ${4 + 6 * voice}px rgb(247 99 12 / ${0.16 + 0.22 * voice})`,
                  }} />
                </div>

                {/* the meeting chat */}
                <div className="mt-chat" style={local({ x: CHAT.x, y: CHAT.y, w: CHAT.w, h: CHAT.h })}>
                  <div className="mt-chat-head">Chat <span>Files</span></div>
                  <div className="mt-list" style={{ top: CHAT.head, height: LIST.h }}>
                    <div className="mt-msg" style={{ top: 0, width: NOTE_W, transform: `translateY(${cs.hi}px)`, ...fs(softCall) }}>
                      <W4From time="14:00" />
                      <W4Listening t={t} />
                    </div>
                    {t >= T.CARD && (
                      <div className="mt-msg" style={{
                        top: 0, width: NOTE_W, transformOrigin: "0 100%", opacity: nA,
                        transform: `translateY(${cs.note + KIT.cardIn.dy * (1 - pN)}px) scale(${mix(KIT.cardIn.scaleFrom, 1, pN)})`,
                      }}>
                        <W4From time="14:06" />
                        <div className="w4-box" style={{ width: NOTE_W, height: noteH }}>
                          {draftA > 0 && (
                            <div style={{ position: "absolute", left: 0, top: 0, width: NOTE_W, opacity: draftA,
                              filter: draftA < 1 ? `blur(${2 * (1 - draftA)}px)` : undefined }}>
                              <W4NoteDraft t={t} quote={HEARD} said={SAID} pressAt={T.PRESS} />
                            </div>
                          )}
                          {t >= T.LOGGED + 140 && (
                            <div style={{ position: "absolute", left: 0, top: 0, width: NOTE_W }}>
                              <W4NoteLogged what={WHAT} said={SAID} by="Logged by Rachitaa, 14:06" groups={logGroups} />
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                </div>

                <div className="mt-tools" style={{ height: CALL.tools }}>
                  <span className="mt-tool"><W4IconMic /></span>{/* her own view: she is unmuted */}
                  <span className="mt-tool"><W4IconCam /></span>
                  <span className="mt-tool"><W4IconShare /></span>
                  <span className="mt-tool on"><W4IconChat /></span>
                  <span className="mt-tool leave"><W4IconPhone /></span>
                </div>
              </div>
              <Cursor p={cur1} t={t} pressAt={[T.PRESS]} opacity={cur1A} />
            </div>
          )}

          {/* ---------------- B / C: the Teams window ---------------- */}
          {winIn > 0 && (
            <div className="st-abs" style={{ width: stage.uw, height: stage.uh, opacity: winIn,
              transform: winScale !== 1 ? `scale(${winScale})` : undefined, transformOrigin: `${WIN4.x + WIN4.w / 2}px ${WIN4.y + WIN4.h / 2}px` }}>
              {/* app layer: blurred and pushed back while the source is lifted */}
              <div className="st-abs" style={{
                width: stage.uw, height: stage.uh,
                filter: bg > 0.001 ? `blur(${(KIT.lift.bgBlurPx * bg) / cam.z}px)` : undefined,
                transform: bg > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * bg})` : undefined,
                transformOrigin: `${g.popC.x}px ${g.popC.y}px`,
              }}>
                <div className="st-abs" style={{ isolation: "isolate" }}><AppWindow title="" tabs={[]} win={WIN4} composer={<div />}>{null}</AppWindow></div>

                {bOp > 0 && (
                  <div className="w4x-ns st-abs" style={{ opacity: bOp, isolation: "isolate" }}>
                    <AppWindow team="Product Planning" title="New models" tabs={["Posts", "Files", "Plans"]} win={WIN4} z={cam.z} composer={<Composer text="Start a post" />}>
                      <div style={blk(topB.d0, fs(1))}><DayLine>Today</DayLine></div>
                      <div style={blk(topB.ctx, fs(1))}><Msg who="R" name="Rachitaa · 10:09"><Bubble>{CTX}</Bubble></Msg></div>
                      {t >= T.POST && (
                        <div style={blk(topB.post, { opacity: postA, transformOrigin: "0 100%" }, rise(pPost, mi.dy))}>
                          <Msg who="R" name="Rachitaa · 15:10"><Bubble><Mention /> {POST}</Bubble></Msg>
                        </div>
                      )}
                      {t >= T.WORK && (
                        <div style={blk(topB.slot, { opacity: slotA, transformOrigin: "0 100%" }, rise(pSlot, KIT.cardIn.dy, KIT.cardIn.scaleFrom))}>
                          <Msg who="M" name="Max · 15:10">
                            <div style={{ position: "relative", marginTop: 4, width: CARD_W, height: boxH }}>
                              <div className="st-morph" style={{ width: CARD_W, height: boxH, borderRadius: mix(16, 14, pM), boxShadow: shadow }} />
                              {workOut > 0 && (
                                <div className="st-morph-c" style={{ width: CARD_W, opacity: workOut, filter: workOut < 1 ? `blur(${2 * (1 - workOut)}px)` : undefined }}>
                                  <WorkingCard t={t} steps={STEPS} />
                                </div>
                              )}
                              {ansIn > 0 && (
                                <div className="st-morph-c" style={{ width: CARD_W }}>
                                  <AnswerContent textStyle={{ opacity: ansIn, transform: `translateY(${4 * (1 - ansIn)}px)` }}
                                    aiStyle={{ opacity: aiIn, transform: `translateY(${4 * (1 - aiIn)}px)` }}><Recorded p={hl} /></AnswerContent>
                                </div>
                              )}
                            </div>
                          </Msg>
                        </div>
                      )}
                    </AppWindow>
                  </div>
                )}

                {cIn > 0 && (
                  <div className="w4x-ns w4x-chat st-abs" style={{ opacity: cIn, isolation: "isolate" }}>
                    <AppWindow title="Max" tabs={["Chat", "Files"]} win={WIN4} z={cam.z} composer={<Composer text="Type a message" />}>
                      <div className="st-abs" style={{ width: FEED.w, height: FEED.h, transform: cIn < 1 ? `scale(${mix(0.96, 1, cIn)})` : undefined,
                        transformOrigin: `${FEED.w / 2}px ${FEED.h * 0.7}px` }}>
                        <div style={blk(topC.d1)}><DayLine>Today</DayLine></div>
                        {t >= T.Q && (
                          <div style={blk(topC.q, { opacity: qA, transformOrigin: "100% 100%" }, rise(pQ, 16))}>
                            <OwnMsg time="10:00">{ASK}</OwnMsg>
                          </div>
                        )}
                        {t >= T.DOTS && (
                          <div style={blk(topC.a, { opacity: aA, transformOrigin: "0 100%" }, rise(pA, mi.dy))}>
                            <Msg who="M" name="Max · 10:00">
                              <MaxBubble w={bw} h={bh}>
                                {dotsA > 0 && <TypingDots t={t} style={{ opacity: dotsA }} />}
                                {txtA > 0 && (
                                  <div className="w4x-ans" style={{ position: "absolute", left: 0, top: 0, width: ans2.w }}>
                                    <AnswerContent textStyle={{ opacity: txtA, transform: `translateY(${4 * (1 - txtA)}px)` }}
                                      aiStyle={{ opacity: aiA, transform: `translateY(${4 * (1 - aiA)}px)` }}>
                                      <Decided hot={hot} />
                                    </AnswerContent>
                                  </div>
                                )}
                              </MaxBubble>
                            </Msg>
                          </div>
                        )}
                      </div>
                    </AppWindow>
                  </div>
                )}
              </div>

              {/* dim behind the lifted source, then the source: opens from [1], lifts, stays */}
              {bg > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * bg }} />}
              {popOpen > 0 && (
                <div className="st-abs" style={{
                  left: g.pop.x, top: g.pop.y, width: POP_W, height: g.pop.h, zIndex: 5,
                  transformOrigin: `${POP_W / 2}px ${g.pop.h / 2}px`,
                  transform: `translate(${g.liftDx * up}px, ${g.liftDy * up}px) scale(${mix(1, g.liftS, up)})`,
                }}>
                  <div style={{
                    position: "absolute", inset: 0, opacity: popOpen,
                    transformOrigin: `${originX}px ${g.pop.h + 8}px`,
                    transform: `perspective(${KIT.lift.perspective}px) rotateX(${rx}deg) scale(${mix(KIT.menu.scaleFrom, 1, popOpen)})`,
                  }}>
                    <div className="st-lift-shadow" style={{ opacity: shadowA }} />
                    <SourcePopover t={t} src={SOURCE} />
                  </div>
                </div>
              )}
              <Cursor p={cur2} t={t} opacity={cur2A} />
            </div>
          )}
        </Camera>

        {/* the small logo and the corner chip, top left of the frame (top right is the voice label's) */}
        {logoA > 0.001 && <Logo x={12} y={14} track="follow" style={{ opacity: Math.min(1, logoA) }} />}
        {chip > 0 && (
          <p className="st-when w4x-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>
            <Swap t={t} items={[
              { at: -1, node: <>Wed 9 Dec, 14:06</> },
              { at: CUT, node: <>Wed 9 Dec, 15:10</> },
              { at: T.FADE2 + 150, node: <>Wed 23 Dec, 10:00</> },
            ]} />
            {fast > 0 && (
              <span className="w4x-fast" style={{ opacity: fast }}>
                <svg width="13" height="9" viewBox="0 0 13 9" aria-hidden="true"><path d="M0 0 L6 4.5 L0 9 Z M6.5 0 L12.5 4.5 L6.5 9 Z" fill="currentColor" /></svg>
                sped up
              </span>
            )}
          </p>
        )}
      </div>

      <Subtitles t={t} subs={SUBS} stage={stage} />
      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="follow" line="Never ask “what did we decide?” twice." />
      <VoiceNote stage={stage} text="Computer-generated voices" />

      {/* layout probe: the blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe w4x-chat" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("hi")} style={{ width: NOTE_W }}><W4Listening t={0} /></div>
        <div ref={m.mark("nd")} className="w4-box" style={{ width: NOTE_W }}><W4NoteDraft t={0} quote={HEARD} said={SAID} confirmRef={m.mark("conf")} /></div>
        <div ref={m.mark("nl")} className="w4-box" style={{ width: NOTE_W }}><W4NoteLogged what={WHAT} said={SAID} by="Logged by Rachitaa, 14:06" /></div>
        <div ref={m.mark("ctx")} style={{ width: COL }}><Msg who="R" name="Rachitaa · 10:09"><Bubble>{CTX}</Bubble></Msg></div>
        <div ref={m.mark("post")} style={{ width: COL }}><Msg who="R" name="Rachitaa · 15:10"><Bubble><Mention /> {POST}</Bubble></Msg></div>
        <div ref={m.mark("work")} style={{ width: CARD_W }}><WorkingCard t={T.WORK + 500} steps={STEPS} /></div>
        <div ref={m.mark("ans")} style={{ width: CARD_W }}><AnswerContent><Recorded /></AnswerContent></div>
        <div ref={m.mark("q")} style={{ width: COL }}><OwnMsg time="10:00">{ASK}</OwnMsg></div>
        <div ref={m.mark("ans2")} className="w4x-ans" style={{ display: "inline-block", maxWidth: ANS_MAX }}>
          <AnswerContent><Decided citeRef={m.mark("cite")} /></AnswerContent>
        </div>
        <div ref={m.mark("pop")} style={{ width: POP_W }}><SourcePopover t={0} src={SOURCE} style={{ position: "relative" }} /></div>
      </div>
    </>
  );
}

export const W4: ClipDef = {
  id: "W4",
  title: "Decisions: say it or type it, ask later",
  track: "follow",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Rachitaa: “Max, note that…”" },
    { at: T.CAM_DUO, name: "Camera: Max and the chat" },
    { at: T.CARD, name: "Note card in the meeting chat" },
    { at: T.SAY, name: "Max: “Noted. It's in the chat to confirm.”" },
    { at: T.CAM_CARD, name: "Camera: the card" },
    { at: T.PRESS, name: "Confirm" },
    { at: T.LOGGED, name: "📌 Decision logged" },
    { at: T.FADE, name: "Fade through: New models (sped up)" },
    { at: T.POST, name: "Her post: “we decided: …”" },
    { at: T.WORK, name: "Working card" },
    { at: T.ANSWER, name: "📌 Recorded as a decision" },
    { at: T.FADE2, name: "Fade through: 1:1, two weeks later" },
    { at: T.Q, name: "“What have we decided lately?”" },
    { at: T.ANS2, name: "The answer, with sources" },
    { at: T.CAM_POP, name: "Camera: the answer" },
    { at: T.POP, name: "Source [1] opens" },
    { at: T.LIFT, name: "Lift: said in the call" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 2000, 4000, 6800, 8200, 10400, 12800, 15500, 17500, 19000, 22500, 26000],
  poster: 22500,
  Scene: W4Scene,
};
