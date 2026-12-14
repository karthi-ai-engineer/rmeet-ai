// C7 · Teach Max with a thumbs down · library · Memory you control (scripts v4, 10-video-scripts.md).
// A 👎 with a reason and one tick can teach Max, but only after the team lead says OK.
//
// Truth (12-truth-sheet 1.14, §4 row C7), checked in the code (read only):
// - max/app.py on_feedback_form: a 👍/👎 opens Max's own form in Teams' dialog, title "Tell Max what went wrong".
// - max/teams/cards.py feedback_form: field "What went wrong?" (placeholder "Add details (optional)"), toggle
//   "Max should do this differently next time", Submit. Teams draws an Adaptive Card Input.Toggle as a checkbox.
// - max/memory/lessons.py + agent/memory_cards.py feedback: a lesson only with a reason AND the tick; one cheap AI step
//   words it "When …, … (because …)" (AI words: the lesson is the script's expected wording).
// - Deciders: in a channel, the team's owners in it (Prince owns Product Planning). The card goes to each decider's
//   1:1 chat with Max, never to a shared place. cards.py new_lesson: "📌 New lesson for Max" · "From {Rachitaa}'s 👎
//   on {Wed 09 Dec}: "{reason}"" (strftime "%a %d %b", so the zero stays) · the lesson in an emphasis box · "Only
//   {Prince} can accept it. Lessons never change approvals or privacy." · Accept / Edit / Reject. "Similar lessons
//   already active:" only when there are some (none here).
// - After Accept the same card turns into lesson_decided: "✅ Lesson active" · the lesson · "Accepted by Prince, 15:06".
// - The asker is told in her 1:1 chat (plain message, no AI label, no thumbs): LESSON_USED_TEXT "Thanks for your
//   feedback: {Prince} accepted it as a lesson I now follow here: "{lesson}"".
// World: Prince's post e105 (Mon 30 Nov, simple names: "a supplier was a week late"). Story day Wed 9 Dec.
//
// Changes from the script:
// - No 👍 beat: one form, not two near-identical ones in 2.5 s (viewer review 16: confirm things once, payoff early).
//   The answer still shows both thumbs. The hook is the 👎 press and Max's form opening.
// - "Switch this on" → "Tick this box": Teams draws the toggle as a checkbox (teams_sim RenderedCard, Adaptive Cards).
// - Times: question and answer 15:02, the lesson card 15:05, "Accepted by Prince, 15:06", the thanks 15:06 (one
//   minute passes while Prince reads; no "sped up" mark needed).
// - Prince's lesson card is lifted (lift.up) and the scene goes on from the lifted card (no settle: the card has
//   already landed in its new state, "Lesson active").
// - Whose chat is whose: a name tag above each window (C2's device), since three screens follow each other.
//
// Voice-over (research 19; tools/make_voice.py, C7.audio.json), first person, one per beat (captions are their short
// form; "I" in the voice, "Max" in the captions). The end card is silent (Karthi, 10 Dec 2026):
//   T.SAY1  "Not quite right? Tell me."                       ("Tell me" on the 👎 press, T.PRESS)
//   T.SAY2  "Want me to learn from it? Tick this box."        ("Tick" on the tick, T.CHECK) — silence while she types
//   T.SAY3  "Your team lead sees your note,"                  ("note" as her words light up on the card, T.HL_FROM)
//   T.SAY3B "and says OK first."                              ("OK" on Accept, T.ACCEPT)
//   T.SAY4  "Then I tell you, and from now on, I do it that way."  (over the thanks message, before the slow push)
// Reading holds stay quiet: her typing (2.9-5.9 s), the lesson card between lines 3 and 4 and "Lesson active" (beats
// below: before the 10 Dec re-time; from the tick on, +650 ms).
//
// Beats (ms): 0 the channel: Prince's post, her question, Max's answer with 👍 👎 · 1500 👎 pressed · 1650 Max's
// form opens in Teams' dialog · 1980 camera in on the form · 2900 she types her reason · 6950 she ticks "Max should
// do this differently next time" · 8200 Submit · 8330 the dialog closes, her 👎 stays chosen · 9050 fade through to
// Prince's chat with Max · 9500 "📌 New lesson for Max" comes in · 10050 lift · 11100 her words light up ·
// 13700 Accept · 13850 the card turns into "✅ Lesson active" · 15650 fade through to Rachitaa's chat · 16150 Max's
// thanks comes in · 17000 "a lesson I now follow here" lights up · 17900 a slow push in (calm payoff) · 20500 end card.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C7.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, caretOn, clamp, mix, sp, typedCount, typingSchedule } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AppWindow, Avatar, Bubble, Cite, DayLine, Mention, Msg, feedBox, type Who } from "../studio/ui";
import { C7AiLine, C7Dialog, C7LessonBody, C7LessonDone } from "../studio/ui/c7-feedback";
import "./C7.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  SAY1: 400,                                      // line 1 ("Tell me" ≈ the 👎 press)
  CUR_IN: 450, CUR_GO: 500, HOVER: 1050, PRESS: 1500,
  DLG: 1650,                                      // Max's form opens in Teams' dialog (dialog.open 280 ms)
  CAM_DLG: 1980,                                  // camera in on the form (settles ≈ 2750)
  TYPE: 2900,                                     // typing (first key after the 350 ms think pause: 3250; last ≈ 5.9 s)
  SAY2: 6150,                                     // line 2 / caption 2, once she has stopped typing
  CUR2_IN: 6750, CUR2_GO: 6800, CHECK: 7600,      // the tick, on "Tick" (line 2 starts once she stops typing)
  CUR3_GO: 8150, SUBMIT: 8850, CLOSE: 8980, DOWN_ON: 9050,
  CAM_BACK: 9100,                                 // back to the channel: her 👎 stays chosen under the answer
  FADE_B: 10150,                                   // screen.fadeThrough to Prince's chat with Max
  CARD_IN: 10550, LIFT: 11100,
  SAY3: 11750, HL_FROM: 12950,                    // line 3 (the lift has settled); her words light up on "note"
  CUR4_IN: 13550, CUR4_GO: 13600, SAY3B: 14050, ACCEPT: 14750, DONE: 14900,
  FADE_C: 16450,                                  // screen.fadeThrough to Rachitaa's chat with Max
  MSG_IN: 16950, SAY4: 17300, HL_MSG: 17800, PUSH: 18700,
  END: 21250,
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- voice-over (C7.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "say1", at: T.SAY1 },     // "Not quite right? Tell me."  ("Tell me" ≈ the 👎 press)
  { id: "say2", at: T.SAY2 },     // "Want me to learn from it? Tick this box."  ("Tick" ≈ the tick)
  { id: "say3", at: T.SAY3 },     // "Your team lead sees your note,"  ("note" ≈ her words lighting up)
  { id: "say3b", at: T.SAY3B },   // "and says OK first."  ("OK" ≈ Accept)
  { id: "say4", at: T.SAY4 },     // "Then I tell you, and from now on, I do it that way."
];

// ---------------------------------------------------------------- words (code texts, truth sheet 1.14)
const PRINCE_POST = "The launch moves from Wed 20 Jan to Wed 27 Jan 2027. A supplier was a week late.";
const PRINCE_NAME = "Prince · Mon 30 Nov";
const QUESTION = "when is the launch?";
const REASON = "Say the old date too, people still use it";
const LESSON = "When a date has changed, give the old date too (because people still use it).";
const FROM: ReactNode = <>From Rachitaa's <span className="st-emoji">👎</span> on Wed 09 Dec: "{REASON}"</>;
const FOOT = "Only Prince can accept it. Lessons never change approvals or privacy.";
const ACCEPTED = "Accepted by Prince, 15:06";
const THANKS_A = "Thanks for your feedback: Prince accepted it as ";
const THANKS_KEY = "a lesson I now follow here";
const THANKS_B = `: "${LESSON}"`;
const TYPED = typingSchedule(REASON, { start: T.TYPE, cps: 17, seed: 5 });

// captions: the short form of each line (the voice says "I", the caption says "Max")
const CUES: Cue[] = [
  { text: "Not quite right? Tell Max.", from: 200, to: T.SAY2 },
  { text: "Want him to learn from it? Tick this box.", from: T.SAY2, to: T.FADE_B },
  { text: "Your team lead sees your note and says OK first.", from: T.SAY3, to: T.FADE_C },
  { text: "Then Max tells you, and does it that way.", from: T.SAY4, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
const PADX = 22;                 // feed side padding
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + margin 4
const GAP = 12;
const EDGE = 0.855;              // wide shots: the window's bottom edge at 85.5 % of the frame (caption on the pink below)
const TAG_Y = 14;                // name tags above the windows (stage units)
const PINK = (a: number) => `rgb(214 41 111 / ${0.16 * a})`;   // the memory track's pink, as a marker

// A: the channel. Narrower than look D's default so the opening shot is close enough to read.
const WA = { x: 170, y: 52, w: 620, h: 412, rail: 58, top: 48, composer: 56, pad: 22 };
const FA = feedBox(WA);
const COL_A = FA.w - PADX * 2;
// B: Prince's 1:1 chat with Max (the card sits at the top of a short chat; the window's height fits it)
const WB0 = { x: 170, y: 52, w: 620, h: 0, rail: 58, top: 48, composer: 56, pad: 22 };
const FB = feedBox({ ...WB0, h: 1000 });
const COL_B = FB.w - PADX * 2;
const CARD_W = COL_B - BODY_X - 8;
// C: Rachitaa's 1:1 chat with Max
const WC0 = { x: 200, y: 0, w: 560, h: 0, rail: 58, top: 48, composer: 56, pad: 22 };
const FC = feedBox({ ...WC0, h: 1000 });
const COL_C = FC.w - PADX * 2;
const TOP_PAD = 14;              // B and C: space above the first message

type KA = "p" | "d1" | "q" | "a";
const ORDER_A: KA[] = ["p", "d1", "q", "a"];
/** A's feed-local tops, bottom-anchored (a channel sits at its newest message). */
function stackA(h: Record<KA, number>) {
  const top = {} as Record<KA, number>;
  let bottom = FA.h - 12;
  for (let i = ORDER_A.length - 1; i >= 0; i--) { const k = ORDER_A[i]; top[k] = bottom - h[k]; bottom -= h[k] + GAP; }
  return top;
}

const Composer = ({ text = "Type a message" }: { text?: string }) => <div className="st-compose-box"><span className="st-ph">{text}</span></div>;

/** Max's answer in the channel: the words, "AI generated 👍 👎". */
function Answer({ ai, downRef }: { ai: ReactNode; downRef?: (el: HTMLElement | null) => void }) {
  return (
    <div className="c7c-bub">
      <div className="st-answer">
        <p>The launch is on <b>Wed 27 Jan 2027</b> <Cite n={1} />.</p>
        {ai ?? <C7AiLine t={0} downRef={downRef} />}
      </div>
    </div>
  );
}

/** The name tag above a window: whose chat this is. */
function Tag({ who, children, w }: { who: Who; children: ReactNode; w: number }) {
  return <p className="c7c-tag" style={{ top: TAG_Y, width: w }}><Avatar who={who} />{children}</p>;
}

// ---------------------------------------------------------------- the scene
function C7Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const HA: Record<KA, number> = {
    d1: 30,
    p: m.get("p", { x: 0, y: 0, w: COL_A, h: 78 }).h,
    q: m.get("q", { x: 0, y: 0, w: COL_A, h: 58 }).h,
    a: m.get("a", { x: 0, y: 0, w: COL_A, h: 96 }).h,
  };
  const down = m.get("down", { x: 150, y: 70, w: 24, h: 22 });
  const dlg = m.get("dlg", { x: 0, y: 0, w: 400, h: 250 });
  const box = m.get("box", { x: 20, y: 150, w: 17, h: 17 });
  const submit = m.get("submit", { x: 20, y: 200, w: 80, h: 28 });
  const lesH = m.get("lesson", { x: 0, y: 0, w: CARD_W, h: 220 }).h;
  const doneH = m.get("done", { x: 0, y: 0, w: CARD_W, h: 90 }).h;
  const accept = m.get("accept", { x: 15, y: 180, w: 70, h: 26 });
  const th = m.get("th", { x: 0, y: 0, w: COL_C, h: 100 });
  const thb = m.get("thb", { x: BODY_X, y: NAME_H, w: 404, h: 80 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    /** a camera at zoom z centred on x, the window's bottom edge (world y `bottom`) at EDGE of the frame */
    const onEdge = (z: number, cx: number, bottom: number): Cam => ({ z, cx, cy: bottom - (EDGE * stage.uh - stage.uh / 2) / z });

    // A: the channel. The answer block's 👎, the dialog centred on the window (Teams centres it on the app)
    const topA = stackA(HA);
    const aTop = FA.y + topA.a;                                             // world y of the answer block
    const downC = { x: FA.x + PADX + down.x + down.w / 2, y: aTop + down.y + down.h / 2 };
    const dlgBox: Box = { x: WA.x + WA.w / 2 - dlg.w / 2, y: WA.y + WA.h / 2 - dlg.h / 2 - 6, w: dlg.w, h: dlg.h };
    const boxC = { x: dlgBox.x + box.x + box.w / 2, y: dlgBox.y + box.y + box.h / 2 };
    const subC = { x: dlgBox.x + submit.x + submit.w * 0.55, y: dlgBox.y + submit.y + submit.h * 0.6 };
    const camA0 = onEdge(0.97, WA.x + WA.w / 2, WA.y + WA.h);
    const camA = onEdge(1.0, WA.x + WA.w / 2, WA.y + WA.h);
    // the form, close: kept below the name tag and above the caption
    const camD = frameBox(dlgBox, stage, { fill: 0.9, freeH: stage.uh * 0.76, screenY: 0.46, maxZ: 1.55 });

    // B: Prince's chat. The window fits the card; the card's box in the world
    const cardTop = TOP_PAD + NAME_H;
    const winB = { ...WB0, h: WB0.top + cardTop + lesH + 18 + WB0.composer };
    const card: Box = { x: FB.x + PADX + BODY_X, y: FB.y + cardTop, w: CARD_W, h: lesH };
    const camB = onEdge(Math.min(1.12, (EDGE * stage.uh - 50) / winB.h), winB.x + winB.w / 2, winB.y + winB.h);
    // the lift: the card rises to ~64 % of the frame width, towards the middle of the free area above the caption
    const liftS = clamp(1.06, 1.2, (KIT.lift.frameWidth * stage.uw) / (CARD_W * camB.z));
    const cardC = { x: card.x + card.w / 2, y: card.y + card.h / 2 };
    const liftDx = (camB.cx - cardC.x) * 0.6;
    const liftDy = 0.6 * (camB.cy + (0.45 - 0.5) * stage.uh / camB.z - cardC.y) + KIT.lift.dy;
    const lifted = (p: { x: number; y: number }) => ({ x: cardC.x + (p.x - cardC.x) * liftS + liftDx, y: cardC.y + (p.y - cardC.y) * liftS + liftDy });
    const accC = lifted({ x: card.x + accept.x + accept.w * 0.5, y: card.y + accept.y + accept.h * 0.62 });

    // C: Rachitaa's chat, the thanks message; the window fits it, centred a little above the frame's middle
    const hC = WC0.top + TOP_PAD + th.h + 20 + WC0.composer;
    const winC = { ...WC0, y: 0, h: hC };
    const zC = Math.min(1.5, (stage.uw * 0.86) / winC.w, (stage.uh * 0.72) / winC.h);
    const camC: Cam = { z: zC, cx: winC.x + winC.w / 2, cy: winC.y + winC.h / 2 + (0.5 - 0.46) * stage.uh / zC };
    // the payoff push: slowly in about the message's bubble (the window grows a little around it)
    const bub = { x: FC.x + PADX + thb.x + thb.w / 2, y: FC.y + TOP_PAD + thb.y + thb.h / 2 };
    const zC2 = zC * 1.05;
    const camC2: Cam = { z: zC2, cx: bub.x - (bub.x - camC.cx) * zC / zC2, cy: bub.y - (bub.y - camC.cy) * zC / zC2 };
    return { topA, downC, dlgBox, boxC, subC, camA0, camA, camD, winB, card, camB, liftS, cardC, liftDx, liftDy, accC, winC, camC, camC2 };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ which scene, and the fade-through between them
  const outA = at(t, T.FADE_B, KIT.fadeThrough.outMs, EASE.std);
  const inB = at(t, T.FADE_B + KIT.fadeThrough.outMs, KIT.fadeThrough.inMs, EASE.out);
  const outB = at(t, T.FADE_C, KIT.fadeThrough.outMs, EASE.std);
  const inC = at(t, T.FADE_C + KIT.fadeThrough.outMs, KIT.fadeThrough.inMs, EASE.out);
  const layer = (o: number, inP = 1): CSSProperties => ({
    width: stage.uw, height: stage.uh, opacity: o,
    transform: inP < 1 ? `scale(${mix(KIT.fadeThrough.scaleFrom, 1, inP)})` : undefined, transformOrigin: "50% 46%",
  });

  // ------------------------------------------------ cameras (one per scene)
  const shotsA: Shot[] = [
    { at: 0, cam: g.camA, s: { vd: 2.2, bounce: 0 } },         // a slow settle in (life without a cut)
    { at: T.CAM_DLG, cam: g.camD, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_BACK, cam: g.camA, s: { vd: 0.8, bounce: 0 } },
  ];
  const shotsC: Shot[] = [{ at: T.PUSH, cam: g.camC2, s: { vd: 2.6, bounce: 0 } }];
  const camA = camAt(t, g.camA0, shotsA);
  const camC = camAt(t, g.camC, shotsC);
  setMotion((tt) => (tt < T.FADE_B + 150 ? camSpeed(tt, g.camA0, shotsA, stage) : tt > T.FADE_C ? camSpeed(tt, g.camC, shotsC, stage) : 0));

  // ------------------------------------------------ A: the channel, the 👎 and Max's form
  const hov = at(t, T.HOVER, 150) * (1 - at(t, T.PRESS + 250, 200, EASE.std));
  const downOn = at(t, T.DOWN_ON, 260, EASE.out);
  const dOpen = at(t, T.DLG, 280, EASE.out);
  const dClose = at(t, T.CLOSE, 190, EASE.std);
  const dA = dOpen * (1 - dClose);
  const dS = dClose > 0 ? mix(1, 0.98, dClose) : mix(0.96, 1, dOpen);
  const dim = at(t, T.DLG, 350, EASE.out) * (1 - at(t, T.CLOSE + 60, 300, EASE.std));
  const n = typedCount(t, TYPED.times);
  const lastKey = n > 0 ? TYPED.times[n - 1] : T.DLG + 280;
  const focus = t >= T.DLG + 200 && t < T.CHECK;               // the field has focus until she ticks the box
  const checkHover = at(t, T.CUR2_GO + 520, 150) * (1 - at(t, T.CUR3_GO + 100, 150, EASE.std));
  const checkHl = at(t, T.CHECK + 120, KIT.highlight.inMs, EASE.out);
  const subHover = at(t, T.CUR3_GO + 420, 150);
  // cursors: to 👎 (press), hidden while she types; back for the tick and Submit
  const cur1 = cursorAt(t, { x: g.downC.x + 150, y: g.downC.y + 64 }, [{ at: T.CUR_GO, dur: 600, to: { x: g.downC.x + 1, y: g.downC.y + 2 } }]);
  const cur1A = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 320, 200, EASE.std));
  const cur2 = cursorAt(t, { x: g.boxC.x + 120, y: g.boxC.y + 58 }, [
    { at: T.CUR2_GO, dur: 600, to: { x: g.boxC.x + 1, y: g.boxC.y + 2 } },
    { at: T.CUR3_GO, dur: 560, to: g.subC },
  ]);
  const cur2A = at(t, T.CUR2_IN, KIT.cursor.fadeMs) * (1 - at(t, T.SUBMIT + 280, 200, EASE.std));

  const blkA = (k: KA): CSSProperties => ({ position: "absolute", left: PADX, top: 0, width: COL_A, transform: `translateY(${g.topA[k]}px)` });
  const ai = <C7AiLine t={t} hover={hov} press={T.PRESS} on={downOn} />;
  // the close-up on the form: the app behind softens once the camera has arrived (sharp again as the dialog closes);
  // the name tag leaves before the camera moves in (it would sit on the window's top bar)
  const appSoft = at(t, T.CAM_DLG + 800, KIT.focus.ms, EASE.std) * (1 - at(t, T.CLOSE - 100, 250, EASE.std));
  const tagA = 1 - at(t, T.CAM_DLG - 250, 250, EASE.std);

  // ------------------------------------------------ B: the lesson card, lifted; Accept; "Lesson active"
  const cin = sp(t, T.CARD_IN, KIT.cardIn.spring);
  const cinA = at(t, T.CARD_IN, KIT.cardIn.fadeMs, EASE.out);
  const grp = (k: number) => at(t, T.CARD_IN + 90 + KIT.cardIn.staggerMs * k, KIT.cardIn.groupMs, EASE.out);
  const up = sp(t, T.LIFT, KIT.lift.up);
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs);
  const bg = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs);
  const rx = KIT.lift.tiltRest * up + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up));
  const fromHl = at(t, T.HL_FROM, KIT.highlight.inMs, EASE.out);
  const accHover = at(t, T.CUR4_GO + 480, 150);
  const pM = at(t, T.DONE, KIT.morph.ms, EASE.decel);
  const boxH = mix(g.card.h, doneH, pM);
  const lesOut = 1 - at(t, T.DONE, 120, EASE.std);
  const doneIn = at(t, T.DONE + 100, 300, EASE.out);
  const recentre = ((g.card.h - doneH) / 2) * pM;      // the card shrinks about its middle while lifted
  const cur4 = cursorAt(t, { x: g.accC.x + 130, y: g.accC.y + 62 }, [{ at: T.CUR4_GO, dur: 600, to: g.accC }]);
  const cur4A = at(t, T.CUR4_IN, KIT.cursor.fadeMs) * (1 - at(t, T.ACCEPT + 350, 200, EASE.std));

  // ------------------------------------------------ C: Max's thanks
  const mi = KIT.messageIn;
  const pMsg = sp(t, T.MSG_IN, mi.spring), msgA = at(t, T.MSG_IN, mi.fadeMs, EASE.out);
  const msgHl = at(t, T.HL_MSG, KIT.highlight.inMs + 150, EASE.out);

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        {/* ---------------- A: the channel */}
        {outA < 1 && (
          <div className="st-abs" style={layer(1 - outA)}>
            <Camera cam={camA} stage={stage}>
              <AppWindow team="Product Planning" title="New models" win={WA} z={camA.z} composer={<Composer text="Start a post" />}
                style={appSoft > 0.001 ? { filter: `blur(${(KIT.focus.blurPx * 1.4 * appSoft) / camA.z}px)` } : undefined}>
                <div style={blkA("p")}><Msg who="P" name={PRINCE_NAME}><Bubble>{PRINCE_POST}</Bubble></Msg></div>
                <div style={blkA("d1")}><DayLine>Today</DayLine></div>
                <div style={blkA("q")}><Msg who="R" name="Rachitaa · 15:02"><Bubble><Mention /> {QUESTION}</Bubble></Msg></div>
                <div style={blkA("a")}><Msg who="M" name="Max · 15:02"><Answer ai={ai} /></Msg></div>
              </AppWindow>
              {/* Teams dims the app behind a dialog; Max's form sits in the middle of it */}
              {dim > 0.001 && <div className="c7c-dim" style={{ left: WA.x, top: WA.y, width: WA.w, height: WA.h, opacity: 0.36 * dim }} />}
              {dA > 0 && (
                <C7Dialog t={t} typed={REASON.slice(0, n)} focus={focus} caret={caretOn(t, lastKey)}
                  checkAt={T.CHECK} checkHl={checkHl} checkHover={checkHover}
                  submitAt={t >= T.SUBMIT ? T.SUBMIT : undefined} submitHover={subHover}
                  style={{ left: g.dlgBox.x, top: g.dlgBox.y, width: g.dlgBox.w, opacity: dA, transform: `scale(${dS})`,
                    transformOrigin: "50% 50%" }} />
              )}
              <Cursor p={cur1} t={t} pressAt={[T.PRESS]} opacity={cur1A} />
              <Cursor p={cur2} t={t} pressAt={[T.CHECK, T.SUBMIT]} opacity={cur2A} />
            </Camera>
            {tagA > 0 && <div className="st-abs" style={{ opacity: tagA }}><Tag who="R" w={stage.uw}>Rachitaa <small>in the channel</small></Tag></div>}
          </div>
        )}

        {/* ---------------- B: Prince's 1:1 chat with Max, the lesson card */}
        {inB > 0 && outB < 1 && (
          <div className="st-abs" style={layer(inB * (1 - outB), inB)}>
            <Camera cam={g.camB} stage={stage}>
              {/* app layer: blurred and pushed back while the card is lifted */}
              <div className="st-abs" style={{
                width: stage.uw, height: stage.uh,
                filter: bg > 0.001 ? `blur(${(KIT.lift.bgBlurPx * bg) / g.camB.z}px)` : undefined,
                transform: bg > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * bg})` : undefined,
                transformOrigin: `${g.cardC.x}px ${g.cardC.y}px`,
              }}>
                <AppWindow title="Max" tabs={["Chat"]} win={g.winB} z={g.camB.z} composer={<Composer />}>
                  {t >= T.CARD_IN && (
                    <div style={{ position: "absolute", left: PADX, top: TOP_PAD, width: COL_B, opacity: cinA }}>
                      <Msg who="M" name="Max · 15:05">{null}</Msg>
                    </div>
                  )}
                </AppWindow>
              </div>
              {bg > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * bg }} />}
              {/* the card: card.in in its place, then the lift */}
              {t >= T.CARD_IN && (
                <div className="st-abs" style={{
                  left: g.card.x, top: g.card.y, width: CARD_W, height: g.card.h, zIndex: 5,
                  transformOrigin: `${CARD_W / 2}px ${g.card.h / 2}px`,
                  transform: `translate(${g.liftDx * up}px, ${g.liftDy * up + recentre * g.liftS}px) scale(${mix(1, g.liftS, up)})`,
                }}>
                  <div style={{
                    position: "absolute", inset: 0, opacity: cinA, transformOrigin: `${CARD_W / 2}px ${g.card.h}px`,
                    transform: `perspective(${KIT.lift.perspective}px) rotateX(${rx}deg) translateY(${KIT.cardIn.dy * (1 - cin)}px) scale(${mix(KIT.cardIn.scaleFrom, 1, cin)})`,
                  }}>
                    <div className="st-lift-shadow" style={{ opacity: shadowA, height: boxH, bottom: "auto" }} />
                    <div className="c7c-cardbox" style={{ width: CARD_W, height: boxH }}>
                    {lesOut > 0 && (
                      <div className="c7c-cardin" style={{ width: CARD_W, opacity: lesOut, filter: lesOut < 1 ? `blur(${2 * (1 - lesOut)}px)` : undefined }}>
                        <C7LessonBody t={t} from={FROM} lesson={LESSON} foot={FOOT} fromHl={fromHl}
                          acceptAt={t >= T.ACCEPT ? T.ACCEPT : undefined} acceptHover={accHover}
                          style={{ opacity: grp(0) }} />
                      </div>
                    )}
                    {doneIn > 0 && (
                      <div className="c7c-cardin" style={{ width: CARD_W, opacity: doneIn, transform: `translateY(${4 * (1 - doneIn)}px)` }}>
                        <C7LessonDone t={t} tickAt={T.DONE + 120} lesson={LESSON} by={ACCEPTED} />
                      </div>
                    )}
                    </div>
                  </div>
                </div>
              )}
              <Cursor p={cur4} t={t} pressAt={[T.ACCEPT]} opacity={cur4A} />
            </Camera>
            <Tag who="P" w={stage.uw}>Prince <small>team lead · his chat with Max</small></Tag>
          </div>
        )}

        {/* ---------------- C: Rachitaa's 1:1 chat with Max, the thanks */}
        {inC > 0 && (
          <div className="st-abs" style={layer(inC, inC)}>
            <Camera cam={camC} stage={stage}>
              <AppWindow title="Max" tabs={["Chat"]} win={g.winC} z={camC.z} composer={<Composer />}>
                {t >= T.MSG_IN && (
                  <div style={{ position: "absolute", left: PADX, top: TOP_PAD, width: COL_C, opacity: msgA, transformOrigin: "0 0",
                    transform: `translateY(${mi.dy * (1 - pMsg)}px) scale(${mix(mi.scaleFrom, 1, pMsg)})` }}>
                    <Msg who="M" name="Max · 15:06">
                      <Bubble>{THANKS_A}<span className="c7c-hl" style={msgHl > 0 ? { backgroundImage: `linear-gradient(${PINK(1)}, ${PINK(1)})`, backgroundSize: `${100 * msgHl}% 100%` } : undefined}>{THANKS_KEY}</span>{THANKS_B}</Bubble>
                    </Msg>
                  </div>
                )}
              </AppWindow>
            </Camera>
            <Tag who="R" w={stage.uw}>Rachitaa <small>her chat with Max</small></Tag>
          </div>
        )}

        {/* the small logo, top left of the frame (top right is the voice label's), held on the stage: the camera pushes in */}
        <Logo x={22} y={19} track="memory" style={{ transform: "scale(1.2)", transformOrigin: "0 0" }} />
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="memory" line="Max learns from your team, with your OK." />
      <VoiceNote stage={stage} />

      {/* layout probe: the blocks in their first state, measured once (each block at 0,0 of the probe) */}
      <div ref={m.root} className="st-probe" aria-hidden="true">
        <div ref={m.mark("p")} style={{ width: COL_A }}><Msg who="P" name={PRINCE_NAME}><Bubble>{PRINCE_POST}</Bubble></Msg></div>
        <div ref={m.mark("q")} style={{ width: COL_A }}><Msg who="R" name="Rachitaa · 15:02"><Bubble><Mention /> {QUESTION}</Bubble></Msg></div>
        <div ref={m.mark("a")} style={{ width: COL_A }}><Msg who="M" name="Max · 15:02"><Answer ai={null} downRef={m.mark("down")} /></Msg></div>
        <div style={{ width: 400 }}><C7Dialog t={0} typed="" mk={m.mark} style={{ position: "relative", width: 400 }} /></div>
        <div style={{ width: CARD_W }}><C7LessonBody t={0} from={FROM} lesson={LESSON} foot={FOOT} mk={m.mark} /></div>
        <div style={{ width: CARD_W }}><C7LessonDone t={0} tickAt={0} lesson={LESSON} by={ACCEPTED} mk={m.mark} /></div>
        <div ref={m.mark("th")} style={{ width: COL_C }}>
          <Msg who="M" name="Max · 15:06"><Bubble innerRef={m.mark("thb")}>{THANKS_A}<span className="c7c-hl">{THANKS_KEY}</span>{THANKS_B}</Bubble></Msg>
        </div>
      </div>
    </>
  );
}

export const C7: ClipDef = {
  id: "C7",
  title: "Teach Max with a thumbs down",
  track: "memory",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "The channel: question and answer" },
    { at: T.PRESS, name: "👎 pressed" },
    { at: T.DLG, name: "Max's form opens" },
    { at: T.TYPE, name: "She types her reason" },
    { at: T.CHECK, name: "Tick: do this differently next time" },
    { at: T.SUBMIT, name: "Submit" },
    { at: T.FADE_B, name: "Prince's chat with Max" },
    { at: T.LIFT, name: "Lift: New lesson for Max" },
    { at: T.HL_FROM, name: "Her note on the card" },
    { at: T.ACCEPT, name: "Accept" },
    { at: T.DONE, name: "Lesson active" },
    { at: T.FADE_C, name: "Rachitaa's chat with Max" },
    { at: T.MSG_IN, name: "Max's thanks" },
    { at: T.PUSH, name: "Slow push in" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1500, 2600, 4800, 7750, 9250, 10450, 12250, 14600, 17250, 19650, 22150],
  poster: 12250,
  Scene: C7Scene,
};
