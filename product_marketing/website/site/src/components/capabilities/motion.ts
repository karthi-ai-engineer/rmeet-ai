// Motion numbers and hooks of the /capabilities demos (research/21 §3, 22, 25).
// Rules: one demo moves at a time on the whole page; 2 to 4 s of action, then it rests on an end frame that explains
// itself; reduced motion = end frames only.
//  - useSteps: one demo's play-once timeline.
//  - useSpotlight: the demo window at the top (CapabilityIndex): which group shows, one auto round, Pause, hover/focus/tap.
//  - demoPlayer + useDeepRun + useSeen: the deep blocks (FamilyDemo islands) play once when scrolled into view,
//    one at a time, and never while the demo window's own demo is running.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore, type RefObject } from "react";
import type { DemoId } from "./data";

/** When each step of a demo starts, ms from the start. The last step is the end frame. */
export const STEPS: Record<DemoId, number[]> = {
  meetings: [0, 200, 1300, 2300],
  answers: [0, 450, 1050, 1650, 2450],
  memory: [0, 700, 1250, 1500],
  follow: [0, 900, 1450, 2050, 2350],
  mail: [0, 600, 1300, 1750, 2000],
  control: [0, 800, 1350, 1550, 2400],
  leads: [0, 750, 1150, 1650, 2250],
};
/** The last step's own moves take this long to settle (CSS 240 to 420 ms). */
export const SETTLE_MS = 600;
export const demoMs = (g: DemoId) => STEPS[g][STEPS[g].length - 1] + SETTLE_MS;   // 2.6 to 3.1 s
/** The demo window rests on each end frame this long before moving on (its one auto round only). */
export const HOLD_MS = 3200;
/** A pointer must rest this long on an item or group before the window switches (no flicker when passing over). */
export const HOVER_INTENT_MS = 140;
/** Light pulse along a wire (as in HowItWorks), ms. */
export const PULSE_MS = 760;
/** Quiet gap before the next deep-block demo in the queue starts (scrolling fast past several blocks). */
export const GAP_MS = 350;

export function useReducedMotion() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const on = () => setReduced(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return reduced;
}

export function useInView(ref: RefObject<Element | null>, threshold = 0.45) {
  const [inView, setInView] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setInView(e.isIntersecting), { threshold });
    io.observe(el);
    const vis = () => { if (document.hidden) setInView(false); };
    document.addEventListener("visibilitychange", vis);
    return () => { io.disconnect(); document.removeEventListener("visibilitychange", vis); };
  }, [ref, threshold]);
  return inView;
}

export function useMedia(query: string) {
  const [on, setOn] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const f = () => setOn(mq.matches);
    f();
    mq.addEventListener("change", f);
    return () => mq.removeEventListener("change", f);
  }, [query]);
  return on;
}

/**
 * One demo's timeline. `run` false = the end frame (rest, reduced motion, paused, not playing).
 * Each new `token` while running plays it again from step 0. `snap` is true for the first frame of a replay,
 * so the jump back to step 0 has no transition.
 */
export function useSteps(group: DemoId, run: boolean, token: number) {
  const times = STEPS[group];
  const last = times.length - 1;
  const [s, setS] = useState(last);
  const [snap, setSnap] = useState(false);
  useEffect(() => {
    if (!run) { setS(last); return; }
    setSnap(true);
    setS(0);
    let r2 = 0;
    const r1 = requestAnimationFrame(() => { r2 = requestAnimationFrame(() => setSnap(false)); });
    const ids = times.slice(1).map((t, i) => window.setTimeout(() => setS(i + 1), t));
    return () => { cancelAnimationFrame(r1); cancelAnimationFrame(r2); ids.forEach(clearTimeout); };
  }, [run, token, last, times]);
  return { s, snap, last };
}

/* ------------------------------------------------------------------ the deep blocks' player (one per page) */

type Run = { id: DemoId; token: number } | null;
const ORDER: DemoId[] = ["meetings", "answers", "memory", "follow", "mail", "control", "leads"];
let deep: Run = null;
let windowBusy = false;          // the demo window at the top is running its own demo
let token = 0;
let endTimer = 0;
let queueTimer = 0;
const seen = new Set<DemoId>();
const played = new Set<DemoId>();
const subs = new Set<() => void>();
const emit = () => subs.forEach((f) => f());

function startDeep(id: DemoId) {
  token += 1;
  played.add(id);
  deep = { id, token };
  clearTimeout(endTimer);
  endTimer = window.setTimeout(() => { deep = null; emit(); queue(); }, demoMs(id));
  emit();
}
function stopDeep() {
  if (!deep) return;
  clearTimeout(endTimer);
  deep = null;
  emit();
}
/** Idle: play the next deep-block demo that is on screen and has not played yet (page order). */
function queue() {
  clearTimeout(queueTimer);
  if (deep || windowBusy) return;
  const next = ORDER.find((id) => seen.has(id) && !played.has(id));
  if (!next) return;
  queueTimer = window.setTimeout(() => { if (!deep && !windowBusy) startDeep(next); }, GAP_MS);
}

export const demoPlayer = {
  /** A deep block's demo is (or is no longer) well in view. Not called under reduced motion. */
  seen(id: DemoId, inView: boolean) {
    if (inView) seen.add(id); else seen.delete(id);
    queue();
  },
  /** The visitor asked for this deep demo (tap / click): it plays now; the window's demo rests. */
  play(id: DemoId) { startDeep(id); },
  /** The demo window started or finished its own demo. Starting stops a running deep demo (one at a time). */
  setWindowBusy(busy: boolean) {
    if (windowBusy === busy) return;
    windowBusy = busy;
    if (busy) stopDeep(); else queue();
  },
  subscribe(f: () => void) { subs.add(f); return () => { subs.delete(f); }; },
};

/** The deep demo that plays right now (or null). */
export function useDeepRun(): Run {
  return useSyncExternalStore(demoPlayer.subscribe, () => deep, () => null);
}

/** Calls `fn(inView)` when the element is at least `threshold` visible, and when it stops being so. */
export function useSeen(ref: RefObject<Element | null>, fn: (inView: boolean) => void, threshold = 0.6, off = false) {
  const cb = useRef(fn);
  cb.current = fn;
  useEffect(() => {
    const el = ref.current;
    if (!el || off) return;
    const io = new IntersectionObserver(([e]) => cb.current(e.isIntersecting), { threshold });
    io.observe(el);
    return () => { io.disconnect(); cb.current(false); };
  }, [ref, threshold, off]);
}

/* ------------------------------------------------------------------ the demo window's spotlight */

/**
 * Which of `order` shows in the demo window. Auto cycle: once round the list (then it rests; Play starts another
 * round), only while on screen and while no deep-block demo plays, never under reduced motion. Hover / focus / tap:
 * that one plays at once and the cycle waits while the pointer or focus stays. Pause: the cycle stops and the
 * playing demo jumps to its end frame. `jump(i)` = a hash link picked it (plays, no hold).
 */
export function useSpotlight(order: DemoId[], inView: boolean, reduced: boolean, hold: boolean) {
  const [index, setIndex] = useState(0);
  const [tok, setTok] = useState(0);
  const [auto, setAuto] = useState(false);      // no auto round (Karthi, 11 Dec 2026: only a click changes the group)
  const [playing, setPlaying] = useState(false); // is the spotlit demo running its timeline
  const [held, setHeld] = useState(false);      // pointer or focus inside
  const steps = useRef(0);                      // auto moves made in this round
  const started = useRef(false);
  const hover = useRef(0);

  // First time on screen (and no deep demo running): play the first demo.
  useEffect(() => {
    if (!inView || reduced || hold || started.current) return;
    started.current = true;
    setPlaying(true);
    setTok((t) => t + 1);
  }, [inView, reduced, hold]);

  // A deep-block demo started: the window's demo rests on its end frame.
  useEffect(() => { if (hold) setPlaying(false); }, [hold]);

  // Auto cycle: after the demo and the hold, move on.
  useEffect(() => {
    if (!auto || held || hold || !inView || reduced || !started.current) return;
    const id = window.setTimeout(() => {
      steps.current += 1;
      setIndex((i) => (i + 1) % order.length);
      setPlaying(true);
      setTok((t) => t + 1);
      if (steps.current >= order.length) { steps.current = 0; setAuto(false); }   // one round, then rest
    }, demoMs(order[index]) + HOLD_MS);
    return () => clearTimeout(id);
  }, [auto, held, hold, inView, reduced, index, tok, order]);

  const cur = useRef(0);
  cur.current = index;
  const autoRef = useRef(auto);
  autoRef.current = auto;

  /** Visitor picked one (hover after intent, focus, tap): play it now. `replay` plays it again if already spotlit. */
  const pick = useCallback((i: number, replay = false) => {
    setHeld(true);
    if (cur.current !== i || replay) {
      setIndex(i);
      setTok((t) => t + 1);
      setPlaying(!reduced);
    }
  }, [reduced]);

  const jump = useCallback((i: number) => {
    setIndex(i);
    setTok((t) => t + 1);
    setPlaying(!reduced);
  }, [reduced]);

  const hoverIn = useCallback((i: number) => {
    clearTimeout(hover.current);
    hover.current = window.setTimeout(() => pick(i), HOVER_INTENT_MS);
  }, [pick]);
  const release = useCallback(() => { clearTimeout(hover.current); setHeld(false); }, []);

  const toggle = useCallback(() => {
    if (autoRef.current) { setAuto(false); setPlaying(false); return; }
    steps.current = 0;
    started.current = true;
    setAuto(true);
    setPlaying(true);
    setTok((t) => t + 1);
  }, []);

  useEffect(() => () => clearTimeout(hover.current), []);

  return { index, token: tok, playing: playing && !reduced, auto: auto && !reduced, held, pick, jump, hoverIn, release, toggle };
}
