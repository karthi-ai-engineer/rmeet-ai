// W2 · Reminders, with Later · library · Keeps work moving (scripts v4, 10-video-scripts.md).
// Ask for a reminder in plain words; Max reads the time back; it arrives on time, privately; Later pushes it back an
// hour; a reminder can repeat every week.
//
// Truth (12-truth-sheet 1.11, §4 row W2), checked in the code (read only):
// - max/agent/job_tools.py schedule_job: "remind me" always goes to the asker's 1:1 chat (asked_privately); the tool text
//   is "Reminder #{n} set: {when}{, repeating …}, in our 1:1 chat: “{text}”." and Max repeats it in one line (AI
//   words). Number and city left out (scripts v4: no city or time-zone labels on screen).
// - max/agent/jobs.py reminder_text: bold "⏰ Reminder: {text}" + small "Repeats every Mon at 09:00." for a repeating
//   one (repeat_text: weekly ["Mon"] at 09:00); when_text: "Tomorrow 09:00", "Mon 14 Dec 09:00", "Today 10:00".
// - max/agent/reminder_cards.py: ONE action, "Later" (Action.ShowCard, opens inline) → "In 1 hour" ([jobs] later_min
//   = 60) · "Tomorrow 09:00" (the next work day's start). A click redraws the same card without actions plus
//   "⏰ Moved to {Today 10:00} by {Rachitaa}." (no reply message). Later = now + 60 min, so she presses at 09:00.
// - The reminder card is code text: no "AI generated" label. Max's read-backs are AI words: they carry the label.
// - A quick 1:1 answer shows typing dots, no Working card (truth rule 2).
//
// Story: Sales › Big accounts, Wed 9 Dec 16:40, her "@Max remind me tomorrow at 9 …" and Max's read-back (both already
// there: typed messages appear already sent, and in a channel the Working card would come first, so the clip opens
// after it). Thu 10 Dec 09:00 the reminder arrives in her 1:1 chat with Max; she presses Later → In 1 hour. 09:01 she
// asks for a weekly one; Mon 14 Dec 09:00 it arrives with "Repeats every Mon at 09:00.".
//
// Changes from the script:
// - "⏰ Moved to Today 10:00 by Rachitaa." (the code adds the city in brackets; never on screen, scripts v4).
// - The weekly request is typed in her 1:1 chat (no @Max there); the read-back still says "in our 1:1 chat" (the tool's
//   words for "me").
// - Time jumps: the corner chip changes day and time and says "sped up" (viewer review 16); never at the same time as
//   a camera move. The window is narrower than look D's channel window (as C6), so the whole window and the card read
//   big in one steady shot and the zoomed shots keep the logo on the green.
// - 24.7 s, not 17 s: real reading holds for her request (67 characters), the read-back and the reminder before Later.
// - Caption 3 is "Next morning, right on time." (the script's "Right on time." plus when; the window title says whose chat).
//
// Voice-over (research 19; tools/make_voice.py, W2.audio.json; the end card is silent), first person, one per beat
// (captions are their short form, "Max" for "I"); the real starts are LINES below:
//   T.SAY1  "Need a reminder? Just ask."                                (her request and the read-back)
//   T.SAY2  "I read the time back to you."                              ("time" on the sweep over Tomorrow 09:00)
//   T.REM_IN+100  "Next morning, right on time."                         (the reminder arrives)
//   T.SAY4  "Busy? Press Later, and it comes back in an hour."          ("Later" ≈ T.LATER, "an hour" ≈ T.HOUR)
//   T.SAY5  "It can repeat every week, too."                            (her weekly request, the read-back)
// Silence: the read-back after line 2, the reminder before line 4 (reading hold), "Moved to Today 10:00" after
// line 4, and the calm payoff: Monday's reminder, "Repeats every Mon at 09:00." (from T.REM2 to the end card).
//
// Beats (ms): 0 the channel, her request and Max's read-back, sharp (slow drift in) · 2600 camera in on the pair ·
// 3800 sweep on "Tomorrow 09:00" · 6050 camera back · 6600 fade through to her 1:1 chat, chip "Thu 10 Dec, 09:00 ·
// sped up" · 7100 the reminder arrives · 8600 camera in on it · 10900 Later pressed, it opens · 12150 In 1 hour ·
// 12300 the card turns into "⏰ Moved to Today 10:00 by Rachitaa." · 13900 camera back · 14700 her weekly request ·
// 15200 typing dots · 16100 the read-back · 18600 jump: "Mon 14 Dec, 09:00 · sped up", Monday's reminder arrives ·
// 18900 slow push in (calm payoff) · 22100 end card (silent).
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./W2.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AnswerContent, AppWindow, Bubble, DayLine, Mention, Msg, Swap, defocus, feedBox } from "../studio/ui";
import { OwnMsg, TypingDots } from "../studio/ui/dm";
import { Emoji } from "../studio/ui/plan-parts";
import { ReminderCard, ReminderProbe, remHeight, type RemGeo, type RemTimes } from "../studio/ui/w2-reminder";
import "./W2.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  SAY1: 300,                                    // line 1 / caption 1: her request and the read-back are on screen
  CAM_RB: 2600,                                 // camera in on the pair (settles ≈ 3300)
  SAY2: 3450, HL1: 3800,                        // line 2 / caption 2; the sweep over "Tomorrow 09:00"
  CAM_W: 6050,                                  // camera back to the whole window
  FADE: 6600,                                   // screen.fadeThrough to her 1:1 chat; the chip jumps to Thu 09:00
  REM_IN: 7100,                                 // the reminder arrives (card.in); line 3 / caption 3 with it
  CAM_R: 8600,                                  // camera in on the reminder (settles ≈ 9400)
  SAY4: 9550,                                   // line 4 / caption 4 ("Later" ≈ T.LATER, "an hour" ≈ T.HOUR)
  CUR_IN: 10050, CUR_GO: 10100, LATER: 10900, OPEN: 11100,   // it opens once the press ripple has gone
  CUR_GO2: 11400, HOUR: 12150, MOVED: 12300, HL2: 12850,
  CAM_W2: 13900,                                // camera back to the whole window
  Q2: 14700,                                    // her weekly request (message.out); the chip ticks to 09:01
  SAY5: 14900,                                  // line 5 / caption 5
  DOTS: 15200, A2: 16100, HL3: 16650,           // Max's typing dots, the read-back, the sweep over "repeating …"
  JUMP: 18600,                                  // the jump to Mon 14 Dec 09:00: a big day card mid-frame (~1.2 s), then the chip
  REM2: 20000,                                  // Monday's reminder arrives (the day card has gone)
  CAM_M: 20100, SAY6: 20300, HL4: 20900,        // slow push in; line 6 / caption 6; the sweep over "Repeats every Mon …"
  END: 23600,
};
const DURATION = T.END + KIT.endCard.holdMs;     // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- voice-over (W2.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "ask", at: T.SAY1 },            // "Need a reminder? Just ask."
  { id: "back", at: T.SAY2 },           // "I read the time back to you."  ("time" ≈ the sweep over Tomorrow 09:00)
  { id: "ontime", at: T.REM_IN + 100 }, // "Next morning, right on time."  (the reminder arrives)
  { id: "later", at: T.SAY4 },          // "Busy? Press Later, and it comes back in an hour."
  { id: "repeat", at: T.SAY5 },         // "It can repeat every week, too."
  { id: "monday", at: T.SAY6 },         // "And every Monday at nine, there it is."  (Monday's reminder)
];

// ---------------------------------------------------------------- words (code texts; read-backs = AI words, expected)
const HANNAH = "call Hannah about the delivery date";
const SALES = "update the sales list";
const Q2 = "every Monday at 9, remind me to update the sales list";
const HL_GREEN = (a: number) => `rgb(31 164 99 / ${0.26 * a})`;
/** highlight.sweep (the track's green): `p` sweeps it in from the left, `a` fades it out. */
const Hl = ({ p, a = 1, children }: { p: number; a?: number; children: ReactNode }) => (
  <span className="w2-hl" style={{ backgroundImage: `linear-gradient(${HL_GREEN(a)}, ${HL_GREEN(a)})`, backgroundSize: `${100 * p}% 100%` }}>{children}</span>
);
const Clock = () => <Emoji>⏰</Emoji>;
const rem = (text: string) => <><Clock /> Reminder: {text}</>;
const read1 = (p = 0, a = 1) => <>Reminder set: <b><Hl p={p} a={a}>Tomorrow 09:00</Hl></b>, in our 1:1 chat: “{HANNAH}”.</>;
const read2 = (p = 0, a = 1) => <>Reminder set: <b>Mon 14 Dec 09:00</b>, <Hl p={p} a={a}>repeating every Mon at 09:00</Hl>, in our 1:1 chat: “{SALES}”.</>;
const moved = (p = 0, a = 1) => <><Clock /> Moved to <Hl p={p} a={a}>Today 10:00</Hl> by Rachitaa.</>;
const repeats = (p = 0) => <Hl p={p}>Repeats every Mon at 09:00.</Hl>;

const CUES: Cue[] = [
  { text: "Need a reminder? Just ask.", from: 100, to: T.SAY2 },
  { text: "Max reads the time back.", from: T.SAY2, to: T.CAM_W },
  { text: "Next morning, right on time.", from: T.REM_IN + 100, to: T.SAY4 },
  { text: "Busy? Press Later: back in an hour.", from: T.SAY4, to: T.CAM_W2 },
  { text: "It can repeat every week.", from: T.SAY5, to: T.JUMP },
  { text: "And every Monday at 9, there it is.", from: T.SAY6, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// A window narrower and shorter than look D's (as C6): in the wide shot the whole window reads big, top bar to
// composer, its bottom edge above the caption; the zoomed shots sit left, so the logo stays on the green.
const WIN2 = { x: 180, y: 36, w: 600, h: 336, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN2);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + card / bubble margin 4
const CARD_W = 380;              // the reminder card
const ANS_MAX = 380;             // Max's read-back bubble, widest
const DOTS = { w: 64, h: 36 };   // the typing bubble
const GAP = 12;
const BOTTOM = FEED.h - 12;
const ZOOM_LEFT = WIN2.x - 58;   // the zoomed shots' left edge (world): the logo (frame x 12-75) stays left of the window

type KB = "d1" | "r1" | "q2" | "a2" | "d2" | "r2";
const ORDER: KB[] = ["d1", "r1", "q2", "a2", "d2", "r2"];

/** Feed-local tops (bottom-anchored, as a chat sits at its newest message). `pres` 0..1 = a new message rising in
 *  from below; the list above shifts up on the same spring. */
function stack(h: Record<KB, number>, pres: Record<KB, number>) {
  const top = {} as Record<KB, number>;
  let bottom = BOTTOM;
  for (let i = ORDER.length - 1; i >= 0; i--) {
    const k = ORDER[i];
    top[k] = bottom - h[k] + (1 - pres[k]) * (h[k] + GAP);
    bottom -= (h[k] + GAP) * pres[k];
  }
  return top;
}

const S1: RemTimes = { later: T.LATER, open: T.OPEN, hour: T.HOUR, moved: T.MOVED };
const S2: RemTimes = {};

const Composer = ({ text }: { text: string }) => <div className="st-compose-box"><span className="st-ph">{text}</span></div>;
const MaxBubble = ({ children, w, h, style }: { children: ReactNode; w?: number; h?: number; style?: CSSProperties }) =>
  <div className="w2-bub" style={{ width: w, height: h, maxWidth: w === undefined ? ANS_MAX : undefined, ...style }}>{children}</div>;

/** The rest softly blurred: a part turns soft only after the camera has arrived, sharp again before it moves. */
const softA = (t: number) => at(t, T.CAM_RB + 850, KIT.focus.ms, EASE.std) * (1 - at(t, T.CAM_W - 350, 300, EASE.std));
const softR = (t: number) => at(t, T.CAM_R + 850, KIT.focus.ms, EASE.std) * (1 - at(t, T.CAM_W2 - 350, 300, EASE.std));

// ---------------------------------------------------------------- the scene
function W2Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const req = m.get("req", { x: 0, y: 0, w: COL, h: 78 }).h;
  const rep = m.get("rep", { x: 0, y: 0, w: COL, h: 108 }).h;
  const q2H = m.get("q2", { x: 0, y: 0, w: COL, h: 78 }).h;
  const ans2 = m.get("ans2", { x: 0, y: 0, w: ANS_MAX, h: 110 });
  const geo = (p: string): RemGeo => ({
    head: m.get(`${p}head`, { x: 0, y: 0, w: 0, h: 44 }).h, act: m.get(`${p}act`, { x: 0, y: 0, w: 0, h: 38 }).h,
    sub: m.get(`${p}sub`, { x: 0, y: 0, w: 0, h: 51 }).h, moved: m.get(`${p}moved`, { x: 0, y: 0, w: 0, h: 23 }).h,
  });
  const g1 = geo("r1_"), g2 = geo("r2_");
  const card1 = m.get("r1_card", { x: 0, y: 0, w: CARD_W, h: 150 });
  const rel = (k: string, fb: Box): Box => { const b = m.get(k, fb); return { x: b.x - card1.x, y: b.y - card1.y, w: b.w, h: b.h }; };
  const laterB = rel("r1_later", { x: 16, y: 66, w: 60, h: 28 });
  const hourB = rel("r1_hour", { x: 16, y: 117, w: 80, h: 28 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const colX = FEED.x + PADX;
    // A (channel), bottom-anchored: Today · her request · Max's read-back
    const repTop = BOTTOM - rep;
    const reqTop = repTop - GAP - req;
    const d0Top = reqTop - GAP - 30;
    // the whole window: top edge at 8 % of the frame, bottom edge at 85.5 % (the caption sits on the green below it)
    const onEdge = (z: number): Cam => ({ z, cx: WIN2.x + WIN2.w / 2, cy: WIN2.y + WIN2.h - (0.855 * stage.uh - stage.uh / 2) / z });
    const zW = (0.775 * stage.uh) / WIN2.h;
    const camW0 = onEdge(zW * 0.975), camW = onEdge(zW);
    // a zoomed shot (the feed, closer): left edge fixed (logo on the green), the frame's top edge on the top bar's lower
    // edge (the bar out of the shot, not cut through); at 1.62 the window's bottom edge then sits just above the caption
    const ZZ = 1.62;
    const zoomed: Cam = { z: ZZ, cx: ZOOM_LEFT + stage.uw / 2 / ZZ, cy: FEED.y + 1 + stage.uh / 2 / ZZ };
    const camRB = zoomed;
    // B: the reminder card at Later time (only "Today" and the card in the chat): closed and open (bottom-anchored)
    const hC = remHeight(0, g1), hO = hC + g1.sub;
    const topC = BOTTOM - NAME_H - hC, topO = BOTTOM - NAME_H - hO;
    const camR = zoomed;
    // Monday: the whole window, a slow breath in (its top edge stays under the corner chip and the voice label)
    const camM = onEdge(1.27);
    const bx = colX + BODY_X;
    const laterC = { x: bx + laterB.x + laterB.w * 0.55, y: FEED.y + topC + NAME_H + laterB.y + laterB.h * 0.6 };
    const hourC = { x: bx + hourB.x + hourB.w * 0.5, y: FEED.y + topO + NAME_H + hourB.y + hourB.h * 0.6 };
    return { repTop, reqTop, d0Top, camW0, camW, camRB, camR, camM, laterC, hourC };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots: Shot[] = [
    { at: 0, cam: g.camW, s: { vd: 3, bounce: 0 } },              // a slow drift in on the whole window
    { at: T.CAM_RB, cam: g.camRB },
    { at: T.CAM_W, cam: g.camW, s: { vd: 0.7, bounce: 0 } },
    { at: T.CAM_R, cam: g.camR },
    { at: T.CAM_W2, cam: g.camW, s: { vd: 0.7, bounce: 0 } },
    { at: T.CAM_M, cam: g.camM, s: { vd: 2.6, bounce: 0 } },      // slow: a held shot that breathes in
  ];
  const cam: Cam = camAt(t, g.camW0, shots);
  setMotion((tt) => camSpeed(tt, g.camW0, shots, stage));

  // ------------------------------------------------ the two screens (screen.fadeThrough: out 150, in 300, scale-in)
  const aOp = 1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);
  const bIn = at(t, T.FADE + 120, KIT.fadeThrough.inMs, EASE.out);
  const bScale = mix(0.96, 1, bIn);

  // ------------------------------------------------ the 1:1 chat at t
  const mi = KIT.messageIn;
  const pR1 = sp(t, T.REM_IN, KIT.cardIn.spring), r1A = at(t, T.REM_IN, KIT.cardIn.fadeMs, EASE.out);
  const pQ2 = sp(t, T.Q2, mi.spring), q2A = at(t, T.Q2, mi.fadeMs, EASE.out);
  const pA2 = sp(t, T.DOTS, mi.spring), a2A = at(t, T.DOTS, mi.fadeMs, EASE.out);
  const pM = sp(t, T.A2, mi.spring);
  const boxW = mix(DOTS.w, ans2.w, pM), boxH = mix(DOTS.h, ans2.h, pM);
  const dotsA = 1 - at(t, T.A2, 120, EASE.std);
  const txtA = at(t, T.A2 + 150, mi.fadeMs, EASE.out), aiA = at(t, T.A2 + 220, mi.fadeMs, EASE.out);
  const pD2 = sp(t, T.JUMP, mi.spring), d2A = at(t, T.JUMP, mi.fadeMs, EASE.out);
  const pR2 = sp(t, T.REM2, KIT.cardIn.spring), r2A = at(t, T.REM2, KIT.cardIn.fadeMs, EASE.out);
  const hB: Record<KB, number> = {
    d1: 30, r1: NAME_H + remHeight(t, g1, S1), q2: q2H, a2: NAME_H + boxH, d2: 30, r2: NAME_H + remHeight(t, g2, S2),
  };
  const top = stack(hB, { d1: 1, r1: pR1, q2: pQ2, a2: pA2, d2: pD2, r2: pR2 });

  // highlights
  const hl1 = at(t, T.HL1, 700, EASE.inOut);
  const hl2 = at(t, T.HL2, 600, EASE.inOut), hl2A = 1 - at(t, T.Q2 + 300, KIT.highlight.outMs, EASE.std);
  const hl3 = at(t, T.HL3, 800, EASE.inOut), hl3A = 1 - at(t, T.JUMP, KIT.highlight.outMs, EASE.std);
  const hl4 = at(t, T.HL4, 800, EASE.inOut);

  const sa = softA(t), sr = softR(t);
  const fs = (f: number) => defocus(f, cam.z);
  const blkA = (topY: number, extra?: CSSProperties): CSSProperties => ({ position: "absolute", left: PADX, top: 0, width: COL, transform: `translateY(${topY}px)`, ...extra });
  const blkB = (k: KB, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${top[k]}px)${more ? " " + more : ""}`,
  });
  const rise = (p: number, dy: number, s0: number = mi.scaleFrom) => `translateY(${dy * (1 - p)}px) scale(${mix(s0, 1, p)})`;

  // cursor: to Later, press; a short hop to "In 1 hour", press; leave
  const cur = cursorAt(t, { x: g.laterC.x + 160, y: g.laterC.y + 66 }, [
    { at: T.CUR_GO, dur: 650, to: g.laterC },
    { at: T.CUR_GO2, dur: 550, to: g.hourC },
  ]);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.HOUR + 420, 200, EASE.std));

  // the corner chip: the day and the time; "sped up" after each jump; on the wide shots only (zoomed in it would sit
  // on the window)
  const chip = Math.min(
    at(t, 150, 300, EASE.decel),
    1 - at(t, T.CAM_RB, 250, EASE.std) + at(t, T.CAM_W + 500, 300, EASE.out),
    1 - at(t, T.CAM_R, 250, EASE.std) + at(t, T.CAM_W2 + 500, 300, EASE.out),
  );
  const fast = at(t, T.FADE + 350, 250, EASE.out) * (1 - at(t, T.CAM_R, 200, EASE.std)) + at(t, T.JUMP + 350, 250, EASE.out);
  // the jump to Monday: a big day card in the middle of the frame, then it leaves the corner chip to say it
  const dayIn = at(t, T.JUMP, 260, EASE.out) * (1 - at(t, T.REM2 - 250, 250, EASE.std));

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* one window shell; the two screens fade through on top of it (each layer isolated) */}
          <div className="st-abs" style={{ isolation: "isolate" }}><AppWindow title="" tabs={[]} win={WIN2} composer={<div />}>{null}</AppWindow></div>

          {aOp > 0 && (
            <div className="w2-ns st-abs" style={{ opacity: aOp, isolation: "isolate" }}>
              <AppWindow team="Sales" title="Big accounts" tabs={["Posts", "Files"]} win={WIN2} z={cam.z} chrome={sa} composer={<Composer text="Start a post" />}>
                <div style={blkA(g.d0Top, fs(sa))}><DayLine>Today</DayLine></div>
                <div style={blkA(g.reqTop)}><Msg who="R" name="Rachitaa · 16:40"><Bubble><Mention /> remind me tomorrow at 9 to {HANNAH}</Bubble></Msg></div>
                <div style={blkA(g.repTop)}>
                  <Msg who="M" name="Max · 16:40"><MaxBubble><AnswerContent>{read1(hl1)}</AnswerContent></MaxBubble></Msg>
                </div>
              </AppWindow>
            </div>
          )}

          {bIn > 0 && (
            <div className="w2-ns w2-chat st-abs" style={{ opacity: bIn, isolation: "isolate" }}>
              <AppWindow title="Max" tabs={["Chat", "Files"]} win={WIN2} z={cam.z} chrome={sr} composer={<Composer text="Type a message" />}>
                <div className="st-abs" style={{ width: FEED.w, height: FEED.h, transform: bScale !== 1 ? `scale(${bScale})` : undefined,
                  transformOrigin: `${FEED.w / 2}px ${FEED.h * 0.7}px` }}>
                  <div style={blkB("d1", fs(sr))}>
                    <DayLine><Swap t={t} items={[{ at: -1, node: <>Today</> }, { at: T.JUMP, node: <>Thursday</> }]} /></DayLine>
                  </div>
                  {t >= T.REM_IN && (
                    <div style={blkB("r1", { opacity: r1A, transformOrigin: "0 100%" }, rise(pR1, KIT.cardIn.dy, KIT.cardIn.scaleFrom))}>
                      <Msg who="M" name="Max · 09:00">
                        <div style={{ paddingTop: 4 }}>
                          <ReminderCard t={t} width={CARD_W} title={rem(HANNAH)} moved={moved(hl2, hl2A)} g={g1} s={S1} />
                        </div>
                      </Msg>
                    </div>
                  )}
                  {t >= T.Q2 && (
                    <div style={blkB("q2", { opacity: q2A, transformOrigin: "100% 100%" }, rise(pQ2, 16))}>
                      <OwnMsg time="09:01">{Q2}</OwnMsg>
                    </div>
                  )}
                  {t >= T.DOTS && (
                    <div style={blkB("a2", { opacity: a2A, transformOrigin: "0 100%" }, rise(pA2, mi.dy))}>
                      <Msg who="M" name="Max · 09:01">
                        <MaxBubble w={boxW} h={boxH}>
                          {dotsA > 0 && <TypingDots t={t} style={{ opacity: dotsA }} />}
                          {txtA > 0 && (
                            <div className="w2-ans" style={{ position: "absolute", left: 0, top: 0, width: ans2.w }}>
                              <AnswerContent textStyle={{ opacity: txtA, transform: `translateY(${4 * (1 - txtA)}px)` }}
                                aiStyle={{ opacity: aiA, transform: `translateY(${4 * (1 - aiA)}px)` }}>
                                {read2(hl3, hl3A)}
                              </AnswerContent>
                            </div>
                          )}
                        </MaxBubble>
                      </Msg>
                    </div>
                  )}
                  {t >= T.JUMP && <div style={blkB("d2", { opacity: d2A })}><DayLine>Today</DayLine></div>}
                  {t >= T.REM2 && (
                    <div style={blkB("r2", { opacity: r2A, transformOrigin: "0 100%" }, rise(pR2, KIT.cardIn.dy, KIT.cardIn.scaleFrom))}>
                      <Msg who="M" name="Max · 09:00">
                        <div style={{ paddingTop: 4 }}>
                          <ReminderCard t={t} width={CARD_W} title={rem(SALES)} small={[repeats(hl4)]} g={g2} s={S2} />
                        </div>
                      </Msg>
                    </div>
                  )}
                </div>
              </AppWindow>
            </div>
          )}

          <Cursor p={cur} t={t} pressAt={[T.LATER, T.HOUR]} opacity={curA} />
        </Camera>

        {/* the small logo, top left of the frame (top right is the voice label's), held on the stage: the zoomed shots
            keep the window's left edge right of it */}
        <Logo x={12} y={14} track="follow" />
        {chip > 0 && (
          <p className="st-when w2-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>
            <Swap t={t} items={[
              { at: -1, node: <>Wed 9 Dec, 16:40</> },
              { at: T.FADE + 150, node: <>Thu 10 Dec, 09:00</> },
              { at: T.Q2, node: <>Thu 10 Dec, 09:01</> },
              { at: T.JUMP, node: <>Mon 14 Dec, 09:00</> },
            ]} />
            {fast > 0 && (
              <span className="w2-fast" style={{ opacity: Math.min(1, fast) }}>
                <svg width="13" height="9" viewBox="0 0 13 9" aria-hidden="true"><path d="M0 0 L6 4.5 L0 9 Z M6.5 0 L12.5 4.5 L6.5 9 Z" fill="currentColor" /></svg>
                sped up
              </span>
            )}
          </p>
        )}
      </div>

      {/* the jump to Monday, said big (seventh review: the corner chip alone was too small to notice) */}
      {dayIn > 0 && <div className="st-abs" style={{ width: stage.uw, height: stage.uh, zIndex: 22, background: `rgb(20 22 27 / ${0.42 * dayIn})` }} />}
      {dayIn > 0 && (
        <div className="w2-day" style={{ opacity: dayIn, transform: `translate(-50%, -50%) scale(${mix(0.94, 1, dayIn)})` }}>
          <b>Mon 14 Dec, 09:00</b>
          <span className="w2-fast">
            <svg width="16" height="11" viewBox="0 0 13 9" aria-hidden="true"><path d="M0 0 L6 4.5 L0 9 Z M6.5 0 L12.5 4.5 L6.5 9 Z" fill="currentColor" /></svg>
            sped up
          </span>
        </div>
      )}
      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="follow" line="Just ask. He'll remember." />
      <VoiceNote stage={stage} />

      {/* layout probe: the blocks in their states, measured once */}
      <div ref={m.root} className="st-probe w2-chat" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("req")} style={{ width: COL }}><Msg who="R" name="Rachitaa · 16:40"><Bubble><Mention /> remind me tomorrow at 9 to {HANNAH}</Bubble></Msg></div>
        <div ref={m.mark("rep")} style={{ width: COL }}><Msg who="M" name="Max · 16:40"><MaxBubble><AnswerContent>{read1()}</AnswerContent></MaxBubble></Msg></div>
        <div ref={m.mark("q2")} style={{ width: COL }}><OwnMsg time="09:01">{Q2}</OwnMsg></div>
        <div ref={m.mark("ans2")} className="w2-ans" style={{ display: "inline-block", maxWidth: ANS_MAX }}><AnswerContent>{read2()}</AnswerContent></div>
        <div style={{ width: CARD_W }}>
          <ReminderProbe width={CARD_W} title={rem(HANNAH)} moved={moved()} cardRef={m.mark("r1_card")} mk={(k) => m.mark(`r1_${k}`)} />
        </div>
        <div style={{ width: CARD_W }}>
          <ReminderProbe width={CARD_W} title={rem(SALES)} small={[repeats()]} moved={moved()} mk={(k) => m.mark(`r2_${k}`)} />
        </div>
      </div>
    </>
  );
}

export const W2: ClipDef = {
  id: "W2",
  title: "Reminders, with Later",
  track: "follow",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Her request and Max's read-back" },
    { at: T.CAM_RB, name: "Camera: the pair" },
    { at: T.HL1, name: "Sweep: Tomorrow 09:00" },
    { at: T.FADE, name: "Fade through: Thu 09:00 (sped up)" },
    { at: T.REM_IN, name: "The reminder arrives" },
    { at: T.CAM_R, name: "Camera: the reminder" },
    { at: T.LATER, name: "Later" },
    { at: T.HOUR, name: "In 1 hour" },
    { at: T.MOVED, name: "Moved to Today 10:00" },
    { at: T.Q2, name: "Her weekly request" },
    { at: T.A2, name: "Read-back: every Mon" },
    { at: T.JUMP, name: "Jump: Mon 09:00" },
    { at: T.CAM_M, name: "Slow push: Repeats every Mon" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1500, 4800, 7000, 8000, 10500, 11500, 12900, 15000, 17000, 19100, 21500, 24500],
  poster: 12900,
  Scene: W2Scene,
};
