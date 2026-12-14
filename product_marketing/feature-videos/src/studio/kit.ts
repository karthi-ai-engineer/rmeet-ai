// The motion kit: every number of research 13 ("Recommended motion kit") and 09 ("Style rules") in one place,
// plus the time helpers. Every value on screen is a function of time t (ms) only: no running animations,
// no Date.now(), no Math.random(). Seek to the same t, get the same frame.
// Motion is used only as a calculator: spring generators, cubicBezier, mix, clamp.
import { clamp, cubicBezier, mix, spring } from "motion";

export { clamp, mix };

/** Curves (research 13): out = things appearing, inOut = strike / travel, std = collapses and exits,
 *  decel = corner notifications and captions, css = CSS "ease" (toasts), sine = typing dots. */
export const EASE = {
  out: cubicBezier(0.23, 1, 0.32, 1),
  inOut: cubicBezier(0.77, 0, 0.175, 1),
  std: cubicBezier(0.2, 0, 0, 1),
  decel: cubicBezier(0.05, 0.7, 0.1, 1),
  css: cubicBezier(0.25, 0.1, 0.25, 1),
  sine: cubicBezier(0.37, 0, 0.63, 1),
};
export type Ease = (p: number) => number;

/** A spring as Motion describes it: time to visually arrive (s) and bounce (0 = no overshoot). */
export interface Spring { vd: number; bounce: number }

/** All kit values. Durations in ms, springs in seconds (Motion's visualDuration). Every value is a setting. */
export const KIT = {
  camera: { spring: { vd: 0.65, bounce: 0 } as Spring, settleGapMs: 150, zoom: 1.5, zoomRange: [1.25, 2.2] },
  cursor: { size: 1.5, pressScale: 0.8, pressMs: 130, rippleMs: 350, restMs: 250, fadeMs: 150 },
  messageIn: { spring: { vd: 0.35, bounce: 0 } as Spring, fadeMs: 200, dy: 12, scaleFrom: 0.98 },
  cardIn: { spring: { vd: 0.4, bounce: 0 } as Spring, fadeMs: 180, dy: 8, scaleFrom: 0.96, staggerMs: 55, groupMs: 250, groupDy: 4 },
  cardStatus: { swapMs: 200, blurPx: 2, widthSpring: { vd: 0.3, bounce: 0 } as Spring, holdMs: 1200 },
  morph: { ms: 450 },                                   // screen.morph: one box becomes another
  buttonPress: { downMs: 120, back: { vd: 0.2, bounce: 0 } as Spring, scale: 0.97 },
  menu: { openMs: 200, closeMs: 130, scaleFrom: 0.97 },
  statusStep: { minMs: 800, swapMs: 200, spinTurnMs: 900 },
  lift: {
    up: { vd: 0.6, bounce: 0 } as Spring, settle: { vd: 0.5, bounce: 0 } as Spring,
    frameWidth: 0.64, dy: -12, tiltFrom: 3, tiltRest: 0.5, perspective: 1400,
    shadowMs: 450, bgMs: 550, bgDelayMs: 50, bgBlurPx: 7, bgScale: 0.98, bgDim: 0.18,
  },
  highlight: { inMs: 350, outMs: 400, alpha: 0.15 },
  // swaps: a wider pill starts to grow growLeadMs before the new words; a narrower one shrinks shrinkLagMs after
  // swap: the old words fade out over swapOutMs while the new ones start swapLeadMs in (a short crossfade, so the pill
  // is never seen empty); swapCut = the old words' last faint tail is dropped (below 15 % they are gone), so the two
  // never show together. Worst case over every frame phase at 60 fps: at most 2 frames with both under 40 %, at most 1
  // frame with both over 8 %. swapLeadMs was 80 (no cut) until 10 Dec 2026: EASE.std drops the old words fast, so that
  // left 4-5 frames of near-empty pill (the "ghost" pills at M7's swaps); minW = the pill's narrowest width (units)
  caption: { inMs: 450, outMs: 275, rise: 10, swapMs: 260, swapOutMs: 110, swapLeadMs: 25, swapCut: 0.15, swapRise: 18, minW: 220,
    widthSpring: { vd: 0.4, bounce: 0 } as Spring, growLeadMs: 300, shrinkLagMs: 130 },
  focus: { blurPx: 1.6, dim: 0.42, ms: 500 },             // "the rest softly blurred" (phone-first rule)
  fadeThrough: { outMs: 150, inMs: 300, scaleFrom: 0.92 },
  // end card: the parts come in one after the other (ms after its start); holdMs = how long it stays (clip end)
  // narrated clips: Max says the end line at sayMs and the card holds voiceHoldMs, so ~0.5 s of quiet follows his words
  endCard: { dissolveMs: 450, minMs: 1500, whatMs: 320, lineMs: 520, ctaMs: 720, holdMs: 2600, sayMs: 200, voiceHoldMs: 3000 },
  hold: { baseMs: 1000, charsPerS: 15, minMs: 1500, findMs: 500, finalMs: 2000 },
  // one sub-frame per pixel of movement (more samples did not look different; they only cost time)
  motionBlur: { shutter: 0.5, minPxPerFrame: 1.5, maxSamples: 24, pxPerSample: 1 },
};

/** Hold rule (09/13): 1 s + key characters / 15, at least 1.5 s. */
export function holdMs(text: string): number {
  return Math.max(KIT.hold.minMs, KIT.hold.baseMs + (text.length / KIT.hold.charsPerS) * 1000);
}

/** Tween progress 0..1 for a move that starts at `start` and lasts `dur` ms. */
export function at(t: number, start: number, dur: number, ease: Ease = EASE.out): number {
  if (t <= start) return 0;
  if (t >= start + dur) return 1;
  return ease((t - start) / dur);
}

/** In, hold, out: 0 → 1 → 0. */
export function inHoldOut(t: number, start: number, inDur: number, end: number, outDur: number,
  easeIn: Ease = EASE.out, easeOut: Ease = EASE.std): number {
  if (t < end) return at(t, start, inDur, easeIn);
  return 1 - at(t, end, outDur, easeOut);
}

const gens = new Map<string, ReturnType<typeof spring>>();

/** Spring progress 0..1 sampled at t. Motion's spring generator is a closed form of elapsed time,
 *  so it is safe to call in any order (seek backwards, jump, render frames out of order). */
export function sp(t: number, start: number, s: Spring): number {
  if (t <= start) return 0;
  const key = `${s.vd}|${s.bounce}`;
  let g = gens.get(key);
  // tiny rest thresholds: Motion snaps to the target when "at rest"; with its defaults that snap is a visible
  // sub-pixel jump on big camera moves, so we let the spring run until it is truly there.
  if (!g) { g = spring({ keyframes: [0, 1], visualDuration: s.vd, bounce: s.bounce, restDelta: 1e-5, restSpeed: 1e-5 }); gens.set(key, g); }
  const r = g.next(t - start);
  return r.done ? 1 : r.value;
}

/** Linear progress (spinners and caret blink only). */
export const lin = (t: number, start: number, dur: number) => clamp(0, 1, (t - start) / dur);

/** Minimum-jerk path: how a hand moves a mouse (smooth start and stop). */
export function minJerk(u: number): number {
  const x = clamp(0, 1, u);
  return x * x * x * (10 - 15 * x + 6 * x * x);
}

/** Seeded random (mulberry32). Same seed, same numbers, every render. */
export function seeded(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let r = Math.imul(a ^ (a >>> 15), 1 | a);
    r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r;
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

/** Typing schedule: when each character appears. 16 chars/s ±30 % (seeded), think pause first,
 *  +200 ms after , . ? ! and before @. */
export function typingSchedule(text: string, opts: { start: number; cps?: number; seed?: number; think?: number }) {
  const { start, cps = 16, seed = 7, think = 350 } = opts;
  const rnd = seeded(seed);
  const base = 1000 / cps;
  const times: number[] = [];
  let t = start + think;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (ch === "@" && i > 0) t += 200;
    times.push(t);
    t += base * (0.7 + rnd() * 0.6);
    if (",.?!".includes(ch)) t += 200;
  }
  return { times, end: times.length ? times[times.length - 1] : start };
}

/** How many characters are visible at t. */
export function typedCount(t: number, times: number[]): number {
  let n = 0;
  while (n < times.length && times[n] <= t) n++;
  return n;
}

/** Caret: solid while typing, then 530 ms on / 530 ms off (Windows default). */
export function caretOn(t: number, lastKey: number): boolean {
  if (t < lastKey + 530) return true;
  return Math.floor((t - lastKey - 530) / 530) % 2 === 1;
}

/** A value that springs from target to target: each step starts from where the previous one is at its start. */
export interface Step { at: number; to: number; s?: Spring }
export function chain(t: number, from: number, steps: Step[], s: Spring = KIT.camera.spring): number {
  let v = from;
  for (const st of steps) {
    if (t <= st.at) break;
    v = mix(v, st.to, sp(t, st.at, st.s ?? s));
  }
  return v;
}

/** Cursor press (09): shrink to 0.8× in 130 ms, spring back; ring ripple 350 ms. */
export function cursorPress(t: number, atMs: number) {
  const k = KIT.cursor;
  const down = at(t, atMs, k.pressMs, EASE.out);
  const up = sp(t, atMs + k.pressMs, { vd: 0.2, bounce: 0 });
  const scale = 1 - (1 - k.pressScale) * (down - up);
  const r = lin(t, atMs, k.rippleMs);
  return { scale, ripple: t >= atMs && t <= atMs + k.rippleMs ? r : -1 };
}

/** Button press (13): scale 0.97 + darker in 120 ms, spring back 0.2 s. */
export function buttonPress(t: number, atMs: number) {
  const b = KIT.buttonPress;
  const down = at(t, atMs, b.downMs, EASE.out);
  const up = sp(t, atMs + b.downMs, b.back);
  const k = Math.max(0, down - up);
  return { scale: 1 - (1 - b.scale) * k, dark: k };
}

/** Enter for one small group (card insides, rows): opacity + y. */
export function enter(t: number, atMs: number, dy: number = KIT.cardIn.groupDy, dur: number = KIT.cardIn.groupMs) {
  const p = at(t, atMs, dur, EASE.out);
  return { opacity: p, transform: `translateY(${dy * (1 - p)}px)` };
}
