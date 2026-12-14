// W5's weekly digest card (truth sheet 1.10), look D, drawn after the code: max/teams/plan_cards.py digest() (the
// title in bold, "{week} · {count}" small and subtle under it, then one block per section that has lines: "{icon}
// **{title}**" and its "- {line}" rows; sections without lines are left out) with the lines of max/plans/digest.py.
// The words are passed in by the clip; this file only draws them. The white box comes from plan-parts (PlanCardShell).
import type { CSSProperties, ReactNode } from "react";
import { Emoji, PlanCardShell } from "./plan-parts";
import "./w5-digest.css";

export interface DigestSection { icon: string; title: string; lines: ReactNode[] }

/** A markdown link in a card line (the digest links each decision to its message and each task to its plan card). */
export const DigestLink = ({ children }: { children: ReactNode }) => <span className="w5d-link">{children}</span>;

/** highlight.sweep behind a line's words: `p` 0..1 sweeps it in from the left, `a` fades it out. */
export function DigestHl({ p, a = 1, children }: { p: number; a?: number; children: ReactNode }) {
  const c = `rgb(31 164 99 / ${0.26 * a})`;
  return <span className="w5d-hl" style={{ backgroundImage: `linear-gradient(${c}, ${c})`, backgroundSize: `${100 * p}% 100%` }}>{children}</span>;
}

/** The card. `styles[0]` = the head (title + week line), `styles[i + 1]` = section i (card.in stagger, soft focus).
 *  `mk` marks parts for measuring: "head", "sec0", "sec1", … and the card itself ("card"). */
export function WeeklyDigestCard({ width, title, sub, sections, styles = [], mk }: {
  width: number; title: string; sub: string; sections: DigestSection[]; styles?: (CSSProperties | undefined)[];
  mk?: (k: string) => (el: HTMLElement | null) => void;
}) {
  return (
    <PlanCardShell width={width} innerRef={mk?.("card")}>
      <div ref={mk?.("head")} style={styles[0]}>
        <p className="pp-title"><Emoji>🗓️</Emoji> {title}</p>
        <p className="pp-sub">{sub}</p>
      </div>
      {sections.map((s, i) => (
        <div key={s.title} ref={mk?.(`sec${i}`)} style={styles[i + 1]}>
          <p className="w5d-sec"><Emoji>{s.icon}</Emoji> <b>{s.title}</b></p>
          {s.lines.map((l, j) => <p key={j} className="w5d-line">• {l}</p>)}
        </div>
      ))}
    </PlanCardShell>
  );
}
