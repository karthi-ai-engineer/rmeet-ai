// C13 · Can't find that file? · library · Answers with sources (scripts v4, 10-video-scripts.md).
// Describe a lost file in your own words: Max finds it and one click opens it. Or search yourself, in Max's own tab.
// Rachitaa's 1:1 chat with Max (a quick 1:1 answer: typing dots, no Working card, truth rule 2), then the Max app
// (Max's own app in Teams' left bar), Knowledge only.
//
// Texts: truth sheet 12 (1.1 answer + popover; §4 row C13; §5 Max app mock-ups) and the code:
// - the citation: max/agent/tools.py _cite_piece (a file piece: title = file name, " › slide n" only when a slide is
//   cited; here the file's summary piece, max/knowledge/index.py "Summary of {name}: …", so the title is the name alone),
//   quote = the piece's text, chips [place, day "%a %d %b %Y"], link = the file's own webUrl (file_link) → Open;
//   max/teams/answer.py cuts the quote to 160 and each chip to 28 ("Product Planning > New mode…"). The popover is
//   C3's FilePopover (studio/ui/c3-files).
// - the deck: world/facts.yaml "launch-deck" v2 (Prince, Tue 1 Dec 16:45, place New models; slide 1 "Raptor X9 launch
//   plan" / "Product Planning · v{version}"), simple names: "Launch plan.pptx", "New laptop launch plan". The link
//   opens the file itself, which is its current version: v2.
// - Max app › Knowledge: teams_sim/web/src/KnowledgeTab.tsx + MaxApp.tsx (title, line, search, "Searching as …",
//   empty state, "{n} best pieces for "…" · click one to read all of it", each result: title, where, who · when,
//   snippet with the words marked). Results are the world's pieces Rachitaa may see (max/knowledge/pieces.py titles).
// Answer words are AI words (expected): answer first, the day bold, "Tue 1 Dec" style.
//
// Changes from the script (truth sheet wins):
// - No "@Max" in her question: it is a 1:1 chat with Max (as C14).
// - The Knowledge search is "launch date", not "price list": everything Rachitaa may see about the price list is
//   messages (Price list draft.xlsx sits in Procurement > General, which she is not in), so "messages and files" would
//   not be true for that search. "launch date" finds a New models thread, Launch plan.pptx › slide 2 and the New model
//   sync chat: messages and files, each with place and date.
// - Narrated length (research 19), so longer than the script's 17 s. One lift (the popover), as C1.
// - Captions follow the voice lines below (short form, "Max" for "I").
//
// Voice-over (research 19): Max narrates, first person (tools/make_voice.py, C13.audio.json), lines at AT:
//   ask    "Can't find a file? Just describe it."                     her question, the typing dots
//   found  "I find it, and tell you who shared it, where and when."   the answer has landed ("where" ≈ popover chips)
//   open   "One click opens it."                                      "click" on Open
//   latest "The latest version."                                      on the "v2" highlight (the calm payoff)
//   search "Or search yourself, in my own tab in Teams."              the rail click, the Max app comes in on "tab"
//   where  "Messages and files, each with where it's from."           the results; "where" on the highlight
//   end    "Max. Your AI teammate in Teams."                          end card (EndCard say)
// Silence while the viewer reads the popover (≈ 1.8 s), while she types (≈ 0.8 s) and on the results at the end.
//
// Beats (ms): 0 her question already sent · 450 Max's typing dots · 2100 the dots grow into the answer · 3950 cursor
// to [1] · 4750 popover "Launch plan.pptx" · 5150 lift · 7650 Open · 8000 fade through to the deck · 8500 camera on
// the deck and the rail · 9450 "v2" lit · 10500 cursor to Max in the left bar ("Max" tooltip) · 11450 click · 11600
// fade through to Max app › Knowledge · 14100 she types "launch date" · Enter, "Searching…" · results stagger in ·
// camera down to the results · the "where" lines light · 20600 end card.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C13.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, type FormatId } from "../studio/frame";
import { EASE, KIT, at, caretOn, clamp, enter, mix, sp, typedCount, typingSchedule } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AnswerContent, AppWindow, Cite, DayLine, Msg, defocus, feedBox } from "../studio/ui";
import { OwnMsg, TypingDots } from "../studio/ui/dm";
import { FilePopover, type FileSource } from "../studio/ui/c3-files";
import { DeckView, KnowledgePage, Marked, RAIL, RailMax, type KHit } from "../studio/ui/c13-parts";
import "./C13.css";

// ---------------------------------------------------------------- timeline (ms)
const QUERY = "launch date";
const TYPE_AT = 14300;                                   // she clicks into the box (TYPE_AT + 100) and types (first key +350, after the "search" line)
const TYPING = typingSchedule(QUERY, { start: TYPE_AT, seed: 13 });
const T = {
  DOTS: 450,          // Max's typing dots come in
  ANS: 2100,          // the dots grow into the answer
  CUR_IN: 3900, CUR_GO: 3950, HOVER: 4600, POP: 4750, LIFT: 5150,
  CUR_GO2: 6850, PRESS: 7650, RESULT: 7800,
  FADE_F: 8000,       // the chat fades through to the opened deck
  CAM_F: 8500,        // camera: the deck and the left bar (settles ≈ 9300)
  HL_V: 9450,         // "v2" lights
  CUR3_IN: 10450, CUR3_GO: 10500, TIP: 11150, PRESS_R: 11450,
  FADE_K: 11600,      // the deck fades through to Max app › Knowledge
  TYPE: TYPE_AT,
  ENTER: Math.round(TYPING.end + 380),
  SPIN: Math.round(TYPING.end + 440),
  RESULTS: Math.round(TYPING.end + 880),
  CAM_K: Math.round(TYPING.end + 1230),   // camera down to the results (settles ≈ +800)
  HL_W: Math.round(TYPING.end + 3100),    // the "where" lines light (on "where it's from")
  END: Math.round(TYPING.end + 5950),       // ~1 s after the "where" line
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line

// ---------------------------------------------------------------- voice-over (C13.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "ask", at: 300 },                     // "Can't find a file? Just describe it."  (her question, the typing dots)
  { id: "found", at: T.ANS + 700 },           // "I find it, and tell you who shared it, where and when."  ("where" ≈ the popover)
  { id: "open", at: T.PRESS - 400 },          // "One click opens it."  ("click" ≈ Open)
  { id: "latest", at: T.HL_V },               // "The latest version."  (the v2 highlight)
  { id: "search", at: T.PRESS_R + 200 },      // "Or search yourself, in my own tab in Teams."  (the Max app comes in)
  { id: "where", at: T.CAM_K + 950 },         // "Messages and files, each with where it's from."  (the results)
  { id: "end", at: T.END + KIT.endCard.sayMs },
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));
const CUES: Cue[] = [
  { text: "Can't find a file? Just describe it.", from: 200, to: AT.found },
  { text: "Max finds it: who shared it, where and when.", from: AT.found, to: AT.open },
  { text: "One click opens it.", from: AT.open, to: AT.latest },
  { text: "The latest version.", from: AT.latest, to: AT.search },
  { text: "Or search yourself, in Max's own tab in Teams.", from: AT.search, to: AT.where },
  { text: "Messages and files, each with where it's from.", from: AT.where, to: T.END },
];

// ---------------------------------------------------------------- words (truth sheet + world, simple names)
const Q_OLD = "Who is Northwind's buyer?";                     // this morning's exchange (as C14: the same chat)
const OLD_ANSWER = <>Northwind's buyer is <b>Hannah</b> <Cite n={1} />.</>;
const QUESTION = "Where's the launch deck Prince shared?";
const ANSWER = (hot = 0, ref?: (el: HTMLElement | null) => void): ReactNode => (
  <>It's in New models <Cite n={1} hot={hot} innerRef={ref} />. Prince shared the updated deck there on <b>Tue 1 Dec</b>,
    with the new launch date.</>
);
const SOURCE: FileSource = {
  n: 1, kind: "pptx", title: "Launch plan.pptx",
  quote: "Summary of Launch plan.pptx: the new laptop's launch plan from Product Planning, with the key dates, the first batch by week and the risks.",
  chips: ["Product Planning > New models", "Tue 01 Dec 2026"],
};
const WORDS = ["launch", "date"];
const HITS: KHit[] = [
  { kind: "thread", title: "Product Planning > New models: thread started by Prince on 2026-11-30",
    where: "Product Planning > New models", meta: "Prince · Mon 30 Nov 11:34",
    snippet: <Marked words={WORDS} text="Prince (Mon 30 Nov 11:05): Change of plan: the new laptop launch moves from Wed 20 Jan to Wed 27 Jan. A supplier was a week late, and Production needs parts 3 weeks before launch. I'll update the deck." /> },
  { kind: "pptx", title: "Launch plan.pptx > slide 2: Key dates",
    where: "Launch plan.pptx v2 · slide 2 · in Product Planning > New models", meta: "Prince · Tue 1 Dec 16:45",
    snippet: <Marked words={WORDS} text="Key dates / Launch: Wed 27 Jan 2027 / First batch: 2,400 units / Launch post ready one week before launch (Rachitaa) / Parts must arrive 3 weeks before launch (Production)" /> },
  { kind: "chat", title: "New model sync: chat on 2026-12-07 09:20-09:26",
    where: "New model sync", meta: "Prince, Rachitaa · Mon 7 Dec 09:26",
    snippet: <Marked words={WORDS} text="Rachitaa (Mon 07 Dec 09:20): Just to be sure before I talk to customers: what's the current launch date? / Prince (Mon 07 Dec 09:26): Wed 27 Jan 2027. It moved last week, see New models." /> },
];
const COUNT = 8;        // the search returns its 8 best pieces; the rest sit below the window's edge

// ---------------------------------------------------------------- layout (units)
// One window shell for the three screens (chat, the opened deck, Max app › Knowledge), as L2.
const WINC = { x: 150, y: 24, w: 660, h: 460, rail: 58, top: 48, composer: 56, pad: 22 };
const SWIN = { ...WINC, composer: 0 };   // the deck and the Max app have no composer
const FEED = feedBox(WINC);
const SFEED = feedBox(SWIN);
const WIN_BOTTOM = WINC.y + WINC.h;
const PADX = 22;                 // feed side padding
const COL = FEED.w - PADX * 2;   // content column
const BODY_X = 40;               // Max's message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + bubble margin 4
const ANS_MAX = 400;             // Max's answer bubble, widest
const DOTS = { w: 64, h: 36 };   // the typing bubble
const GAP = 14;
const BOTTOM = FEED.h - 14;
const POP_W = 372;

type K = "d0" | "q1" | "a1" | "q2" | "slot";
const ORDER: K[] = ["d0", "q1", "a1", "q2", "slot"];

/** Feed-local tops (bottom-anchored), given the new message's presence (0..1, it rises in) and its box height. */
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

/** screen.fadeThrough: out 150 ms (std), the next one in 300 ms (out) from 120 ms later. */
function screenOp(t: number, inAt: number | null, outAt: number | null): number {
  const a = inAt === null ? 1 : at(t, inAt + 120, KIT.fadeThrough.inMs, EASE.out);
  const b = outAt === null ? 0 : at(t, outAt, KIT.fadeThrough.outMs, EASE.std);
  return Math.min(a, 1 - b);
}
const inScale = (t: number, inAt: number) => mix(0.96, 1, at(t, inAt + 120, KIT.fadeThrough.inMs, EASE.out));

/** Max's message bubble (white) with an answer inside. */
function MaxBubble({ children, style, w, h }: { children: ReactNode; style?: CSSProperties; w?: number; h?: number }) {
  return <div className="c13-bub" style={{ width: w, height: h, maxWidth: w === undefined ? ANS_MAX : undefined, ...style }}>{children}</div>;
}

// ---------------------------------------------------------------- the scene
function C13Scene({ t, format }: { t: number; format: FormatId }) {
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
  const cite = m.get("cite", { x: 200, y: 30, w: 18, h: 18 });
  const popH = m.get("pop", { x: 0, y: 0, w: POP_W, h: 200 }).h;
  const openB = m.get("open", { x: 290, y: 160, w: 66, h: 30 });
  const kHead = m.get("k-head", { x: 32, y: 176, w: 400, h: 16 });
  const kRow = m.get("k-row", { x: 32, y: 120, w: 520, h: 40 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const topF = stack(H, 1, ans.h);
    // Max's answer, where it ends up; the [1] marker; the popover above it
    const ansF: Box = { x: FEED.x + PADX + BODY_X, y: FEED.y + topF.slot + NAME_H, w: ans.w, h: ans.h };
    const marker = { x: ansF.x + cite.x + cite.w / 2, y: ansF.y + cite.y + cite.h / 2 };
    const popX = clamp(FEED.x + 12, FEED.x + FEED.w - POP_W - 12, marker.x - POP_W * 0.42);
    const pop: Box = { x: popX, y: marker.y - cite.h / 2 - 8 - popH, w: POP_W, h: popH };

    /** a camera at zoom z whose frame shows the window's bottom edge at `edge` of the stage height (look D: the
     *  caption sits on the track colour below the window) */
    const onEdge = (z: number, cx: number, edge = 0.855): Cam => ({ z, cx, cy: WIN_BOTTOM - (edge * stage.uh - stage.uh / 2) / z });
    // chat: the window's width, from just under its top bar (the frame's top edge falls between two rail icons: the
    // open Chat icon is whole, the one above it and the bar out of frame) down to its bottom edge; the popover opens
    // inside this frame
    const chatTop = Math.min(WINC.y + WINC.top + 4, pop.y - 12);
    const zC = Math.min((stage.uw - 32) / WINC.w, (0.855 * stage.uh) / (WIN_BOTTOM - chatTop));
    const camC = onEdge(zC, WINC.x + WINC.w / 2);
    // F: the deck and the left bar, the window's top edge just under the frame's top (the label sits above it)
    const zF = stage.uw / (WINC.w + 32);
    const camF: Cam = { z: zF, cx: WINC.x + WINC.w / 2, cy: WINC.y - 34 / zF + stage.uh / 2 / zF };
    // K: the results, from just above their count line down to the window's bottom edge; from just right of the rail
    // to a little past the window's right edge (no rail sliver on the left; the right edge and its corner whole). The
    // frame's top right is the empty card beside the count line and the track colour, so the "Computer-generated
    // voice" label sits on nothing.
    const kTop = SFEED.y + kHead.y - 14;
    const kL = SFEED.x + 1, kR = WINC.x + WINC.w + 16;
    const zK = stage.uw / (kR - kL);
    const camK: Cam = { z: zK, cx: (kL + kR) / 2, cy: kTop + stage.uh / 2 / zK };

    // the lift: the popover rises to ~64 % of the frame width, a little towards the middle of the frame
    const liftS = clamp(1.04, 1.2, (KIT.lift.frameWidth * stage.uw) / (POP_W * camC.z));
    const popC = { x: pop.x + pop.w / 2, y: pop.y + pop.h / 2 };
    const liftDx = (camC.cx - popC.x) * 0.5;
    const liftDy = 0.5 * (camC.cy + (0.42 - 0.5) * stage.uh / camC.z - popC.y) + KIT.lift.dy;
    const openLocal = { x: openB.x + openB.w * 0.52, y: openB.y + openB.h * 0.58 };
    const openLifted = {
      x: popC.x + (pop.x + openLocal.x - popC.x) * liftS + liftDx,
      y: popC.y + (pop.y + openLocal.y - popC.y) * liftS + liftDy,
    };
    // the rail: Chat (slot 2) and Max (slot 5)
    const railX = WINC.x + RAIL.inset;
    const chatY = WINC.y + RAIL.first + RAIL.step;
    const maxY = WINC.y + RAIL.first + RAIL.step * 4;
    return { marker, pop, popC, camC, camF, camK, liftS, liftDx, liftDy, openLifted, railX, chatY, maxY };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots: Shot[] = [
    { at: T.CAM_F, cam: g.camF, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_K, cam: g.camK, s: { vd: 0.8, bounce: 0 } },
  ];
  const cam: Cam = camAt(t, g.camC, shots);
  setMotion((tt) => camSpeed(tt, g.camC, shots, stage));

  // ------------------------------------------------ the chat at time t
  // message.in: the typing bubble rises in (the list shifts up on the same spring); then it grows into the answer
  const pIn = sp(t, T.DOTS, KIT.messageIn.spring);
  const inA = at(t, T.DOTS, KIT.messageIn.fadeMs, EASE.out);
  const pM = sp(t, T.ANS, KIT.messageIn.spring);
  const boxW = mix(DOTS.w, ans.w, pM), boxH = mix(DOTS.h, ans.h, pM);
  const top = stack(H, pIn, boxH);
  const dotsA = 1 - at(t, T.ANS, 120, EASE.std);
  const txtA = at(t, T.ANS + 150, KIT.messageIn.fadeMs, EASE.out);
  const aiA = at(t, T.ANS + 220, KIT.messageIn.fadeMs, EASE.out);
  // the older exchange and the window's bars soften once the answer is in (the camera is still)
  const softOld = at(t, T.ANS + 500, KIT.focus.ms, EASE.std);
  const chromeSoft = softOld * (1 - at(t, T.FADE_F, KIT.fadeThrough.outMs, EASE.std));
  const old = defocus(softOld, cam.z);
  const blk = (k: K, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${top[k]}px)${more ? " " + more : ""}`,
  });

  // hover on [1], popover open / close, lift (as C1)
  const hot = at(t, T.HOVER, 150) * (1 - at(t, T.RESULT, 200, EASE.std));
  const popOpen = at(t, T.POP, KIT.menu.openMs, EASE.out);
  const popA = popOpen * (1 - at(t, T.RESULT + 60, 220, EASE.std));
  const up = sp(t, T.LIFT, KIT.lift.up);
  const down = sp(t, T.RESULT, KIT.lift.settle);
  const lift = up * (1 - down);
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs) * (1 - at(t, T.RESULT, 200, EASE.std));
  const bg = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs) * (1 - at(t, T.RESULT, 250, EASE.std));
  const rx = KIT.lift.tiltRest * lift + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up)) * (1 - down);
  const originX = g.marker.x - g.pop.x;

  // ------------------------------------------------ the three screens (one shell; fade-through between them)
  const opChat = screenOp(t, null, T.FADE_F);
  const opDeck = screenOp(t, T.FADE_F, T.FADE_K);
  const opKn = screenOp(t, T.FADE_K, null);
  const hlV = at(t, T.HL_V, KIT.highlight.inMs, EASE.out);

  // the rail: Chat goes off and Max comes on with the click; "Max" tooltip while the cursor rests on it
  const railP = at(t, T.PRESS_R + 50, 300, EASE.std);
  const tip = at(t, T.TIP, KIT.menu.openMs, EASE.out) * (1 - at(t, T.PRESS_R + 200, KIT.menu.closeMs, EASE.std));
  const railSoft = defocus(chromeSoft, cam.z);

  // Knowledge: typing, Enter, "Searching…", the results
  const n = typedCount(t, TYPING.times);
  const lastKey = n > 0 ? TYPING.times[n - 1] : -Infinity;
  const kn = {
    typed: n === 0 ? -1 : n,
    caretOn: t < T.ENTER && caretOn(t, lastKey),
    empty: 1 - at(t, T.ENTER, 150, EASE.std),
    spin: at(t, T.SPIN, 150, EASE.out) * (1 - at(t, T.RESULTS - 120, 150, EASE.std)),
    res: at(t, T.RESULTS, KIT.cardIn.groupMs, EASE.out),
    hitStyle: HITS.map((_, i) => (t < T.RESULTS ? { opacity: 0 } : enter(t, T.RESULTS + 60 + i * KIT.cardIn.staggerMs, KIT.cardIn.dy, KIT.cardIn.groupMs + 100))),
    whereHl: HITS.map((_, i) => at(t, T.HL_W + i * 140, KIT.highlight.inMs, EASE.out)),
  };

  // ------------------------------------------------ cursors
  // 1: to [1] (hover opens the popover), then to Open on the lifted popover, click
  const cur = cursorAt(t, { x: g.marker.x + 120, y: g.marker.y + 78 }, [
    { at: T.CUR_GO, dur: 650, to: { x: g.marker.x + 2, y: g.marker.y - 4 } },   // on the marker's top half: "Tue 1 Dec" below stays clear
    { at: T.CUR_GO2, dur: 550, to: g.openLifted },
  ]);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 300, 200, EASE.std));
  // 2: to Max in the left bar, rest (tooltip), click
  const maxC = { x: g.railX + RAIL.icon * 0.55, y: g.maxY + RAIL.icon * 0.6 };
  const cur3 = cursorAt(t, { x: maxC.x + 150, y: maxC.y + 66 }, [{ at: T.CUR3_GO, dur: 650, to: maxC }]);
  const cur3A = at(t, T.CUR3_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS_R + 350, 200, EASE.std));
  // 3: a short click into the search box before she types (it never types itself)
  const boxC = { x: SFEED.x + kRow.x + 70, y: SFEED.y + kRow.y + kRow.h / 2 };
  const cur4 = cursorAt(t, { x: boxC.x + 140, y: boxC.y + 70 }, [{ at: T.TYPE - 850, dur: 600, to: boxC }]);
  const cur4A = at(t, T.TYPE - 900, KIT.cursor.fadeMs) * (1 - at(t, T.TYPE + 450, 200, EASE.std));

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* app layer: blurred and pushed back while the popover is lifted */}
          <div className="st-abs" style={{
            width: stage.uw, height: stage.uh,
            filter: bg > 0.001 ? `blur(${(KIT.lift.bgBlurPx * bg) / cam.z}px)` : undefined,
            transform: bg > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * bg})` : undefined,
            transformOrigin: `${g.popC.x}px ${g.popC.y}px`,
          }}>
            {/* one window shell (shadow + white); the screens fade through on top of it */}
            <div className="st-win-shadow" style={{ left: WINC.x, top: WINC.y, width: WINC.w, height: WINC.h }} />
            <div className="c13-shell" style={{ left: WINC.x, top: WINC.y, width: WINC.w, height: WINC.h }} />

            {opChat > 0 && (
              <div className="c13-ns st-abs" style={{ opacity: opChat, isolation: "isolate" }}>
                <AppWindow title="Max" tabs={["Chat", "Files"]} win={WINC} chrome={chromeSoft} z={cam.z}
                  composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
                  <div style={blk("d0", old)}><DayLine>Today</DayLine></div>
                  <div style={blk("q1", old)}><OwnMsg time="09:12">{Q_OLD}</OwnMsg></div>
                  <div style={blk("a1", old)}>
                    <Msg who="M" name="Max · 09:12"><MaxBubble><AnswerContent>{OLD_ANSWER}</AnswerContent></MaxBubble></Msg>
                  </div>
                  <div style={blk("q2")}><OwnMsg time="11:40">{QUESTION}</OwnMsg></div>
                  {t >= T.DOTS && (
                    <div style={blk("slot", { opacity: inA, transformOrigin: "0 100%" },
                      `translateY(${KIT.messageIn.dy * (1 - pIn)}px) scale(${mix(KIT.messageIn.scaleFrom, 1, pIn)})`)}>
                      <Msg who="M" name="Max · 11:40">
                        <MaxBubble w={boxW} h={boxH}>
                          {dotsA > 0 && <TypingDots t={t} style={{ opacity: dotsA }} />}
                          {txtA > 0 && (
                            <div style={{ position: "absolute", left: 0, top: 0, width: ans.w }}>
                              <AnswerContent
                                textStyle={{ opacity: txtA, transform: `translateY(${4 * (1 - txtA)}px)` }}
                                aiStyle={{ opacity: aiA, transform: `translateY(${4 * (1 - aiA)}px)` }}>
                                {ANSWER(hot)}
                              </AnswerContent>
                            </div>
                          )}
                        </MaxBubble>
                      </Msg>
                    </div>
                  )}
                </AppWindow>
              </div>
            )}

            {opDeck > 0 && (
              <div className="c13-ns c13-nocomp st-abs" style={{ opacity: opDeck, isolation: "isolate" }}>
                <AppWindow title="Launch plan.pptx" tabs={[]} win={SWIN} composer={<></>} z={cam.z}>
                  <div className="st-abs" style={{ width: SFEED.w, height: SFEED.h, transform: `scale(${inScale(t, T.FADE_F)})`, transformOrigin: "40% 30%" }}>
                    <DeckView hl={hlV} />
                  </div>
                </AppWindow>
              </div>
            )}

            {opKn > 0 && (
              <div className="c13-ns c13-nocomp st-abs" style={{ opacity: opKn, isolation: "isolate" }}>
                <AppWindow title="Max" tabs={["Knowledge"]} win={SWIN} composer={<></>} z={cam.z}>
                  <div className="st-abs" style={{ width: SFEED.w, height: SFEED.h, transform: `scale(${inScale(t, T.FADE_K)})`, transformOrigin: "30% 20%" }}>
                    <KnowledgePage t={t} query={QUERY} typed={kn.typed} caretOn={kn.caretOn} empty={kn.empty} spin={kn.spin}
                      res={kn.res} hits={HITS} hitStyle={kn.hitStyle} whereHl={kn.whereHl} count={COUNT} />
                  </div>
                </AppWindow>
              </div>
            )}

            {/* the rail, over every screen's own rail: Chat goes off, Max comes on */}
            <span className="c13-railtile" style={{ left: g.railX, top: g.chatY, ...railSoft,
              background: `rgb(${mix(247, 58, railP)} ${mix(99, 59, railP)} ${mix(12, 64, railP)})` }} />
            <RailMax on={railP} tip={tip} style={{ left: g.railX, top: g.maxY, zIndex: 4, ...railSoft }} />
          </div>

          {/* dim behind the lifted popover */}
          {bg > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * bg }} />}
          {/* the popover: opens from [1], then lifts */}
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
                <FilePopover t={t} src={SOURCE} pressOpen={T.PRESS} />
              </div>
            </div>
          )}
          <Cursor p={cur} t={t} pressAt={[T.PRESS]} opacity={curA} />
          <Cursor p={cur3} t={t} pressAt={[T.PRESS_R]} opacity={cur3A} />
          <Cursor p={cur4} t={t} pressAt={[T.TYPE + 100]} opacity={cur4A} />
        </Camera>
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="answers" line="Stop digging through chats." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the same blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("q1")} style={{ width: COL }}><OwnMsg time="09:12">{Q_OLD}</OwnMsg></div>
        <div ref={m.mark("a1")} style={{ width: COL }}>
          <Msg who="M" name="Max · 09:12"><MaxBubble><AnswerContent>{OLD_ANSWER}</AnswerContent></MaxBubble></Msg>
        </div>
        <div ref={m.mark("q2")} style={{ width: COL }}><OwnMsg time="11:40">{QUESTION}</OwnMsg></div>
        <div ref={m.mark("ans")} style={{ display: "inline-block", maxWidth: ANS_MAX }}>
          <AnswerContent>{ANSWER(0, m.mark("cite"))}</AnswerContent>
        </div>
        <div style={{ width: POP_W }}>
          <FilePopover t={0} src={SOURCE} style={{ position: "relative" }}
            innerRef={(el) => { m.mark("pop")(el); m.mark("open")(el?.querySelector<HTMLElement>(".st-open .cb-btn") ?? null); }} />
        </div>
        <div style={{ width: SFEED.w, height: SFEED.h }}>
          <KnowledgePage query={QUERY} typed={QUERY.length} empty={0} res={1} hits={HITS} count={COUNT} mk={m.mark} />
        </div>
      </div>
    </>
  );
}

export const C13: ClipDef = {
  id: "C13",
  title: "Can't find that file?",
  track: "answers",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Question already sent" },
    { at: T.DOTS, name: "Max typing" },
    { at: T.ANS, name: "The answer" },
    { at: T.CUR_GO, name: "Cursor to [1]" },
    { at: T.POP, name: "Popover: Launch plan.pptx" },
    { at: T.LIFT, name: "Lift" },
    { at: T.PRESS, name: "Open" },
    { at: T.FADE_F, name: "The deck opens" },
    { at: T.HL_V, name: "v2 lit" },
    { at: T.CUR3_GO, name: "Cursor to Max in the left bar" },
    { at: T.FADE_K, name: "Max app › Knowledge" },
    { at: T.TYPE, name: "She types “launch date”" },
    { at: T.RESULTS, name: "Results" },
    { at: T.CAM_K, name: "Camera: the results" },
    { at: T.HL_W, name: "Where each one is from" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1300, 3000, 5000, 7000, 8900, 10000, 11400, 12800, 15200, 17400, 19600, 21500],
  poster: 6200,
  Scene: C13Scene,
};
