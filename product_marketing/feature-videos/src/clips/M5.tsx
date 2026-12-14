// HOLD (Karthi, 10 Dec 2026): M5 shows meeting features whose tests have not all passed yet. It is built now, but it is
// RENDERED AND PUBLISHED ONLY AFTER STEP 14'S TESTS PASS (incl. test_catch_up_e2e in tests/e2e/test_call_e2e.py, which
// failed on the 8 Dec run). No full render before that.
//
// M5 · "What did I miss?" · best-of · In the meeting (scripts v4, 10-video-scripts.md; viewer review 16).
// Joined late? Type "What did I miss?" in the meeting chat; the catch-up comes privately, to your 1:1 chat with Max.
//
// Truth (12-truth-sheet 3.9, §2 "catch-up busy", §4 row M5, §5 "What did I miss?", "by voice", "Sources in the
// catch-up"), checked in the code (read only): max/calls/catch_up.py, max/calls/notes.py, limits.toml [calls].
// - TYPED only: the whole message must be "what did I miss" / "what have I missed" / "catch me up" (catch_up.wanted,
//   mention tags and "Max," dropped first, so "@Max what did I miss?" counts). Said aloud, Max only says "Type it in
//   the chat and I'll send it to you privately." (notes.CATCH_UP_SPOKEN): so Max says NOTHING in the call here, his
//   face only listens, and no narration plays while his tile is on screen (it could sound like he talks in the call).
// - Real order: the summary goes to her 1:1 chat first, then the meeting chat gets the one short line
//   "I've sent you a summary privately." (catch_up.SENT, a plain message: no card). So when we cut to the 1:1 chat,
//   the catch-up is already there.
// - The 1:1 message (catch_up._text, plain_activity: no [n] sources, no "AI generated" line, no 👍/👎):
//   "What you missed in Pricing weekly so far:" then "- {HH:MM} {Name}: {point}" per point (at most 6), which Teams
//   draws as a bulleted list. Times and names come from the cited lines (code); the points are AI words (expected).
// - Rachitaa is invited and in the meeting chat (who may ask). Limits: 3 per person per call (not shown).
//
// Changes from the script, with reasons:
// - Point 3 reads "Asked for the Northwind quote to go out this week.", not "asked you to send Northwind the quote this
//   week": the AI is never told who is reading ("you" would be a guess) and must write no names (PROMPT); a point that
//   names someone who said none of its cited lines is dropped (_wrong_person), so "Rachitaa" cannot appear in it.
// - Points are written as the AI writes sentences (capital, full stop); the script's lower case was a sketch.
// - Caption 1 "Joined late? Ask Max in the chat." (the script's "Joined late?" + where: typed, never by voice).
// - Caption 2 "Your catch-up comes privately." (the script's "Nobody else sees your catch-up." could read as hiding
//   things, viewer review 16; the meeting chat itself says openly "I've sent you a summary privately.").
// - Caption 3 "Who said what, and when." (the script's "…, just for you." would say "private" twice: confirm once).
// - Prince talks in the call while she types ("Next up, the price list slides."): the meeting is live and goes on, she
//   asks without interrupting. Max narrates only in the 1:1 part (research 19 §8).
// - Layout: Prince has the big tile next to Max (he is the one talking), Rachitaa (just joined) a small one; the call
//   window is lower than M1's (322 units), so the opening shot shows the WHOLE call readable (title, timer "12:04",
//   tiles, chat) with its bottom edge above the subtitle. The camera stays still in the call (no move under captions).
// - The catch-up gets lift.up (as the script says) instead of a 1.8× camera push: the push filled the frame with the
//   window and put the voice label on it; the lift keeps the whole window in shot (the label on the orange) and the
//   text is already large (14 px × 1.31 × 1.08).
// - About 13.1 s, not 11 s: the end card now holds KIT.endCard.holdMs (2.6 s) and the catch-up gets a real look.
//
// SOUND (tools/make_voice.py M5 -> M5.audio.json; every time below follows the real line lengths via speechOf):
//   T.P_AT (60 ms) Prince (am_michael, speed 1.0, file -22.2 LUFS)  "Next up, the price list slides."  [in the call;
//                  his subtitle, mic bars, speaking ring and Max's listening ripple follow the real audio]
//   T.N1           Max (af_heart, NARRATION_SPEED, NARRATED_LINES, -21.8 LUFS)  "Here's who said what, and when."
//                  [narration over the 1:1 chat; caption 3 is its short form; the three "HH:MM Prince" sweeps start
//                  on "who" (≈ 400 ms into who.wav) and finish on "what" (≈ 990 ms)]
//   Max says nothing in the call: his mouth never moves (listening face only). No opening narration either: his
//   listening tile is on screen for the whole call part, and a first-person line there ("Joined late? Just ask me in
//   the chat.") would sound like Max talking in the call, close to his real spoken reply (notes.CATCH_UP_SPOKEN). The
//   call part is a reading hold (caption, her message, his reply), so it stays quiet. The end card is silent.
//
// Beats (ms, real voices): 0 the call (timer 12:04): Prince talking (speech 120-1990), her "@Max what did I miss?" in
// the chat · 2340 caption 1, her message lit · 3140 Max's reply "I've sent you a summary privately." rises in · 3790
// caption 2, the reply lit · 5490 fade through to her 1:1 chat with Max (the catch-up already there) · ~6.6 s the
// catch-up lifts, the window blurs and dims behind it · ~7.4 s "Here's who said what, and when." + the "14:01 Prince" …
// sweeps · ~10.9 s end card (silent) · ~13.5 s end.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, mix, sp } from "../studio/kit";
import { MaxCharacter, type MaxScript } from "../studio/maxchar";
import { useMeasure } from "../studio/measure";
import { Subtitles, VoiceNote, type Sub } from "../studio/subtitle";
import { cuesOf, levelAt, mouthOf, speechOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./M5.audio.json";
import { AppWindow, DayLine, Msg, defocus, feedBox } from "../studio/ui";
import {
  W4From, W4IconCam, W4IconChat, W4IconMicOff, W4IconPhone, W4IconShare, W4Listening, W4Person, W4Swap,
} from "../studio/ui/w4-decisions";
import { M4Note } from "../studio/ui/m4-pause";
import { M5Ask, M5CatchUp, M5MeetOwn, type CatchUpLine } from "../studio/ui/m5-catchup";
import "./M5.css";

// ---------------------------------------------------------------- voices (M5.audio.json, tools/make_voice.py M5)
const V = VOICE as VoiceSet;
/** "who" in who.wav (ms from the file start, from its level envelope): the sweeps start here and end on "what". */
const WHO_IN_FILE = 400;

// ---------------------------------------------------------------- timeline (ms): follows the line lengths
const P_AT = 60;                                  // Prince talks from the first frame (his subtitle is on at 0)
const P_SPEECH = speechOf(V, { id: "prince", at: P_AT });
const CAP1 = P_SPEECH.to + 350;                   // caption 1 once his subtitle has gone (never two pills); her message lit
const REPLY = CAP1 + 800;                         // Max's one short line lands in the meeting chat
const CAP2 = REPLY + 650;                         // caption 2; the reply lit
const FADE = CAP2 + 1700;                         // screen.fadeThrough to her 1:1 chat with Max
const CUT = FADE + KIT.fadeThrough.outMs;         // the call is gone: the camera switches to the Teams window here
const LIFT = CUT + 800;                           // the window whole for a beat (title "Max"), then the catch-up lifts
const N1 = LIFT + 750;                            // narration once the lift has settled (lift.up vd 0.6 s) + 150 ms
const N1_SPEECH = speechOf(V, { id: "who", at: N1 });
const T = {
  P_AT, CAP1, REPLY, CAP2, FADE, CUT, LIFT, N1,
  SWEEP: N1 + WHO_IN_FILE,                        // "who said what": the three "HH:MM Prince" light up one after the other
  END: N1_SPEECH.to + 1900,                       // a calm look at the catch-up, then the end card
};
const DURATION = T.END + KIT.endCard.holdMs;     // the end card is silent (Karthi, 10 Dec 2026)
// both files measure about -22 LUFS (prince -22.2, who -21.8): no gain needed between them
const LINES: Line[] = [
  { id: "prince", at: T.P_AT },                   // Prince, in the call: "Next up, the price list slides."
  { id: "who", at: T.N1 },                        // Max, narration in the 1:1: "Here's who said what, and when."
];

// ---------------------------------------------------------------- words (code texts; the points are AI words, expected)
const ASK = "what did I miss?";                   // after the @Max mention
const SENT = "I've sent you a summary privately.";  // catch_up.SENT
const SUBJECT = "Pricing weekly";
const LINES_1: CatchUpLine[] = [
  { time: "14:01", who: "Prince", point: "Parts prices went up again this month." },
  { time: "14:04", who: "Prince", point: "Quotes sent before Friday keep the old price." },
  { time: "14:09", who: "Prince", point: "Asked for the Northwind quote to go out this week." },
];
const SUBS: Sub[] = [
  { who: "Prince", text: V.prince.text, from: -400, to: P_SPEECH.to + 150 },   // gone (180 ms) before caption 1
];
const CUES: Cue[] = [
  { text: "Joined late? Ask Max in the chat.", from: T.CAP1, to: T.CAP2 },
  { text: "Your catch-up comes privately.", from: T.CAP2, to: T.FADE },
  { text: "Who said what, and when.", from: T.N1, to: T.END },
];

// ---------------------------------------------------------------- the call: Prince talks, Max listens
/** Prince's voice level (his mic bars and Max's ripple), from the real audio, pure in t. */
const princeLevel = (t: number) => mouthOf(levelAt(t, T.P_AT, V.prince));
const talkRing = (t: number, from: number, to: number) => at(t, from - 300, 140, EASE.out) * (1 - at(t, to + 60, 220, EASE.std));
/** Max only listens (a typed catch-up never reaches his voice): his ripple follows Prince; his mouth never moves. */
const FACE: MaxScript["events"] = [{ at: 0, state: "listening" }];
const FACE_UNTIL = CUT / 1000;
const faceLevel = (s: number) => Math.min(1, princeLevel(s * 1000) * 1.2);

// ---------------------------------------------------------------- layout (units): the call (M1's look, a little lower)
const CALL = { x: 86, y: 27, w: 788, h: 322, bar: 40, tools: 46, chat: 280 };
const BODY_Y = CALL.y + CALL.bar;
const BODY_H = CALL.h - CALL.bar - CALL.tools;
const PAD = 12, GAP = 8;
const IN_X = CALL.x + PAD, IN_Y = BODY_Y + PAD, IN_W = CALL.w - CALL.chat - PAD * 2, IN_H = BODY_H - PAD * 2;
const C1W = 128, CW = (IN_W - C1W - GAP * 2) / 2, RH = (IN_H - GAP) / 2;
const TILES: Record<"K" | "R" | "P" | "M", Box> = {
  K: { x: IN_X, y: IN_Y, w: C1W, h: RH },
  R: { x: IN_X, y: IN_Y + RH + GAP, w: C1W, h: RH },          // Rachitaa, just joined (her own view)
  P: { x: IN_X + C1W + GAP, y: IN_Y, w: CW, h: IN_H },         // Prince, talking
  M: { x: IN_X + C1W + GAP + CW + GAP, y: IN_Y, w: CW, h: IN_H },
};
const CHAT = { x: CALL.x + CALL.w - CALL.chat, y: BODY_Y, w: CALL.chat, h: BODY_H, head: 36 };
const LIST = { x: CHAT.x, y: CHAT.y + CHAT.head, w: CHAT.w, h: CHAT.h - CHAT.head };
const CARD_W = CHAT.w - 24;
const FROM_H = 22;                 // "Max · 14:12" line (18) + the message's top margin (4)
const MSG_GAP = 12;
const MAX_SIZE = 120;
const Z_A = 1.16;                  // the opening shot: the whole call, 914 of 960 units wide
const TOP_A = 38;                  // its top edge on screen (the logo and the voice label above it; bottom edge 411.5, above the subtitle)

// ---------------------------------------------------------------- layout (units): the Teams window (her 1:1 chat)
const WIN5 = { x: 160, y: 56, w: 640, h: 320, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN5);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;                 // message body x inside a block (avatar 30 + gap 10)
const BUB_MAX = COL - BODY_X;
const BOTTOM = FEED.h - 12;
const LIFT_S = 1.08;               // the lifted catch-up grows a little (its text is already large in the whole-window shot)

// ---------------------------------------------------------------- the scene
function M5Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const hiH = m.get("hi", { x: 0, y: 0, w: CARD_W, h: 110 }).h;
  const ownH = m.get("own", { x: 0, y: 0, w: CARD_W, h: 50 }).h;
  const repH = m.get("rep", { x: 0, y: 0, w: CARD_W, h: 34 }).h;
  const cuH = m.get("cu", { x: 0, y: 0, w: COL, h: 130 }).h;          // the whole 1:1 message (name line + bubble)
  const cuBox = m.get("cu", { x: 0, y: 0, w: COL, h: 130 });
  const cuB = m.get("cuB", { x: 40, y: 20, w: BUB_MAX, h: 110 });     // its bubble (for the lift shadow)

  /** The meeting chat, bottom-anchored: the 👋 card (partly scrolled away), her question, Max's reply (`pR` 0..1 rises
   *  in from below, the list above shifting up on the same spring). */
  const chatStack = (pR: number) => {
    let bottom = LIST.h - 12;
    const rep = bottom - (FROM_H + repH) + (1 - pR) * (FROM_H + repH + MSG_GAP);
    bottom -= (FROM_H + repH + MSG_GAP) * pR;
    const own = bottom - ownH;
    bottom -= ownH + MSG_GAP;
    return { rep, own, hi: bottom - (FROM_H + hiH) };
  };
  // the 1:1 chat, bottom-anchored: "Today", then the catch-up (already there: it was sent before the meeting-chat line)
  const cuTop = BOTTOM - cuH;
  const dayTop = cuTop - 12 - 30;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    // A: the whole call (the title and the timer "12:04", the tiles, the meeting chat), its bottom edge just above
    // Prince's subtitle, so the subtitle and the captions sit on the orange below it
    const camA: Cam = { z: Z_A, cx: CALL.x + CALL.w / 2, cy: CALL.y + (stage.uh / 2 - TOP_A) / Z_A };
    // W: the Teams window whole, its bottom edge at 85.5 % (the caption on the orange below), top under the label
    const zW = (0.775 * stage.uh) / WIN5.h;
    const onEdge = (z: number): Cam => ({ z, cx: WIN5.x + WIN5.w / 2, cy: WIN5.y + WIN5.h - (0.855 * stage.uh - stage.uh / 2) / z });
    const camW0 = onEdge(zW * 0.975), camW = onEdge(zW);
    // the lift (research 13 lift.up): the catch-up rises toward the middle of the window and grows a little, the window
    // softly blurred and dimmed behind it; the camera stays on the whole window, so the voice label stays on the orange
    const msg: Box = { x: FEED.x + PADX, y: FEED.y + cuTop, w: BODY_X + (cuB.x - cuBox.x) - BODY_X + cuB.w, h: cuH };
    const msgC = { x: msg.x + msg.w / 2, y: msg.y + msg.h / 2 };
    const winC = { x: WIN5.x + WIN5.w / 2, y: WIN5.y + WIN5.h / 2 };
    const liftDx = (winC.x - msgC.x) * 0.5;
    const liftDy = (winC.y - msgC.y) * 0.5 + KIT.lift.dy;
    return { camA, camW0, camW, msg, msgC, liftDx, liftDy };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera: the call (still), then (a cut while nothing shows) the window
  const winShots: Shot[] = [
    { at: T.CUT, cam: g.camW, s: { vd: 0.6, bounce: 0 } },           // a small settle in with the fade (done before the lift)
  ];
  const cam: Cam = t < T.CUT ? g.camA : camAt(t, g.camW0, winShots);
  setMotion((tt) => (tt < T.CUT ? 0 : camSpeed(tt, g.camW0, winShots, stage)));

  // ------------------------------------------------ A: the call at t
  const aOp = 1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);
  const elapsed = 12 * 60 + 4 + Math.floor(t / 1000);                 // the call has run 12 min (14:00 → 14:12)
  const local = (b: Box) => ({ left: b.x - CALL.x, top: b.y - CALL.y, width: b.w, height: b.h });
  const faceKey = Math.round(Math.min(t, FACE_UNTIL * 1000));
  const mi = KIT.messageIn;
  const pR = sp(t, T.REPLY, mi.spring), rA = at(t, T.REPLY, mi.fadeMs, EASE.out);
  const cs = chatStack(pR);
  // the eye: her question lit with caption 1, then Max's reply with caption 2 (the meeting track's orange)
  const litAsk = at(t, T.CAP1 + 100, KIT.highlight.inMs, EASE.out) * (1 - at(t, T.REPLY, KIT.highlight.outMs, EASE.std));
  const litRep = at(t, T.CAP2 + 60, KIT.highlight.inMs, EASE.out);
  // Prince is done: his tile and the call's bars soften so the chat leads (the camera is still)
  const softCall = at(t, T.CAP1, KIT.focus.ms, EASE.std) * 0.7;
  const fsA = (f: number) => defocus(f, cam.z);

  // ------------------------------------------------ W: her 1:1 chat at t
  const winIn = at(t, T.CUT, KIT.fadeThrough.inMs, EASE.out);
  const winScale = mix(0.96, 1, winIn);
  const up = sp(t, T.LIFT, KIT.lift.up);
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs);
  const bg = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs);
  const sweep = LINES_1.map((_, i) => at(t, T.SWEEP + i * 260, 520, EASE.inOut));

  // the small logo top left, on the orange above the call; it leaves with the call (the 1:1 part lifts and dims soon after)
  const logoA = 1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* ---------------- A: the call ---------------- */}
          {aOp > 0 && (
            <div className="st-abs" style={{ width: stage.uw, height: stage.uh, opacity: aOp }}>
              <div className="mt-shadow" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }} />
              <div className="mt-call" style={{ left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h }}>
                <div className="mt-bar" style={{ height: CALL.bar }}>
                  <span className="mt-dot" />
                  <strong>Pricing weekly</strong>
                  <span className="mt-time">{String(Math.floor(elapsed / 60)).padStart(2, "0")}:{String(elapsed % 60).padStart(2, "0")}</span>
                </div>

                <div className="st-abs m5x-col">{/* the small tiles: a smaller face, so it never touches the name */}
                  <W4Person who="K" box={local(TILES.K)} />
                  <W4Person who="R" box={local(TILES.R)} />
                </div>
                <W4Person who="P" box={local(TILES.P)} micOn level={princeLevel(t)}
                  talk={talkRing(t, P_SPEECH.from, P_SPEECH.to)} style={fsA(softCall)} />

                {/* Max's tile: listening the whole time (a typed catch-up never makes him speak) */}
                <div className="mt-tile" style={{ ...local(TILES.M), overflow: "visible" }}>
                  <div className="m5x-face">
                    <MaxCharacter key={faceKey} size={MAX_SIZE} onDark interactive={false} reducedMotion={false} listenStyle="ripple"
                      script={{ t: Math.min(t, FACE_UNTIL * 1000) / 1000, events: FACE, level: faceLevel, until: FACE_UNTIL, preroll: 2 }} />
                  </div>
                  <W4Swap t={t} className="mt-state" style={{
                    transform: "translateX(-50%)", background: "rgb(46 50 60)", color: "rgb(233 234 238)",
                  }} items={[{ at: -1, node: "Listening" }]} />
                  <span className="mt-name"><span className="mt-tag">AI</span> Max</span>
                </div>

                {/* the meeting chat: Max's 👋 card (14:00, partly scrolled away), her question, his one short line */}
                <div className="mt-chat" style={local({ x: CHAT.x, y: CHAT.y, w: CHAT.w, h: CHAT.h })}>
                  <div className="mt-chat-head">Chat <span>Files</span></div>
                  <div className="mt-list m5x-list" style={{ top: CHAT.head, height: LIST.h }}>
                    <div className="mt-msg" style={{ top: 0, width: CARD_W, transform: `translateY(${cs.hi}px)`, ...fsA(softCall) }}>
                      <W4From time="14:00" />
                      <W4Listening t={t} />
                    </div>
                    <div className="mt-msg" style={{ top: 0, width: CARD_W, transform: `translateY(${cs.own}px)` }}>
                      <M5MeetOwn time="14:12" lit={litAsk}><M5Ask text={ASK} /></M5MeetOwn>
                    </div>
                    {t >= T.REPLY && (
                      <div className="mt-msg" style={{
                        top: 0, width: CARD_W, transformOrigin: "0 100%", opacity: rA,
                        transform: `translateY(${cs.rep + mi.dy * (1 - pR)}px) scale(${mix(mi.scaleFrom, 1, pR)})`,
                      }}>
                        <W4From time="14:12" />
                        <M4Note lit={litRep}>{SENT}</M4Note>
                      </div>
                    )}
                  </div>
                </div>

                <div className="mt-tools" style={{ height: CALL.tools, ...fsA(softCall) }}>
                  <span className="mt-tool"><W4IconMicOff /></span>{/* her own view: she joined muted */}
                  <span className="mt-tool"><W4IconCam /></span>
                  <span className="mt-tool"><W4IconShare /></span>
                  <span className="mt-tool on"><W4IconChat /></span>
                  <span className="mt-tool leave"><W4IconPhone /></span>
                </div>
              </div>
            </div>
          )}

          {/* ---------------- W: her 1:1 chat with Max (the catch-up is already there) ---------------- */}
          {winIn > 0 && (
            <div className="st-abs" style={{ width: stage.uw, height: stage.uh, opacity: winIn,
              transform: winScale !== 1 ? `scale(${winScale})` : undefined, transformOrigin: `${WIN5.x + WIN5.w / 2}px ${WIN5.y + WIN5.h / 2}px` }}>
              {/* the window: blurred and pushed back a little while the catch-up is lifted */}
              <div className="st-abs" style={{
                width: stage.uw, height: stage.uh,
                filter: bg > 0.001 ? `blur(${(KIT.lift.bgBlurPx * bg) / cam.z}px)` : undefined,
                transform: bg > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * bg})` : undefined,
                transformOrigin: `${g.msgC.x}px ${g.msgC.y}px`,
              }}>
                <AppWindow title="Max" tabs={["Chat", "Files"]} win={WIN5} z={cam.z}
                  composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
                  <div style={blk(dayTop)}><DayLine>Today</DayLine></div>
                </AppWindow>
              </div>
              {bg > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * bg }} />}

              {/* the catch-up (Max · 14:12): drawn above the window, lifts toward the middle and stays */}
              <div className="st-abs" style={{
                left: g.msg.x, top: g.msg.y, width: COL, height: g.msg.h,
                transformOrigin: `${g.msg.w / 2}px ${g.msg.h / 2}px`,
                transform: up > 0 ? `translate(${g.liftDx * up}px, ${g.liftDy * up}px) scale(${mix(1, LIFT_S, up)})` : undefined,
              }}>
                <div className="st-lift-shadow" style={{
                  left: cuB.x - cuBox.x, top: cuB.y - cuBox.y, width: cuB.w, height: cuB.h, right: "auto", bottom: "auto",
                  borderRadius: 14, opacity: shadowA,
                }} />
                <Msg who="M" name="Max · 14:12">
                  <M5CatchUp subject={SUBJECT} lines={LINES_1} sweep={sweep} style={{ maxWidth: BUB_MAX }} />
                </Msg>
              </div>
            </div>
          )}
        </Camera>

        {logoA > 0.001 && <Logo x={12} y={12} track="meetings" style={{ opacity: Math.min(1, logoA) }} />}
      </div>

      <Subtitles t={t} subs={SUBS} stage={stage} />
      <Captions t={t} cues={CUES} stage={stage} />
      <VoiceNote stage={stage} text="Computer-generated voices" />
      <EndCard t={t} start={T.END} track="meetings" line="Never pretend you were there again." />

      {/* layout probe: the messages in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("hi")} style={{ width: CARD_W }}><W4Listening t={0} /></div>
        <div style={{ width: CARD_W }}><M5MeetOwn innerRef={m.mark("own")} time="14:12"><M5Ask text={ASK} /></M5MeetOwn></div>
        <div style={{ width: CARD_W }}><M4Note innerRef={m.mark("rep")} style={{ marginTop: 0 }}>{SENT}</M4Note></div>
        <div style={{ width: COL }}>
          <Msg who="M" name="Max · 14:12" innerRef={m.mark("cu")}>
            <M5CatchUp innerRef={m.mark("cuB")} subject={SUBJECT} lines={LINES_1} style={{ maxWidth: BUB_MAX }} />
          </Msg>
        </div>
      </div>
    </>
  );
}

/** A block in the 1:1 feed at a feed-local top (moved with transform, never top). */
function blk(topY: number): CSSProperties {
  return { position: "absolute", left: PADX, top: 0, width: COL, transform: `translateY(${topY}px)` };
}

export const M5: ClipDef = {
  id: "M5",
  title: "“What did I miss?”",
  track: "meetings",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "The call (12:04): Prince talks; her “@Max what did I miss?”" },
    { at: T.CAP1, name: "Caption: Joined late? Ask Max in the chat." },
    { at: T.REPLY, name: "Max: “I've sent you a summary privately.”" },
    { at: T.CAP2, name: "Caption: Your catch-up comes privately." },
    { at: T.FADE, name: "Fade through: her 1:1 chat with Max" },
    { at: T.LIFT, name: "Lift: the catch-up" },
    { at: T.N1, name: "“Here's who said what, and when.” + sweeps" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1200, T.CAP1 + 500, T.REPLY + 500, T.CAP2 + 900, T.CUT + 400, T.LIFT + 400, T.N1 + 200, T.SWEEP + 900, T.END - 600, T.END + 1200, DURATION - 200],
  poster: T.SWEEP + 1000,
  Scene: M5Scene,
};
