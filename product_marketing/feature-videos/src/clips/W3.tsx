// W3 · A friendly reminder, so you don't chase · best-of · ~18 s (scripts v4, 10-video-scripts.md).
// Task owners get a kind, private note the working day before the due date; Done updates the team's list; the notes
// can be turned off. Texts: truth sheet 12 (1.9 private task reminder, 1.7 living plan card, 1.11 reminder; §4 row W3),
// copied from the code: max/plans/chases.py (why line, task line, help line), max/teams/plan_cards.py (chase card,
// plan card, item buttons, "Stop these"), max/agent/plan_cards.py (done line, plan footer "Updated … (who: task done)").
// Story (W1 → W5 → W3): plan "Launch to-dos" in Product Planning › New models; Wed 16 Dec 09:00, Rachitaa's note for
// "Finish the launch post" (due Thu 17 Dec) arrives in her 1:1 chat with Max. Her own rows carry her buttons (owners
// get a personal view of the plan card).
//
// Voice-over (research 19) and viewer review 16 (second round): the clip opens on the whole note, sharp and readable
// (no blurry crop), and speaks from her side ("I send you a kind reminder"), not the boss's ("no more chasing"). The
// plan card's times run forward (updated 08:40 → 09:01).
//
// Beats (ms): 0 the whole note, sharp (a slow drift in) · 5950 highlight "because you own this task" · 7500 camera on
// the task · 9300 Done pressed (on "click") · 9560 the line turns into "✅ … done, thanks!", the buttons leave ·
// 11000 fade through to New models · 11350 camera on the plan card · 12950 the card updates on "list updates" (row
// leaves, 1 → 2 of 3 done, + 2 done, footer) · 15300 back to the note · 15650 camera on "Stop these" · 18600 cursor
// rests on it (no click) on "turn them off" · 20650 end card.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, unionBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./W3.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AppWindow, Avatar, Btn, DayLine, Msg, Roll, Swap, WIN, defocus, feedBox } from "../studio/ui";
import { Emoji, ItemButtons, PlanCardShell } from "../studio/ui/plan-parts";
import "./W3.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  HL: 5950, HL_OUT: 7300,
  CAM_LINE: 7500, CUR_IN: 8450, CUR_GO: 8500, PRESS: 9300, UPDATE: 9560,
  FADE_B: 11000, CAM_B: 11350, REFRESH: 12950,
  FADE_A: 15300, CAM_STOP: 15650, CUR2_IN: 17800, CUR2_GO: 17850, HOVER: 18600,
  END: 20650,
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line; the line, the call to action

// ---------------------------------------------------------------- voice-over (W3.audio.json)
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "remind", at: 300 },                     // "The day before your task is due, I send you a kind reminder."
  { id: "private", at: 4200 },                   // "Only you get it, in private, because you own the task." (highlight on "because…")
  { id: "done", at: T.PRESS - 1000 },            // "Finished? One click marks it done."  ("click" on Done)
  { id: "team", at: T.CAM_B + 800 },             // "And your team's list updates by itself."  (the card changes on "updates")
  { id: "stop", at: T.CAM_STOP + 800 },          // "Don't want these reminders? You can turn them off."  (cursor on Stop these)
  { id: "end", at: T.END + KIT.endCard.sayMs },  // "Max. Your AI teammate in Teams."
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (code texts, truth sheet 1.9 / 1.7)
const WHY1 = "You’re getting this because you own this task in a team plan.";
const WHY2 = "Just a friendly heads-up, no pressure.";
const HELP = "Already done? Press Done. Need more time? Pick a new date. Something in the way? Tell me with Blocked.";
const TASK = "Finish the launch post", PLAN = "Launch to-dos";
// the plan card was posted when the plan was made (W1, Wed 9 Dec); it updates in place, so its times run forward
const PLAN_MSG = "Max · Wed 9 Dec 10:12";
// captions: the short form of each spoken line, in with its voice (her side: she is the one being reminded)
const CUES: Cue[] = [
  { text: "A kind reminder, the day before it’s due.", from: 100, to: AT.private },
  { text: "Only the task owner gets it, in private.", from: AT.private, to: AT.done },
  { text: "Done in one click.", from: AT.done, to: T.FADE_B },     // leaves with its screen; the next comes with its voice
  { text: "The team’s list updates by itself.", from: AT.team, to: AT.stop },
  { text: "Don’t want reminders? Turn them off.", from: AT.stop, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
const FEED = feedBox(WIN);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + card margin 4
const CARD_W = 462;              // the why line breaks after "plan.": "Just a friendly heads-up, no pressure." is line 2
const GAP = 12;
const WIN_BOTTOM = WIN.y + WIN.h;
const B_TOP = 12;                // the plan card's message, just under New models' top bar

/** Focus (the rest softly blurred). A part turns sharp BEFORE the camera moves to it; the rest turns soft only
 *  AFTER the camera has arrived (a blur on moving text draws stepped, doubled text). */
const AROUND = ["chrome", "day", "name"];
// (the opening shot is all sharp: viewer review 16, second round)
const FOCUS: { at: number; to: 0 | 1; keys: string[]; ms?: number }[] = [
  { at: T.CAM_LINE + 750, to: 1, keys: ["why1", "why2", "help", "stop", ...AROUND] },
  // A is hidden here (the channel is on screen): it comes back as the whole note, sharp
  { at: T.FADE_A - 80, to: 0, keys: ["why1", "why2", "help", "stop", ...AROUND], ms: 0 },
  { at: T.CAM_STOP + 750, to: 1, keys: ["why1", "why2", "task", "help", ...AROUND] },
];
function soft(t: number, k: string): number {
  let f = 0;
  for (const e of FOCUS) if (e.keys.includes(k)) f = e.ms === 0 ? (t >= e.at ? e.to : f) : mix(f, e.to, at(t, e.at, e.ms ?? KIT.focus.ms, EASE.std));
  return f;
}

// ---------------------------------------------------------------- the two cards
type Mark = (k: string) => (el: HTMLElement | null) => void;

/** The private task reminder (truth 1.9) as it is at t: the why line (bold, one line), the task with Done / New date /
 *  Blocked, the help line, Stop these. After Done: "✅ … · done, thanks!" and the item buttons leave (only open tasks
 *  have them); the help line and Stop these stay, as in the code. */
function ChaseCard({ t, z = 1, f = () => 0, rowH = 0, cardH, mk }: {
  t: number; z?: number; f?: (k: string) => number; rowH?: number; cardH?: number; mk?: Mark;
}) {
  const fs = (k: string) => defocus(f(k), z);
  const fade = at(t, T.UPDATE, 150, EASE.std);                  // card.buttons.collapse: fade, then the height
  const col = at(t, T.UPDATE + 150, 250, EASE.std);
  const oldOut = at(t, T.UPDATE + 30, 160, EASE.std);           // text.replace: 2 px blur on both
  const newIn = at(t, T.UPDATE + 150, 240, EASE.out);
  const tick = sp(t, T.UPDATE + 150, { vd: 0.32, bounce: 0.15 });  // success.tick: the kit's one bounce
  const hl = at(t, T.HL, 700, EASE.inOut) * (1 - at(t, T.HL_OUT, 400, EASE.std));
  const hov = at(t, T.HOVER, 150, EASE.out);
  const up = -rowH * col;
  const hlColor = "rgb(31 164 99 / 0.26)";
  return (
    <PlanCardShell width={CARD_W} h={cardH === undefined ? undefined : cardH - rowH * col} innerRef={mk?.("a_card")}>
      <p className="pp-why" style={{ fontSize: 15, lineHeight: 1.42 }}>
        <span style={{ ...fs("why1"), backgroundImage: `linear-gradient(${hlColor}, ${hlColor})`, backgroundRepeat: "no-repeat",
          backgroundSize: `${100 * hl}% 100%`, borderRadius: 3 }}>{WHY1}</span>{" "}
        <span ref={mk?.("a_why2")} style={fs("why2")}>{WHY2}</span>
      </p>
      <div className="pp-stack" style={fs("task")}>
        <p ref={mk?.("a_line")} className="pp-line" style={{ opacity: 1 - oldOut, filter: oldOut > 0.01 ? `blur(${2 * oldOut}px)` : undefined }}>
          • <b>{TASK}</b> ({PLAN}) · due tomorrow (Thu 17 Dec)
        </p>
        {newIn > 0 && (
          <p className="pp-line" style={{ opacity: newIn, filter: newIn < 0.99 ? `blur(${2 * (1 - newIn)}px)` : undefined }}>
            <Emoji scale={mix(0.55, 1, tick)}>✅</Emoji> <b>{TASK}</b> ({PLAN}) · done, thanks!
          </p>
        )}
      </div>
      <ItemButtons t={t} doneAt={T.PRESS} innerRef={mk?.("a_row")} doneRef={mk?.("a_done")}
        style={{ ...fs("task"), opacity: (1 - fade) * Number(fs("task")?.opacity ?? 1), visibility: fade >= 1 ? "hidden" : undefined }} />
      <div style={{ transform: up ? `translateY(${up}px)` : undefined }}>
        <p className="pp-small" style={fs("help")}>{HELP}</p>
        <div className="pp-act" style={fs("stop")}>
          <Btn t={t} innerRef={mk?.("a_stop")} style={hov > 0 ? { background: `rgb(20 22 27 / ${0.08 * hov})` } : undefined}>Stop these</Btn>
        </div>
      </div>
    </PlanCardShell>
  );
}

/** The living plan card in New models (truth 1.7), Rachitaa's view: her own open row has her buttons. At REFRESH the
 *  card updates in place: her row leaves, "1 → 2 of 3 done", "+ 1 → + 2 done", the footer names the change. */
function PlanCard({ t, rowH = 0, cardH, mk }: { t: number; rowH?: number; cardH?: number; mk?: Mark }) {
  const fade = at(t, T.REFRESH, 150, EASE.std);
  const col = at(t, T.REFRESH + 150, 250, EASE.std);
  const roll = T.REFRESH + 220;
  const up = -rowH * col;
  return (
    <PlanCardShell width={CARD_W} h={cardH === undefined ? undefined : cardH - rowH * col} innerRef={mk?.("b_card")}>
      <p className="pp-title"><Emoji>📅</Emoji> {PLAN}</p>
      <p className="pp-sub"><Roll t={t} at={roll} from={1} to={2} /> of 3 done · owner Rachitaa</p>
      <div className="pp-sep" />
      <div ref={mk?.("b_row")} style={{ opacity: 1 - fade, visibility: fade >= 1 ? "hidden" : undefined }}>
        <p className="pp-line">• <b>{TASK}</b> · Rachitaa · due Thu 17 Dec</p>
        <ItemButtons t={t} />
      </div>
      <div style={{ transform: up ? `translateY(${up}px)` : undefined }}>
        <p className="pp-line">• <b>Sign off the launch deck</b> · Prince · due Fri 18 Dec</p>
        <p className="pp-small">+ <Roll t={t} at={roll + 60} from={1} to={2} /> done</p>
        <p className="pp-small">
          <Swap t={t} items={[
            { at: -1, node: <>Updated 08:40 (Prince confirmed their tasks)</> },
            { at: T.REFRESH + 300, node: <>Updated 09:01 (Rachitaa: {TASK} done)</> },
          ]} />
        </p>
      </div>
    </PlanCardShell>
  );
}

const Composer = ({ text }: { text: string }) => <div className="st-compose-box"><span className="st-ph">{text}</span></div>;

// ---------------------------------------------------------------- the scene
function W3Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const hChase = m.get("a_chasemsg", { x: 0, y: 0, w: COL, h: 240 }).h;
  const aCardH = m.get("a_card", { x: 0, y: 0, w: CARD_W, h: 220 }).h;
  const aRowH = m.get("a_row", { x: 0, y: 0, w: 200, h: 36 }).h;
  const bCardH = m.get("b_card", { x: 0, y: 0, w: CARD_W, h: 200 }).h;
  const bRowH = m.get("b_row", { x: 0, y: 0, w: 300, h: 62 }).h;
  const line = m.get("a_line", { x: 60, y: 70, w: 420, h: 26 });
  const row = m.get("a_row", { x: 56, y: 96, w: 220, h: 36 });
  const done = m.get("a_done", { x: 56, y: 104, w: 60, h: 28 });
  const stop = m.get("a_stop", { x: 56, y: 230, w: 90, h: 28 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    // A (1:1 chat), bottom-anchored: Today · the note
    const chaseTop = FEED.h - 14 - hChase;
    const dTodayTop = chaseTop - GAP - 30;
    const ao = { x: FEED.x + PADX, y: FEED.y + chaseTop };          // the note's block origin (world)
    const w = (b: Box, dy = 0): Box => ({ x: ao.x + b.x, y: ao.y + b.y + dy, w: b.w, h: b.h });
    // B (New models): the plan card's message under the top bar
    const bo = { x: FEED.x + PADX, y: FEED.y + B_TOP };
    const planMsg: Box = { x: bo.x, y: bo.y, w: BODY_X + CARD_W, h: NAME_H + bCardH };

    // the opening: the whole note ("Today", Max's name line, the card) down to the window's bottom edge, which sits at
    // 85.5 % of the frame so the caption is on the green below it (look D); sharp and big enough to read, a slow drift in
    const top = FEED.y + dTodayTop - 6;
    const zN = (0.815 * stage.uh) / (WIN_BOTTOM - top);
    const camNote: Cam = { z: zN, cx: ao.x + (BODY_X + CARD_W) / 2, cy: WIN_BOTTOM - (0.855 * stage.uh - stage.uh / 2) / zN };
    const camNote0: Cam = { ...camNote, z: zN * 0.97 };
    const camLine = frameBox(unionBox(w(line), w(row)), stage, { z: 1.85, screenY: 0.42, screenX: 0.5 });
    const camLineX: Cam = { ...camLine, cx: ao.x + BODY_X + CARD_W / 2 };
    // B: the plan card with New models' top bar in the frame (the window's top edge 16 units below the frame's)
    const zB = 1.45;
    const camB: Cam = { z: zB, cx: planMsg.x + planMsg.w / 2, cy: WIN.y + (stage.uh / 2 - 16) / zB };
    // the end: "Stop these" after the buttons left (its row moved up by the row's height)
    const stopW = w(stop, -aRowH);
    // the whole card width in the frame (no line cut at the right edge), "Stop these" low in the frame and the card's
    // text below the corner label (third review)
    const camStop = frameBox({ x: ao.x + BODY_X - 14, y: stopW.y - 175, w: CARD_W + 28, h: 175 + stop.h + 20 }, stage,
      { fill: 0.92, maxZ: 2.15, screenY: 0.48 });
    const doneC = { x: w(done).x + done.w * 0.5, y: w(done).y + done.h * 0.6 };
    const stopC = { x: stopW.x + stop.w * 0.55, y: stopW.y + stop.h * 0.6 };
    return { chaseTop, dTodayTop, ao, bo, planMsg, camNote, camNote0, camLine: camLineX, camB, camStop, doneC, stopC };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots: Shot[] = [
    { at: 0, cam: g.camNote, s: { vd: 3.2, bounce: 0 } },     // a slow drift in on the note
    { at: T.CAM_LINE, cam: g.camLine },
    { at: T.CAM_B, cam: g.camB },
    { at: T.CAM_STOP, cam: g.camStop },
  ];
  const cam: Cam = camAt(t, g.camNote0, shots);
  setMotion((tt) => camSpeed(tt, g.camNote0, shots, stage));

  // ------------------------------------------------ the two screens (screen.fadeThrough: out 150, in 300, scale-in)
  const aOut = at(t, T.FADE_B, 150, EASE.std), bIn = at(t, T.FADE_B + 120, 300, EASE.out);
  const bOut = at(t, T.FADE_A, 150, EASE.std), aIn = at(t, T.FADE_A + 120, 300, EASE.out);
  const aOp = t < T.FADE_A ? 1 - aOut : aIn;
  const bOp = t < T.FADE_A ? bIn : 1 - bOut;
  const inScale = t < T.FADE_A ? mix(0.96, 1, bIn) : 1;
  const aScale = t >= T.FADE_A ? mix(0.96, 1, aIn) : 1;

  const fa = (k: string) => soft(t, k);
  const fs = (k: string) => defocus(soft(t, k), cam.z);
  const blk = (top: number, extra?: CSSProperties): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, transform: `translateY(${top}px)`, ...extra,
  });

  // cursor: to Done, press, leave; later to Stop these and rest there (no click)
  const cur1 = cursorAt(t, { x: g.doneC.x + 175, y: g.doneC.y + 78 }, [{ at: T.CUR_GO, dur: 600, to: g.doneC }]);
  const cur1A = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 420, 200, EASE.std));
  const cur2 = cursorAt(t, { x: g.stopC.x + 150, y: g.stopC.y + 62 }, [{ at: T.CUR2_GO, dur: 700, to: g.stopC }]);
  const cur2A = at(t, T.CUR2_IN, KIT.cursor.fadeMs);

  // the corner chip sets the day on the opening shot, then leaves as the camera moves to the task
  const chip = at(t, 150, 300, EASE.decel) * (1 - at(t, T.CAM_LINE, 300, EASE.std));
  const aCenter = { x: g.ao.x - FEED.x + BODY_X + CARD_W / 2, y: g.chaseTop + NAME_H + aCardH / 2 };
  const bCenter = { x: g.bo.x - FEED.x + BODY_X + CARD_W / 2, y: B_TOP + NAME_H + bCardH / 2 };

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* one window shell; the two screens fade through on top of it */}
          {/* (each layer isolated: the bars' z-index must not reach across layers while a screen fades) */}
          <div className="st-abs" style={{ isolation: "isolate" }}><AppWindow title="" tabs={[]} composer={<div />}>{null}</AppWindow></div>

          {aOp > 0 && (
            <div className="w3-ns st-abs" style={{ opacity: aOp, isolation: "isolate" }}>
              <AppWindow title="Max" tabs={["Chat", "Files"]} chrome={fa("chrome")} z={cam.z} composer={<Composer text="Type a message" />}>
                <div className="st-abs" style={{ width: FEED.w, height: FEED.h, transform: aScale !== 1 ? `scale(${aScale})` : undefined,
                  transformOrigin: `${aCenter.x}px ${aCenter.y}px` }}>
                  <div style={blk(g.dTodayTop, fs("day"))}><DayLine>Today</DayLine></div>
                  <div style={blk(g.chaseTop)}>
                    {/* Msg's row, drawn here so the avatar and name can be soft in the hook */}
                    <div className="cb-msg">
                      <div style={{ flex: "none", ...fs("name") }}><Avatar who="M" /></div>
                      <div className="st-msg-body">
                        <p className="cb-who" style={fs("name")}>Max · 09:00</p>
                        <div style={{ paddingTop: 4 }}><ChaseCard t={t} z={cam.z} f={fa} rowH={aRowH} cardH={aCardH} /></div>
                      </div>
                    </div>
                  </div>
                </div>
              </AppWindow>
            </div>
          )}

          {bOp > 0 && (
            <div className="w3-ns st-abs" style={{ opacity: bOp, isolation: "isolate" }}>
              <AppWindow team="Product Planning" title="New models" tabs={["Posts", "Files", "Plans"]} z={cam.z}>
                <div className="st-abs" style={{ width: FEED.w, height: FEED.h, transform: inScale !== 1 ? `scale(${inScale})` : undefined,
                  transformOrigin: `${bCenter.x}px ${bCenter.y}px` }}>
                  <div style={blk(B_TOP)}>
                    <Msg who="M" name={PLAN_MSG}><div style={{ paddingTop: 4 }}><PlanCard t={t} rowH={bRowH} cardH={bCardH} /></div></Msg>
                  </div>
                </div>
              </AppWindow>
            </div>
          )}

          <Logo x={24} y={23} track="follow" />
          <Cursor p={cur1} t={t} pressAt={[T.PRESS]} opacity={cur1A} />
          <Cursor p={cur2} t={t} opacity={cur2A} />
        </Camera>
        {chip > 0 && <p className="st-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>Wed 16 Dec, 09:00</p>}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="follow" line="Let Max do the chasing." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the blocks in their first state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("a_chasemsg")} style={{ width: COL }}>
          <Msg who="M" name="Max · 09:00"><div style={{ paddingTop: 4 }}><ChaseCard t={0} mk={m.mark} /></div></Msg>
        </div>
        <div style={{ width: COL }}>
          <Msg who="M" name={PLAN_MSG}><div style={{ paddingTop: 4 }}><PlanCard t={0} mk={m.mark} /></div></Msg>
        </div>
      </div>
    </>
  );
}

export const W3: ClipDef = {
  id: "W3",
  title: "A friendly reminder, so you don't chase",
  track: "follow",
  formats: ["16x9"],
  duration: DURATION,
  beats: [
    { at: 0, name: "The whole note, sharp" },
    { at: T.HL, name: "Highlight: you own this task" },
    { at: T.CAM_LINE, name: "Camera: the task" },
    { at: T.PRESS, name: "Done" },
    { at: T.UPDATE, name: "✅ … done, thanks!" },
    { at: T.FADE_B, name: "Fade through to New models" },
    { at: T.CAM_B, name: "Camera: the plan card" },
    { at: T.REFRESH, name: "Plan card updates" },
    { at: T.FADE_A, name: "Back to the note" },
    { at: T.CAM_STOP, name: "Camera: Stop these" },
    { at: T.HOVER, name: "Cursor rests on Stop these" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1500, 4300, 6200, 8200, 9900, 11400, 13600, 15600, 17300, 19200, 21900],
  poster: 9900,
  audio: cuesOf(V, LINES),
  Scene: W3Scene,
};
