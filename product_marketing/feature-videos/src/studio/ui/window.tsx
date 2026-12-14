// The app window of look "D · Combined": a Teams layout (dark rail, top bar with tabs, feed, composer)
// drawn in the website's fonts and colours. The feed is a clipped box; clips place messages in it themselves
// (absolute positions computed from t), so nothing reflows while a frame is drawn.
import type { CSSProperties, ReactNode } from "react";
import type { Box } from "../camera";
import { KIT, mix } from "../kit";

/** Window geometry in units (16:9 stage): left/top/size from the approved look, fixed bar heights.
 *  `rail: 0` = a window without the app rail (e.g. two small windows side by side). */
export const WIN = { x: 86, y: 27, w: 788, h: 421, rail: 58, top: 48, composer: 56, pad: 22 };

/** The feed's box in world units, and the content column inside it. */
export function feedBox(win = WIN): Box {
  return { x: win.x + win.rail, y: win.y + win.top, w: win.w - win.rail, h: win.h - win.top - win.composer };
}

/** Soft focus for everything that is not the point of the shot (phone-first rule: "the rest softly blurred").
 *  `f` 0 = sharp, 1 = fully soft; `z` = camera zoom, so the blur stays the same size on screen. */
export function defocus(f: number, z = 1): CSSProperties | undefined {
  if (f <= 0.001) return undefined;
  return { filter: `blur(${(KIT.focus.blurPx * f) / z}px)`, opacity: mix(1, 1 - KIT.focus.dim, f) };
}

export function AppWindow({ team, title, tabs = ["Posts", "Files"], on = 0, children, composer, chrome = 0, z = 1, win = WIN, style }: {
  team?: string; title: string; tabs?: string[]; on?: number; children: ReactNode; composer?: ReactNode;
  /** soft-focus amount for the rail, top bar and composer */
  chrome?: number; z?: number; win?: typeof WIN; style?: CSSProperties;
}) {
  const soft = defocus(chrome, z);
  return (
    <div className="st-abs" style={{ left: win.x, top: win.y, width: win.w, height: win.h, ...style }}>
      <div className="st-win-shadow" style={{ left: 0, top: 0, width: win.w, height: win.h }} />
      <div className="cb-win" style={{ left: 0, top: 0, width: win.w, height: win.h }}>
        {win.rail > 0 && (
          <aside className="cb-rail" aria-hidden="true" style={{ width: win.rail, ...soft }}>
            <span className="cb-rail-i" /><span className="cb-rail-i on" /><span className="cb-rail-i" /><span className="cb-rail-i" />
          </aside>
        )}
        <div className="cb-main">
          <div className="st-feed" style={{ top: win.top, bottom: win.composer }}>{children}</div>
          <div className="cb-top" style={{ height: win.top, ...soft }}>
            <b>{team && <small>{team} ›</small>}{title}</b>
            <nav>{tabs.map((x, i) => <span key={x} className={i === on ? "on" : undefined}>{x}</span>)}</nav>
          </div>
          <div className="st-compose" style={{ height: win.composer, ...soft }}>
            {composer ?? <div className="st-compose-box"><span className="st-ph">Start a post</span></div>}
          </div>
        </div>
      </div>
    </div>
  );
}
