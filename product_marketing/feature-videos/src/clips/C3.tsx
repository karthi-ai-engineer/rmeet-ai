// C3 · Reads photos, slides and sheets · library · Answers with sources (scripts v4, 10-video-scripts.md).
// Max reads the team's files (a whiteboard photo, a chart on a slide, a spreadsheet) and every answer shows where he
// read it. Product Planning › New models; Rachitaa asks three questions in the channel.
//
// Texts: truth sheet 12 (1.1 answer + popover; file title "{file} › slide 3 | sheet Stock, rows 2-3", just the file
// name for a photo; §2 status "thinking…" / "reading a file…"; §4 row C3) and the code: max/agent/tools.py
// _cite_piece + where_text (title, quote = the piece's text, chips [place, day "%a %d %b %Y"]), max/teams/answer.py
// (quote ≤ 160, chips ≤ 28 → "Product Planning > New mode…"), max/knowledge/extract.py (a photo is read by AI vision,
// its section has no spot; a slide's picture becomes "[Picture] …"; a sheet section is a "| … |" table, rows 2-3).
// World data (world/facts.yaml, simple names per the scripts): F252 whiteboard + e105, F050 launch-deck v2 slide 3,
// F137 stock-plan sheet Stock C2. File days: whiteboard Tue 17 Nov, deck v2 Tue 01 Dec, stock plan Tue 08 Dec 2026.
// Answers and the photo's / chart's read text are AI words (expected).
//
// Changes from the script (truth sheet wins): the deck is "Launch plan.pptx › slide 3" (simple name); the sheet
// source is "rows 2-3" (the real sheet has two data rows; the script said 2-4). The file itself is drawn beside the
// window (an annotation outside the app, like C2's name tags) with the spot the answer came from highlighted: Teams'
// popover has no preview, so the clip shows the file next to it. Beat 1 keeps the real Working card ("thinking…" →
// "reading a file…"), so the photo slides in while Max reads it (the script's hook). First answer: "No. The photo still
// shows…" (not "the whiteboard photo"), so [1] sits on the first line and its popover never covers the answer. Questions 2 and 3 arrive with a
// calm cross-fade of the feed (already asked and answered: a cut in time, never faster than real).
//
// Voice-over (research 19): Max narrates, first person (tools/make_voice.py, C3.audio.json), lines at AT:
//   intro "I read your team's files."               over the first answer          caption "Max reads your team's files."
//   photo "Photos, like this whiteboard,"           on the highlight on the photo   caption "Photos…"
//   slide "slides, and the charts on them,"         as the slide comes in           caption "…slides and charts…"
//   sheet "and spreadsheets."                       as the sheet comes in           caption "…and spreadsheets."
//   where "And I show you exactly where I read it." on the row highlight            caption "Max shows exactly where he read it."
//   end   "Max. Your AI teammate in Teams."         end card (EndCard say)
// Silence while the viewer reads each question and answer (≈ 2 s after each swap) and the calm hold at the end.
//
// Beats (ms): 0 Rachitaa's question, Working card "thinking…" · 600 "reading a file…", the photo slides in beside the
// window · 1800 the card turns into the answer · 3100 cursor → [1] · 3700 popover "Whiteboard launch timeline.jpg" ·
// 4100 highlight "launch: Wed 20 Jan" on the photo · 6850 the feed moves on to question 2, the slide comes in ·
// 9450 popover "Launch plan.pptx › slide 3" · 9850 week 3 lit on the chart · 12250 question 3, the sheet comes in ·
// 14850 popover "Stock plan.xlsx › sheet Stock, rows 2-3" · 15250 row 2 lit, 107 · calm hold · 18400 end card.
import { useMemo, type CSSProperties, type ReactNode, type Ref } from "react";
import { Camera, camAt, camSpeed, frameBox, unionBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C3.audio.json";
import { Cursor, cursorAt, type Pt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import {
  AnswerContent, AppWindow, Bubble, Cite, DayLine, Mention, Msg, WIN, WorkingCard, defocus, feedBox, type WorkStep,
} from "../studio/ui";
import {
  FilePeek, FilePopover, LaunchSlide, PEEK, StockSheet, WhiteboardPhoto, type FileKind, type FileSource,
} from "../studio/ui/c3-files";
import "./C3.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  READ: 600, PHOTO_IN: 650, ANSWER: 1800,
  CUR1_IN: 3050, CUR1_GO: 3100, HOVER1: 3600, POP1: 3700, HL1: 4100, LEAVE1: 6400, POP1_OUT: 6600,
  SWAP2: 6850, SLIDE_IN: 7000,
  CUR2_IN: 8750, CUR2_GO: 8800, HOVER2: 9350, POP2: 9450, HL2: 9850, LEAVE2: 11800, POP2_OUT: 12000,
  SWAP3: 12250, SHEET_IN: 12400,
  CUR3_IN: 14150, CUR3_GO: 14200, HOVER3: 14750, POP3: 14850, HL3: 15250,
  END: 18400,
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line

// ---------------------------------------------------------------- voice-over (C3.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "intro", at: T.ANSWER + 200 },        // "I read your team's files."  (over the first answer)
  { id: "photo", at: T.HL1 },                 // "Photos, like this whiteboard,"  (the highlight on the photo)
  { id: "slide", at: T.SWAP2 + 450 },         // "slides, and the charts on them,"  (the slide comes in)
  { id: "sheet", at: T.SWAP3 + 450 },         // "and spreadsheets."  (the sheet comes in)
  { id: "where", at: T.HL3 + 200 },           // "And I show you exactly where I read it."  (row 2 lit)
  { id: "end", at: T.END + KIT.endCard.sayMs },
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));
const CUES: Cue[] = [
  { text: "Max reads your team’s files.", from: AT.intro, to: AT.photo },
  { text: "Photos…", from: AT.photo, to: T.SWAP2 - 60 },
  { text: "…slides and charts…", from: AT.slide, to: T.SWAP3 - 60 },
  { text: "…and spreadsheets.", from: AT.sheet, to: AT.where },
  { text: "Max shows exactly where he read it.", from: AT.where, to: T.END },
];

// ---------------------------------------------------------------- words (truth sheet + world, simple names)
const PLACE = "Product Planning > New models";
const Q = [
  "does the whiteboard photo still show the right launch date?",
  "how many do we build in week 3?",
  "how many of the old model do we sell a week?",
];
const ASKED = ["10:02", "10:04", "10:07"];
const STEPS: WorkStep[] = [
  { at: -1000, doing: "thinking…", n: 1 },
  { at: T.READ, doing: "reading a file…", n: 2 },
];
/** The answers (expected, AI words). `hot` = hover tint on [1]; `cite` = probe ref on [1]. */
const ANSWERS: ((hot?: number, cite?: Ref<HTMLSpanElement>) => ReactNode)[] = [
  (hot = 0, cite) => <>No. The photo still shows Wed 20 Jan <Cite n={1} hot={hot} innerRef={cite} />, but the launch moved
    to <b>Wed 27 Jan</b> <Cite n={2} />.</>,
  (hot = 0, cite) => <>We build <b>700</b> in week 3 <Cite n={1} hot={hot} innerRef={cite} />.</>,
  (hot = 0, cite) => <>About <b>107</b> a week <Cite n={1} hot={hot} innerRef={cite} />.</>,
];
const SOURCES: FileSource[] = [
  { n: 1, kind: "image", title: "Whiteboard launch timeline.jpg",
    quote: "Whiteboard, LAUNCH TIMELINE: parts in: 3 wks before; launch post: 1 wk before; launch: Wed 20 Jan; owner: Prince.",
    chips: [PLACE, "Tue 17 Nov 2026"] },
  { n: 1, kind: "pptx", title: "Launch plan.pptx › slide 3",
    quote: "First batch by week [Picture] Bar chart, Units built per week (first batch): Week 1 400, Week 2 600, Week 3 700, Week 4 700. Speaker notes: Production…",
    chips: [PLACE, "Tue 01 Dec 2026"] },
  { n: 1, kind: "xlsx", title: "Stock plan.xlsx › sheet Stock, rows 2-3",
    quote: "| Model | In stock | Sold per week | Weeks left | |---|---|---|---| | Old model | 640 | 107 | 6 | | Compact model | 1210 | 95 | 13 |",
    chips: [PLACE, "Tue 08 Dec 2026"] },
];
const FILES: { kind: FileKind; name: string; spot?: string }[] = [
  { kind: "image", name: "Whiteboard launch timeline.jpg" },
  { kind: "pptx", name: "Launch plan.pptx", spot: "slide 3 of 4" },
  { kind: "xlsx", name: "Stock plan.xlsx", spot: "sheet Stock" },
];
// Prince's post (world e105, simple names): the source [2] of the first answer, soft above the question
const PRINCE = { name: "Prince · 11:05", text: "Change of plan: the new laptop launch moves from Wed 20 Jan to Wed 27 Jan. A supplier was a week late, and Production needs parts 3 weeks before launch." };

// ---------------------------------------------------------------- layout (units)
// a narrower window (the file sits beside it), its top bar just above the frame (the camera never shows it)
const WINC = { ...WIN, y: 0, h: WIN.y + WIN.h, w: 470 };
const FEED = feedBox(WINC);
const PADX = 16;                            // feed side padding
const COL = FEED.w - PADX * 2;              // content column
const BODY_X = PADX + 40;                   // message body x (avatar 30 + gap 10)
const NAME_H = 20;                          // name line 16 + 4
const CARD_W = COL - 40;                    // Max's message box
const GAP = 12;
const BOTTOM = FEED.h - 12;
const POP_W = 372;
const WIN_BOTTOM = WINC.y + WINC.h;
const PEEK_X = WINC.x + WINC.w + 22;        // the file, beside the window (on the track colour)

type K = "d0" | "prince" | "d1" | "q1" | "s1" | "q2" | "s2" | "q3" | "s3";
const STATES: K[][] = [
  ["d0", "prince", "d1", "q1", "s1"],
  ["d0", "prince", "d1", "q1", "s1", "q2", "s2"],
  ["d0", "prince", "d1", "q1", "s1", "q2", "s2", "q3", "s3"],
];
/** In each state only the newest question and answer are sharp. */
const SHARP: K[][] = [["q1", "s1"], ["q2", "s2"], ["q3", "s3"]];

/** Feed-local tops of a state's blocks, stacked up from the bottom. */
function stack(keys: K[], h: Record<K, number>) {
  const top = {} as Record<K, number>;
  let bottom = BOTTOM;
  for (let i = keys.length - 1; i >= 0; i--) {
    top[keys[i]] = bottom - h[keys[i]];
    bottom = top[keys[i]] - GAP;
  }
  return top;
}

/** The beat a time belongs to (0, 1, 2). */
const beatOf = (t: number) => (t < T.SWAP2 ? 0 : t < T.SWAP3 ? 1 : 2);
const BEAT = [
  { cIn: T.CUR1_IN, cGo: T.CUR1_GO, hover: T.HOVER1, pop: T.POP1, hl: T.HL1, leave: T.LEAVE1, popOut: T.POP1_OUT, fileIn: T.PHOTO_IN, fileOut: T.SWAP2 },
  { cIn: T.CUR2_IN, cGo: T.CUR2_GO, hover: T.HOVER2, pop: T.POP2, hl: T.HL2, leave: T.LEAVE2, popOut: T.POP2_OUT, fileIn: T.SLIDE_IN, fileOut: T.SWAP3 },
  { cIn: T.CUR3_IN, cGo: T.CUR3_GO, hover: T.HOVER3, pop: T.POP3, hl: T.HL3, leave: Infinity, popOut: Infinity, fileIn: T.SHEET_IN, fileOut: Infinity },
];

const ANS_SHADOW = "0 1px 2px rgb(20 22 27 / 0.07)";

function C3Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const qH = [0, 1, 2].map((i) => m.get(`q${i}`, { x: 0, y: 0, w: COL, h: 78 }).h);
  const aH = [0, 1, 2].map((i) => m.get(`a${i}`, { x: 0, y: 0, w: CARD_W, h: 84 }).h);
  const cite = [0, 1, 2].map((i) => m.get(`c${i}`, { x: 200, y: 10, w: 18, h: 18 }));
  const popH = [0, 1, 2].map((i) => m.get(`p${i}`, { x: 0, y: 0, w: POP_W, h: 190 }).h);
  const princeH = m.get("prince", { x: 0, y: 0, w: COL, h: 100 }).h;
  const workH = m.get("work", { x: 0, y: 0, w: CARD_W, h: 64 }).h;
  const peekH = m.get("peek", { x: 0, y: 0, w: PEEK.w, h: PEEK.head + PEEK.body }).h;

  const heights = (s1Box: number): Record<K, number> => ({
    d0: 30, d1: 30, prince: princeH,
    q1: qH[0], q2: qH[1], q3: qH[2],
    s1: NAME_H + s1Box, s2: NAME_H + aH[1], s3: NAME_H + aH[2],
  });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const final = heights(aH[0]);
    const tops = STATES.map((keys) => stack(keys, final));
    const slotKey: K[] = ["s1", "s2", "s3"];
    const pops = [0, 1, 2].map((i) => {
      const ansY = FEED.y + tops[i][slotKey[i]] + NAME_H;
      const ansX = FEED.x + BODY_X;
      const marker = { x: ansX + cite[i].x + cite[i].w / 2, y: ansY + cite[i].y + cite[i].h / 2 };
      const x = clamp(FEED.x + 10, WINC.x + WINC.w - POP_W - 10, marker.x - POP_W * 0.42);
      const box: Box = { x, y: marker.y - cite[i].h / 2 - 8 - popH[i], w: POP_W, h: popH[i] };
      return { marker, box };
    });
    // the file: beside the window, centred on the popover-and-answer area of the first beat
    const midY = (pops[0].box.y + FEED.y + BOTTOM) / 2;
    const peek: Box = { x: PEEK_X, y: Math.round(midY - peekH / 2), w: PEEK.w, h: peekH };
    // one camera for the whole clip: the feed's column, the popovers and the file, with the window's bottom edge just
    // above the caption (look D: the caption sits on the track colour)
    // (the whole width of the window, rail included, so the frame never cuts the app at its side)
    const area = unionBox(...pops.map((p) => p.box), peek, { x: WINC.x, y: FEED.y + BOTTOM - 20, w: 10, h: 20 });
    const edge = 0.855, side = 16;
    const zW = stage.uw / (area.w + 2 * side);
    const zH = (edge * stage.uh) / (WIN_BOTTOM - (area.y - 12));
    const z = Math.min(zW, zH);
    const cam: Cam = { z, cx: area.x + area.w / 2, cy: WIN_BOTTOM - (edge * stage.uh - stage.uh / 2) / z };
    // the payoff (fifth review): a calm push in on the sheet's popover and the sheet, so the eye rests on the title,
    // the chips and the lit row; the popover's quote (the real raw table text) turns soft
    const sheet = frameBox(unionBox(pops[2].box, peek), stage, { fill: 0.94, screenY: 0.44 });
    const camSheet: Cam = sheet.z > z ? sheet : { ...sheet, z };
    return { tops, pops, peek, cam, camSheet };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // the camera stays put (only the app and the files move) until the calm push in on the sheet's source
  const shots: Shot[] = [{ at: T.POP3 + 200, cam: g.camSheet, s: { vd: 1.4, bounce: 0 } }];
  const cam = camAt(t, g.cam, shots);
  setMotion((tt) => camSpeed(tt, g.cam, shots, stage));

  // ------------------------------------------------ the feed at time t
  // beat 1: the Working card turns into the first answer (same message, the box morphs; as C1)
  const pM = at(t, T.ANSWER, KIT.morph.ms, EASE.decel);
  const box1 = mix(workH, aH[0], pM);
  const workOut = 1 - at(t, T.ANSWER, 150, EASE.std);
  const ansIn = at(t, T.ANSWER + 140, 300, EASE.out);
  const aiIn = at(t, T.ANSWER + 195, 300, EASE.out);
  const morphShadow = `0 ${mix(10, 1, pM)}px ${mix(26, 2, pM)}px ${mix(-16, 0, pM)}px rgb(20 22 27 / ${mix(0.4, 0.07, pM)})`;
  const chrome = at(t, T.ANSWER, KIT.focus.ms, EASE.std);

  const b = beatOf(t);
  const B = BEAT[b];
  const hot = (i: number) => (b === i ? at(t, BEAT[i].hover, 150) * (1 - at(t, BEAT[i].popOut, 200, EASE.std)) : 0);

  /** One state of the channel (the cross-fade draws two). */
  const feed = (k: number) => {
    const keys = STATES[k];
    const top = stack(keys, heights(k === 0 ? box1 : aH[0]));
    const blk = (key: K, node: ReactNode, extra?: CSSProperties) => (
      <div key={key} style={{
        position: "absolute", left: PADX, top: 0, width: COL,
        ...(SHARP[k].includes(key) ? undefined : defocus(1, cam.z)), ...extra, transform: `translateY(${top[key]}px)`,
      }}>{node}</div>
    );
    const ask = (i: number) => <Msg who="R" name={`Rachitaa · ${ASKED[i]}`}><Bubble><Mention /> {Q[i]}</Bubble></Msg>;
    const answer = (i: number) => (
      <Msg who="M" name={`Max · ${ASKED[i]}`}>
        <div className="c3-ans" style={{ width: CARD_W }}><AnswerContent>{ANSWERS[i](hot(i))}</AnswerContent></div>
      </Msg>
    );
    return (
      <>
        {blk("d0", <DayLine>Mon 30 Nov 2026</DayLine>)}
        {blk("prince", <Msg who="P" name={PRINCE.name}><Bubble>{PRINCE.text}</Bubble></Msg>)}
        {blk("d1", <DayLine>Today</DayLine>)}
        {blk("q1", ask(0))}
        {k === 0 ? blk("s1", (
          <Msg who="M" name={`Max · ${ASKED[0]}`}>
            <div style={{ position: "relative", marginTop: 4, width: CARD_W, height: box1 }}>
              <div className="st-morph" style={{ width: CARD_W, height: box1, borderRadius: mix(16, 14, pM), boxShadow: morphShadow }} />
              {workOut > 0 && (
                <div className="st-morph-c" style={{ width: CARD_W, opacity: workOut, filter: workOut < 1 ? `blur(${2 * (1 - workOut)}px)` : undefined }}>
                  <WorkingCard t={t} steps={STEPS} />
                </div>
              )}
              {ansIn > 0 && (
                <div className="st-morph-c" style={{ width: CARD_W }}>
                  <AnswerContent
                    textStyle={{ opacity: ansIn, transform: `translateY(${4 * (1 - ansIn)}px)` }}
                    aiStyle={{ opacity: aiIn, transform: `translateY(${4 * (1 - aiIn)}px)` }}>
                    {ANSWERS[0](hot(0))}
                  </AnswerContent>
                </div>
              )}
            </div>
          </Msg>
        )) : blk("s1", answer(0))}
        {k >= 1 && blk("q2", ask(1))}
        {k >= 1 && blk("s2", answer(1))}
        {k >= 2 && blk("q3", ask(2))}
        {k >= 2 && blk("s3", answer(2))}
      </>
    );
  };
  // the cross-fade to the next question: the channel as it was fades out rising a little, the channel later fades in
  // from below (a calm swap; the window and the camera stay still)
  const layers: { k: number; o: number; dy: number }[] = [];
  const swaps = [T.SWAP2, T.SWAP3];
  for (let k = 0; k < 3; k++) {
    const inP = k === 0 ? 1 : at(t, swaps[k - 1] + 120, 380, EASE.out);
    const outP = k < 2 ? at(t, swaps[k], 220, EASE.std) : 0;
    if (inP <= 0 || outP >= 1) continue;
    layers.push({ k, o: inP * (1 - outP), dy: 14 * (1 - inP) - 14 * outP });
  }

  // ------------------------------------------------ the popover of this beat (hover on [1] opens it)
  const P = g.pops[b];
  const popOpen = at(t, B.pop, KIT.menu.openMs, EASE.out);
  const popClose = at(t, B.popOut, KIT.menu.closeMs, EASE.std);
  const popA = popOpen * (1 - popClose);
  const originX = P.marker.x - P.box.x;

  // ------------------------------------------------ the file beside the window
  const files = [0, 1, 2].map((i) => {
    const bt = BEAT[i];
    const p = sp(t, bt.fileIn, { vd: 0.5, bounce: 0 });
    const o = at(t, bt.fileIn, 280, EASE.out);
    const out = at(t, bt.fileOut, 220, EASE.std);
    return { i, o: o * (1 - out), dx: 24 * (1 - p) - 14 * out, hl: at(t, bt.hl, KIT.highlight.inMs, EASE.out) };
  }).filter((f) => f.o > 0);

  // ------------------------------------------------ cursor: to [1], rests there while the popover is open, then away
  const cStart: Pt = { x: P.marker.x + 104, y: P.marker.y + 70 };
  const cur = cursorAt(t, cStart, [
    { at: B.cGo, dur: 550, to: { x: P.marker.x + 3, y: P.marker.y + 5 } },
    { at: B.leave, dur: 450, to: { x: P.marker.x + 66, y: P.marker.y + 58 } },
  ]);
  const curA = at(t, B.cIn, KIT.cursor.fadeMs) * (1 - at(t, B.leave + 150, 200, EASE.std));

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <AppWindow team="Product Planning" title="New models" chrome={chrome} z={cam.z} win={WINC}>
            {layers.map((l) => (
              <div key={l.k} className="st-abs" style={{ width: FEED.w, height: FEED.h, opacity: l.o, transform: `translateY(${l.dy}px)` }}>
                {feed(l.k)}
              </div>
            ))}
          </AppWindow>
          <Logo x={24} y={23} track="answers" />

          {/* the file Max read, beside the window, with the spot of the answer highlighted */}
          {files.map((f) => (
            <FilePeek key={f.i} kind={FILES[f.i].kind} name={FILES[f.i].name} spot={FILES[f.i].spot}
              style={{ zIndex: 2, opacity: f.o, transform: `translate(${g.peek.x + f.dx}px, ${g.peek.y}px)` }}>
              {f.i === 0 ? <WhiteboardPhoto hl={f.hl} /> : f.i === 1 ? <LaunchSlide hl={f.hl} /> : <StockSheet hl={f.hl} />}
            </FilePeek>
          ))}

          {/* the popover: opens from [1] */}
          {popA > 0 && (
            <div className="st-abs" style={{ left: P.box.x, top: P.box.y, width: POP_W, height: P.box.h, zIndex: 5 }}>
              <div style={{
                position: "absolute", inset: 0, opacity: popA,
                transformOrigin: `${originX}px ${P.box.h + 8}px`,
                transform: `scale(${mix(KIT.menu.scaleFrom, 1, popOpen) * mix(1, 0.98, popClose)})`,
              }}>
                <FilePopover t={t} src={SOURCES[b]} quoteStyle={b === 2 ? defocus(at(t, T.HL3 - 250, KIT.focus.ms, EASE.std), cam.z) : undefined} />
              </div>
            </div>
          )}
          <Cursor p={cur} t={t} opacity={curA} />
        </Camera>
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="answers" line="Ask about any file your team shares." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the same blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("prince")} style={{ width: COL }}><Msg who="P" name={PRINCE.name}><Bubble>{PRINCE.text}</Bubble></Msg></div>
        {Q.map((q, i) => (
          <div key={`q${i}`} ref={m.mark(`q${i}`)} style={{ width: COL }}>
            <Msg who="R" name={`Rachitaa · ${ASKED[i]}`}><Bubble><Mention /> {q}</Bubble></Msg>
          </div>
        ))}
        <div ref={m.mark("work")} style={{ width: CARD_W }}><WorkingCard t={T.READ + 500} steps={STEPS} /></div>
        {ANSWERS.map((a, i) => (
          <div key={`a${i}`} ref={m.mark(`a${i}`)} style={{ width: CARD_W }}><AnswerContent>{a(0, m.mark(`c${i}`))}</AnswerContent></div>
        ))}
        {SOURCES.map((s, i) => (
          <div key={`p${i}`} ref={m.mark(`p${i}`)} style={{ width: POP_W }}><FilePopover t={0} src={s} style={{ position: "relative" }} /></div>
        ))}
        <FilePeek innerRef={m.mark("peek")} kind="image" name={FILES[0].name} style={{ position: "relative" }}><WhiteboardPhoto /></FilePeek>
      </div>
    </>
  );
}

export const C3: ClipDef = {
  id: "C3",
  title: "Reads photos, slides and sheets",
  track: "answers",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Question 1, Working card" },
    { at: T.READ, name: "Reading a file: the photo slides in" },
    { at: T.ANSWER, name: "Card turns into the answer" },
    { at: T.POP1, name: "Popover: the photo" },
    { at: T.HL1, name: "Highlight on the photo" },
    { at: T.SWAP2, name: "Question 2, the slide" },
    { at: T.POP2, name: "Popover: slide 3" },
    { at: T.HL2, name: "Week 3 on the chart" },
    { at: T.SWAP3, name: "Question 3, the sheet" },
    { at: T.POP3, name: "Popover: the sheet" },
    { at: T.HL3, name: "Row 2 on the sheet" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1000, 2400, 4600, 6000, 8000, 10400, 13000, 15800, 17400, 19200, 21000],
  poster: 10400,
  Scene: C3Scene,
};
