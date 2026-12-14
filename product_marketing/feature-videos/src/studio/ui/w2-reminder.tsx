// W2 only: Max's reminder card (truth sheet 1.11; max/agent/reminder_cards.py + jobs.reminder_text), look D.
// Code-template text, no AI label: a bold first line "⏰ Reminder: {text}", small lines under it ("Repeats every Mon at
// 09:00."), and ONE action, "Later", an Action.ShowCard: pressed, it opens inline below the actions (Teams: actionMode
// inline, top margin 12) with "In 1 hour" and "Tomorrow 09:00". After a choice the same card is redrawn without actions,
// plus the small line "⏰ Moved to {Today 10:00} by {Rachitaa}." (city left out: scripts v4, "never on screen").
// Everything below the head is placed by the clip from measured heights (transform and opacity only), so the card can
// open and close without a re-layout. Pure in t.
import type { CSSProperties, ReactNode, Ref } from "react";
import { EASE, KIT, at, buttonPress, mix, sp } from "../kit";
import { Btn } from "./card";
import { CardBox } from "./plan-parts";
import "./plan-parts.css";
import "./w2-reminder.css";

/** Measured heights (units) of the card's parts: the head (bold line + small lines), the actions row ("Later"),
 *  the inline sub-card (its two buttons) and the "Moved to …" line. */
export interface RemGeo { head: number; act: number; sub: number; moved: number }
/** When things happen (clip ms). Leave out what never happens. */
export interface RemTimes { later?: number; open?: number; hour?: number; moved?: number }

const PAD_T = 12, PAD_B = 14;

/** The card's height at t. */
export function remHeight(t: number, g: RemGeo, s: RemTimes = {}): number {
  const open = s.open !== undefined ? sp(t, s.open, { vd: 0.3, bounce: 0 }) : 0;
  let extra = g.act + g.sub * open;
  if (s.moved !== undefined) extra = mix(extra, g.moved, at(t, s.moved + 100, 250, EASE.std));
  return PAD_T + g.head + extra + PAD_B;
}

export function W2Head({ title, small }: { title: ReactNode; small?: ReactNode[] }) {
  return (
    <>
      <p className="w2r-title">{title}</p>
      {small?.map((x, i) => <p key={i} className="w2r-small">{x}</p>)}
    </>
  );
}

/** The live card. `hourLabel` / `tomorrowLabel` are the sub-card's two buttons (code: "In 1 hour", the next work
 *  day's start as "Tomorrow 09:00"). */
export function ReminderCard({ t, width, title, small, moved, g, s = {}, hourLabel = "In 1 hour", tomorrowLabel = "Tomorrow 09:00", style }: {
  t: number; width: number; title: ReactNode; small?: ReactNode[]; moved?: ReactNode; g: RemGeo; s?: RemTimes;
  hourLabel?: string; tomorrowLabel?: string; style?: CSSProperties;
}) {
  const h = remHeight(t, g, s);
  const gone = s.moved !== undefined ? at(t, s.moved, 150, EASE.std) : 0;         // card.buttons.collapse: fade first
  const openA = s.open !== undefined ? at(t, s.open, KIT.menu.openMs, EASE.out) : 0;  // menu.open
  const movedA = s.moved !== undefined ? at(t, s.moved + 100, 240, EASE.out) : 0;
  // "Later" stays lit while its sub-card is open (Teams marks the expanded ShowCard action)
  const press = s.later !== undefined ? buttonPress(t, s.later) : { scale: 1, dark: 0 };
  const sel = s.later !== undefined ? at(t, s.later + 60, 160, EASE.out) : 0;
  return (
    <div className="pp-card" style={{ width, ...style }}>
      <CardBox h={h} />
      {/* the content is clipped to the box, so the opening sub-card never shows below it while the box grows */}
      <div style={{ position: "relative", height: h, overflow: "hidden" }}>
      <div className="pp-in w2r-in">
        <W2Head title={title} small={small} />
        <div className="w2r-slot">
          {gone < 1 && (
            <div className="w2r-abs" style={{ opacity: 1 - gone }}>
              <div className="w2r-act">
                <Btn t={t} style={{ transform: press.scale !== 1 ? `scale(${press.scale})` : undefined,
                  background: `rgb(20 22 27 / ${0.08 * press.dark + 0.09 * sel})` }}>Later</Btn>
              </div>
            </div>
          )}
          {openA > 0 && gone < 1 && (
            <div className="w2r-abs" style={{ top: g.act, opacity: openA * (1 - gone),
              transform: `translateY(${-4 * (1 - openA)}px) scale(${mix(KIT.menu.scaleFrom, 1, openA)})`, transformOrigin: "0 0" }}>
              <div className="w2r-sub">
                <Btn t={t} at={s.hour}>{hourLabel}</Btn>
                <Btn t={t}>{tomorrowLabel}</Btn>
              </div>
            </div>
          )}
          {movedA > 0 && moved && (
            <div className="w2r-abs" style={{ opacity: movedA, transform: `translateY(${4 * (1 - movedA)}px)`,
              filter: movedA < 0.99 ? `blur(${2 * (1 - movedA)}px)` : undefined }}>
              <p className="w2r-moved">{moved}</p>
            </div>
          )}
        </div>
      </div>
      </div>
    </div>
  );
}

/** The same card with every part in flow, for measuring once (refs: head, act, later, sub, hour, moved). */
export function ReminderProbe({ width, title, small, moved, mk, hourLabel = "In 1 hour", tomorrowLabel = "Tomorrow 09:00", cardRef }: {
  width: number; title: ReactNode; small?: ReactNode[]; moved?: ReactNode; mk: (k: string) => (el: HTMLElement | null) => void;
  hourLabel?: string; tomorrowLabel?: string; cardRef?: Ref<HTMLDivElement>;
}) {
  return (
    <div ref={cardRef} className="pp-card" style={{ width }}>
      <CardBox />
      <div className="pp-in w2r-in">
        <div ref={mk("head")}><W2Head title={title} small={small} /></div>
        <div ref={mk("act")} className="w2r-act"><Btn t={0} innerRef={mk("later")}>Later</Btn></div>
        <div ref={mk("sub")} className="w2r-sub"><Btn t={0} innerRef={mk("hour")}>{hourLabel}</Btn><Btn t={0}>{tomorrowLabel}</Btn></div>
        {moved && <div ref={mk("moved")}><p className="w2r-moved">{moved}</p></div>}
      </div>
    </div>
  );
}
