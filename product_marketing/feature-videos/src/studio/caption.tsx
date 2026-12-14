// Captions: one line, burned in, an ink pill at the bottom. In 450 ms (decel, 10 px rise), out 275 ms.
// Captions that follow each other directly keep the pill: the old words fade out (rising away) while the new ones
// fade in just after them (2 px blur), a short crossfade so the pill is never seen empty, and the pill's width springs
// to the new text, so the eye is not pulled away twice. The pill is never narrower than the words in it (it grows
// before wider words come in, shrinks after the old ones have gone) and never narrower than KIT.caption.minW.
// Change captions only while the camera is still.
import { EASE, KIT, at, mix, sp } from "./kit";
import { useMeasure } from "./measure";

/** `from` = the caption starts to appear; `to` = it starts to leave (or the next one takes over). */
export interface Cue { text: string; from: number; to: number }

const PAD = 24;      // units left and right of the text
const H = 46;

export function Captions({ t, cues, bottom = 26, stage }: { t: number; cues: Cue[]; bottom?: number; stage: { uw: number; uh: number } }) {
  const m = useMeasure();
  const k = KIT.caption;
  const w = (i: number) => m.get(`c${i}`, { x: 0, y: 0, w: 300, h: 22 }).w + PAD * 2;
  const chainedIn = (i: number) => i > 0 && cues[i].from <= cues[i - 1].to + 40;
  const chainedOut = (i: number) => i < cues.length - 1 && chainedIn(i + 1);

  // which run of chained cues is on screen?
  let pill: { opacity: number; dy: number; width: number } | null = null;
  const texts: { i: number; opacity: number; dy: number; blur: number }[] = [];
  for (let i = 0; i < cues.length; i++) {
    const c = cues[i];
    const endOut = chainedOut(i) ? cues[i + 1].from : c.to;
    if (t < c.from || t > endOut + (chainedOut(i) ? k.swapOutMs + 10 : k.outMs)) continue;
    // swap: the old words leave over swapOutMs (their faint tail below swapCut dropped), the new ones start swapLeadMs
    // later. Worst case over every frame phase at 60 fps: both over 8 % in at most 1 frame (never two lines), both
    // under 40 % in at most 2 frames (never an empty pill). Checked frame by frame 10 Dec 2026 (viewer review 16, W2
    // 3.5 s: two lines stacked; then M7's "ghost" pills: 4-5 near-empty frames with the old 80 ms lead and no cut).
    const tin = chainedIn(i) ? at(t, c.from + k.swapLeadMs, k.swapMs, EASE.out) : 1;
    const tout = chainedOut(i) ? at(t, cues[i + 1].from, k.swapOutMs, EASE.std) : 0;
    const keep = chainedOut(i) ? Math.max(0, (1 - tout - k.swapCut) / (1 - k.swapCut)) : 1;
    const op = Math.min(tin, keep);
    // a small roll: the old words rise out of the pill, the new ones rise in from below (the pill clips them), so in the
    // short overlap they sit apart, never on top of each other
    texts.push({ i, opacity: op, dy: k.swapRise * (1 - tin) - k.swapRise * tout, blur: 2 * (1 - op) });
  }
  // the pill: from the first cue of a run to the last one's exit
  for (let i = 0; i < cues.length; i++) {
    if (chainedIn(i)) continue;
    let j = i;
    while (chainedOut(j)) j++;
    const start = cues[i].from, end = cues[j].to;
    if (t < start || t > end + k.outMs) continue;
    const pin = at(t, start, k.inMs, EASE.decel), pout = at(t, end, k.outMs, EASE.std);
    // the pill is never narrower than the words it shows: a wider caption widens the pill BEFORE its words come in
    // (around the old words, which sit centred), a narrower one shrinks it only after the old words have gone
    let width = w(i);
    for (let q = i + 1; q <= j; q++) {
      const grow = w(q) >= w(q - 1);
      width = mix(width, w(q), sp(t, cues[q].from + (grow ? -k.growLeadMs : k.shrinkLagMs), k.widthSpring));
    }
    pill = { opacity: Math.min(pin, 1 - pout), dy: k.rise * (1 - pin) + 4 * pout, width: Math.max(k.minW, width) };
  }

  return (
    <>
      <div ref={m.root} className="st-probe" aria-hidden="true">
        {cues.map((c, i) => <span key={i} ref={m.mark(`c${i}`)} className="st-cap-probe">{c.text}</span>)}
      </div>
      {pill && pill.opacity > 0 && (
        <div className="st-cap" style={{
          width: pill.width, top: stage.uh - bottom - H, opacity: pill.opacity,
          transform: `translate(-50%, ${pill.dy}px)`,
        }}>
          {texts.map((x) => x.opacity > 0 && (
            <span key={x.i} className="st-cap-txt" style={{
              opacity: x.opacity, transform: `translate(-50%, ${x.dy}px)`, filter: x.blur > 0.05 ? `blur(${x.blur}px)` : undefined,
            }}>{cues[x.i].text}</span>
          ))}
        </div>
      )}
    </>
  );
}
