// Approval-card kit (look D): the building blocks of Max's Adaptive Cards (truth sheet 1.4-1.7), drawn in the
// website's fonts. E2 builds it; W1, C4, C11 and E3 reuse it. Each part only draws: the clip passes the real texts
// and drives every change from t. Also the one bouncy move of the kit, success.tick (research 13).
import type { CSSProperties, ReactNode, Ref } from "react";
import { EASE, at, mix, sp } from "../kit";
import "./approval-card.css";

/** The card box. `innerRef` for measuring. Height is the content's unless `style` sets it. */
export function AcCard({ children, style, innerRef, className = "" }: {
  children: ReactNode; style?: CSSProperties; innerRef?: Ref<HTMLDivElement>; className?: string;
}) {
  return <div ref={innerRef} className={`ac-card ${className}`} style={style}>{children}</div>;
}

/** Card head: bold title, with an emoji or a drawn icon in front (e.g. "📅 Book this meeting?"). */
export function AcHead({ icon, children, style }: { icon?: ReactNode; children: ReactNode; style?: CSSProperties }) {
  return (
    <p className="ac-head" style={style}>
      {typeof icon === "string" ? <span className="st-emoji" aria-hidden="true">{icon}</span> : icon}
      <span>{children}</span>
    </p>
  );
}

/** The small grey line under the head ("Rachitaa asked me to …"). */
export const AcWhy = ({ children, style }: { children: ReactNode; style?: CSSProperties }) =>
  <p className="ac-why" style={style}>{children}</p>;

/** A fact list (Adaptive Card FactSet): bold title, value. Empty values are left out, as Max does. */
export function AcFacts({ rows, style }: { rows: [string, ReactNode][]; style?: CSSProperties }) {
  return (
    <dl className="ac-facts" style={style}>
      {rows.filter(([, v]) => v !== "" && v != null).map(([k, v]) => [<dt key={`k${k}`}>{k}</dt>, <dd key={`v${k}`}>{v}</dd>])}
    </dl>
  );
}

/** A bold label line ("**Agenda**", "**Pick a time**"). */
export const AcLabel = ({ children, style }: { children: ReactNode; style?: CSSProperties }) =>
  <p className="ac-label" style={style}>{children}</p>;

/** A plain line under a label ("1. Price list draft"). */
export const AcLine = ({ children, style, innerRef }: { children: ReactNode; style?: CSSProperties; innerRef?: Ref<HTMLParagraphElement> }) =>
  <p ref={innerRef} className="ac-line" style={style}>{children}</p>;

/** A row of buttons inside the card body (an ActionSet, e.g. the time buttons). */
export const AcRow = ({ children, style, innerRef }: { children: ReactNode; style?: CSSProperties; innerRef?: Ref<HTMLDivElement> }) =>
  <div ref={innerRef} className="ac-row" style={style}>{children}</div>;

/** The small grey foot ("Only Rachitaa can book · open until …"). */
export const AcFoot = ({ children, style, innerRef }: { children: ReactNode; style?: CSSProperties; innerRef?: Ref<HTMLParagraphElement> }) =>
  <p ref={innerRef} className="ac-foot" style={style}>{children}</p>;

/** The card's own actions at the bottom (Other time, Deny, …), under a thin line. */
export const AcActions = ({ children, style }: { children: ReactNode; style?: CSSProperties }) =>
  <div className="ac-acts" style={style}>{children}</div>;

/** A one-line status the whole card turns into while Max works ("Checking the calendars again…"). */
export const AcStatus = ({ children, style }: { children: ReactNode; style?: CSSProperties }) =>
  <p className="ac-status" style={style}>{children}</p>;

/** Highlight sweep behind words: `p` 0..1 grows from the left (highlight.sweep, ~25 % of a colour). */
export function AcHl({ p, color = "rgb(255 197 49 / 0.55)", children }: { p: number; color?: string; children: ReactNode }) {
  return (
    <span className="ac-hl" style={{ backgroundImage: `linear-gradient(${color}, ${color})`, backgroundSize: `${100 * p}% 100%` }}>
      {children}
    </span>
  );
}

/** success.tick (research 13): the ✅ drawn by us so it can arrive: the green box springs in from 0.5 (160 ms,
 *  bounce 0.15, the kit's only bounce), then the check draws (280 ms). Before `atMs` (or with no time) it is still. */
export function Tick({ t, atMs, size = 16, color = "#1fa463" }: { t: number; atMs?: number; size?: number; color?: string }) {
  const box = atMs === undefined ? 1 : sp(t, atMs, { vd: 0.16, bounce: 0.15 });
  const draw = atMs === undefined ? 1 : at(t, atMs + 110, 280, EASE.out);
  const a = atMs === undefined ? 1 : at(t, atMs, 90, EASE.out);
  return (
    <svg className="ac-tick" width={size} height={size} viewBox="0 0 16 16" aria-label="done" style={{ opacity: a }}>
      <g transform={`translate(8 8) scale(${mix(0.5, 1, box)}) translate(-8 -8)`}>
        <rect x="0.5" y="0.5" width="15" height="15" rx="3.6" fill={color} />
        <path d="M4.1 8.3 L6.9 11 L12 5.2" fill="none" stroke="#fff" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round"
          pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - draw} />
      </g>
    </svg>
  );
}
