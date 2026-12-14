// The summary card Max posts in the meeting chat after a call (Step 14; truth sheet 3.11-3.13), look D. Built for M6,
// reused by M7 (Forget a part) and E3. Laid out in the order of max/teams/call_cards.py summary(): the title bar
// (bold subject + "AI summary" tag, "Wed 9 Dec · 14:00–14:20 · 3 people") · recap · "✅ Decided" rows · "📌 Next steps"
// What / Who / By table (Who "not clear" in orange, By "–") · "❓ Still open" rows · every item ends with its "14:03 ▸"
// toggle, which opens the cited line ± 1 inside the card (an emphasis box, the cited line bold) · foot lines ("⏸ Paused
// …") · "✅ Saved by {name} at {at} ({n} decision)" · actions Save decisions / Forget a part (+ the Forget panel, M7).
//
// How to use (every frame a pure function of t; the clip passes all progress values):
//   const sum = useSummaryLayout(DATA, CARD_W);      // measures every part once (render {sum.probe} once, hidden)
//   const s: SummaryState = { open: { d0: p }, saved: q, ... };
//   const geo = sum.geo(s);                          // card height, each part's y, toggle and button boxes
//   <SummaryCard t={t} d={DATA} width={CARD_W} geo={geo} s={s} />
// The card grows and shrinks by its parts only (translateY + clip-path; the white box's height), never by a re-layout.
// Words are passed in by the clip (real code texts; recap and items are AI words); this file only draws them.
import type { CSSProperties, ReactNode } from "react";
import type { Box } from "../camera";
import { clamp } from "../kit";
import { useMeasure } from "../measure";
import { Tick } from "./approval-card";
import { Btn } from "./card";
import { defocus } from "./window";
import "./m6-summary.css";

// ---------------------------------------------------------------- data

/** One line of the call text, as the toggle shows it: "14:03  Prince: We keep the old price for Northwind." */
export interface SumLine { at: string; who: string; text: string; cited?: boolean }
/** One item (a decision or an open question): its text, the time on its toggle and the lines it opens. */
export interface SumItem { text: string; at?: string; lines?: SumLine[] }
/** One next step: What / Who / By. `who` missing = "not clear" (orange), `by` missing = "–". */
export interface SumStep extends SumItem { who?: string; by?: string }

export interface SummaryData {
  subject: string;
  /** "Wed 9 Dec · 14:00–14:20 · 3 people" */
  sub: string;
  recap?: string;
  decided: SumItem[];
  steps: SumStep[];
  open: SumItem[];
  /** small grey foot lines ("⏸ Paused 14:05–14:07 (nothing heard)", "Only the end of a long call was summarised, …") */
  foot?: string[];
  /** "Saved by Rachitaa at 14:23 (1 decision)" (the ✅ is drawn); shown as `state.saved` grows */
  saved?: string;
  /** the buttons the card offers (Save decisions: something decided and not saved yet; Forget a part: a cited line left) */
  save?: boolean;
  forget?: boolean;
  /** M7: the Forget a part panel's content (Action.ShowCard, under the actions); opened by `state.panel` */
  panel?: ReactNode;
}

/** Part keys: "head", "recap", section labels "dh" / "sh" / "sc" (the What-Who-By row) / "oh", items "d0", "s1", "o0",
 *  their opened lines "d0x", foot lines "f0", "saved", "acts", "panel". Sections for soft focus: "head", "recap",
 *  "decided", "steps", "open", "foot", "saved", "acts", "panel". */
export type SumSection = "head" | "recap" | "decided" | "steps" | "open" | "foot" | "saved" | "acts" | "panel";

export interface SummaryState {
  /** item key → how far its lines are open (0..1) */
  open?: Record<string, number>;
  /** 0..1: the saved line takes its room and comes in */
  saved?: number;
  /** when the ✅ of the saved line draws (success.tick) */
  tickAt?: number;
  /** 0..1: Save decisions leaves (fades; Forget a part slides into its place) */
  saveGone?: number;
  /** item key → 0..1 leaving (M7: its cited line was forgotten) */
  gone?: Record<string, number>;
  /** 0..1: the Forget a part panel opens (M7) */
  panel?: number;
  /** button presses (ms): Save decisions, Forget a part */
  savePressAt?: number;
  forgetPressAt?: number;
  /** item key → 0..1 hover on its "14:03 ▸" */
  hot?: Record<string, number>;
  /** highlight.sweep 0..1: an item key sweeps its text, "<item>x" sweeps the cited line */
  hl?: Record<string, number>;
  /** highlight colour (default: the meetings orange, light) */
  hlColor?: string;
  /** soft focus 0..1 per part key or per section (the part key wins) */
  soft?: Partial<Record<string, number>>;
  /** camera zoom, so the soft focus blur stays the same size on screen */
  z?: number;
}

// ---------------------------------------------------------------- small pieces

const HL = "rgb(247 99 12 / 0.2)";

function Hl({ p, color, children }: { p?: number; color: string; children: ReactNode }) {
  if (!p) return <>{children}</>;
  return <span className="m6s-hl" style={{ backgroundImage: `linear-gradient(${color}, ${color})`, backgroundSize: `${100 * p}% 100%` }}>{children}</span>;
}

/** "14:03 ▸" (call_cards.py _toggle: accent colour, small, no wrap). `hot` 0..1 = hovered. */
function Toggle({ at, hot = 0, innerRef }: { at: string; hot?: number; innerRef?: (el: HTMLElement | null) => void }) {
  return (
    <span ref={innerRef} className="m6s-tg" style={hot > 0 ? { background: `rgb(47 91 234 / ${0.12 * hot})` } : undefined}>
      {at}<i>▸</i>
    </span>
  );
}

type Mark = (k: string) => (el: HTMLElement | null) => void;
const noMark: Mark = () => () => undefined;

interface Part { key: string; section: SumSection; kind: "fixed" | "item" | "x" | "saved" | "panel" | "acts"; item?: string }

/** The parts of a card, top to bottom (the ones its data has). */
function partsOf(d: SummaryData): Part[] {
  const out: Part[] = [{ key: "head", section: "head", kind: "fixed" }];
  if (d.recap) out.push({ key: "recap", section: "recap", kind: "fixed" });
  const sec = (items: SumItem[], p: "d" | "s" | "o", section: SumSection, heads: string[]) => {
    if (!items.length) return;
    for (const h of heads) out.push({ key: h, section, kind: "fixed" });
    items.forEach((x, i) => {
      out.push({ key: `${p}${i}`, section, kind: "item", item: `${p}${i}` });
      if (x.lines?.length) out.push({ key: `${p}${i}x`, section, kind: "x", item: `${p}${i}` });
    });
  };
  sec(d.decided, "d", "decided", ["dh"]);
  sec(d.steps, "s", "steps", ["sh", "sc"]);
  sec(d.open, "o", "open", ["oh"]);
  (d.foot ?? []).forEach((_, i) => out.push({ key: `f${i}`, section: "foot", kind: "fixed" }));
  if (d.saved) out.push({ key: "saved", section: "saved", kind: "saved" });
  if (d.save || d.forget) out.push({ key: "acts", section: "acts", kind: "acts" });
  if (d.panel) out.push({ key: "panel", section: "panel", kind: "panel" });
  return out;
}

const itemOf = (d: SummaryData, key: string): SumItem | SumStep => {
  const i = Number(key.slice(1));
  return key[0] === "d" ? d.decided[i] : key[0] === "s" ? d.steps[i] : d.open[i];
};

/** One part's content (the same in the probe and in the live card). */
function partNode(d: SummaryData, p: Part, t: number, s: SummaryState, mk: Mark, slide = 0): ReactNode {
  const hl = s.hl ?? {}, col = s.hlColor ?? HL;
  switch (p.key) {
    case "head": return (
      <div className="m6s-head">
        <p className="m6s-title"><b>{d.subject}</b><span className="m6s-tag">AI summary</span></p>
        <p className="m6s-sub">{d.sub}</p>
      </div>
    );
    case "recap": return <p className="m6s-recap">{d.recap}</p>;
    case "dh": return <p className="m6s-sec"><span className="st-emoji">✅</span>Decided</p>;
    case "sh": return <p className="m6s-sec"><span className="st-emoji">📌</span>Next steps</p>;
    case "oh": return <p className="m6s-sec"><span className="st-emoji">❓</span>Still open</p>;
    case "sc": return <div className="m6s-cols"><div className="m6s-grid"><span>What</span><span>Who</span><span>By</span><span /></div></div>;
    case "saved": return <div className="m6s-saved"><p><Tick t={t} atMs={s.tickAt} size={14} />{d.saved}</p></div>;
    case "panel": return <div className="m6s-panel">{d.panel}</div>;
    case "acts": {
      const saveA = 1 - clamp(0, 1, (s.saveGone ?? 0) * 2.2);
      return (
        <div className="m6s-acts">
          <div>
            {d.save && (
              <Btn t={t} at={s.savePressAt} primary innerRef={mk("b_save")}
                style={saveA < 1 ? { opacity: saveA, filter: `blur(${2 * (1 - saveA)}px)` } : undefined}>Save decisions</Btn>
            )}
            {d.forget && (
              <span className="st-anchor" style={slide ? { transform: `translateX(${-slide}px)` } : undefined}>
                <Btn t={t} at={s.forgetPressAt} innerRef={mk("b_forget")}>Forget a part</Btn>
              </span>
            )}
          </div>
        </div>
      );
    }
  }
  if (p.key[0] === "f") return <p className="m6s-foot">{d.foot?.[Number(p.key.slice(1))]}</p>;
  const item = p.item!;
  const x = itemOf(d, item);
  if (p.kind === "x") return (
    <div className="m6s-xrow">
      <div className="m6s-ctx">
        {(x.lines ?? []).map((l, i) => (
          <p key={i} className={l.cited ? "on" : undefined}>
            <Hl p={l.cited ? hl[`${item}x`] : 0} color={col}><time>{l.at}</time> {l.who}: {l.text}</Hl>
          </p>
        ))}
      </div>
    </div>
  );
  const tg = x.at ? <Toggle at={x.at} hot={s.hot?.[item]} innerRef={mk(`t_${item}`)} /> : <span />;
  if (item[0] === "s") {
    const st = x as SumStep;
    return (
      <div className="m6s-srow">
        <div className="m6s-grid">
          <span><Hl p={hl[item]} color={col}>{st.text}</Hl></span>
          <span className={st.who ? undefined : "m6s-unclear"}>{st.who ?? "not clear"}</span>
          <span>{st.by ?? "–"}</span>
          {tg}
        </div>
      </div>
    );
  }
  return <div className="m6s-row"><p className="m6s-line"><span><Hl p={hl[item]} color={col}>{x.text}</Hl></span>{tg}</p></div>;
}

// ---------------------------------------------------------------- layout

/** Where everything is for a state: the card height, each part's top (card-local), and the boxes the clip aims the
 *  camera and the cursor at (card-local, the parts at their places for this state). */
export interface SumGeo {
  h: number;
  y: Record<string, number>;
  /** each part's room now (0 while closed) and its full height */
  room: Record<string, number>;
  full: Record<string, number>;
  part: (key: string) => Box;
  toggle: (item: string) => Box;
  button: (which: "save" | "forget") => Box;
}

/** How much room a part takes in a state (0..1). */
function factorOf(p: Part, s: SummaryState, d: SummaryData): number {
  const gone = (k?: string) => (k ? clamp(0, 1, s.gone?.[k] ?? 0) : 0);
  switch (p.kind) {
    case "item": return 1 - gone(p.item);
    case "x": return clamp(0, 1, s.open?.[p.item!] ?? 0) * (1 - gone(p.item));
    case "saved": return clamp(0, 1, s.saved ?? 0);
    case "panel": return clamp(0, 1, s.panel ?? 0);
    default: break;
  }
  // a section label leaves with the last of its items
  const sec = p.key === "dh" ? d.decided.map((_, i) => `d${i}`) : p.key === "sh" || p.key === "sc" ? d.steps.map((_, i) => `s${i}`)
    : p.key === "oh" ? d.open.map((_, i) => `o${i}`) : [];
  return sec.length ? 1 - Math.min(...sec.map((k) => gone(k))) : 1;
}

/** Measure every part of the card once (after fonts load). Render `probe` once, anywhere inside the clip's root. */
export function useSummaryLayout(d: SummaryData, width: number) {
  const m = useMeasure();
  const parts = partsOf(d);
  const probe = (
    <div ref={m.root} className="st-probe" aria-hidden="true">
      <div className="m6s-flow" style={{ width }}>
        {parts.map((p) => <div key={p.key} ref={m.mark(`p_${p.key}`)} className="m6s-part">{partNode(d, p, 0, {}, m.mark)}</div>)}
        {!parts.some((p) => p.kind === "acts") && <div className="m6s-end" />}
      </div>
    </div>
  );
  const full: Record<string, number> = {};
  const at0: Record<string, Box> = {};
  for (const p of parts) {
    const b = m.get(`p_${p.key}`, { x: 0, y: 0, w: width, h: 24 });
    full[p.key] = b.h; at0[p.key] = b;
  }
  const rel = (mark: string, part: string, fb: Box): Box => {
    const b = m.get(mark), pb = at0[part];
    return b.w ? { x: b.x - pb.x, y: b.y - pb.y, w: b.w, h: b.h } : fb;
  };
  const tail = parts.some((p) => p.kind === "acts") ? 0 : 14;

  const geo = (s: SummaryState): SumGeo => {
    const y: Record<string, number> = {}, room: Record<string, number> = {};
    let cur = 0;
    for (const p of parts) {
      y[p.key] = cur;
      room[p.key] = full[p.key] * factorOf(p, s, d);
      cur += room[p.key];
    }
    const h = cur + tail;
    const part = (k: string): Box => ({ x: 0, y: y[k] ?? 0, w: width, h: full[k] ?? 0 });
    const toggle = (item: string): Box => {
      const r = rel(`t_${item}`, item, { x: width - 60, y: 6, w: 46, h: 18 });
      return { ...r, y: (y[item] ?? 0) + r.y };
    };
    const button = (which: "save" | "forget"): Box => {
      const r = rel(`b_${which}`, "acts", { x: which === "save" ? 16 : 140, y: 13, w: 116, h: 30 });
      return { ...r, y: (y.acts ?? 0) + r.y };
    };
    return { h, y, room, full, part, toggle, button };
  };
  return { probe, ready: m.ready, geo, parts };
}

// ---------------------------------------------------------------- the live card

/** The card at t in state `s`, its parts placed by `geo` (from the same state). Its top-left is the element's own. */
export function SummaryCard({ t, d, width, geo, s, style }: {
  t: number; d: SummaryData; width: number; geo: SumGeo; s: SummaryState; style?: CSSProperties;
}) {
  const parts = partsOf(d);
  const z = s.z ?? 1;
  // Forget a part slides left into the place Save decisions leaves (transform only)
  const saveBox = geo.button("save"), forgetBox = geo.button("forget");
  const slide = d.save && d.forget ? (forgetBox.x - saveBox.x) * clamp(0, 1, s.saveGone ?? 0) : 0;
  return (
    <div className="m6s-card" style={{ width, height: geo.h, ...style }}>
      <div className="m6s-box" style={{ height: geo.h }} />
      {parts.map((p) => {
        const full = geo.full[p.key], room = geo.room[p.key];
        if (room <= 0.01) return null;
        const f = full > 0 ? room / full : 1;
        const soft = s.soft?.[p.key] ?? s.soft?.[p.section] ?? 0;
        const fade = p.kind === "fixed" || p.kind === "acts" ? 1 : p.kind === "item" ? clamp(0, 1, f * 1.6 - 0.6) : clamp(0, 1, f * 1.4 - 0.25);
        const clip = f < 0.999 ? `inset(0 0 ${(full - room).toFixed(2)}px 0)` : undefined;
        const fs = defocus(soft, z);
        const op = (fs?.opacity !== undefined ? Number(fs.opacity) : 1) * fade;
        const rise = p.kind === "saved" || p.kind === "x" ? 4 * (1 - f) : 0;
        return (
          <div key={p.key} className="m6s-part m6s-abs" style={{
            transform: `translateY(${geo.y[p.key] + rise}px)`, opacity: op < 1 ? op : undefined,
            filter: fs?.filter, clipPath: clip,
          }}>
            {partNode(d, p, t, s, noMark, p.kind === "acts" ? slide : 0)}
          </div>
        );
      })}
    </div>
  );
}
