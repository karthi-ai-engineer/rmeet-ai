// E2 · Find a time and book it · best-of · Email & calendar (scripts v4, 10-video-scripts.md).
// Rachitaa asks Max in their 1:1 chat for 30 min with Prince and Praga; Max's "Book this meeting?" card offers three
// free times on different days; one click books it; the invite sits in her calendar, "Set up with Max for Rachitaa."
// Texts: truth sheet 12 (1.6 the meeting card, §2 "Checking the calendars again…", §4 row E2) and the card code
// (max/teams/meeting_cards.py ask() / record(), max/agent/meeting_cards.py meeting_view(), booking.py invite_html()).
// Time-zone labels are left out (script note: no "times in {zone}").
//
// Voice-over (research 19) and viewer review 16 (second round): her request gets a real reading hold (the voice says
// it too) before Max's card comes; a corner chip "Wed 9 Dec, 10:11" sets today, so the card's real foot "open until
// Thu 10 Dec, 10:11" (24 h, truth 1.6) reads as tomorrow, not expired; the booking is confirmed once (the card turns
// into "✅ Meeting booked"; Max's optional reply message is left out), then the calendar proves it. The real texts
// "Deny" and "Checking the calendars again…" stay; the voice frames them calmly ("Nothing is booked until you pick
// one." / "I check once more, and it's booked.") and the check lasts only as long as that line.
//
// Beats (ms): 0 her request, read with the voice · 2300 Max's card arrives · 3900 lift.up (the card rises out of the
// window, the chat blurs) · 4650 camera to "Pick a time" · 8350 highlight sweep over the three days ("different days")
// · 9450 camera to the first time · 12250 press "Mon 14 Dec 10:00" · 12400 "Checking the calendars again…" · 14350
// "✅ Meeting booked" ("booked") · 15650 lift.settle into the chat · 16650 fade-through to her Calendar · 17250 camera
// to Monday · 19250 the event opens · 19650 highlight "Set up with Max for Rachitaa." · 21850 end card.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./E2.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, enter, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AppWindow, Bubble, DayLine, Msg, WIN, feedBox } from "../studio/ui";
import { AcCard, AcHl, AcStatus } from "../studio/ui/approval-card";
import { BookAskContent, BookDoneContent, type BookingAsk, type BookingDone } from "../studio/ui/booking-card";
import { CalendarMain, EventPeek, calGeo, evBox, type CalEvent } from "../studio/ui/calendar";
import "./E2.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  CARD_IN: 2300, LIFT: 3900, CAM_B: 4650,
  HL_D: 8350, CAM_D: 9450, HL_OFF: 9700,
  CUR_IN: 11250, CUR_GO: 11300, PRESS: 12250,
  CHECK: 12400, FEED_MOVE: 13050, BOOKED: 14350,
  SETTLE: 15650,
  FADE: 16650, CAM_G: 17250,
  CUR2_IN: 18450, CUR2_GO: 18500, CLICK: 19250, PEEK: 19330, HL_INV: 19650,
  END: 21850,
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line; the line, the call to action

// ---------------------------------------------------------------- voice-over (E2.audio.json)
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "ask", at: 300 },                        // "Rachitaa asks me to set up a meeting with Prince and Praga." (over her request)
  { id: "times", at: T.CAM_B + 950 },            // "I find three times when everyone is free, on different days." (days lit on "different")
  { id: "pick", at: T.CAM_D + 800 },             // "Nothing is booked until you pick one."  (pressed on "pick one")
  { id: "check", at: T.CHECK + 600 },            // "I check once more, and it's booked."  (✅ on "booked")
  { id: "invite", at: T.CAM_G + 900 },           // "The invites go out from your own calendar."  (the event opens, its note lit)
  { id: "end", at: T.END + KIT.endCard.sayMs },  // "Max. Your AI teammate in Teams."
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));
/** "on different days" in the times line (ms into the clip): where the second caption takes over. */
const DAYS_AT = T.HL_D - 100;

// ---------------------------------------------------------------- words (truth sheet 1.6 + script)
const REQUEST = "Set up 30 min with Prince and Praga next week about the price list";
const ASK: BookingAsk = {
  asker: "Rachitaa", who: "Rachitaa, Prince, Praga", topic: "Price list", length: "30 min", agenda: ["Price list draft"],
  slots: [
    { day: "Mon 14 Dec", time: "10:00–10:30", label: "Mon 14 Dec 10:00" },
    { day: "Wed 16 Dec", time: "11:00–11:30", label: "Wed 16 Dec 11:00" },
    { day: "Fri 18 Dec", time: "10:00–10:30", label: "Fri 18 Dec 10:00" },
  ],
  foot: "Only Rachitaa can book · open until Thu 10 Dec, 10:11",
};
const DONE: BookingDone = {
  when: "Mon 14 Dec 10:00–10:30", who: "Rachitaa, Prince, Praga", topic: "Price list",
  foot: "Booked after Rachitaa's OK, 10:12 · invites sent from Rachitaa's calendar",
};
const CHECKING = "Checking the calendars again…";

// Her calendar, week of 14 Dec (sample data in line with the world: the weekly check-in and Pricing weekly, the team
// lunch, her customer visit). The three offered times are free.
const DAYS: [string, string][] = [["14", "Monday"], ["15", "Tuesday"], ["16", "Wednesday"], ["17", "Thursday"], ["18", "Friday"]];
const EVENTS: CalEvent[] = [
  { id: "pl", title: "Price list", day: 0, start: 10, end: 10.5 },
  { id: "cv", title: "Customer visit (Kestrel Gaming Cafes)", day: 1, start: 13, end: 16, solo: true },
  { id: "lunch", title: "End-of-year team lunch", day: 2, start: 12, end: 13 },
  { id: "pw", title: "Pricing weekly", day: 2, start: 14, end: 14.5 },
  { id: "nm", title: "New model check-in", day: 3, start: 10, end: 11 },
];
const INVITE_NOTE = "Set up with Max for Rachitaa.";
/** Today in the story (the corner chip): the card's foot "open until Thu 10 Dec, 10:11" is then clearly tomorrow. */
const TODAY = "Wed 9 Dec, 10:11";

// captions: the short form of each spoken line, in with its voice
const CUES: Cue[] = [
  { text: "Rachitaa asks Max to set up a meeting.", from: 150, to: AT.times },
  { text: "Three times when everyone is free…", from: AT.times, to: DAYS_AT },
  { text: "…on different days.", from: DAYS_AT, to: AT.pick },
  { text: "Nothing is booked until you pick.", from: AT.pick, to: AT.check },
  { text: "Max checks once more, and it’s booked.", from: AT.check, to: T.FADE },   // leaves with its screen
  { text: "Invites go out from your calendar.", from: AT.invite, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
const FEED = feedBox(WIN);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = PADX + 40;
const NAME_H = 20;
const CARD_W = 452;
const GAP = 12;
const BOTTOM = FEED.h - 12;
const WIN_BOTTOM = WIN.y + WIN.h;
const MAIN = { x: WIN.x + WIN.rail, y: WIN.y, w: WIN.w - WIN.rail, h: WIN.h };   // the area right of the rail
const CAL = calGeo(MAIN.w, MAIN.h);
const PEEK_GAP = 10;
const YELLOW = "rgb(255 197 49 / 0.6)";
const RAIL_OFF = "rgb(58 59 64)";      // a rail icon on the ink rail (white 16 % over ink)

const world = (x: number, y: number) => ({ x: FEED.x + x, y: FEED.y + y });

/** While the card unfolds out of the chat: everything below `visible` is hidden, with a soft 26-unit edge. */
function fadeEdge(visible: number, on: boolean): CSSProperties {
  if (!on) return {};
  const m = `linear-gradient(#000 0, #000 ${Math.max(0, visible - 26)}px, transparent ${visible}px)`;
  return { maskImage: m, WebkitMaskImage: m };
}

interface Sizes { req: number; ask: number; chk: number; done: number }

/** Feed tops (feed-local y) before the lift: the chat as it is when Max answers (her request on top). */
function preTops(s: Sizes) {
  const d0 = 6, req = d0 + 30 + 8;
  return { d0, req, card: req + s.req + GAP };
}
/** Feed tops after the booking: bottom-anchored, the booked card is the last message (one confirmation: no reply). */
function postTops(s: Sizes) {
  const card = BOTTOM - (NAME_H + s.done);
  const req = card - GAP - s.req;
  return { d0: req - 8 - 30, req, card };
}

function E2Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const S: Sizes = {
    req: m.get("req", { x: 0, y: 0, w: COL, h: 79 }).h,
    ask: m.get("ask", { x: 0, y: 0, w: CARD_W, h: 370 }).h,
    chk: m.get("chk", { x: 0, y: 0, w: CARD_W, h: 44 }).h,
    done: m.get("done", { x: 0, y: 0, w: CARD_W, h: 150 }).h,
  };
  const pick = m.get("pick", { x: 16, y: 190, w: 70, h: 18 });
  const b0 = m.get("b0", { x: 16, y: 270, w: 122, h: 28 });
  const peekH = m.get("peek", { x: 0, y: 0, w: 296, h: 220 }).h;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const pre = preTops(S);
    const post = postTops(S);
    const onEdge = (z: number, cx: number, edge = 0.855): Cam => ({ z, cx, cy: WIN_BOTTOM - (edge * stage.uh - stage.uh / 2) / z });
    const camA = onEdge(1.05, 472);

    // the card before the lift (its box, partly under the composer) and where it floats when lifted
    const preBox: Box = { ...world(BODY_X, pre.card + NAME_H), w: CARD_W, h: S.ask };
    const preC = { x: preBox.x + CARD_W / 2, y: preBox.y + S.ask / 2 };
    const liftS = Math.min(1.12, (0.8 * stage.uh) / (S.ask * camA.z), (KIT.lift.frameWidth * stage.uw) / (CARD_W * camA.z));
    const liftC = { x: camA.cx, y: camA.cy + (0.44 - 0.5) * stage.uh / camA.z };
    const visible = FEED.y + FEED.h - preBox.y;              // how much of the card shows above the composer
    const clip0 = Math.max(0, S.ask - visible);
    /** a point of the lifted ask card (card-local) in the world */
    const L = (x: number, y: number) => ({ x: liftC.x + (x - CARD_W / 2) * liftS, y: liftC.y + (y - S.ask / 2) * liftS });
    const LB = (b: Box): Box => { const p = L(b.x, b.y); return { x: p.x, y: p.y, w: b.w * liftS, h: b.h * liftS }; };

    // B: "Pick a time" down to the card's bottom edge (list, time buttons, foot, Other time / Deny), above the caption
    const camB = frameBox(LB({ x: 0, y: pick.y - 10, w: CARD_W, h: S.ask - pick.y + 10 }), stage,
      { fill: 0.94, maxZ: 1.85, screenY: 0.43 });
    // D: closer on the first time button (it sits left of the middle; the cursor comes from the right)
    const bC = L(b0.x + b0.w / 2, b0.y + b0.h / 2);
    const zD = 2.05;
    const camD: Cam = { z: zD, cx: bC.x + 110 / zD, cy: bC.y - (0.44 - 0.5) * stage.uh / zD };
    // E: the whole floating card while it checks and books
    // (the lift's own size: the card at about two thirds of the frame width)
    const zE = Math.min(1.8, (0.68 * stage.uw) / (CARD_W * liftS));
    const camE: Cam = { z: zE, cx: liftC.x, cy: liftC.y - (0.44 - 0.5) * stage.uh / zE };
    // F: the booked card back in the chat; the window's bottom edge stays above the caption (look D)
    const colX = FEED.x + PADX + (40 + CARD_W) / 2;
    const camF = onEdge(1.24, colX + 20);

    // the calendar: Monday's event, its peek to the right; G frames the day row, the event and the peek
    const ev = evBox(CAL, EVENTS[0]);
    const evW: Box = { x: MAIN.x + ev.x, y: MAIN.y + ev.y, w: ev.w, h: ev.h };
    const peek: Box = { x: evW.x + evW.w + PEEK_GAP, y: evW.y - 30, w: 296, h: peekH };
    // (the frame's top edge sits just above the day row: the top bar is out of the shot, not cut through)
    const zG = 1.44;
    const camG: Cam = { z: zG, cx: 70 + stage.uw / 2 / zG, cy: MAIN.y + CAL.top - 2 + stage.uh / 2 / zG };
    return { pre, post, camA, camB, camD, camE, camF, camG, preC, liftS, liftC, clip0, bC, evW, peek };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots = [
    { at: T.CAM_B, cam: g.camB, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_D, cam: g.camD },
    { at: T.CHECK, cam: g.camE },
    { at: T.SETTLE, cam: g.camF, s: { vd: 0.7, bounce: 0 } },
    { at: T.CAM_G, cam: g.camG, s: { vd: 0.75, bounce: 0 } },
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));

  // ------------------------------------------------ the chat at t
  const pIn = sp(t, T.CARD_IN, KIT.cardIn.spring);
  const inA = at(t, T.CARD_IN, KIT.cardIn.fadeMs);
  const pMove = sp(t, T.FEED_MOVE, { vd: 0.7, bounce: 0 });
  const post = g.post;
  const top = {
    d0: mix(g.pre.d0, post.d0, pMove), req: mix(g.pre.req, post.req, pMove), card: mix(g.pre.card, post.card, pMove),
  };
  const blk = (y: number, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${y}px)${more ? " " + more : ""}`,
  });

  // ------------------------------------------------ the card: lift, states, settle
  const up = sp(t, T.LIFT, KIT.lift.up);
  const down = sp(t, T.SETTLE, KIT.lift.settle);
  const lift = up * (1 - down);
  const lifted = t >= T.LIFT && down < 0.999;
  const settled = t >= T.SETTLE && !lifted;
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs) * (1 - at(t, T.SETTLE, 300, EASE.std));
  const bg = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs) * (1 - at(t, T.SETTLE, 350, EASE.std));
  const rx = KIT.lift.tiltRest * lift + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up)) * (1 - down);
  // box height: ask → checking → booked (screen.morph, the box changes around its middle while it floats)
  const m1 = at(t, T.CHECK, KIT.morph.ms, EASE.decel);
  const m2 = at(t, T.BOOKED, KIT.morph.ms, EASE.decel);
  const h = mix(mix(S.ask, S.chk, m1), S.done, m2);
  // where it is: rises from the chat to the middle of the frame, later lands in its slot (which moves with the chat).
  // Placed by its top edge: on the way down the top edge reaches the slot's top quickly (landFast) and the card then
  // shrinks downwards into place, so it never hangs over Max's name line while the slower settle spring finishes.
  const landFast = sp(t, T.SETTLE, { vd: 0.38, bounce: 0 });
  const landTop = FEED.y + top.card + NAME_H;
  const cUp = { x: mix(g.preC.x, g.liftC.x, up), y: mix(g.preC.y, g.liftC.y, up) };
  const sUp = mix(1, g.liftS, up);
  const s = mix(sUp, 1, down);
  const cx = mix(cUp.x, FEED.x + BODY_X + CARD_W / 2, landFast);
  const top0 = mix(cUp.y - (h * sUp) / 2, landTop, landFast);
  // the part under the composer unfolds as the card rises (tied to the rise: its lower edge stays near the composer,
  // so the card never slides under the caption)
  const clipB = g.clip0 * Math.max(0, 1 - up * 1.08);
  // contents
  const askA = 1 - at(t, T.CHECK, 150, EASE.std);
  const chkA = at(t, T.CHECK + 140, 250, EASE.out) * (1 - at(t, T.BOOKED, 150, EASE.std));
  const dayHl = [0, 1, 2].map((i) => at(t, T.HL_D + i * 160, KIT.highlight.inMs, EASE.out) * (1 - at(t, T.HL_OFF, KIT.highlight.outMs, EASE.std)));
  const askGroups = [0, 1, 2, 3].map((i) => enter(t, T.CARD_IN + 60 + i * KIT.cardIn.staggerMs));
  const doneGroups = [0, 1, 2].map((i) => enter(t, T.BOOKED + 140 + i * KIT.cardIn.staggerMs));

  // ------------------------------------------------ the calendar
  const cover = at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);
  const calIn = at(t, T.FADE + KIT.fadeThrough.outMs, KIT.fadeThrough.inMs, EASE.out);
  const railP = at(t, T.FADE, 300, EASE.std);
  const evOn = at(t, T.CLICK, 160, EASE.out);
  const peekA = at(t, T.PEEK, KIT.menu.openMs, EASE.out);
  const hlInv = at(t, T.HL_INV, 700, EASE.inOut);

  // ------------------------------------------------ cursors
  const cur1 = cursorAt(t, { x: g.bC.x + 120, y: g.bC.y + 70 }, [{ at: T.CUR_GO, dur: 600, to: { x: g.bC.x + 4, y: g.bC.y + 3 } }]);
  const cur1A = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 320, 200, EASE.std));
  const evC = { x: g.evW.x + g.evW.w * 0.42, y: g.evW.y + g.evW.h * 0.55 };
  const cur2 = cursorAt(t, { x: evC.x + 14, y: evC.y + 120 }, [
    { at: T.CUR2_GO, dur: 600, to: evC },
    { at: T.CLICK + 260, dur: 500, to: { x: evC.x - 6, y: evC.y + 110 } },
  ]);
  const cur2A = at(t, T.CUR2_IN, KIT.cursor.fadeMs) * (1 - at(t, T.CLICK + 420, 250, EASE.std));

  // the corner chip sets today (so "open until Thu 10 Dec" reads as tomorrow), right of the logo; it leaves as the
  // camera goes to the time
  // the date chip shows on the wide shots only: zoomed in it would sit on the card text (third review)
  const chip = at(t, 150, 300, EASE.decel) * (1 - at(t, T.CAM_B - 200, 250, EASE.std));

  const askCard = (style?: CSSProperties) => (
    <div style={{ position: "absolute", left: 0, top: 0, width: CARD_W, ...style }}>
      <BookAskContent t={t} d={ASK} groups={t < T.LIFT ? askGroups : []} dayHl={dayHl} pressAt={{ 0: T.PRESS }} />
    </div>
  );

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* app layer: blurred and pushed back while the card floats */}
          <div className="st-abs" style={{
            width: stage.uw, height: stage.uh,
            filter: bg > 0.001 ? `blur(${(KIT.lift.bgBlurPx * bg) / cam.z}px)` : undefined,
            transform: bg > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * bg})` : undefined,
            transformOrigin: `${g.liftC.x}px ${g.liftC.y}px`,
          }}>
            <AppWindow title="Max" tabs={["Chat", "Files"]} z={cam.z}
              composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
              {cover < 1 && (
                <>
                  <div style={blk(top.d0)}><DayLine>Today</DayLine></div>
                  <div style={blk(top.req)}><Msg who="R" name="Rachitaa · 10:11"><Bubble>{REQUEST}</Bubble></Msg></div>
                  {t >= T.CARD_IN && (
                    <div style={blk(top.card, { opacity: inA, transformOrigin: "0 0" },
                      `translateY(${KIT.cardIn.dy * (1 - pIn)}px) scale(${mix(KIT.cardIn.scaleFrom, 1, pIn)})`)}>
                      <Msg who="M" name="Max · 10:11">
                        <div style={{ position: "relative", marginTop: 4, width: CARD_W, height: settled ? S.done : S.ask }}>
                          {t < T.LIFT && <AcCard style={{ position: "absolute", inset: 0, overflow: "hidden" }}>{askCard()}</AcCard>}
                          {settled && <AcCard style={{ position: "absolute", inset: 0 }}><BookDoneContent t={t} d={DONE} /></AcCard>}
                        </div>
                      </Msg>
                    </div>
                  )}
                </>
              )}
            </AppWindow>

            {/* fade-through to the Calendar: the chat fades to white, the calendar comes in from 0.92 */}
            {cover > 0 && (
              <>
                <div className="e2-cover" style={{ left: MAIN.x, top: MAIN.y, width: MAIN.w, height: MAIN.h, opacity: cover }} />
                {calIn > 0 && (
                  <div className="e2-calclip" style={{ left: MAIN.x, top: MAIN.y, width: MAIN.w, height: MAIN.h }}>
                    <CalendarMain g={CAL} month="December 2026" days={DAYS} events={EVENTS} active="pl" activeP={evOn}
                      style={{ opacity: calIn, transform: `scale(${mix(KIT.fadeThrough.scaleFrom, 1, calIn)})`, transformOrigin: "50% 50%" }} />
                  </div>
                )}
                {/* the rail: Chat goes off, Calendar comes on */}
                <span className="e2-rail" style={{ left: WIN.x + 17, top: WIN.y + 20 + 38, background: railP < 1 ? "var(--orange)" : RAIL_OFF }}>
                  <span className="e2-rail" style={{ left: 0, top: 0, background: RAIL_OFF, opacity: railP }} />
                </span>
                <span className="e2-rail" style={{ left: WIN.x + 17, top: WIN.y + 20 + 38 * 3, background: RAIL_OFF }}>
                  <span className="e2-rail" style={{ left: 0, top: 0, background: "var(--orange)", opacity: railP }} />
                </span>
              </>
            )}
            {peekA > 0 && (
              <EventPeek title="Price list" when="Mon 14 Dec · 10:00–10:30" people={["R", "P", "G"]} agenda={["Price list draft"]}
                note={<AcHl p={hlInv} color={YELLOW}>{INVITE_NOTE}</AcHl>}
                style={{ left: 0, top: 0, opacity: peekA, zIndex: 4, transformOrigin: "0 22px",
                  transform: `translate(${g.peek.x}px, ${g.peek.y}px) scale(${mix(KIT.menu.scaleFrom, 1, peekA)})` }} />
            )}
            <Logo x={24} y={23} track="mail" />
          </div>

          {/* dim behind the floating card */}
          {bg > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * bg }} />}

          {/* the card: rises out of the chat, checks, books, lands back in the chat */}
          {lifted && (
            <div className="st-abs" style={{
              width: CARD_W, height: h, zIndex: 5, transformOrigin: "50% 0",
              transform: `translate(${cx - CARD_W / 2}px, ${top0}px) scale(${s})`,
            }}>
              <div style={{ position: "absolute", inset: 0, transformOrigin: "50% 100%", transform: `perspective(${KIT.lift.perspective}px) rotateX(${rx}deg)` }}>
                <div className="st-lift-shadow" style={{ opacity: shadowA * (1 - clipB / Math.max(1, g.clip0)), bottom: "auto", height: h - clipB }} />
                <AcCard style={{ position: "absolute", inset: 0, overflow: "hidden", ...fadeEdge(h - clipB, clipB > 0.05) }}>
                  {askA > 0 && askCard({ top: (h - S.ask) / 2, opacity: askA, filter: askA < 1 ? `blur(${2 * (1 - askA)}px)` : undefined })}
                  {chkA > 0 && <div style={{ position: "absolute", inset: 0, opacity: chkA }}><AcStatus>{CHECKING}</AcStatus></div>}
                  {t >= T.BOOKED && (
                    <div style={{ position: "absolute", left: 0, top: (h - S.done) / 2, width: CARD_W }}>
                      <BookDoneContent t={t} d={DONE} tickAt={T.BOOKED + 160} groups={doneGroups} />
                    </div>
                  )}
                </AcCard>
              </div>
            </div>
          )}

          <Cursor p={cur1} t={t} pressAt={[T.PRESS]} opacity={cur1A} />
          <Cursor p={cur2} t={t} pressAt={[T.CLICK]} opacity={cur2A} />
        </Camera>
        {chip > 0 && <p className="st-when" style={{ left: 88, opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>{TODAY}</p>}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="mail" line="No more back-and-forth to find a time." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: every block in its final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("req")} style={{ width: COL }}><Msg who="R" name="Rachitaa · 10:11"><Bubble>{REQUEST}</Bubble></Msg></div>
        <div style={{ width: CARD_W }}>
          <AcCard innerRef={m.mark("ask")}>
            <BookAskContent t={0} d={ASK} pickRef={m.mark("pick")}
              slotRef={(i) => (i === 0 ? m.mark("b0") : undefined)} />
          </AcCard>
        </div>
        <div style={{ width: CARD_W }}><AcCard innerRef={m.mark("chk")} style={{ height: 46 }}><AcStatus>{CHECKING}</AcStatus></AcCard></div>
        <div style={{ width: CARD_W }}><AcCard innerRef={m.mark("done")}><BookDoneContent t={0} d={DONE} /></AcCard></div>
        <div style={{ width: 296 }}>
          <EventPeek innerRef={m.mark("peek")} title="Price list" when="Mon 14 Dec · 10:00–10:30"
            people={["R", "P", "G"]} agenda={["Price list draft"]} note={INVITE_NOTE} style={{ position: "relative" }} />
        </div>
      </div>
    </>
  );
}

export const E2: ClipDef = {
  id: "E2",
  title: "Find a time and book it",
  track: "mail",
  formats: ["16x9"],
  duration: DURATION,
  beats: [
    { at: 0, name: "Her request (read with the voice)" },
    { at: T.CARD_IN, name: "The Book card arrives" },
    { at: T.LIFT, name: "Lift" },
    { at: T.CAM_B, name: "Camera: Pick a time" },
    { at: T.HL_D, name: "Different days" },
    { at: T.CAM_D, name: "Camera: first time" },
    { at: T.PRESS, name: "Press Mon 14 Dec 10:00" },
    { at: T.CHECK, name: "Checking the calendars again…" },
    { at: T.BOOKED, name: "Meeting booked" },
    { at: T.SETTLE, name: "Settle into the chat" },
    { at: T.FADE, name: "Fade-through: Calendar" },
    { at: T.CAM_G, name: "Camera: Monday" },
    { at: T.PEEK, name: "Event opens" },
    { at: T.HL_INV, name: "Highlight: Set up with Max" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1500, 3000, 5000, 8600, 10600, 12500, 13300, 14900, 17000, 19900, 23800],
  poster: 8600,
  audio: cuesOf(V, LINES),
  Scene: E2Scene,
};
