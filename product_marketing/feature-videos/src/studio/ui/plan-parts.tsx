// Parts of Max's plan and task cards (truth sheet 1.7 living plan card, 1.9 private task reminder, 1.10 digest,
// 1.11 reminder), look D. The words are passed in by the clip (real code texts); this file only draws them.
// The card's white box is drawn apart from its content (CardBox, given a height), so a card can lose a row with a
// transform-only collapse: the rows below slide up with translateY while the box shrinks, nothing re-lays out.
// Spacing uses padding, never margins, so a row's measured height is exactly the space it leaves when it goes.
import type { CSSProperties, ReactNode, Ref } from "react";
import { Btn } from "./card";
import "./plan-parts.css";

/** The card's white box under its content. `h` = its height now (omit: fills the card, for measuring). */
export function CardBox({ h, style }: { h?: number; style?: CSSProperties }) {
  return <div className="pp-box" style={{ ...(h === undefined ? { bottom: 0 } : { height: h }), ...style }} />;
}

/** A card: its box + its content. */
export function PlanCardShell({ width, h, children, innerRef, style }: {
  width: number; h?: number; children: ReactNode; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  return (
    <div ref={innerRef} className="pp-card" style={{ width, ...style }}>
      <CardBox h={h} />
      <div className="pp-in">{children}</div>
    </div>
  );
}

/** Done · New date · Blocked under the owner's own open task (`max/teams/plan_cards.py` _item_buttons).
 *  `doneAt` presses Done (button.press). */
export function ItemButtons({ t, doneAt, doneRef, innerRef, style }: {
  t: number; doneAt?: number; doneRef?: Ref<HTMLSpanElement>; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  return (
    <div ref={innerRef} className="pp-btns" style={style}>
      <Btn t={t} at={doneAt} primary innerRef={doneRef}>Done</Btn>
      <Btn t={t}>New date</Btn>
      <Btn t={t}>Blocked</Btn>
    </div>
  );
}

/** An emoji that can pop in (success.tick: scale with a little bounce). */
export function Emoji({ children, scale = 1, style }: { children: ReactNode; scale?: number; style?: CSSProperties }) {
  return <span className="st-emoji pp-emoji" style={{ transform: scale !== 1 ? `scale(${scale})` : undefined, ...style }}>{children}</span>;
}
