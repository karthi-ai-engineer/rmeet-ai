// C3's file parts. Prefix: c3-
// - FilePopover: the citation popover for a FILE source (truth sheet 1.1): number · file-type icon · title
//   "{file} › {slide 3 | sheet Stock, rows 2-3}" (just the file name for a photo) · "quote" (≤ 160) · chips [place, day]
//   (each ≤ 28) · Open. A copy of the shared SourcePopover with the sim's file-type icon (teams_sim ui.tsx LINK_ICONS:
//   image purple, pptx red-orange, xlsx green) and, as in the sim's CitationCard, Open on its own row when the chips
//   fill the line. Same classes (st-pop…), so it looks like C1's popover.
// - FilePeek + WhiteboardPhoto / LaunchSlide / StockSheet: the file Max read, drawn beside the app (a clip
//   annotation outside the Teams window) with the spot his answer came from highlighted. Contents are the world's
//   files (world/facts.yaml: whiteboard, launch-deck slide 3, stock-plan) in the clips' simple names.
// Nothing here animates on its own: `hl` (0..1) is the highlight's progress, set by the clip from t.
import type { CSSProperties, ReactNode, Ref } from "react";
import { mix, seeded } from "../kit";
import { Btn } from "./card";
import "./c3-files.css";

export type FileKind = "image" | "pptx" | "xlsx";
const KIND_COLOR: Record<FileKind, string> = { image: "#8764B8", pptx: "#C43E1C", xlsx: "#107C41" };

/** Small file-type icon (drawn like Fluent's Image / SlideText / Table 16, in the sim's colours). */
export function FileIcon({ kind, size = 14 }: { kind: FileKind; size?: number }) {
  const c = KIND_COLOR[kind];
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" fill="none" stroke={c} strokeWidth="1.35" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true">
      <rect x="1.75" y="2.75" width="12.5" height="10.5" rx="2" />
      {kind === "image" && <>
        <circle cx="5.6" cy="6.2" r="1.15" fill={c} stroke="none" />
        <path d="M2.4 12.2 L6.4 8.7 L8.9 10.7 L10.9 9.1 L13.6 11.4" />
      </>}
      {kind === "pptx" && <><path d="M4.6 6.4 H11.4" /><path d="M4.6 9.4 H9.2" /></>}
      {kind === "xlsx" && <><path d="M1.75 6.4 H14.25" /><path d="M1.75 9.8 H14.25" /><path d="M6.2 2.75 V13.25" /></>}
    </svg>
  );
}

export interface FileSource { n: number; kind: FileKind; title: string; quote: string; chips: string[] }

/** The citation popover for a file (positioned and animated by the clip). */
export function FilePopover({ t, src, pressOpen, innerRef, style, quoteStyle }: {
  t: number; src: FileSource; pressOpen?: number; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
  /** e.g. soft focus on the quote, so the eye goes to the title and the chips (the text stays the real text) */
  quoteStyle?: CSSProperties;
}) {
  return (
    <div ref={innerRef} className="st-pop c3-pop" role="dialog" aria-label={`Source ${src.n}`} style={style}>
      <div className="st-pop-head">
        <span className="st-cite st-cite-big">{src.n}</span>
        <span className="st-pop-ico" aria-hidden="true"><FileIcon kind={src.kind} /></span>
        <b>{src.title}</b>
      </div>
      <blockquote style={quoteStyle}>“{src.quote}”</blockquote>
      <div className="st-pop-foot">
        {src.chips.slice(0, 3).map((c) => <span key={c} className="st-chip">{c.length > 28 ? `${c.slice(0, 27)}…` : c}</span>)}
        <span className="st-open"><Btn t={t} at={pressOpen} primary>Open</Btn></span>
      </div>
    </div>
  );
}

/** Peek card sizes (units). Every file gets the same card, so one file swaps for the next without a jump. */
export const PEEK = { w: 300, head: 40, body: 180 };

/** The file beside the app: icon + name (+ the spot, small), then the file itself. */
export function FilePeek({ kind, name, spot, children, style, innerRef }: {
  kind: FileKind; name: string; spot?: string; children: ReactNode; style?: CSSProperties; innerRef?: Ref<HTMLDivElement>;
}) {
  return (
    <div ref={innerRef} className="c3-peek" style={{ width: PEEK.w, ...style }}>
      <div className="c3-peek-head">
        <span className="c3-peek-ico"><FileIcon kind={kind} /></span>
        <b>{name}</b>
        {spot && <small>{spot}</small>}
      </div>
      <div className="c3-peek-body" style={{ height: PEEK.body }}>{children}</div>
    </div>
  );
}

/** The highlight band: sweeps in from the left (KIT.highlight look). */
function Band({ hl, style }: { hl: number; style: CSSProperties }) {
  if (hl <= 0) return null;
  return <span className="c3-band" style={{ ...style, transform: `scaleX(${hl})` }} />;
}

// ---------------------------------------------------------------- the whiteboard photo
/** world/facts.yaml "whiteboard": a phone photo, marker colours blue / black / red in turn. */
export const WB_LINES = ["LAUNCH TIMELINE", "parts in: 3 wks before", "launch post: 1 wk before", "launch: Wed 20 Jan", "owner: Prince"];
const MARKER = ["#1f3ca8", "#1e1e1e", "#be1e1e"];
const WB_HL = 3;   // "launch: Wed 20 Jan": what the answer read

export function WhiteboardPhoto({ hl = 0 }: { hl?: number }) {
  const rnd = seeded(1205);
  return (
    <div className="c3-wb">
      {WB_LINES.map((line, i) => {
        const x = 24 + Math.round((rnd() - 0.5) * 8);
        const y = i === 0 ? 20 : 54 + (i - 1) * 25;
        const on = i === WB_HL;
        return (
          <p key={i} className={`c3-wb-line${i === 0 ? " is-head" : ""}`}
            style={{ transform: `translate(${x}px, ${y}px)`, color: MARKER[i % 3], opacity: on ? 1 : mix(1, 0.4, hl) }}>
            {on && <Band hl={hl} style={{ left: -8, right: -8, top: -6, bottom: -7 }} />}
            <span style={{ position: "relative" }}>{line}</span>
          </p>
        );
      })}
      <span className="c3-wb-tray" />
    </div>
  );
}

// ---------------------------------------------------------------- the slide with its chart
/** world/facts.yaml "launch-deck" v2, slide 3: "First batch by week", bar chart "Units built per week (first batch)". */
export const SLIDE_BARS = [400, 600, 700, 700];
const SLIDE_HL = 2;   // week 3

export function LaunchSlide({ hl = 0 }: { hl?: number }) {
  const W = 272, H = 153;                       // 16:9
  const x0 = 24, x1 = W - 14, base = 128, top = 56, max = 800;
  const col = (x1 - x0) / SLIDE_BARS.length;
  const bw = 32;
  const y = (v: number) => base - ((base - top) * v) / max;
  return (
    <>
      <div className="c3-slide-bg" />
      <div className="c3-slide" style={{ left: (PEEK.w - W) / 2, top: (PEEK.body - H) / 2, width: W, height: H }}>
        <p className="c3-slide-title">First batch by week</p>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} aria-hidden="true">
          <text x={14} y={38} fontSize="8.5" fill="#6b7280" fontWeight="600">Units built per week (first batch)</text>
          {/* the highlight: a column behind week 3, swept up from the axis */}
          {hl > 0 && (() => {
            const cx = x0 + col * (SLIDE_HL + 0.5), b = base + 17, tp = y(SLIDE_BARS[SLIDE_HL]) - 18;
            return <rect x={cx - 26} y={tp} width={52} height={b - tp} rx={6} fill="rgb(47 91 234 / 0.16)"
              stroke="rgb(47 91 234 / 0.6)" strokeWidth="1.5"
              transform={`translate(0 ${b}) scale(1 ${hl}) translate(0 ${-b})`} />;
          })()}
          <line x1={x0 - 6} x2={x1 + 2} y1={base + 0.5} y2={base + 0.5} stroke="#c9ced6" strokeWidth="1" />
          {SLIDE_BARS.map((v, i) => {
            const cx = x0 + col * (i + 0.5);
            const on = i === SLIDE_HL;
            const dim = on ? 1 : mix(1, 0.35, hl);
            return (
              <g key={i} opacity={dim}>
                <rect x={cx - bw / 2} y={y(v)} width={bw} height={base - y(v)} rx={2} fill={on ? `rgb(${mix(79, 47, hl)} ${mix(111, 91, hl)} ${mix(208, 234, hl)})` : "#4f6fd0"} />
                <text x={cx} y={y(v) - 5} fontSize="9.5" fontWeight={on ? 800 : 700} textAnchor="middle" fill="#14161b">{v}</text>
                <text x={cx} y={base + 11} fontSize="8.5" fontWeight={on ? 700 : 500} textAnchor="middle" fill="#4b5563">Week {i + 1}</text>
              </g>
            );
          })}
        </svg>
        <p className="c3-slide-no">3</p>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- the sheet
/** world/facts.yaml "stock-plan", sheet Stock (simple names: Raptor X7 → Old model; Raptor X5 → Compact model). */
export const SHEET_ROWS: (string | number)[][] = [
  ["Model", "In stock", "Sold per week", "Weeks left"],
  ["Old model", 640, 107, 6],
  ["Compact model", 1210, 95, 13],
];
const COLS = [20, 90, 52, 78, 60];   // row numbers, A..D (sum = PEEK.w)
const HEAD_H = 22, ROW_H = 26, ROWS = 5;

export function StockSheet({ hl = 0 }: { hl?: number }) {
  const xs = COLS.reduce<number[]>((a, w, i) => [...a, i === 0 ? 0 : a[i - 1] + COLS[i - 1]], []);
  const cells: ReactNode[] = [];
  ["", "A", "B", "C", "D"].forEach((h, c) => cells.push(
    <span key={`h${c}`} className="c3-cell is-colhead" style={{ left: xs[c], top: 0, width: COLS[c], height: HEAD_H }}>{h}</span>));
  for (let r = 0; r < ROWS; r++) {
    const top = HEAD_H + r * ROW_H;
    cells.push(<span key={`r${r}`} className="c3-cell is-rowhead" style={{ left: 0, top, width: COLS[0], height: ROW_H }}>{r + 1}</span>);
    for (let c = 0; c < 4; c++) {
      const v = SHEET_ROWS[r]?.[c];
      const num = typeof v === "number";
      const hot = r === 1 && c === 2;   // C2: 107 sold per week
      cells.push(
        <span key={`c${r}-${c}`} className={`c3-cell${num ? " is-num" : ""}${r === 0 ? " is-head" : ""}`}
          style={{ left: xs[c + 1], top, width: COLS[c + 1], height: ROW_H,
            ...(hot ? { fontWeight: 700, color: `rgb(${mix(20, 31, hl)} ${mix(22, 67, hl)} ${mix(27, 196, hl)})` } : null) }}>
          {v ?? ""}
        </span>);
    }
  }
  return (
    <div className="c3-sheet">
      {/* the highlight: row 2 (the old model), swept in from the left, behind the cells; C2 (107) turns blue with it */}
      <Band hl={hl} style={{ left: COLS[0] + 2, top: HEAD_H + ROW_H + 2, width: PEEK.w - COLS[0] - 5, height: ROW_H - 4 }} />
      {cells}
      <div className="c3-tabs"><span className="c3-tab">Stock</span></div>
    </div>
  );
}
