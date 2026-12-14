// C12 · Too much to read? "Catch me up" · library · Answers with sources (scripts v4, 10-video-scripts.md).
// A channel full of new posts: Rachitaa asks Max in their 1:1 chat to catch her up; he gives the main points, each
// with its source marker.
//
// Texts: truth sheet 12 (1.1 answer + popover, 1.2 Working card, §2 "list_recent", §4 row C12), checked against the
// code: max/agent/skills/answer.md ("catch me up on X": list_recent(place=X, since=…), every page, then summarise the
// main points; not search), max/agent/tools.py list_recent() (ONE source for the whole window: title "{place}, messages
// {since %d %b}–{until %d %b}", quote = the window's first message line "{name} ({%a %d %b %H:%M}): {text}", chips
// [place, day of that message], Open = Teams' link to it; 50 messages a page), max/agent/service.py doing_text()
// ("reading recent messages…", the first tool call = "Step 1 of about 8"), working_card_after_s = 5 in a 1:1
// (limits.toml), typing first (_keep_typing), max/teams/answer.py (title ≤ 80, quote ≤ 160, chips ≤ 28),
// max/agent/prompts/max.md (summary = bullets, first names, bold only the key number / date, year only if not this year,
// a source id after every fact). Story day Wed 9 Dec 2026 (scripts); "since last week" = since Mon 30 Nov (skill:
// "last week" = last Mon-Fri), so the source reads "Product Planning > New models, messages 30 Nov–09 Dec" and its quote
// is the window's first message (Sven, Mon 30 Nov 08:45, world/messages/generated.yaml). The hook's posts are the
// channel's real messages of that week (world/messages: samples + generated), the answer's points e105, e107, e111.
//
// Changes from the script (the truth sheet and the code win):
// - One source, not three: list_recent gives the whole window one source id, so every point ends with [1]. The
//   popover is NOT opened: its quote is always the window's first message (Sven's, about the web shop), whatever point
//   [1] is opened from, so it contradicts the point (sixth and seventh reviews; even soft it was readable, and the quote
//   sits between the title and the chips, so no crop keeps one without the other). Never a made-up quote. Instead the
//   three [1]s light up together on "all from that channel's messages." (one source for the whole window, as the
//   product does; eighth review: not "each with its source"). Product note: a catch-up's source quotes the window's
//   first message, not the message behind a point.
// - Point 3 says "about 6 weeks of sales" (Kenji's post: sell-through about 6 weeks).
// - "Step 1 of about 8" (list_recent is the run's first tool call), not "Step 2".
// - Point 1 says what Prince's post says: "the GPU samples slipped a week" (not "a supplier was a week late");
//   "Wed 27 Jan 2027" with its year (prompt: year when not this year).
// - The hook is a flick through the real week of posts that starts and ends readable (no long unreadable scroll), and
//   the scroll gets the renderer's motion blur.
// - The wait is shown with a corner chip "Wed 9 Dec, 10:30 · sped up" (the card really comes after 5 s).
//
// Narration (research 19; Max, first person; tools/make_voice.py, C12.audio.json). Start
// times are the AT constants below; captions are already the short forms and start with them:
//   AT.hook   "Too much to scroll through?"                 (over the flick through the week of posts)
//   AT.ask    "Just ask me to catch you up."                (her request, the typing dots, the Working card)
//   AT.points "I give you the main points,"                  (the answer has just landed; the camera is still)
//   AT.src    "all from that channel's messages."            (T.SRC; the [1]s light up together at T.HOT)
//   The end card is silent (Karthi, 10 Dec 2026).
// Silence while the viewer reads the answer (≈8.1-8.6 s) and on the lit [1]s (≈10.0-11.3 s).
//
// Beats (ms): 0 the channel, readable · 650 the flick through the week starts · 2450 it settles · 2600 fade-through to
// her 1:1 chat with Max (request sent 10:30) · 3150 typing dots · 3950 "sped up" · 4150 the dots grow into the Working
// card "reading recent messages…" · 5350 camera to the request + the answer's place · 6300 the card turns into the
// answer (3 points, each [1]) · 9200 cursor to the second point's [1] · 9850 click, the popover opens · 10310 it lifts
// (as C1: the chat behind softly blurred and dimmed) · 10750 marker on "messages 30 Nov–09 Dec" · 13100 end card.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, toWorld, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C12.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, minJerk, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { Cite, DayLine, Msg, WorkingCard, defocus, feedBox, type WorkStep } from "../studio/ui";
import { OwnMsg, TypingDots } from "../studio/ui/dm";
import { C12Screen, C12Shell, CatchUpAnswer, CatchUpPopover, Post, type CatchUpSource } from "../studio/ui/c12-catchup";
import "./C12.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  SCROLL: 650,        // the flick through the week starts (the channel has been readable since 0)
  SCROLL_END: 2450,   // ... and settles
  SWAP: 2600,         // screen.fadeThrough to her 1:1 chat with Max: out 150 ms, in 300 ms
  DOTS: 3150,         // Max's typing dots (message.in)
  SPED: 3950,         // the corner chip says "sped up" (in a 1:1 the Working card comes after 5 s)
  CARD: 4150,         // the dots grow into the Working card: "reading recent messages…", Step 1 of about 8
  CAM_C: 5350,        // camera to her request + the answer's place (settles ≈ 6150)
  ANSWER: 6300,       // the card turns into the answer (the same message)
  SRC: 8650,          // line 4 / caption 4: "all from that channel's messages."
  HOT: 9250,          // the three [1]s light up together (≈ "that channel's"): one source for the whole window
  END: 11800,
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- narration starts (see the header); captions start with them
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "hook", at: 300 },                    // "Too much to scroll through?"  (the flick through the week)
  { id: "ask", at: T.DOTS + 150 },            // "Just ask me to catch you up."  (dots, Working card)
  { id: "points", at: T.ANSWER + 350 },       // "I give you the main points,"  (the answer has landed)
  { id: "src", at: T.SRC },                   // "all from that channel's messages."  (the [1]s light up together)
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (truth sheet + code + world)
const TODAY = "Wed 9 Dec, 10:30";
const REQUEST = "Catch me up on New models since last week";
const STEPS: WorkStep[] = [{ at: T.CARD, doing: "reading recent messages…", n: 1 }];
/** The answer (expected, AI words): one point per bullet, each with the one source id list_recent gave. */
const pointsOf = (cite: (k: number) => ReactNode): ReactNode[] => [
  <>The launch moved from Wed 20 Jan to <b>Wed 27 Jan 2027</b>: the GPU samples slipped a week (Prince) {cite(0)}</>,
  <>Prince updated the launch deck (v2) with the new date {cite(1)}</>,
  <>Kenji: stock plan done, <b>640</b> Raptor X7 left, about 6 weeks of sales {cite(2)}</>,
];
const SRC_PLACE = "Product Planning > New models";
const SRC_SPAN = "messages 30 Nov–09 Dec";
const sourceOf = (mark: number): CatchUpSource => ({
  n: 1, icon: "💬",
  title: <>{SRC_PLACE}, <span className="c12-mark" style={{ backgroundSize: `${(mark * 100).toFixed(3)}% 100%` }}>{SRC_SPAN}</span></>,
  quote: "Sven Lund (Mon 30 Nov 08:45): Working on the visuals for the web shop refresh.",
  chips: [SRC_PLACE, "Mon 30 Nov 2026"],
  open: true,
});

// captions: the short form of each narration line ("I" in the voice, "Max" in the caption)
const CUES: Cue[] = [
  { text: "Too much to scroll through?", from: 200, to: T.SWAP },   // leaves with the channel (ninth review)
  { text: "Ask Max to catch you up.", from: AT.ask, to: AT.points },
  { text: "Max gives you the main points…", from: AT.points, to: AT.src },
  { text: "…all from that channel’s messages.", from: AT.src, to: T.END },
];

// ---------------------------------------------------------------- the channel's week (world/messages, real texts)
const WHO: Record<string, { l: string; c: string; name: string }> = {
  rachitaa: { l: "R", c: "var(--t-memory)", name: "Rachitaa" },
  prince: { l: "P", c: "var(--t-follow)", name: "Prince" },
  karthi: { l: "K", c: "var(--t-answers)", name: "Karthi" },
  kenji: { l: "K", c: "#0e7c86", name: "Kenji Mori" },
  aiko: { l: "A", c: "#7c3aed", name: "Aiko Tanaka" },
  sven: { l: "S", c: "#a16207", name: "Sven Lund" },
  lena: { l: "L", c: "#4d7c0f", name: "Lena Fischer" },
};
type Row = { day: string } | { by: string; at: string; text: string };
const WEEK: Row[] = [
  { day: "Tue 1 Dec 2026" },
  { by: "kenji", at: "09:15", text: "Adjusting the production capacity blocks in Production schedule.xlsx because of the GPU delay." },
  { by: "aiko", at: "10:05", text: "Re-running noise levels on the fans now that the cooling configuration changed." },
  { by: "lena", at: "11:20", text: "Checking if those revised component quotes match the latest Production schedule.xlsx figures." },
  { by: "rachitaa", at: "13:40", text: "Northwind Systems is asking for more clarity on the Raptor X9 availability, drafting the email now." },
  { by: "karthi", at: "15:30", text: "Verifying that the lab scripts handle the new test parameters for the Raptor X9 correctly." },
  { by: "prince", at: "16:45", text: "I updated the launch deck (v2) with the new date. The old version is still in the file history." },
  { day: "Wed 2 Dec 2026" },
  { by: "prince", at: "09:00", text: "Going through Launch tasks.xlsx to re-map the critical path for the team." },
  { by: "aiko", at: "10:20", text: "The thermals are looking stable in the latest run, reviewing Thermal test results.pptx for any discrepancies." },
  { by: "kenji", at: "11:45", text: "I'm checking the lead times for chassis parts against the updated timeline." },
  { by: "rachitaa", at: "13:10", text: "Northwind Systems liked the demo photos, but they want another look at the spec sheet." },
  { by: "kenji", at: "15:30", text: "For the launch event setup: the stage tech is Karthi's, so ask him about cables and screens." },
  { day: "Thu 3 Dec 2026" },
  { by: "sven", at: "09:30", text: "Working on the copy for the landing page, making sure the Raptor X9 benefits are front and center." },
  { by: "karthi", at: "10:45", text: "Tweaking the data visualization dashboard for the Raptor X9 performance metrics." },
  { by: "aiko", at: "13:20", text: "Starting the second batch of stability checks on the current prototype units." },
  { day: "Fri 4 Dec 2026" },
  { by: "lena", at: "09:40", text: "I'm reconciling the latest vendor invoices with the projected spend on the Raptor X9." },
  { by: "rachitaa", at: "11:00", text: "Refining the sales deck for the next round of meetings with regional partners." },
  { by: "sven", at: "13:30", text: "Updating the promo timeline to ensure our social media team has the right assets." },
  { by: "karthi", at: "14:50", text: "Checking the automated logs to ensure the test rig isn't dropping packets during high load." },
  { day: "Mon 7 Dec 2026" },
  { by: "aiko", at: "09:20", text: "Finalizing the documentation of the thermal throttling behavior under heavy stress." },
  { by: "kenji", at: "10:35", text: "Syncing with the floor leads about the parts arriving for the Raptor X9 initial run." },
  { by: "lena", at: "12:10", text: "Checking if any procurement items were missed in the last audit of Launch checklist.docx." },
  { by: "prince", at: "14:00", text: "Let's review the Whiteboard launch timeline.jpg to see if our internal progress is holding up." },
  { by: "rachitaa", at: "15:20", text: "Looks like we're still on track, updating the status reports for our stakeholders." },
  { by: "sven", at: "16:45", text: "Looks good, I'm adjusting the web shop banner placement now." },
  { day: "Tue 8 Dec 2026" },
  { by: "kenji", at: "15:02", text: "Stock plan done ✅ 640 Raptor X7 left in the warehouse, sell-through about 6 weeks at the current rate. Stock plan.xlsx has the details." },
  { by: "sven", at: "15:20", text: "Good timing, that lines up with the launch campaign." },
  { day: "Today" },
  { by: "aiko", at: "09:15", text: "Starting the final burn-in tests on the Raptor X9 units. Checking if the airflow stays consistent under load." },
  { by: "kenji", at: "10:05", text: "The assembly team is reviewing the components against the latest Production schedule.xlsx to prep the line." },
];

// ---------------------------------------------------------------- layout (units)
// Look D's window, a little smaller than WIN so the whole window sits below the "Computer-generated voice" label and
// above the caption in the opening shot.
const WIN12 = { x: 130, y: 40, w: 700, h: 390, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN12);
const PADX = 22;                 // feed side padding
const COL = FEED.w - PADX * 2;   // content column
const BODY_X = 40;               // Max's message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + bubble margin 4
const CARD_W = 480;              // Max's message box (Working card and answer: the same message)
const DOTS = { w: 64, h: 36 };   // the typing bubble
const GAP = 12;
const BOTTOM = FEED.h - 12;
const POP_W = 392;               // the popover (popover.tsx draws 372; these chips and Open need 392)
const SCROLL_D = 1100;           // how far the flick goes back through the week (units)
// The opening view sits a little above the newest post, so Kenji's "640 Raptor X7 left" post (Tue 8 Dec) is whole on
// screen before the flick: point 3 of the answer comes from it (ninth review: "every post I saw said X9").
const OPEN_Y = 84;

const scrollY = (t: number) => OPEN_Y + SCROLL_D * minJerk((t - T.SCROLL) / (T.SCROLL_END - T.SCROLL));

type K = "d0" | "req" | "slot";
const ORDER: K[] = ["d0", "req", "slot"];

/** Feed-local tops (bottom-anchored, as a chat sits at its newest message), given the new message's presence (0..1,
 *  it rises in from below) and its box height. */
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

const world = (x: number, y: number) => ({ x: FEED.x + x, y: FEED.y + y });

/** The week of posts as one column (laid out once; only its transform moves). */
function Week() {
  return (
    <div className="c12-week">
      {WEEK.map((r, i) => "day" in r
        ? <DayLine key={i}>{r.day}</DayLine>
        : <Post key={i} letter={WHO[r.by].l} color={WHO[r.by].c} name={`${WHO[r.by].name} · ${r.at}`}>{r.text}</Post>)}
    </div>
  );
}

// ---------------------------------------------------------------- the scene
function C12Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const H: Record<K, number> = { d0: 30, req: m.get("req", { x: 0, y: 0, w: COL, h: 58 }).h, slot: 0 };
  const workH = m.get("work", { x: 0, y: 0, w: CARD_W, h: 64 }).h;
  const ansH = m.get("ans", { x: 0, y: 0, w: CARD_W, h: 160 }).h;
  const cite = m.get("cite", { x: 380, y: 60, w: 18, h: 18 });
  const popH = m.get("pop", { x: 0, y: 0, w: POP_W, h: 170 }).h;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const topF = stack(H, 1, ansH);
    const ansF: Box = { ...world(PADX + BODY_X, topF.slot + NAME_H), w: CARD_W, h: ansH };
    // the conversation: her request (with its time line) down to the answer's foot, avatar to bubble edge
    const talk: Box = { ...world(PADX, topF.req), w: COL, h: topF.slot + NAME_H + ansH - topF.req };
    // [1] of the second point: the popover opens above it, [1] under its right part (so it stays over the answer,
    // away from the voice label)
    const marker = { x: ansF.x + cite.x + cite.w / 2, y: ansF.y + cite.y + cite.h / 2 };
    const popLeft = clamp(FEED.x + 8, FEED.x + FEED.w - POP_W - 8, marker.x - POP_W + 44);
    const pop: Box = { x: popLeft, y: marker.y - cite.h / 2 - 8 - popH, w: POP_W, h: popH };

    /** a camera at zoom z, centred on the window, whose frame shows the window's bottom edge at `edge` of the stage
     *  height, so the caption sits on the track colour below the window (look D, as C14) */
    const onEdge = (z: number, edge = 0.852): Cam => ({ z, cx: WIN12.x + WIN12.w / 2, cy: WIN12.y + WIN12.h - (edge * stage.uh - stage.uh / 2) / z });
    /** a camera that fits `b` into the free band of the frame: below the "Computer-generated voice" label (top right)
     *  and above the caption, as close as `maxZ` allows */
    const BAND = { top: 50, bottom: 452, side: 54 };
    const fit = (b: Box, maxZ: number): Cam => {
      const z = Math.min(maxZ, (stage.uw - 2 * BAND.side) / b.w, (BAND.bottom - BAND.top) / b.h);
      return { z, cx: b.x + b.w / 2, cy: b.y + b.h / 2 + (stage.uh / 2 - (BAND.top + BAND.bottom) / 2) / z };
    };
    // A: the whole window (channel, then the chat), readable; its top right corner stays clear of the voice label
    const camA = onEdge(1.08);
    // C: her request and Max's answer (the Working card's place first), close. The frame's left edge sits on the
    // feed's left edge (no sliver of the rail), its top edge just under the top bar (no sliver of it): the
    // conversation stays in the free band, the window's right edge shows on the track colour.
    const zC = Math.min(1.5, (BAND.bottom - BAND.top) / talk.h);
    const fC = fit(talk, zC);
    const camC: Cam = { z: zC, cx: Math.max(fC.cx, FEED.x + 2 + stage.uw / 2 / zC), cy: Math.max(fC.cy, FEED.y + 2 + stage.uh / 2 / zC) };
    const logo = toWorld(camA, { x: 24, y: 9 }, stage);

    // the lift (as C1): the popover rises to ~64 % of the frame width, to the middle of the free band (it opens high,
    // just under the top bar, so it travels further down than C1's)
    const liftS = clamp(1.04, 1.18, (KIT.lift.frameWidth * stage.uw) / (POP_W * camC.z));
    const popC = { x: pop.x + pop.w / 2, y: pop.y + pop.h / 2 };
    const liftDx = (camC.cx - popC.x) * 0.8;
    const liftDy = 0.85 * (camC.cy + (0.44 - 0.5) * stage.uh / camC.z - popC.y);
    return { ansF, marker, pop, popC, camA, camC, logo, liftS, liftDx, liftDy };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera (+ the flick's speed, for the renderer's motion blur)
  const shots: Shot[] = [
    { at: T.CAM_C, cam: g.camC, s: { vd: 0.8, bounce: 0 } },
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => Math.max(camSpeed(tt, g.camA, shots, stage), Math.abs(scrollY(tt + 1000 / 60) - scrollY(tt)) * g.camA.z));

  // ------------------------------------------------ the screen change: channel → her 1:1 chat with Max
  const chanA = 1 - at(t, T.SWAP, KIT.fadeThrough.outMs, EASE.std);
  const chatA = at(t, T.SWAP + KIT.fadeThrough.outMs, KIT.fadeThrough.inMs, EASE.out);
  const railX = at(t, T.SWAP, 450, EASE.inOut);   // the rail's lit icon moves from Teams to Chat
  const chrome = at(t, T.CAM_C + 900, KIT.focus.ms, EASE.std);   // the bars soften once the camera is in close

  // ------------------------------------------------ Max's message: typing dots → Working card → answer (one box)
  const pIn = sp(t, T.DOTS, KIT.messageIn.spring);
  const inA = at(t, T.DOTS, KIT.messageIn.fadeMs, EASE.out);
  const pCard = sp(t, T.CARD, KIT.cardIn.spring);
  const pM = at(t, T.ANSWER, KIT.morph.ms, EASE.decel);
  const boxW = mix(DOTS.w, CARD_W, pCard);
  const boxH = mix(mix(DOTS.h, workH, pCard), ansH, pM);
  const dotsA = 1 - at(t, T.CARD, 120, EASE.std);
  const workA = at(t, T.CARD + 120, KIT.cardIn.fadeMs + 60, EASE.out) * (1 - at(t, T.ANSWER, 150, EASE.std));
  const cardK = pCard * (1 - pM);   // the Working card is a card (more shadow); the answer a message bubble
  const shadow = `0 ${mix(1, 10, cardK)}px ${mix(2, 26, cardK)}px ${mix(0, -16, cardK)}px rgb(20 22 27 / ${mix(0.06, 0.4, cardK)})`;
  const radius = mix(mix(18, 16, pCard), 14, pM);
  const pointA = (i: number) => at(t, T.ANSWER + 150 + i * KIT.cardIn.staggerMs * 2, 300, EASE.out);
  const aiA = at(t, T.ANSWER + 150 + 3 * KIT.cardIn.staggerMs * 2, 300, EASE.out);
  const top = stack(H, pIn, boxH);


  // ------------------------------------------------ the corner chip: today and the time, "sped up" over the wait
  // (on the wide shots only: zoomed in it would sit on the window)
  const chip = at(t, 150, 300, EASE.decel) * (1 - at(t, T.CAM_C - 150, 250, EASE.std));
  const fast = at(t, T.SPED, 250, EASE.out);

  const blk = (k: K, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${top[k]}px)${more ? " " + more : ""}`,
  });
  // the source markers: all three [1]s light up together, as the line says "all from that channel's messages": the
  // whole catch-up has ONE source (list_recent: the time window). No popover: that source's quote is the window's
  // FIRST message whatever point it is opened from (seventh review); never renumbered (eighth review).
  const hot = (_k: number) => at(t, T.HOT, 300, EASE.out) * (1 - at(t, T.END - 400, 300, EASE.std));
  const points = pointsOf((k) => <Cite n={1} hot={hot(k)} />);

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <div className="st-abs" style={{ width: stage.uw, height: stage.uh }}>
          <C12Shell win={WIN12} railOn={[0, railX, 1 - railX, 0]} chrome={chrome} z={cam.z}>
            {chanA > 0 && (
              <C12Screen win={WIN12} team="Product Planning" title="New models" tabs={["Posts", "Files"]} placeholder="Start a post"
                style={{ opacity: chanA }}>
                <div className="st-abs" style={{ left: PADX, top: 0, width: COL, height: FEED.h }}>
                  <div className="c12-week-pin" style={{ bottom: 12, transform: `translateY(${scrollY(t)}px)` }}><Week /></div>
                </div>
              </C12Screen>
            )}
            {chatA > 0 && (
              <C12Screen win={WIN12} title="Max" tabs={["Chat", "Files"]} placeholder="Type a message" chrome={chrome} z={cam.z}
                style={{ opacity: chatA }}
                feedStyle={{ transformOrigin: "50% 60%", transform: `scale(${mix(KIT.fadeThrough.scaleFrom, 1, chatA)})` }}>
                <div style={blk("d0")}><DayLine>Today</DayLine></div>
                <div className="c12-chat" style={blk("req")}><OwnMsg time="10:30">{REQUEST}</OwnMsg></div>
                {t >= T.DOTS && (
                  <div style={blk("slot", { opacity: inA, transformOrigin: "0 100%" },
                    `translateY(${KIT.messageIn.dy * (1 - pIn)}px) scale(${mix(KIT.messageIn.scaleFrom, 1, pIn)})`)}>
                    <Msg who="M" name="Max · 10:30">
                      <div className="c12-box" style={{ width: boxW, height: boxH, borderRadius: radius, boxShadow: shadow }}>
                        {dotsA > 0 && <TypingDots t={t} style={{ opacity: dotsA }} />}
                        {workA > 0 && (
                          <div className="st-morph-c" style={{ width: CARD_W, opacity: workA, filter: workA < 1 ? `blur(${2 * (1 - workA)}px)` : undefined }}>
                            <WorkingCard t={t} steps={STEPS} />
                          </div>
                        )}
                        {t >= T.ANSWER + 100 && (
                          <div className="st-morph-c" style={{ width: CARD_W }}>
                            <CatchUpAnswer points={points}
                              pointStyle={(i) => ({ opacity: pointA(i), transform: `translateY(${4 * (1 - pointA(i))}px)` })}
                              aiStyle={{ opacity: aiA, transform: `translateY(${4 * (1 - aiA)}px)` }} />
                          </div>
                        )}
                      </div>
                    </Msg>
                  </div>
                )}
              </C12Screen>
            )}
          </C12Shell>
          <Logo x={g.logo.x} y={g.logo.y} track="answers" />
          </div>
        </Camera>

        {chip > 0 && (
          <p className="st-when c12-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>
            <span>{TODAY}</span>
            {fast > 0 && (
              <span className="c12-fast" style={{ opacity: fast }}>
                <svg width="13" height="9" viewBox="0 0 13 9" aria-hidden="true"><path d="M0 0 L6 4.5 L0 9 Z M6.5 0 L12.5 4.5 L6.5 9 Z" fill="currentColor" /></svg>
                sped up
              </span>
            )}
          </p>
        )}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="answers" line="Catch up in seconds." />
      <VoiceNote stage={stage} />

      {/* layout probe: the same blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("req")} className="c12-chat" style={{ width: COL }}><OwnMsg time="10:30">{REQUEST}</OwnMsg></div>
        <div ref={m.mark("work")} style={{ width: CARD_W }}><WorkingCard t={T.CARD + 500} steps={STEPS} /></div>
        <div ref={m.mark("ans")} style={{ width: CARD_W }}>
          <CatchUpAnswer points={pointsOf((k) => <Cite n={1} innerRef={k === 1 ? m.mark("cite") : undefined} />)} />
        </div>
        <div ref={m.mark("pop")} style={{ width: POP_W }}><CatchUpPopover t={0} src={sourceOf(1)} style={{ position: "relative", width: POP_W }} /></div>
      </div>
    </>
  );
}

export const C12: ClipDef = {
  id: "C12",
  title: "Too much to read? \"Catch me up\"",
  track: "answers",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "The channel, readable" },
    { at: T.SCROLL, name: "Flick through the week" },
    { at: T.SWAP, name: "Fade-through to the 1:1 chat" },
    { at: T.DOTS, name: "Max typing" },
    { at: T.CARD, name: "Working card (sped up)" },
    { at: T.CAM_C, name: "Camera: request + answer" },
    { at: T.ANSWER, name: "The answer: 3 points, each [1]" },
    { at: T.HOT, name: "The [1]s light up together" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1300, 3000, 3600, 4700, 5800, 6900, 8400, 9300, 10300, 11800, 13500],
  poster: 7400,
  Scene: C12Scene,
};
