// M7 parts (Step 14; truth sheet 3.13, 3.15; max/teams/call_cards.py summary() and short()), look D. The summary card
// itself is M6's (studio/ui/m6-summary.tsx); this file adds what only M7 shows:
// - the Forget a part panel (the Action.ShowCard's card, passed to M6's card as `panel`): "Remove one line from the call
//   text. Only its speaker or the organizer can." (small, subtle) · "Which line?" + a compact choice set (a dropdown) ·
//   [Forget];
// - the dropdown's open list (only lines cited by an item, "{14:04} {Rachitaa}: {text}");
// - the short card: "**{subject}**" (small, subtle) · "This call was too short for a summary." · [Make one anyway],
//   then "Being made by {name}…" / "Made by {name}, see below." (small, subtle).
// HOLD: M7 is rendered and published only after Step 14's tests pass (Karthi, 10 Dec 2026).
// Nothing animates on its own: the clip passes every style, marker and press from t. Spacing is padding only. The short
// card's white box is drawn apart from its content (the clip gives its height). Prefix: m7s-
import type { CSSProperties, ReactNode, Ref } from "react";
import { buttonPress } from "../kit";
import { Btn } from "./card";
import "./m7-summary.css";

type Mark = (k: string) => Ref<HTMLElement> | undefined;

/** A marker strip behind words, swept from the left: p 0..1 in, a 0..1 strength. Orange: the meetings track. */
export const m7Mark = (p: number, a = 1): CSSProperties | undefined => (p > 0.001 && a > 0.001 ? {
  backgroundImage: `linear-gradient(rgb(247 99 12 / ${0.2 * a}), rgb(247 99 12 / ${0.2 * a}))`,
  backgroundSize: `${(100 * p).toFixed(3)}% 100%`,
} : undefined);

/** The Forget a part panel (the ShowCard's card). `chosen` = the line shown in the dropdown (none: empty);
 *  `selHover` 0..1 = the dropdown's hover / focus ring; `chosenHl` = a marker on the chosen line; `forgetAt` presses
 *  Forget; `parts` styles its groups ("text", "pick", "btn"). */
export function M7ForgetPanel({ t, chosen, selHover = 0, chosenHl, forgetAt, forgetHover = 0, textHl, parts, mk }: {
  t: number; chosen?: string; selHover?: number; chosenHl?: CSSProperties; forgetAt?: number; forgetHover?: number;
  textHl?: CSSProperties; parts?: (k: "text" | "pick" | "btn") => CSSProperties | undefined; mk?: Mark;
}) {
  const b = forgetAt !== undefined ? buttonPress(t, forgetAt) : { scale: 1, dark: 0 };
  return (
    <div ref={mk?.("panel") as Ref<HTMLDivElement>} className="m7s-panel">
      <p className="m7s-ptext" style={parts?.("text")}>
        Remove one line from the call text. <span className="m7s-hlspan" style={textHl}>Only its speaker or the organizer can.</span>
      </p>
      <div style={parts?.("pick")}>
        <p className="m7s-plabel">Which line?</p>
        <div ref={mk?.("select") as Ref<HTMLDivElement>} className="m7s-select"
          style={{ boxShadow: `inset 0 0 0 1px rgb(20 22 27 / ${0.16 + 0.5 * selHover})` }}>
          <span className="m7s-seltxt">{chosen ? <span className="m7s-hlspan" style={chosenHl}>{chosen}</span> : " "}</span>
          <svg width="10" height="6" viewBox="0 0 10 6" aria-hidden="true"><path d="M1 1 L5 5 L9 1" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </div>
      </div>
      <div className="m7s-pacts" style={parts?.("btn")}>
        <Btn t={t} at={forgetAt} innerRef={mk?.("forget") as Ref<HTMLSpanElement>}
          style={{ background: `rgb(20 22 27 / ${0.07 * forgetHover + 0.08 * b.dark})` }}>Forget</Btn>
      </div>
    </div>
  );
}

/** The dropdown's open list (Fluent: white, a soft shadow, rows; the hover highlight jumps, no animation). `hover[i]`
 *  0..1 per row; `pressAt` presses row `press`. */
export function M7Menu({ t, items, hover = [], press, pressAt, width, style, mk }: {
  t: number; items: string[]; hover?: number[]; press?: number; pressAt?: number; width: number; style?: CSSProperties; mk?: Mark;
}) {
  return (
    <div ref={mk?.("menu") as Ref<HTMLDivElement>} className="m7s-menu" style={{ width, ...style }}>
      {items.map((x, i) => {
        const b = press === i && pressAt !== undefined ? buttonPress(t, pressAt) : { scale: 1, dark: 0 };
        return (
          <div key={i} ref={mk?.(`mi${i}`) as Ref<HTMLDivElement>} className="m7s-mi"
            style={{ background: `rgb(20 22 27 / ${0.06 * (hover[i] ?? 0) + 0.06 * b.dark})` }}>{x}</div>
        );
      })}
    </div>
  );
}

/** The short card (call_cards.short): subject, why, then [Make one anyway] or a status line. The clip draws the box
 *  (height from t) and passes the two endings with their styles: `btn` (the button row) and `status` (the line). */
export function M7ShortCard({ t, subject, text, textHl, width, boxH, makeAt, makeHover = 0, btnStyle, status, statusStyle, flow, mk }: {
  t: number; subject: string; text: string; textHl?: CSSProperties; width: number; boxH?: number; makeAt?: number; makeHover?: number;
  btnStyle?: CSSProperties; status?: ReactNode; statusStyle?: CSSProperties;
  /** the status line in the flow (for measuring); else it sits over the button row's place */
  flow?: boolean; mk?: Mark;
}) {
  const b = makeAt !== undefined ? buttonPress(t, makeAt) : { scale: 1, dark: 0 };
  return (
    <div ref={mk?.("short") as Ref<HTMLDivElement>} className="m7s-card" style={{ width }}>
      <div className="m7s-box" style={boxH !== undefined ? { height: boxH } : { bottom: 0 }} />
      <div className="m7s-in m7s-short">
        <p className="m7s-subj">{subject}</p>
        <p ref={mk?.("why") as Ref<HTMLParagraphElement>} className="m7s-why"><span className="m7s-hlspan" style={textHl}>{text}</span></p>
        <div className="m7s-end">
          {btnStyle !== undefined && (
            <div className="m7s-acts" style={btnStyle}>
              <Btn t={t} at={makeAt} primary innerRef={mk?.("make") as Ref<HTMLSpanElement>}
                style={{ background: `rgb(${20 + 22 * makeHover + 32 * b.dark} ${22 + 22 * makeHover + 34 * b.dark} ${27 + 22 * makeHover + 39 * b.dark})` }}>
                Make one anyway
              </Btn>
            </div>
          )}
          {status !== undefined && (
            <p ref={mk?.("status") as Ref<HTMLParagraphElement>} className={`m7s-status${flow ? " is-flow" : ""}`} style={statusStyle}>{status}</p>
          )}
        </div>
      </div>
    </div>
  );
}
