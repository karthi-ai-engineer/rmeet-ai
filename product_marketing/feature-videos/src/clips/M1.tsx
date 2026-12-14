// M1 · "Max, when do the new prices start?" · best-of · in the meeting (scripts v4, 10-video-scripts.md; viewer review 16).
// Say "Max" in a Teams meeting; he answers out loud and puts the full answer, with its source, in the meeting chat.
// Texts: truth sheet 12 (1.1 answer + "🎤 … asked in the call" + popover, 1.15 listening card + Pause, 3.3 ask by voice,
// 3.4 "One moment.", §4 row M1). Answer and spoken line are "expected, AI words"; the spoken line says what the chat
// answer says ("all desktop models", review 16). Source = Prince's decision post e205 in Product Planning > Pricing,
// Wed 2 Dec 2026 (world/messages/samples.yaml), its quote cut at 160 characters as max/teams/answer.py does.
// The simulator's top pill "Recording · Max is listening" is NOT drawn (truth rule 5): "everyone sees" rests on the
// 👋 card and Max's tile.
// Sound: Rachitaa's question (Kokoro bf_emma) and Max's lines (af_heart), tools/make_voice.py, + the simulator's
// two-note chime. Her mic bars and speaking ring, Max's lips and ring, and every subtitle follow the generated audio
// (M1.audio.json), still pure in t. Corner label: "Computer-generated voices" (both voices are).
//
// Real order (truth 3.3): the full answer lands in the meeting chat, then Max answers out loud. The camera holds
// Max and the chat together while that happens, and one caption says why both. Then the [1] source opens (C1's
// popover), while Max finishes; then the chat scrolls up to his 👋 card. No long hold on the talking face.
// After the meeting moment (third review): Max narrates the privacy part (first person, NARRATION_SPEED, research 19)
// and says the end line, as every clip does. No narration over the call itself.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, frameBox, unionBox, type Box, type Cam } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type AudioCue, type ClipDef } from "../studio/clip";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, mix, sp } from "../studio/kit";
import { MaxCharacter, type MaxScript } from "../studio/maxchar";
import { useMeasure } from "../studio/measure";
import { Subtitles, VoiceNote, type Sub } from "../studio/subtitle";
import { Cursor, cursorAt } from "../studio/cursor";
import { AiLine, Btn, Cite, PEOPLE, SourcePopover, defocus, type Source } from "../studio/ui";
import AUDIO from "./M1.audio.json";
import type { VoiceFile } from "../studio/voice";

// ---------------------------------------------------------------- sound (from the generated files)
type Voice = { ms: number; sentences: { text: string; from: number; to: number }[]; env: number[] };
const ASK = AUDIO.question as Voice;
const ONE = AUDIO["one-moment"] as Voice;
const SAID = AUDIO.answer as Voice;
const NOTICE = AUDIO.notice as VoiceFile;
const KEEP = AUDIO.keep as VoiceFile;
const SAY_END = AUDIO.end as VoiceFile;

// ---------------------------------------------------------------- timeline (ms)
const R_AT = 60;                                    // Rachitaa's question starts (the hook: she is already talking)
const R_END = R_AT + ASK.sentences[0].to;           // ... and ends
const CHIME = R_END + 120;                          // Max heard his name: chime, tile lights orange
const T = {
  R_AT, R_END, CHIME,
  CAP1: 900,                                        // the caption a beat after her subtitle (review 16)
  CAM_MAX: CHIME + 200, THINK: CHIME + 250,         // push in on Max; thinking
  ONE: CHIME + 2050,                                // "One moment." (said once when the answer takes over 2 s)
  CAM_DUO: CHIME + 2960,                            // Max and the chat in one shot
  ANSWER: CHIME + 3560,                             // the full answer lands in the chat...
  SAY: CHIME + 3860,                                // ...and he answers out loud
  CAM_POP: 9600, CUR_IN: 9750, CUR_GO: 9800,        // to the answer; the cursor goes to [1]
  HOVER: 10450, POP: 10600, LIFT: 11000,            // the source opens and lifts (while he finishes)
  CLOSE: 14240,                                     // ~0.7 s before he finishes ("…of December keep the old price.")
  CAM_CARD: 14640, SCROLL: 15390,                   // camera to the chat; then (camera still) the chat scrolls up to Max's 👋 card
  NOTICE: 16290,                                    // narration, once the chat is still: "Everyone in the call sees that I'm listening."
  HL: 19280,                                        // "I keep the text, never the audio." + highlight of that line on the card
  END: 22400,                                       // ~1 s after the last narration word
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // Max says the end line on the end card
const speechOf = (start: number, v: Voice) => ({ from: start + v.sentences[0].from, to: start + v.sentences[v.sentences.length - 1].to });
const ASK_SPEECH = speechOf(T.R_AT, ASK);
const ONE_SPEECH = speechOf(T.ONE, ONE);
const SAY_SPEECH = speechOf(T.SAY, SAID);

const AUDIO_CUES: AudioCue[] = [
  // the voices levelled to each other (files: question -19.4, one-moment -20.1, answer -22.0 LUFS)
  { src: "audio/M1/question.wav", at: T.R_AT, gainDb: -2.5 },
  { src: "audio/M1/chime.wav", at: T.CHIME, gainDb: 6 },   // the sim plays it at 0.12: +6 dB keeps it ~8 dB under the voice
  { src: "audio/M1/one-moment.wav", at: T.ONE, gainDb: -2 },
  { src: "audio/M1/answer.wav", at: T.SAY },
  // narration after the meeting moment (af_heart at narration speed, the same level as the answer)
  { src: "audio/M1/notice.wav", at: T.NOTICE },
  { src: "audio/M1/keep.wav", at: T.HL },
  { src: "audio/M1/end.wav", at: T.END + KIT.endCard.sayMs },
];

// ---------------------------------------------------------------- words (truth sheet + script)
const QUESTION = "Max, when do the new prices start?";
const SUBS: Sub[] = [
  { who: "Rachitaa", text: QUESTION, from: -400, to: R_END + 450 },   // already on screen at 0 (the hook)
  { who: "Max", text: "One moment.", from: ONE_SPEECH.from - 40, to: ONE_SPEECH.to + 500 },
  { who: "Max", text: SAID.sentences[0].text, from: T.SAY, to: T.SAY + SAID.sentences[1].from - 260 },
  { who: "Max", text: SAID.sentences[1].text, from: T.SAY + SAID.sentences[1].from - 260, to: T.SAY + SAID.ms + 200 },
];
const CUES: Cue[] = [
  { text: "Just say “Max” in your meeting.", from: T.CAP1, to: T.ANSWER + 150 },
  { text: "He answers out loud. The answer stays in the chat.", from: T.ANSWER + 150, to: T.POP },
  { text: "With its source.", from: T.POP, to: T.CAM_CARD },
  { text: "Everyone in the call sees Max is listening.", from: T.NOTICE, to: T.HL },
  { text: "Max keeps the text, never the audio.", from: T.HL, to: T.END },
];
// the [1] source (truth 1.1): Prince's decision post e205
const SOURCE: Source = {
  n: 1, icon: "💬",
  title: "Product Planning > Pricing: thread started by Prince on 2026-12-02",
  quote: "Decision from today's pricing review: all desktop models go up 5% from Wed 6 Jan, because of the memory price rise. Quotes sent before Fri 11 Dec keep the old…",
  chips: ["Product Planning > Pricing", "Wed 2 Dec 2026"],
  open: true,
};

// ---------------------------------------------------------------- layout (units): the call window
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
const FROM_H = 22;                 // "Max · 14:06" line (18) + card margin (4)
const MSG_GAP = 12;
const MAX_SIZE = 150;
const POP_W = 372;
const HL_COLOR = "rgb(247 99 12 / 0.24)";

/** Focus (phone-first rule: the rest softly blurred). A part turns sharp BEFORE the camera moves to it and the rest
 *  turns soft only AFTER the camera has arrived: a blur filter on moving text is drawn pixel-aligned and shows as
 *  doubled, stepped text inside the motion blur (seen in C1). */
const FOCUS: { at: number; to: 0 | 1; keys: string[]; ms?: number }[] = [
  { at: 0, to: 1, keys: ["P", "K", "chat", "hi", "ans"], ms: 0 },
  { at: T.CAM_MAX + 700, to: 1, keys: ["R", "bar"] },
  { at: T.CAM_DUO - 350, to: 0, keys: ["chat", "ans"], ms: 350 },
  { at: T.CAM_POP + 700, to: 1, keys: ["M"] },
  { at: T.CAM_CARD - 350, to: 0, keys: ["hi"], ms: 300 },
  { at: T.CAM_CARD + 900, to: 1, keys: ["ans"] },
  { at: T.CAM_CARD - 350, to: 0, keys: ["M"], ms: 300 },
];
function soft(t: number, k: string): number {
  let f = 0;
  for (const e of FOCUS) if (e.keys.includes(k)) f = e.ms === 0 ? e.to : mix(f, e.to, at(t, e.at, e.ms ?? KIT.focus.ms, EASE.std));
  return f;
}

// ---------------------------------------------------------------- voices as functions of t
/** A voice file's level (RMS, the simulator's measure, 10 ms steps) at t, for a file that starts at `start`. */
function envAt(t: number, start: number, v: Voice): number {
  const k = (t - start) / 10;
  if (k < 0 || k >= v.env.length - 1) return 0;
  const i = Math.floor(k);
  return mix(v.env[i], v.env[i + 1], k - i);
}
/** How loud Rachitaa is (0..1): her mic bars and Max's listening ripple follow her real voice. */
const rachLevel = (t: number) => { const r = envAt(t, T.R_AT, ASK); return r > 0.012 ? Math.min(1, Math.sqrt(r * 5)) : 0; };
/** Teams' speaking ring on her tile: on while she talks. */
const rachTalk = (t: number) => at(t, ASK_SPEECH.from - 300, 140, EASE.out) * (1 - at(t, ASK_SPEECH.to + 60, 220, EASE.std));
/** RMS of Max's voice at t (the simulator's measure, 10 ms steps). */
function maxRms(t: number): number {
  return Math.max(envAt(t, T.ONE, ONE), envAt(t, T.SAY, SAID));
}
/** How wide Max's mouth opens (teams_sim CallScreen mouthOf): quiet syllables still show, loud ones open it fully. */
const mouthOf = (rms: number) => (rms > 0.012 ? Math.min(1, Math.sqrt(rms * 5)) : 0);
const speaking = (t: number) => (t >= ONE_SPEECH.from && t <= ONE_SPEECH.to) || (t >= SAY_SPEECH.from && t <= SAY_SPEECH.to);

/** Max's face script (seconds): listening → heard (perk) → thinking → speaking "One moment." → thinking → speaking → listening. */
const FACE: MaxScript["events"] = [
  { at: 0, state: "listening" },
  { at: T.CHIME / 1000, move: "perk" },
  { at: T.THINK / 1000, state: "thinking" },
  { at: ONE_SPEECH.from / 1000, state: "speaking" },
  { at: ONE_SPEECH.to / 1000, state: "thinking" },
  { at: SAY_SPEECH.from / 1000, state: "speaking" },
  { at: SAY_SPEECH.to / 1000 + 0.1, state: "listening" },
];
const FACE_UNTIL = T.END / 1000;   // his tile is in the last shot too (listening): the face lives until the end card
const faceLevel = (s: number) => {
  const t = s * 1000;
  if (speaking(t)) return mouthOf(maxRms(t));
  return Math.min(1, rachLevel(t) * 1.4);
};
/** Words on Max's tile (the simulator's tile label: listening / thinking / speaking). */
const STATE_WORDS: { at: number; word: string }[] = [
  { at: -1, word: "Listening" }, { at: T.THINK, word: "Thinking" }, { at: ONE_SPEECH.from, word: "Speaking" },
  { at: ONE_SPEECH.to + 80, word: "Thinking" }, { at: SAY_SPEECH.from, word: "Speaking" }, { at: SAY_SPEECH.to + 100, word: "Listening" },
];
/** The tile is lit from "heard" until he is back to listening (sim: heard, thinking, speaking). */
const litAt = (t: number) => at(t, T.CHIME, 180, EASE.out) * (1 - at(t, SAY_SPEECH.to + 100, 400, EASE.std));

// ---------------------------------------------------------------- small parts
const rgbMix = (a: number[], b: number[], k: number) => `rgb(${a.map((v, i) => Math.round(mix(v, b[i], k))).join(" ")})`;
const ic = { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
const IconMic = () => <svg {...ic}><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>;
const IconMicOff = () => <svg {...ic}><path d="M3 3l18 18M9 9v2a3 3 0 0 0 5 2.2M15 10V6a3 3 0 0 0-5.7-1.3M5 11a7 7 0 0 0 11.3 5.5M19 11a7 7 0 0 1-.6 2.8M12 18v3" /></svg>;
const IconCam = () => <svg {...ic}><rect x="3" y="6" width="12" height="12" rx="2" /><path d="M15 10l6-3v10l-6-3z" /></svg>;
const IconShare = () => <svg {...ic}><rect x="3" y="4" width="18" height="13" rx="2" /><path d="M12 14V8M9 10l3-3 3 3M8 21h8" /></svg>;
const IconChat = () => <svg {...ic}><path d="M4 5h16v11H9l-5 4z" /></svg>;
const IconPhone = () => <svg {...ic}><path d="M3 15c5-5 13-5 18 0l-3 3-3-2v-2a10 10 0 0 0-6 0v2l-3 2z" /></svg>;

function Bars({ level, color }: { level: number; color: string }) {
  return (
    <span className="mt-bars">
      {[0.5, 1, 0.7, 0.85].map((k, i) => (
        <i key={i} style={{ height: 4 + 12 * k * level, background: level > 0.02 ? color : "var(--room-3)" }} />
      ))}
    </span>
  );
}

/** A person's tile. `micOn`: unmuted (Rachitaa, who speaks; the others are muted), `talk` 0..1 = speaking ring. */
function Person({ who, box, t, micOn = false, talk = 0, style }: {
  who: "P" | "K" | "R"; box: Box; t: number; micOn?: boolean; talk?: number; style?: CSSProperties;
}) {
  const p = PEOPLE[who];
  return (
    <div className="mt-tile" style={{ left: box.x - CALL.x, top: box.y - CALL.y, width: box.w, height: box.h, ...style }}>
      <span className="mt-face" style={{ background: p.color }}>{who}</span>
      <span className="mt-name">{micOn ? <IconMic /> : <IconMicOff />} {p.name}</span>
      {micOn && <Bars level={rachLevel(t)} color={p.color} />}
      <span className="mt-ring" style={{ boxShadow: "inset 0 0 0 2px rgb(255 255 255 / 0.8)", opacity: talk }} />
    </div>
  );
}

/** Max's 👋 listening card (truth 1.15). `hl` 0..1 sweeps the highlight over the "text, never the audio" line. */
function ListeningCard({ t, hl = 0, hlRef }: { t: number; hl?: number; hlRef?: (el: HTMLElement | null) => void }) {
  return (
    <div className="mt-card">
      <p>
        <span className="st-emoji">👋</span> I'm listening in this call. Say “Max” to ask me something.{" "}
        <span ref={hlRef} className="mt-hl" style={{
          backgroundImage: `linear-gradient(${HL_COLOR}, ${HL_COLOR})`, backgroundSize: `${100 * hl}% 100%`,
        }}>I keep the text for 30 days, never the audio.</span>
      </p>
      <div className="mt-card-foot"><Btn t={t}>Pause</Btn></div>
    </div>
  );
}

/** The meeting-chat answer to a spoken question (truth 1.1): "🎤 _Rachitaa asked in the call: "…"_", the answer
 *  with [1] markers (expected, AI words), "AI generated" and 👍 / 👎. */
function AnswerCard({ style, hot = 0, citeRef }: { style?: CSSProperties; hot?: number; citeRef?: (el: HTMLElement | null) => void }) {
  return (
    <div className="mt-card" style={style}>
      <p className="mt-asked"><span className="st-emoji" style={{ fontStyle: "normal" }}>🎤</span> Rachitaa asked in the call: “{QUESTION}”</p>
      <p>From <b>Wed 6 Jan 2027</b>, all desktop models go up 5% <Cite n={1} hot={hot} innerRef={citeRef} />. Quotes sent before Fri 11 Dec keep the old price <Cite n={1} />.</p>
      <AiLine />
    </div>
  );
}

function From({ time }: { time: string }) {
  return <p className="mt-from"><MaxCharacter still size={16} interactive={false} /> Max · {time}</p>;
}

function Swap({ t, items, style, className }: { t: number; items: { at: number; node: ReactNode }[]; style?: CSSProperties; className?: string }) {
  return (
    <span className={className} style={style}>
      {items.map((it, i) => {
        // the old word leaves first (120 ms), the new one comes in just after: never two words on top of each other
        const inP = i === 0 ? 1 : at(t, it.at + 100, 200, EASE.out);
        const next = items[i + 1];
        const outP = next ? at(t, next.at, 110, EASE.std) : 0;
        const a = Math.min(inP, 1 - outP);
        return <span key={i} style={{ opacity: a, transform: `translateY(${4 * (1 - inP) - 4 * outP}px)` }}>{it.node}</span>;
      })}
    </span>
  );
}

// ---------------------------------------------------------------- the scene
function M1Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();
  const hiH = m.get("hi", { x: 0, y: 0, w: CARD_W, h: 110 }).h;
  const ansH = m.get("ans", { x: 0, y: 0, w: CARD_W, h: 150 }).h;

  // chat list: the 👋 message, then the answer (rises in from below and pushes the 👋 card up), bottom-anchored
  const stack = (presence: number, scroll: number) => {
    let bottom = LIST.h - 12 + scroll;
    const ans = bottom - (FROM_H + ansH) + (1 - presence) * (FROM_H + ansH + MSG_GAP);
    bottom -= (FROM_H + ansH + MSG_GAP) * presence;
    return { ans, hi: bottom - (FROM_H + hiH) };
  };

  const cite = m.get("cite", { x: 200, y: 60, w: 18, h: 18 });      // [1] in the answer message (from its top-left)
  const popH = m.get("pop", { x: 0, y: 0, w: POP_W, h: 180 }).h;

  const g = useMemo(() => {
    // A: the whole call, its bottom edge just above Rachitaa's subtitle, so the subtitle and the caption sit on the
    // orange below the window (as in C1) and never cover the control bar; a little smaller than the free height, so
    // the corner label sits on the orange above the window, not on its corner (review 16)
    const zA = 0.87, edgeA = 402;
    const camA: Cam = { z: zA, cx: CALL.x + CALL.w / 2, cy: CALL.y + CALL.h - (edgeA - stage.uh / 2) / zA };
    const camMax = frameBox(TILES.M, stage, { z: 1.45, screenY: 0.43 });
    // DUO: Max's tile and the chat side by side (they are neighbours): he speaks on the left while the answer lands on
    // the right; the tiles' bottom stays above the subtitle
    const duo: Box = { x: TILES.M.x - 6, y: TILES.M.y, w: CHAT.x + CHAT.w - TILES.M.x + 6, h: TILES.M.h };
    const camDuo = frameBox(duo, stage, { z: 1.28, screenY: 0.385 });
    const s1 = stack(1, 0);
    const msgTop = { x: LIST.x + 12, y: LIST.y + s1.ans };
    const ansBox: Box = { x: msgTop.x, y: msgTop.y + FROM_H, w: CARD_W, h: ansH };
    // the source popover opens upwards from [1] (it is wider than the chat, so it reaches over Max's tile)
    const marker = { x: msgTop.x + cite.x + cite.w / 2, y: msgTop.y + cite.y + cite.h / 2 };
    const popLeft = clamp(CALL.x + 16, CALL.x + CALL.w - POP_W - 12, marker.x - POP_W * 0.55);
    const pop: Box = { x: popLeft, y: marker.y - cite.h / 2 - 8 - popH, w: POP_W, h: popH };
    const camPop = frameBox(unionBox(pop, ansBox), stage, { fill: 0.92, maxZ: 1.5, screenY: 0.39, freeH: 400 });
    // the lift: the popover rises to ~64 % of the frame width, a little towards the middle of the frame
    const liftS = clamp(1.04, 1.18, (KIT.lift.frameWidth * stage.uw) / (POP_W * camPop.z));
    const popC = { x: pop.x + pop.w / 2, y: pop.y + pop.h / 2 };
    const liftDx = (camPop.cx - popC.x) * 0.5;
    const liftDy = 0.5 * (camPop.cy + (0.39 - 0.5) * stage.uh / camPop.z - popC.y) + KIT.lift.dy;
    // scroll: the 👋 card's top comes back to the top of the list
    const scroll = Math.max(0, 12 - s1.hi);
    const s2 = stack(1, scroll);
    const hiBox: Box = { x: LIST.x + 12, y: LIST.y + s2.hi, w: CARD_W, h: FROM_H + hiH };
    // the 👋 card AND Max's whole tile (his "Listening" badge and face) while he says "everyone sees that I'm
    // listening" (fourth review: the tile was cut at the left edge)
    const camCard0 = frameBox(hiBox, stage, { z: 1.85, screenY: 0.41 });
    const camCard: Cam = { ...camCard0, cx: (TILES.M.x - 10 + CHAT.x + CHAT.w) / 2 };
    return { camA, camMax, camDuo, camPop, camCard, scroll, marker, pop, popC, liftS, liftDx, liftDy };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots = [
    { at: T.CAM_MAX, cam: g.camMax, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_DUO, cam: g.camDuo, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_POP, cam: g.camPop, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_CARD, cam: g.camCard, s: { vd: 0.9, bounce: 0 } },
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  const scrollAt = (tt: number) => g.scroll * sp(tt, T.SCROLL, { vd: 0.7, bounce: 0 });
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage) + Math.abs(scrollAt(tt + 1000 / 60) - scrollAt(tt)) * camAt(tt, g.camA, shots).z);

  // ------------------------------------------------ the call at t
  const rTalk = rachTalk(t);
  const lit = litAt(t);
  const voice = speaking(t) ? mouthOf(maxRms(t)) : 0;
  const ring = t >= T.CHIME ? at(t, T.CHIME, 1100, EASE.out) : -1;   // the "heard" pulse (website chime-ring)
  const elapsed = 4 + Math.floor(t / 1000);

  const pIn = sp(t, T.ANSWER, KIT.messageIn.spring);
  const ansA = at(t, T.ANSWER, KIT.messageIn.fadeMs);
  const st = stack(pIn, scrollAt(t));
  const hl = at(t, T.HL, 700, EASE.inOut);

  // hover on [1], the popover opens from it, lifts, settles and closes (C1's popover; no Open press: it would leave the call)
  const hot = at(t, T.HOVER, 150) * (1 - at(t, T.CLOSE, 200, EASE.std));
  const popOpen = at(t, T.POP, KIT.menu.openMs, EASE.out);
  const popA = popOpen * (1 - at(t, T.CLOSE + 60, KIT.menu.closeMs + 90, EASE.std));
  const up = sp(t, T.LIFT, KIT.lift.up);
  const down = sp(t, T.CLOSE, KIT.lift.settle);
  const lift = up * (1 - down);
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs) * (1 - at(t, T.CLOSE, 200, EASE.std));
  const bg = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs) * (1 - at(t, T.CLOSE, 300, EASE.std));
  const rx = KIT.lift.tiltRest * lift + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up)) * (1 - down);
  const originX = g.marker.x - g.pop.x;

  // cursor: in from the lower right to [1]; rests while the source is open; fades as it closes
  const cur = cursorAt(t, { x: g.marker.x + 120, y: g.marker.y + 86 }, [
    { at: T.CUR_GO, dur: 650, to: { x: g.marker.x + 1, y: g.marker.y + 2 } },
  ]);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.CLOSE, 200, EASE.std));

  const fs = (k: string) => defocus(soft(t, k), cam.z);
  const local = (b: Box) => ({ left: b.x - CALL.x, top: b.y - CALL.y, width: b.w, height: b.h });
  const faceKey = Math.round(Math.min(t, FACE_UNTIL * 1000));

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <div className="st-abs" style={{
            width: stage.uw, height: stage.uh,
            filter: bg > 0.001 ? `blur(${(KIT.lift.bgBlurPx * bg) / cam.z}px)` : undefined,
            transform: bg > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * bg})` : undefined,
            transformOrigin: `${g.popC.x}px ${g.popC.y}px`,
          }}>
            <div className="mt-shadow" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }} />
            <div className="mt-call" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }}>
              <div className="mt-bar" style={{ height: CALL.bar, ...fs("bar") }}>
                <span className="mt-dot" />
                <strong>Pricing weekly</strong>
                <span className="mt-time">{String(Math.floor(elapsed / 60) + 6).padStart(2, "0")}:{String(elapsed % 60).padStart(2, "0")}</span>
              </div>

              <Person who="P" box={TILES.P} t={t} style={fs("P")} />
              <Person who="K" box={TILES.K} t={t} style={fs("K")} />
              <Person who="R" box={TILES.R} t={t} micOn talk={rTalk} style={fs("R")} />

              {/* Max's tile: lit orange from "heard" on (sim: heard, thinking, speaking), pulse on the chime, voice glow */}
              <div className="mt-tile" style={{ ...local(TILES.M), overflow: "visible", ...fs("M") }}>
                <div style={{ marginTop: -26 }}>
                  <MaxCharacter key={faceKey} size={MAX_SIZE} onDark interactive={false} reducedMotion={false} listenStyle="ripple"
                    script={{ t: t / 1000, events: FACE, level: faceLevel, until: FACE_UNTIL, preroll: 2 }} />
                </div>
                <Swap t={t} className="mt-state" style={{
                  transform: "translateX(-50%)",
                  background: rgbMix([46, 50, 60], [247, 99, 12], lit), color: rgbMix([233, 234, 238], [20, 22, 27], lit),
                }} items={STATE_WORDS.map((s) => ({ at: s.at, node: s.word }))} />
                <span className="mt-name"><span className="mt-tag">AI</span> Max</span>
                <span className="mt-ring" style={{
                  opacity: lit,
                  boxShadow: `inset 0 0 0 3px var(--orange), 0 0 0 ${4 + 6 * voice}px rgb(247 99 12 / ${0.16 + 0.22 * voice})`,
                }} />
                {ring >= 0 && ring < 1 && (
                  <span className="mt-ring" style={{
                    inset: -4, borderRadius: 16, border: "3px solid var(--orange)",
                    opacity: 0.9 * (1 - ring), transform: `scale(${mix(0.96, 1.08, ring)})`,
                  }} />
                )}
              </div>

              {/* the meeting chat */}
              <div className="mt-chat" style={local({ x: CHAT.x, y: CHAT.y, w: CHAT.w, h: CHAT.h })}>
                <div className="mt-chat-head" style={fs("chat")}>Chat <span>Files</span></div>
                <div className="mt-list" style={{ top: CHAT.head, height: LIST.h }}>
                  <div className="mt-msg" style={{ top: 0, width: CARD_W, transform: `translateY(${st.hi}px)`, ...fs("hi") }}>
                    <From time="14:00" />
                    <ListeningCard t={t} hl={hl} />
                  </div>
                  {t >= T.ANSWER && (
                    <div className="mt-msg" style={{
                      top: 0, width: CARD_W, transformOrigin: "0 100%", ...fs("ans"), opacity: ansA * Number(fs("ans")?.opacity ?? 1),
                      transform: `translateY(${st.ans + KIT.messageIn.dy * (1 - pIn)}px) scale(${mix(KIT.messageIn.scaleFrom, 1, pIn)})`,
                    }}>
                      <From time="14:06" />
                      <AnswerCard hot={hot} />
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-tools" style={{ height: CALL.tools, ...fs("bar") }}>
                <span className="mt-tool"><IconMic /></span>{/* her own view: she is unmuted */}
                <span className="mt-tool"><IconCam /></span>
                <span className="mt-tool"><IconShare /></span>
                <span className="mt-tool on"><IconChat /></span>
                <span className="mt-tool leave"><IconPhone /></span>
              </div>
            </div>
            <Logo x={14} y={23} track="meetings" />
          </div>

          {/* the source: opens from [1], lifts (the call blurs and dims behind it), settles and closes */}
          {bg > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * bg }} />}
          {popA > 0 && (
            <div className="st-abs" style={{
              left: g.pop.x, top: g.pop.y, width: POP_W, height: g.pop.h, zIndex: 5,
              transformOrigin: `${POP_W / 2}px ${g.pop.h / 2}px`,
              transform: `translate(${g.liftDx * lift}px, ${g.liftDy * lift}px) scale(${mix(1, g.liftS, lift)})`,
            }}>
              <div style={{
                position: "absolute", inset: 0, opacity: popA,
                transformOrigin: `${originX}px ${g.pop.h + 8}px`,
                transform: `perspective(${KIT.lift.perspective}px) rotateX(${rx}deg) scale(${mix(KIT.menu.scaleFrom, 1, popOpen)})`,
              }}>
                <div className="st-lift-shadow" style={{ opacity: shadowA }} />
                <SourcePopover t={t} src={SOURCE} />
              </div>
            </div>
          )}
          <Cursor p={cur} t={t} opacity={curA} />
        </Camera>
      </div>

      <Subtitles t={t} subs={SUBS} stage={stage} />
      <Captions t={t} cues={CUES} stage={stage} />
      <VoiceNote stage={stage} text="Computer-generated voices" />
      <EndCard t={t} start={T.END} track="meetings" line="Ask out loud. Get it in writing." say={{ at: T.END + KIT.endCard.sayMs, file: SAY_END }} />

      {/* layout probe: the chat messages in their final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: CARD_W }}>
        <div ref={m.mark("hi")} style={{ width: CARD_W }}><ListeningCard t={0} /></div>
        <div ref={m.mark("ans")} style={{ width: CARD_W }}><AnswerCard /></div>
        <div style={{ width: CARD_W }}><From time="14:06" /><AnswerCard citeRef={m.mark("cite")} /></div>
        <div ref={m.mark("pop")} style={{ width: POP_W }}><SourcePopover t={0} src={SOURCE} style={{ position: "relative" }} /></div>
      </div>
    </>
  );
}

export const M1: ClipDef = {
  id: "M1",
  title: "“Max, when do the new prices start?”",
  track: "meetings",
  formats: ["16x9"],
  duration: DURATION,
  audio: AUDIO_CUES,
  beats: [
    { at: 0, name: "Rachitaa asks (her voice)" },
    { at: T.CHIME, name: "Chime: Max heard" },
    { at: T.CAM_MAX, name: "Camera: Max" },
    { at: T.ONE, name: "“One moment.”" },
    { at: T.CAM_DUO, name: "Camera: Max and the chat" },
    { at: T.ANSWER, name: "Full answer in the chat" },
    { at: T.SAY, name: "Max answers out loud" },
    { at: T.CAM_POP, name: "Camera: the answer" },
    { at: T.POP, name: "Source opens from [1]" },
    { at: T.CLOSE, name: "Source closes" },
    { at: T.CAM_CARD, name: "Camera: chat" },
    { at: T.SCROLL, name: "Chat scrolls to the 👋 card" },
    { at: T.NOTICE, name: "Narration: everyone sees" },
    { at: T.HL, name: "Narration + highlight: never the audio" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1200, 3000, 4500, 6200, 8200, 11800, 13500, 17000, 20500, 23000, 25000],
  poster: 12000,
  Scene: M1Scene,
};
