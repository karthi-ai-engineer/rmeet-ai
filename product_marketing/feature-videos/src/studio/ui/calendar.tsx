// Teams Calendar, work week (look D), and the peek card an event opens. Geometry is fixed (no measuring), so a clip
// can frame an event exactly: `calGeo(w, h)` gives the grid, `evBox()` an event's box, in the main area's units.
// The invite text in the peek is the real one (max/meetings/booking.py invite_html): "Agenda", the numbered agenda,
// then "Set up with Max for {asker}." Outlook adds the Teams join block (drawn here as Teams' own Join button).
import type { CSSProperties, ReactNode, Ref } from "react";
import { Btn } from "./card";
import { PEOPLE } from "./message";
import "./calendar.css";

export interface CalEvent { id: string; title: string; day: number; start: number; end: number; solo?: boolean }

/** Layout of the work week inside the main area (w × h units): top bar, day row, hour rows from `fromH` to `toH`. */
export function calGeo(w: number, h: number, fromH = 9, toH = 17) {
  const top = 48, dayRow = 40, gutter = 46, right = 12;
  const gridY = top + dayRow;
  const hour = Math.floor((h - gridY - 10) / (toH - fromH));
  const col = (w - gutter - right) / 5;
  return { w, h, top, dayRow, gutter, right, gridY, hour, col, fromH, toH };
}
export type CalGeo = ReturnType<typeof calGeo>;

/** An event's box in the main area (units). */
export function evBox(g: CalGeo, e: { day: number; start: number; end: number }) {
  return {
    x: g.gutter + e.day * g.col + 4, y: g.gridY + (e.start - g.fromH) * g.hour + 1,
    w: g.col - 9, h: (e.end - e.start) * g.hour - 3,
  };
}

const hhmm = (h: number) => `${String(Math.floor(h)).padStart(2, "0")}:${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;

/** The calendar's main area (no rail: the clip keeps its window's rail). `days` = [["14", "Monday"], …]. */
export function CalendarMain({ g, month, days, events, active, activeP = 1, style }: {
  g: CalGeo; month: string; days: [string, string][]; events: CalEvent[]; active?: string; activeP?: number; style?: CSSProperties;
}) {
  const hours = Array.from({ length: g.toH - g.fromH + 1 }, (_, i) => g.fromH + i);
  return (
    <div className="cal-main" style={{ width: g.w, height: g.h, ...style }}>
      <div className="cal-top" style={{ height: g.top }}>
        <b>Calendar</b>
        <span className="cal-today">Today</span>
        <span className="cal-arrows" aria-hidden="true">‹›</span>
        <span className="cal-month">{month}</span>
        <span className="cal-view">Work week</span>
      </div>
      <div className="cal-days" style={{ top: g.top, height: g.dayRow, paddingLeft: g.gutter }}>
        {days.map(([n, name]) => <p key={n} className="cal-day" style={{ width: g.col, margin: 0 }}><b>{n}</b><span>{name}</span></p>)}
      </div>
      {hours.map((h) => (
        <div key={h}>
          <span className="cal-line" style={{ left: g.gutter, width: g.w - g.gutter - g.right, top: g.gridY + (h - g.fromH) * g.hour }} />
          {h < g.toH && <span className="cal-hour" style={{ width: g.gutter - 8, top: g.gridY + (h - g.fromH) * g.hour + 3 }}>{hhmm(h)}</span>}
        </div>
      ))}
      {days.map((_, i) => (
        <span key={i} className="cal-vline" style={{ left: g.gutter + i * g.col, top: g.gridY, height: g.h - g.gridY }} />
      ))}
      {events.map((e) => {
        const b = evBox(g, e);
        const on = e.id === active ? activeP : 0;
        return (
          <div key={e.id} className={`cal-ev${e.solo ? " solo" : ""}${e.end - e.start < 0.75 ? " short" : ""}`} style={{
            left: b.x, top: b.y, width: b.w, height: b.h,
            ...(on > 0 ? {
              background: `color-mix(in srgb, var(--t-answers) ${Math.round(100 * on)}%, #e8edfd)`,
              color: `color-mix(in srgb, #fff ${Math.round(100 * on)}%, var(--ink))`,
            } : null),
          }}>
            <b>{e.title}</b>
            {e.end - e.start >= 0.99 && <span style={on > 0 ? { color: "inherit", opacity: 0.85 } : undefined}>{hhmm(e.start)}–{hhmm(e.end)}</span>}
          </div>
        );
      })}
    </div>
  );
}

/** The peek card of an event: title, when, Join, who, then the invite text (agenda + Max's line). `hl` = the
 *  highlight over the last line (a node the clip draws, e.g. AcHl). */
export function EventPeek({ title, when, people, agenda, note, style, innerRef, noteRef }: {
  title: string; when: string; people: (keyof typeof PEOPLE)[]; agenda: string[]; note: ReactNode;
  style?: CSSProperties; innerRef?: Ref<HTMLDivElement>; noteRef?: Ref<HTMLParagraphElement>;
}) {
  return (
    <div ref={innerRef} className="cal-peek" role="dialog" aria-label={title} style={style}>
      <p className="cal-peek-t">{title}</p>
      <p className="cal-peek-w">{when}</p>
      <div className="cal-peek-row"><Btn t={0} primary>Join</Btn></div>
      <div className="cal-ppl">
        <i>{people.map((p) => <span key={p} style={{ background: PEOPLE[p].color }}>{p === "G" ? "P" : p}</span>)}</i>
        {people.map((p) => PEOPLE[p].name).join(", ")}
      </div>
      <div className="cal-body">
        <p>Agenda</p>
        {agenda.map((a, i) => <p key={a}>{i + 1}. {a}</p>)}
        <p ref={noteRef} className="cal-gap">{note}</p>
      </div>
    </div>
  );
}
