// C13's parts. Prefix: c13-  (imported only by src/clips/C13.tsx; nothing here animates on its own: every changing
// value comes in as a number set by the clip from t)
// - RailMax: Max's app in Teams' left bar (look D rail slot), drawn over the window's own rail, with a small "Max"
//   tooltip on hover. `on` 0..1 = the app is the open one (the rail's orange tile, as look D marks the active app).
// - DeckView: the launch deck opened from the citation (Teams opens a file link in its file view): the slide strip and
//   the title slide of world/facts.yaml "launch-deck" v2 ("Raptor X9 launch plan" / "Product Planning · v{version}",
//   simple names: "New laptop launch plan"), with "v2" highlighted (`hl`).
// - KnowledgePage: Max app › Knowledge as teams_sim/web/src/KnowledgeTab.tsx draws it (the search card: title, line,
//   search box + Search, "Searching as …", then the empty state, "Searching…" or the results). Real texts. Left out:
//   the status panel beside it ("What Max has read", below the fold at this size) and the developer badges and score
//   on each result ("keyword #1", "score 0.0312": never on screen, scripts "developer views").
import type { CSSProperties, ReactNode } from "react";
import { MaxCharacter } from "../../../../website/site/src/components/MaxCharacter";
import { mix } from "../kit";
import { Spinner } from "./status";
import { Caret } from "./typing";
import { FileIcon } from "./c3-files";
import "./c13-parts.css";

type Mark = (k: string) => (el: HTMLElement | null) => void;

// ---------------------------------------------------------------- the rail
/** Slot geometry of look D's rail (studio.css .cb-rail: icons 24, gap 14, from 20). */
export const RAIL = { icon: 24, first: 20, step: 38, inset: 17 };

/** Max's app icon in the rail: his face on a white tile; `on` (0..1) = the open app (orange ring + full strength). */
export function RailMax({ on, tip = 0, style }: { on: number; tip?: number; style?: CSSProperties }) {
  return (
    <span className="c13-railmax" style={style}>
      <span className="c13-railmax-tile" style={{ opacity: mix(0.72, 1, on), boxShadow: `0 0 0 ${2.5 * on}px var(--orange)` }}>
        <MaxCharacter still size={20} />
      </span>
      {tip > 0 && (
        <span className="c13-tip" style={{ opacity: tip, transform: `translate(${-4 * (1 - tip)}px, -50%) scale(${mix(0.97, 1, tip)})` }}>Max</span>
      )}
    </span>
  );
}

// ---------------------------------------------------------------- the opened deck
export const DECK = { strip: 22, thumbW: 92, gap: 12, slideX: 146, slideW: 400 };
const thumbH = Math.round((DECK.thumbW * 9) / 16);
const slideH = Math.round((DECK.slideW * 9) / 16);

/** A tiny slide in the strip: just its shapes (1 title, 2 key dates, 3 the chart, 4 risks). */
function Thumb({ n, on }: { n: number; on: boolean }) {
  const lines = (k: number, w: number[]) => w.slice(0, k).map((x, i) => <i key={i} style={{ width: `${x}%` }} />);
  return (
    <div className={`c13-thumb${on ? " is-on" : ""}`} style={{ width: DECK.thumbW, height: thumbH }}>
      <span className="c13-thumb-no">{n}</span>
      {n === 1 && <div className="c13-thumb-title"><b /><i /></div>}
      {n === 2 && <div className="c13-thumb-lines"><b />{lines(4, [70, 58, 76, 64])}</div>}
      {n === 3 && (
        <div className="c13-thumb-chart"><b />
          <div>{[40, 60, 70, 70].map((h, i) => <span key={i} style={{ height: `${h}%` }} />)}</div>
        </div>
      )}
      {n === 4 && <div className="c13-thumb-lines"><b />{lines(3, [66, 52, 74])}</div>}
    </div>
  );
}

/** The deck as Teams' file view shows it: the slide strip, then slide 1. `hl` 0..1 sweeps the highlight over "v2". */
export function DeckView({ hl = 0, mk }: { hl?: number; mk?: Mark }) {
  return (
    <div className="c13-deck">
      <div className="c13-strip" style={{ left: DECK.strip, top: DECK.strip }}>
        {[1, 2, 3, 4].map((n) => <Thumb key={n} n={n} on={n === 1} />)}
      </div>
      <div ref={mk?.("slide")} className="c13-slide" style={{ left: DECK.slideX, top: DECK.strip, width: DECK.slideW, height: slideH }}>
        <span className="c13-slide-bar" />
        <p className="c13-slide-title">New laptop launch plan</p>
        <p className="c13-slide-sub">
          Product Planning ·{" "}
          <span ref={mk?.("v2")} className="c13-v2">
            {hl > 0 && <span className="c13-band" style={{ transform: `scaleX(${hl})` }} />}
            <span style={{ position: "relative" }}>v2</span>
          </span>
        </p>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- Max app › Knowledge
const I = {
  search: (s = 16) => (
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden="true">
      <circle cx="7" cy="7" r="4.6" /><path d="M10.4 10.4 L14 14" />
    </svg>
  ),
  lock: (
    <svg width="11" height="11" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.3" aria-hidden="true">
      <rect x="2.2" y="5.2" width="7.6" height="5.4" rx="1.3" /><path d="M3.9 5.2 V3.8 a2.1 2.1 0 0 1 4.2 0 V5.2" />
    </svg>
  ),
  chevron: (
    <svg width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true"><path d="M3.5 2 L6.8 5 L3.5 8" /></svg>
  ),
  channel: (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" aria-hidden="true">
      <circle cx="6.4" cy="6.2" r="2.3" /><circle cx="12.2" cy="6.8" r="1.8" />
      <path d="M2.4 14.2 c0.4-2.4 2-3.7 4-3.7 s3.6 1.3 4 3.7" /><path d="M11.2 10.6 c1.9-0.3 3.6 0.8 4.1 3.2" />
    </svg>
  ),
  chat: (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 4.6 a1.8 1.8 0 0 1 1.8 -1.8 h8.4 a1.8 1.8 0 0 1 1.8 1.8 v5.6 a1.8 1.8 0 0 1 -1.8 1.8 H8 l-3.2 2.8 v-2.8 h0 A1.8 1.8 0 0 1 3 10.2 Z" />
    </svg>
  ),
};

/** One result (KnowledgeTab Hit): icon · title (closed: chevron right) · where · who and when · snippet (query words marked). */
export interface KHit { kind: "thread" | "chat" | "pptx"; title: string; where: string; meta: string; snippet: ReactNode }

/** Text with the query words marked (KnowledgeTab Marked: <mark>, yellow). */
export function Marked({ text, words }: { text: string; words: string[] }) {
  const re = new RegExp(`(${words.join("|")})`, "gi");
  return <>{text.split(re).map((p, i) => (i % 2 ? <mark key={i} className="c13-mark">{p}</mark> : p))}</>;
}

function Hit({ hit, style, mk, k, whereHl = 0 }: { hit: KHit; style?: CSSProperties; mk?: Mark; k: string; whereHl?: number }) {
  return (
    <div ref={mk?.(k)} className="c13-hit" style={style}>
      <span className="c13-hit-ico">{hit.kind === "pptx" ? <FileIcon kind="pptx" size={18} /> : hit.kind === "chat" ? I.chat : I.channel}</span>
      <span className="c13-hit-title">{I.chevron}<b>{hit.title}</b></span>
      <span className="c13-hit-where">
        {whereHl > 0 && <span className="c13-band c13-band-line" style={{ transform: `scaleX(${whereHl})` }} />}
        <span style={{ position: "relative" }}>{hit.where}</span>
      </span>
      <span className="c13-hit-meta">{hit.meta}</span>
      <p className="c13-hit-snip">{hit.snippet}</p>
    </div>
  );
}

/** The Knowledge search card at time t (all states drawn from numbers, nothing reflows: the results area is fixed).
 *  typed: how many characters of `query` are in the box (-1 = none yet: placeholder), caretOn: the caret;
 *  empty / spin / res: opacity of the empty state, "Searching…" and the results header; hits: per-hit enter
 *  {opacity, transform}; whereHl: per-hit highlight on the "where" line. */
export function KnowledgePage({ t = 0, query, typed, caretOn = false, empty = 1, spin = 0, res = 0, hits = [], hitStyle = [],
  whereHl = [], count, mk, soft = () => undefined }: {
  t?: number; query: string; typed: number; caretOn?: boolean; empty?: number; spin?: number; res?: number;
  hits?: KHit[]; hitStyle?: (CSSProperties | undefined)[]; whereHl?: number[]; count: number; mk?: Mark;
  soft?: (k: string) => CSSProperties | undefined;
}) {
  const shown = typed < 0 ? "" : query.slice(0, typed);
  return (
    <div className="c13-kn">
      <div ref={mk?.("k-card")} className="c13-kn-card">
        <div style={soft("k-top")}>
          <p className="c13-kn-h2">Knowledge</p>
          <p className="c13-kn-sub">What Max knows from the team's channels, chats and files, and exactly where it comes from.</p>
        </div>
        <div ref={mk?.("k-row")} className="c13-kn-row">
          <span className="c13-kn-box">
            <span className="c13-kn-box-ico">{I.search(17)}</span>
            {typed < 0
              ? <span className="c13-kn-ph">Search Max's knowledge</span>
              : <span className="c13-kn-q">{shown}<Caret on={caretOn} /><span style={{ visibility: "hidden" }}>{query.slice(shown.length)}</span></span>}
          </span>
          <span className="c13-kn-go">Search</span>
        </div>
        <p className="c13-kn-as" style={soft("k-as")}>{I.lock}<span>Searching as <b>Rachitaa</b> — you only see what Rachitaa may see.</span></p>

        <div className="c13-kn-body">
          {empty > 0 && (
            <div className="c13-kn-center" style={{ opacity: empty }}>
              <span className="c13-kn-center-ico">{I.search(22)}</span>
              <b>Search everything Max has read</b>
              <span>Channel threads, chats and files: Excel rows, slides, pages, even scans and pictures.</span>
            </div>
          )}
          {spin > 0 && (
            <div className="c13-kn-center c13-kn-spin" style={{ opacity: spin }}>
              <Spinner t={t} size={18} />
              <span>Searching…</span>
            </div>
          )}
          <p ref={mk?.("k-head")} className="c13-kn-head" style={{ opacity: res }}>
            {count} best pieces for "{query}" · click one to read all of it
          </p>
          <div className="c13-kn-hits">
            {hits.map((h, i) => <Hit key={i} k={`k-hit${i}`} mk={mk} hit={h} style={hitStyle[i]} whereHl={whereHl[i] ?? 0} />)}
          </div>
        </div>
      </div>
    </div>
  );
}
