// C14 · No made-up answers · library · Answers with sources (scripts v4, 10-video-scripts.md).
// When nothing Max can read has the answer, he says so instead of guessing.
// Texts: truth sheet 12 (1.1 answer + "Not found" rule; rule 11; §4 row C14), checked against the prompt
// max/agent/prompts/max.md: not-found starts with 🔍, in a 1:1 chat the wording is free ("say you couldn't find it"),
// one line saying what was looked for; no hint that anything else exists. Max's words are the script's
// (expected, AI words). Test fact F113 "Who is Northwind's CEO?" (world/facts.yaml): in no message or file.
// Rachitaa's 1:1 chat with Max (a quick 1:1 answer: typing dots, no Working card, truth rule 2).
//
// Change from the script (viewer review 16: a "not found" must read as correct, not as Max failing): the chat's
// earlier exchange stays on screen above the question: "Who is Northwind's buyer?" → "Northwind's buyer is
// **Hannah** [1]." (F006, Omar's post e403; simple name as in C1). So the viewer sees, in one look, that Max answers
// with a source when one exists, and says so plainly when none does. No extra beat: it is just the chat's history.
//
// Voice-over (research 19): Max narrates, first person (tools/make_voice.py, C14.audio.json):
//   "I don't guess."  (over her question and the typing dots; the rule first, as C2 learned)
//   "If it's not in anything I can read, I tell you so."  (camera settled on the answer; "read" ≈ the marker)
//   "No made-up answers."  (the calm payoff: the slow push on the answer)
//   end: "Max. Your AI teammate in Teams."
// Silence while the viewer reads the question (0.3-2.4 s after line 1) and the answer (6.7-7.3 s, 8.5-9.9 s).
//
// Beats (ms): 0 her question already sent, the whole chat in view · 600 Max's typing dots come in · 2400 the dots
// grow into the answer (message.in) · 2950 camera in on the question and the answer · 4700 marker on "nothing I've read
// names them" · 6600 a slow push in on the answer (the calm payoff) · 9900 end card.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, toWorld, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C14.audio.json";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AnswerContent, AppWindow, Cite, DayLine, Msg, defocus, feedBox } from "../studio/ui";
import { OwnMsg, TypingDots } from "../studio/ui/dm";
import "./C14.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  DOTS: 600,          // Max's typing dots come in (message.in)
  ANS: 2400,          // the dots grow into the answer (her question has had its reading hold: 1 s + 22 chars / 15)
  CAM_B: 2950,        // camera in on the question and the answer (settles ≈ 3750)
  SAY: 3900,          // line 2 / caption 2, 150 ms after the camera has settled
  HL: 4700,           // the marker sweeps over "nothing I've read says who it is"
  PUSH: 6600,         // the slow push in (payoff), once line 2 has ended
  NOMADE: 7600,       // line 3 / caption 3 (~0.7 s after line 2)
  END: 9900,          // the answer has been readable for 7.5 s (hold rule: 1 s + 70 chars / 15 = 5.7 s)
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // narrated-clip length: Max says the end line on the card

// ---------------------------------------------------------------- voice-over (C14.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "open", at: 300 },                    // "I don't guess."  (her question, the typing dots)
  { id: "say", at: T.SAY },                   // "If it's not in anything I can read, I tell you so."  (the answer, marker)
  { id: "nomade", at: T.NOMADE },             // "No made-up answers."  (the slow push)
  { id: "end", at: T.END + KIT.endCard.sayMs },
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (truth sheet + script)
const Q_OLD = "Who is Northwind's buyer?";
const QUESTION = "Who is Northwind's CEO?";
const OLD_ANSWER = <>Northwind's buyer is <b>Hannah</b> <Cite n={1} />.</>;
const ANS_HEAD = "I couldn't find who Northwind's CEO is: ";
const ANS_KEY = "nothing I've read says who it is";   // not "names them" (them = the CEO or Northwind? fourth review)
// captions: the script's, the short form of each line (the voice says "I", the caption says "Max")
const CUES: Cue[] = [
  { text: "Max doesn't guess.", from: 200, to: AT.say },
  { text: "Not in anything he can read? He says so.", from: AT.say, to: AT.nomade },
  { text: "No made-up answers.", from: AT.nomade, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// A 1:1 chat window, narrower than look D's channel window, so the question (right) and Max's answer (left) fill one
// close shot; short enough that the whole window sits above the caption in the opening shot.
const WIN1 = { x: 180, y: 40, w: 600, h: 372, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN1);
const PADX = 22;                 // feed side padding
const COL = FEED.w - PADX * 2;   // content column
const BODY_X = 40;               // Max's message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + bubble margin 4
const ANS_MAX = 291;             // Max's answer bubble, widest: just fits "🔍 I couldn't find who Northwind's CEO is:"
const DOTS = { w: 64, h: 36 };   // the typing bubble
const GAP = 14;
const BOTTOM = FEED.h - 14;

type K = "d0" | "q1" | "a1" | "q2" | "slot";
const ORDER: K[] = ["d0", "q1", "a1", "q2", "slot"];

/** Feed-local tops of every block (bottom-anchored, as a chat sits at its newest message), given the new message's
 *  presence (0..1, it rises in from below) and its box height. */
function stack(h: Record<K, number>, presence: number, boxH: number) {
  const top = {} as Record<K, number>;
  let bottom = BOTTOM;
  for (let i = ORDER.length - 1; i >= 0; i--) {
    const k = ORDER[i];
    const hk = k === "slot" ? NAME_H + boxH : h[k];
    top[k] = bottom - hk + (k === "slot" ? (1 - presence) * (hk + GAP) : 0);
    bottom -= (hk + GAP) * (k === "slot" ? presence : 1);
  }
  return top;
}

/** Focus: the older lines and the window's bars soften once the camera has arrived on the answer (never while it moves). */
const FOCUS: { at: number; to: 0 | 1; keys: string[] }[] = [
  { at: T.CAM_B + 800, to: 1, keys: ["old", "chrome"] },
];
function soft(t: number, k: string): number {
  let f = 0;
  for (const e of FOCUS) if (e.keys.includes(k)) f = mix(f, e.to, at(t, e.at, KIT.focus.ms, EASE.std));
  return f;
}

const Composer = () => <div className="st-compose-box"><span className="st-ph">Type a message</span></div>;

/** Max's message bubble (white) with an answer inside. */
function MaxBubble({ children, style, w, h, innerRef }: {
  children: ReactNode; style?: CSSProperties; w?: number; h?: number; innerRef?: (el: HTMLDivElement | null) => void;
}) {
  return <div ref={innerRef} className="c14-bub" style={{ width: w, height: h, maxWidth: w === undefined ? ANS_MAX : undefined, ...style }}>{children}</div>;
}

/** The not-found answer's words, with the marker (0..1) on the key words. */
function NotFound({ mark = 0 }: { mark?: number }) {
  return (
    <>
      <span className="st-emoji">🔍</span> {ANS_HEAD}
      <span className="c14-mark" style={{ backgroundSize: `${(mark * 100).toFixed(3)}% 100%` }}>{ANS_KEY}</span>.
    </>
  );
}

// ---------------------------------------------------------------- the scene
function C14Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const H: Record<K, number> = {
    d0: 30,
    q1: m.get("q1", { x: 0, y: 0, w: COL, h: 58 }).h,
    a1: m.get("a1", { x: 0, y: 0, w: COL, h: 88 }).h,
    q2: m.get("q2", { x: 0, y: 0, w: COL, h: 58 }).h,
    slot: 0,
  };
  const ans = m.get("ans", { x: 0, y: 0, w: ANS_MAX, h: 92 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const topF = stack(H, 1, ans.h);
    const world = (x: number, y: number) => ({ x: FEED.x + x, y: FEED.y + y });
    // Max's answer, where it ends up
    const ansF: Box = { ...world(PADX + BODY_X, topF.slot + NAME_H), w: ans.w, h: ans.h };

    /** a camera at zoom z, centred on the window, whose frame shows the window's bottom edge at `edge` of the stage
     *  height, so the caption sits on the track colour below the window (look D, as C1) */
    const onEdge = (z: number, edge = 0.852): Cam => ({ z, cx: WIN1.x + WIN1.w / 2, cy: WIN1.y + WIN1.h - (edge * stage.uh - stage.uh / 2) / z });
    // A: the whole 1:1 window; its top right corner stays clear of the "Computer-generated voice" label
    const camA = onEdge(1.14);
    // B: her question and Max's answer, close; the window's full width in frame (no stray edges), the caption still
    // below the window, the question's time line well under the label
    const zB = Math.min(1.5, (stage.uw - 24) / WIN1.w);
    const camB = onEdge(zB, 0.84);   // a little higher than A: the push below keeps a gap above the caption
    // C: the payoff, a slow push in about the answer's foot (the answer stays where the eye already is, and the
    // window's bottom edge barely moves towards the caption)
    const zC = zB * 1.055;
    const ac = { x: ansF.x + ansF.w / 2, y: ansF.y + ansF.h };
    const camC: Cam = { z: zC, cx: ac.x - (ac.x - camB.cx) * zB / zC, cy: ac.y - (ac.y - camB.cy) * zB / zC };
    // the small logo at the frame's top left in the opening shot (corner chips go top left; top right is the label's)
    const logo = toWorld(camA, { x: 24, y: 21 }, stage);
    return { camA, camB, camC, logo };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots: Shot[] = [
    { at: T.CAM_B, cam: g.camB, s: { vd: 0.8, bounce: 0 } },
    { at: T.PUSH, cam: g.camC, s: { vd: 2.6, bounce: 0 } },   // slow: reads as a held shot that breathes in
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));

  // ------------------------------------------------ the chat at time t
  // message.in: the typing bubble rises in (the list shifts up on the same spring); then it grows into the answer
  const pIn = sp(t, T.DOTS, KIT.messageIn.spring);
  const inA = at(t, T.DOTS, KIT.messageIn.fadeMs, EASE.out);
  const pM = sp(t, T.ANS, KIT.messageIn.spring);
  const boxW = mix(DOTS.w, ans.w, pM), boxH = mix(DOTS.h, ans.h, pM);
  const top = stack(H, pIn, boxH);
  const dotsA = 1 - at(t, T.ANS, 120, EASE.std);
  // the words come in once the bubble has mostly grown (as in C2)
  const txtA = at(t, T.ANS + 150, KIT.messageIn.fadeMs, EASE.out);
  const aiA = at(t, T.ANS + 220, KIT.messageIn.fadeMs, EASE.out);
  const mark = at(t, T.HL, 520, EASE.out);

  const old = defocus(soft(t, "old"), cam.z);
  const blk = (k: K, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${top[k]}px)${more ? " " + more : ""}`,
  });

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <AppWindow title="Max" tabs={["Chat", "Files"]} win={WIN1} chrome={soft(t, "chrome")} z={cam.z} composer={<Composer />}>
            <div style={blk("d0", old)}><DayLine>Today</DayLine></div>
            <div style={blk("q1", old)}><OwnMsg time="09:12">{Q_OLD}</OwnMsg></div>
            <div style={blk("a1", old)}>
              <Msg who="M" name="Max · 09:12"><MaxBubble><AnswerContent>{OLD_ANSWER}</AnswerContent></MaxBubble></Msg>
            </div>
            <div style={blk("q2")}><OwnMsg time="10:24">{QUESTION}</OwnMsg></div>
            {t >= T.DOTS && (
              <div style={blk("slot", { opacity: inA, transformOrigin: "0 100%" },
                `translateY(${KIT.messageIn.dy * (1 - pIn)}px) scale(${mix(KIT.messageIn.scaleFrom, 1, pIn)})`)}>
                <Msg who="M" name="Max · 10:24">
                  <MaxBubble w={boxW} h={boxH}>
                    {dotsA > 0 && <TypingDots t={t} style={{ opacity: dotsA }} />}
                    {txtA > 0 && (
                      <div style={{ position: "absolute", left: 0, top: 0, width: ans.w }}>
                        <AnswerContent
                          textStyle={{ opacity: txtA, transform: `translateY(${4 * (1 - txtA)}px)` }}
                          aiStyle={{ opacity: aiA, transform: `translateY(${4 * (1 - aiA)}px)` }}>
                          <NotFound mark={mark} />
                        </AnswerContent>
                      </div>
                    )}
                  </MaxBubble>
                </Msg>
              </div>
            )}
          </AppWindow>
          <Logo x={g.logo.x} y={g.logo.y} track="answers" />
        </Camera>
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="answers" line="Honest when he doesn't know." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the same blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("q1")} style={{ width: COL }}><OwnMsg time="09:12">{Q_OLD}</OwnMsg></div>
        <div ref={m.mark("a1")} style={{ width: COL }}>
          <Msg who="M" name="Max · 09:12"><MaxBubble><AnswerContent>{OLD_ANSWER}</AnswerContent></MaxBubble></Msg>
        </div>
        <div ref={m.mark("q2")} style={{ width: COL }}><OwnMsg time="10:24">{QUESTION}</OwnMsg></div>
        <div ref={m.mark("ans")} style={{ display: "inline-block", maxWidth: ANS_MAX }}>
          <AnswerContent><NotFound /></AnswerContent>
        </div>
      </div>
    </>
  );
}

export const C14: ClipDef = {
  id: "C14",
  title: "No made-up answers",
  track: "answers",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Question already sent" },
    { at: T.DOTS, name: "Max typing" },
    { at: T.ANS, name: "The not-found answer" },
    { at: T.CAM_B, name: "Camera: question + answer" },
    { at: T.HL, name: "Marker: nothing I've read" },
    { at: T.PUSH, name: "Slow push in (payoff)" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1000, 2000, 2700, 3400, 4300, 5300, 6500, 7800, 9400, 10600, 12400],
  poster: 6200,
  Scene: C14Scene,
};
