// B1 · Meet Max · library (page intro) · brand, outside the 7 tracks (scripts v4, 10-video-scripts.md § B1).
// Goal: Max is a friendly AI teammate in Teams (not a person), and his face shows what he's doing.
// Cast: Max only. His face is the studio copy of the real character (maxchar.tsx, unchanged: Karthi, 10 Dec 2026).
//
// Truth (12-truth-sheet §4 row B1 "Moods real"; 3.7; teams_sim CallScreen.tsx): in a call Max's tile shows
// listening / heard / thinking / speaking; paused = his face asleep and nothing is heard. (On Resume the call tile wakes
// him with a stretch and a yawn; B1 does not show the resume: tenth review, a silent open mouth reads as talking.) The label under the tile uses the call tile's words
// (Listening · Thinking · Speaking · Paused, CallScreen.tsx:545 and M1's tile label). No other product text is shown.
//
// Look: the whole clip is the brand moment. Max's own orange ground (site token --orange), Max in his white tile (the
// end card's icon, drawn big). The tile never leaves: at the end it glides and shrinks into the end card's lock-up
// (st-end-* classes, the same type and order as studio/endcard.tsx: "Max", "Your AI teammate in Teams", the line, the
// call to action), so there is one continuous Max and no second pop-in. The end card part is silent.
// Track: ClipDef.track must be a TrackId; B1 sits outside the tracks, so it uses "meetings" (the same orange, ink text)
// as a placeholder only. The clip draws its own ground (B1.css) and does not use the track for anything else.
//
// Changes from the script, with reasons:
// - Caption 3 is "Pause him, and he hears nothing." (not "…and he naps when you pause him."): plain words (viewer
//   review 16: no slang) and the real point of pausing (truth 3.7: nothing is heard until Resume).
// - A label under the tile names each mood (Listening, Thinking, Speaking, Paused): with sound off, a face alone
//   does not say "listening". The words are the call tile's own.
// - 14.15 s, not 11 s: the caption hold rule (1 s + characters / 15) needs about 3.1-3.3 s per caption, each mood is
//   held about 1.5 s so it can be read (tenth review: listening and thinking flashed by), the asleep face needs about 1 s,
//   and the end lock-up holds KIT.endCard.holdMs like every clip.
// - He stays asleep until the tile has glided into the end lock-up, and wakes there, small, with the closed-mouth
//   "wake" (eyes pop, a little shake). The resume's stretch has a wide yawn, which with no sound reads as silent talking
//   under a "Listening" label (tenth review, must fix); caption 3 and the label leave while he still sleeps.
//
// Voice-over (tools/make_voice.py, B1.audio.json; Max, first person, af_heart at NARRATION_SPEED; research 19). His mouth
// moves only while his voice plays (faceLevel: mouthOf(levelAt(...)), as in M1), and only in his speaking face:
//   T.SAY1 "Hi, I'm Max, an AI teammate in Teams."   (while he waves, speaking face; caption 1)
//   T.SAY2 "My face shows what I'm doing."           (said over the moods it names: Listening starts with the line, so
//                                                    it is a voice-over on a listening face, mouth closed; caption 2
//                                                    holds over Listening and Thinking; tenth review)
//   T.SPEAK "Pause me, and I hear nothing."          (the Speaking beat, mouth from the audio; then he is paused and
//                                                    falls asleep, silent: a paused Max says nothing, truth 3.7; caption 3)
// Captions are the short form ("Max" / "he" for "I"). The end card is silent.
//
// Beats (ms): 0 the tile rises in · 150 Max pops in and waves (maxchar "hello") · 400 line 1 + caption 1 (he speaks) ·
// 3650 line 2 + caption 2, listening, the label comes in · 3900 slow push in (2.4 s spring) · 4900 heard (perk, a white
// ring leaves the tile) · 5250 thinking · 6750 speaking: line 3 + caption 3 · 8550 paused: falls asleep (eyes closed
// ≈ 10.55) · 11200 caption 3 and the label leave · 11550 the tile glides into the end lock-up, the words rise in
// (silent) · 12150 he wakes there (closed mouth) · 14150 end.
import { useMemo } from "react";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { CTA, WHAT } from "../studio/endcard";
import { FORMATS, TRACKS, type FormatId } from "../studio/frame";
import { EASE, KIT, at, mix, sp, type Spring } from "../studio/kit";
import { MaxCharacter, type MaxScript } from "../studio/maxchar";
import { useMeasure } from "../studio/measure";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, levelAt, mouthOf, speechOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./B1.audio.json";
import "./B1.css";

// ---------------------------------------------------------------- timeline (ms)
// Speech in the files (make_voice.py B1): hi 80-2840 · face 60-1570 · pause 30-1600 ms.
const T = {
  TILE: 0,            // the white tile rises in
  HELLO: 150,         // Max pops in and waves (maxchar "hello", 1.6 s)
  SAY1: 400,          // line 1 + caption 1 (speech to ≈ 3240; caption hold 3.25 s); he speaks while he waves
  SAY2: 3650,         // line 2 + caption 2 (speech ≈ 3710-5220; caption 3.1 s, over Listening and Thinking)
  LISTEN: 3650,       // listening starts with line 2 (someone talks: his outline ripples); the label comes in
  PUSH: 3900,         // a slow push in (camera still for every caption change: it starts after caption 2, ends before 3)
  HEARD: 4900,        // heard his name: perk + a white ring leaves the tile (listening ≈ 1.6 s in all)
  THINK: 5250,        // thinking (1.5 s)
  SPEAK: 6750,        // speaking: line 3 + caption 3 (speech ≈ 6780-8350), his mouth from the audio
  PAUSE: 8550,        // paused: falls asleep (lids, droop, one jolt, eyes closed ≈ +2.0 s, z's ≈ +1.9 s); silent
  CAP3_OUT: 11200,    // caption 3 leaves while he still sleeps (4.45 s on screen)
  PILL_OUT: 11200,    // the label leaves before the tile moves
  END: 11550,         // the tile glides into the end lock-up; the words rise in (silent end card)
  WAKE: 12150,        // he wakes in the lock-up, small: sleepy -> idle plays maxchar's closed-mouth "wake"
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- voice-over (B1.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "hi", at: T.SAY1 },      // "Hi, I'm Max, an AI teammate in Teams."
  { id: "face", at: T.SAY2 },    // "My face shows what I'm doing."
  { id: "pause", at: T.SPEAK },  // "Pause me, and I hear nothing."
];

const CUES: Cue[] = [
  { text: "Meet Max, an AI teammate in Teams.", from: T.SAY1, to: T.SAY2 },
  { text: "His face shows what he’s doing.", from: T.SAY2, to: T.SPEAK },
  { text: "Pause him, and he hears nothing.", from: T.SPEAK, to: T.CAP3_OUT },
];
const LINE = "Watch what he can do.";

// ---------------------------------------------------------------- Max's face (seconds; maxchar script)
const FACE: MaxScript["events"] = [
  { at: 0, state: "idle" },
  { at: T.HELLO / 1000, move: "hello" },
  { at: T.SAY1 / 1000, state: "speaking" },    // line 1: he says it himself (mouth from the audio)
  { at: T.LISTEN / 1000, state: "listening" },
  { at: T.HEARD / 1000, move: "perk" },
  { at: T.THINK / 1000, state: "thinking" },
  { at: T.SPEAK / 1000, state: "speaking" },   // line 3
  { at: T.PAUSE / 1000, state: "sleepy" },
  { at: T.WAKE / 1000, state: "idle" },          // sleepy -> idle: the closed-mouth "wake" (no stretch, no yawn)
];
// the lines said on his speaking face (his mouth follows them); they must lie inside those beats (checked once, at load).
// Line 2 ("face") is a voice-over on his listening face: no mouth.
const SPOKEN = LINES.filter((l) => l.id !== "face").map((l) => ({ l, ...speechOf(V, l) }));
for (const { l, from, to } of SPOKEN) {
  const inState = l.id === "pause" ? from >= T.SPEAK && to <= T.PAUSE - 150 : from >= T.SAY1 && to <= T.LISTEN - 150;
  if (!inState) console.error(`B1: line "${l.id}" (${from}-${to} ms) runs outside its speaking beat`);
}
/** His voice level for the face (pure in t). While he speaks: his mouth from the real audio (mouthOf, as in M1), 0
 *  between words, never undefined (undefined would switch on the built-in talk rhythm, a mouth with no sound). While
 *  he listens, before he hears his name: someone else's speech-like level, so his outline ripples gently. */
function faceLevel(s: number): number {
  const ms = s * 1000;
  if (ms >= T.LISTEN && ms <= T.HEARD + 150) {
    const syl = Math.pow(Math.max(0, Math.sin(2 * Math.PI * 4.1 * s)), 0.7);
    const phrase = 0.55 + 0.45 * Math.sin(2 * Math.PI * 0.9 * s + 1.3);
    return 0.34 * syl * phrase;
  }
  for (const { l } of SPOKEN) {
    const lv = levelAt(ms, l.at, V[l.id]);
    if (lv > 0) return mouthOf(lv);
  }
  return 0;
}

// ---------------------------------------------------------------- the tile (stage units; the tile box is 100 × 100)
const HOME = { x: 480, y: 214 };   // tile centre while big (the label and the caption sit below it)
const BIG = 2.9;                    // 290 units: the end card's 100-unit icon, drawn big
const PUSH = 1.07;                  // the slow push in
const IN_S: Spring = { vd: 0.6, bounce: 0 };
const PUSH_S: Spring = { vd: 2.4, bounce: 0 };
const MORPH_S: Spring = { vd: 0.8, bounce: 0 };
/** The end lock-up's words come in after the tile has mostly arrived (the end card's own gaps, shifted by this). */
const LOCK_LEAD = 200;

interface Place { x: number; y: number; s: number }
function tileAt(t: number, slot: { x: number; y: number }): Place {
  const pin = sp(t, T.TILE, IN_S);
  let s = BIG * mix(0.9, 1, pin) * mix(1, PUSH, sp(t, T.PUSH, PUSH_S));
  let x = HOME.x, y = HOME.y + 14 * (1 - pin);
  const m = sp(t, T.END, MORPH_S);
  if (m > 0) {
    s = Math.exp(mix(Math.log(s), 0, m));   // scale in log space: an even shrink
    x = mix(x, slot.x, m);
    y = mix(y, slot.y, m);
  }
  return { x, y, s };
}

/** The end card's icon shadow, with its blur kept from growing with the tile (Chrome clips a big scaled blur to a
 *  visible rectangle): local sizes shrink by 1/s, so on screen it is the end card's shadow, a little deeper while big. */
function tileShadow(s: number): string {
  const k = 1 / s, d = Math.sqrt(s);
  return `0 ${18 * k * d}px ${36 * k * d}px ${-18 * k * d}px rgb(0 0 0 / ${0.5 / Math.sqrt(d)}), 0 ${2 * k}px ${6 * k}px ${-2 * k}px rgb(0 0 0 / 0.2)`;
}

/** The label's words (the call tile's own), each with its dot: orange while he works, grey while paused. */
const WORDS: { at: number; word: string; dot: string }[] = [
  { at: T.LISTEN, word: "Listening", dot: "var(--orange)" },
  { at: T.THINK, word: "Thinking", dot: "var(--orange)" },
  { at: T.SPEAK, word: "Speaking", dot: "var(--orange)" },
  { at: T.PAUSE, word: "Paused", dot: "#9a9ea8" },
];

function StateLabel({ t, x, y }: { t: number; x: number; y: number }) {
  if (t < T.LISTEN) return null;
  const pin = at(t, T.LISTEN, 320, EASE.out), pout = at(t, T.PILL_OUT, 240, EASE.std);
  const o = Math.min(pin, 1 - pout);
  if (o <= 0) return null;
  return (
    <div className="b1-state" style={{ opacity: o, transform: `translate(${x}px, ${y + 8 * (1 - pin) - 4 * pout}px)` }}>
      {WORDS.map((w, i) => {
        if (i > 0 && t < w.at) return null;
        const next = WORDS[i + 1];
        // a short swap: the old word rises out, the new one rises in just after (never two words on top of each other)
        const win = i === 0 ? 1 : at(t, w.at + 70, 220, EASE.out);
        const wout = next ? at(t, next.at, 140, EASE.std) : 0;
        const wo = Math.min(win, 1 - wout);
        if (wo <= 0) return null;
        return (
          <span key={i} style={{ opacity: wo, transform: `translateY(${7 * (1 - win) - 7 * wout}px)` }}>
            <i className="b1-dot" style={{ background: w.dot }} />{w.word}
          </span>
        );
      })}
    </div>
  );
}

// ---------------------------------------------------------------- scene
function B1Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();
  const sb = m.get("slot", { x: 355, y: 131, w: 100, h: 100 });
  const slot = useMemo(() => ({ x: sb.x + sb.w / 2, y: sb.y + sb.h / 2 }), [sb.x, sb.y, sb.w, sb.h]);

  // motion blur only while the tile glides: how far its corners move in one 1/60 s frame (units)
  setMotion((tt) => {
    const a = tileAt(tt, slot), b = tileAt(tt + 1000 / 60, slot);
    let d = 0;
    for (const [cx, cy] of [[-50, -50], [50, -50], [-50, 50], [50, 50]]) {
      d = Math.max(d, Math.hypot(b.x + cx * b.s - (a.x + cx * a.s), b.y + cy * b.s - (a.y + cy * a.s)));
    }
    return d;
  });

  const p = tileAt(t, slot);
  const tileA = at(t, T.TILE, 260, EASE.out);
  const ring = at(t, T.HEARD, 750, EASE.out);
  const on = TRACKS.meetings.on, ground = TRACKS.meetings.bg;

  // the end lock-up (same order and gaps as studio/endcard.tsx, after the tile has mostly landed)
  const E = T.END + LOCK_LEAD, e = KIT.endCard;
  const s2 = sp(t, E + 200, { vd: 0.55, bounce: 0 });
  const sw = sp(t, E + e.whatMs, { vd: 0.6, bounce: 0 });
  const s3 = sp(t, E + e.lineMs, { vd: 0.6, bounce: 0 });
  const s4 = sp(t, E + e.ctaMs, { vd: 0.6, bounce: 0 });
  const o2 = at(t, E + 200, 300), ow = at(t, E + e.whatMs, 320), o3 = at(t, E + e.lineMs, 320), o4 = at(t, E + e.ctaMs, 320);

  return (
    <>
      <div className="b1-bg" />

      {/* the end lock-up; its empty slot is where the tile lands (measured once, before any frame is taken) */}
      <div ref={m.root} className="st-end">
        <div className="st-end-in" style={{ color: on }}>
          <div className="st-end-lock">
            <span ref={m.mark("slot")} className="b1-slot" />
            <span className="st-end-word" style={{ opacity: o2, transform: `translateY(${14 * (1 - s2)}px)` }}>Max</span>
          </div>
          <p className="st-end-what" style={{ opacity: ow * 0.82, transform: `translateY(${10 * (1 - sw)}px)` }}>{WHAT}</p>
          <p className="st-end-line" style={{ opacity: o3, transform: `translateY(${12 * (1 - s3)}px)` }}>{LINE}</p>
          <p className="st-end-cta" style={{ opacity: o4, transform: `translateY(${10 * (1 - s4)}px)`, background: on, color: ground }}>{CTA}</p>
        </div>
      </div>

      {/* Max in his white tile: the same element from the first frame to the last */}
      <div className="b1-tile" style={{ opacity: tileA, transform: `translate(${p.x - 50}px, ${p.y - 50}px) scale(${p.s})` }}>
        {t >= T.HEARD && ring < 1 && (
          <span className="b1-ring" style={{ opacity: 0.9 * (1 - ring), transform: `scale(${mix(1, 1.08, ring)})` }} />
        )}
        <div className="b1-tile-face" style={{ boxShadow: tileShadow(p.s) }}>
          <span style={{ display: "grid", opacity: t >= T.HELLO ? 1 : 0 }}>
            <MaxCharacter key={Math.round(t)} size={84} interactive={false} reducedMotion={false} listenStyle="ripple"
              script={{ t: t / 1000, events: FACE, level: faceLevel, until: DURATION / 1000, preroll: 1 }} />
          </span>
        </div>
      </div>

      <StateLabel t={t} x={p.x} y={p.y + 50 * p.s + 16} />
      <Captions t={t} cues={CUES} stage={stage} />
      <VoiceNote stage={stage} />
    </>
  );
}

export const B1: ClipDef = {
  id: "B1",
  title: "Meet Max",
  // B1 is outside the 7 tracks; "meetings" is only a placeholder TrackId (same orange, ink text). The clip draws its
  // own ground (B1.css).
  track: "meetings",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "The tile rises in" },
    { at: T.HELLO, name: "Max pops in and waves" },
    { at: T.SAY1, name: "Line 1: Hi, I'm Max" },
    { at: T.SAY2, name: "Line 2 over Listening (label in)" },
    { at: T.PUSH, name: "Slow push in" },
    { at: T.HEARD, name: "Heard his name" },
    { at: T.THINK, name: "Thinking" },
    { at: T.SPEAK, name: "Speaking: line 3" },
    { at: T.PAUSE, name: "Paused: falls asleep" },
    { at: T.END, name: "Glides into the end lock-up (silent)" },
    { at: T.WAKE, name: "Wakes in the lock-up (closed mouth)" },
  ],
  sheet: [200, 700, 1300, 2600, 4200, 5000, 6000, 7400, 9300, 10800, 12000, 13500],
  poster: 1300,
  Scene: B1Scene,
};
