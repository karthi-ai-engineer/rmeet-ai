// C12 parts ("Catch me up"). Imported directly by path (not listed in ui/index.ts). Prefix: c12-.
//  - C12Shell / C12Screen: look D's app window (copied from window.tsx's AppWindow) split in two layers, so a screen
//    change (channel → 1:1 chat) can fade through while the window, its rail and its bar backgrounds stay put.
//  - Post: a channel post by anyone in the team (look D's message row, with its own avatar colour).
//  - CatchUpAnswer: Max's summary answer, one bullet per point, Teams' "AI generated" line.
//  - CatchUpPopover: popover.tsx's citation popover, with a title that can hold a marker.
import type { CSSProperties, ReactNode, Ref } from "react";
import type { WIN } from "./window";
import { defocus } from "./window";
import { AiLine } from "./answer";
import { Btn } from "./card";
import "./c12-catchup.css";

type Win = typeof WIN;

/** The window's frame: shadow, rail (4 icons; `railOn` = how lit each one is, 0..1), the top bar's and the feed's
 *  backgrounds and the composer's box. Screens (C12Screen) are drawn on top as children. */
export function C12Shell({ win, railOn, chrome = 0, z = 1, children }: {
  win: Win; railOn: number[]; chrome?: number; z?: number; children: ReactNode;
}) {
  const soft = defocus(chrome, z);
  return (
    <div className="st-abs" style={{ left: win.x, top: win.y, width: win.w, height: win.h }}>
      <div className="st-win-shadow" style={{ left: 0, top: 0, width: win.w, height: win.h }} />
      <div className="cb-win" style={{ left: 0, top: 0, width: win.w, height: win.h }}>
        <aside className="cb-rail" aria-hidden="true" style={{ width: win.rail, ...soft }}>
          {railOn.map((on, i) => (
            <span key={i} className="cb-rail-i c12-rail-i">
              <i style={{ opacity: on }} />
            </span>
          ))}
        </aside>
        <div className="cb-main">
          <div className="c12-feed-bg" style={{ top: win.top, bottom: 0 }} />
          <div className="c12-top-bg" style={{ height: win.top, ...soft }} />
          <div className="c12-compose-box" style={{ left: 22, right: 22, bottom: 12, height: 36, ...soft }} />
          {children}
        </div>
      </div>
    </div>
  );
}

/** One screen inside the shell: the top bar's words, the feed (clipped) and the composer's placeholder.
 *  `style` fades the whole screen; `feedStyle` moves or scales only the feed's content. */
export function C12Screen({ win, team, title, tabs, on = 0, placeholder, chrome = 0, z = 1, style, feedStyle, children }: {
  win: Win; team?: string; title: string; tabs: string[]; on?: number; placeholder: string; chrome?: number; z?: number;
  style?: CSSProperties; feedStyle?: CSSProperties; children: ReactNode;
}) {
  const soft = defocus(chrome, z);
  return (
    <div className="c12-screen" style={style}>
      <div className="st-feed c12-feed" style={{ top: win.top, bottom: win.composer }}>
        <div className="st-abs" style={{ width: "100%", height: "100%", ...feedStyle }}>{children}</div>
      </div>
      <div className="c12-top" style={{ height: win.top, ...soft }}>
        <b>{team && <small>{team} ›</small>}{title}</b>
        <nav>{tabs.map((x, i) => <span key={x} className={i === on ? "on" : undefined}>{x}</span>)}</nav>
      </div>
      <p className="c12-ph" style={{ left: 36, bottom: 12, height: 36, ...soft }}>{placeholder}</p>
    </div>
  );
}

/** A channel post: avatar (letter + colour), "Name · time", the text in a bubble. */
export function Post({ letter, color, name, children, style }: {
  letter: string; color: string; name: string; children: ReactNode; style?: CSSProperties;
}) {
  return (
    <div className="cb-msg" style={style}>
      <span className="cb-av" style={{ background: color }}>{letter}</span>
      <div className="st-msg-body"><p className="cb-who">{name}</p><p className="cb-bubble">{children}</p></div>
    </div>
  );
}

/** Max's catch-up answer (AI words): one bullet per point; each bullet's style (its entrance) can be set from t. */
export function CatchUpAnswer({ points, pointStyle, aiStyle, innerRef }: {
  points: ReactNode[]; pointStyle?: (i: number) => CSSProperties | undefined; aiStyle?: CSSProperties; innerRef?: Ref<HTMLDivElement>;
}) {
  return (
    <div ref={innerRef} className="st-answer c12-ans">
      <ul>{points.map((p, i) => <li key={i} style={pointStyle?.(i)}>{p}</li>)}</ul>
      <AiLine style={aiStyle} />
    </div>
  );
}

export interface CatchUpSource { n: number; icon: string; title: ReactNode; quote: string; chips: string[]; open: boolean }

/** The citation popover (truth sheet 1.1: number · icon · title · "quote" · chips ≤ 28 · Open), as popover.tsx draws it,
 *  with a title node (so part of it can carry a marker). */
export function CatchUpPopover({ t, src, pressOpen, style, quoteStyle }: {
  t: number; src: CatchUpSource; pressOpen?: number; style?: CSSProperties;
  /** e.g. a soft focus on the quote (C12: the window's first message, not the point [1] was opened from) */
  quoteStyle?: CSSProperties;
}) {
  return (
    <div className="st-pop" role="dialog" aria-label={`Source ${src.n}`} style={style}>
      <div className="st-pop-head">
        <span className="st-cite st-cite-big">{src.n}</span>
        <span className="st-pop-ico st-emoji" aria-hidden="true">{src.icon}</span>
        <b>{src.title}</b>
      </div>
      <blockquote style={quoteStyle}>“{src.quote}”</blockquote>
      <div className="st-pop-foot">
        {src.chips.slice(0, 3).map((c) => <span key={c} className="st-chip">{c.length > 28 ? `${c.slice(0, 27)}…` : c}</span>)}
        {src.open && <span className="st-open"><Btn t={t} at={pressOpen} primary>Open</Btn></span>}
      </div>
    </div>
  );
}
