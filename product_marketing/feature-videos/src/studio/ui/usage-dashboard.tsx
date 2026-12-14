// Max's usage page "AI usage" (ai_usage/dashboard.html), redrawn in look D: a web page in the browser, outside
// Teams. Same layout, labels and wording as the real page: header (title, live dot, Pause AI calls), the five cards,
// "Daily budget" (two bars, the two limit boxes, Save limits, the note), "Requests per minute (last hour)".
// The page is laid out at the real desktop width (five cards in one row). Every number is a sample day passed in by
// the clip (limits and prices are settings). Model names and "Latest calls" are never drawn.
// Built for L2; pure in its props (the clip computes everything from t). Imported directly by path.
import type { CSSProperties, ReactNode } from "react";
import { seeded } from "../kit";
import "./usage-dashboard.css";

type Mark = (k: string) => (el: HTMLElement | null) => void;
type Soft = (k: string) => CSSProperties | undefined;

/** The real page's money format (dashboard.html `usd`): under $1 → 4 decimals, else 2. (The page shows 5 decimals
 *  for amounts under one cent; a count-up passes through those, so `plain` keeps 4 there.) */
export function usd(v: number, plain = false): string {
  if (!plain && v < 0.01 && v > 0) return "$" + v.toFixed(5);
  return "$" + v.toFixed(v < 1 ? 4 : 2);
}

export interface UsageDay {
  cost: number;              // Cost today (may count up)
  costSub: string;           // "{in} tokens in · {out} out"
  requests: string; requestsSub: string;
  hour: string; hourSub: string;
  todayEnd: string;
  month: string; monthSub: string;
  budgetUsd: number;         // the daily budget setting (shown as the real page does: "$1")
  reqUsed: number; reqLimit: number;
  live: string;              // "live · 14:30:12"
}

const num = (v: number) => v.toLocaleString("en-US");

/** The 60 bars of "Requests per minute (last hour)": a quiet afternoon (seeded, the same every render). */
const BARS = (() => {
  const r = seeded(11);
  return Array.from({ length: 60 }, (_, i) => {
    const wave = 0.35 + 0.25 * Math.sin(i / 6.5) + 0.15 * Math.sin(i / 2.1 + 1);
    return Math.max(0, Math.round((wave + r() * 0.45) * 3 - 0.6));
  });
})();

export function UsageBrowser({ day, soft = () => undefined, mk, costHl = 0, style, inner }: {
  day: UsageDay; soft?: Soft; mk?: Mark; costHl?: number; style?: CSSProperties;
  /** style for the page body (the clip's fade-through scale) */
  inner?: CSSProperties;
}) {
  const pct = (used: number, lim: number) => (lim ? Math.min(100, (used / lim) * 100) : 0);
  const costPct = pct(day.cost, day.budgetUsd), reqPct = pct(day.reqUsed, day.reqLimit);
  const tone = (p: number) => (p >= 100 ? " bad" : p >= 75 ? " warn" : "");
  const max = Math.max(1, ...BARS);
  const card = (key: string, label: string, value: ReactNode, sub: ReactNode) => (
    <div className="ud-card" ref={mk?.(key)} style={soft(key)}>
      <div className="ud-label">{label}</div>
      <div className="ud-value">{value}</div>
      <div className="ud-sub">{sub}</div>
    </div>
  );
  const hl = `rgb(106 79 224 / ${0.2 * costHl})`;
  return (
    <div className="ud" style={style}>
      <div className="ud-chrome">
        <span className="ud-dots"><i /><i /><i /></span>
        <span className="ud-tab">AI usage</span>
      </div>
      <div className="ud-page">
        <header className="ud-head">
          <h1 ref={mk?.("h1")} style={soft("head")}>AI usage</h1>
          <span className="ud-live" style={soft("head")}><span className="ud-dot" />{day.live}</span>
          <span className="ud-spacer" />
          <span className="ud-btn ud-danger" ref={mk?.("pause")} style={soft("pause")}>Pause AI calls</span>
        </header>
        <main className="ud-main" style={inner}>
          <div className="ud-cards">
            {card("cost", "Cost today", usd(day.cost, true), day.costSub)}
            {card("c2", "Requests today", day.requests, day.requestsSub)}
            {card("c3", "Last 60 minutes", day.hour, day.hourSub)}
            {card("c4", "Forecast end of today", day.todayEnd, "today so far + current pace")}
            {card("c5", "Forecast this month", day.month, day.monthSub)}
          </div>

          <h2 style={soft("budget")}>Daily budget</h2>
          <div className="ud-card ud-bcard" ref={mk?.("budget")} style={soft("budget")}>
            <div className="ud-budget">
              <div ref={mk?.("bcost")}>
                <div className="ud-row"><span>Cost</span>
                  <span className="ud-row-v" style={{ background: hl }}>{usd(day.cost, true)} of ${day.budgetUsd}</span></div>
                <div className={`ud-bar${tone(costPct)}`}><div style={{ width: `${costPct}%` }} /></div>
              </div>
              <div style={soft("breq")}>
                <div className="ud-row"><span>Requests</span><span>{num(day.reqUsed)} of {num(day.reqLimit)}</span></div>
                <div className={`ud-bar${tone(reqPct)}`}><div style={{ width: `${reqPct}%` }} /></div>
              </div>
            </div>
            <div className="ud-limits" style={soft("blim")}>
              <label>Daily budget (USD)<span className="ud-input">{day.budgetUsd}</span></label>
              <label>Daily requests<span className="ud-input">{day.reqLimit}</span></label>
              <span className="ud-btn ud-primary">Save limits</span>
            </div>
            <div className="ud-note" style={soft("blim")}>
              When a limit is reached, new AI calls are refused (Max says so). 0 = no limit. Saved in data/limits.toml.
            </div>
          </div>

          <h2 style={soft("chart")}>Requests per minute (last hour)</h2>
          <div className="ud-card ud-chart" style={soft("chart")}>
            <svg viewBox="0 0 600 120" preserveAspectRatio="none" aria-hidden="true">
              {BARS.map((b, i) => {
                const h = (b / max) * 104;
                return <rect key={i} x={i * 10 + 1} y={116 - h} width={8} height={h} rx={2} fill="var(--ud-accent)" />;
              })}
              <line x1="0" y1="116.5" x2="600" y2="116.5" stroke="var(--line)" />
            </svg>
          </div>
        </main>
      </div>
    </div>
  );
}
