// M2 parts ("Start talking, he goes quiet"): the call pieces M2 needs and the live subtitle that shows a line as it is
// said, so a line that is cut off ("Jan—") is seen cut off. The call pieces are COPIES of M1's local parts (M1.tsx
// keeps them inside the clip file, which M2 may not import or edit); the meeting styles themselves (mt-*) are the
// shared ones in studio.css. Every part only draws: the clip passes the texts and drives every change from t.
// Prefix: m2- (styles in m2-barge.css).
import type { CSSProperties, ReactNode, Ref } from "react";
import { EASE, at, mix } from "../kit";
import { MaxCharacter } from "../maxchar";
import { AiLine, Cite } from "./answer";
import { Btn } from "./card";
import { PEOPLE } from "./message";
import "./m2-barge.css";

// ---------------------------------------------------------------- call pieces (copies of M1's)

const ic = { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
export const M2IconMic = () => <svg {...ic}><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>;
export const M2IconMicOff = () => <svg {...ic}><path d="M3 3l18 18M9 9v2a3 3 0 0 0 5 2.2M15 10V6a3 3 0 0 0-5.7-1.3M5 11a7 7 0 0 0 11.3 5.5M19 11a7 7 0 0 1-.6 2.8M12 18v3" /></svg>;
export const M2IconCam = () => <svg {...ic}><rect x="3" y="6" width="12" height="12" rx="2" /><path d="M15 10l6-3v10l-6-3z" /></svg>;
export const M2IconShare = () => <svg {...ic}><rect x="3" y="4" width="18" height="13" rx="2" /><path d="M12 14V8M9 10l3-3 3 3M8 21h8" /></svg>;
export const M2IconChat = () => <svg {...ic}><path d="M4 5h16v11H9l-5 4z" /></svg>;
export const M2IconPhone = () => <svg {...ic}><path d="M3 15c5-5 13-5 18 0l-3 3-3-2v-2a10 10 0 0 0-6 0v2l-3 2z" /></svg>;

/** Mic level bars (0..1). */
export function M2Bars({ level, color }: { level: number; color: string }) {
  return (
    <span className="mt-bars">
      {[0.5, 1, 0.7, 0.85].map((k, i) => (
        <i key={i} style={{ height: 4 + 12 * k * level, background: level > 0.02 ? color : "var(--room-3)" }} />
      ))}
    </span>
  );
}

/** A person's tile, placed by the caller (box local to the call window). `micOn`: unmuted (bars shown), `level` 0..1
 *  = mic bars, `talk` 0..1 = Teams' speaking ring. */
export function M2Person({ who, box, micOn = false, level = 0, talk = 0, style }: {
  who: "P" | "K" | "R"; box: { left: number; top: number; width: number; height: number }; micOn?: boolean; level?: number;
  talk?: number; style?: CSSProperties;
}) {
  const p = PEOPLE[who];
  return (
    <div className="mt-tile" style={{ ...box, ...style }}>
      <span className="mt-face" style={{ background: p.color }}>{who}</span>
      <span className="mt-name">{micOn ? <M2IconMic /> : <M2IconMicOff />} {p.name}</span>
      {micOn && <M2Bars level={level} color={p.color} />}
      <span className="mt-ring" style={{ boxShadow: "inset 0 0 0 2px rgb(255 255 255 / 0.8)", opacity: talk }} />
    </div>
  );
}

/** "Max · 14:06" above a message in the meeting chat. */
export function M2From({ time }: { time: string }) {
  return <p className="mt-from"><MaxCharacter still size={16} interactive={false} /> Max · {time}</p>;
}

/** Max's 👋 listening card (truth 1.15). */
export function M2Listening({ t }: { t: number }) {
  return (
    <div className="mt-card">
      <p><span className="st-emoji">👋</span> I'm listening in this call. Say “Max” to ask me something. I keep the text for 30 days, never the audio.</p>
      <div className="mt-card-foot"><Btn t={t}>Pause</Btn></div>
    </div>
  );
}

/** The meeting-chat answer to a spoken question (truth 1.1, M1's card): "🎤 {who} asked in the call: "…"", the answer
 *  with [1] markers (expected, AI words), "AI generated" and 👍 / 👎. `hl` 0..1 sweeps `hlColor` over the first
 *  sentence (the part Max was saying when he stopped). */
export function M2Answer({ asker, question, hl = 0, hlColor, innerRef }: {
  asker: string; question: string; hl?: number; hlColor: string; innerRef?: Ref<HTMLDivElement>;
}) {
  return (
    <div ref={innerRef} className="mt-card">
      <p className="mt-asked"><span className="st-emoji" style={{ fontStyle: "normal" }}>🎤</span> {asker} asked in the call: “{question}”</p>
      <p>
        <span className="m2-hl" style={{ backgroundImage: `linear-gradient(${hlColor}, ${hlColor})`, backgroundSize: `${100 * hl}% 100%` }}>
          From <b>Wed 6 Jan 2027</b>, all desktop models go up 5%
        </span> <Cite n={1} />. Quotes sent before Fri 11 Dec keep the old price <Cite n={1} />.
      </p>
      <AiLine />
    </div>
  );
}

/** Words that swap in place (Max's tile badge: Speaking / Listening): the old word leaves first, the new comes in after. */
export function M2Swap({ t, items, style, className }: { t: number; items: { at: number; node: ReactNode }[]; style?: CSSProperties; className?: string }) {
  return (
    <span className={className} style={style}>
      {items.map((it, i) => {
        const inP = i === 0 ? 1 : at(t, it.at + 100, 200, EASE.out);
        const next = items[i + 1];
        const outP = next ? at(t, next.at, 110, EASE.std) : 0;
        const a = Math.min(inP, 1 - outP);
        return <span key={i} style={{ opacity: a, transform: `translateY(${4 * (1 - inP) - 4 * outP}px)` }}>{it.node}</span>;
      })}
    </span>
  );
}

// ---------------------------------------------------------------- word onsets from the real audio

/** Spread a line's words over its spoken span (`from`..`to`, clip ms, a sentence span from <ID>.audio.json) by their
 *  syllables, for the live subtitle's word onsets (Kokoro gives no word timings). */
export function spread(from: number, to: number, syl: number[]): number[] {
  const total = syl.reduce((x, y) => x + y, 0);
  let acc = 0;
  return syl.map((k) => { const o = from + ((to - from) * acc) / total; acc += k; return o; });
}

// ---------------------------------------------------------------- the live subtitle

/** One spoken line shown as it is said (live-caption style, the mt-sub look): each word fades in at its onset and the
 *  pill's right edge follows the words (its left edge never moves, so the text never shifts). `cutAt`: the line is
 *  cut off there; "—" appears after the last word said and the words dim a little. `edges` = each word's right edge
 *  (and `dashEdge`, the cut word with its dash) from the pill's left, `full` = the pill's final width, all measured once
 *  from <M2SubProbe>. */
export interface LiveLine { who: string; words: string[]; onsets: number[]; cutAt?: number }
export interface LiveMeasure { nameEdge: number; edges: number[]; dashEdge: number; full: number }

export function M2LiveSub({ t, line, m, left, top, opacity, dy = 0 }: {
  t: number; line: LiveLine; m: LiveMeasure; left: number; top: number; opacity: number; dy?: number;
}) {
  if (opacity <= 0.001) return null;
  const cut = line.cutAt ?? Infinity;
  const said = line.words.map((_, i) => line.onsets[i] < cut);
  const lastSaid = said.lastIndexOf(true);
  const finalEdge = line.cutAt !== undefined ? m.dashEdge : m.edges[m.edges.length - 1];
  // the pill's right edge eases (160 ms) from word to word, starting a little BEFORE each word fades in (the pill makes
  // room first, so a word is never seen clipped); the dash adds its width
  let edge = m.nameEdge;
  line.words.forEach((_, i) => { if (said[i]) edge = mix(edge, m.edges[i], at(t, line.onsets[i] - 50, 160, EASE.out)); });
  const dashP = line.cutAt !== undefined ? at(t, line.cutAt, 120, EASE.out) : 0;
  edge = mix(edge, m.dashEdge, line.cutAt !== undefined ? at(t, line.cutAt - 40, 120, EASE.out) : 0);
  const width = m.full - (finalEdge - edge);
  const dim = line.cutAt !== undefined ? at(t, line.cutAt, 260, EASE.std) : 0;
  return (
    <p className="mt-sub m2-sub" style={{ left, top, width, opacity, transform: dy ? `translateY(${dy}px)` : undefined }}>
      <b className={line.who === "Max" ? "is-max" : undefined}>{line.who}:</b>
      <span className="m2-sub-words" style={{ opacity: mix(1, 0.62, dim) }}>
        {line.words.map((w, i) => {
          if (!said[i]) return null;
          const a = at(t, line.onsets[i] + 30, 140, EASE.out);
          return (
            <span key={i} style={{ opacity: a }}>
              {i > 0 ? " " : ""}{w}{i === lastSaid && dashP > 0 ? <span style={{ opacity: dashP }}>—</span> : null}
            </span>
          );
        })}
      </span>
    </p>
  );
}

/** The line in its final state, for measuring once: the pill (`pill`), each word's end (`w{i}`) and the dash (`dash`).
 *  `mark(key)` comes from the clip's useMeasure; keys are prefixed with `id`. */
export function M2SubProbe({ id, line, mark }: { id: string; line: LiveLine; mark: (k: string) => (el: HTMLElement | null) => void }) {
  const cut = line.cutAt ?? Infinity;
  const n = line.words.filter((_, i) => line.onsets[i] < cut).length;
  return (
    <p ref={mark(`${id}-pill`)} className="mt-sub m2-sub" style={{ left: 0, top: 0, transform: "none" }}>
      <b ref={mark(`${id}-name`)} className={line.who === "Max" ? "is-max" : undefined}>{line.who}:</b>
      <span className="m2-sub-words">
        {line.words.slice(0, n).map((w, i) => (
          <span key={i} ref={mark(`${id}-w${i}`)}>{i > 0 ? " " : ""}{w}</span>
        ))}
        {line.cutAt !== undefined && <span ref={mark(`${id}-dash`)}>—</span>}
      </span>
    </p>
  );
}

/** Turns the probe's boxes into a LiveMeasure (right edges from the pill's left). */
export function liveMeasure(id: string, line: LiveLine, get: (k: string, fb?: { x: number; y: number; w: number; h: number }) => { x: number; y: number; w: number; h: number }): LiveMeasure {
  const pill = get(`${id}-pill`, { x: 0, y: 0, w: 400, h: 40 });
  const cut = line.cutAt ?? Infinity;
  const n = line.words.filter((_, i) => line.onsets[i] < cut).length;
  const edges = line.words.map((_, i) => {
    const b = get(`${id}-w${Math.min(i, n - 1)}`, { x: pill.x + 60 + 40 * i, y: 0, w: 40, h: 20 });
    return b.x + b.w - pill.x;
  });
  const d = get(`${id}-dash`, { x: pill.x + edges[n - 1], y: 0, w: 12, h: 20 });
  const padR = 16;
  const nm = get(`${id}-name`, { x: pill.x + 16, y: 0, w: 40, h: 20 });
  const dashEdge = line.cutAt !== undefined ? d.x + d.w - pill.x : edges[edges.length - 1];
  return { nameEdge: nm.x + nm.w - pill.x + padR, edges: edges.map((e) => e + padR), dashEdge: dashEdge + padR, full: pill.w };
}
