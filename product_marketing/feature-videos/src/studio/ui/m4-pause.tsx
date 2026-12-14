// M4 parts (look D + the M1 meeting look): Max's listening notice in the meeting chat and its paused view (truth sheet
// 1.15 / 3.7 / 3.8, max/teams/call_cards.py notice()), and the short plain-text notes Max posts after a pause or a
// resume (max/calls/service.py pause / resume: "Paused by {name} (said in the call)." / "Listening again ({name}
// resumed)."). The white card box (m4-box) is drawn apart from its content, so the clip can morph its height when the
// card changes in place. Every part only draws: the clip passes the texts and drives every change from t. Prefix: m4-
import type { CSSProperties, ReactNode, Ref } from "react";
import { Btn } from "./card";
import "./m4-pause.css";

/** The card's white box; its height is set by the clip (morph), its content sits inside at the top. */
export function M4Box({ h, children, style }: { h?: number; children: ReactNode; style?: CSSProperties }) {
  return <div className="m4-box" style={{ height: h, ...style }}>{children}</div>;
}

/** The listening view (call_cards LISTENING): "👋 I'm listening in this call. …" + Pause (everyone sees the same card).
 *  `groups` = enter styles for [text, button] when the view comes back. */
export function M4Listening({ t, groups = [], innerRef }: { t: number; groups?: (CSSProperties | undefined)[]; innerRef?: Ref<HTMLDivElement> }) {
  return (
    <div ref={innerRef} className="m4-in">
      <p style={groups[0]}><span className="st-emoji">👋</span> I'm listening in this call. Say “Max” to ask me something. I keep the text for 30 days, never the audio.</p>
      <div className="m4-foot" style={groups[1]}><Btn t={t}>Pause</Btn></div>
    </div>
  );
}

/** The paused view (call_cards PAUSED): bold "Paused by {Rachitaa} (said in the call) at {14:08}. Nothing is heard until
 *  Resume.", the listening line small and grey (no emoji), and Resume (primary). `pressAt` presses Resume. */
export function M4Paused({ t, by, atText, pressAt, groups = [], resumeRef, innerRef }: {
  t: number; by: string; atText: string; pressAt?: number; groups?: (CSSProperties | undefined)[];
  resumeRef?: Ref<HTMLSpanElement>; innerRef?: Ref<HTMLDivElement>;
}) {
  return (
    <div ref={innerRef} className="m4-in">
      <p className="m4-bold" style={groups[0]}>Paused by {by} at {atText}. Nothing is heard until Resume.</p>
      <p className="m4-small" style={groups[1]}>I'm listening in this call. Say “Max” to ask me something. I keep the text for 30 days, never the audio.</p>
      <div className="m4-foot" style={groups[2]}><Btn t={t} at={pressAt} primary innerRef={resumeRef}>Resume</Btn></div>
    </div>
  );
}

/** A plain-text message from Max in the meeting chat (no card): a dark Teams bubble. */
/** A plain note from Max in the meeting chat. `lit` 0..1: the clip's highlight (an orange ring and tint, the meeting
 *  track's colour) while the voice says what the note proves. */
export function M4Note({ children, innerRef, style, lit = 0 }: { children: ReactNode; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties; lit?: number }) {
  const l = lit > 0 ? {
    background: `color-mix(in srgb, #2a2e37, rgb(247 99 12) ${Math.round(26 * lit)}%)`,
    boxShadow: `inset 0 0 0 ${1.5 * lit}px rgb(247 99 12 / ${0.9 * lit}), 0 0 0 ${3 * lit}px rgb(247 99 12 / ${0.22 * lit})`,
  } : undefined;
  return <div ref={innerRef} className="m4-note" style={{ ...style, ...l }}>{children}</div>;
}
