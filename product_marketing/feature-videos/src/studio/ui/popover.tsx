// The citation popover (truth sheet 1.1): number · icon · title (≤ 80 chars) · "quote" (≤ 160) ·
// up to 3 chips (≤ 28 each) · Open (only when there is a link). Positioned and animated by the clip.
import type { CSSProperties, Ref } from "react";
import { Btn } from "./card";

export interface Source { n: number; icon: string; title: string; quote: string; chips: string[]; open: boolean }

export function SourcePopover({ t, src, pressOpen, openRef, innerRef, style }: {
  t: number; src: Source; pressOpen?: number; openRef?: Ref<HTMLSpanElement>; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  return (
    <div ref={innerRef} className="st-pop" role="dialog" aria-label={`Source ${src.n}`} style={style}>
      <div className="st-pop-head">
        <span className="st-cite st-cite-big">{src.n}</span>
        <span className="st-pop-ico st-emoji" aria-hidden="true">{src.icon}</span>
        <b>{src.title}</b>
      </div>
      <blockquote>“{src.quote}”</blockquote>
      <div className="st-pop-foot">
        {src.chips.slice(0, 3).map((c) => <span key={c} className="st-chip">{c.length > 28 ? `${c.slice(0, 27)}…` : c}</span>)}
        {src.open && <span ref={openRef} className="st-open"><Btn t={t} at={pressOpen} primary>Open</Btn></span>}
      </div>
    </div>
  );
}
