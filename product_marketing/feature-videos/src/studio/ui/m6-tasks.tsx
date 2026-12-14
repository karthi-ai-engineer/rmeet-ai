// M6: an owner's private task card in their 1:1 chat with Max, for tasks from a call summary (truth sheet 1.7 owner's
// card + 3.14; max/teams/plan_cards.py my_tasks): "📋 Your tasks in "{Pricing weekly · 2026-12-09}"" · "{Prince}'s plan
// in {Pricing weekly}." · the task line "• **{title}** · {owner} · due {Fri 11 Dec} · not confirmed yet" · Change date /
// Not mine · "Please confirm or change the date." (call tasks are never OK'd by silence) · OK, they're mine. After OK
// the card redraws (agent/plan_cards.py): the line loses "not confirmed yet", the buttons and the ask go, and the note
// "Thanks, confirmed." comes in. Drawn with the plan-card kit (plan-parts.css); every part is placed by translateY from
// heights measured once, so the card shrinks without a re-layout. The clip passes every progress value from t.
import type { CSSProperties } from "react";
import { EASE, at, clamp } from "../kit";
import { useMeasure } from "../measure";
import type { Box } from "../camera";
import { Btn } from "./card";
import { CardBox, Emoji } from "./plan-parts";
import { Swap } from "./status";
import "./m6-summary.css";

export interface OwnerTasksData { title: string; place: string; task: string; owner: string; due: string; ok: string; note: string }

type Key = "title" | "sub" | "task" | "btns" | "ask" | "acts" | "note";
const ORDER: Key[] = ["title", "sub", "task", "btns", "ask", "acts", "note"];
const PAD_TOP = 12, PAD_BOTTOM = 14;

/** The card's state: `okAt` presses OK, they're mine; `done` 0..1 = the redraw (buttons and ask leave, note comes in);
 *  `taskHl` 0..1 sweeps the highlight over her task line. */
export interface OwnerState { okAt?: number; done: number; swapAt?: number; noteHl?: number; taskHl?: number; hlColor?: string }

function part(k: Key, d: OwnerTasksData, t: number, s: OwnerState, mk?: (k: string) => (el: HTMLElement | null) => void) {
  const line = (confirmed: boolean) => <>• <b>{d.task}</b> · {d.owner} · due {d.due}{confirmed ? "" : " · not confirmed yet"}</>;
  switch (k) {
    case "title": return <p className="pp-title"><Emoji>📋</Emoji> Your tasks in "{d.title}"</p>;
    case "sub": return <p className="pp-sub">{d.place}</p>;
    case "task": {
      const c = s.hlColor ?? "rgb(247 99 12 / 0.2)";
      const p = s.taskHl ?? 0;
      return (
        <p className="pp-line">
          <span className="m6s-hl" style={p ? { backgroundImage: `linear-gradient(${c}, ${c})`, backgroundSize: `${100 * p}% 100%` } : undefined}>
            {s.swapAt === undefined ? line(s.done >= 1) : <Swap t={t} items={[{ at: -1, node: line(false) }, { at: s.swapAt, node: line(true) }]} />}
          </span>
        </p>
      );
    }
    case "btns": return <div className="pp-btns"><Btn t={t}>Change date</Btn><Btn t={t}>Not mine</Btn></div>;
    case "ask": return <p className="pp-small">{d.ok}</p>;
    case "acts": return <div className="pp-act"><Btn t={t} at={s.okAt} primary innerRef={mk?.("ok")}>OK, they're mine</Btn></div>;
    case "note": {
      const c = s.hlColor ?? "rgb(247 99 12 / 0.2)";
      const p = s.noteHl ?? 0;
      return (
        <p className="pp-small">
          <span className="m6s-hl" style={p ? { backgroundImage: `linear-gradient(${c}, ${c})`, backgroundSize: `${100 * p}% 100%` } : undefined}>{d.note}</span>
        </p>
      );
    }
  }
}

/** Room factor of a part for a redraw progress `done` (0 = waiting for OK, 1 = confirmed). */
const factor = (k: Key, done: number) => (k === "btns" || k === "ask" || k === "acts" ? 1 - done : k === "note" ? done : 1);

/** Measure the card once; `geo(done)` gives its height, each part's top and the OK button (card-local). */
export function useOwnerTasksLayout(d: OwnerTasksData, width: number) {
  const m = useMeasure();
  const probe = (
    <div ref={m.root} className="st-probe" aria-hidden="true">
      <div className="pp-card" style={{ width }}>
        <div className="pp-in" style={{ padding: `${PAD_TOP}px 16px ${PAD_BOTTOM}px` }}>
          {ORDER.map((k) => <div key={k} ref={m.mark(k)}>{part(k, d, 0, { done: 0 }, m.mark)}</div>)}
        </div>
      </div>
    </div>
  );
  const full = Object.fromEntries(ORDER.map((k) => [k, m.get(k, { x: 0, y: 0, w: width, h: 22 }).h])) as Record<Key, number>;
  const okIn = (() => {
    const b = m.get("ok"), a = m.get("acts");
    return b.w ? { x: b.x - a.x, y: b.y - a.y, w: b.w, h: b.h } : { x: 16, y: 12, w: 120, h: 28 };
  })();
  const geo = (done: number) => {
    const y = {} as Record<Key, number>;
    let cur = PAD_TOP;
    for (const k of ORDER) { y[k] = cur; cur += full[k] * factor(k, done); }
    const ok: Box = { x: okIn.x, y: y.acts + okIn.y, w: okIn.w, h: okIn.h };
    return { h: cur + PAD_BOTTOM, y, full, ok };
  };
  return { probe, ready: m.ready, geo };
}

/** The card at t. `g` = geo(s.done). `partStyle(k)`: extra style per part (the clip's soft focus on the heading). */
export function OwnerTasksCard({ t, d, width, g, s, style, partStyle }: {
  t: number; d: OwnerTasksData; width: number; g: ReturnType<ReturnType<typeof useOwnerTasksLayout>["geo"]>; s: OwnerState; style?: CSSProperties;
  partStyle?: (k: Key) => CSSProperties | undefined;
}) {
  return (
    <div className="pp-card" style={{ width, height: g.h, ...style }}>
      <CardBox h={g.h} />
      {ORDER.map((k) => {
        const f = factor(k, s.done);
        if (f <= 0.01) return null;
        const full = g.full[k];
        const leaving = k === "btns" || k === "ask" || k === "acts";
        // leaving parts fade first, then give their room; the note takes its room, then comes in
        const op = leaving ? clamp(0, 1, f * 2 - 1) : k === "note" ? at(f, 0.45, 0.55, EASE.out) : 1;
        return (
          <div key={k} className="pp-in" style={{
            position: "absolute", left: 0, right: 0, top: 0, padding: "0 16px",
            transform: `translateY(${g.y[k] + (k === "note" ? 4 * (1 - f) : 0)}px)`,
            ...partStyle?.(k),
            opacity: op < 1 ? op : partStyle?.(k)?.opacity,
            clipPath: f < 0.999 ? `inset(0 0 ${(full * (1 - f)).toFixed(2)}px 0)` : undefined,
          }}>
            {part(k, d, t, s)}
          </div>
        );
      })}
    </div>
  );
}
