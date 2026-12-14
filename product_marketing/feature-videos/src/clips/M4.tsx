// M4 · Anyone can pause him · library · In the meeting (scripts v4, 10-video-scripts.md; viewer review 16).
// Anyone in the meeting can pause Max; while paused he hears nothing; one click on his card brings him back.
//
// Truth (12-truth-sheet 1.15, 3.7, 3.8, §4 row M4, §5 "Resume by voice"), checked in the code (read only). Step 13a,
// committed, not Step 14:
// - Pause: anyone in the meeting, by the card's Pause button or by saying "Max, pause." / "Max, stop listening" as the
//   whole sentence (max/calls/called.py said_pause: code, no AI, checked BEFORE "was Max called?": so no "heard" face,
//   no chime, no orange tile; Max says nothing). It counts from the end of that line (max/calls/service.py pause).
// - Then, at once: Max's face goes "asleep" (the studio face's sleepy state: heavy lids, eyes close, z's); the SAME card
//   changes in place (max/teams/call_cards.py notice, state "paused"): bold "Paused by Rachitaa (said in the call) at
//   14:08. Nothing is heard until Resume.", the listening line small and grey (no 👋), button Resume; then Max posts the
//   plain note "Paused by Rachitaa (said in the call)." in the meeting chat (_show_change: card first, then the note).
// - While paused nothing is heard: frames are dropped (Prince talks; Max does not react, nothing reaches the chat).
// - Resume: the card button only (no voice resume), company people only; Rachitaa is. Card back to "👋 I'm listening
//   in this call. … I keep the text for 30 days, never the audio." + Pause; face "listening" + the "stretch" move; note
//   "Listening again (Rachitaa resumed)." Everyone sees the same card (no personal view) and the notes.
// - Not drawn (truth rule 5): the simulator's top pill ("Max is paused") and its banner ("Max is paused · nothing is
//   heard"). The tile badge (Listening / Paused) is the simulator's tile label, as M1 draws it ("Max (bot) · paused").
//
// Changes from the script, with reasons:
// - The chat note "Paused by Rachitaa (said in the call)." is shown (the truth sheet: it does appear).
// - Prince talks during the pause ("Thanks. Now, the budget, just between us."), so "he hears nothing" is seen, not
//   only said: Max sleeps through it and nothing reaches the chat.
// - No lift on the card for the click: a gentle camera push on Max and the card instead (his badge and face stay whole
//   in shot, so the stretch on Resume is seen in the same shot, and the camera never moves while the UI acts).
// - Caption 4 "Everyone in the meeting sees it." (the script's "Back, and everyone sees it." said "back" twice in a row
//   after "One click and he's back."; it mirrors caption 1).
// - 15 s, not 14 s: Prince's line inside the pause.
//
// Sound (M4.audio.json, tools/make_voice.py). The meeting moment has the scene's voices only (research 19 §8):
//   T.R_AT   Rachitaa (bf_emma, -3.5 dB):   "Max, pause."                              (the hook: her subtitle at frame 0)
//   T.P_AT   Prince (am_michael, +1 dB):    "Thanks. Now, the budget, just between us." (during the pause; Max sleeps)
//   Max (af_heart) says nothing IN the call (a pause is silent: no chime, no "One moment."; his mouth never moves).
// Once nobody in the call talks, Max narrates (NARRATED_LINES, NARRATION_SPEED), so the story never goes quiet:
//   BACK     "One click on Resume, and I'm back."    ("click" lands on the press; caption 3 is its short form)
//   T.CAP4   "Everyone in the meeting sees it."      (the camera stays on the chat; both notes light up: "Paused by
//                                                     Rachitaa (said in the call)." and "Listening again (Rachitaa
//                                                     resumed).", the proof; tenth review: no ease-out to a wide shot)
// The end card is silent. Every time below follows the real line lengths (speechOf).
//
// Beats (ms, real voices): 0 the call, Rachitaa "Max, pause." · 1290 camera to Max and the chat · 2240 paused: face
// asleep, badge, card in place · 2840 note · 3440 caption 2 · 3590 Prince talks (Max sleeps) to 5940 · 6240 a gentle
// push on Max and the card · 7190 cursor to Resume · 7640 "One click on Resume…" · 8040 Resume · 8190 listening again,
// stretch · 8740 note · 9960 "Everyone in the meeting sees it.", both notes light up (10110, 10410) · 12650 end card
// (silent) · 15250 end.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, enter, mix, sp } from "../studio/kit";
import { MaxCharacter, type MaxScript } from "../studio/maxchar";
import { useMeasure } from "../studio/measure";
import { Subtitles, VoiceNote, type Sub } from "../studio/subtitle";
import { cuesOf, levelAt, mouthOf, speechOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./M4.audio.json";
import { defocus } from "../studio/ui";
import {
  W4From, W4IconCam, W4IconChat, W4IconMic, W4IconPhone, W4IconShare, W4Person, W4Swap,
} from "../studio/ui/w4-decisions";
import { M4Box, M4Listening, M4Note, M4Paused } from "../studio/ui/m4-pause";
import "./M4.css";

// ---------------------------------------------------------------- the voices (M4.audio.json, tools/make_voice.py)
const V = VOICE as VoiceSet;

// ---------------------------------------------------------------- timeline (ms): follows the real line lengths
const R_AT = 60;                                  // her line starts (her subtitle is on from frame 0: the hook)
const R_END = speechOf(V, { id: "pause", at: R_AT }).to;
const CAM_DUO = R_END + 200;                      // camera to Max and the meeting chat (settles ≈ +750)
const PAUSE = CAM_DUO + 950;                      // the pause shows: face asleep, badge, night tint, card in place
const P_AT = PAUSE + 1350;                        // Prince talks inside the pause
const P_END = speechOf(V, { id: "budget", at: P_AT }).to;
const CAM_CARD = P_END + 300;                     // a gentle push on Max and the card (settles ≈ +800)
const CUR_GO = CAM_CARD + 950;                    // her cursor comes in and goes to Resume (600 ms + 250 ms rest)
const PRESS = CUR_GO + 850;
const BACK = PRESS - 400;                         // narration "One click on Resume, and I'm back.": "click" ≈ 310-470 ms
const BACK_END = speechOf(V, { id: "back", at: BACK }).to;   //   into back.wav, so the word lands on the press
const RESUME = PRESS + 150;                       // the card changes back, the face stretches
const CAP4 = BACK_END + 300;                      // narration + caption 4, the camera still on Max and the chat
const HL_N = CAP4 + 150;                          // the two notes light up ("Everyone" … "sees it")
const SEES_END = speechOf(V, { id: "sees", at: CAP4 }).to;
const T = {
  R_AT, R_END, CAM_DUO, PAUSE,
  CARD_P: PAUSE + 50,                             // the card changes in place (first) ...
  NOTE1: PAUSE + 600,                             // ... then the note "Paused by Rachitaa (said in the call)."
  CAP2: PAUSE + 1200,
  P_AT, P_END, CAM_CARD, CUR_GO, CAP3: BACK, PRESS, RESUME,
  CARD_R: RESUME,                                 // the card back to "👋 I'm listening …"
  NOTE2: RESUME + 550,                            // "Listening again (Rachitaa resumed)."
  CAP4, HL_N,
  END: SEES_END + 1000,                           // ~1 s after the last word
};
const DURATION = T.END + KIT.endCard.holdMs;     // the end card is silent (Karthi, 10 Dec 2026)
const LINES: Line[] = [
  { id: "pause", at: T.R_AT, gainDb: -3.5 },      // Rachitaa (bf_emma): "Max, pause."  (file -18.3 LUFS, levelled to ~-22)
  { id: "budget", at: T.P_AT, gainDb: 1 },        // Prince (am_michael): "Thanks. Now, the budget, just between us."  (-23.0)
  { id: "back", at: BACK },                       // narration: "One click on Resume, and I'm back."  (-22.6)
  { id: "sees", at: T.CAP4 },                     // narration: "Everyone in the meeting sees it."  (-22.2)
];

const rLevel = (t: number) => mouthOf(levelAt(t, T.R_AT, V.pause));
const pLevel = (t: number) => mouthOf(levelAt(t, T.P_AT, V.budget));
const talkRing = (t: number, from: number, to: number) => at(t, from - 300, 140, EASE.out) * (1 - at(t, to + 60, 220, EASE.std));
const R_SPEECH = speechOf(V, LINES[0]);
const P_SPEECH = speechOf(V, LINES[1]);

// ---------------------------------------------------------------- words (code texts, truth sheet 1.15 / 3.7 / 3.8)
const SUBS: Sub[] = [
  { who: "Rachitaa", text: V.pause.text, from: -400, to: T.R_END + 450 },
  { who: "Prince", text: V.budget.text, from: P_SPEECH.from - 40, to: P_SPEECH.to + 300 },
];
const CUES: Cue[] = [
  { text: "Anyone in the meeting can pause Max.", from: -500, to: T.CAP2 },
  { text: "While paused, he hears nothing.", from: T.CAP2, to: T.CAP3 },
  { text: "One click and he's back.", from: T.CAP3, to: T.CAP4 },
  { text: "Everyone in the meeting sees it.", from: T.CAP4, to: T.END },
];
const BY = "Rachitaa (said in the call)";
const AT_TEXT = "14:08";
const NOTE_PAUSED = "Paused by Rachitaa (said in the call).";
const NOTE_RESUMED = "Listening again (Rachitaa resumed).";

// ---------------------------------------------------------------- Max's face and tile
/** listening (his ripple follows her voice) → asleep at the pause (deaf to Prince) → listening + stretch on Resume. */
const FACE: MaxScript["events"] = [
  { at: 0, state: "listening" },
  { at: T.PAUSE / 1000, state: "sleepy" },
  { at: T.RESUME / 1000, state: "listening", move: "stretch" },
];
const FACE_UNTIL = T.END / 1000;
const faceLevel = (s: number) => { const t = s * 1000; return t < T.PAUSE ? Math.min(1, rLevel(t) * 1.4) : 0; };
const STATE_WORDS = [{ at: -1, word: "Listening" }, { at: T.PAUSE, word: "Paused" }, { at: T.RESUME, word: "Listening" }];
/** The night tint on his tile while paused (0..1). */
const nightAt = (t: number) => at(t, T.PAUSE, 900, EASE.out) * (1 - at(t, T.RESUME, 600, EASE.std));
const rgbMix = (a: number[], b: number[], k: number) => `rgb(${a.map((v, i) => Math.round(mix(v, b[i], k))).join(" ")})`;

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
const CARD_W = CHAT.w - 24;
const FROM_H = 22;                 // "Max · 14:08" line (18) + the message's top margin (4)
const MSG_GAP = 12;                // between messages
const SAME_GAP = 4;                // a second message from the same sender, right after (Teams groups them: no name line)
const MAX_SIZE = 150;

/** Focus (phone-first rule): a part turns sharp BEFORE the camera moves to it, the rest turns soft only AFTER it has
 *  arrived (a blur filter on moving text draws stepped). */
const FOCUS: { at: number; to: 0 | 1; keys: string[]; ms?: number }[] = [
  { at: T.CAM_DUO + 800, to: 1, keys: ["R", "call"] },
];
function soft(t: number, k: string): number {
  let f = 0;
  for (const e of FOCUS) if (e.keys.includes(k)) f = mix(f, e.to, at(t, e.at, e.ms ?? KIT.focus.ms, EASE.std));
  return f;
}

// ---------------------------------------------------------------- the scene
function M4Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const hiH = m.get("hi", { x: 0, y: 0, w: CARD_W, h: 112 }).h;       // the card, listening view
  const pzBox = m.get("pz", { x: 0, y: 0, w: CARD_W, h: 160 });        // the card, paused view
  const pzH = pzBox.h;
  const res = m.get("resume", { x: 12, y: 126, w: 70, h: 24 });        // Resume inside the paused view
  const n1H = m.get("n1", { x: 0, y: 0, w: CARD_W, h: 34 }).h;
  const n2H = m.get("n2", { x: 0, y: 0, w: CARD_W, h: 34 }).h;

  /** The meeting chat, bottom-anchored (a chat sits at its newest message): the notice card (height `boxH`), then the
   *  notes; `p1` / `p2` 0..1 = a note rising in from below, the list above shifting up on the same spring. */
  const stack = (boxH: number, p1: number, p2: number) => {
    let bottom = LIST.h - 12;
    const n2 = bottom - n2H + (1 - p2) * (n2H + SAME_GAP);
    bottom -= (n2H + SAME_GAP) * p2;
    const n1 = bottom - (FROM_H + n1H) + (1 - p1) * (FROM_H + n1H + MSG_GAP);
    bottom -= (FROM_H + n1H + MSG_GAP) * p1;
    return { n1, n2, hi: bottom - (FROM_H + boxH) };
  };

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    // A: the whole call, its bottom edge just above her subtitle (as M1), so the subtitle and the caption sit on the
    // orange below the window and the voice label on the orange above it
    const zA = 0.87, edgeA = 402;
    const camA: Cam = { z: zA, cx: CALL.x + CALL.w / 2, cy: CALL.y + CALL.h - (edgeA - stage.uh / 2) / zA };
    // DUO: Max's tile and the meeting chat side by side (as M1): he falls asleep on the left while the card changes on
    // the right; the tiles' bottom stays above the subtitle
    const duo: Box = { x: TILES.M.x - 6, y: TILES.M.y, w: CHAT.x + CHAT.w - TILES.M.x + 6, h: TILES.M.h };
    const camDuo = frameBox(duo, stage, { z: 1.28, screenY: 0.385 });
    // CARD: a gentle push on Max (badge and face whole) and the chat, from its head (whole, never cut by the frame's
    // top edge) to the newest note, which stays above the caption
    const sP = stack(pzH, 1, 0);
    const zC = 1.4, noteBottom = LIST.y + LIST.h - 12, CAP_TOP = stage.uh - 26 - 46;
    const camCard: Cam = {
      z: zC,
      cx: (TILES.M.x - 4 + CHAT.x + CHAT.w + 4) / 2,
      cy: noteBottom - (CAP_TOP - 12 - stage.uh / 2) / zC,
    };
    // Resume's centre at the click (the paused card, the first note in, the second not yet)
    const resC = {
      x: LIST.x + 12 + (res.x - pzBox.x) + res.w * 0.5,
      y: LIST.y + sP.hi + FROM_H + (res.y - pzBox.y) + res.h * 0.6,
    };
    return { camA, camDuo, camCard, resC };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots: Shot[] = [
    { at: T.CAM_DUO, cam: g.camDuo, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_CARD, cam: g.camCard, s: { vd: 0.8, bounce: 0 } },
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));
  const fs = (k: string) => defocus(soft(t, k), cam.z);

  // ------------------------------------------------ the call at t
  const night = nightAt(t);
  const elapsed = 8 * 60 + 2 + Math.floor(t / 1000);                  // the call has run 8 min (14:00 → 14:08)
  const local = (b: Box) => ({ left: b.x - CALL.x, top: b.y - CALL.y, width: b.w, height: b.h });
  const faceKey = Math.round(Math.min(t, FACE_UNTIL * 1000));

  // the notice card changes in place twice (card.status): the old view fades out (2 px blur), the box morphs to the
  // new height, the new view's parts come in one after the other
  const mP = at(t, T.CARD_P, KIT.morph.ms, EASE.decel), mR = at(t, T.CARD_R, KIT.morph.ms, EASE.decel);
  const boxH = mix(mix(hiH, pzH, mP), hiH, mR);
  const out1 = at(t, T.CARD_P, 150, EASE.std), out2 = at(t, T.CARD_R, 150, EASE.std);
  const blurOut = (a: number): CSSProperties => ({ opacity: a, filter: a < 1 ? `blur(${2 * (1 - a)}px)` : undefined });
  const stagger = (start: number, n: number) => Array.from({ length: n }, (_, i) => enter(t, start + 100 + i * KIT.cardIn.staggerMs));
  const pzGroups = stagger(T.CARD_P, 3), hiBack = stagger(T.CARD_R, 2);
  const mi = KIT.messageIn;
  const p1 = sp(t, T.NOTE1, mi.spring), a1 = at(t, T.NOTE1, mi.fadeMs, EASE.out);
  const p2 = sp(t, T.NOTE2, mi.spring), a2 = at(t, T.NOTE2, mi.fadeMs, EASE.out);
  const st = stack(boxH, p1, p2);
  const rise = (p: number) => `translateY(${mi.dy * (1 - p)}px) scale(${mix(mi.scaleFrom, 1, p)})`;

  // her cursor: in from the right to Resume, rests, clicks, then drifts off and fades
  const cur = cursorAt(t, { x: g.resC.x + 200, y: g.resC.y + 34 }, [   // from the right, over the card (never over the note text)
    { at: T.CUR_GO, dur: 600, to: g.resC },
    { at: T.PRESS + 180, dur: 500, to: { x: g.resC.x + 34, y: g.resC.y + 26 } },   // the hand moves off the card after the click
  ]);
  const curA = at(t, T.CUR_GO, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 200, 220, EASE.std));

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <div className="mt-shadow" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }} />
          <div className="mt-call" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }}>
            <div className="mt-bar" style={{ height: CALL.bar, ...fs("call") }}>
              <span className="mt-dot" />
              <strong>Pricing weekly</strong>
              <span className="mt-time">{String(Math.floor(elapsed / 60)).padStart(2, "0")}:{String(elapsed % 60).padStart(2, "0")}</span>
            </div>

            <W4Person who="P" box={local(TILES.P)} micOn level={pLevel(t)} talk={talkRing(t, P_SPEECH.from, P_SPEECH.to)} />
            <W4Person who="K" box={local(TILES.K)} />
            <W4Person who="R" box={local(TILES.R)} micOn level={rLevel(t)} talk={talkRing(t, R_SPEECH.from, R_SPEECH.to)} style={fs("R")} />

            {/* Max's tile: listening (ripple with her voice) → asleep under a night tint → listening again (stretch) */}
            <div className="mt-tile" style={{ ...local(TILES.M), overflow: "visible" }}>
              {night > 0.001 && <span className="m4x-night" style={{ opacity: night }} />}
              <div className="m4x-face">
                <MaxCharacter key={faceKey} size={MAX_SIZE} onDark interactive={false} reducedMotion={false} listenStyle="ripple"
                  script={{ t: Math.min(t, FACE_UNTIL * 1000) / 1000, events: FACE, level: faceLevel, until: FACE_UNTIL, preroll: 2 }} />
              </div>
              <W4Swap t={t} className="mt-state" style={{
                transform: "translateX(-50%)",
                background: rgbMix([46, 50, 60], [52, 58, 92], night), color: rgbMix([233, 234, 238], [223, 227, 255], night),
              }} items={STATE_WORDS.map((s) => ({ at: s.at, node: s.word }))} />
              <span className="mt-name"><span className="mt-tag">AI</span> Max</span>
            </div>

            {/* the meeting chat: Max's notice card (since he joined, 14:00), then his two notes */}
            <div className="mt-chat" style={local({ x: CHAT.x, y: CHAT.y, w: CHAT.w, h: CHAT.h })}>
              <div className="mt-chat-head">Chat <span>Files</span></div>
              <div className="mt-list" style={{ top: CHAT.head, height: LIST.h }}>
                <div className="mt-msg" style={{ top: 0, width: CARD_W, transform: `translateY(${st.hi}px)` }}>
                  <W4From time="14:00" />
                  <M4Box h={boxH}>
                    {t < T.CARD_R ? (
                      out1 < 1 && <div style={blurOut(1 - out1)}><M4Listening t={t} /></div>
                    ) : (
                      <M4Listening t={t} groups={hiBack} />
                    )}
                    {t >= T.CARD_P + 100 && out2 < 1 && (
                      <div style={blurOut(1 - out2)}><M4Paused t={t} by={BY} atText={AT_TEXT} pressAt={T.PRESS} groups={pzGroups} /></div>
                    )}
                  </M4Box>
                </div>
                {t >= T.NOTE1 && (
                  <div className="mt-msg" style={{ top: 0, width: CARD_W, transformOrigin: "0 100%", opacity: a1, transform: `translateY(${st.n1}px) ${rise(p1)}` }}>
                    <W4From time="14:08" />
                    <M4Note lit={at(t, T.HL_N, KIT.highlight.inMs, EASE.out)}>{NOTE_PAUSED}</M4Note>
                  </div>
                )}
                {t >= T.NOTE2 && (
                  <div className="mt-msg" style={{ top: 0, width: CARD_W, transformOrigin: "0 100%", opacity: a2, transform: `translateY(${st.n2}px) ${rise(p2)}` }}>
                    <M4Note style={{ marginTop: 0 }} lit={at(t, T.HL_N + 300, KIT.highlight.inMs, EASE.out)}>{NOTE_RESUMED}</M4Note>
                  </div>
                )}
              </div>
            </div>

            <div className="mt-tools" style={{ height: CALL.tools, ...fs("call") }}>
              <span className="mt-tool"><W4IconMic /></span>{/* her own view: she is unmuted */}
              <span className="mt-tool"><W4IconCam /></span>
              <span className="mt-tool"><W4IconShare /></span>
              <span className="mt-tool on"><W4IconChat /></span>
              <span className="mt-tool leave"><W4IconPhone /></span>
            </div>
          </div>
          <Logo x={14} y={23} track="meetings" />
          <Cursor p={cur} t={t} pressAt={[T.PRESS]} opacity={curA} />
        </Camera>
      </div>

      <Subtitles t={t} subs={SUBS} stage={stage} />
      <Captions t={t} cues={CUES} stage={stage} />
      <VoiceNote stage={stage} text="Computer-generated voices" />
      <EndCard t={t} start={T.END} track="meetings" line="You decide when he listens." />

      {/* layout probe: the card's two views and the notes, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: CARD_W }}>
        <div ref={m.mark("hi")} className="m4-flow" style={{ width: CARD_W }}><M4Listening t={0} /></div>
        <div ref={m.mark("pz")} className="m4-flow" style={{ width: CARD_W }}>
          <M4Paused t={0} by={BY} atText={AT_TEXT} resumeRef={m.mark("resume")} />
        </div>
        <div style={{ width: CARD_W }}><M4Note innerRef={m.mark("n1")} style={{ marginTop: 0 }}>{NOTE_PAUSED}</M4Note></div>
        <div style={{ width: CARD_W }}><M4Note innerRef={m.mark("n2")} style={{ marginTop: 0 }}>{NOTE_RESUMED}</M4Note></div>
      </div>
    </>
  );
}

export const M4: ClipDef = {
  id: "M4",
  title: "Anyone can pause him",
  track: "meetings",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Rachitaa: “Max, pause.”" },
    { at: T.CAM_DUO, name: "Camera: Max and the chat" },
    { at: T.PAUSE, name: "Paused: asleep, card in place" },
    { at: T.NOTE1, name: "Note: Paused by Rachitaa" },
    { at: T.P_AT, name: "Prince talks (nothing heard)" },
    { at: T.CAM_CARD, name: "Camera: push on the card" },
    { at: T.CAP3, name: "“One click on Resume, and I'm back.”" },
    { at: T.PRESS, name: "Resume" },
    { at: T.RESUME, name: "Listening again: stretch" },
    { at: T.NOTE2, name: "Note: Listening again" },
    { at: T.CAP4, name: "“Everyone in the meeting sees it.”, both notes lit" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1500, T.PAUSE + 700, T.NOTE1 + 800, T.P_AT + 1200, T.CAM_CARD + 900, T.PRESS, T.RESUME + 600, T.NOTE2 + 600, T.HL_N + 1000, T.END + 1200, DURATION - 200],
  poster: T.P_AT + 1200,
  Scene: M4Scene,
};
