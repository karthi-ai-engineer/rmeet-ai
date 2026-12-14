// M9 · A quick brief before each meeting · library · Email & calendar (scripts v4, 10-video-scripts.md).
// 15 minutes before a meeting, Max posts a short brief in the meeting's own chat: what's on, what was decided lately,
// the files you'll need; when it starts, one click to join.
//
// Truth (12-truth-sheet 1.12, §2 "brief pill", §4 row M9), checked in the code (read only):
// - max/meetings/briefs.py: a workflow, not an agent run. Posted `lead_min` = 15 min before the start (limits.toml
//   [briefs], a setting), ONE card in the MEETING CHAT (its live members are the audience: everyone invited sees the
//   same card, no 1:1). Nothing to say -> no brief. Every line only from places every member of that chat may see.
// - max/teams/brief_cards.py: head "📅 {subject} · {HH:MM zone}" (zone left out, scripts v4) + the pill "Starts in
//   **15 min**" (Container style accent) -> "Started · **Join now**" -> "Ended"; people line (coming people, organizer
//   first); separator; blocks Agenda · Open items · Decided lately · Related files (an empty block is left out; this
//   meeting has no open items); foot "You get this because you're invited · only from places everyone in this chat may
//   see"; action **Join meeting**. "No briefs for this series" is only in the organizer's (Prince's) view: Rachitaa
//   is the viewer, so she sees only Join meeting.
// - Lines: decision "📌 {what} · {Wed 2 Dec}" with the words as a link to the message; file "📄 {name} · changed
//   {Wed 2 Dec}" with the name as a link (day_text: "Wed 2 Dec", no leading zero). The countdown is edited at most once
//   a minute (briefs.py countdown).
// - The card is code text (the agenda is the invite's own lines; only a long invite is shortened by the AI): no "AI
//   generated" label.
//
// World (world/facts.yaml k103, the meeting the e2e brief test uses): Pricing weekly, Wed 9 Dec 14:00, organizer
// Prince, people Prince, Rachitaa, Karthi; invite agenda "Memory prices this month" · "Quotes sent before the price
// change"; the brief must carry the 2 Dec price decision (e205, logged earlier with "Log it": the log starts empty);
// the related file is Memory price review.pptx in Product Planning › Pricing (v1, Wed 2 Dec).
//
// Changes from the script:
// - Agenda line 1 "Memory prices this month" (script: "Parts prices this month") and the file "Memory price
//   review.pptx · changed Wed 2 Dec" (script: "Parts price review.pptx · changed Tue 1 Dec"): the world's real invite
//   and file. The script's file does not exist; the parts price sheet is in Procurement, where none of the three is,
//   so a brief may never show it.
// - The decision reads "All desktop models go up 5% …" (the world's decision says desktop models).
// - The foot's privacy half gets its own beat ("Only from chats and files everyone can see."), a real rule of the brief
//   (said plainly: "places" was vague by ear, ninth review; the card keeps its own words).
// - Join meeting is pressed (not only hovered: viewer review 16, "clicks that never happen"); the end card follows.
// - One close shot of the whole message instead of two 1.8× pans: the brief is nearly square, so a pan would only
//   crop it; the focus moves from block to block instead (rack focus), and the camera stays still while people read.
// - About 20 s, not 14 s: real reading holds on the brief (a two-line decision, the foot).
//
// Voice-over (tools/make_voice.py, M9.audio.json), Max in first person, one per beat (captions are their short form,
// "Max" for "I"); the end card is silent. The lead time is a setting (default 15 min), so the voice says no time:
//   T.SAY1 "Before each meeting, I post a quick brief in the meeting's chat."         (the brief lands)
//   T.SAY2 "What's on, and what the team decided lately."                            ("What's on" = the agenda lit,
//                                                                                     "decided" ≈ T.HL_D sweep)
//   T.SAY3 "And the files you'll need."                                               (the focus moves; the file lit)
//   T.SAY4 "Only from chats and files everyone here can see."                         (the foot lit)
//   T.SAY5 "When it starts, one click to join."                                        ("click" = T.PRESS)
// Ninth review (must-fix): the click was followed by 2 s of nothing while he said "and you're in". Join meeting is an
// Action.OpenUrl to the meeting's join link (brief_cards.py): it opens Teams' own join screen (pre-join), not the call,
// so showing the call open would skip a step. Instead the voice and caption say "one click to join", the click lands
// on "click", and the end card follows ~0.9 s after the last word.
// Silence: the reading hold on the decision after line 2, and the calm "Started · Join now" after the press.
//
// Beats (ms): 0 the meeting chat "Pricing weekly", Wed 9 Dec 13:45 (chip) · 150 Max's brief lands (card.in) ·
// 4200 camera in on the message, Agenda + Decided lately in focus · 6000 sweep over the decision · 9000 the focus
// moves to Related files and the foot · 9350 sweep over the file · 11000 sweep over "only from places everyone in this
// chat may see" · 13900 camera back to the wide shot · 14900 time jump: chip "Wed 9 Dec, 14:00 · sped up", pill
// "Started · Join now" · 16250 Join meeting pressed · 16600 slow breath in · 17900 end card (silent).
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, enter, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./M9.audio.json";
import { AppWindow, DayLine, Msg, Swap, defocus, feedBox } from "../studio/ui";
import { AcCard } from "../studio/ui/approval-card";
import { BriefContent, BriefPill, pillWords, type BriefBlock, type BriefData } from "../studio/ui/m9-brief";
import "./M9.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  CARD_IN: 150,                 // Max's brief lands in the meeting chat (card.in, inner groups staggered)
  SAY1: 450,                    // line 1 / caption 1
  CAM_B: 4200,                  // camera in on the whole message (settles ≈ 5000); Agenda + Decided lately in focus
  SAY2: 5150,                   // line 2 / caption 2; the agenda lights up on "What's on"
  HL_D: 6000,                   // sweep over the decision (two lines)
  FOCUS_C: 9000,                // the focus moves down to Related files + the foot (no camera move)
  SAY3: 9200, HL_F: 9350,       // line 3 / caption 3; sweep over the file
  SAY4: 10850, HL_FT: 11000,    // line 4 / caption 4 (to ≈ 13740); sweep over "only from places everyone in this chat may see"
  CAM_D: 13900,                 // camera back to the wide shot (settles ≈ 14700); logo and chip come back
  CHIP_BACK: 14250,
  JUMP: 14900,                  // time.jump: chip 14:00 · sped up; the pill swaps to "Started · Join now"
  SAY5: 15100,                  // line 5 / caption 5 (to ≈ 16990)
  CUR_IN: 15250, CUR_GO: 15300, PRESS: 16250,   // the press on "click" (≈ SAY5 + 1.1-1.3 s in say5.wav)
  PUSH: 16600,                  // the slow breath in (calm payoff) after the click
  END: 17900,                   // ~0.9 s after line 5 ends
};
const DURATION = T.END + KIT.endCard.holdMs;     // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- voice-over (M9.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "say1", at: T.SAY1 },   // "Before each meeting, I post a quick brief in the meeting's chat."  (no fixed lead time: a setting)
  { id: "say2", at: T.SAY2 },   // "What's on, and what the team decided lately."  ("decided" ≈ the sweep, T.HL_D)
  { id: "say3", at: T.SAY3 },   // "And the files you'll need."
  { id: "say4", at: T.SAY4 },   // "Only from chats and files everyone here can see."
  { id: "say5", at: T.SAY5 },   // "When it starts, one click to join."  ("click" = T.PRESS)
];

// ---------------------------------------------------------------- words (code texts, truth sheet 1.12; world k103)
const BRIEF: BriefData = {
  subject: "Pricing weekly",
  time: "14:00",
  people: "Prince, Rachitaa, Karthi",
  agenda: ["Memory prices this month", "Quotes sent before the price change"],
  decisions: [{ what: "All desktop models go up 5% from Wed 6 Jan; earlier quotes keep the old price", when: "Wed 2 Dec" }],
  files: [{ name: "Memory price review.pptx", changed: "Wed 2 Dec" }],
  foot: ["You get this because you're invited", "only from places everyone in this chat may see"],
};
const PILL_A = "Starts in 15 min";
const PILL_B = "Started · Join now";

const CUES: Cue[] = [
  { text: "Before each meeting, a quick brief.", from: T.SAY1, to: T.CAM_B },
  { text: "What's on, and what was decided.", from: T.SAY2, to: T.FOCUS_C },
  { text: "The files you'll need.", from: T.SAY3, to: T.SAY4 },
  { text: "Only from chats and files everyone can see.", from: T.SAY4, to: T.CAM_D },
  { text: "When it starts, one click to join.", from: T.SAY5, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// A tall window: the camera never shows its composer (the brief is the whole story), so the wide shot can hold the
// top bar ("Pricing weekly", Chat) and the whole brief at a readable size, with the logo, chip and voice label on the
// yellow above it.
const WIN9 = { x: 130, y: 40, w: 700, h: 600, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN9);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + the card's margin 4
const CARD_W = 500;
const DAY_TOP = 8;
const MSG_TOP = DAY_TOP + 30 + 6;
const WIDE = { top: 46, bottom: 460 };   // the wide shot: window top and brief bottom on screen (units)
const CLOSE = { top: 40, bottom: 458 };  // the close shot: "Max · 13:45" and the brief's bottom on screen (units)

/** card.in group of each block (stagger 55 ms, at most 4 groups) */
const GROUP: Record<BriefBlock, number> = { head: 0, agenda: 1, decided: 1, files: 2, foot: 2, acts: 3 };

/** Soft focus per block ("the rest softly blurred"), one focus at a time in the close shot: first Agenda + Decided
 *  lately, then Related files + the foot (a rack focus: the new part sharpens first, the old one softens just after).
 *  Soft only after the camera has arrived; everything sharp again 350 ms before it pulls back. */
function softOf(t: number, b: BriefBlock): number {
  const soften = (a: number) => at(t, a, KIT.focus.ms, EASE.std);
  const sharpen = (a: number, ms = 300) => 1 - at(t, a, ms, EASE.std);
  const back = sharpen(T.CAM_D - 350);
  switch (b) {
    case "head": case "acts": return soften(T.CAM_B + 850) * back;
    case "files": case "foot": return soften(T.CAM_B + 850) * sharpen(T.FOCUS_C, 400);
    case "agenda": case "decided": return soften(T.FOCUS_C + 150) * back;
  }
}

/** enter() and defocus() together: opacities multiply. */
function merge(a: CSSProperties | undefined, b: CSSProperties | undefined): CSSProperties | undefined {
  if (!a) return b;
  if (!b) return a;
  return { ...a, ...b, opacity: Number(a.opacity ?? 1) * Number(b.opacity ?? 1) };
}

// ---------------------------------------------------------------- the scene
function M9Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured (block-local: the message block's top-left = 0, 0)
  const card = m.get("card", { x: BODY_X, y: NAME_H, w: CARD_W, h: 300 });
  const rel = (k: string, fb: Box): Box => {
    const b = m.get(k, { x: fb.x + card.x, y: fb.y + card.y, w: fb.w, h: fb.h });
    return { x: b.x - card.x, y: b.y - card.y, w: b.w, h: b.h };
  };
  const join = rel("join", { x: 15, y: 262, w: 110, h: 28 });
  const wA = m.get("pillA", { x: 0, y: 0, w: 110, h: 23 }).w;
  const wB = m.get("pillB", { x: 0, y: 0, w: 130, h: 23 }).w;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const cx0 = FEED.x + PADX + BODY_X, cy0 = FEED.y + MSG_TOP + NAME_H;      // the card's top-left in the world
    const W = (b: Box): Box => ({ x: cx0 + b.x, y: cy0 + b.y, w: b.w, h: b.h });
    const cardBottom = cy0 + card.h;
    // wide: the window's top edge at WIDE.top, the brief's bottom at WIDE.bottom (the caption sits on the feed below)
    const zW = (WIDE.bottom - WIDE.top) / (cardBottom - WIN9.y);
    const camW: Cam = { z: zW, cx: cx0 + CARD_W / 2, cy: WIN9.y + (stage.uh / 2 - WIDE.top) / zW };
    const camW0: Cam = { ...camW, z: zW * 0.975 };
    // B: the whole message closer (Max's avatar and "Max · 13:45" to the brief's bottom), between the voice label's
    // corner and the caption; the focus, not the camera, moves from block to block
    const msg: Box = { x: cx0 - BODY_X, y: cy0 - NAME_H, w: CARD_W + BODY_X, h: card.h + NAME_H };
    const zB = Math.min((CLOSE.bottom - CLOSE.top) / msg.h, (0.9 * stage.uw) / msg.w);
    const camB: Cam = { z: zB, cx: msg.x + msg.w / 2, cy: msg.y + (stage.uh / 2 - CLOSE.top) / zB };
    // E: after the click, a slow breath in on the brief (calm payoff); its bottom stays where it was, above the caption
    const zE = zW * 1.04;
    const camE: Cam = { z: zE, cx: camW.cx, cy: cardBottom - (WIDE.bottom - stage.uh / 2) / zE };
    const jb = W(join);
    const joinC = { x: jb.x + jb.w * 0.5, y: jb.y + jb.h * 0.58 };
    return { camW, camW0, camB, camE, joinC };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots: Shot[] = [
    { at: 0, cam: g.camW, s: { vd: 3, bounce: 0 } },          // a slow drift in while the brief lands
    { at: T.CAM_B, cam: g.camB, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_D, cam: g.camW, s: { vd: 0.75, bounce: 0 } },
    { at: T.PUSH, cam: g.camE, s: { vd: 2.6, bounce: 0 } },  // slow: starts only after the press has landed
  ];
  const cam: Cam = camAt(t, g.camW0, shots);
  setMotion((tt) => camSpeed(tt, g.camW0, shots, stage));

  // ------------------------------------------------ the brief at t
  const pIn = sp(t, T.CARD_IN, KIT.cardIn.spring);
  const inA = at(t, T.CARD_IN, KIT.cardIn.fadeMs, EASE.out);
  const groups = [0, 1, 2, 3].map((i) => enter(t, T.CARD_IN + 60 + i * KIT.cardIn.staggerMs));
  const st = (b: BriefBlock) => merge(groups[GROUP[b]], defocus(softOf(t, b), cam.z));
  const hl: Record<string, [number, number]> = {
    a0: [at(t, T.SAY2, 450, EASE.inOut), 1 - at(t, T.HL_D, KIT.highlight.outMs, EASE.std)],        // "What's on"
    a1: [at(t, T.SAY2 + 150, 550, EASE.inOut), 1 - at(t, T.HL_D, KIT.highlight.outMs, EASE.std)],
    d0: [at(t, T.HL_D, 900, EASE.inOut), 1 - at(t, T.FOCUS_C, KIT.highlight.outMs, EASE.std)],
    f0: [at(t, T.HL_F, 650, EASE.inOut), 1 - at(t, T.CAM_D, KIT.highlight.outMs, EASE.std)],
    foot: [at(t, T.HL_FT, 800, EASE.inOut), 1 - at(t, T.CAM_D, KIT.highlight.outMs, EASE.std)],
  };

  // the pill: the box widens first (the new words are longer), then the words crossfade (card.status)
  const k = KIT.cardStatus;
  const pillW = mix(wA, wB, sp(t, T.JUMP - 120, k.widthSpring));
  const aOut = 1 - at(t, T.JUMP + 60, k.swapMs * 0.75, EASE.std);
  const bIn = at(t, T.JUMP + 140, k.swapMs, EASE.out);
  const pill = <BriefPill w={pillW} items={[{ node: pillWords(PILL_A), a: aOut }, { node: pillWords(PILL_B), a: bIn }]} />;

  // ------------------------------------------------ cursor: in from the right along the button row (the empty strip
  // under the foot, so it never crosses text), rests on Join meeting, presses
  const cur = cursorAt(t, { x: g.joinC.x + 300, y: g.joinC.y + 6 }, [{ at: T.CUR_GO, dur: 700, to: g.joinC }]);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 520, 220, EASE.std));

  // ------------------------------------------------ the logo and the chip: on the wide shots only (zoomed in, the
  // window covers the frame's top-left corner)
  const logoA = Math.min(1, 1 - at(t, T.CAM_B, 250, EASE.std) + at(t, T.CHIP_BACK - 100, 300, EASE.out));
  const chip = Math.min(at(t, 150, 300, EASE.decel), 1 - at(t, T.CAM_B, 250, EASE.std) + at(t, T.CHIP_BACK, 300, EASE.out));
  const fast = at(t, T.JUMP + 350, 250, EASE.out);

  const block = (y: number, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${y}px)${more ? " " + more : ""}`,
  });

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <AppWindow title="Pricing weekly" tabs={["Chat", "Files"]} win={WIN9} z={cam.z}
            composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
            {t >= T.CARD_IN && (
              <>
                <div style={block(DAY_TOP, { opacity: inA })}><DayLine>Today</DayLine></div>
                <div style={block(MSG_TOP, { opacity: inA, transformOrigin: "0 100%" },
                  `translateY(${KIT.cardIn.dy * (1 - pIn)}px) scale(${mix(KIT.cardIn.scaleFrom, 1, pIn)})`)}>
                  <Msg who="M" name="Max · 13:45">
                    <AcCard className="m9-card" style={{ width: CARD_W }}>
                      <BriefContent t={t} d={BRIEF} pill={pill} st={st} hl={hl} joinAt={T.PRESS} />
                    </AcCard>
                  </Msg>
                </div>
              </>
            )}
          </AppWindow>
          <Cursor p={cur} t={t} pressAt={[T.PRESS]} opacity={curA} />
        </Camera>

        {/* the small logo, top left of the frame (top right is the voice label's); the chip beside it */}
        {logoA > 0.001 && <Logo x={12} y={14} track="mail" style={{ opacity: logoA }} />}
        {chip > 0.001 && (
          <p className="st-when m9-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>
            <Swap t={t} items={[{ at: -1, node: <>Wed 9 Dec, 13:45</> }, { at: T.JUMP, node: <>Wed 9 Dec, 14:00</> }]} />
            {fast > 0 && (
              <span className="m9-fast" style={{ opacity: fast }}>
                <svg width="13" height="9" viewBox="0 0 13 9" aria-hidden="true"><path d="M0 0 L6 4.5 L0 9 Z M6.5 0 L12.5 4.5 L6.5 9 Z" fill="currentColor" /></svg>
                sped up
              </span>
            )}
          </p>
        )}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="mail" line="Walk into every meeting ready." />
      <VoiceNote stage={stage} />

      {/* layout probe: the message block in its final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div style={{ width: COL }}>
          <Msg who="M" name="Max · 13:45">
            <AcCard className="m9-card" innerRef={m.mark("card")} style={{ width: CARD_W }}>
              <BriefContent t={0} d={BRIEF} pill={<BriefPill w={wA} items={[{ node: pillWords(PILL_A), a: 1 }]} />}
                mk={(key) => m.mark(key)} />
            </AcCard>
          </Msg>
        </div>
        <span ref={m.mark("pillA")} className="m9b-pill is-probe"><span className="m9b-pilltxt">{pillWords(PILL_A)}</span></span>
        <span ref={m.mark("pillB")} className="m9b-pill is-probe" style={{ top: 40 }}><span className="m9b-pilltxt">{pillWords(PILL_B)}</span></span>
      </div>
    </>
  );
}

export const M9: ClipDef = {
  id: "M9",
  title: "A quick brief before each meeting",
  track: "mail",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Meeting chat, 13:45" },
    { at: T.CARD_IN, name: "The brief lands" },
    { at: T.CAM_B, name: "Camera: the message, closer (Agenda + Decided lately in focus)" },
    { at: T.HL_D, name: "Sweep: the decision" },
    { at: T.FOCUS_C, name: "Focus: Related files + foot" },
    { at: T.HL_F, name: "Sweep: the file" },
    { at: T.HL_FT, name: "Sweep: only from places everyone may see" },
    { at: T.CAM_D, name: "Camera: back to the wide shot" },
    { at: T.JUMP, name: "Jump: 14:00, Started · Join now" },
    { at: T.PRESS, name: "Join meeting" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 600, 2500, 5300, 7200, 9800, 12300, 14300, 15300, 16300, 17900, 19600],
  poster: 2800,
  Scene: M9Scene,
};
