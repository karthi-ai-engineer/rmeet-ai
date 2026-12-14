// C7 parts (look D): the answer's "AI generated 👍 👎" line with a pressable, selectable 👎; Max's feedback dialog
// (Teams' custom feedback loop, max/app.py on_feedback_form + max/teams/cards.py feedback_form); the "New lesson for
// Max" card and the card it turns into (cards.py new_lesson / lesson_decided).
// Words come from the clip (real code texts); every moving value comes from t. Nothing here animates on its own.
// Imported directly by path (not listed in ui/index.ts).
import type { CSSProperties, ReactNode, Ref } from "react";
import { EASE, at, buttonPress, mix, sp } from "../kit";
import { AcActions, AcFoot, AcHead, AcWhy } from "./approval-card";
import { Btn } from "./card";
import { Caret } from "./typing";
import "./c7-feedback.css";

type Mark = (k: string) => (el: HTMLElement | null) => void;

/** A marker sweep from the left (highlight.sweep), as a background on an inline span. */
const sweep = (p: number, color: string): CSSProperties | undefined => (p > 0 ? {
  backgroundImage: `linear-gradient(${color}, ${color})`, backgroundSize: `${100 * p}% 100%`,
} : undefined);

/** "AI generated 👍 👎" under an answer (truth 1.1), the 👎 hoverable, pressable (at `press`) and, after the form is
 *  sent, shown as chosen (`on` 0..1: Teams marks the thumb you gave). */
export function C7AiLine({ t, hover = 0, press, on = 0, downRef, style }: {
  t: number; hover?: number; press?: number; on?: number; downRef?: Ref<HTMLSpanElement>; style?: CSSProperties;
}) {
  const b = press !== undefined ? buttonPress(t, press) : { scale: 1, dark: 0 };
  const bg = on > 0
    ? `rgb(47 91 234 / ${mix(0.08 * hover + 0.1 * b.dark, 0.16, on)})`
    : `rgb(20 22 27 / ${0.08 * hover + 0.1 * b.dark})`;
  return (
    <p className="st-ai c7-ai" style={style}>
      <span>AI generated</span>
      <span className="c7-th"><span className="st-emoji">👍</span></span>
      <span ref={downRef} className="c7-th" style={{ background: bg, boxShadow: on > 0 ? `inset 0 0 0 1px rgb(47 91 234 / ${0.35 * on})` : undefined,
        transform: b.scale !== 1 ? `scale(${b.scale})` : undefined }}><span className="st-emoji">👎</span></span>
    </p>
  );
}

/** A ✓ in a box that ticks: the box fills (180 ms), then the check draws (220 ms). No bounce. */
function CheckBox({ t, at: atMs }: { t: number; at?: number }) {
  const fill = atMs === undefined ? 0 : at(t, atMs, 180, EASE.out);
  const draw = atMs === undefined ? 0 : at(t, atMs + 90, 220, EASE.out);
  return (
    <svg className="c7-box" width="17" height="17" viewBox="0 0 17 17" aria-hidden="true">
      <rect x="0.75" y="0.75" width="15.5" height="15.5" rx="4" fill={`rgb(20 22 27 / ${fill})`} stroke={fill > 0.5 ? "var(--ink)" : "var(--ink-3)"}
        strokeWidth="1.5" />
      {draw > 0 && <path d="M4.4 8.8 L7.2 11.5 L12.6 5.6" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round"
        strokeLinejoin="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - draw} />}
    </svg>
  );
}

/** Max's feedback form for a 👎, in Teams' dialog: title "Tell Max what went wrong", the field "What went wrong?"
 *  (placeholder "Add details (optional)"), the toggle "Max should do this differently next time" (Teams draws an
 *  Adaptive Card Input.Toggle as a checkbox), Submit. `typed` = the words so far; `focus` = the field has focus
 *  (ring + caret); `caret` = the caret's blink phase (on / off). */
export function C7Dialog({ t, typed, focus = false, caret = false, checkAt, checkHl = 0, checkHover = 0, submitAt, submitHover = 0, mk, style }: {
  t: number; typed: string; focus?: boolean; caret?: boolean; checkAt?: number; checkHl?: number; checkHover?: number;
  submitAt?: number; submitHover?: number; mk?: Mark; style?: CSSProperties;
}) {
  return (
    <div ref={mk?.("dlg")} className="c7-dlg" style={style}>
      <div className="c7-dlg-head">
        <span className="c7-dlg-ico st-emoji" aria-hidden="true">👎</span>
        <b>Tell Max what went wrong</b>
        <svg className="c7-x" width="12" height="12" viewBox="0 0 12 12" aria-label="Close">
          <path d="M1.5 1.5 L10.5 10.5 M10.5 1.5 L1.5 10.5" stroke="var(--ink-3)" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </div>
      <p className="c7-label">What went wrong?</p>
      <div ref={mk?.("field")} className={`c7-field${focus ? " on" : ""}`}>
        {typed.length > 0
          ? <span className="c7-typed">{typed}{focus && <Caret on={caret} />}</span>
          : <span className="c7-typed">{focus && <Caret on={caret} />}<span className="st-ph">Add details (optional)</span></span>}
      </div>
      <div ref={mk?.("check")} className="c7-check" style={checkHover > 0 ? { background: `rgb(20 22 27 / ${0.05 * checkHover})` } : undefined}>
        <span ref={mk?.("box")} className="c7-box-w"><CheckBox t={t} at={checkAt} /></span>
        <span className="c7-hl" style={sweep(checkHl, "rgb(214 41 111 / 0.16)")}>Max should do this differently next time</span>
      </div>
      <div className="c7-dlg-acts">
        <Btn t={t} at={submitAt} primary innerRef={mk?.("submit")}
          style={submitHover > 0 && submitAt === undefined ? { background: `rgb(${mix(20, 52, submitHover * 0.6)} ${mix(22, 56, submitHover * 0.6)} ${mix(27, 66, submitHover * 0.6)})` } : undefined}>
          Submit
        </Btn>
      </div>
    </div>
  );
}

/** ✅ drawn by us (as approval-card's Tick) but with no bounce: the green box comes in (200 ms), the check draws. */
export function C7Tick({ t, atMs, size = 16 }: { t: number; atMs: number; size?: number }) {
  const box = sp(t, atMs, { vd: 0.2, bounce: 0 });
  const draw = at(t, atMs + 110, 280, EASE.out);
  const a = at(t, atMs, 90, EASE.out);
  return (
    <svg className="ac-tick" width={size} height={size} viewBox="0 0 16 16" aria-label="done" style={{ opacity: a }}>
      <g transform={`translate(8 8) scale(${mix(0.6, 1, box)}) translate(-8 -8)`}>
        <rect x="0.5" y="0.5" width="15" height="15" rx="3.6" fill="#1fa463" />
        <path d="M4.1 8.3 L6.9 11 L12 5.2" fill="none" stroke="#fff" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round"
          pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - draw} />
      </g>
    </svg>
  );
}

/** "📌 New lesson for Max" (cards.py new_lesson, personal view: Accept / Edit / Reject). Content only: the clip draws
 *  the white box, so the card can turn into "✅ Lesson active" in place (one box, its height morphs). */
export function C7LessonBody({ t, from, lesson, foot, fromHl = 0, acceptAt, acceptHover = 0, mk, style }: {
  t: number; from: ReactNode; lesson: string; foot: string; fromHl?: number; acceptAt?: number; acceptHover?: number;
  mk?: Mark; style?: CSSProperties;
}) {
  const hov = acceptHover > 0 && acceptAt === undefined ? acceptHover : 0;
  return (
    <div ref={mk?.("lesson")} className="ac-in c7-lesson-in" style={style}>
      <AcHead icon="📌">New lesson for Max</AcHead>
      <AcWhy><span className="c7-hl" style={sweep(fromHl, "rgb(214 41 111 / 0.16)")}>{from}</span></AcWhy>
      <p className="c7-rule">{lesson}</p>
      <AcFoot>{foot}</AcFoot>
      <AcActions>
        <Btn t={t} at={acceptAt} primary innerRef={mk?.("accept")}
          style={hov > 0 ? { background: `rgb(${mix(20, 52, hov * 0.6)} ${mix(22, 56, hov * 0.6)} ${mix(27, 66, hov * 0.6)})` } : undefined}>
          Accept
        </Btn>
        <Btn t={t}>Edit</Btn>
        <Btn t={t}>Reject</Btn>
      </AcActions>
    </div>
  );
}

/** The card after Accept (cards.py lesson_decided): "✅ Lesson active", the lesson (subtle), "Accepted by {name}, {at}". */
export function C7LessonDone({ t, tickAt, lesson, by, mk, style }: {
  t: number; tickAt: number; lesson: string; by: string; mk?: Mark; style?: CSSProperties;
}) {
  return (
    <div ref={mk?.("done")} className="ac-in c7-lesson-in" style={style}>
      <AcHead icon={<C7Tick t={t} atMs={tickAt} />}>Lesson active</AcHead>
      <p className="c7-done-txt">{lesson}</p>
      <AcFoot>{by}</AcFoot>
    </div>
  );
}
