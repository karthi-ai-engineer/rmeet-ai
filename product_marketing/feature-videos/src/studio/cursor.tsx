// Our cursor (09): drawn by us (screenshots hide the system one), 1.5× size, smooth min-jerk paths,
// shrinks to 0.8× for 130 ms on a click with a soft ring ripple, hidden when idle.
import { KIT, cursorPress, minJerk, mix } from "./kit";

export type Pt = { x: number; y: number };
/** One leg of a cursor path: from `from` to `to`, starting at `at`, lasting `dur` ms (min-jerk). */
export interface Leg { at: number; dur: number; to: Pt }

/** Cursor position at t: starts at `from`, then follows the legs in order. */
export function cursorAt(t: number, from: Pt, legs: Leg[]): Pt {
  let p = from;
  for (const l of legs) {
    if (t <= l.at) break;
    const u = minJerk((t - l.at) / l.dur);
    p = { x: mix(p.x, l.to.x, u), y: mix(p.y, l.to.y, u) };
  }
  return p;
}

export function Cursor({ p, t, pressAt = [], opacity = 1, size = KIT.cursor.size }: {
  p: Pt; t: number; pressAt?: number[]; opacity?: number; size?: number;
}) {
  if (opacity <= 0) return null;
  let scale = 1;
  let ripple = -1;
  for (const a of pressAt) {
    if (t < a) continue;
    const r = cursorPress(t, a);
    scale = r.scale; ripple = r.ripple;
  }
  const k = size / 1.5;            // the drawing is made at 1.5×
  return (
    <div className="st-cursor" style={{ transform: `translate(${p.x}px, ${p.y}px)`, opacity }}>
      {ripple >= 0 && (
        <span className="st-ripple" style={{
          transform: `translate(-50%, -50%) scale(${mix(0.35, 1.25, ripple)})`, opacity: 0.6 * (1 - ripple),
        }} />
      )}
      <svg viewBox="0 0 26 26" aria-hidden="true" style={{ transform: `scale(${scale * k})` }}>
        <path d="M4.5 2.5 L21 12.6 L13.9 14.2 L18.1 22 L14.9 23.7 L10.7 15.9 L4.5 20.6 Z" fill="#14161b" stroke="#fff"
          strokeWidth="1.8" strokeLinejoin="round" />
      </svg>
    </div>
  );
}
