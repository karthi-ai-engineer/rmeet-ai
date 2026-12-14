// C8 · "What do you know about me?" · library · Memory you control (scripts v4, 10-video-scripts.md).
// Max learns work facts about you; you see every one with where it came from, can delete any, and can switch
// learning off. Texts: truth sheet 12 (1.13; §4 row C8; §5 "nightly-learning help line" = not drawn), copied from the
// code: max/teams/cards.py my_memory (title, subtitle, rows, "Learning facts about you: on", buttons),
// max/agent/memory_cards.py (_my_facts source line "as of {YYYY-MM-DD} · from {who} in {place}", the Delete note).
// Facts are the script's (expected, AI words), from memory scenarios M01, M04, M10, M09, M12 (world/facts.yaml).
// Rows are newest first, as the card sorts them. Places: channels "Team > Channel"; the group chat "New model sync";
// Rachitaa's 1:1 chat with Max has no topic, so Max names it "Chat: Rachitaa" (max/knowledge/read.py _chat_place).
// Story day Wed 9 Dec 2026. Her 1:1 chat with Max, the question already sent.
//
// A click updates the same card in place (truth rules): Delete takes the row away and the note appears under
// "Learning facts about you: on". The chat stays scrolled to the bottom, so the card keeps its foot still and
// everything above the deleted row slides down (bottom-anchored, as Teams keeps a chat at its newest message).
//
// Voice-over (research 19): Max narrates, first person (C8.audio.json); each caption is the short form of its line.
// The opening shots frame her question, the title and all five facts ABOVE the caption pill (it used to cover the
// last rows); only the card's foot (not yet the subject) sits softly under it, and the later shots keep the window's
// bottom edge above the pill.
//
// Beats (ms): 0 hook, the card comes in under her question · 2700 camera on the five facts · 4900 the source lines
// light up one by one ("where I learned it") · 7000 camera on the last row and the foot · 9550 Delete pressed (on
// "Delete") · 9670 the row leaves, the note comes in · 10900 camera on the note and the switch · 13600 "Learning
// facts about you: on" lights up ("I learn work facts…") · 16100 cursor rests on "Turn learning off" (no click) on
// "turn that off" · 18170 end card.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, unionBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C8.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, enter, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AppWindow, DayLine, Msg, defocus, feedBox } from "../studio/ui";
import { OwnMsg } from "../studio/ui/dm";
import { MemoryCard, MemoryNote, type MemFact } from "../studio/ui/memory-card";
import "./C8.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  CARD_IN: -200,                                  // the card is already coming in on the first frame (hook)
  CAM_LIST: 2700, HL: 4900, HL_OUT: 6900,        // captions change only once the camera has settled
  CAM_ROW: 7000, CUR_IN: 8600, CUR_GO: 8650, PRESS: 9550,
  GONE: 9670,                                     // the row fades (150 ms), then collapses (250 ms) as the note comes in
  CAM_FOOT: 10900,                                // ~1.2 s of calm on the result before the camera moves
  HL2: 13600, CUR2_IN: 15350, CUR2_GO: 15400, HOVER: 16100,
  END: 18170,
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line; the line, the call to action

// ---------------------------------------------------------------- voice-over (C8.audio.json)
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "ask", at: 300 },                        // "Ask me what I know about you."
  { id: "facts", at: T.CAM_LIST + 850 },         // "Only work facts, each with where I learned it." (sources light up on "where")
  { id: "delete", at: T.CAM_ROW + 950 },         // "Don't want me to keep one? Delete it."  (pressed on "Delete")
  { id: "again", at: T.GONE + 630 },             // "I won't learn it again, unless you tell me yourself."  (the note's words)
  { id: "off", at: T.HL2 },                      // "I learn work facts about you. Only you can turn that off."  (cursor on "turn that off")
  { id: "end", at: T.END + KIT.endCard.sayMs },  // "Max. Your AI teammate in Teams."
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (code texts, truth sheet 1.13)
const QUESTION = "What do you know about me?";
const FACTS: MemFact[] = [
  { value: "Owns the launch post", asOf: "as of 2026-12-02", source: "from Prince in Product Planning > New models" },
  { value: "Handles Harbor University (took it over from Omar)", asOf: "as of 2026-12-01", source: "from Omar Haddad in Sales > Big accounts" },
  { value: "Sends Northwind the new date with the quote by Mon 14 Dec", asOf: "as of 2026-11-30", source: "from Rachitaa in New model sync" },
  { value: "Wants dates with the weekday", asOf: "as of 2026-11-27", source: "from Rachitaa in Chat: Rachitaa" },
  { value: "Is preparing a bid for Larkspur Hotels", asOf: "as of 2026-11-26", source: "from Rachitaa in Chat: Rachitaa" },
];
const LAST = FACTS.length - 1;                    // the row that is deleted (Larkspur)
const NOTE = "Deleted. I won’t learn it again unless you say it yourself.";
// captions: the short form of each spoken line, in with its voice
const CUES: Cue[] = [
  { text: "What does Max know about you? Just ask.", from: 100, to: AT.facts },
  { text: "Work facts only, each with where it came from.", from: AT.facts, to: AT.delete },
  { text: "Don’t want it kept? Delete it.", from: AT.delete, to: AT.again },
  { text: "Max won’t learn it again, unless you tell him.", from: AT.again, to: AT.off },
  { text: "Max learns work facts about you. Only you can turn it off.", from: AT.off, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// A narrower 1:1 window than look D's default, so her question (right) and Max's card (left) fit one close shot.
// Its height fits the whole card: the camera pans down the card instead of the chat scrolling.
const WIN0 = { x: 120, y: 27, w: 720, h: 0, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox({ ...WIN0, h: 1000 });       // x, y, w only (h depends on the card, see g.win)
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + card margin 4
const CARD_W = 560;
const DAY_TOP = 10;
const Q_TOP = DAY_TOP + 32;
const GAP = 14;
const HL_COLOR = (a: number) => `rgb(214 41 111 / ${0.16 * a})`;  // the memory track's pink, ~16 %
const EDGE = 0.83;               // close shots on the foot: the window's bottom edge at 83 % of the frame (caption on the pink)

/** Focus (the rest softly blurred), only while the camera is still: soft after the camera has arrived, sharp again
 *  before it moves (a blur on moving text draws stepped, doubled text). */
const FOCUS: { at: number; to: 0 | 1; keys: string[] }[] = [
  { at: -1000, to: 1, keys: ["foot"] },                     // hook and list: the foot under the caption recedes
  { at: T.CAM_ROW - 450, to: 0, keys: ["foot"] },
  { at: T.CAM_FOOT + 750, to: 1, keys: ["chrome", "above", "rows"] },
];
function soft(t: number, k: string): number {
  let f = 0;
  for (const e of FOCUS) if (e.keys.includes(k)) f = mix(f, e.to, at(t, e.at, KIT.focus.ms, EASE.std));
  return f;
}

const Composer = () => <div className="st-compose-box"><span className="st-ph">Type a message</span></div>;

// ---------------------------------------------------------------- the scene
function C8Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const qH = m.get("q", { x: 0, y: 0, w: COL, h: 58 }).h;
  const qb = m.get("qb", { x: COL - 220, y: 20, w: 220, h: 38 });
  const cardH = m.get("card", { x: 0, y: 0, w: CARD_W, h: 380 }).h;
  const head = m.get("head", { x: 13, y: 13, w: CARD_W - 32, h: 56 });
  const rows = FACTS.map((_, i) => m.get(`row${i}`, { x: 16, y: 69 + i * 50, w: CARD_W - 32, h: 50 }));
  const learn = m.get("learn", { x: 16, y: 320, w: CARD_W - 32, h: 32 });
  const acts = m.get("acts", { x: 16, y: 352, w: CARD_W - 32, h: 37 });
  const off = m.get("off", { x: 16, y: 363, w: 120, h: 26 });
  const all = m.get("all", { x: 143, y: 363, w: 190, h: 26 });
  const learnTxt = m.get("learnTxt", { x: 16, y: 334, w: 190, h: 18 });
  const del = m.get(`del${LAST}`, { x: 480, y: 280, w: 60, h: 26 });
  const note = m.get("note", { x: 0, y: 0, w: 340, h: 20 });
  const rowH = rows[LAST].h, noteH = note.h;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const slot = Q_TOP + qH + GAP;
    const cardTop = slot + NAME_H;
    const feedH = cardTop + cardH + 18;
    const win = { ...WIN0, h: WIN0.top + feedH + WIN0.composer };
    const co = { x: FEED.x + PADX + BODY_X, y: FEED.y + cardTop };           // the card's origin (world)
    const w = (b: Box, dy = 0): Box => ({ x: co.x + b.x, y: co.y + b.y + dy, w: b.w, h: b.h });
    const qbW: Box = { x: FEED.x + PADX + qb.x, y: FEED.y + Q_TOP + qb.y, w: qb.w, h: qb.h };
    const actsW = w(acts);
    const offW = w(off), delW = w(del);   // measured in card coordinates (boxIn sums the whole offset chain)

    // hook: her question, the title and all five facts, kept above the caption pill (freeH: the frame's top 80 %;
    // the pill starts at ~87 %), so no fact sits under it
    const above = { freeH: stage.uh * 0.8, screenY: 0.43 };
    const avatar: Box = { x: FEED.x + PADX, y: FEED.y + slot, w: 30, h: 30 };
    const camHook = frameBox(unionBox(qbW, avatar, w(head), ...rows.map((r) => w(r))), stage, { fill: 0.94, ...above });
    const camHook0: Cam = { ...camHook, z: camHook.z * 0.96 };
    // the five facts, with the title above them (a little closer; still above the pill)
    const name: Box = { x: co.x, y: FEED.y + slot, w: 80, h: 16 };          // "Max · 09:12", so the card reads as his
    const camList = frameBox(unionBox(name, w(head), ...rows.map((r) => w(r))), stage, { fill: 0.96, ...above });
    // the last fact and the card's foot (the note will come in here)
    const winBottom = win.y + win.h;
    const onEdge = (c: Cam): Cam => ({ ...c, cy: winBottom - (EDGE * stage.uh - stage.uh / 2) / c.z });
    const camRow = onEdge(frameBox(unionBox(w(rows[LAST]), w(learn), actsW), stage, { fill: 0.9, maxZ: 1.95 }));
    // after the delete: the learning line (moved up by the note), the note, the two buttons
    const noteW: Box = { x: actsW.x, y: actsW.y - noteH, w: note.w, h: noteH };
    const camFoot0 = onEdge(frameBox(unionBox(w(learnTxt, -noteH), noteW, w(off), w(all)), stage, { fill: 0.8, maxZ: 2.1 }));
    const camFoot: Cam = { ...camFoot0, cx: camFoot0.cx + 8 };   // keeps the window's rail fully out of the frame
    const delC = { x: delW.x + delW.w * 0.52, y: delW.y + delW.h * 0.62 };
    const offC = { x: offW.x + offW.w * 0.55, y: offW.y + offW.h * 0.62 };
    return { slot, cardTop, win, co, camHook, camHook0, camList, camRow, camFoot, delC, offC };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots: Shot[] = [
    { at: 0, cam: g.camHook, s: { vd: 3.0, bounce: 0 } },      // a slow drift in on the card
    { at: T.CAM_LIST, cam: g.camList, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_ROW, cam: g.camRow, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_FOOT, cam: g.camFoot },
  ];
  const cam: Cam = camAt(t, g.camHook0, shots);
  setMotion((tt) => camSpeed(tt, g.camHook0, shots, stage));

  // ------------------------------------------------ the card at t
  // card.in: the box springs up and in, the inside comes in in four small groups (55 ms apart)
  const cin = sp(t, T.CARD_IN, KIT.cardIn.spring);
  const cinA = at(t, T.CARD_IN, KIT.cardIn.fadeMs, EASE.out);
  const grp = (k: number) => enter(t, T.CARD_IN + 90 + KIT.cardIn.staggerMs * Math.min(k, 3));
  // the delete: the row fades, then collapses while the note comes in; the foot stays where it is
  const fade = at(t, T.GONE, 150, EASE.std);
  const col = at(t, T.GONE + 150, 250, EASE.std);
  const noteA = at(t, T.GONE + 250, 220, EASE.out);
  const shiftAbove = rowH * col - noteH * col;         // header and the rows above: down by the row, up by the note
  const shiftFoot = -noteH * col;                      // the learning line and the last row: up by the note
  const tr = (dy: number, extra?: CSSProperties): CSSProperties => ({ transform: dy ? `translateY(${dy}px)` : undefined, ...extra });
  const fsoft = (k: string) => defocus(soft(t, k), cam.z);
  const rowSoft = (i: number) => defocus(Math.max(soft(t, "rows"), i >= 3 ? soft(t, "low") : 0), cam.z);
  const join = (a?: CSSProperties, b?: CSSProperties): CSSProperties => {
    const o = { ...a, ...b };
    if (a?.opacity !== undefined && b?.opacity !== undefined) o.opacity = Number(a.opacity) * Number(b.opacity);
    if (a?.transform && b?.transform) o.transform = `${a.transform} ${b.transform}`;
    return o;
  };

  const srcHl = (i: number) => {
    const p = at(t, T.HL + i * 70, KIT.highlight.inMs, EASE.out);
    return { p, color: HL_COLOR(1 - at(t, T.HL_OUT + i * 40, KIT.highlight.outMs, EASE.std)) };
  };
  const learnHl = { p: at(t, T.HL2, KIT.highlight.inMs, EASE.out), color: HL_COLOR(1) };

  const delHover = at(t, T.CUR_GO + 520, 150, EASE.out);
  const offHover = at(t, T.HOVER, 150, EASE.out);

  // cursor: to Delete, press, leave; later to "Turn learning off" and rest there (no click)
  const cur1 = cursorAt(t, { x: g.delC.x + 150, y: g.delC.y + 70 }, [{ at: T.CUR_GO, dur: 600, to: g.delC }]);
  const cur1A = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 420, 200, EASE.std));
  const cur2 = cursorAt(t, { x: g.offC.x + 170, y: g.offC.y + 46 }, [{ at: T.CUR2_GO, dur: 650, to: g.offC }]);
  const cur2A = at(t, T.CUR2_IN, KIT.cursor.fadeMs);

  const blk = (top: number, extra?: CSSProperties): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, transform: `translateY(${top}px)`, ...extra,
  });

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <AppWindow title="Max" tabs={["Chat", "Files"]} win={g.win} chrome={soft(t, "chrome")} z={cam.z} composer={<Composer />}>
            <div style={blk(DAY_TOP + shiftAbove, fsoft("above"))}><DayLine>Today</DayLine></div>
            <div style={blk(Q_TOP + shiftAbove, fsoft("above"))}><OwnMsg time="09:12">{QUESTION}</OwnMsg></div>
            <div style={blk(g.slot)}>
              <Msg who="M" name="Max · 09:12" style={tr(shiftAbove, fsoft("above"))}>{null}</Msg>
              <div style={{ position: "absolute", left: BODY_X, top: NAME_H,
                opacity: cinA, transform: `translateY(${KIT.cardIn.dy * (1 - cin)}px) scale(${mix(KIT.cardIn.scaleFrom, 1, cin)})`,
                transformOrigin: "0 0" }}>
                <MemoryCard t={t} facts={FACTS} width={CARD_W}
                  box={{ top: shiftAbove, h: cardH - shiftAbove }}
                  head={join(join(grp(0), tr(shiftAbove)), fsoft("rows"))}
                  row={(i) => i === LAST
                    ? join(join(grp(3), tr(shiftFoot, { opacity: 1 - fade, visibility: fade >= 1 ? "hidden" : undefined })), fsoft("low"))
                    : join(join(grp(i + 1), tr(shiftAbove)), rowSoft(i))}
                  src={srcHl}
                  learn={join(join(grp(3), tr(shiftFoot)), fsoft("foot"))}
                  learnHl={learnHl}
                  acts={join(grp(3), fsoft("foot"))}
                  note={noteA > 0 ? NOTE : undefined}
                  noteStyle={{ opacity: noteA, transform: `translateY(${4 * (1 - noteA)}px)` }}
                  del={{ i: LAST, hover: delHover, at: T.PRESS }}
                  off={{ hover: offHover }} />
              </div>
            </div>
          </AppWindow>

          <Logo x={24} y={23} track="memory" />
          <Cursor p={cur1} t={t} pressAt={[T.PRESS]} opacity={cur1A} />
          <Cursor p={cur2} t={t} opacity={cur2A} />
        </Camera>
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="memory" line="Your facts, in your hands." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the blocks in their first state, measured once (each block at 0,0 of the probe) */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("q")} style={{ width: COL }}>
          <OwnMsg time="09:12" bubbleRef={m.mark("qb")}>{QUESTION}</OwnMsg>
        </div>
        <div style={{ width: CARD_W }}><MemoryCard t={0} facts={FACTS} width={CARD_W} mk={m.mark} /></div>
        <div style={{ width: CARD_W }}><MemoryNote innerRef={m.mark("note")}>{NOTE}</MemoryNote></div>
      </div>
    </>
  );
}

export const C8: ClipDef = {
  id: "C8",
  title: "What do you know about me?",
  track: "memory",
  formats: ["16x9"],
  duration: DURATION,
  beats: [
    { at: 0, name: "Hook: the card under her question" },
    { at: T.CAM_LIST, name: "Camera: the five facts" },
    { at: T.HL, name: "Source lines light up" },
    { at: T.CAM_ROW, name: "Camera: last fact + foot" },
    { at: T.PRESS, name: "Delete" },
    { at: T.GONE, name: "Row leaves, note comes in" },
    { at: T.CAM_FOOT, name: "Camera: note + switch" },
    { at: T.HL2, name: "Learning facts about you: on" },
    { at: T.HOVER, name: "Cursor rests on Turn learning off" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1500, 3600, 5400, 7800, 9600, 10100, 12000, 14000, 16400, 18700, 20900],
  poster: 5400,
  audio: cuesOf(V, LINES),
  Scene: C8Scene,
};
