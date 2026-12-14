// L2 · What Max costs, every day · library · For team leads & IT (scripts v4, 10-video-scripts.md).
// The cost is tracked every day, the team sets a daily AI budget, Max stops and says so at the budget, and one button
// pauses his AI. Texts: truth sheet 12 (1.16 fixed messages, §0 rule 7, §4 row L2, §5) and the code:
// - Max's usage page "AI usage" (ai_usage/dashboard.html + dashboard.py): a web page in the browser, outside Teams
//   (corner chip says so). Labels, formats ("$0.2412", "$0.2412 of $1") and the note are the page's own. A sample day
//   in line with Step 11 (about $0.0037 per question, ~65 questions): Thu 10 Dec, 14:30. Model names and "Latest
//   calls" are never shown ("Today by feature" sits below the fold and is not shown either).
// - Max app › Setup › Limits (SetupTab.tsx, max/setup/service.py MAIN, limits.toml): "Daily AI budget" 1.00 $ / day.
// - Rachitaa's 1:1 chat: Max's fixed text BUDGET_TEXT (max/agent/service.py:68), posted as a plain notice (no
//   "AI generated", no 👍/👎: max/teams/answer.py plain_activity).
// Every amount is a setting (budget, limits, prices): the numbers are one sample day.
// Change from the script: the last beat ("Today by feature", "Your company picks the AI model.") is left out: nothing
// on screen shows the model choice (decision 3 is open; viewer review 16: a caption must match the screen).
//
// Voice-over (research 19): Max narrates, first person (L2.audio.json); each caption is the short form of its line.
// Every price and limit is the team's own setting: the voice says "your team sets the daily budget", never a price as
// Max's cost, and never reads the four-decimal numbers.
//
// Beats (ms): 0 hook: "Cost today" counts up next to the daily budget · 1250 "$0.2412 of $1" lights · 3300 fade through
// to Setup › Limits · 3650 camera on "Daily AI budget" · 5600 the box lights ("budget") · 7000 fade through, "Another
// day, budget reached" · 7350 camera on her chat · 8300 Max's message · 9600 its first sentence lights · 12650 fade
// through to the usage page · 13000 camera on "Pause AI calls" · 14000 cursor to the button, rests (no click) on
// "button" · 17100 end card.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, unionBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./L2.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AppWindow, Avatar, Bubble, DayLine, WIN, defocus, feedBox } from "../studio/ui";
import { OwnMsg } from "../studio/ui/dm";
import { SetupLimits } from "../studio/ui/setup-limits";
import { UsageBrowser, usd, type UsageDay } from "../studio/ui/usage-dashboard";
import "./L2.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  COUNT: 150, HL_COST: 1250,
  FADE_S: 3300, CAM_S: 3650, HL_S: 5600,
  FADE_C: 7000, CAM_C: 7350, MSG: 8300, HL_C: 9600,
  FADE_P: 12650, CAM_P: 13000, CUR_IN: 13950, CUR_GO: 14000,
  END: 17100,
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line; the line, the call to action

// ---------------------------------------------------------------- voice-over (L2.audio.json)
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "cost", at: 300 },                       // "You can see what I cost, every day."
  { id: "budget", at: T.CAM_S + 850 },           // "Your team sets the daily budget."  (the box lights on "budget")
  { id: "stop", at: T.MSG + 400 },               // "When the budget is reached, I stop, and I say so."
  { id: "pause", at: T.CAM_P + 900 },            // "And one button pauses my AI."  (the cursor reaches it on "button")
  { id: "end", at: T.END + KIT.endCard.sayMs },  // "Max. Your AI teammate in Teams."
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));
const COUNT_MS = 900;                          // counter.countup (13): 600-900 ms ease-out, lands on the exact value

// ---------------------------------------------------------------- words and numbers
const COST = 0.2412;
const DAY = (cost: number, live: string): UsageDay => ({
  cost, costSub: "734,412 tokens in · 38,410 out",
  requests: "412", requestsSub: "no failures",
  hour: usd(0.0214), hourSub: "31 requests · pace $0.5136/day",
  todayEnd: usd(0.4445),
  month: usd(6.588), monthSub: "month so far $2.04 · at current pace $15.92",
  budgetUsd: 1, reqUsed: 412, reqLimit: 1000, live,
});
/** The page refreshes every 2 s ("live · 14:30:12"): the clock steps with t. */
const liveAt = (t: number) => `live · 14:30:${String(12 + 2 * Math.floor(Math.max(0, t) / 2000)).padStart(2, "0")}`;
const QUESTION = "When do the new prices start?";
const BUDGET_1 = "I've reached today's AI budget, so I can't answer right now.";
const BUDGET_2 = "The team lead can raise it in the settings.";

// captions: the short form of each spoken line, in with its voice; each leaves with its screen
const CUES: Cue[] = [
  { text: "See what Max costs, every day.", from: 100, to: T.FADE_S },
  { text: "Your team sets the daily budget.", from: AT.budget, to: T.FADE_C },
  { text: "At the budget, Max stops and says so.", from: AT.stop, to: T.FADE_P },
  { text: "One button pauses Max’s AI.", from: AT.pause, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
const FEED = feedBox(WIN);                                   // the chat's feed (with composer)
const SFEED = feedBox({ ...WIN, composer: 0 });              // Setup has no composer
const PADX = 22;
const COL = FEED.w - PADX * 2;
const NAME_H = 20;
const GAP = 14;
const BOTTOM = FEED.h - 14;
const BUBBLE_W = 404;
const PURPLE = (a: number) => `rgb(106 79 224 / ${a})`;

/** Focus per screen: a part turns sharp before the camera moves to it, the rest softens after it has arrived. */
type F = { at: number; to: 0 | 1; keys: string[]; ms?: number };
const U_REST = ["head", "c2", "c3", "c4", "c5", "budget", "breq", "blim", "chart", "cost"];
const FOCUS: F[] = [
  { at: 0, to: 1, keys: ["pause", "c2", "c3", "c4", "c5", "breq", "blim", "chart"], ms: 0 },
  // the usage page is hidden from FADE_S until FADE_P: it comes back sharp, then softens around the button
  { at: T.FADE_P, to: 0, keys: [...U_REST, "pause"], ms: 0 },
  { at: T.CAM_P + 750, to: 1, keys: U_REST },
  { at: T.CAM_S + 750, to: 1, keys: ["sub", "l_test", "l_priv", "l_chase", "l_rem", "l_exp", "s_chrome"] },
  { at: T.CAM_C + 750, to: 1, keys: ["c_chrome", "day"] },
];
function soft(t: number, k: string): number {
  let f = 0;
  for (const e of FOCUS) if (e.keys.includes(k)) f = e.ms === 0 ? (t >= e.at ? e.to : f) : mix(f, e.to, at(t, e.at, e.ms ?? KIT.focus.ms, EASE.std));
  return f;
}

/** screen.fadeThrough: out 150 ms (std), the next one in 300 ms (out) from 120 ms later. */
function screenOp(t: number, inAt: number | null, outAt: number | null): number {
  const a = inAt === null ? 1 : at(t, inAt + 120, KIT.fadeThrough.inMs, EASE.out);
  const b = outAt === null ? 0 : at(t, outAt, KIT.fadeThrough.outMs, EASE.std);
  return Math.min(a, 1 - b);
}
const inScale = (t: number, inAt: number) => mix(0.96, 1, at(t, inAt + 120, KIT.fadeThrough.inMs, EASE.out));

function L2Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const u = (k: string, fb: Box) => m.get(k, fb);
  const uH1 = u("h1", { x: 18, y: 49, w: 70, h: 16 });
  const uCost = u("cost", { x: 18, y: 94, w: 142, h: 80 });
  const uC3 = u("c3", { x: 322, y: 94, w: 142, h: 80 });
  const uBudget = u("budget", { x: 18, y: 214, w: 752, h: 124 });
  const uBcost = u("bcost", { x: 31, y: 225, w: 360, h: 30 });
  const uPause = u("pause", { x: 660, y: 44, w: 100, h: 28 });
  const sStep = u("step", { x: 26, y: 140, w: 140, h: 29 });
  const sH2 = u("h2", { x: 208, y: 32, w: 60, h: 20 });
  const sBox = u("l_budget", { x: 208, y: 86, w: 240, h: 76 });
  const qH = u("q", { x: 0, y: 0, w: COL, h: 62 }).h;
  const qB = u("qb", { x: COL - 240, y: 20, w: 240, h: 42 });
  const bub = u("bub", { x: 0, y: 0, w: BUBBLE_W, h: 64 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const U = (b: Box): Box => ({ x: WIN.x + b.x, y: WIN.y + b.y, w: b.w, h: b.h });
    const S = (b: Box): Box => ({ x: SFEED.x + b.x, y: SFEED.y + b.y, w: b.w, h: b.h });
    // hook: close on the page title, "Cost today" and the cost bar, then a slow drift out to the first cards and the
    // budget card
    // (the frame's top edge stays on the page's white header, just under the browser's tab strip: never through it)
    const topLeft = (z: number, left: number, top: number): Cam => ({ z, cx: left + stage.uw / 2 / z, cy: top + stage.uh / 2 / z });
    const headTop = WIN.y + uH1.y - 14;
    const camHook0 = topLeft(1.95, WIN.x + uCost.x - 34, headTop);
    const camHook = topLeft(1.52, WIN.x + uCost.x - 44, headTop);
    // Setup: the active step, "Limits" and the Daily AI budget box
    const camS = frameBox(unionBox(S(sStep), S(sH2), S(sBox)), stage, { fill: 0.9, maxZ: 2.0, screenY: 0.44 });
    // chat (final places): her question and Max's message
    const msgH = NAME_H + bub.h;
    const qTop = BOTTOM - qH - (msgH + GAP);
    const qBox: Box = { x: FEED.x + PADX + qB.x, y: FEED.y + qTop + qB.y, w: qB.w, h: qB.h };
    const msgBox: Box = { x: FEED.x + PADX, y: FEED.y + BOTTOM - msgH, w: 40 + bub.w, h: msgH };
    const camC = frameBox(unionBox(qBox, msgBox), stage, { fill: 0.9, maxZ: 1.95, screenY: 0.44 });
    // pause: the header's right end, the window's right edge near the frame's (no wide empty margin), the button in the upper third (window top just in frame)
    const p = U(uPause);
    const zP = 1.85;
    const camP: Cam = { z: zP, cx: WIN.x + WIN.w + (0.05 * stage.uw) / zP - stage.uw / 2 / zP, cy: p.y + p.h / 2 - (0.3 - 0.5) * stage.uh / zP };
    const pauseC = { x: p.x + p.w * 0.8, y: p.y + p.h * 0.74 };
    return { camHook0, camHook, camS, camC, camP, pauseC };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots: Shot[] = [
    { at: 0, cam: g.camHook, s: { vd: 3.0, bounce: 0 } },     // a slow drift out from the number
    { at: T.CAM_S, cam: g.camS, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_C, cam: g.camC, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_P, cam: g.camP, s: { vd: 0.8, bounce: 0 } },
  ];
  const cam: Cam = camAt(t, g.camHook0, shots);
  setMotion((tt) => camSpeed(tt, g.camHook0, shots, stage));
  const fs = (k: string) => defocus(soft(t, k), cam.z);

  // ------------------------------------------------ the three screens
  const opU = t < T.FADE_P ? screenOp(t, null, T.FADE_S) : screenOp(t, T.FADE_P, null);
  const opS = screenOp(t, T.FADE_S, T.FADE_C);
  const opC = screenOp(t, T.FADE_C, T.FADE_P);

  // usage page: the count-up (hook), the budget line lights while the first caption holds
  // (on whole frames: the renderer's motion-blur sub-frames of one frame must show the same digits)
  const tf = Math.round(t / (1000 / 60)) * (1000 / 60);
  const cost = COST * at(tf, T.COUNT, COUNT_MS, EASE.out);
  const costHl = at(t, T.HL_COST, KIT.highlight.inMs, EASE.out) * (1 - at(t, T.FADE_S - 450, KIT.highlight.outMs, EASE.std));
  const day = DAY(t < T.COUNT + COUNT_MS ? Math.round(cost * 10000) / 10000 : COST, liveAt(t));

  // Setup: the Daily AI budget box lights
  const hlS = at(t, T.HL_S, KIT.highlight.inMs, EASE.out);

  // chat: Max's message comes in (message.in), her question moves up by its height
  const pr = sp(t, T.MSG, KIT.messageIn.spring);
  const msgA = at(t, T.MSG, KIT.messageIn.fadeMs, EASE.out);
  const msgH = NAME_H + bub.h;
  const msgTop = BOTTOM - msgH + (1 - pr) * KIT.messageIn.dy;
  const qTop = BOTTOM - qH - (msgH + GAP) * pr;
  const hlC = at(t, T.HL_C, 700, EASE.inOut);
  const blk = (y: number, extra?: CSSProperties): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, transform: `translateY(${y}px)`, ...extra,
  });

  // cursor: in below the button (inside the page), onto it, rests (no click)
  const cur = cursorAt(t, { x: g.pauseC.x - 80, y: g.pauseC.y + 86 }, [{ at: T.CUR_GO, dur: 650, to: g.pauseC }]);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs);

  // corner chips (clip devices, not product UI)
  const chipU = Math.max(at(t, 150, 300, EASE.decel) * (1 - at(t, T.FADE_S, 200, EASE.std)),
    at(t, T.FADE_P + 250, 300, EASE.decel));
  const chipJ = at(t, T.FADE_C + 150, 300, EASE.decel) * (1 - at(t, T.FADE_P - 150, 200, EASE.std));
  const chip = (a: number, text: string) => a > 0 && (
    <p className="l2-chip" style={{ opacity: a, transform: `translateY(${-6 * (1 - a)}px)` }}>{text}</p>
  );

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* one window shell (shadow + white); the three screens fade through on top of it */}
          <div className="st-win-shadow" style={{ left: WIN.x, top: WIN.y, width: WIN.w, height: WIN.h }} />
          <div className="l2-shell" style={{ left: WIN.x, top: WIN.y, width: WIN.w, height: WIN.h }} />

          {opU > 0 && (
            <div className="st-abs" style={{ opacity: opU, isolation: "isolate" }}>
              <UsageBrowser day={day} soft={fs} costHl={costHl}
                style={{ left: WIN.x, top: WIN.y, width: WIN.w, height: WIN.h }}
                inner={t >= T.FADE_P ? { transform: `scale(${inScale(t, T.FADE_P)})`, transformOrigin: "60% 0" } : undefined} />
            </div>
          )}

          {opS > 0 && (
            <div className="l2-ns l2-nocomp st-abs" style={{ opacity: opS, isolation: "isolate" }}>
              <AppWindow title="Max" tabs={["Knowledge", "Setup"]} on={1} chrome={soft(t, "s_chrome")} z={cam.z}
                win={{ ...WIN, composer: 0 }} composer={<></>}>
                <div className="st-abs" style={{ width: SFEED.w, height: SFEED.h, transform: `scale(${inScale(t, T.FADE_S)})`,
                  transformOrigin: "30% 30%" }}>
                  <SetupLimits soft={fs} hl={hlS} />
                </div>
              </AppWindow>
            </div>
          )}

          {opC > 0 && (
            <div className="l2-ns st-abs" style={{ opacity: opC, isolation: "isolate" }}>
              <AppWindow title="Max" tabs={["Chat"]} chrome={soft(t, "c_chrome")} z={cam.z}
                composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
                <div className="st-abs" style={{ width: FEED.w, height: FEED.h, transform: `scale(${inScale(t, T.FADE_C)})`,
                  transformOrigin: "50% 85%" }}>
                  <div style={blk(qTop - GAP + 2 - 30, fs("day"))}><DayLine>Today</DayLine></div>
                  <div style={blk(qTop)}><OwnMsg time="16:40">{QUESTION}</OwnMsg></div>
                  {t >= T.MSG && (
                    <div style={blk(msgTop, { opacity: msgA, transformOrigin: "0 100%" })}>
                      <div className="cb-msg" style={{ transform: `scale(${mix(KIT.messageIn.scaleFrom, 1, pr)})`, transformOrigin: "0 100%" }}>
                        <Avatar who="M" />
                        <div className="st-msg-body">
                          <p className="cb-who">Max · 16:40</p>
                          <Bubble>
                            <span style={{ backgroundImage: `linear-gradient(${PURPLE(0.2)}, ${PURPLE(0.2)})`, backgroundRepeat: "no-repeat",
                              backgroundSize: `${100 * hlC}% 100%`, borderRadius: 3 }}>{BUDGET_1}</span> {BUDGET_2}
                          </Bubble>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </AppWindow>
            </div>
          )}

          <Logo x={24} y={23} track="leads" />
          <Cursor p={cur} t={t} opacity={curA} />
        </Camera>
        {chip(chipU, "Max’s usage page · in the browser")}
        {chip(chipJ, "Another day, budget reached")}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="leads" line="Low cost, in plain sight." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the screens in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true">
        <UsageBrowser day={DAY(COST, liveAt(0))} mk={m.mark} style={{ left: 0, top: 0, width: WIN.w, height: WIN.h }} />
        <div style={{ width: SFEED.w, height: SFEED.h }}><SetupLimits mk={m.mark} /></div>
        <div style={{ width: COL }}>
          <div ref={m.mark("q")} style={{ width: COL }}><OwnMsg time="16:40" bubbleRef={m.mark("qb")}>{QUESTION}</OwnMsg></div>
          <Bubble innerRef={m.mark("bub")}>{BUDGET_1} {BUDGET_2}</Bubble>
        </div>
      </div>
    </>
  );
}

export const L2: ClipDef = {
  id: "L2",
  title: "What Max costs, every day",
  track: "leads",
  formats: ["16x9"],
  duration: DURATION,
  beats: [
    { at: 0, name: "Hook: Cost today counts up, next to the daily budget" },
    { at: T.HL_COST, name: "“$0.2412 of $1” lights" },
    { at: T.FADE_S, name: "Fade through to Setup › Limits" },
    { at: T.CAM_S, name: "Camera: Daily AI budget" },
    { at: T.HL_S, name: "The budget box lights" },
    { at: T.FADE_C, name: "Another day: Rachitaa’s chat" },
    { at: T.CAM_C, name: "Camera: her question" },
    { at: T.MSG, name: "Max: “I've reached today's AI budget…”" },
    { at: T.HL_C, name: "First sentence lights" },
    { at: T.FADE_P, name: "Back to the usage page" },
    { at: T.CAM_P, name: "Camera: Pause AI calls" },
    { at: T.CUR_GO, name: "Cursor rests on Pause AI calls" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 700, 2200, 3400, 5900, 7300, 8900, 10400, 12900, 14800, 16400, 18900],
  poster: 2200,
  audio: cuesOf(V, LINES),
  Scene: L2Scene,
};
