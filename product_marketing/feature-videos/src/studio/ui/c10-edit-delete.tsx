// C10 parts (Teams' own message actions, drawn in look D): the hover bar over a post (reactions + "⋯"), its small
// menu (Edit / Delete), and the ✕ / ✓ of a post being edited. Pure in t: hover and press amounts come from the clip.
// Imported directly by path (not listed in ui/index.ts). Prefix: c10-.
import type { CSSProperties, ReactNode, Ref } from "react";
import { buttonPress } from "../kit";
import "./c10-edit-delete.css";

const Pencil = () => (
  <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true">
    <path d="M10.6 2.6 L13.4 5.4 L5.6 13.2 L2.4 13.6 L2.8 10.4 Z M9.4 3.8 L12.2 6.6" fill="none" stroke="currentColor"
      strokeWidth="1.4" strokeLinejoin="round" />
  </svg>
);
const Bin = () => (
  <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true">
    <path d="M2.8 4.2 H13.2 M6.2 4.2 V2.6 H9.8 V4.2 M4.2 4.2 L4.9 13.4 H11.1 L11.8 4.2 M6.8 6.8 V11 M9.2 6.8 V11" fill="none"
      stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" strokeLinecap="round" />
  </svg>
);

/** The hover bar Teams shows over a post: three quick reactions and "⋯" (More options). `dots` 0..1 = hover tint. */
export function C10HoverBar({ dots = 0, style, innerRef, dotsRef }: {
  dots?: number; style?: CSSProperties; innerRef?: Ref<HTMLDivElement>; dotsRef?: Ref<HTMLSpanElement>;
}) {
  return (
    <div ref={innerRef} className="c10-bar" style={style}>
      <span className="st-emoji">👍</span><span className="st-emoji">❤️</span><span className="st-emoji">😆</span>
      <i className="c10-bar-sep" />
      <span ref={dotsRef} className="c10-dots" style={{ background: `rgb(20 22 27 / ${0.08 * dots})` }}>
        <svg width="16" height="4" viewBox="0 0 16 4" aria-hidden="true">
          <circle cx="2" cy="2" r="1.6" fill="currentColor" /><circle cx="8" cy="2" r="1.6" fill="currentColor" />
          <circle cx="14" cy="2" r="1.6" fill="currentColor" />
        </svg>
      </span>
    </div>
  );
}

export type C10Item = "edit" | "delete";

/** The "⋯" menu: Edit, Delete (Teams' own words). `hover` 0..1 per item; `pressAt` presses one item at a time. */
export function C10Menu({ t, hover = {}, press, style, innerRef, editRef, deleteRef }: {
  t: number; hover?: Partial<Record<C10Item, number>>; press?: { item: C10Item; at: number }; style?: CSSProperties;
  innerRef?: Ref<HTMLDivElement>; editRef?: Ref<HTMLDivElement>; deleteRef?: Ref<HTMLDivElement>;
}) {
  const row = (item: C10Item, label: string, icon: ReactNode, ref?: Ref<HTMLDivElement>) => {
    const b = press && press.item === item ? buttonPress(t, press.at) : { scale: 1, dark: 0 };
    const h = hover[item] ?? 0;
    return (
      <div ref={ref} className="c10-item" style={{ background: `rgb(20 22 27 / ${0.06 * h + 0.06 * b.dark})`,
        transform: b.scale !== 1 ? `scale(${b.scale})` : undefined }}>
        {icon}<span>{label}</span>
      </div>
    );
  };
  return (
    <div ref={innerRef} className="c10-menu" style={style}>
      {row("edit", "Edit", <Pencil />, editRef)}
      {row("delete", "Delete", <Bin />, deleteRef)}
    </div>
  );
}

/** The ✕ (Cancel) and ✓ (Done) of a post being edited; `doneAt` presses ✓. */
export function C10EditActions({ t, doneAt, style, innerRef, doneRef }: {
  t: number; doneAt?: number; style?: CSSProperties; innerRef?: Ref<HTMLDivElement>; doneRef?: Ref<HTMLSpanElement>;
}) {
  const b = doneAt !== undefined ? buttonPress(t, doneAt) : { scale: 1, dark: 0 };
  return (
    <div ref={innerRef} className="c10-acts" style={style}>
      <span className="c10-act" aria-label="Cancel">
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
          <path d="M2.5 2.5 L9.5 9.5 M9.5 2.5 L2.5 9.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </span>
      <span ref={doneRef} className="c10-act c10-act-done" aria-label="Done"
        style={{ transform: b.scale !== 1 ? `scale(${b.scale})` : undefined, filter: b.dark > 0 ? `brightness(${1 - 0.18 * b.dark})` : undefined }}>
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
          <path d="M2.2 6.4 L4.9 9 L9.8 3.2" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
    </div>
  );
}
