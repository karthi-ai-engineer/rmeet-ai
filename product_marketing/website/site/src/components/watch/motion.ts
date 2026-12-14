// Every motion number of the /watch page lives here (research 18 §4.1). CSS hover transitions use the --wt-*
// mirrors in styles/watch.css. All springs: mass 1, no visible overshoot (damping ratio 0.92 to 1), so content
// never bounces.
import type { Transition } from "motion/react";

export const EASE_OUT = [0.16, 1, 0.3, 1] as const;   // entrances, crossfades (the site's curve)
export const EASE_STD = [0.2, 0, 0, 1] as const;      // exits, colour changes (Material standard)
export const LINEAR = "linear" as const;              // the countdown ring

const spring = (stiffness: number, damping: number): Transition => ({ type: "spring", stiffness, damping, mass: 1 });

export const SPRING_PILL = spring(520, 42);           // every sliding indicator (active row, topic chips, switch)
export const SPRING_CARD = spring(224, 30);           // the Up-next card
export const SPRING_STAGE = spring(135, 23);          // page-load player entrance

/** Tween durations, seconds. */
export const DUR = { fast: 0.12, short: 0.18, base: 0.24, medium: 0.3, slow: 0.45 } as const;
/** Stagger gaps, seconds. */
export const STAGGER = { rows: 0.035, inner: 0.04 } as const;

/** Moment 1, page load: delays after the island mounts, seconds. */
export const LOAD = { stage: 0.12, rows: 0.2, firstRows: 8 } as const;
/** Moment 7a: the ring starts filling this long after the Up-next card lands, seconds. */
export const RING_DELAY = 0.25;
/** Moment 3a / 9: the description follows the title by this much, seconds. */
export const DESC_DELAY = 0.08;
/** Moment 4: the playlist leaves the active row alone for this long after the viewer scrolled it, ms. */
export const LIST_SCROLL_QUIET_MS = 3000;
/** Seek bar: arrow keys move 1 s, Shift + arrow or Page Up / Down 5 s. */
export const SEEK_STEP = { small: 1, big: 5 } as const;

/** Ready-made transitions. */
export const T = {
  fadeShort: { duration: DUR.short, ease: EASE_OUT } as Transition,
  fadeFast: { duration: DUR.fast, ease: EASE_STD } as Transition,
  exitShort: { duration: DUR.short, ease: EASE_STD } as Transition,
  enterBase: { duration: DUR.base, ease: EASE_OUT } as Transition,
};
