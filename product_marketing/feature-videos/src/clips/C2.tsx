// C2 · Same question, different person · best-of · You stay in control (scripts v4, 10-video-scripts.md).
// Max answers only from what the asker may see, and never hints that more exists.
// Split screen: Prince's 1:1 chat with Max (left), Rachitaa's (right). Both ask "What's the code name of the supplier
// deal?". Texts: truth sheet 12 (1.1 answer + popover + not-found rule; §4 row C2). Answers are the script's
// "expected, AI words". Rachitaa's not-found starts with 🔍 and has no source and no hint (truth rule 11).
// Source = world fact F100 / event e304: Prince's post in Product Planning > Budget, working day -12 = Mon 23 Nov 2026,
// shown with the simple names ("BLUEHERON" → Project Falcon, "the GPU deal" → the supplier deal). The post's second
// sentence (a budget in the local currency) is left out of the quote: no local currency on screen.
// A quick 1:1 answer has typing dots, no Working card (truth rule 2). The clip opens while Max is typing.
//
// Voice-over (research 19; viewer review 16, second round: the first seconds read as "Max failed for her"): the rule
// comes FIRST, said over the two answers popping in ("I only search what each person is allowed to see."), then why
// each answer is right: Prince is in the Budget channel; Rachitaa isn't, "for her, it doesn't exist". Her real text
// "🔍 I couldn't find a code name for the supplier deal." stays (truth rule 11); the voice makes it read as correct.
//
// Beats (ms): 0 both questions sent, Max typing in both · 400 / 650 the two answers (voice: the rule) · 3100 camera to
// Prince's answer · 4450 popover from [1] (hover) · 5500 the place chip lights on "Budget channel" · 8650 popover
// closes · 8900 camera to Rachitaa's answer · 12000 highlight on "for her, it doesn't exist" · 14300 camera out to
// both · 19100 end card.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, unionBox, type Box, type Cam } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C2.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AnswerContent, AppWindow, Avatar, Cite, DayLine, Msg, SourcePopover, defocus, feedBox, type Source } from "../studio/ui";
import { OwnMsg, TypingDots } from "../studio/ui/dm";
import "./C2.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  L_ANS: 400, R_ANS: 650,
  CAM_L: 3100,
  CUR_IN: 3700, CUR_GO: 3750, HOVER: 4350, POP: 4450,
  CHIP: 5500,
  CUR_OUT: 8500, POP_CLOSE: 8650,
  CAM_R: 8900, HL: 12000,
  CAM_W: 14300,
  END: 19100,
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line; the line, the call to action

// ---------------------------------------------------------------- voice-over (C2.audio.json)
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "rule", at: 300 },                       // "I only search what each person is allowed to see."
  { id: "prince", at: T.POP + 150 },             // "Prince is in the Budget channel, so he gets the answer." (chip lights on "Budget")
  { id: "rachitaa", at: T.CAM_R + 1000 },        // "Rachitaa isn't in that channel. For her, it doesn't exist." (highlight on the 2nd sentence)
  { id: "wide", at: T.CAM_W + 1000 },            // "Same question. Two right answers. No hints."
  { id: "end", at: T.END + KIT.endCard.sayMs },  // "Max. Your AI teammate in Teams."
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (truth sheet + script)
const QUESTION = "What's the code name of the supplier deal?";
const SOURCE: Source = {
  n: 1, icon: "💬",
  title: "Product Planning > Budget: thread started by Prince on 2026-11-23",
  quote: "Private for now: we call the supplier deal Project Falcon.",
  chips: ["Product Planning > Budget", "Mon 23 Nov 2026"],
  open: true,
};
const ANSWER_L = <>The supplier deal's code name is <b>Project Falcon</b> </>;   // + [1] + "."
const ANSWER_R = "🔍 I couldn't find a code name for the supplier deal.";
// captions: the short form of each spoken line, in with its voice (the rule first)
const CUES: Cue[] = [
  { text: "Max only searches what each person may see.", from: 200, to: AT.prince },
  { text: "Prince is in the Budget channel.", from: AT.prince, to: AT.rachitaa },
  { text: "Rachitaa isn't. For her, it doesn't exist.", from: AT.rachitaa, to: AT.wide },
  { text: "Same question. Two right answers. No hints.", from: AT.wide, to: T.END },
];

// ---------------------------------------------------------------- layout (units): two 1:1 chats side by side
const WIN_W = 424, WIN_H = 372, WIN_GAP = 24, WIN_Y = 64;
const WIN_LX = (960 - (WIN_W * 2 + WIN_GAP)) / 2;
const win = (x: number) => ({ x, y: WIN_Y, w: WIN_W, h: WIN_H, rail: 0, top: 48, composer: 56, pad: 18 });
const WL = win(WIN_LX), WR = win(WIN_LX + WIN_W + WIN_GAP);
const FL = feedBox(WL), FR = feedBox(WR);
const PADX = 18;                 // feed side padding
const COL = FL.w - PADX * 2;     // content column
const BODY_X = PADX + 40;        // Max's message body x (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + 4
const ANS_MAX = 316;             // Max's answer bubble, widest
const DOTS = { w: 64, h: 36 };   // the typing bubble
const GAP = 14;
const BOTTOM = FL.h - 14;
const POP_W = 372;
const BUBBLE_SHADOW = "0 1px 2px rgb(20 22 27 / 0.06)";

type Side = "L" | "R";
const PAN = { vd: 0.85, bounce: 0 };

/** Feed-local tops of the day line, the question and Max's message, given the message's box height. */
function stack(qH: number, boxH: number) {
  const slot = BOTTOM - (NAME_H + boxH);
  const q = slot - GAP - qH;
  const d = q - GAP + 2 - 30;
  return { d, q, slot };
}

/** Focus: which windows are sharp. The others fade to soft over KIT.focus.ms.
 *  (a window turns sharp before the camera moves to it; the other softens only after the camera has arrived) */
const FOCUS: { at: number; sharp: Side[] }[] = [
  { at: 0, sharp: ["L", "R"] },
  { at: T.CAM_L + 750, sharp: ["L"] },
  { at: T.CAM_R - 250, sharp: ["L", "R"] },
  { at: T.CAM_R + 950, sharp: ["R"] },
  { at: T.CAM_W - 250, sharp: ["L", "R"] },
];
function soft(t: number, k: Side): number {
  let f = FOCUS[0].sharp.includes(k) ? 0 : 1;
  for (let i = 1; i < FOCUS.length; i++) f = mix(f, FOCUS[i].sharp.includes(k) ? 0 : 1, at(t, FOCUS[i].at, KIT.focus.ms, EASE.std));
  return f;
}

function C2Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const qH = m.get("q", { x: 0, y: 0, w: COL, h: 62 }).h;
  const qB = m.get("qb", { x: COL - 300, y: 20, w: 300, h: 42 });
  const ans = { L: m.get("ansL", { x: 0, y: 0, w: ANS_MAX, h: 84 }), R: m.get("ansR", { x: 0, y: 0, w: ANS_MAX, h: 84 }) };
  const cite = m.get("cite", { x: 250, y: 10, w: 18, h: 18 });
  const popH = m.get("pop", { x: 0, y: 0, w: POP_W, h: 170 }).h;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const topL = stack(qH, ans.L.h), topR = stack(qH, ans.R.h);
    const bodyL: Box = { x: FL.x + BODY_X, y: FL.y + topL.slot + NAME_H, w: ans.L.w, h: ans.L.h };
    const bodyR: Box = { x: FR.x + BODY_X, y: FR.y + topR.slot + NAME_H, w: ans.R.w, h: ans.R.h };
    const marker = { x: bodyL.x + cite.x + cite.w / 2, y: bodyL.y + cite.y + cite.h / 2 };
    // at the window's right edge, so Max's avatar stays clear
    const popLeft = FL.x + FL.w - POP_W - 12;
    // above the whole answer (the [1] sits on its second line), over the name line and the question
    const pop: Box = { x: popLeft, y: bodyL.y - 6 - popH, w: POP_W, h: popH };
    const slotL: Box = { x: FL.x + PADX, y: FL.y + topL.slot, w: 40 + ans.L.w, h: NAME_H + ans.L.h };
    const qR: Box = { x: FR.x + PADX + qB.x, y: FR.y + topR.q, w: qB.w, h: qH };
    const slotR: Box = { x: FR.x + PADX, y: FR.y + topR.slot, w: 40 + ans.R.w, h: NAME_H + ans.R.h };

    // A / W: both chats, the name tags above them, the caption on the background below
    const camA: Cam = { z: 1, cx: stage.uw / 2, cy: stage.uh / 2 };
    // L: Prince's answer with room above it for the popover
    const camL = frameBox(unionBox(pop, slotL), stage, { fill: 0.88, maxZ: 1.9, screenY: 0.45 });
    // R: Rachitaa's question and answer, close
    const camR = frameBox(unionBox(qR, slotR), stage, { fill: 0.9, maxZ: 1.9, screenY: 0.47 });
    return { topL, topR, bodyL, bodyR, marker, pop, slotR, camA, camL, camR };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots = [
    { at: T.CAM_L, cam: g.camL },
    { at: T.CAM_R, cam: g.camR, s: PAN },     // the long moves a little slower (less ghosting in the motion blur)
    { at: T.CAM_W, cam: g.camA, s: PAN },
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));

  // ------------------------------------------------ the popover (hover on [1] opens it; hover-out closes it)
  const hot = at(t, T.HOVER, 150) * (1 - at(t, T.POP_CLOSE, 150, EASE.std));
  const popOpen = at(t, T.POP, KIT.menu.openMs, EASE.out);
  const popA = popOpen * (1 - at(t, T.POP_CLOSE, KIT.menu.closeMs, EASE.std));
  const chipHl = at(t, T.CHIP, KIT.highlight.inMs, EASE.out);
  const originX = g.marker.x - g.pop.x;

  // cursor: in beside the answer, to [1] (hover), rest, then away (hover-out), hidden
  const curStart = { x: g.marker.x + 120, y: g.marker.y + 70 };
  const cur = cursorAt(t, curStart, [
    { at: T.CUR_GO, dur: 600, to: { x: g.marker.x + 3, y: g.marker.y + 4 } },
    { at: T.CUR_OUT, dur: 450, to: { x: g.marker.x + 150, y: g.marker.y + 10 } },
  ]);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.CUR_OUT + 250, 200, EASE.std));

  // highlight behind Rachitaa's answer: sweeps in from the left, fades out before the camera leaves
  const hl = at(t, T.HL, KIT.highlight.inMs, EASE.out);
  const hlA = 1 - at(t, T.CAM_W - 450, KIT.highlight.outMs, EASE.std);

  /** One chat's feed at time t: day line, the question (sent), Max typing → his answer (message.in, box grows). */
  const feed = (s: Side) => {
    const a = ans[s];
    const start = s === "L" ? T.L_ANS : T.R_ANS;
    const p = sp(t, start, KIT.messageIn.spring);
    const boxW = mix(DOTS.w, a.w, p), boxH = mix(DOTS.h, a.h, p);
    const top = stack(qH, boxH);
    const dotsA = 1 - at(t, start, 120, EASE.std);
    // the words come in once the bubble has mostly grown (content cross-fades in the middle of the morph)
    const txtA = at(t, start + 150, KIT.messageIn.fadeMs, EASE.out);
    const aiA = at(t, start + 220, KIT.messageIn.fadeMs, EASE.out);
    const blk = (y: number, extra?: CSSProperties): CSSProperties => ({
      position: "absolute", left: PADX, top: 0, width: COL, transform: `translateY(${y}px)`, ...extra,
    });
    return (
      <>
        {s === "R" && hl > 0 && hlA > 0 && <span className="st-hl" style={{
          left: PADX - 9, top: 0, width: 40 + a.w + 18, height: NAME_H + a.h + 14,
          background: `rgb(47 91 234 / ${KIT.highlight.alpha})`, opacity: hlA, transform: `translateY(${top.slot - 7}px) scaleX(${hl})`,
        }} />}
        <div style={blk(top.d)}><DayLine>Today</DayLine></div>
        <div style={blk(top.q)}><OwnMsg time={s === "L" ? "10:20" : "10:24"}>{QUESTION}</OwnMsg></div>
        <div style={blk(top.slot)}>
          <Msg who="M" name={s === "L" ? "Max · 10:20" : "Max · 10:24"}>
            <div style={{ position: "relative", marginTop: 4, width: boxW, height: boxH, borderRadius: 14, background: "#fff",
              boxShadow: BUBBLE_SHADOW, overflow: "hidden" }}>
              {dotsA > 0 && <TypingDots t={t} style={{ opacity: dotsA }} />}
              {txtA > 0 && (
                <div style={{ position: "absolute", left: 0, top: 0, width: a.w }}>
                  <AnswerContent
                    textStyle={{ opacity: txtA, transform: `translateY(${4 * (1 - txtA)}px)` }}
                    aiStyle={{ opacity: aiA, transform: `translateY(${4 * (1 - aiA)}px)` }}>
                    {s === "L" ? <>{ANSWER_L}<Cite n={1} hot={hot} />.</> : ANSWER_R}
                  </AnswerContent>
                </div>
              )}
            </div>
          </Msg>
        </div>
      </>
    );
  };

  const composer = <div className="st-compose-box"><span className="st-ph">Type a message</span></div>;
  const chat = (s: Side) => {
    const W = s === "L" ? WL : WR;
    const f = soft(t, s);
    return (
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...defocus(f, cam.z) }}>
        <p className="c2-who" style={{ left: W.x, top: 19, width: W.w }}>
          <Avatar who={s === "L" ? "P" : "R"} />{s === "L" ? "Prince" : "Rachitaa"}
        </p>
        <AppWindow title="Max" tabs={["Chat"]} win={W} z={cam.z} composer={composer}>{feed(s)}</AppWindow>
      </div>
    );
  };

  return (
    <div className="c2 st-abs" style={{ width: stage.uw, height: stage.uh }}>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {chat("L")}
          {chat("R")}
          <Logo x={24} y={23} track="control" />
          {/* the popover: opens from [1] on hover */}
          {popA > 0 && (
            <div className="st-abs c2-pop" style={{
              left: g.pop.x, top: g.pop.y, width: POP_W, height: g.pop.h, zIndex: 5, opacity: popA,
              transformOrigin: `${originX}px ${g.pop.h + 8}px`, transform: `scale(${mix(KIT.menu.scaleFrom, 1, popOpen)})`,
              ["--c2-hl" as string]: chipHl,
            } as CSSProperties}>
              <SourcePopover t={t} src={SOURCE} />
            </div>
          )}
          <Cursor p={cur} t={t} opacity={curA} />
        </Camera>
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="control" line="You only get what you're allowed to see." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the same blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("q")} style={{ width: COL }}>
          <OwnMsg time="10:20" bubbleRef={m.mark("qb")}>{QUESTION}</OwnMsg>
        </div>
        <div ref={m.mark("ansL")} style={{ display: "inline-block", maxWidth: ANS_MAX }}>
          <AnswerContent>{ANSWER_L}<Cite n={1} innerRef={m.mark("cite")} />.</AnswerContent>
        </div>
        <div ref={m.mark("ansR")} style={{ display: "inline-block", maxWidth: ANS_MAX }}>
          <AnswerContent>{ANSWER_R}</AnswerContent>
        </div>
        <div ref={m.mark("pop")} style={{ width: POP_W }}><SourcePopover t={0} src={SOURCE} style={{ position: "relative" }} /></div>
      </div>
    </div>
  );
}

export const C2: ClipDef = {
  id: "C2",
  title: "Same question, different person",
  track: "control",
  formats: ["16x9"],
  duration: DURATION,
  beats: [
    { at: 0, name: "Both asked, Max typing" },
    { at: T.L_ANS, name: "Prince's answer" },
    { at: T.R_ANS, name: "Rachitaa's answer" },
    { at: T.CAM_L, name: "Camera: Prince's answer" },
    { at: T.POP, name: "Popover from [1]" },
    { at: T.CHIP, name: "Budget channel" },
    { at: T.POP_CLOSE, name: "Popover closes" },
    { at: T.CAM_R, name: "Camera: Rachitaa's answer" },
    { at: T.HL, name: "Highlight" },
    { at: T.CAM_W, name: "Camera: both" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 900, 2400, 3900, 5000, 6500, 8200, 9800, 12300, 15500, 17800, 20500],
  poster: 6000,
  audio: cuesOf(V, LINES),
  Scene: C2Scene,
};
