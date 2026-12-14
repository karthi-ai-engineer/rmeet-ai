// W4 parts (look D + the M1 meeting look): Max's note card in the meeting chat (truth sheet 3.5, max/teams/call_cards.py
// note()), and the call pieces W4 needs. The call pieces are COPIES of M1's local parts (M1.tsx keeps them inside the
// clip file, which W4 may not import or edit); the meeting styles themselves (mt-*) are the shared ones in studio.css.
// Every part only draws: the clip passes the texts and drives every change from t. Prefix: w4-
import type { CSSProperties, ReactNode, Ref } from "react";
import { EASE, at } from "../kit";
import { MaxCharacter } from "../maxchar";
import { Btn } from "./card";
import { PEOPLE } from "./message";
import "./w4-decisions.css";

// ---------------------------------------------------------------- the note card (call_cards.note, Step 13b)

/** The draft, as the speaker sees it (personal view): "📌 Decision said in the call", the whole heard line in quotes in
 *  an emphasis box, "— {speaker}, {14:06} in the call", "Confirm to add it to the decisions log.", Confirm · Edit ·
 *  Dismiss. `pressAt` presses Confirm. */
export function W4NoteDraft({ t, quote, said, pressAt, confirmRef, innerRef, style }: {
  t: number; quote: string; said: string; pressAt?: number; confirmRef?: Ref<HTMLSpanElement>;
  innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  return (
    <div ref={innerRef} className="w4-note" style={style}>
      <p className="w4-note-head"><span className="st-emoji">📌</span> Decision said in the call</p>
      <p className="w4-note-quote">“{quote}”</p>
      <p className="w4-note-small w4-note-said">{said}</p>
      <p className="w4-note-small">Confirm to add it to the decisions log.</p>
      <div className="w4-note-acts">
        <Btn t={t} at={pressAt} primary innerRef={confirmRef}>Confirm</Btn>
        <Btn t={t}>Edit</Btn>
        <Btn t={t}>Dismiss</Btn>
      </div>
    </div>
  );
}

/** After Confirm (logged view): "📌 Decision logged", what was decided, "— …in the call", "Logged by {name}, {at}". */
export function W4NoteLogged({ what, said, by, groups = [], innerRef, style }: {
  what: string; said: string; by: string; groups?: (CSSProperties | undefined)[]; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  return (
    <div ref={innerRef} className="w4-note" style={style}>
      <p className="w4-note-head" style={groups[0]}><span className="st-emoji">📌</span> Decision logged</p>
      <div style={groups[1]}>
        <p className="w4-note-what">{what}</p>
        <p className="w4-note-small w4-note-said">{said}</p>
        <p className="w4-note-small">{by}</p>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- call pieces (copies of M1's)

const ic = { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
export const W4IconMic = () => <svg {...ic}><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>;
export const W4IconMicOff = () => <svg {...ic}><path d="M3 3l18 18M9 9v2a3 3 0 0 0 5 2.2M15 10V6a3 3 0 0 0-5.7-1.3M5 11a7 7 0 0 0 11.3 5.5M19 11a7 7 0 0 1-.6 2.8M12 18v3" /></svg>;
export const W4IconCam = () => <svg {...ic}><rect x="3" y="6" width="12" height="12" rx="2" /><path d="M15 10l6-3v10l-6-3z" /></svg>;
export const W4IconShare = () => <svg {...ic}><rect x="3" y="4" width="18" height="13" rx="2" /><path d="M12 14V8M9 10l3-3 3 3M8 21h8" /></svg>;
export const W4IconChat = () => <svg {...ic}><path d="M4 5h16v11H9l-5 4z" /></svg>;
export const W4IconPhone = () => <svg {...ic}><path d="M3 15c5-5 13-5 18 0l-3 3-3-2v-2a10 10 0 0 0-6 0v2l-3 2z" /></svg>;

/** Mic level bars (0..1). */
export function W4Bars({ level, color }: { level: number; color: string }) {
  return (
    <span className="mt-bars">
      {[0.5, 1, 0.7, 0.85].map((k, i) => (
        <i key={i} style={{ height: 4 + 12 * k * level, background: level > 0.02 ? color : "var(--room-3)" }} />
      ))}
    </span>
  );
}

/** A person's tile, placed by the caller (box local to the call window). `level` = mic bars (unmuted only), `talk`
 *  0..1 = Teams' speaking ring. */
export function W4Person({ who, box, micOn = false, level = 0, talk = 0, style }: {
  who: "P" | "K" | "R"; box: { left: number; top: number; width: number; height: number }; micOn?: boolean; level?: number;
  talk?: number; style?: CSSProperties;
}) {
  const p = PEOPLE[who];
  return (
    <div className="mt-tile" style={{ ...box, ...style }}>
      <span className="mt-face" style={{ background: p.color }}>{who}</span>
      <span className="mt-name">{micOn ? <W4IconMic /> : <W4IconMicOff />} {p.name}</span>
      {micOn && <W4Bars level={level} color={p.color} />}
      <span className="mt-ring" style={{ boxShadow: "inset 0 0 0 2px rgb(255 255 255 / 0.8)", opacity: talk }} />
    </div>
  );
}

/** "Max · 14:06" above a message in the meeting chat. */
export function W4From({ time }: { time: string }) {
  return <p className="mt-from"><MaxCharacter still size={16} interactive={false} /> Max · {time}</p>;
}

/** Max's 👋 listening card (truth 1.15), in the meeting chat above the note. */
export function W4Listening({ t }: { t: number }) {
  return (
    <div className="mt-card">
      <p><span className="st-emoji">👋</span> I'm listening in this call. Say “Max” to ask me something. I keep the text for 30 days, never the audio.</p>
      <div className="mt-card-foot"><Btn t={t}>Pause</Btn></div>
    </div>
  );
}

/** Words that swap in place (Max's tile badge: Listening / Speaking): the old word leaves first, the new comes in after. */
export function W4Swap({ t, items, style, className }: { t: number; items: { at: number; node: ReactNode }[]; style?: CSSProperties; className?: string }) {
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

/** A voice's loudness (0..1) from syllable times, until the narration pass gives the real audio: each syllable is a
 *  soft bump (sine), so the mic bars and Max's mouth move with speech. Pure in t. */
export interface Syl { at: number; dur: number; amp: number }
export function sylLevel(t: number, syls: Syl[]): number {
  let v = 0;
  for (const s of syls) {
    if (t < s.at || t > s.at + s.dur) continue;
    v = Math.max(v, s.amp * Math.sin((Math.PI * (t - s.at)) / s.dur));
  }
  return v;
}
/** Syllables for words said from `start`: `words` = syllables per word; `gaps` = extra pause (ms) after word i. */
export function syllables(start: number, words: number[], gaps: Record<number, number> = {}, msPerSyl = 190): Syl[] {
  const out: Syl[] = [];
  let t = start, n = 0;
  words.forEach((k, w) => {
    for (let i = 0; i < k; i++) {
      out.push({ at: t, dur: msPerSyl * 1.05, amp: 0.62 + 0.38 * Math.abs(Math.sin(n * 2.399)) });
      t += msPerSyl; n++;
    }
    t += 35 + (gaps[w] ?? 0);
  });
  return out;
}
