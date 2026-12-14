// C10 · Edit or delete: Max keeps up · library · Memory you control (scripts v4, 10-video-scripts.md).
// Delete a post and Max stops using it; fix a post and he uses the new text.
//
// Truth (12-truth-sheet §4 row C10, checked in max/): a delete or an edit in Teams reaches Max as a Graph change note
// (max/knowledge/sync.py: notes saved at once, worked off by one worker, deletes first, the newest version fetched,
// the index refreshed; agreed limit 30 s, tests/e2e/test_live_updates_e2e.py). A deleted message is never in a search
// piece again and leaves summaries and facts (max/knowledge/pieces.py:_alive, max/memory/forget.py); an edited one is
// searched only with its newest text (pieces.py:_line). So the clip shows only that: she deletes and fixes at 10:40,
// asks a minute later (10:41), and the answer uses neither the deleted post nor the old "gate 3". No speed is claimed
// ("instantly", a timer): the one-minute gap is honest. "This message has been deleted." and "Edited" are Teams' own
// words; the ⋯ menu is drawn with Teams' two words Edit and Delete only. Max's answer is AI words (expected), from the
// world's test facts F240 (Kestrel: still "Proposal" in the pipeline sheet, never "KG-5530") and F233 (gate 7, never
// gate 3). In a channel Max shows the Working card (truth 1.2); its search steps are AI words (expected).
// World: the Kestrel post is Omar's (e612) and the gate post Rachitaa's (e605); the clip makes both Rachitaa's
// (script v3 answer 8) and shortens the gate post to the script's words (no place names).
//
// Changes from the script, with reasons:
// - ONE question after both fixes ("@Max did Kestrel sign? Which gate for Northwind?"), not one after each. Then the
//   proof sits in one still frame: the deleted post, the edited post, her question and Max's answer to both, read
//   together (two Q&A pairs would scroll the edited post out of view before its answer, and need two pans).
// - The edit is shown as Teams does it (⋯ → Edit, the post becomes an edit box, "3" selected, "7" typed, ✓), not as
//   a drawn strike-through: real, and just as clear. Teams' "Edited" then sits after the time.
// - Captions: "Posted by mistake? Delete it." · "Got a detail wrong? Fix it." · "Then ask Max." · "Max forgets what
//   you deleted…" · "…and uses what you fixed." (the script's four ideas; "He" → "Max" for sound-off viewers).
// - The end card is silent (Karthi, 10 Dec 2026): no end line, DURATION = T.END + KIT.endCard.holdMs.
//
// Voice-over (research 19; tools/make_voice.py, C10.audio.json), first person; the real starts are LINES below:
//   AT 300      "Posted something by mistake? Just delete it."   ("delete" ≈ the press on Delete, T.DEL)
//   AT 2450     "Got a detail wrong? Fix it."                    (cursor to the gate post; ends before "7" is typed)
//   AT 7300     "Then ask me."                                    (her question rises in; silence while it is read)
//   AT 9800     "I forget what you deleted,"                      (the answer lands; marker on "No, …proposal stage")
//   AT 12000    "and use what you fixed."                         ("fixed" ≈ the marker on both "gate 7")
// Silence while she selects and types (4.2-5.8 s), while the question is read (7.7-9.6 s) and on the calm push.
//
// Beats (ms): 0 her post "Kestrel signed! Order KG-5530." with Teams' ⋯ menu open, the cursor on Delete · 1700 Delete
// · 1850 "This message has been deleted." · 2500 cursor to the gate post's ⋯ · 3150 menu (upward: last post) · 3700
// Edit · 3850 the post becomes an edit box · 4500 "3" selected (double-click) · 4950 "7" typed · 5600 ✓ · 5750 the
// post reads "gate 7", "Edited" · 6300 camera widens · 7150 her question · 7550 Working card · 9650 the card turns into
// the answer · 9950 marker: deleted ↔ "No, …proposal stage" · 12000 marker: "gate 7" in the post ↔ in the answer ·
// 12700 slow push in (the calm payoff) · 15700 end card (silent) · 18300 clip end.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C10.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, caretOn, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import {
  AnswerContent, AppWindow, Bubble, Cite, DayLine, Mention, Msg, WorkingCard, defocus, feedBox, type WorkStep,
} from "../studio/ui";
import { C10EditActions, C10HoverBar, C10Menu } from "../studio/ui/c10-edit-delete";
import "./C10.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  DEL: 1700,          // Delete pressed (the menu is open from frame 0, the cursor resting on Delete; the post read 1.7 s)
  GONE: 1850,         // the post turns into Teams' "This message has been deleted."
  CUR_GATE: 2500,     // the cursor leaves for the gate post's ⋯
  BAR2: 2850,         // the hover bar on the gate post (the cursor has entered its row)
  MENU2: 3150,        // ⋯ menu opens (upward: it is the last post)
  CUR_EDIT: 3250,     // cursor to Edit
  EDIT: 3700,         // Edit pressed
  BOX: 3850,          // the post becomes an edit box (ring, ✕ ✓, caret)
  CUR_3: 3950,        // cursor to the "3"
  SEL: 4500,          // double-click on "3" (presses at SEL - 140 and SEL): selected
  TYPE7: 4950,        // "7" typed over the selection
  CUR_DONE: 5050,     // cursor to ✓
  DONE: 5600,         // ✓ pressed
  EDITED: 5750,       // the box closes: "…gate 7." and Teams' "Edited"
  CAM_B: 6300,        // camera widens to the whole conversation (settles ≈ 7000)
  Q: 7150,            // her question rises in (10:41)
  WORK: 7550,         // Max's Working card (channel: card, no typing dots)
  STEP2: 8550,        // its second search
  ANS: 9650,          // the card turns into the answer (the question has had 2.5 s on its own)
  MARK1: 9950,        // marker: the deleted post ↔ "No, Kestrel is still at the proposal stage"
  MARK2: 12000,       // marker: "gate 7" in the edited post ↔ in the answer
  PUSH: 12700,        // the slow push in (the calm payoff), once the second marker is in
  END: 15700,         // the answer readable 6 s; each half under its marker ≥ 2 s
};
const DURATION = T.END + KIT.endCard.holdMs;   // silent end card (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- voice-over (C10.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "delete", at: 250 },          // "Posted by mistake? Delete it."  ("Delete" ≈ the press on Delete, T.DEL)
  { id: "fix", at: 2780 },            // "Got a detail wrong? Fix it."  (ends before "7" is typed)
  { id: "ask", at: T.Q + 150 },       // "Then ask me."  (her question rises in; silence while it is read)
  { id: "forget", at: T.ANS + 150 },  // "I forget what you deleted,"  (the answer lands; the first marker)
  { id: "use", at: T.MARK2 - 300 },   // "and use what you fixed."  ("fixed" ≈ the marker on both "gate 7")
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (truth sheet + script)
const OLD = "Harbor University notes are in the pipeline sheet.";   // context only (softened)
const KES = "Kestrel signed! Order KG-5530.";
const DELETED = "This message has been deleted.";        // Teams' own
const GATE_HEAD = "Northwind deliveries go to ";
const QUESTION = "did Kestrel sign? Which gate for Northwind?";
const STEPS: WorkStep[] = [
  { at: T.WORK, doing: "searching “Kestrel signed”…", n: 1 },
  { at: T.STEP2, doing: "searching “Northwind gate”…", n: 2 },
];
const CUES: Cue[] = [
  { text: "Posted by mistake? Delete it.", from: 200, to: AT.fix },
  { text: "Got a detail wrong? Fix it.", from: AT.fix, to: 6050 },
  { text: "Then ask Max.", from: AT.ask, to: AT.forget },
  { text: "Max forgets what you deleted…", from: AT.forget, to: AT.use },
  { text: "…and uses what you fixed.", from: AT.use, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// A channel window narrower than look D's, so the short posts and Max's answer fill a close shot; its left edge stays
// clear of the logo and its bottom edge sits above the caption in every shot (onEdge). It reaches above the frame:
// every shot crops through the feed (the top bar is never half in view), so the whole conversation fits in shot B.
const WIN10 = { x: 200, y: -60, w: 560, h: 520, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN10);
const PADX = 22;                 // feed side padding
const COL = FEED.w - PADX * 2;   // content column
const BODY_X = 40;               // a message's body x inside its block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + bubble margin 4
const CARD_W = 410;              // Max's message box (Working card and answer)
const GAP = 12;
const BOTTOM = FEED.h - 12;
const WIN_BOTTOM = WIN10.y + WIN10.h;
const EDGE = 0.855;              // the window's bottom edge at 85.5 % of the frame height: the caption sits below it
const MARK = "214 41 111";       // marker colour: the memory track's pink

type K = "old" | "d1" | "kes" | "gate" | "q" | "slot";
const ORDER: K[] = ["old", "d1", "kes", "gate", "q", "slot"];

/** Feed-local tops (bottom-anchored, a channel sits at its newest post). `pres` 0..1 = a new message rising in from
 *  below; the list above shifts up on the same spring. */
function stack(h: Record<K, number>, pres: Partial<Record<K, number>>) {
  const top = {} as Record<K, number>;
  let bottom = BOTTOM;
  for (let i = ORDER.length - 1; i >= 0; i--) {
    const k = ORDER[i];
    const p = pres[k] ?? 1;
    top[k] = bottom - h[k] + (1 - p) * (h[k] + GAP);
    bottom -= (h[k] + GAP) * p;
  }
  return top;
}

/** The marker behind key words: sweep p (0..1) left to right, strength a (0..1). */
const markBg = (p: number, a = 1): CSSProperties => ({
  backgroundImage: `linear-gradient(rgb(${MARK} / ${0.2 * a}), rgb(${MARK} / ${0.2 * a}))`,
  backgroundSize: `${(p * 100).toFixed(3)}% 100%`,
});

/** Max's answer (expected, AI words), with the two markers. */
function Answer({ m1 = 0, a1 = 1, m2 = 0 }: { m1?: number; a1?: number; m2?: number }) {
  return (
    <>
      <span className="c10x-mark" style={markBg(m1, a1)}><b>No</b>, Kestrel is still at the proposal stage</span> <Cite n={1} />.
      {" "}Northwind deliveries go to <span className="c10x-mark" style={markBg(m2)}><b>gate 7</b></span> <Cite n={2} />.
    </>
  );
}

/** A caret that never moves the text: drawn just right of its anchor character. */
const CaretAfter = ({ on, children }: { on: boolean; children: ReactNode }) => (
  <span style={{ position: "relative" }}>
    {children}
    <span className="st-caret" style={{ position: "absolute", left: "calc(100% - 0.5px)", top: 1, width: 1.5, marginLeft: 0, opacity: on ? 1 : 0 }} />
  </span>
);

// ---------------------------------------------------------------- the scene
function C10Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const kesB = m.get("kesB", { x: 0, y: 0, w: 230, h: 39 });
  const delB = m.get("delB", { x: 0, y: 0, w: 220, h: 39 });
  const g3B = m.get("g3B", { x: 0, y: 0, w: 250, h: 39 });
  const g7B = m.get("g7B", { x: 0, y: 0, w: 250, h: 39 });
  const g3 = m.get("g3", { x: 220, y: 9, w: 8, h: 20 });
  const acts = m.get("acts", { x: 0, y: 0, w: 53, h: 24 });
  const bar = m.get("bar", { x: 0, y: 0, w: 128, h: 30 });
  const dots = m.get("dots", { x: 96, y: 4, w: 26, h: 22 });
  const menu = m.get("menu", { x: 0, y: 0, w: 150, h: 74 });
  const mEdit = m.get("mEdit", { x: 5, y: 5, w: 140, h: 32 });
  const mDel = m.get("mDel", { x: 5, y: 37, w: 140, h: 32 });
  const workH = m.get("work", { x: 0, y: 0, w: CARD_W, h: 64 }).h;
  const ansH = m.get("ans", { x: 0, y: 0, w: CARD_W, h: 84 }).h;
  const H: Record<K, number> = {
    d1: 30,
    old: m.get("old", { x: 0, y: 0, w: COL, h: 60 }).h,
    kes: NAME_H + kesB.h,
    gate: NAME_H + g3B.h,
    q: m.get("q", { x: 0, y: 0, w: COL, h: 60 }).h,
    slot: NAME_H + ansH,
  };
  const nameW = m.get("gname", { x: 0, y: 0, w: 100, h: 16 }).w;   // "Rachitaa · 10:12": Teams' "Edited" follows it
  const ACT_W = acts.w + 14;           // the edit box grows by the ✕ ✓ and a gap
  const editW = g3B.w + ACT_W;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const top0 = stack(H, { q: 0, slot: 0 });          // while she deletes and edits
    const topF = stack(H, {});                          // with her question and the answer
    const W = (x: number, y: number) => ({ x: FEED.x + x, y: FEED.y + y });
    /** a camera at zoom z whose frame shows the window's bottom edge at EDGE of the stage height (look D) */
    const onEdge = (z: number, cx = WIN10.x + WIN10.w / 2): Cam => ({ z, cx, cy: WIN_BOTTOM - (EDGE * stage.uh - stage.uh / 2) / z });
    // A: close on the two posts (the hook); B: the whole conversation, from the deleted post down to the composer,
    // its top well under the voice label; C: the payoff, a slow push about the answer
    // (A's centre a little left of the window's, so the window's left edge stays clear of the logo)
    const camA = onEdge(1.45, WIN10.x + WIN10.w / 2 - 14);
    // B: the deleted post's name line ~14 units under the frame's top (its right side is empty: the label sits there)
    const zB = Math.min(1.45, Math.max(1, (EDGE * stage.uh - 14) / (WIN_BOTTOM - (FEED.y + topF.kes - 4))));
    const camB = onEdge(zB, WIN10.x + WIN10.w / 2 + 22);   // window's right edge left of the voice label
    // C: the payoff, a slow push in about the answer's foot (the answer stays where the eye already is, the window's
    // bottom edge barely moves towards the caption; as C14)
    const zC = zB * 1.05;
    const ac = W(PADX + BODY_X + CARD_W / 2, topF.slot + NAME_H + ansH);
    const camC: Cam = { z: zC, cx: ac.x - (ac.x - camB.cx) * zB / zC, cy: ac.y - (ac.y - camB.cy) * zB / zC };

    // hover bars at the right end of the post's row (as Teams), menus right-aligned under / over "⋯"
    const barX = PADX + COL - bar.w - 4;
    const kesBarY = top0.kes - 12, gateBarY = top0.gate - 12;
    const menuX = barX + bar.w - menu.w;
    const kesMenuY = kesBarY + bar.h + 4;
    const gateMenuY = gateBarY - 4 - menu.h;
    const pDelete = W(menuX + mDel.x + 52, kesMenuY + mDel.y + mDel.h * 0.86);   // tip under the word: "Delete" stays readable
    const pDots = W(barX + dots.x + dots.w / 2 + 1, gateBarY + dots.y + dots.h * 0.6);
    const pEdit = W(menuX + mEdit.x + 40, gateMenuY + mEdit.y + mEdit.h * 0.55);
    const bubY = top0.gate + NAME_H;
    const p3 = W(PADX + BODY_X + g3.x + g3.w * 0.4, bubY + g3.y + g3.h * 0.96);    // tip just under the "3": it stays in sight
    const pDone = W(PADX + BODY_X + editW - 7 - 12, bubY + g3B.h / 2 + 2);
    return { top0, topF, camA, camB, camC, barX, kesBarY, gateBarY, menuX, kesMenuY, gateMenuY, pDelete, pDots, pEdit, p3, pDone };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots: Shot[] = [
    { at: T.CAM_B, cam: g.camB },
    { at: T.PUSH, cam: g.camC, s: { vd: 2.6, bounce: 0 } },   // slow: reads as a held shot that breathes in
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));

  // ------------------------------------------------ the feed at time t
  const mi = KIT.messageIn;
  const pQ = sp(t, T.Q, mi.spring), qA = at(t, T.Q, mi.fadeMs, EASE.out);
  const pIn = sp(t, T.WORK, KIT.cardIn.spring), inA = at(t, T.WORK, KIT.cardIn.fadeMs);
  const pM = at(t, T.ANS, KIT.morph.ms, EASE.decel);
  const boxH = mix(workH, ansH, pM);
  const top = stack({ ...H, slot: NAME_H + boxH }, { q: pQ, slot: pIn });
  const blk = (k: K, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${top[k]}px)${more ? " " + more : ""}`,
  });
  const rise = (p: number, dy: number, s: number) => `translateY(${dy * (1 - p)}px) scale(${mix(s, 1, p)})`;
  const old = defocus(1, cam.z);

  // the Kestrel post: Delete → Teams' deleted line (text crossfade with 2 px blur, the box springs to its new width)
  const ws = KIT.cardStatus.widthSpring;
  const pDel = sp(t, T.GONE, ws);
  const kesW = mix(kesB.w, delB.w, pDel);
  const kesOut = 1 - at(t, T.GONE, 150, EASE.std);
  const delIn = at(t, T.GONE + 60, KIT.cardStatus.swapMs, EASE.out);
  const bgA = 1 - at(t, T.GONE, 300, EASE.std);

  // the gate post: edit box (ring, ✕ ✓, caret), "3" selected, "7" typed, ✓ → "Edited"
  const gateW = mix(mix(g3B.w, editW, sp(t, T.BOX, ws)), g7B.w, sp(t, T.EDITED, ws));
  const ring = at(t, T.BOX, 150, EASE.out) * (1 - at(t, T.EDITED, 180, EASE.std));
  const actsA = at(t, T.BOX + 80, 180, EASE.out) * (1 - at(t, T.DONE + 120, 150, EASE.std));
  const selA = t < T.TYPE7 ? at(t, T.SEL, 90, EASE.out) : 0;
  const typed = t >= T.TYPE7;
  const editing = t >= T.BOX && t < T.EDITED;
  const caretEnd = editing && t < T.SEL - 140 && caretOn(t, T.BOX);
  const caret7 = editing && typed && caretOn(t, T.TYPE7);
  const editedA = at(t, T.EDITED + 100, 250, EASE.out);

  // markers (payoff): deleted ↔ "No, …"; then "gate 7" in the post ↔ in the answer
  const m1 = at(t, T.MARK1, 520, EASE.out), a1 = 1 - at(t, T.MARK2, 400, EASE.std);
  const m2 = at(t, T.MARK2, 520, EASE.out);

  // hover bars and menus (Teams' ⋯): the Kestrel post's is open from frame 0; the gate post's opens upward
  const kesMenuA = 1 - at(t, T.DEL + 120, KIT.menu.closeMs, EASE.std);
  const gateBarA = at(t, T.BAR2, 150, EASE.out) * (1 - at(t, T.EDIT + 120, KIT.menu.closeMs, EASE.std));
  const gateDots = at(t, T.BAR2 + 200, 120, EASE.out);
  const gateMenuOpen = at(t, T.MENU2, KIT.menu.openMs, EASE.out);
  const gateMenuA = gateMenuOpen * (1 - at(t, T.EDIT + 120, KIT.menu.closeMs, EASE.std));
  const editHover = at(t, T.CUR_EDIT + 300, 100, EASE.out);

  // Max's message: card.in, then the Working card turns into the answer (as C1)
  const workOut = 1 - at(t, T.ANS, 150, EASE.std);
  const ansIn = at(t, T.ANS + 140, 300, EASE.out);
  const aiIn = at(t, T.ANS + 195, 300, EASE.out);
  const shadow = `0 ${mix(10, 1, pM)}px ${mix(26, 2, pM)}px ${mix(-16, 0, pM)}px rgb(20 22 27 / ${mix(0.4, 0.07, pM)})`;

  // the cursor: resting on Delete, then the gate post's ⋯, Edit, the "3" (double-click), ✓; then it leaves
  const cur = cursorAt(t, g.pDelete, [
    { at: T.CUR_GATE, dur: 600, to: g.pDots },
    { at: T.CUR_EDIT, dur: 420, to: g.pEdit },
    { at: T.CUR_3, dur: 480, to: g.p3 },
    { at: T.CUR_DONE, dur: 480, to: g.pDone },
  ]);
  const curA = 1 - at(t, T.DONE + 350, 200, EASE.std);

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <AppWindow team="Sales" title="Big accounts" win={WIN10} z={cam.z}>
            <div style={blk("old", old)}>
              <Msg who="O" name="Omar Haddad · 16:05"><Bubble>{OLD}</Bubble></Msg>
            </div>
            <div style={blk("d1")}><DayLine>Today</DayLine></div>

            {/* the post posted by mistake */}
            <div style={blk("kes")}>
              <Msg who="R" name="Rachitaa · 09:30">
                <div className="c10x-bub" style={{
                  width: kesW, height: kesB.h, background: `rgb(255 255 255 / ${bgA})`,
                  boxShadow: `inset 0 0 0 1px rgb(20 22 27 / ${0.1 * (1 - bgA)}), 0 1px 2px rgb(20 22 27 / ${0.06 * bgA})`,
                }}>
                  {kesOut > 0 && (
                    <div className="c10x-in" style={{ opacity: kesOut, filter: kesOut < 1 ? `blur(${2 * (1 - kesOut)}px)` : undefined }}>{KES}</div>
                  )}
                  {delIn > 0 && (
                    <div className="c10x-in c10x-del" style={{ opacity: delIn, filter: delIn < 1 ? `blur(${2 * (1 - delIn)}px)` : undefined }}>
                      <span className="c10x-mark" style={markBg(m1, a1)}>{DELETED}</span>
                    </div>
                  )}
                </div>
              </Msg>
            </div>

            {/* the post with the wrong gate: edited in place */}
            <div style={blk("gate")}>
              <Msg who="R" name="Rachitaa · 10:12">
                <span className="cb-who" style={{ position: "absolute", left: BODY_X + nameW + 3, top: 0, opacity: editedA }}>· Edited</span>
                <div className="c10x-bub" style={{ width: gateW, height: g3B.h, background: "#fff", boxShadow: "0 1px 2px rgb(20 22 27 / 0.06)" }}>
                  <div className="c10x-in">
                    {GATE_HEAD}
                    <span className="c10x-mark" style={markBg(m2)}>
                      gate{" "}
                      {typed
                        ? <CaretAfter on={caret7}>7</CaretAfter>
                        : <span className="c10x-sel" style={{ background: `rgb(47 91 234 / ${0.32 * selA})` }}>3</span>}
                    </span>
                    <CaretAfter on={caretEnd}>.</CaretAfter>
                  </div>
                  {ring > 0 && <span className="c10x-ring" style={{ opacity: ring }} />}
                  {actsA > 0 && (
                    <C10EditActions t={t} doneAt={T.DONE} style={{ position: "absolute", right: 7, top: (g3B.h - acts.h) / 2, opacity: actsA }} />
                  )}
                </div>
              </Msg>
            </div>

            {/* her question */}
            {t >= T.Q && (
              <div style={blk("q", { opacity: qA, transformOrigin: "0 100%" }, rise(pQ, mi.dy, mi.scaleFrom))}>
                <Msg who="R" name="Rachitaa · 10:41"><Bubble><Mention /> {QUESTION}</Bubble></Msg>
              </div>
            )}

            {/* Max: Working card → answer */}
            {t >= T.WORK && (
              <div style={blk("slot", { opacity: inA, transformOrigin: "0 100%" }, rise(pIn, KIT.cardIn.dy, KIT.cardIn.scaleFrom))}>
                <Msg who="M" name="Max · 10:41">
                  <div className="c10x-card" style={{ width: CARD_W, height: boxH }}>
                    <div className="st-morph" style={{ width: CARD_W, height: boxH, borderRadius: mix(16, 14, pM), boxShadow: shadow }} />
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
                          <Answer m1={m1} a1={a1} m2={m2} />
                        </AnswerContent>
                      </div>
                    )}
                  </div>
                </Msg>
              </div>
            )}

            {/* Teams' hover bar and ⋯ menu: the Kestrel post's (open, Delete) and the gate post's (upward, Edit) */}
            {kesMenuA > 0 && (
              <>
                <C10HoverBar dots={1} style={{ position: "absolute", left: g.barX, top: g.kesBarY, opacity: kesMenuA, zIndex: 3 }} />
                <C10Menu t={t} hover={{ delete: 1 }} press={{ item: "delete", at: T.DEL }} style={{
                  position: "absolute", left: g.menuX, top: g.kesMenuY, opacity: kesMenuA, zIndex: 3,
                }} />
              </>
            )}
            {gateBarA > 0 && (
              <C10HoverBar dots={gateDots} style={{ position: "absolute", left: g.barX, top: g.gateBarY, opacity: gateBarA, zIndex: 3 }} />
            )}
            {gateMenuA > 0 && (
              <C10Menu t={t} hover={{ edit: editHover }} press={{ item: "edit", at: T.EDIT }} style={{
                position: "absolute", left: g.menuX, top: g.gateMenuY, opacity: gateMenuA, zIndex: 3,
                transformOrigin: `${menu.w - 14}px ${menu.h + 18}px`, transform: `scale(${mix(KIT.menu.scaleFrom, 1, gateMenuOpen)})`,
              }} />
            )}
          </AppWindow>
          <Cursor p={cur} t={t} pressAt={[T.DEL, T.EDIT, T.SEL - 140, T.SEL, T.DONE]} opacity={curA} />
        </Camera>
        {/* the small logo, top left of the frame (top right is the voice label's); held on the stage, as C6 */}
        <Logo x={22} y={19} track="memory" />
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="memory" line="Always up to date." />
      <VoiceNote stage={stage} />

      {/* layout probe: the same parts in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("old")} style={{ width: COL }}>
          <Msg who="O" name="Omar Haddad · 16:05"><Bubble>{OLD}</Bubble></Msg>
        </div>
        <div ref={m.mark("kesB")} className="c10x-in" style={{ position: "absolute" }}>{KES}</div>
        <div ref={m.mark("delB")} className="c10x-in c10x-del" style={{ position: "absolute" }}>{DELETED}</div>
        <div ref={m.mark("g3B")} className="c10x-in" style={{ position: "absolute" }}>
          {GATE_HEAD}<span className="c10x-mark">gate <span ref={m.mark("g3")}>3</span></span>.
        </div>
        <span ref={m.mark("gname")} className="cb-who" style={{ display: "inline-block" }}>Rachitaa · 10:12</span>
        <div ref={m.mark("g7B")} className="c10x-in" style={{ position: "absolute" }}>{GATE_HEAD}<span className="c10x-mark">gate 7</span>.</div>
        <div ref={m.mark("q")} style={{ width: COL }}>
          <Msg who="R" name="Rachitaa · 10:41"><Bubble><Mention /> {QUESTION}</Bubble></Msg>
        </div>
        <div ref={m.mark("work")} style={{ width: CARD_W }}><WorkingCard t={T.WORK + 500} steps={STEPS} /></div>
        <div ref={m.mark("ans")} style={{ width: CARD_W }}><AnswerContent><Answer /></AnswerContent></div>
        <div style={{ position: "absolute" }}><C10EditActions t={0} innerRef={m.mark("acts")} /></div>
        <div style={{ position: "absolute" }}><C10HoverBar innerRef={m.mark("bar")} dotsRef={m.mark("dots")} /></div>
        <div style={{ position: "absolute" }}><C10Menu t={0} innerRef={m.mark("menu")} editRef={m.mark("mEdit")} deleteRef={m.mark("mDel")} /></div>
      </div>
    </>
  );
}

export const C10: ClipDef = {
  id: "C10",
  title: "Edit or delete: Max keeps up",
  track: "memory",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Her post, ⋯ menu open on Delete" },
    { at: T.DEL, name: "Delete" },
    { at: T.GONE, name: "\"This message has been deleted.\"" },
    { at: T.MENU2, name: "Gate post: ⋯ menu" },
    { at: T.EDIT, name: "Edit" },
    { at: T.SEL, name: "\"3\" selected" },
    { at: T.TYPE7, name: "\"7\" typed" },
    { at: T.DONE, name: "Done: \"Edited\"" },
    { at: T.CAM_B, name: "Camera: the whole conversation" },
    { at: T.Q, name: "Her question" },
    { at: T.WORK, name: "Working card" },
    { at: T.ANS, name: "The answer" },
    { at: T.MARK1, name: "Marker: deleted ↔ \"No\"" },
    { at: T.MARK2, name: "Marker: gate 7 ↔ gate 7" },
    { at: T.PUSH, name: "Slow push in (payoff)" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1300, 2200, 3500, 4300, 5200, 6000, 7600, 9000, 10600, 13200, 16800],
  poster: 12900,
  Scene: C10Scene,
};
