// Max's answer (truth sheet 1.1): text with [n] source markers, Teams' "AI generated" label, 👍 / 👎.
// The words are passed in by the clip (AI words, written as expected); this file only draws them.
import type { CSSProperties, ReactNode, Ref } from "react";
import { mix } from "../kit";

/** A source marker. `hot` 0..1 = hover tint (150 ms in the clip). */
export function Cite({ n, hot = 0, innerRef }: { n: number; hot?: number; innerRef?: Ref<HTMLSpanElement> }) {
  return <span ref={innerRef} className="st-cite" style={{ background: `rgb(47 91 234 / ${mix(0.12, 0.3, hot)})` }}>{n}</span>;
}

export function AiLine({ style }: { style?: CSSProperties }) {
  return (
    <p className="st-ai" style={style}>
      <span>AI generated</span><span className="st-emoji">👍</span><span className="st-emoji">👎</span>
    </p>
  );
}

/** The answer's content (no box: the caller draws the bubble, so the Working card can morph into it). */
export function AnswerContent({ children, textStyle, aiStyle, style }: {
  children: ReactNode; textStyle?: CSSProperties; aiStyle?: CSSProperties; style?: CSSProperties;
}) {
  return (
    <div className="st-answer" style={style}>
      <p style={textStyle}>{children}</p>
      <AiLine style={aiStyle} />
    </div>
  );
}
