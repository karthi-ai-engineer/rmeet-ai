// Max's Working card (truth sheet 1.2): spinner, "Working on it: {doing}", small "Step n of about 8", Stop.
// Plus the small moving parts it uses: text swap (crossfade + 2 px blur), digit roll, spinner.
import type { CSSProperties, ReactNode } from "react";
import { EASE, KIT, at } from "../kit";
import { Btn } from "./card";

/** Text swap: crossfade with a 2 px blur on the outgoing and incoming text. */
export function Swap({ t, items }: { t: number; items: { at: number; node: ReactNode }[] }) {
  const k = KIT.cardStatus;
  let cur = 0;
  for (let i = 0; i < items.length; i++) if (t >= items[i].at) cur = i;
  return (
    <span className="st-swap">
      {items.map((it, i) => {
        const inP = i === 0 ? 1 : at(t, it.at, k.swapMs, EASE.out);
        const next = items[i + 1];
        const outP = next ? at(t, next.at, k.swapMs * 0.75, EASE.std) : 0;
        const a = Math.min(inP, 1 - outP);
        if (a <= 0) return <span key={i} aria-hidden="true" style={{ opacity: 0 }}>{it.node}</span>;
        return (
          <span key={i} aria-hidden={i !== cur} style={{ opacity: a, filter: a < 1 ? `blur(${k.blurPx * (1 - a)}px)` : undefined }}>
            {it.node}
          </span>
        );
      })}
    </span>
  );
}

/** Digit roll for small counter changes (300 ms). */
export function Roll({ t, at: a, from, to }: { t: number; at: number; from: ReactNode; to: ReactNode }) {
  const p = at(t, a, 300, EASE.out);
  return (
    <span className="st-roll">
      <span style={{ transform: `translateY(${-100 * p}%)`, opacity: 1 - p }}>{from}</span>
      <span style={{ transform: `translateY(${100 * (1 - p)}%)`, opacity: p }}>{to}</span>
    </span>
  );
}

/** Spinner: 0.9 s per turn, linear. The angle is drawn into the SVG (a CSS-rotated box left stale pixels). */
export function Spinner({ t, size = 16, color = "var(--t-answers)" }: { t: number; size?: number; color?: string }) {
  const ang = ((t / KIT.statusStep.spinTurnMs) * 360) % 360;
  return (
    <svg className="st-spin" width={size} height={size} viewBox="0 0 16 16" aria-hidden="true">
      <circle cx="8" cy="8" r="6.2" fill="none" stroke="rgb(20 22 27 / 0.12)" strokeWidth="2.3" />
      <circle cx="8" cy="8" r="6.2" fill="none" stroke={color} strokeWidth="2.3" strokeLinecap="round"
        pathLength={4} strokeDasharray="1 3" transform={`rotate(${ang - 90} 8 8)`} />
    </svg>
  );
}

export interface WorkStep { at: number; doing: string; n: number }

/** The Working card's content. Its box (white, rounded, shadow) is drawn by the caller, so it can morph
 *  into the answer (the same message). `stopAt` presses Stop. */
export function WorkingCard({ t, steps, stopAt, of = 8, style }: { t: number; steps: WorkStep[]; stopAt?: number; of?: number; style?: CSSProperties }) {
  let i = 0;
  for (let k = 0; k < steps.length; k++) if (t >= steps[k].at) i = k;
  let change = -1;
  for (let k = 1; k <= i; k++) if (steps[k].n !== steps[k - 1].n) change = k;
  const n = change >= 0 ? <Roll t={t} at={steps[change].at} from={steps[change - 1].n} to={steps[change].n} /> : <>{steps[i].n}</>;
  return (
    <div className="st-work" style={style}>
      <Spinner t={t} />
      <div className="st-work-txt">
        <Swap t={t} items={steps.map((s) => ({ at: s.at, node: <>Working on it: {s.doing}</> }))} />
        <small>Step {n} of about {of}</small>
      </div>
      <Btn t={t} at={stopAt}>Stop</Btn>
    </div>
  );
}
