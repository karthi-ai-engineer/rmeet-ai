// C15 · Your private chat stays private · library · Memory you control (scripts v4, 10-video-scripts.md).
// What you tell Max in your private chat stays there: your team lead's questions can't reach it, and his Max Setup
// shows settings, not your chats.
//
// Truth (12-truth-sheet rules 3, 7, 9, 11; §4 row C15), checked in the code:
// - The example (sixth review: the old Larkspur bid looked like hiding work from the team lead) is the world's m739, a
//   harmless personal preference said only in Rachitaa's 1:1 chat with Max (memory scenario M09 "preference_private",
//   seen only in max-rachitaa); shortened ("Also," left out). Max's reply is AI words in the world's style (m734 "Got
//   it, Prince: bullets from now on.").
// - Prince asks "What has Rachitaa been asking you?" in HIS 1:1 chat. Max's tools only show what everyone who reads
//   the answer may see (max/agent/prompts/max.md "How you work"): her 1:1 chat is never in them, and a fact said only
//   there is never used elsewhere (max/memory/facts.py, "Privacy per evidence"; tests M09, M12, abstain A4/A6). The
//   prompt's not-found: starts with 🔍, never hints that anything private exists; its fixed channel wording is "I
//   couldn't find anything I can share here." His answer is AI words in that style. (Questions she asked Max in a
//   shared channel the team can see; this story has none.) The voice, not Max's answer, says the rule plainly.
// - A quick 1:1 answer has typing dots, no Working card (rule 2).
// - Prince is the team lead and a setup admin: his Max app has Knowledge and Setup (rule 3). Setup › Review is drawn
//   from SetupTab.tsx (ReviewScreen, summary()) and max/setup/service.py; the Places list holds channels and group
//   chats, never 1:1 chats with Max (:216). One still shot of the Review card: the settings' names sharp, their values,
//   "Recent changes" and the steps list soft or out of the shot (sixth review: no raw settings text, and the step
//   "Departments and chats" (= the team's channels and group chats) is cropped, never renamed).
// - Story day Wed 9 Dec 2026: Rachitaa 08:31 (m739), Prince asks 10:10.
//
// Layout: C2's split screen (two private chats side by side, a name tag above each, as an annotation outside the app),
// then a fade through to Prince's Max app › Setup › Review, then back to the two chats. Each screen has its own camera
// (a cut is never seen: the hidden screen's camera moves only while it is invisible). The Max logo is held on the frame.
//
// Narration (research 19; Max, first person; tools/make_voice.py, C15.audio.json). The end card is silent (10 Dec 2026).
//   open   (AT.open, over her message and Max's reply)              "What you tell me in our private chat stays between us."
//   turn   (AT.turn, the camera has settled on Prince's chat)       "Now Prince, your team lead, asks me about you."
//   prince (AT.prince, "private" as his 🔍 answer lands)            "Your private chat stays private, even from him."
//   setup  (AT.setup, the settings list)                            "In Setup, Prince sees settings. Never your chats."
//   here   (AT.here, both chats, the marker behind hers on "here")  "Only you see what you ask me here."
// Silence while Prince types (never talk over typing).
//
// Beats (ms): 0 her message, Max typing · 1900 Max's reply · 5000 camera to Prince's chat · 8850 he types · 11450
// sent · 11850 Max typing · 12750 "🔍 I couldn't find anything I can share about that." · 16500 fade through to Setup ›
// Review (one still shot) · 20700 fade back to both chats, wide, slow push towards hers · 24100 end card (silent).
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, frameBox, unionBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C15.audio.json";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, buttonPress, caretOn, mix, sp, typedCount, typingSchedule } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AnswerContent, AppWindow, Avatar, Caret, DayLine, Msg, defocus, feedBox, type Who } from "../studio/ui";
import { OwnMsg, TypingDots } from "../studio/ui/dm";
import { SetupReview } from "../studio/ui/c15-setup-review";
import "./C15.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  R_ANS: 1900,        // Max's typing dots (already there at 0) grow into his reply
  CAM_P: 5000,        // camera to Prince's chat (her message readable 5 s, still in view while it moves; settles ≈ 5850)
  FOCUS: 8800,        // his composer takes focus (after line 2, "Now Prince, your team lead, asks me about you.")
  TYPE: 8850,         // typing starts (first key after the 350 ms think pause: 9200), 17 chars/s
  SEND: 11450,        // Enter: message.out (last key ≈ 11.15 s)
  DOTS: 11850,        // Max typing (message.in)
  P_ANS: 12750,       // the dots grow into the not-found answer
  FADE_S: 16500,      // fade through to Prince's Max app › Setup › Review, framed on the settings list (answer readable 3.75 s)
  FADE_R: 20700,      // fade back to both chats, wide
  PUSH_R: 21100,      // the slow push towards her chat (the calm payoff)
  END: 24100,         // ~1 s after line 5 ends (23.1 s)
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- voice-over (C15.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "open", at: 300 },                 // "What you tell me in our private chat stays between us."  (the rule first)
  { id: "turn", at: T.CAM_P + 1000 },      // "Now Prince, your team lead, asks me about you."  (camera settled on him)
  { id: "prince", at: T.DOTS + 250 },      // "Your private chat stays private, even from him."  ("private" as his 🔍 answer lands)
  { id: "setup", at: T.FADE_S + 700 },     // "In Setup, Prince sees settings. Never your chats."  (the settings list)
  { id: "here", at: T.FADE_R + 750 },      // "Only you see what you ask me here."  (both chats; the marker on "here")
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (world m737 / m738, test A4, truth sheet)
const R_MSG = "Please always give me dates with the weekday, I mix them up otherwise.";
const R_REPLY = "Got it, Rachitaa: dates with the weekday from now on.";
const P_Q = "What has Rachitaa been asking you?";
const P_ANS: ReactNode = <><span className="st-emoji">🔍</span> I couldn't find anything I can share about that.</>;
const TYPED = typingSchedule(P_Q, { start: T.TYPE, cps: 17, seed: 15 });

// captions: the short form of each line (the voice says "I", the caption says "Max"); each leaves with its screen
const CUES: Cue[] = [
  { text: "Your private chat with Max stays between you two.", from: 200, to: T.CAM_P },
  { text: "Now Prince, your team lead, asks Max about you.", from: AT.turn, to: AT.prince },
  { text: "Your private chat stays private, even from him.", from: AT.prince, to: T.FADE_S - 150 },
  { text: "In Setup, Prince sees settings. Never your chats.", from: AT.setup, to: T.FADE_R - 150 },
  { text: "Only you see what you ask Max here.", from: AT.here, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// two private chats side by side (C2's split), a name tag above each; short windows, so a close shot of one chat
// holds its name tag, its messages and its composer above the caption
const WIN_W = 424, WIN_H = 314, WIN_GAP = 24, WIN_Y = 86, TAG_Y = 48, TAG_H = 30;
const WIN_LX = (960 - (WIN_W * 2 + WIN_GAP)) / 2;
const win = (x: number) => ({ x, y: WIN_Y, w: WIN_W, h: WIN_H, rail: 0, top: 48, composer: 56, pad: 18 });
const WL = win(WIN_LX), WR = win(WIN_LX + WIN_W + WIN_GAP);
const FL = feedBox(WL), FR = feedBox(WR);
const PADX = 18;                 // feed side padding
const COL = FL.w - PADX * 2;     // content column
const BODY_X = 40;               // Max's message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + bubble margin 4
const ANS_MAX = 300;             // Max's answer bubble, widest
const DOTS = { w: 64, h: 36 };   // the typing bubble
const GAP = 14;
const BOTTOM = FL.h - 14;
// Prince's Max app › Setup: one window with the rail, no composer, his name tag above it
const SWIN = { x: 60, y: 50, w: 840, h: 412, rail: 58, top: 48, composer: 0, pad: 22 };
const SFEED = feedBox(SWIN);
const S_TAG_Y = 13;
const PAN = { vd: 0.85, bounce: 0 };
const MARK = (a: number) => `rgb(214 41 111 / ${a})`;   // the memory track's colour, for the markers

type Side = "L" | "R";
type K = "d" | "q" | "slot";
const ORDER: K[] = ["d", "q", "slot"];

/** Feed-local tops (bottom-anchored, as a chat sits at its newest message). `pres` 0..1 = a block rising in from
 *  below; the list above shifts up on the same spring. */
function stack(h: Record<K, number>, pres: Record<K, number>) {
  const top = {} as Record<K, number>;
  let bottom = BOTTOM;
  for (let i = ORDER.length - 1; i >= 0; i--) {
    const k = ORDER[i];
    top[k] = bottom - h[k] + (1 - pres[k]) * (h[k] + GAP);
    bottom -= (h[k] + GAP) * pres[k];
  }
  return top;
}

/** Focus per chat window: a window turns sharp before the camera moves to it; the other softens only after the
 *  camera has arrived. Both come back sharp (while hidden) for the last shot. */
const FOCUS: { at: number; sharp: Side[]; ms?: number }[] = [
  { at: 0, sharp: ["L"] },
  { at: T.CAM_P - 250, sharp: ["L", "R"] },
  { at: T.CAM_P + 750, sharp: ["R"] },
  { at: T.FADE_S + 300, sharp: ["L", "R"], ms: 0 },
];
function softChat(t: number, k: Side): number {
  let f = FOCUS[0].sharp.includes(k) ? 0 : 1;
  for (let i = 1; i < FOCUS.length; i++) {
    const e = FOCUS[i], to = e.sharp.includes(k) ? 0 : 1;
    f = e.ms === 0 ? (t >= e.at ? to : f) : mix(f, to, at(t, e.at, KIT.focus.ms, EASE.std));
  }
  return f;
}
/** Name tags: Rachitaa's leaves as the camera starts to pan, Prince's comes in as it arrives; both for the last shot. */
function tagOp(t: number, k: Side): number {
  if (t >= T.FADE_S + 300) return 1;
  return k === "L" ? 1 - at(t, T.CAM_P, 220, EASE.std) : at(t, T.CAM_P + 500, 300, EASE.out);
}
/** Focus on the Setup page: the settings' names (and "Change") stay sharp; their values, the line under the title and
 *  "Recent changes" are soft from the page's first frame (sixth review: never raw settings text in the shot). */
const S_SOFT: Record<string, number> = { nav: 2, sub: 1, sum: 1, changes: 2 };   // the edges of the shot: softer
const softSetup = (_t: number, k: string) => S_SOFT[k] ?? 0;   // soft from the first frame of the page

/** screen.fadeThrough: out 150 ms (std), the next one in 300 ms (out) from 120 ms later. */
function screenOp(t: number, inAt: number | null, outAt: number | null): number {
  const a = inAt === null ? 1 : at(t, inAt + 120, KIT.fadeThrough.inMs, EASE.out);
  const b = outAt === null ? 0 : at(t, outAt, KIT.fadeThrough.outMs, EASE.std);
  return Math.min(a, 1 - b);
}
const inScale = (t: number, inAt: number) => mix(0.96, 1, at(t, inAt + 120, KIT.fadeThrough.inMs, EASE.out));

/** Max's message bubble (white) with an answer inside. */
function MaxBubble({ children, w, h }: { children: ReactNode; w?: number; h?: number }) {
  return <div className="c15-bub" style={{ width: w, height: h, maxWidth: w === undefined ? ANS_MAX : undefined }}>{children}</div>;
}

/** The send arrow (Teams' paper plane, simplified; as C6). */
const SendIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
    <path d="M1.6 2.2 L14.6 8 L1.6 13.8 L3.4 8 Z M3.4 8 H8.6" fill="currentColor" stroke="currentColor" strokeWidth="0.9"
      strokeLinejoin="round" />
  </svg>
);

/** Prince's composer: focus, typing (our caret), Enter sends; the text leaves as the message goes out (as C6). */
function Composer({ t }: { t: number }) {
  const focus = at(t, T.FOCUS, 200, EASE.out) * (1 - at(t, T.SEND + 900, 300, EASE.std));
  const sent = t >= T.SEND;
  const n = sent ? P_Q.length : typedCount(t, TYPED.times);
  const last = n > 0 ? TYPED.times[n - 1] : T.FOCUS;
  const txtA = 1 - at(t, T.SEND, 120, EASE.std);
  const armed = at(t, TYPED.times[0], 150) * (1 - at(t, T.SEND + 60, 200, EASE.std));
  const press = buttonPress(t, T.SEND);
  const caret = focus > 0.5 && caretOn(t, sent ? T.SEND : last);
  const phA = sent ? at(t, T.SEND + 100, 150) : n === 0 ? 1 : 0;
  return (
    <div className="st-compose-box c15-compose">
      {focus > 0 && <span className="c15-ring" style={{ opacity: focus }} />}
      <div className="c15-field">
        {!sent && n > 0 && <span>{P_Q.slice(0, n)}<Caret on={caret} /></span>}
        {sent && txtA > 0 && <span style={{ opacity: txtA }}>{P_Q}</span>}
        {(n === 0 || sent) && <span><Caret on={caret} /><span className="st-ph" style={{ opacity: phA }}>Type a message</span></span>}
      </div>
      <span className="c15-send" style={{ transform: press.scale !== 1 ? `scale(${press.scale})` : undefined }}>
        <span style={{ position: "absolute", left: 4, top: 4, color: "var(--ink-3)", opacity: 1 - armed }}><SendIcon /></span>
        <span style={{ position: "absolute", left: 4, top: 4, color: "var(--t-answers)", opacity: armed }}><SendIcon /></span>
      </span>
    </div>
  );
}
const Idle = () => <div className="st-compose-box"><span className="st-ph">Type a message</span></div>;

/** A name tag above a window (an annotation outside the app). */
function Tag({ who, children, x, y, w, opacity = 1 }: { who: Who; children: ReactNode; x: number; y: number; w: number; opacity?: number }) {
  if (opacity <= 0.001) return null;
  return <p className="c15-who" style={{ left: x, top: y, width: w, height: TAG_H, opacity }}><Avatar who={who} />{children}</p>;
}

// ---------------------------------------------------------------- the scene
function C15Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const qL = m.get("qL", { x: 0, y: 0, w: COL, h: 80 }).h;
  const qLb = m.get("qLb", { x: COL - 300, y: 20, w: 300, h: 60 });
  const qR = m.get("qR", { x: 0, y: 0, w: COL, h: 58 }).h;
  const ans = { L: m.get("ansL", { x: 0, y: 0, w: ANS_MAX, h: 64 }), R: m.get("ansR", { x: 0, y: 0, w: ANS_MAX, h: 84 }) };
  const sContent = m.get("content", { x: 188, y: 14, w: 580, h: 330 });
  const sSr = m.get("sr", { x: 0, y: 0, w: SFEED.w, h: SFEED.h });   // the page's origin in the probe
  const sH2 = m.get("h2", { x: 216, y: 28, w: 548, h: 20 });
  const sStyle = m.get("r_style", { x: 216, y: 230, w: 548, h: 22 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const tag = (W: typeof WL): Box => ({ x: W.x, y: TAG_Y, w: W.w, h: TAG_H });
    const winBox = (W: typeof WL): Box => ({ x: W.x, y: W.y, w: W.w, h: W.h });
    // A: Rachitaa's chat, close: her name tag, her message, Max's reply and the composer, above the caption; Prince's
    // window soft at the right edge. P: the same for Prince's chat.
    const camA = frameBox(unionBox(tag(WL), winBox(WL)), stage, { fill: 0.98, maxZ: 1.6, screenY: 0.43 });
    const camP = frameBox(unionBox(tag(WR), winBox(WR)), stage, { fill: 0.98, maxZ: 1.6, screenY: 0.43 });
    // W: both chats, the name tags above them, the caption on the background below
    const wideTop = TAG_Y, wideBottom = WIN_Y + WIN_H;
    const camW: Cam = { z: 1, cx: stage.uw / 2, cy: (wideTop + wideBottom) / 2 + (stage.uh / 2 - 0.44 * stage.uh) };
    // F: the calm payoff, a slow push in about a point left of centre, towards her chat (both windows stay whole; the
    // windows' bottom edge barely moves towards the caption)
    const zF = 1.04;
    const pf = { x: 400, y: FL.y + FL.h };
    const camF: Cam = { z: zF, cx: pf.x - (pf.x - camW.cx) / zF, cy: pf.y - (pf.y - camW.cy) / zF };
    // Setup: one still shot of the Review card, "Review" down to the last setting (Style). The frame's left edge is
    // the card's, so the steps list ("Departments and chats", which means the team's channels and group chats) is
    // out of the shot (sixth review); "Recent changes" sits below it, soft.
    const scroll = 0;
    const S = (b: Box): Box => ({ x: SFEED.x + b.x - sSr.x, y: SFEED.y + b.y - sSr.y - scroll, w: b.w, h: b.h });
    const card: Box = { x: S(sContent).x - 4, y: S(sH2).y - 16, w: sContent.w + 8, h: S(sStyle).y + sStyle.h + 18 - (S(sH2).y - 16) };
    // the card fits between the logo / voice label (top) and the caption (bottom): band 0.08-0.855 of the frame height
    const band = { top: 0.08 * stage.uh, bottom: 0.855 * stage.uh };
    const zS = Math.min(stage.uw / card.w, (band.bottom - band.top) / card.h);
    const camS: Cam = { z: zS, cx: card.x + card.w / 2, cy: card.y + card.h / 2 + (stage.uh / 2 - (band.top + band.bottom) / 2) / zS };
    // her message bubble (world x), for the marker behind it in the last shot
    const hlL: Box = { x: FL.x + PADX + qLb.x, y: 0, w: qLb.w, h: qLb.h };
    return { camA, camP, camW, camF, camS, scroll, hlL };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the cameras (one per screen)
  const chatShots: Shot[] = [
    { at: T.CAM_P, cam: g.camP, s: PAN },
    { at: T.FADE_S + 200, cam: g.camW, s: { vd: 0.6, bounce: 0 } },   // while the chats are hidden
    { at: T.PUSH_R, cam: g.camF, s: { vd: 2.6, bounce: 0 } },        // slow: reads as a held shot that breathes in
  ];
  const camC: Cam = camAt(t, g.camA, chatShots);
  const camSu: Cam = g.camS;   // a still shot
  const setupOn = (tt: number) => tt >= T.FADE_S + 135 && tt < T.FADE_R + 135;
  setMotion((tt) => (setupOn(tt) ? 0 : camSpeed(tt, g.camA, chatShots, stage)));

  // ------------------------------------------------ the screens
  const opC = t < T.FADE_R ? screenOp(t, null, T.FADE_S) : screenOp(t, T.FADE_R, null);
  const opS = screenOp(t, T.FADE_S, T.FADE_R);
  // the logo's wordmark turns ink while the Setup page covers the frame's top left corner, white again as it fades out
  const logoInk = opS;

  // ------------------------------------------------ the chats at time t
  const mi = KIT.messageIn;
  const rise = (p: number, dy: number) => `translateY(${dy * (1 - p)}px) scale(${mix(mi.scaleFrom, 1, p)})`;
  /** Max's message: typing dots that grow into the answer at `ansAt`. */
  const maxMsg = (s: Side, ansAt: number, time: string, words: ReactNode) => {
    const a = { w: ans[s].w + 1, h: ans[s].h };   // offsetWidth rounds down: +1 so the words wrap as measured
    const pM = sp(t, ansAt, mi.spring);
    const dotsA = 1 - at(t, ansAt, 120, EASE.std);
    const txtA = at(t, ansAt + 70, mi.fadeMs, EASE.out);    // the words come in with the bubble (never an empty bubble)
    const aiA = at(t, ansAt + 140, mi.fadeMs, EASE.out);
    return (
      <Msg who="M" name={`Max · ${time}`}>
        <MaxBubble w={mix(DOTS.w, a.w, pM)} h={mix(DOTS.h, a.h, pM)}>
          {dotsA > 0 && <TypingDots t={t} style={{ opacity: dotsA }} />}
          {txtA > 0 && (
            <div className="c15-ans" style={{ position: "absolute", left: 0, top: 0, width: a.w }}>
              <AnswerContent
                textStyle={{ opacity: txtA, transform: `translateY(${4 * (1 - txtA)}px)` }}
                aiStyle={{ opacity: aiA, transform: `translateY(${4 * (1 - aiA)}px)` }}>
                {words}
              </AnswerContent>
            </div>
          )}
        </MaxBubble>
      </Msg>
    );
  };
  const blk = (y: number, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${y}px)${more ? " " + more : ""}`,
  });

  // Rachitaa: her message and Max's dots are there from the start; the dots grow into his reply
  const boxL = mix(DOTS.h, ans.L.h, sp(t, T.R_ANS, mi.spring));
  const topL = stack({ d: 30, q: qL, slot: NAME_H + boxL }, { d: 1, q: 1, slot: 1 });
  // the calm payoff: a soft marker behind her message, as the last line says "here"
  const hlR = at(t, AT.here + 1150, KIT.highlight.inMs, EASE.out);   // about the word 'here'
  const feedL = (
    <>
      {hlR > 0 && <span className="st-hl" style={{
        left: g.hlL.x - FL.x - 5, top: 0, width: g.hlL.w + 10, height: g.hlL.h + 10, background: MARK(0.14), borderRadius: 18,
        transform: `translateY(${topL.q + qLb.y - 5}px) scaleX(${hlR})`,
      }} />}
      <div style={blk(topL.d)}><DayLine>Today</DayLine></div>
      <div style={blk(topL.q)}><OwnMsg time="08:31">{R_MSG}</OwnMsg></div>
      <div style={blk(topL.slot)}>{maxMsg("L", T.R_ANS, "08:31", R_REPLY)}</div>
    </>
  );

  // Prince: his question goes out (message.out), with the day line; Max's dots come in, then grow into the answer
  const pQ = sp(t, T.SEND, mi.spring), qA = at(t, T.SEND, mi.fadeMs, EASE.out);
  const pA = sp(t, T.DOTS, mi.spring), aA = at(t, T.DOTS, mi.fadeMs, EASE.out);
  const boxR = mix(DOTS.h, ans.R.h, sp(t, T.P_ANS, mi.spring));
  const topR = stack({ d: 30, q: qR, slot: NAME_H + boxR }, { d: pQ, q: pQ, slot: pA });
  const feedR = (
    <>
      {t >= T.SEND && <div style={blk(topR.d, { opacity: qA })}><DayLine>Today</DayLine></div>}
      {t >= T.SEND && (
        <div style={blk(topR.q, { opacity: qA, transformOrigin: "100% 100%" }, rise(pQ, 16))}>
          <OwnMsg time="10:10">{P_Q}</OwnMsg>
        </div>
      )}
      {t >= T.DOTS && (
        <div style={blk(topR.slot, { opacity: aA, transformOrigin: "0 100%" }, rise(pA, mi.dy))}>
          {maxMsg("R", T.P_ANS, "10:10", P_ANS)}
        </div>
      )}
    </>
  );

  const chat = (s: Side) => {
    const W = s === "L" ? WL : WR;
    const f = softChat(t, s);
    // Prince's window is out of the opening shot (a soft window cut by the frame's edge read as a mistake: sixth
    // review); it fades in as the camera starts its pan to him, and stays for the rest
    const op = s === "R" && t < T.FADE_S ? at(t, T.CAM_P - 200, 350, EASE.out) : 1;
    if (op <= 0) return null;
    const soft = defocus(f, camC.z);
    return (
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...soft,
        opacity: (soft?.opacity === undefined ? 1 : Number(soft.opacity)) * op }}>
        {/* only the shot's own tag shows (the other would sit under the logo or the voice label) */}
        <Tag who={s === "L" ? "R" : "P"} x={W.x} y={TAG_Y} w={W.w} opacity={tagOp(t, s)}>
          {s === "L" ? "Rachitaa" : <>Prince<span className="c15-role"> · team lead</span></>}
        </Tag>
        <AppWindow title="Max" tabs={["Chat"]} win={W} z={camC.z} composer={s === "L" ? <Idle /> : <Composer t={t} />}>
          {s === "L" ? feedL : feedR}
        </AppWindow>
      </div>
    );
  };
  const fs = (k: string) => defocus(softSetup(t, k), camSu.z);

  return (
    <div className="c15 st-abs" style={{ width: stage.uw, height: stage.uh }}>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        {opC > 0 && (
          <div className="st-abs" style={{ width: stage.uw, height: stage.uh, opacity: opC, isolation: "isolate" }}>
            <Camera cam={camC} stage={stage}>
              <div className="st-abs" style={t >= T.FADE_R ? { transform: `scale(${inScale(t, T.FADE_R)})`, transformOrigin: "50% 45%",
                width: stage.uw, height: stage.uh } : undefined}>
                {chat("L")}
                {chat("R")}
              </div>
            </Camera>
          </div>
        )}
        {opS > 0 && (
          <div className="st-abs c15-setup" style={{ width: stage.uw, height: stage.uh, opacity: opS, isolation: "isolate" }}>
            <Camera cam={camSu} stage={stage}>
              <div className="st-abs" style={{ width: stage.uw, height: stage.uh, transform: `scale(${inScale(t, T.FADE_S)})`,
                transformOrigin: "50% 45%" }}>
                <Tag who="P" x={SWIN.x} y={S_TAG_Y} w={SWIN.w}>Prince<span className="c15-role"> · team lead</span></Tag>
                <AppWindow title="Max" tabs={["Knowledge", "Setup"]} on={1} win={SWIN} chrome={softSetup(t, "s_chrome")} z={camSu.z}
                  composer={<></>}>
                  <div className="st-abs" style={{ width: SFEED.w, height: SFEED.h + g.scroll, transform: `translateY(${-g.scroll}px)` }}>
                    <SetupReview soft={fs} />
                  </div>
                </AppWindow>
              </div>
            </Camera>
          </div>
        )}
        {/* the small logo, top left of the frame (top right is the voice label's); held on the frame, not in the world:
            the cameras push in and would carry a world logo out of the frame */}
        {logoInk < 1 && <Logo x={22} y={19} track="memory" style={{ transform: "scale(1.2)", transformOrigin: "0 0", opacity: 1 - logoInk }} />}
        {logoInk > 0 && <Logo x={22} y={19} track="memory" style={{ transform: "scale(1.2)", transformOrigin: "0 0", opacity: logoInk, color: "var(--ink)" }} />}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="memory" line="Your chats with Max stay yours." />
      <VoiceNote stage={stage} />

      {/* layout probe: the same blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: stage.uw }}>
        <div style={{ width: COL }}>
          <div ref={m.mark("qL")} style={{ width: COL }}><OwnMsg time="08:31" bubbleRef={m.mark("qLb")}>{R_MSG}</OwnMsg></div>
        </div>
        <div style={{ width: COL }}>
          <div ref={m.mark("qR")} style={{ width: COL }}><OwnMsg time="10:10">{P_Q}</OwnMsg></div>
        </div>
        <div ref={m.mark("ansL")} className="c15-ans" style={{ display: "inline-block", maxWidth: ANS_MAX }}><AnswerContent>{R_REPLY}</AnswerContent></div>
        <div ref={m.mark("ansR")} className="c15-ans" style={{ display: "inline-block", maxWidth: ANS_MAX }}><AnswerContent>{P_ANS}</AnswerContent></div>
        <div ref={m.mark("sr")} style={{ position: "relative", width: SFEED.w, height: SFEED.h }}><SetupReview mk={m.mark} /></div>
      </div>
    </div>
  );
}

export const C15: ClipDef = {
  id: "C15",
  title: "Your private chat stays private",
  track: "memory",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Hook: her message, Max typing" },
    { at: T.R_ANS, name: "Max: “Got it, Rachitaa: dates with the weekday from now on.”" },
    { at: T.CAM_P, name: "Camera: Prince's chat" },
    { at: T.TYPE, name: "Prince types his question" },
    { at: T.SEND, name: "Sent" },
    { at: T.DOTS, name: "Max typing" },
    { at: T.P_ANS, name: "🔍 I couldn't find…" },
    { at: T.FADE_S, name: "Fade through to Setup › Review: the settings list" },
    { at: T.FADE_R, name: "Back to both chats" },
    { at: T.PUSH_R, name: "Slow push towards her chat" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 2600, 5000, 6900, 10000, 12000, 14000, 16000, 18000, 20200, 22000, 23900],
  poster: 22500,
  Scene: C15Scene,
};
