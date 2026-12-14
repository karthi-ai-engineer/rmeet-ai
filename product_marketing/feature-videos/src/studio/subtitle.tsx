// Spoken lines in meeting clips (scripts v4): subtitles "Rachitaa: …" / "Max: …", apart from the caption pill.
// One line, in the website's live-caption style (dark box, speaker in grey, Max in orange), pinned above the caption.
// In 220 ms (rise 6), out 180 ms; a line that follows the same speaker swaps in place (old out, then new in). Times come from the audio.
import { EASE, at } from "./kit";

export interface Sub { who: string; text: string; from: number; to: number }

export function Subtitles({ t, subs, bottom = 86, stage }: { t: number; subs: Sub[]; bottom?: number; stage: { uw: number; uh: number } }) {
  return (
    <>
      {subs.map((s, i) => {
        const prev = subs[i - 1], next = subs[i + 1];
        const joinIn = !!prev && prev.who === s.who && s.from <= prev.to + 40;
        const joinOut = !!next && next.who === s.who && next.from <= s.to + 40;
        if (t < s.from || t > s.to + 220) return null;
        // a line that follows the same speaker comes in just after the old one has left (never two lines on top of each other)
        const pin = joinIn ? at(t, s.from + 100, 160, EASE.out) : at(t, s.from, 220, EASE.out);
        const pout = at(t, s.to, joinOut ? 110 : 180, EASE.std);
        const o = Math.min(pin, 1 - pout);
        if (o <= 0) return null;
        const dy = (joinIn ? 0 : 6 * (1 - pin)) - (joinOut ? 0 : 3 * pout);
        return (
          <p key={i} className="mt-sub" style={{ top: stage.uh - bottom - 40, opacity: o, transform: `translate(-50%, ${dy}px)` }}>
            <b className={s.who === "Max" ? "is-max" : undefined}>{s.who}:</b> {s.text}
          </p>
        );
      })}
    </>
  );
}

/** Small corner line on every clip with a generated voice: "Computer-generated voice" (narrated clips: Max's
 *  voice-over), "…voices" when people speak too (meeting clips). Top right, the whole clip, end card included (it
 *  sits above it), the same on every clip (research 19). In meeting clips it sits on the track colour above the call
 *  window in the wide shot (the clip keeps that gap free). */
export function VoiceNote({ stage, text = "Computer-generated voice" }: { stage: { uw: number; uh: number }; text?: string }) {
  return <p className="mt-cgv" style={{ right: 16, top: 9 }} aria-hidden={false}>{text}</p>;
}
