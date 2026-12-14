// End card (scripts v4 + viewer review 16): Max logo, what Max is ("Your AI teammate in Teams"), the clip's line and
// the call to action, on the track colour. The scene dissolves
// under it (pushed back a little, softly blurred) while the parts rise in one after the other. Max pops into his tile
// and waves once ("hello"), then breathes and blinks: a pure function of t (studio script mode, maxchar.tsx).
import { MaxCharacter } from "./maxchar";
import { EASE, KIT, at, mix, sp } from "./kit";
import { TRACKS, type TrackId } from "./frame";
import { levelAt, mouthOf, type VoiceFile } from "./voice";

/** The call to action every clip ends on (none of the v4 end cards names another). */
export const CTA = "Get Max for your team";
/** What Max is, said once in every clip (viewer review 16: the clips never said it). */
export const WHAT = "Your AI teammate in Teams";

/** Style for the scene while the end card comes in: pushed back and softly blurred, then gone. */
export function sceneOut(t: number, start: number) {
  const p = at(t, start, KIT.endCard.dissolveMs + 150, EASE.std);
  if (p <= 0) return undefined;
  return { transform: `scale(${1 - 0.04 * p})`, filter: `blur(${4 * p}px)`, opacity: 1 - p, transformOrigin: "50% 45%" };
}

const HELLO = [{ at: 0, state: "idle" as const }, { at: 0.15, move: "hello" as const }];

/** Narrated clips: Max says the end line ("Max. Your AI teammate in Teams.") here; `say` = that voice file and when it
 *  starts (clip ms). His mouth then follows the real voice while he waves (research 19). */
export interface EndSay { at: number; file: VoiceFile }

export function EndCard({ t, start, track, line, cta = CTA, what = WHAT, say }: {
  t: number; start: number; track: TrackId; line: string; cta?: string; what?: string; say?: EndSay;
}) {
  if (t < start) return null;
  const tr = TRACKS[track];
  const bg = at(t, start, KIT.endCard.dissolveMs, EASE.std);
  const s1 = sp(t, start + 120, { vd: 0.55, bounce: 0 });
  const s2 = sp(t, start + 200, { vd: 0.55, bounce: 0 });
  const e = KIT.endCard;
  const sw = sp(t, start + e.whatMs, { vd: 0.6, bounce: 0 });
  const s3 = sp(t, start + e.lineMs, { vd: 0.6, bounce: 0 });
  const s4 = sp(t, start + e.ctaMs, { vd: 0.6, bounce: 0 });
  const o1 = at(t, start + 120, 300), o2 = at(t, start + 200, 300), ow = at(t, start + e.whatMs, 320);
  const o3 = at(t, start + e.lineMs, 320), o4 = at(t, start + e.ctaMs, 320);
  const st = (t - start) / 1000;
  let events: { at: number; state?: "idle" | "speaking"; move?: "hello" }[] = HELLO;
  let level: ((s: number) => number | undefined) | undefined;
  if (say) {
    const sn = say.file.sentences;
    const a = (say.at + sn[0].from - start) / 1000, b = (say.at + sn[sn.length - 1].to - start) / 1000;
    events = [...HELLO, { at: a, state: "speaking" }, { at: b + 0.08, state: "idle" }];
    level = (s: number) => (s >= a && s <= b ? mouthOf(levelAt(start + s * 1000, say.at, say.file)) : undefined);
  }
  return (
    <div className="st-end" style={{ background: tr.bg, opacity: bg }}>
      <div className="st-end-in" style={{ color: tr.on }}>
        <div className="st-end-lock">
          <span className="st-end-icon" style={{ opacity: o1, transform: `translateY(${14 * (1 - s1)}px) scale(${mix(0.9, 1, s1)})` }}>
            <MaxCharacter key={Math.round(st * 1000)} size={84} interactive={false} reducedMotion={false}
              script={{ t: st, events, level, until: 4, preroll: 1 }} />
          </span>
          <span className="st-end-word" style={{ opacity: o2, transform: `translateY(${14 * (1 - s2)}px)` }}>Max</span>
        </div>
        <p className="st-end-what" style={{ opacity: ow * 0.82, transform: `translateY(${10 * (1 - sw)}px)` }}>{what}</p>
        <p className="st-end-line" style={{ opacity: o3, transform: `translateY(${12 * (1 - s3)}px)` }}>{line}</p>
        <p className="st-end-cta" style={{ opacity: o4, transform: `translateY(${10 * (1 - s4)}px)`, background: tr.on, color: tr.bg }}>{cta}</p>
      </div>
    </div>
  );
}
