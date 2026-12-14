// 1:1 chat parts (look D): your own message (right side, time only, tinted bubble, as Teams draws it) and Max's
// typing dots (research 13 "typing.dots": 1.1 s cycle, 160 ms offset, sine in-out, opacity 0.35 ↔ 1). Pure in t.
// Imported directly by path (not listed in ui/index.ts).
import type { CSSProperties, ReactNode, Ref } from "react";
import { EASE } from "../kit";
import "./dm.css";

/** Your own message in a 1:1 chat: time line, then a tinted bubble, both on the right. */
export function OwnMsg({ time, children, style, innerRef, bubbleRef }: {
  time: string; children: ReactNode; style?: CSSProperties; innerRef?: Ref<HTMLDivElement>; bubbleRef?: Ref<HTMLParagraphElement>;
}) {
  return (
    <div ref={innerRef} className="dm-own" style={style}>
      <p className="cb-who">{time}</p>
      <p ref={bubbleRef} className="cb-bubble dm-own-b">{children}</p>
    </div>
  );
}

const CYCLE = 1100, OFFSET = 160;

/** Opacity of dot i at t: a triangle wave through the sine curve, 0.35 ↔ 1. */
export function dotOpacity(t: number, i: number): number {
  const ph = ((((t - i * OFFSET) % CYCLE) + CYCLE) % CYCLE) / CYCLE;
  const tri = ph < 0.5 ? ph * 2 : 2 - ph * 2;
  return 0.35 + 0.65 * EASE.sine(tri);
}

/** Three typing dots (the bubble is drawn by the caller, so it can grow into the message). */
export function TypingDots({ t, style }: { t: number; style?: CSSProperties }) {
  return (
    <span className="dm-dots" style={style} aria-label="Max is typing">
      {[0, 1, 2].map((i) => <i key={i} style={{ opacity: dotOpacity(t, i) }} />)}
    </span>
  );
}
