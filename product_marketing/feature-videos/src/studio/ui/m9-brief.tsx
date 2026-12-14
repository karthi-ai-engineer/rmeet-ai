// M9 only: the meeting brief card (truth sheet 1.12; max/teams/brief_cards.py _build, content max/meetings/briefs.py),
// in the order Teams lays the Adaptive Card out: head "📅 {subject} · {time}" with the countdown pill on the right ·
// the people line · a separator · Agenda / Decided lately / Related files (a bold label, then its lines; the decision's
// words and the file name are links, as the card's markdown "[what](link)") · the foot · the action "Join meeting".
// The box is AcCard (approval-card kit); this file draws the content only. Nothing here moves on its own: the clip
// passes every style, highlight and press from t. Prefix: m9b-
import type { CSSProperties, ReactNode, Ref } from "react";
import { AcActions, AcFoot, AcLabel, AcLine } from "./approval-card";
import { Btn } from "./card";
import "./m9-brief.css";

export type BriefBlock = "head" | "agenda" | "decided" | "files" | "foot" | "acts";

export interface BriefDecision { what: string; when: string }
export interface BriefFile { name: string; changed: string }
export interface BriefData {
  subject: string; time: string; people: string; agenda: string[];
  decisions: BriefDecision[]; files: BriefFile[];
  /** the foot in its two parts (brief_cards.py FOOTER, joined with " · "): who gets it · where it is from */
  foot: [string, string];
}

/** highlight.sweep that runs across a wrapped line as one strip (slice), so a two-line line is swept left to right,
 *  line by line. `p` 0..1 sweeps in, `a` fades it out. */
export function BriefHl({ p, a = 1, children }: { p: number; a?: number; children: ReactNode }) {
  const c = `rgb(255 197 49 / ${0.6 * a})`;
  return (
    <span className="m9b-hl" style={{ backgroundImage: `linear-gradient(${c}, ${c})`, backgroundSize: `${100 * p}% 100%` }}>
      {children}
    </span>
  );
}

const Emo = ({ children }: { children: string }) => <span className="st-emoji m9b-emo" aria-hidden="true">{children}</span>;

/** "Starts in **15 min**" / "Started · **Join now**" as the card bolds them (brief_cards.py _label_text). */
export function pillWords(label: string): ReactNode {
  if (label.startsWith("Starts in ")) return <>Starts in <b>{label.slice("Starts in ".length)}</b></>;
  if (label.startsWith("Started")) return <>Started · <b>Join now</b></>;
  return label;
}

/** The brief's content. `pill` = the countdown pill (the clip draws it, so it can swap and resize); `st(block)` styles
 *  a block (card.in stagger, soft focus); `hl` = highlight progress per line ("a0", "a1" agenda, "d0", "f0", "foot" = the foot's second part: [p, fade]);
 *  `joinAt` presses Join meeting; `mk(key)` marks parts for measuring. */
export function BriefContent({ t, d, pill, st, hl = {}, joinAt, mk }: {
  t: number; d: BriefData; pill: ReactNode; st?: (b: BriefBlock) => CSSProperties | undefined;
  hl?: Record<string, [number, number]>; joinAt?: number; mk?: (k: string) => Ref<HTMLElement> | undefined;
}) {
  const s = (b: BriefBlock) => st?.(b);
  const h = (k: string, node: ReactNode) => (hl[k] ? <BriefHl p={hl[k][0]} a={hl[k][1]}>{node}</BriefHl> : node);
  return (
    <div className="ac-in m9b-in">
      <div ref={mk?.("head") as Ref<HTMLDivElement>} style={s("head")}>
        <div className="m9b-headrow">
          <p className="ac-head m9b-title"><Emo>📅</Emo><span>{d.subject} · {d.time}</span></p>
          <span ref={mk?.("pillslot") as Ref<HTMLSpanElement>} className="m9b-pillslot">{pill}</span>
        </div>
        <p className="m9b-people">{d.people}</p>
      </div>
      <div className="m9b-sep" />
      <div ref={mk?.("agenda") as Ref<HTMLDivElement>} className="m9b-block m9b-first" style={s("agenda")}>
        <AcLabel>Agenda</AcLabel>
        {d.agenda.map((a, i) => <AcLine key={a}>{h(`a${i}`, a)}</AcLine>)}
      </div>
      <div ref={mk?.("decided") as Ref<HTMLDivElement>} className="m9b-block" style={s("decided")}>
        <AcLabel>Decided lately</AcLabel>
        {d.decisions.map((x, i) => (
          <AcLine key={x.what} innerRef={mk?.(`d${i}`) as Ref<HTMLParagraphElement>}>
            {h(`d${i}`, <><Emo>📌</Emo> <span className="m9b-link">{x.what}</span> · {x.when}</>)}
          </AcLine>
        ))}
      </div>
      <div ref={mk?.("files") as Ref<HTMLDivElement>} className="m9b-block" style={s("files")}>
        <AcLabel>Related files</AcLabel>
        {d.files.map((f, i) => (
          <AcLine key={f.name} innerRef={mk?.(`f${i}`) as Ref<HTMLParagraphElement>}>
            {h(`f${i}`, <><Emo>📄</Emo> <span className="m9b-link">{f.name}</span> · changed {f.changed}</>)}
          </AcLine>
        ))}
      </div>
      <div className="m9b-footwrap" style={s("foot")}>
        <AcFoot innerRef={mk?.("foot") as Ref<HTMLParagraphElement>}>{d.foot[0]} · {h("foot", d.foot[1])}</AcFoot>
      </div>
      <div style={s("acts")}>
        <AcActions style={{ borderTop: "none", paddingTop: 0, marginTop: 10 }}>
          <Btn t={t} at={joinAt} innerRef={mk?.("join") as Ref<HTMLSpanElement>}>Join meeting</Btn>
        </AcActions>
      </div>
    </div>
  );
}

/** The countdown pill (Adaptive Card Container, style "accent"): its width comes from the clip (springs between the
 *  two labels' widths); `items` = each label with its opacity, crossfaded with a 2 px blur (card.status). */
export function BriefPill({ w, items, innerRef }: {
  w?: number; items: { node: ReactNode; a: number }[]; innerRef?: Ref<HTMLSpanElement>;
}) {
  return (
    <span ref={innerRef} className="m9b-pill" style={{ width: w }}>
      {items.map((it, i) => it.a > 0.001 && (
        <span key={i} className="m9b-pilltxt" style={{ opacity: it.a, filter: it.a < 1 ? `blur(${2 * (1 - it.a)}px)` : undefined }}>
          {it.node}
        </span>
      ))}
    </span>
  );
}
