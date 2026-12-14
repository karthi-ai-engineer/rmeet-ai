// Cards and buttons. A button can be pressed at a time `at` (scale 0.97 + darker for 120 ms, spring back).
import type { CSSProperties, ReactNode, Ref } from "react";
import { buttonPress, mix } from "../kit";

export function Btn({ t, at, primary, quiet, children, style, innerRef }: {
  t: number; at?: number; primary?: boolean; quiet?: boolean; children: ReactNode; style?: CSSProperties; innerRef?: Ref<HTMLSpanElement>;
}) {
  const b = at !== undefined ? buttonPress(t, at) : { scale: 1, dark: 0 };
  const bg = primary
    ? `rgb(${mix(20, 52, b.dark)} ${mix(22, 56, b.dark)} ${mix(27, 66, b.dark)})`
    : `rgb(20 22 27 / ${0.08 * b.dark})`;
  return (
    <span ref={innerRef} className={`cb-btn${primary ? " cb-btn-p" : ""}`}
      style={{ transform: b.scale !== 1 ? `scale(${b.scale})` : undefined, background: bg,
        ...(quiet ? { boxShadow: "none", color: "var(--ink-3)" } : null), ...style }}>
      {children}
    </span>
  );
}

/** A card shell (rounded, soft shadow). */
export function Card({ children, style, className = "", innerRef }: {
  children: ReactNode; style?: CSSProperties; className?: string; innerRef?: Ref<HTMLDivElement>;
}) {
  return <div ref={innerRef} className={`cb-card ${className}`} style={style}>{children}</div>;
}
