// M5 parts (look D + the M1 meeting look): "What did I miss?" typed in the meeting chat, and the private catch-up in the
// 1:1 chat (truth sheet 3.9, max/calls/catch_up.py). Every part only draws: the clip passes the texts and drives every
// change from t. Prefix: m5-
//  - M5MeetOwn: your own message in the dark meeting chat (time on the right, a tinted bubble, the @Max mention).
//  - M5CatchUp: Max's plain 1:1 message (plain_activity: no card, no [n] sources, no "AI generated" line, no 👍/👎):
//    "What you missed in {subject} so far:" then one "- {HH:MM} {Name}: {point}" line per point (catch_up._text), which
//    Teams draws as a bulleted list. `sweep[i]` 0..1 runs the clip's highlight over line i's "HH:MM Name".
import type { CSSProperties, ReactNode, Ref } from "react";
import { Mention } from "./message";
import "./m5-catchup.css";

/** A highlight colour on the meeting track (as M1's "never the audio" sweep). */
export const M5_HL = "rgb(247 99 12 / 0.24)";

/** Your own message in the meeting chat (dark theme): "14:12" on the right, then the bubble. `lit` 0..1 = the clip's
 *  highlight (an orange ring and tint) while the caption talks about it. */
export function M5MeetOwn({ time, children, lit = 0, innerRef, style }: {
  time: string; children: ReactNode; lit?: number; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  const l = lit > 0 ? {
    background: `color-mix(in srgb, #343a52, rgb(247 99 12) ${Math.round(22 * lit)}%)`,
    boxShadow: `inset 0 0 0 ${1.5 * lit}px rgb(247 99 12 / ${0.9 * lit}), 0 0 0 ${3 * lit}px rgb(247 99 12 / ${0.22 * lit})`,
  } : undefined;
  return (
    <div ref={innerRef} className="m5-own" style={style}>
      <p className="m5-own-time">{time}</p>
      <p className="m5-own-b" style={l}>{children}</p>
    </div>
  );
}

/** "@Max what did I miss?" (the mention as Teams draws it, on the dark bubble). */
export const M5Ask = ({ text }: { text: string }) => <><span className="m5-mention"><Mention /></span> {text}</>;

export interface CatchUpLine { time: string; who: string; point: string }

/** Max's catch-up in the 1:1 chat: the head line, then the points as Teams' bulleted list. */
export function M5CatchUp({ subject, lines, sweep = [], width, innerRef, style }: {
  subject: string; lines: CatchUpLine[]; sweep?: number[]; width?: number; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  return (
    <div ref={innerRef} className="m5-cu" style={{ width, ...style }}>
      <p>What you missed in {subject} so far:</p>
      <ul>
        {lines.map((x, i) => (
          <li key={i}>
            <span className="m5-hl" style={{
              backgroundImage: `linear-gradient(${M5_HL}, ${M5_HL})`, backgroundSize: `${100 * (sweep[i] ?? 0)}% 100%`,
            }}>{x.time} {x.who}</span>: {x.point}
          </li>
        ))}
      </ul>
    </div>
  );
}
