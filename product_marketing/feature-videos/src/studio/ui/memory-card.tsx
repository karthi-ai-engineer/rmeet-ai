// "What I know about you (work only)" (truth sheet 1.13; max/teams/cards.py my_memory), look D. Built for C8.
// Top to bottom, as the Adaptive Card lays it out: bold title, small subtitle, one row per fact (the fact, a small
// "as of {date} · from {who} in {place}" line, [Correct] [Delete] on the right), "Learning facts about you: on",
// the note after a click (small, subtle), then the card's actions [Turn learning off] [Delete everything about me].
// The words and every moving value come from the clip; this file only draws them (nothing animates on its own).
// The white box is drawn apart from the content (top + height given), so the card can lose a row with a
// transform-only collapse. Spacing is padding only: a row's measured height is the space it leaves when it goes.
import type { CSSProperties, ReactNode, Ref } from "react";
import { buttonPress } from "../kit";
import { Btn } from "./card";
import "./memory-card.css";

/** A marker sweep from the left (highlight.sweep), as a background on an inline span. */
const sweep = (h?: { p: number; color: string }): CSSProperties | undefined => (h && h.p > 0 ? {
  backgroundImage: `linear-gradient(${h.color}, ${h.color})`, backgroundSize: `${100 * h.p}% 100%`,
} : undefined);

export interface MemFact { value: string; asOf: string; source: string }

type Mark = (k: string) => (el: HTMLElement | null) => void;

export function MemoryCard({ t, facts, width, box, mk, head, row, src, learn, learnHl, note, noteStyle, acts, del, off }: {
  t: number; facts: MemFact[]; width: number;
  /** the white box now (relative to the card's top); omit: fills the card (for measuring) */
  box?: { top: number; h: number };
  mk?: Mark;
  /** styles per part, from t */
  head?: CSSProperties; row?: (i: number) => CSSProperties | undefined; learn?: CSSProperties; acts?: CSSProperties;
  /** marker sweep behind a row's source line, 0..1 (highlight.sweep) and its colour */
  src?: (i: number) => { p: number; color: string } | undefined;
  /** marker sweep behind "Learning facts about you: on" */
  learnHl?: { p: number; color: string };
  /** the note after a click; drawn just above the actions (its own height above them), so it needs no room in the flow */
  note?: ReactNode; noteStyle?: CSSProperties;
  /** Delete in row `i`: hover 0..1, pressed at `at` */
  del?: { i: number; hover: number; at: number };
  /** "Turn learning off": hover 0..1 */
  off?: { hover: number };
}) {
  const hoverBg = (h: number) => (h > 0 ? { background: `rgb(20 22 27 / ${0.08 * h})` } : undefined);
  // hover tint, plus the press's darker step on top (Btn's own press tint would replace the hover one)
  const delBg = (d: { hover: number; at: number }) => ({ background: `rgb(20 22 27 / ${0.08 * d.hover + 0.08 * buttonPress(t, d.at).dark})` });
  return (
    <div ref={mk?.("card")} className="mc-card" style={{ width }}>
      <div className="mc-box" style={box ? { top: box.top, height: box.h } : { bottom: 0 }} />
      <div className="mc-in">
        <div ref={mk?.("head")} style={head}>
          <p className="mc-title">What I know about you (work only)</p>
          <p className="mc-sub">From messages people wrote; you can correct or delete anything. A deleted fact isn’t
            learned again unless you say it yourself.</p>
        </div>
        {facts.map((f, i) => {
          const hl = src?.(i);
          const d = del && del.i === i ? del : undefined;
          return (
            <div key={i} ref={mk?.(`row${i}`)} className="mc-row" style={row?.(i)}>
              <div className="mc-txt">
                <p className="mc-fact">{f.value}</p>
                <p className="mc-src"><span ref={mk?.(`src${i}`)} className="mc-hl" style={sweep(hl)}>{f.asOf} · {f.source}</span></p>
              </div>
              <div className="mc-btns">
                <Btn t={t}>Correct</Btn>
                <Btn t={t} at={d?.at} innerRef={mk?.(`del${i}`)} style={d ? delBg(d) : undefined}>Delete</Btn>
              </div>
            </div>
          );
        })}
        <p ref={mk?.("learn")} className="mc-learn" style={learn}>
          <span ref={mk?.("learnTxt")} className="mc-hl" style={sweep(learnHl)}>Learning facts about you: <b>on</b></span>
        </p>
        <div ref={mk?.("acts")} className="mc-acts" style={acts}>
          {note !== undefined && <p className="mc-note mc-note-over" style={noteStyle}>{note}</p>}
          <Btn t={t} innerRef={mk?.("off")} style={hoverBg(off?.hover ?? 0)}>Turn learning off</Btn>
          <Btn t={t} innerRef={mk?.("all")}>Delete everything about me</Btn>
        </div>
      </div>
    </div>
  );
}

/** The note as a block in the flow (only for measuring its height). */
export function MemoryNote({ children, innerRef }: { children: ReactNode; innerRef?: Ref<HTMLParagraphElement> }) {
  return <p ref={innerRef} className="mc-note" style={{ display: "inline-block" }}>{children}</p>;
}
