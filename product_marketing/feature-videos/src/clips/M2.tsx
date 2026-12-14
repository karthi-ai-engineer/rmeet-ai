// M2 · Start talking, he goes quiet · library · in the meeting (scripts v4, 10-video-scripts.md; viewer review 16).
// Max is answering out loud in a Teams call; Rachitaa starts talking; Max stops mid-word and goes back to listening.
// His full answer was already posted in the meeting chat, so nothing is lost.
//
// Truth (12-truth-sheet 3.3, 3.6, §4 row M2), checked in the code (read only; Steps 12b + 13a, finished work):
// - max/calls/service.py _lane: while Max speaks, a person whose NEW voice (counted from when he started) reaches
//   [calls] barge_in_ms = 300 ms (limits.toml:196) makes him stop: _barge() sends "clear" (the call drops the rest of
//   his voice at once, teams_sim CallScreen "clear": his voice stops now, his mouth closes) and face "listening"
//   (no move: no "oops"). So he stops about 0.3 s after she starts, mid-word. Nothing is said, posted or shown about
//   it (the stop is silent); he does NOT resume the line. The simulator's developer panel "· stopped, someone spoke"
//   is not product UI: not drawn.
// - _answer: the full answer goes to the meeting chat FIRST (truth 3.3), then the spoken line. So while he is cut off,
//   the whole answer is already in the chat ("🎤 Prince asked in the call: “…”", M1's card; AI words, expected).
// - His tile: lit orange only for heard / thinking / speaking; "listening" = unlit, ripple following the voices.
//
// Changes from the script, with reasons:
// - 13.1 s, not 8 s: one more beat after the stop, "The full answer stays in the chat." (true, truth 3.3), so the
//   viewer's next question ("is his answer lost?") is answered; the captions get their reading holds (hold rule).
// - The camera does not push in on Rachitaa's tile: Max and his LISTENING badge stay whole in shot while the caption
//   is about him (viewer review 16). The opening shot already shows both tiles big (the whole call, z 1.06).
// - Caption "Start talking, and Max goes quiet." only (no "Max never talks over you.": he does talk for the first
//   ~0.3 s of hers, so "never" would claim a speed he doesn't have; and two captions in 3 s is one too many).
// - Prince asked the question (the chat card says so); Rachitaa interrupts with a remark to the room, not a question
//   for Max ("Sorry, quick one. Northwind asked me the same thing this morning."), so nobody expects him to answer it.
// - Subtitles are live (each word as it is said) for this clip only, so the cut is SEEN: "Max: From Wednesday the 6th
//   of Jan—" stops with a dash while her line runs below it (sound-off viewers).
//
// Sound (M2.audio.json, tools/make_voice.py; research 19 §8: the voices in the call are the sound, no narration over
// the call):
//   from T.M_AT  Max (af_heart, speed 1.0), file "answer": "From Wednesday the 6th of January, all desktop models go up
//                five percent." CUT OFF: make_voice.py renders the whole line, keeps its first CUT["M2"]["answer"] ms
//                (1400, inside "Jan…") with a 15 ms fade, and writes that as the file. The JSON carries "cut.at", and
//                T.CUT = T.M_AT + cut.at: the sound, his mouth, his badge and the subtitle's dash share that one number.
//   from T.R_AT  Rachitaa (bf_emma, speed 1.0, -2 dB as M1's question), file "interrupt": "Sorry, quick one. Northwind
//                asked me the same thing this morning." T.R_AT is placed so her VOICE (the file's first sentence start)
//                begins BARGE_MS + 40 ms before T.CUT (the barge-in rule).
//   from T.NARR  Max narrating (af_heart, NARRATION_SPEED, NARRATED_LINES), file "kept": "My full answer stays in the
//                chat." (caption 2 is its short form; "full answer" lands on the highlight sweep)
//   End card silent. No chime (nobody says "Max" in this clip).
// Max's words in the answer file (onsets, ms from the file start), read from its level envelope (no word timings from
// Kokoro): From 90 · Wednesday 290 · the 690 · 6th 760 · of 1070 · Jan 1190 (dʒ, then æ 1260-1440). Rachitaa's words:
// spread over each of her two sentences by syllables (spread()).
//
// Beats (ms): 0 the call, Max speaking (lit, SPEAKING) · 60 his voice + live subtitle · 1080 Rachitaa's file (voice at
// 1120: her ring, mic bars, her subtitle under his) · 1460 Max stops mid-word: "Jan—", mouth shut, LISTENING, tile
// unlit · 2410 his line leaves, hers moves up · 2790 caption "Start talking, and Max goes quiet." · ~4600 her line ends ·
// 6250 camera to Max and the chat (settles ≈ 7000) · 7650 highlight on the answer's first sentence · 7700 caption +
// narration "…full answer stays in the chat." (to ~9560; a beat on the close-up first, so it reads as the narrator,
// not Max talking in the call again: tenth review) · 11200 end card (silent) · 13800 clip end.
import { useMemo } from "react";
import { Camera, camAt, camSpeed, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, type FormatId } from "../studio/frame";
import { EASE, KIT, at, mix, sp } from "../studio/kit";
import { MaxCharacter, type MaxScript } from "../studio/maxchar";
import { useMeasure } from "../studio/measure";
import { VoiceNote } from "../studio/subtitle";
import { defocus } from "../studio/ui";
import {
  M2Answer, M2From, M2IconCam, M2IconChat, M2IconMic, M2IconPhone, M2IconShare, M2Listening, M2LiveSub, M2Person,
  M2SubProbe, M2Swap, liveMeasure, spread, type LiveLine,
} from "../studio/ui/m2-barge";
import { cuesOf, levelAt, mouthOf, speechOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./M2.audio.json";

// ---------------------------------------------------------------- timeline (ms)
const V = VOICE as VoiceSet;
const BARGE_MS = 300;                      // [calls] barge_in_ms: her new voice needed before Max stops
const M_AT = 60;
const CUT = M_AT + VOICE.answer.cut.at;    // where make_voice.py cut his file (the call drops the rest at once)
const R_AT = CUT - BARGE_MS - 40 - V.interrupt.sentences[0].from;   // her voice starts 300 ms (+ one detector step) before
const T = {
  M_AT,                                    // Max's line starts (the tile is lit, SPEAKING, from frame 0)
  R_AT,                                    // Rachitaa's file starts (her voice a few ms later)
  CUT,                                     // Max stops mid-word
  SWAP: CUT + 950,                         // his cut line leaves; hers moves up into the subtitle place
  CAP1: CUT + 950 + 380,                   // caption 1 (camera still)
  CAP1_TO: 6100,                           // caption 1 leaves before the camera moves
  CAM_DUO: 6250,                           // Max and the chat (settles ≈ 7000)
  HL: 7650,                                // highlight over the answer's first sentence ("full answer" ≈ +250 ms)
  NARR: 7700, CAP2: 7700,                  // "My full answer stays in the chat." + caption 2, ~0.7 s after the camera settles
  END: 11200,                              // caption 2's hold (37 chars: 3.5 s) is over
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- the voices (M2.audio.json, tools/make_voice.py)
const LINES: Line[] = [
  { id: "answer", at: T.M_AT },                // Max: "From Wednesday the 6th of Jan…" (the file ends at the cut)
  { id: "interrupt", at: T.R_AT, gainDb: -2 }, // Rachitaa: "Sorry, quick one. Northwind asked me the same thing this morning."
  { id: "kept", at: T.NARR },                  // narration: "My full answer stays in the chat."
];
const R_SPEECH = speechOf(V, LINES[1]);
const R_END = R_SPEECH.to;
/** Max's loudness (mouth 0..1): the file itself stops at the cut. */
const mLevel = (t: number) => mouthOf(levelAt(t, T.M_AT, V.answer));
/** Rachitaa's loudness (0..1): her mic bars and Max's listening ripple. */
const rLevel = (t: number) => mouthOf(levelAt(t, T.R_AT, V.interrupt));

// ---------------------------------------------------------------- words (truth sheet + script)
const QUESTION = "Max, when do the new prices start?";
const MAX_LINE: LiveLine = {
  who: "Max", words: ["From", "Wednesday", "the", "6th", "of", "Jan"],
  onsets: [90, 290, 690, 760, 1070, 1190].map((ms) => T.M_AT + ms), cutAt: T.CUT,   // read from the file (header)
};
const [RS1, RS2] = V.interrupt.sentences;
const R_LINE: LiveLine = {
  who: "Rachitaa", words: ["Sorry,", "quick", "one.", "Northwind", "asked", "me", "the", "same", "thing", "this", "morning."],
  onsets: [
    ...spread(T.R_AT + RS1.from, T.R_AT + RS1.to, [2, 1, 1]),
    ...spread(T.R_AT + RS2.from, T.R_AT + RS2.to, [2, 1, 1, 1, 1, 1, 1, 2]),
  ],
};
const CUES: Cue[] = [
  { text: "Start talking, and Max goes quiet.", from: T.CAP1, to: T.CAP1_TO },
  { text: "The full answer stays in the chat.", from: T.CAP2, to: T.END },
];
const HL_COLOR = "rgb(247 99 12 / 0.24)";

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
const FROM_H = 22;                 // "Max · 14:06" line (18) + card margin (4)
const MSG_GAP = 12;
const MAX_SIZE = 150;
// subtitle places (stage units): the usual one (M1), and one lower, in the caption's place, for the second speaker
// while both lines show (no caption then)
const SUB_HI = 540 - 86 - 40;
const SUB_LO = 540 - 26 - 46 + 3;

/** Focus (phone-first rule: the rest softly blurred). Sharp BEFORE the camera moves to a part, soft only AFTER it
 *  has arrived (M1's rule). */
const FOCUS: { at: number; to: 0 | 1; keys: string[]; ms?: number }[] = [
  { at: 0, to: 1, keys: ["P", "K", "chat"], ms: 0 },
  { at: T.CAM_DUO - 350, to: 0, keys: ["chat"], ms: 350 },
  { at: T.CAM_DUO + 800, to: 1, keys: ["R", "hi", "tools"] },
];
function soft(t: number, k: string): number {
  let f = 0;
  for (const e of FOCUS) if (e.keys.includes(k)) f = e.ms === 0 ? e.to : mix(f, e.to, at(t, e.at, e.ms ?? KIT.focus.ms, EASE.std));
  return f;
}

// ---------------------------------------------------------------- Max at t
/** His face: speaking (mouth with his voice) until the cut, then listening (the ripple follows her voice). */
const FACE: MaxScript["events"] = [
  { at: 0, state: "speaking" },
  { at: T.CUT / 1000, state: "listening" },
];
const FACE_UNTIL = T.END / 1000;
const faceLevel = (s: number) => {
  const t = s * 1000;
  return t < T.CUT ? mLevel(t) : Math.min(1, rLevel(t) * 1.4);
};
const STATE_WORDS = [{ at: -1, word: "Speaking" }, { at: T.CUT, word: "Listening" }];
/** The tile is lit while he speaks; it goes out as he stops. */
const litAt = (t: number) => 1 - at(t, T.CUT, 400, EASE.std);
/** Teams' speaking ring on her tile: on while she talks. */
const rTalk = (t: number) => at(t, R_SPEECH.from - 40, 140, EASE.out) * (1 - at(t, R_END + 60, 220, EASE.std));
const rgbMix = (a: number[], b: number[], k: number) => `rgb(${a.map((v, i) => Math.round(mix(v, b[i], k))).join(" ")})`;

// ---------------------------------------------------------------- the scene
function M2Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();
  const hiH = m.get("hi", { x: 0, y: 0, w: CARD_W, h: 110 }).h;
  const ansH = m.get("ans", { x: 0, y: 0, w: CARD_W, h: 150 }).h;
  const mSub = liveMeasure("ms", MAX_LINE, m.get);
  const rSub = liveMeasure("rs", R_LINE, m.get);

  // the meeting chat (bottom-anchored): the 👋 card, then the answer (posted before he started speaking)
  const ansTop = LIST.h - 12 - (FROM_H + ansH);
  const hiTop = ansTop - MSG_GAP - (FROM_H + hiH);

  const g = useMemo(() => {
    // A: the whole call as big as it goes with its control bar's bottom just above the subtitle (so both subtitles
    // sit on the orange, as in M1) and its top bar just above the frame (the chat head is the first thing seen)
    const edgeA = 404;
    const zA = (edgeA - 0) / (CALL.y + CALL.h - BODY_Y);
    const camA: Cam = { z: zA, cx: CALL.x + CALL.w / 2, cy: CALL.y + CALL.h - (edgeA - stage.uh / 2) / zA };
    // DUO: a push in on Rachitaa, Max and the chat: the frame's left edge in the gap left of her tile (Prince and
    // Karthi out), the call's right edge just inside the frame (no empty orange strip, nothing cut); the tiles' bottom
    // just above the caption (no subtitle in this shot)
    const zB = 1.45, tilesBottomB = 455;
    const camDuo: Cam = { z: zB, cx: TILES.R.x - GAP / 2 + stage.uw / 2 / zB, cy: IN_Y + IN_H - (tilesBottomB - stage.uh / 2) / zB };
    return { camA, camDuo };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots: Shot[] = [{ at: T.CAM_DUO, cam: g.camDuo, s: { vd: 0.8, bounce: 0 } }];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));

  // ------------------------------------------------ the call at t
  const lit = litAt(t);
  const voice = mLevel(t);
  const elapsed = 6 * 60 + 4 + Math.floor(t / 1000);
  const hl = at(t, T.HL, 700, EASE.inOut);
  const fs = (k: string) => defocus(soft(t, k), cam.z);
  const local = (b: Box) => ({ left: b.x - CALL.x, top: b.y - CALL.y, width: b.w, height: b.h });
  const faceKey = Math.round(Math.min(t, FACE_UNTIL * 1000));

  // ------------------------------------------------ subtitles: his line (cut), hers under it, then hers moves up
  const mOp = at(t, T.M_AT - 40, 200, EASE.out) * (1 - at(t, T.SWAP, 220, EASE.std));
  const mDy = -6 * at(t, T.SWAP, 220, EASE.std);
  const rOp = at(t, R_SPEECH.from - 20, 200, EASE.out) * (1 - at(t, R_END + 350, 180, EASE.std));
  const rUp = sp(t, T.SWAP + 60, { vd: 0.45, bounce: 0 });
  const rTop = mix(SUB_LO, SUB_HI, rUp) + 6 * (1 - at(t, R_SPEECH.from - 20, 220, EASE.out));

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <div className="mt-shadow" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }} />
          <div className="mt-call" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }}>
            <div className="mt-bar" style={{ height: CALL.bar }}>
              <span className="mt-dot" />
              <strong>Pricing weekly</strong>
              <span className="mt-time">{String(Math.floor(elapsed / 60)).padStart(2, "0")}:{String(elapsed % 60).padStart(2, "0")}</span>
            </div>

            <M2Person who="P" box={local(TILES.P)} micOn style={fs("P")} />{/* Prince asked: unmuted, quiet now */}
            <M2Person who="K" box={local(TILES.K)} style={fs("K")} />
            <M2Person who="R" box={local(TILES.R)} micOn level={rLevel(t)} talk={rTalk(t)} style={fs("R")} />

            {/* Max's tile: lit orange while he speaks; unlit, listening, from the cut on */}
            <div className="mt-tile" style={{ ...local(TILES.M), overflow: "visible" }}>
              <div style={{ marginTop: -26 }}>
                <MaxCharacter key={faceKey} size={MAX_SIZE} onDark interactive={false} reducedMotion={false} listenStyle="ripple"
                  script={{ t: Math.min(t, FACE_UNTIL * 1000) / 1000, events: FACE, level: faceLevel, until: FACE_UNTIL, preroll: 2 }} />
              </div>
              <M2Swap t={t} className="mt-state" style={{
                transform: "translateX(-50%)",
                background: rgbMix([46, 50, 60], [247, 99, 12], lit), color: rgbMix([233, 234, 238], [20, 22, 27], lit),
              }} items={STATE_WORDS.map((s) => ({ at: s.at, node: s.word }))} />
              <span className="mt-name"><span className="mt-tag">AI</span> Max</span>
              <span className="mt-ring" style={{
                opacity: lit,
                boxShadow: `inset 0 0 0 3px var(--orange), 0 0 0 ${4 + 6 * voice}px rgb(247 99 12 / ${0.16 + 0.22 * voice})`,
              }} />
            </div>

            {/* the meeting chat: the answer is already there (posted before he spoke) */}
            <div className="mt-chat" style={local({ x: CHAT.x, y: CHAT.y, w: CHAT.w, h: CHAT.h })}>
              <div className="mt-chat-head" style={fs("chat")}>Chat <span>Files</span></div>
              <div className="mt-list" style={{ top: CHAT.head, height: LIST.h }}>
                <div className="mt-msg" style={{ top: 0, width: CARD_W, transform: `translateY(${hiTop}px)`, ...defocus(Math.max(soft(t, "chat"), soft(t, "hi")), cam.z) }}>
                  <M2From time="14:00" />
                  <M2Listening t={t} />
                </div>
                <div className="mt-msg" style={{ top: 0, width: CARD_W, transform: `translateY(${ansTop}px)`, ...fs("chat") }}>
                  <M2From time="14:06" />
                  <M2Answer asker="Prince" question={QUESTION} hl={hl} hlColor={HL_COLOR} />
                </div>
              </div>
            </div>

            <div className="mt-tools" style={{ height: CALL.tools, ...fs("tools") }}>
              <span className="mt-tool"><M2IconMic /></span>
              <span className="mt-tool"><M2IconCam /></span>
              <span className="mt-tool"><M2IconShare /></span>
              <span className="mt-tool on"><M2IconChat /></span>
              <span className="mt-tool leave"><M2IconPhone /></span>
            </div>
          </div>
        </Camera>
      </div>

      {/* live subtitles: each centred on its final width, growing to the right as the words are said */}
      <M2LiveSub t={t} line={MAX_LINE} m={mSub} left={(stage.uw - mSub.full) / 2} top={SUB_HI} opacity={mOp} dy={mDy} />
      <M2LiveSub t={t} line={R_LINE} m={rSub} left={(stage.uw - rSub.full) / 2} top={rTop} opacity={rOp} />
      <Captions t={t} cues={CUES} stage={stage} />
      <VoiceNote stage={stage} text="Computer-generated voices" />
      <EndCard t={t} start={T.END} track="meetings" line="He listens first." />

      {/* layout probe: chat messages and subtitle lines in their final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: CARD_W }}>
        <div ref={m.mark("hi")} style={{ width: CARD_W }}><M2Listening t={0} /></div>
        <div ref={m.mark("ans")} style={{ width: CARD_W }}><M2Answer asker="Prince" question={QUESTION} hlColor={HL_COLOR} /></div>
        <div><M2SubProbe id="ms" line={MAX_LINE} mark={m.mark} /></div>
        <div><M2SubProbe id="rs" line={R_LINE} mark={m.mark} /></div>
      </div>
    </>
  );
}

export const M2: ClipDef = {
  id: "M2",
  title: "Start talking, he goes quiet",
  track: "meetings",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Max answering out loud" },
    { at: R_SPEECH.from, name: "Rachitaa starts talking" },
    { at: T.CUT, name: "Max stops mid-word: listening" },
    { at: T.CAP1, name: "“Start talking, and Max goes quiet.”" },
    { at: T.CAM_DUO, name: "Camera: Max and the chat" },
    { at: T.HL, name: "The full answer in the chat" },
    { at: T.END, name: "End card (silent)" },
  ],
  sheet: [0, 900, 1500, 2000, 3000, 4200, 5500, 7300, 8400, 10200, 11700, 13300],
  poster: 2000,
  Scene: M2Scene,
};
