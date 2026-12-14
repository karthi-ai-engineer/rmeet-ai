// C4 · Big job? Watch it, stop it, or let it go on · library · You stay in control (scripts v4, 10-video-scripts.md).
// Rachitaa asks Max in their 1:1 chat (only she gets Stop and Continue there, truth rule 6) to go through every
// Northwind thread. The Working card shows what he does, with Stop; when the answer budget runs out (8 tool calls:
// "searched 3 times, read 5 threads") the same message turns into "⚠️ This is bigger than expected" with the steps,
// time and cost still to go. She presses Continue; the card turns into the answer.
// Texts: truth sheet 12 (1.2 Working card, 1.3 Continue card, §4 row C4) and the code: max/teams/cards.py working(),
// continue_card(), continued(); max/agent/service.py doing_text(), done_text(), _pause() ("about 8 more steps, ~60 s,
// ~$0.02" from limits.toml answer_steps / answer_seconds / answer_cost_usd), until_text() ("until Thu 10 Dec, 10:31").
// Changes from the script: no "(the order sheet is still unread)" after the To finish line: the reason shows only when
// the model asks for more, and here the budget ran out (8 tool calls done), so the real card has none. No day line
// (the corner chip carries the day). The answer (expected, AI words) is the script's three promises, one per line.
// Checklist on the Working card: off by default, not drawn.
//
// Viewer review 16: opens on a readable shot (her request and the live card); the Continue card (the payoff) comes
// at ~7 s; a corner chip sets today ("Wed 9 Dec, 10:30") so "open until Thu 10 Dec, 10:31" reads as tomorrow, and its
// minute moves with the story (10:31 the card, 10:32 Continue, 10:33 the answer, "sped up"); "Step n of about 8" moves
// (2 → 3 → 4) but stays small; Continue is confirmed once (the card turns into the answer).
//
// Voice-over (research 19): Max narrates, first person (tools/make_voice.py, C4.audio.json); each caption is the short
// form of its line and starts with it. "stop" lands on the cursor resting on Stop, "extra steps" on the highlight,
// "Keep going" on the Continue press; the cost figure is never spoken. The answer holds calm, silent and without a
// caption, before the end card, with one line as it lands.
//
// Beats (ms): 0 request + Working card "searching" (step 2) · 1700 "reading a thread…" (step 3) · 3400 camera onto the
// card · 4050 cursor to Stop, rests (no click) · 5100 step 4 · 5600 cursor leaves · 6000 camera frames the card's place ·
// 6800 the card turns into the Continue card · 6950 lift.up · 9700 camera onto "To finish" · 10550 highlight sweep ·
// 13300 camera back · 14800 press Continue · 14950 "Continued by Rachitaa, 10:32. Working on it…" · 15750 lift.settle,
// camera to the chat · 17000 "sped up" · 17600 the card turns into the answer · 18000 "Done. Every promise…" · 20900 end card.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C4.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, enter, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AiLine, AppWindow, Bubble, Cite, Msg, Roll, WIN, defocus, feedBox, type WorkStep } from "../studio/ui";
import { BigJobContinue, BigJobContinued, BigJobWorking, type BigJobAsk } from "../studio/ui/c4-big-job";
import "./C4.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  STEP3: 1700,
  CAM_STOP: 3400, CUR_IN: 4000, CUR_GO: 4050, HOVER: 4700, STEP4: 5100,
  CUR_OUT: 5600, CAM_C: 6000,                     // the cursor leaves Stop well before the card changes (review 4)
  MORPH: 6800, LIFT: 6950,
  CAM_HL: 9700, HL: 10550, HL_OFF: 13300, CAM_BACK: 13300,
  CUR2_IN: 13850, CUR2_GO: 13900, PRESS: 14800, CONTD: 14950,
  SETTLE: 15750, CAM_F: 15750,
  JUMP: 17000, ANSWER: 17600,
  END: 20900,                                      // ~0.85 s after "…with its source."
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line

// ---------------------------------------------------------------- voice-over (C4.audio.json)
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "see", at: 300 },                   // "You always see what I'm doing."  (her request + the live card)
  { id: "stop", at: 4250 },                 // "And you can stop me any time."  ("stop" ≈ the cursor resting on Stop)
  { id: "bigger", at: T.MORPH + 400 },      // "A bigger job than planned? I ask first."  (the Continue card)
  { id: "shows", at: T.HL - 50 },           // "I show the extra steps, time and cost."  (the "To finish" highlight)
  { id: "keep", at: 14200 },                // "Keep going, or get what I have so far."  ("Keep going" ≈ Continue)
  { id: "done", at: T.ANSWER + 400 },       // "Done. Every promise, with its source."  (the answer lands: the payoff)
  { id: "end", at: T.END + KIT.endCard.sayMs },
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (truth sheet 1.2, 1.3 + the code)
const REQUEST = "Go through every Northwind thread and list what we promised them";
const STEPS: WorkStep[] = [
  { at: 0, doing: "searching “Northwind promises”…", n: 2 },
  { at: T.STEP3, doing: "reading a thread…", n: 3 },
  { at: T.STEP4, doing: "reading a thread…", n: 4 },
];
const ASK: BigJobAsk = {
  done: "searched 3 times, read 5 threads",
  left: "about 8 more steps, ~60 s, ~$0.02",
  chooser: "Rachitaa",
  expires: "until Thu 10 Dec, 10:31",
};
const CONTINUED = { by: "Rachitaa", at: "10:32" };
const DAY = "Wed 9 Dec, 10:3";   // the minute's last digit rolls
/** The chip's minute: the request (10:30), the Continue card (10:31), Continue (10:32), the answer (10:33). */
const MINUTES: { at: number; m: string }[] = [
  { at: 0, m: "0" }, { at: T.MORPH, m: "1" }, { at: T.PRESS + 60, m: "2" }, { at: T.JUMP + 150, m: "3" },
];

const CUES: Cue[] = [
  { text: "You always see what Max is doing.", from: 200, to: AT.stop },
  { text: "Stop him any time.", from: AT.stop, to: T.MORPH + 50 },
  { text: "Bigger job than planned? He asks first.", from: AT.bigger, to: AT.shows },
  { text: "He shows the extra steps, time and cost.", from: AT.shows, to: AT.keep },
  { text: "Keep going, or get what he has so far.", from: AT.keep, to: AT.done },
  { text: "Done. Every promise, with its source.", from: AT.done, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
const FEED = feedBox(WIN);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = PADX + 40;        // message body x (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + 4
const CARD_W = 440;              // Max's message box (Working card → Continue card → answer: one message)
const GAP = 12;
const BOTTOM = FEED.h - 12;
const LIFT_S = 1.06;             // the lifted card's size
const LIFT_DY = KIT.lift.dy;

const world = (x: number, y: number) => ({ x: FEED.x + x, y: FEED.y + y });

/** Focus: the request turns soft once the camera is on the card, sharp again (under the lift blur) before the end. */
function reqSoft(t: number): number {
  return at(t, T.CAM_STOP + 700, KIT.focus.ms, EASE.std) * (1 - at(t, T.SETTLE - 400, 300, EASE.std));
}

/** The latest step of a list of timed values. */
function latest<V extends { at: number }>(t: number, xs: V[]): number {
  let i = 0;
  for (let k = 0; k < xs.length; k++) if (t >= xs[k].at) i = k;
  return i;
}

function C4Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const reqH = m.get("req", { x: 0, y: 0, w: COL, h: 78 }).h;
  const workH = m.get("work", { x: 0, y: 0, w: CARD_W, h: 62 }).h;
  const stopB = m.get("stop", { x: 370, y: 16, w: 56, h: 28 });
  const contH = m.get("cont", { x: 0, y: 0, w: CARD_W, h: 176 }).h;
  const finB = m.get("fin", { x: 15, y: 60, w: 300, h: 18 });
  const contB = m.get("contb", { x: 15, y: 140, w: 84, h: 26 });
  const contdH = m.get("contd", { x: 0, y: 0, w: CARD_W, h: 52 }).h;
  const ansH = m.get("ans", { x: 0, y: 0, w: CARD_W, h: 128 }).h;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    // the chat, top-anchored: her request, then Max's message; the tallest state (the Continue card) ends at the
    // feed's bottom, so nothing above it moves while the card changes height
    const y0 = BOTTOM - contH - NAME_H - GAP - reqH;
    const reqTop = y0, msgTop = y0 + reqH + GAP;
    const card = world(BODY_X, msgTop + NAME_H);                      // the card box's top-left (world)
    const cardCx = card.x + CARD_W / 2;
    /** a card-local point of the lifted card, in the world (scaled about the top centre, raised by LIFT_DY) */
    const L = (x: number, y: number) => ({ x: cardCx + (x - CARD_W / 2) * LIFT_S, y: card.y + LIFT_DY + y * LIFT_S });
    const lifted: Box = { x: cardCx - (CARD_W * LIFT_S) / 2, y: card.y + LIFT_DY, w: CARD_W * LIFT_S, h: contH * LIFT_S };

    /** a wide camera whose frame starts just above the window (the corner chip sits on the track colour there, clear
     *  of the chat's title bar) */
    const fromTop = (z: number, cx: number, above = 31): Cam => ({ z, cx, cy: WIN.y - above + stage.uh / 2 / z });
    // A: the chat's title bar, her request and the live card, readable
    const camA = fromTop(1.5, WIN.x + 4 + stage.uw / 2 / 1.5);   // the frame's left edge just past the logo
    // STOP: the whole Working card with Max's avatar, Stop on the right
    const zS = 1.9;
    const camStop: Cam = { z: zS, cx: cardCx - 20, cy: card.y + workH / 2 };   // centred: the composer stays out of the shot
    // C: the lifted Continue card, whole (a little low in the frame: the window's bottom edge stays out of the shot)
    const camC = frameBox(lifted, stage, { fill: 0.92, maxZ: 1.75, screenY: 0.48 });
    // HL: closer on the "To finish" line (its middle a little left of the frame's middle: the line starts at the
    // card's left edge)
    const fin = L(finB.x + finB.w / 2, finB.y + finB.h / 2);
    const zH = 2.2;
    const camHL: Cam = { z: zH, cx: (fin.x + cardCx) / 2, cy: fin.y - (0.42 - 0.5) * stage.uh / zH };
    // F: the request and the answer back in the chat
    // (its bottom edge just above the composer box; the caption has left before the answer comes)
    const camF = fromTop(1.3, WIN.x + 4 + stage.uw / 2 / 1.3, 44);

    const stop = { x: card.x + stopB.x + stopB.w * 0.55, y: card.y + stopB.y + stopB.h * 0.6 };
    const cont = L(contB.x + contB.w * 0.5, contB.y + contB.h * 0.6);
    return { reqTop, msgTop, card, cardCx, camA, camStop, camC, camHL, camF, stop, cont };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots = [
    { at: T.CAM_STOP, cam: g.camStop },
    { at: T.CAM_C, cam: g.camC },
    { at: T.CAM_HL, cam: g.camHL },
    { at: T.CAM_BACK, cam: g.camC },
    { at: T.CAM_F, cam: g.camF, s: { vd: 0.75, bounce: 0 } },
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));

  // ------------------------------------------------ the card: states, lift
  const m1 = at(t, T.MORPH, KIT.morph.ms, EASE.decel);
  const m2 = at(t, T.CONTD, KIT.morph.ms, EASE.decel);
  const m3 = at(t, T.ANSWER, KIT.morph.ms, EASE.decel);
  const h = mix(mix(mix(workH, contH, m1), contdH, m2), ansH, m3);
  const workA = 1 - at(t, T.MORPH, 150, EASE.std);
  const contA = 1 - at(t, T.CONTD, 150, EASE.std);
  const contGroups = [0, 1, 2, 3, 4].map((i) => enter(t, T.MORPH + 80 + i * KIT.cardIn.staggerMs));
  const contdA = at(t, T.CONTD + 140, 300, EASE.out) * (1 - at(t, T.ANSWER, 150, EASE.std));
  const ansIn = at(t, T.ANSWER + 140, 300, EASE.out);
  const aiIn = at(t, T.ANSWER + 195, 300, EASE.out);

  const up = sp(t, T.LIFT, KIT.lift.up);
  const down = sp(t, T.SETTLE, KIT.lift.settle);
  const lift = up * (1 - down);
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs) * (1 - at(t, T.SETTLE, 300, EASE.std));
  const bg = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs) * (1 - at(t, T.SETTLE, 350, EASE.std));
  const rx = KIT.lift.tiltRest * lift + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up)) * (1 - down);
  const flat = 1 - shadowA;      // the card's own soft shadow while it sits in the chat
  const hl = at(t, T.HL, 700, EASE.inOut);
  const hlFade = 1 - at(t, T.HL_OFF, KIT.highlight.outMs, EASE.std);

  // ------------------------------------------------ cursors
  const hover = at(t, T.HOVER, 150) * (1 - at(t, T.CUR_OUT, 150, EASE.std));
  const cur1 = cursorAt(t, { x: g.stop.x + 90, y: g.stop.y + 66 }, [
    { at: T.CUR_GO, dur: 700, to: g.stop },
    { at: T.CUR_OUT, dur: 500, to: { x: g.stop.x + 46, y: g.stop.y + 40 } },
  ]);
  const cur1A = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.CUR_OUT + 100, 250, EASE.std));
  const cur2 = cursorAt(t, { x: g.cont.x + 150, y: g.cont.y + 80 }, [{ at: T.CUR2_GO, dur: 650, to: g.cont }]);
  const cur2A = at(t, T.CUR2_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 350, 220, EASE.std));

  // ------------------------------------------------ the corner chip: today, the minute, "sped up"
  // hidden while the camera is in on the Working card (it would sit on her name there; fourth review)
  const chip = at(t, 120, 300, EASE.decel) * (1 - at(t, T.CAM_STOP - 200, 250, EASE.std) * (1 - at(t, T.CAM_C + 300, 300, EASE.out)));
  const mi = latest(t, MINUTES);
  const minute = mi > 0 && t < MINUTES[mi].at + 400
    ? <Roll t={t} at={MINUTES[mi].at} from={MINUTES[mi - 1].m} to={MINUTES[mi].m} />
    : <>{MINUTES[mi].m}</>;
  const fast = at(t, T.JUMP, 250, EASE.out) * (1 - at(t, T.ANSWER + 1400, 300, EASE.std));

  const feedStyle = (y: number, extra?: CSSProperties): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${y}px)`,
  });

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* app layer: blurred and pushed back while the card is lifted */}
          <div className="st-abs" style={{
            width: stage.uw, height: stage.uh,
            filter: bg > 0.001 ? `blur(${(KIT.lift.bgBlurPx * bg) / cam.z}px)` : undefined,
            transform: bg > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * bg})` : undefined,
            transformOrigin: `${g.cardCx}px ${g.card.y}px`,
          }}>
            <AppWindow title="Max" tabs={["Chat", "Files"]} z={cam.z}
              composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
              <div style={feedStyle(g.reqTop, defocus(reqSoft(t), cam.z))}>
                <Msg who="R" name="Rachitaa · 10:30"><Bubble>{REQUEST}</Bubble></Msg>
              </div>
              {/* Max's message row: avatar and name; the card itself is drawn above (it lifts out of the chat) */}
              <div style={feedStyle(g.msgTop)}>
                <Msg who="M" name="Max · 10:30"><div style={{ height: 4 }} /></Msg>
              </div>
            </AppWindow>
            <Logo x={24} y={23} track="control" />
          </div>

          {/* dim behind the lifted card */}
          {bg > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * bg }} />}

          {/* Max's message: one card that changes in place and lifts out of the chat while it asks */}
          <div className="st-abs" style={{
            width: CARD_W, height: h, zIndex: 5, transformOrigin: "50% 0",
            transform: `translate(${g.card.x}px, ${g.card.y + LIFT_DY * lift}px) scale(${mix(1, LIFT_S, lift)})`,
          }}>
            <div style={{ position: "absolute", inset: 0, transformOrigin: "50% 100%",
              transform: rx > 0.001 ? `perspective(${KIT.lift.perspective}px) rotateX(${rx}deg)` : undefined }}>
              {shadowA > 0 && <div className="st-lift-shadow" style={{ opacity: shadowA }} />}
              <div className="st-morph" style={{ width: CARD_W, height: h, borderRadius: 16, overflow: "hidden",
                boxShadow: `0 1px 2px rgb(20 22 27 / ${0.07 * flat}), 0 10px 26px -16px rgb(20 22 27 / ${0.4 * flat})` }}>
                {workA > 0 && (
                  <div className="st-morph-c" style={{ width: CARD_W, opacity: workA, filter: workA < 1 ? `blur(${2 * (1 - workA)}px)` : undefined }}>
                    <BigJobWorking t={t} steps={STEPS} stop={{ hover }} />
                  </div>
                )}
                {t >= T.MORPH && contA > 0 && (
                  <div className="st-morph-c" style={{ width: CARD_W, opacity: contA, filter: contA < 1 ? `blur(${2 * (1 - contA)}px)` : undefined }}>
                    <BigJobContinue t={t} d={ASK} groups={contGroups} hl={hl} hlFade={hlFade} cont={{ at: T.PRESS }} />
                  </div>
                )}
                {contdA > 0 && (
                  <div className="st-morph-c" style={{ width: CARD_W, opacity: contdA }}>
                    <BigJobContinued t={t} by={CONTINUED.by} at={CONTINUED.at} />
                  </div>
                )}
                {ansIn > 0 && (
                  <div className="st-morph-c" style={{ width: CARD_W }}>
                    <Answer text={{ opacity: ansIn, transform: `translateY(${4 * (1 - ansIn)}px)` }}
                      ai={{ opacity: aiIn, transform: `translateY(${4 * (1 - aiIn)}px)` }} />
                  </div>
                )}
              </div>
            </div>
          </div>

          <Cursor p={cur1} t={t} opacity={cur1A} />
          <Cursor p={cur2} t={t} pressAt={[T.PRESS]} opacity={cur2A} />
        </Camera>

        {chip > 0 && (
          <p className="st-when c4-when" style={{ left: 18, opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>
            <span>{DAY}{minute}</span>
            {fast > 0 && (
              <span className="c4-fast" style={{ opacity: fast }}>
                <svg width="13" height="9" viewBox="0 0 13 9" aria-hidden="true"><path d="M0 0 L6 4.5 L0 9 Z M6.5 0 L12.5 4.5 L6.5 9 Z" fill="currentColor" /></svg>
                sped up
              </span>
            )}
          </p>
        )}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <VoiceNote stage={stage} />
      <EndCard t={t} start={T.END} track="control" line="You're always in charge." say={{ at: AT.end, file: V.end }} />

      {/* layout probe: every block in its final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("req")} style={{ width: COL }}><Msg who="R" name="Rachitaa · 10:30"><Bubble>{REQUEST}</Bubble></Msg></div>
        <div ref={m.mark("work")} style={{ width: CARD_W }}><BigJobWorking t={0} steps={STEPS} stop={{ innerRef: m.mark("stop") }} /></div>
        <div ref={m.mark("cont")} style={{ width: CARD_W }}>
          <BigJobContinue t={0} d={ASK} finishRef={m.mark("fin")} cont={{ innerRef: m.mark("contb") }} />
        </div>
        <div ref={m.mark("contd")} style={{ width: CARD_W }}><BigJobContinued t={0} by={CONTINUED.by} at={CONTINUED.at} /></div>
        <div ref={m.mark("ans")} style={{ width: CARD_W }}><Answer /></div>
      </div>
    </>
  );
}

/** Max's answer (truth sheet 1.1; expected, AI words: the script's three promises), one per line, the key date in
 *  bold, Teams' "AI generated" label and 👍 / 👎. The answer's look (st-answer), with a list. */
function Answer({ text, ai }: { text?: CSSProperties; ai?: CSSProperties }) {
  return (
    <div className="st-answer c4-ans">
      <div style={text}>
        <p>What we promised Northwind:</p>
        <ul>
          <li>300 laptops at an 8% discount <Cite n={1} /></li>
          <li>delivery by <b>Wed 3 Feb</b> <Cite n={2} /></li>
          <li>their quote once the price list is out, Fri 11 Dec <Cite n={3} /></li>
        </ul>
      </div>
      <AiLine style={ai} />
    </div>
  );
}

export const C4: ClipDef = {
  id: "C4",
  title: "Big job? Watch it, stop it, or let it go on",
  track: "control",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Request + Working card (step 2)" },
    { at: T.STEP3, name: "Reading a thread (step 3)" },
    { at: T.CAM_STOP, name: "Camera: the card" },
    { at: T.CUR_GO, name: "Cursor rests on Stop" },
    { at: T.MORPH, name: "Bigger than expected" },
    { at: T.LIFT, name: "Lift" },
    { at: T.CAM_HL, name: "Camera: To finish" },
    { at: T.HL, name: "Highlight: steps, time, cost" },
    { at: T.CAM_BACK, name: "Camera: the card" },
    { at: T.PRESS, name: "Continue" },
    { at: T.SETTLE, name: "Settle into the chat" },
    { at: T.JUMP, name: "Sped up" },
    { at: T.ANSWER, name: "The answer" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 2200, 4700, 5600, 7600, 9000, 11600, 14800, 15400, 17300, 19000, 22500],
  poster: 9000,
  Scene: C4Scene,
};
