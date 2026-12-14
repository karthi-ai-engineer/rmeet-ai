// C6 · Keep asking, no @Max needed · library · Answers with sources (scripts v4, 10-video-scripts.md).
// Ask Max once, then keep asking without @Max; when people talk to each other, Max stays out of it.
//
// Truth (12-truth-sheet §4 row C6, checked in max/teams/followups.py and max/app.py): Max reads every message of the
// chats he is in. Without @Max he answers (a) always in his 1:1 chat, (b) a quote-reply to his message, (c) in a
// group chat or channel thread: only the SAME person's next message there, within `follow_up_window_min` = 10 min
// (limits.toml, a setting) after he answered them, and only if one small, cheap AI check says "this is for Max"
// (no or unsure = quiet). Once someone else writes there (or someone else is @mentioned, or "thanks"), the window
// closes and Max waits for @Max again. So the clip shows exactly that: a group chat, Rachitaa asks with @Max (10:02),
// asks on without it a minute later (10:03), Max answers; Prince writes to Praga (10:04), Max stays quiet. A group
// chat shows Max's typing dots (service.py: typing in chats, not in channel threads); a quick answer has no Working
// card (it comes only after 5 s in a chat). Max's answers are AI words, written as expected (answer first, bold key).
//
// World (world/facts.yaml): group chat "New model sync" (Prince, Praga, Rachitaa, Max). Today = Wed 9 Dec. The date
// comes from Praga's post e110 (Fri 4 Dec: "blocked until memory prices settle. New date {date:+2}" = Fri 11 Dec);
// the owner from Prince's post e109 ("owner Praga").
//
// Changes from the script:
// - Max's first answer says "memory prices" (the script said "parts prices"): e110, its source, says memory prices.
// - The follow-up answer is a short sentence, "Praga owns it [1].", not a bare "Praga [1]." (reads as an answer).
// - Prince's line is "Praga, still on track for Friday?" (the script's "can you share the draft today?" clashes with
//   the world: Praga already shared the draft in this chat on Mon 7 Dec, e112). Still a question, to a colleague by
//   name: exactly the kind of message Max must leave alone.
// - Her follow-up is typed in the composer (no @ in sight) and sent (message.out), so the viewer sees it has no @Max.
// - Caption 3 is "Talking to each other? Max stays out of it." (the script's "Max doesn't butt in." is slangy and
//   doesn't say when; the end card keeps the script's line).
// - No "sped up" chip: the typing dots show ~1 s, as in C2 and C14 (motion kit: 0.8-1.5 s on video).
//
// Voice-over (research 19): Max narrates, first person (tools/make_voice.py, C6.audio.json); short forms in CUES:
//   "Ask me once,"  (AT.ask: over her question and his answer, already there)
//   "then just ask your next question. No need to mention me."  (AT.keep; not "keep asking": only her next message)
//   "When you talk to each other, I stay out of it."  ("each other" just after Prince's message to Praga lands)
//   end: "Max. Your AI teammate in Teams."
// Silence while she types (1.9-3.75 s, never talk over typing) and the calm hold on the quiet chat after line 3.
//
// Beats (ms): 0 the chat, question and answer already there (a slow settle in, done by ~1.6 s) · 1900 composer focus ·
// 2350 she types "and who owns it?" · 3750 sent (message.out) · 4200 Max's typing dots · 5250 the dots grow into
// "Praga owns it [1]." · 7500 Prince: "Praga, still on track for Friday?" · nothing from Max · 8500 slow push in
// (the calm payoff) · 11700 end card.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C6.audio.json";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, buttonPress, caretOn, mix, sp, typedCount, typingSchedule } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AnswerContent, AppWindow, Bubble, Caret, Cite, DayLine, Mention, Msg, defocus, feedBox } from "../studio/ui";
import { OwnMsg, TypingDots } from "../studio/ui/dm";
import "./C6.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  FOCUS: 1900,        // the composer takes focus (caret); the opening settle-in has finished (~1.6 s)
  TYPE: 2000,         // typing starts (first key after the 350 ms think pause: 2350); her question has been readable 1.9 s+
  SEND: 3750,         // Enter: message.out (last key ≈ 3.3 s)
  DOTS: 4200,         // Max's typing dots (message.in)
  ANS2: 5250,         // the dots grow into the answer
  BLUR: 7300,         // her composer lets go of focus (a calm last frame, no blinking caret)
  PRINCE: 7500,       // Prince writes to Praga (the answer has been readable ≈ 2.1 s: 1 s + 18 chars / 15)
  PUSH: 8500,         // the slow push in (payoff), Prince's line and the quiet chat
  END: 11700,         // Prince's line readable 4.2 s (hold rule: 1 s + 33 chars / 15 = 3.2 s)
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // narrated-clip length: Max says the end line on the card

// voice line starts (the narration pass sets the real ones from the audio; captions start with them)
// ---------------------------------------------------------------- voice-over (C6.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "ask", at: 300 },                     // "Ask me once,"  (her question and his answer)
  { id: "keep", at: T.SEND + 150 },           // "then just ask your next question. No need to mention me."  (dots + answer)
  { id: "quiet", at: T.PRINCE + 400 },        // "When you talk to each other, I stay out of it."  (Prince to Praga)
  { id: "end", at: T.END + KIT.endCard.sayMs },
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (truth sheet + script)
const Q1 = "when is the price list due now?";
const FOLLOW = "and who owns it?";
const PRINCE = "Praga, still on track for Friday?";
const A1: ReactNode = <><b>Fri 11 Dec</b>. Praga moved it because memory prices haven't settled <Cite n={1} />.</>;
const A2: ReactNode = <><b>Praga</b> owns it <Cite n={1} />.</>;
const TYPED = typingSchedule(FOLLOW, { start: T.TYPE, cps: 16, seed: 11 });

// captions: the short form of each line (the voice says "I", the caption says "Max")
const CUES: Cue[] = [
  { text: "Ask Max once…", from: 200, to: AT.keep },
  // not "keep asking": he answers only her next message (truth); "No @Max needed." comes with "No need to mention me."
  { text: "…then just ask your next question.", from: AT.keep, to: AT.keep + V.keep.sentences[1].from },
  { text: "No @Max needed.", from: AT.keep + V.keep.sentences[1].from, to: AT.quiet },
  { text: "Talking to each other? Max stays out of it.", from: AT.quiet, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// A group chat window, narrower than look D's channel window, so both sides (her messages right, Max and Prince left)
// read in one steady shot; its whole height sits above the caption, its top right corner clear of the voice label.
const WIN6 = { x: 230, y: 40, w: 500, h: 344, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN6);
const PADX = 22;                 // feed side padding
const COL = FEED.w - PADX * 2;   // content column
const NAME_H = 20;               // name line 16 + bubble margin 4
const ANS_MAX = 330;             // Max's answer bubble, widest
const DOTS = { w: 64, h: 36 };   // the typing bubble
const GAP = 12;
const BOTTOM = FEED.h - 12;

type K = "d0" | "q1" | "a1" | "q2" | "a2" | "p";
const ORDER: K[] = ["d0", "q1", "a1", "q2", "a2", "p"];

/** Feed-local tops (bottom-anchored, as a chat sits at its newest message). `pres` 0..1 = a new message rising in
 *  from below; the list above shifts up on the same spring. */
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

/** Max's message bubble (white) with an answer inside. */
function MaxBubble({ children, style, w, h }: { children: ReactNode; style?: CSSProperties; w?: number; h?: number }) {
  return <div className="c6-bub" style={{ width: w, height: h, maxWidth: w === undefined ? ANS_MAX : undefined, ...style }}>{children}</div>;
}

/** The send arrow (Teams' paper plane, simplified). */
const SendIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
    <path d="M1.6 2.2 L14.6 8 L1.6 13.8 L3.4 8 Z M3.4 8 H8.6" fill="currentColor" stroke="currentColor" strokeWidth="0.9"
      strokeLinejoin="round" />
  </svg>
);

/** The composer: focus, typing (our caret, 16 chars/s), Enter sends; the text leaves as the message goes out. */
function Composer({ t }: { t: number }) {
  const focus = at(t, T.FOCUS, 200, EASE.out) * (1 - at(t, T.BLUR, 300, EASE.std));
  const sent = t >= T.SEND;
  const n = sent ? FOLLOW.length : typedCount(t, TYPED.times);
  const last = n > 0 ? TYPED.times[n - 1] : T.FOCUS;
  const txtA = 1 - at(t, T.SEND, 120, EASE.std);
  // the send arrow turns blue once there is text, and is "pressed" (Enter) at SEND
  const armed = at(t, TYPED.times[0], 150) * (1 - at(t, T.SEND + 60, 200, EASE.std));
  const press = buttonPress(t, T.SEND);
  const caret = focus > 0.5 && caretOn(t, sent ? T.SEND : last);
  const phA = sent ? at(t, T.SEND + 100, 150) : n === 0 ? 1 : 0;
  return (
    <div className="st-compose-box c6-compose">
      {focus > 0 && <span className="c6-ring" style={{ opacity: focus }} />}
      <div className="c6-field">
        {!sent && n > 0 && <span>{FOLLOW.slice(0, n)}<Caret on={caret} /></span>}
        {sent && txtA > 0 && <span style={{ opacity: txtA }}>{FOLLOW}</span>}
        {(n === 0 || sent) && <span><Caret on={caret} /><span className="st-ph" style={{ opacity: phA }}>Type a message</span></span>}
      </div>
      <span className="c6-send" style={{ transform: press.scale !== 1 ? `scale(${press.scale})` : undefined }}>
        <span style={{ position: "absolute", left: 4, top: 4, color: "var(--ink-3)", opacity: 1 - armed }}><SendIcon /></span>
        <span style={{ position: "absolute", left: 4, top: 4, color: "var(--t-answers)", opacity: armed }}><SendIcon /></span>
      </span>
    </div>
  );
}

/** Focus: the older lines soften once the new pair is under way (never while the camera moves). */
const soft = (t: number, k: K) => (k === "d0" || k === "q1" || k === "a1" ? at(t, T.DOTS, KIT.focus.ms, EASE.std) : 0);

// ---------------------------------------------------------------- the scene
function C6Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const H0: Record<K, number> = {
    d0: 30,
    q1: m.get("q1", { x: 0, y: 0, w: COL, h: 58 }).h,
    a1: m.get("a1", { x: 0, y: 0, w: COL, h: 104 }).h,
    q2: m.get("q2", { x: 0, y: 0, w: COL, h: 58 }).h,
    a2: 0,
    p: m.get("p", { x: 0, y: 0, w: COL, h: 58 }).h,
  };
  const ans = m.get("ans", { x: 0, y: 0, w: 150, h: 64 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    /** a camera at zoom z, centred on the window, whose frame shows the window's bottom edge at `edge` of the stage
     *  height, so the caption sits on the track colour below the window (look D) */
    const onEdge = (z: number, edge = 0.852): Cam => ({ z, cx: WIN6.x + WIN6.w / 2, cy: WIN6.y + WIN6.h - (edge * stage.uh - stage.uh / 2) / z });
    // A → B: a slow settle in at the start (life without a cut); B: the whole window, top bar to composer
    const camA = onEdge(1.17);
    const camB = onEdge(1.22);
    // C: the payoff, a slow push in about the quiet space under Prince's message, just above the composer (the
    // window's bottom edge barely moves towards the caption; its top right corner stays clear of the voice label)
    const zC = camB.z * 1.045;
    const ac = { x: WIN6.x + WIN6.w / 2, y: FEED.y + FEED.h };
    const camC: Cam = { z: zC, cx: ac.x - (ac.x - camB.cx) * camB.z / zC, cy: ac.y - (ac.y - camB.cy) * camB.z / zC };
    return { camA, camB, camC };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots: Shot[] = [
    { at: 0, cam: g.camB, s: { vd: 1.6, bounce: 0 } },
    { at: T.PUSH, cam: g.camC, s: { vd: 2.6, bounce: 0 } },   // slow: reads as a held shot that breathes in
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));

  // ------------------------------------------------ the chat at time t
  const mi = KIT.messageIn;
  const pQ2 = sp(t, T.SEND, mi.spring), q2A = at(t, T.SEND, mi.fadeMs, EASE.out);       // message.out (hers)
  const pA2 = sp(t, T.DOTS, mi.spring), a2A = at(t, T.DOTS, mi.fadeMs, EASE.out);       // message.in (Max's dots)
  const pM = sp(t, T.ANS2, mi.spring);                                                   // dots grow into the answer
  const boxW = mix(DOTS.w, ans.w, pM), boxH = mix(DOTS.h, ans.h, pM);
  const dotsA = 1 - at(t, T.ANS2, 120, EASE.std);
  const txtA = at(t, T.ANS2 + 150, mi.fadeMs, EASE.out);
  const aiA = at(t, T.ANS2 + 220, mi.fadeMs, EASE.out);
  const pP = sp(t, T.PRINCE, mi.spring), pA = at(t, T.PRINCE, mi.fadeMs, EASE.out);    // message.in (Prince)
  const top = stack({ ...H0, a2: NAME_H + boxH }, { d0: 1, q1: 1, a1: 1, q2: pQ2, a2: pA2, p: pP });

  const blk = (k: K, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...defocus(soft(t, k), cam.z), ...extra,
    transform: `translateY(${top[k]}px)${more ? " " + more : ""}`,
  });
  const rise = (p: number, dy: number) => `translateY(${dy * (1 - p)}px) scale(${mix(mi.scaleFrom, 1, p)})`;

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <AppWindow title="New model sync" tabs={["Chat", "Files"]} win={WIN6} z={cam.z} composer={<Composer t={t} />}>
            <div style={blk("d0")}><DayLine>Today</DayLine></div>
            <div style={blk("q1")}><OwnMsg time="10:02"><Mention /> {Q1}</OwnMsg></div>
            <div style={blk("a1")}>
              <Msg who="M" name="Max · 10:02"><MaxBubble><AnswerContent>{A1}</AnswerContent></MaxBubble></Msg>
            </div>
            {t >= T.SEND && (
              <div style={blk("q2", { opacity: q2A, transformOrigin: "100% 100%" }, rise(pQ2, 16))}>
                <OwnMsg time="10:03">{FOLLOW}</OwnMsg>
              </div>
            )}
            {t >= T.DOTS && (
              <div style={blk("a2", { opacity: a2A, transformOrigin: "0 100%" }, rise(pA2, mi.dy))}>
                <Msg who="M" name="Max · 10:03">
                  <MaxBubble w={boxW} h={boxH}>
                    {dotsA > 0 && <TypingDots t={t} style={{ opacity: dotsA }} />}
                    {txtA > 0 && (
                      <div className="c6-ans" style={{ position: "absolute", left: 0, top: 0, width: ans.w }}>
                        <AnswerContent
                          textStyle={{ opacity: txtA, transform: `translateY(${4 * (1 - txtA)}px)` }}
                          aiStyle={{ opacity: aiA, transform: `translateY(${4 * (1 - aiA)}px)` }}>
                          {A2}
                        </AnswerContent>
                      </div>
                    )}
                  </MaxBubble>
                </Msg>
              </div>
            )}
            {t >= T.PRINCE && (
              <div style={blk("p", { opacity: pA, transformOrigin: "0 100%" }, rise(pP, mi.dy))}>
                <Msg who="P" name="Prince · 10:04"><Bubble>{PRINCE}</Bubble></Msg>
              </div>
            )}
          </AppWindow>
        </Camera>
        {/* the small logo, top left of the frame (top right is the voice label's). Held on the stage, not in the world:
            the camera only settles and breathes here, and the payoff push would carry a world logo out of the frame */}
        <Logo x={22} y={19} track="answers" style={{ transform: "scale(1.2)", transformOrigin: "0 0" }} />
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="answers" line="Helpful when asked. Quiet when not." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the same blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("q1")} style={{ width: COL }}><OwnMsg time="10:02"><Mention /> {Q1}</OwnMsg></div>
        <div ref={m.mark("a1")} style={{ width: COL }}>
          <Msg who="M" name="Max · 10:02"><MaxBubble><AnswerContent>{A1}</AnswerContent></MaxBubble></Msg>
        </div>
        <div ref={m.mark("q2")} style={{ width: COL }}><OwnMsg time="10:03">{FOLLOW}</OwnMsg></div>
        <div ref={m.mark("ans")} className="c6-ans" style={{ display: "inline-block", maxWidth: ANS_MAX }}><AnswerContent>{A2}</AnswerContent></div>
        <div ref={m.mark("p")} style={{ width: COL }}><Msg who="P" name="Prince · 10:04"><Bubble>{PRINCE}</Bubble></Msg></div>
      </div>
    </>
  );
}

export const C6: ClipDef = {
  id: "C6",
  title: "Keep asking, no @Max needed",
  track: "answers",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Question and answer already there" },
    { at: T.FOCUS, name: "She types the follow-up (no @)" },
    { at: T.SEND, name: "Sent" },
    { at: T.DOTS, name: "Max typing" },
    { at: T.ANS2, name: "Follow-up answered" },
    { at: T.PRINCE, name: "Prince writes to Praga" },
    { at: T.PUSH, name: "Slow push in: Max stays quiet" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1500, 2700, 3300, 4000, 4700, 5800, 7000, 7900, 9500, 11000, 13200],
  poster: 9500,
  Scene: C6Scene,
};
