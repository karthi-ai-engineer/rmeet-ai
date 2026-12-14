// STUDIO COPY of website/site/src/components/MaxCharacter.tsx (never edit the site file; re-copy when it changes).
// Added for the clips: a `script` prop. With it, Max is a pure function of time: every frame a fresh engine replays
// the script (states, moves, voice level) from a fixed pre-roll in fixed 1/120 s steps, then draws once. Same t, same
// picture, whatever frame was drawn before. Everything else is the website's character, unchanged.
// Max's animated character: one React component plus a small animation engine.
//
//   <MaxCharacter state="idle" size={160} />
//
// The body is an orange cartoon cloud (puffy bumps on top, wide soft base). It is ONE smooth SVG path,
// built from a soft union of circles and a rounded base, so bumps can jiggle after a move.
// The white pill eyes sit on an imaginary sphere, so they turn with a 3D feel.
// Motion uses springs (smooth blends, never snaps), squash & stretch that keeps volume,
// anticipation before jumps, follow-through, and a ground shadow that reacts to height.
// One requestAnimationFrame loop per instance; it pauses when off-screen or when the tab is hidden.
import {
  useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties,
  type FocusEvent as ReactFocusEvent, type KeyboardEvent as ReactKeyboardEvent, type PointerEvent as ReactPointerEvent,
} from "react";

export const MAX_COLOR = "#F7630C";

export const MAX_STATES = [
  "idle", "listening", "thinking", "speaking", "happy", "celebrate", "surprised", "sleepy",
  "confused", "sorry", "wink", "squint", "lookLeft", "lookRight", "lookUp", "lookDown",
] as const;
export type MaxState = (typeof MAX_STATES)[number];

export const MAX_STATE_INFO: Record<MaxState, { label: string; emoji: string }> = {
  idle: { label: "Idle", emoji: "😐" },
  listening: { label: "Listening", emoji: "👂" },
  thinking: { label: "Thinking", emoji: "🤔" },
  speaking: { label: "Speaking", emoji: "🗣️" },
  happy: { label: "Happy", emoji: "😊" },
  celebrate: { label: "Celebrate", emoji: "🎉" },
  surprised: { label: "Surprised", emoji: "😲" },
  sleepy: { label: "Sleepy", emoji: "😴" },
  confused: { label: "Confused", emoji: "😕" },
  sorry: { label: "Sorry", emoji: "😔" },
  wink: { label: "Wink", emoji: "😉" },
  squint: { label: "Squint", emoji: "😑" },
  lookLeft: { label: "Look left", emoji: "👈" },
  lookRight: { label: "Look right", emoji: "👉" },
  lookUp: { label: "Look up", emoji: "☝️" },
  lookDown: { label: "Look down", emoji: "👇" },
};

/** Seconds after entering a state where it shows its nicest frozen pose (used for screenshots). */
export const MAX_FREEZE_POSE: Record<MaxState, number> = {
  idle: 1.2, listening: 1.3, thinking: 1.5, speaking: 2.35, happy: 0.33, celebrate: 0.34, surprised: 0.2,
  sleepy: 2.6, confused: 1.4, sorry: 1.4, wink: 0.42, squint: 1.0, lookLeft: 1.1, lookRight: 1.1,
  lookUp: 1.1, lookDown: 1.1,
};

/** Listening looks to compare: attentive = turns to the speaker, nods in pauses, no voice pulse ·
 *  ripple = calm face, the cloud outline ripples with the voice · cartoon = big playful reactions to the voice ·
 *  still = only breathing and blinks. Default (prop left out): ripple. */
export type ListenStyle = "attentive" | "ripple" | "cartoon" | "still";

export interface MaxCharacterProps {
  state?: MaxState;
  /** Rendered width and height in px (20 to 400). At 40 px or less a simpler silhouette is used. */
  size?: number;
  /** Voice or mic level 0..1. While speaking, leave it undefined to use a built-in talk rhythm. */
  level?: number;
  followCursor?: boolean;
  color?: string;
  /** Render the idle pose without animation (static icons). */
  still?: boolean;
  /** Freeze the state at this many seconds after entering it (screenshots). */
  freezeAt?: number;
  /** With freezeAt: come from this state first, so the in-between move (e.g. sleepy → wake-up jolt) is frozen. */
  freezeFrom?: MaxState;
  /** Studio: drive Max from a script at time `t` (s). Remount per frame (key) so no attribute survives a frame. */
  script?: MaxScript;
  /** Hover to make Max lean toward the pointer; click, tap, Enter or Space to poke. Default: on at 64 px and up. */
  interactive?: boolean;
  /** Override the system "reduce motion" setting. */
  reducedMotion?: boolean;
  /** Darker ground shadow for dark backgrounds. */
  onDark?: boolean;
  /** Look toward someone: x -1 (left) .. 1 (right), y -1 (down) .. 1 (up); head, eyes and body turn. null = own glances. */
  gaze?: { x: number; y: number } | null;
  /** Play an in-between move now (a new key plays it again), e.g. { kind: "nod", key: 3 }. */
  move?: { kind: MoveKind; key: number };
  /** How the `listening` state reacts to the speaker (level + gaze). Default: "ripple". */
  listenStyle?: ListenStyle;
  title?: string;
  className?: string;
  style?: CSSProperties;
}

// ---------------------------------------------------------------- geometry (base centre = 0,0; y up is negative)

interface Circle { x: number; y: number; r: number }
// Base: a wide box with big round bottom corners, tiny top corners and a gentle bulge at the bottom.
// The outer bumps touch the base sides tangentially, so the side runs smoothly into the bumps.
const BASE = { cy: -59.5, hx: 149, hy: 50.5, r: 56, rTop: 4, bulge: 10 };
const BUMPS_FULL: Circle[] = [
  { x: -106, y: -114, r: 44 },
  { x: -38, y: -162, r: 58 },
  { x: 50, y: -160, r: 58 },
  { x: 110, y: -110, r: 40 },
];
const BUMPS_COMPACT: Circle[] = [
  { x: -98, y: -110, r: 52 },
  { x: -6, y: -160, r: 64 },
  { x: 96, y: -112, r: 54 },
];
const SMOOTH = 15;            // softness of the valleys between bumps
const SMOOTH_BASE = 8;        // softness where the bumps meet the base
const RAYS = 96;
const RAY_CY = -106;
const BODY_H = 222;           // height of the tallest bump above the ground
const FACE_Y = -94;
const SPHERE_R = 112;
const VIEW_FULL = "-200 -325 400 400";
const VIEW_TIGHT = "-160 -272 320 320";

const smin = (a: number, b: number, k: number) => {
  const h = Math.max(k - Math.abs(a - b), 0) / k;
  return Math.min(a, b) - h * h * k * 0.25;
};

function sdBase(x: number, y: number) {
  let py = y;
  if (y > BASE.cy) {
    const u = Math.min(1, (x / BASE.hx) ** 2);
    const ramp = Math.min(1, (y - BASE.cy) / BASE.hy);
    py = y - BASE.bulge * (1 - u) * ramp;   // gentle downward bulge in the middle of the base
  }
  const r = py > BASE.cy ? BASE.r : BASE.rTop;
  const qx = Math.abs(x) - BASE.hx + r;
  const qy = Math.abs(py - BASE.cy) - BASE.hy + r;
  return Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - r;
}

function sdCloud(x: number, y: number, bumps: Circle[], ox: number[], oy: number[], kBase = SMOOTH_BASE) {
  let d = 1e9;
  for (let i = 0; i < bumps.length; i++) {
    const b = bumps[i];
    d = smin(d, Math.hypot(x - b.x - ox[i], y - b.y - oy[i]) - b.r, SMOOTH);
  }
  return smin(sdBase(x, y), d, kBase);
}

/** Outline as one smooth closed path: cast rays from the middle, find the outer edge, join with Catmull-Rom curves.
 *  `radii` (optional) holds last frame's edge distance per ray, so the search starts close to the answer. */
/** `kBase` softens the join between bumps and base (bigger while an arm is raised, so it stays joined to the body). */
function cloudPath(bumps: Circle[], ox: number[], oy: number[], radii?: number[], ripple?: { amp: number; phase: number }, kBase = SMOOTH_BASE) {
  const pts: [number, number][] = [];
  for (let i = 0; i < RAYS; i++) {
    const a = (i / RAYS) * Math.PI * 2;
    const dx = Math.cos(a), dy = Math.sin(a);
    let r = radii?.[i] !== undefined ? radii[i] + 18 : 250;
    while (r < 250 && sdCloud(dx * r, RAY_CY + dy * r, bumps, ox, oy, kBase) <= 0) r += 18;   // the shape grew a lot (arms)
    while (r > 0 && sdCloud(dx * r, RAY_CY + dy * r, bumps, ox, oy, kBase) > 0) r -= 6;
    let lo = r, hi = r + 6;
    for (let j = 0; j < 9; j++) {
      const m = (lo + hi) / 2;
      if (sdCloud(dx * m, RAY_CY + dy * m, bumps, ox, oy, kBase) > 0) hi = m; else lo = m;
    }
    let rr = (lo + hi) / 2;
    if (radii) radii[i] = rr;
    // voice ripple: a soft wave travelling round the outline (not on the flat bottom, which stays on the ground)
    if (ripple && ripple.amp > 0.05) rr += ripple.amp * clamp01(0.35 - dy * 1.3) * Math.sin(6 * a - ripple.phase);
    pts.push([dx * rr, RAY_CY + dy * rr]);
  }
  const n = pts.length, f = (v: number) => v.toFixed(1);
  let d = `M${f(pts[0][0])} ${f(pts[0][1])}`;
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n], p1 = pts[i], p2 = pts[(i + 1) % n], p3 = pts[(i + 2) % n];
    d += `C${f(p1[0] + (p2[0] - p0[0]) / 6)} ${f(p1[1] + (p2[1] - p0[1]) / 6)} ${f(p2[0] - (p3[0] - p1[0]) / 6)} ${f(p2[1] - (p3[1] - p1[1]) / 6)} ${f(p2[0])} ${f(p2[1])}`;
  }
  return d + "Z";
}

const restPathCache = new Map<boolean, string>();
function restPath(compact: boolean) {
  let p = restPathCache.get(compact);
  if (!p) {
    const bumps = compact ? BUMPS_COMPACT : BUMPS_FULL;
    p = cloudPath(bumps, bumps.map(() => 0), bumps.map(() => 0));
    restPathCache.set(compact, p);
  }
  return p;
}

// ---------------------------------------------------------------- colours

function rgb(hex: string) {
  const n = parseInt(hex.replace("#", "").padEnd(6, "0").slice(0, 6), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function mix(hex: string, to: string, f: number) {
  const a = rgb(hex), b = rgb(to);
  return "#" + a.map((v, i) => Math.round(v + (b[i] - v) * f).toString(16).padStart(2, "0")).join("");
}
function luminance(hex: string) {
  const ch = rgb(hex).map((v) => {
    v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
}

// ---------------------------------------------------------------- poses

interface Pose {
  // eyes
  yaw: number; pitch: number; open: number; wide: number; wideX: number; happy: number; closed: number;
  lScale: number; rScale: number; lOpen: number; rOpen: number; lTilt: number; rTilt: number;
  lHappy: number; rHappy: number; lid: number; lidAngle: number;
  // body (lean = skew with the base planted, tilt = rock on the round bottom, degrees)
  lean: number; tilt: number; shift: number; sq: number; scale: number;
  breath: number; breathRate: number; swayLean: number; swayTilt: number; swayRate: number;
}
type PoseKey = keyof Pose;

const POSE0: Pose = {
  yaw: 0, pitch: 0, open: 1, wide: 1, wideX: 1, happy: 0, closed: 0,
  lScale: 1, rScale: 1, lOpen: 1, rOpen: 1, lTilt: 0, rTilt: 0, lHappy: 0, rHappy: 0, lid: 0, lidAngle: 0,
  lean: 0, tilt: 0, shift: 0, sq: 0, scale: 1,
  breath: 0.024, breathRate: 0.27, swayLean: 1.4, swayTilt: 0, swayRate: 0.13,
};

const STATE_POSE: Record<MaxState, Partial<Pose>> = {
  idle: {},
  listening: { wide: 1.1, pitch: 0.05, sq: 0.05, scale: 1.04, tilt: 4, breath: 0.016, swayLean: 0.4 },
  thinking: { yaw: 0.44, pitch: 0.5, open: 0.82, sq: 0.03, swayLean: 0, swayTilt: 4.5, swayRate: 0.2, breathRate: 0.22 },
  speaking: { sq: 0.01, swayLean: 1.8, swayRate: 0.32 },
  happy: { happy: 1, sq: 0.02, swayLean: 0, swayTilt: 3.5, swayRate: 0.85 },
  celebrate: { happy: 1, sq: 0.03, swayLean: 0, swayTilt: 4.5, swayRate: 1.0 },
  surprised: { wide: 1.32, wideX: 1.1, sq: 0.08, swayLean: 0, breath: 0.01 },
  sleepy: { pitch: -0.12, sq: -0.08, tilt: 5, breath: 0.07, breathRate: 0.2, swayLean: 0, swayTilt: 1.5, swayRate: 0.085 },
  confused: { lScale: 0.72, rScale: 1.1, lOpen: 0.75, pitch: 0.08, tilt: -7, shift: -4, swayLean: 0, swayTilt: 2.5, swayRate: 0.3 },
  sorry: { pitch: -0.3, open: 0.9, lid: 0.36, lidAngle: 22, sq: -0.07, scale: 0.92, tilt: 2, swayLean: 0.5, breathRate: 0.2 },
  wink: { rHappy: 1, lScale: 1.06, tilt: 8, yaw: 0.1, swayLean: 0.5 },
  squint: { open: 0.34, wideX: 1.2, lTilt: 7, rTilt: -7, sq: -0.04, swayLean: 0.6 },
  lookLeft: { yaw: -0.6, lean: -9, shift: -16, swayLean: 0.4 },
  lookRight: { yaw: 0.6, lean: 9, shift: 16, swayLean: 0.4 },
  lookUp: { pitch: 0.46, sq: 0.075, swayLean: 0.4 },
  lookDown: { pitch: -0.38, open: 0.86, sq: -0.055, swayLean: 0.4 },
};

// spring stiffness and damping ratio per pose key
const SPRING_OF: Record<PoseKey, [number, number]> = {
  yaw: [170, 0.62], pitch: [170, 0.62], open: [380, 0.75], wide: [260, 0.45], wideX: [200, 0.5],
  happy: [200, 0.7], closed: [120, 0.8], lScale: [180, 0.55], rScale: [180, 0.55], lOpen: [380, 0.75],
  rOpen: [380, 0.75], lTilt: [160, 0.6], rTilt: [160, 0.6], lHappy: [200, 0.7], rHappy: [200, 0.7],
  lid: [200, 0.7], lidAngle: [160, 0.7],
  lean: [95, 0.4], tilt: [80, 0.42], shift: [95, 0.45], sq: [150, 0.45], scale: [120, 0.55],
  breath: [12, 1], breathRate: [12, 1], swayLean: [10, 1], swayTilt: [10, 1], swayRate: [10, 1],
};

interface Spring { v: number; vel: number; k: number; c: number }
const spring = (v: number, k: number, zeta: number): Spring => ({ v, vel: 0, k, c: 2 * zeta * Math.sqrt(k) });
const stepSpring = (s: Spring, target: number, dt: number) => {
  s.vel += (s.k * (target - s.v) - s.c * s.vel) * dt;
  s.v += s.vel * dt;
};
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const easeOutBack = (p: number) => {
  p = clamp01(p);
  const c1 = 1.9, c3 = c1 + 1;
  return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2;
};
const easeOutCubic = (p: number) => 1 - (1 - clamp01(p)) ** 3;
const smooth = (p: number) => { p = clamp01(p); return p * p * (3 - 2 * p); };
/** Soft hump from a to b: 0 at both ends with zero slope, 1 in the middle. */
const hump = (u: number, a: number, b: number) => (u <= a || u >= b ? 0 : Math.sin((Math.PI * (u - a)) / (b - a)) ** 2);
/** Spring impulse response: starts at 0, swings at `f` Hz and dies out. */
const ring = (u: number, delay: number, f: number, decay: number) =>
  u <= delay ? 0 : Math.exp(-decay * (u - delay)) * Math.sin(2 * Math.PI * f * (u - delay));
/** Rises over `fade` s from a, holds, falls over `fade` s to b. */
const plateau = (u: number, a: number, b: number, fade: number) => smooth((u - a) / fade) * (1 - smooth((u - b + fade) / fade));

// ---------------------------------------------------------------- in-between moves (short, layered on top of the state's loop)

// meeting moves (Max Meeting Part 4): perk = heard "Max" · oops = talked over · stretch = wakes from paused ·
// hello = joins (pop in + wave) · bye = leaves (wave, then shrink away). Played from outside with the `move` prop.
/** Studio script: at `at` s enter `state` and/or play `move`; `level(s)` = voice level at clip time s (mouth / ripple). */
export interface MaxScript {
  t: number;
  events: { at: number; state?: MaxState; move?: MoveKind }[];
  level?: (s: number) => number | undefined;
  /** stop simulating here (s): later frames show this moment (Max off screen) */
  until?: number;
  /** seconds simulated in the first state before 0, so Max is settled when the clip starts */
  preroll?: number;
}
export type MoveKind = "wake" | "startle" | "settle" | "recover" | "nod" | "poke" | "perk" | "oops" | "stretch" | "hello" | "bye";
const MOVE_LEN: Record<MoveKind, number> = { wake: 0.8, startle: 0.5, settle: 1.0, recover: 0.7, nod: 0.6, poke: 1.05,
  perk: 0.7, oops: 0.6, stretch: 1.4, hello: 1.6, bye: 1.4 };
interface Move { kind: MoveKind; t0: number }
// y = lift off the ground · vis = -1 shrinks Max to nothing (join / leave) · armL / armR = an outer bump raised like
// an arm (0..1) · wave = that right arm swinging (-1..1) · yawn = big "O" mouth · hush = mouth snapped shut · grin = smile
interface Offsets {
  x: number; sq: number; tilt: number; scale: number; yaw: number; pitch: number; wide: number; open: number; happy: number;
  content: number; giggle: number; y: number; vis: number; armL: number; armR: number; wave: number; yawn: number; hush: number; grin: number;
}
const NO_OFFSETS: Offsets = { x: 0, sq: 0, tilt: 0, scale: 0, yaw: 0, pitch: 0, wide: 0, open: 0, happy: 0, content: 0, giggle: 0,
  y: 0, vis: 0, armL: 0, armR: 0, wave: 0, yawn: 0, hush: 0, grin: 0 };

/** Which in-between move plays when changing from one state to another (none for most pairs). */
function moveFor(prev: MaxState, next: MaxState): MoveKind | null {
  if (prev === "sleepy" && next !== "sleepy") return "wake";
  if (next === "surprised") return "startle";
  if ((prev === "happy" || prev === "celebrate") && next === "idle") return "settle";
  if (prev === "sorry" && next === "idle") return "recover";
  if ((prev === "listening" || prev === "thinking") && next === "speaking") return "nod";
  return null;
}

/** Adds one move's offsets at `u` seconds after it started. All curves start and end at 0, so nothing snaps. */
function addMove(o: Offsets, kind: MoveKind, u: number, reduced: boolean) {
  if (reduced) {   // reduced motion: mostly the eyes; join / leave fade the size softly, no overshoot
    if (kind === "poke") o.happy += plateau(u, 0, 0.95, 0.1);
    if (kind === "perk") o.wide += 0.35 * plateau(u, 0, 0.65, 0.1);
    if (kind === "oops") { o.open -= 0.9 * hump(u, 0, 0.16); o.hush = Math.max(o.hush, plateau(u, 0, 0.58, 0.04)); }
    if (kind === "stretch") { o.open -= 0.7 * plateau(u, 0, 0.9, 0.2); o.wide += 0.25 * hump(u, 0.9, 1.4); }
    if (kind === "hello") { o.vis += smooth(u / 0.5) - 1; o.happy += plateau(u, 0.45, 1.5, 0.15); }
    if (kind === "bye") { o.happy += plateau(u, 0, 0.95, 0.15); o.vis -= smooth((u - 0.8) / 0.55); }
    return;
  }
  switch (kind) {
    case "wake": {          // eyes pop wide, a small stretch, then a quick head shake
      const shake = ring(u, 0.2, 5.5, 5.5);
      o.wide += 0.5 * hump(u, 0, 0.42);
      o.sq += 0.06 * hump(u, 0, 0.26);
      o.tilt += 5 * shake; o.x += 5 * shake; o.yaw += 0.16 * shake;
      break;
    }
    case "startle": {       // jerk up, flinch back, tiny shiver
      o.sq += 0.07 * hump(u, 0, 0.22);
      o.tilt -= 4 * hump(u, 0, 0.38);
      o.x += 3 * ring(u, 0, 13, 8);
      break;
    }
    case "settle": {        // satisfied sigh: happy eyes linger, sink down, then soft smiling half-closed eyes, then open
      o.happy += 0.9 * (1 - smooth((u - 0.3) / 0.18));
      o.sq += -0.075 * hump(u, 0.04, 0.62) + 0.018 * hump(u, 0.55, 0.85);
      o.pitch -= 0.08 * hump(u, 0.04, 0.62);
      o.content += plateau(u, 0.3, 1.0, 0.22);
      break;
    }
    case "recover": {       // small dip, then stand up taller and look up (a blink is scheduled too)
      o.sq += -0.035 * hump(u, 0, 0.16) + 0.085 * hump(u, 0.1, 0.62);
      o.scale += 0.03 * hump(u, 0.1, 0.62);
      o.pitch += 0.12 * hump(u, 0.1, 0.55);
      break;
    }
    case "nod": {           // a "ready" nod: eyes and body dip, come back up
      const n = ring(u, 0, 2.0, 5.5);
      o.pitch -= 0.34 * n; o.sq -= 0.065 * n;
      break;
    }
    case "poke": {          // giggle wobble with happy eyes
      const env = Math.exp(-3.2 * u);
      o.tilt += 4 * ring(u, 0.05, 6, 3.5);
      o.sq += 0.04 * Math.sin(2 * Math.PI * 3 * u) ** 2 * env;
      o.happy += plateau(u, 0, 0.9, 0.09);
      o.giggle = Math.max(o.giggle, plateau(u, 0.02, 0.95, 0.1));
      break;
    }
    case "perk": {          // heard "Max": a 60 ms squash, then a big pop up (small hop), eyes very wide, settle
      o.sq += -0.15 * hump(u, 0, 0.12) + 0.2 * hump(u, 0.06, 0.42) - 0.07 * hump(u, 0.4, 0.62);
      o.y += 30 * hump(u, 0.07, 0.44);
      o.scale += 0.07 * hump(u, 0.06, 0.6);
      o.open -= 0.5 * hump(u, 0, 0.12);
      o.wide += 0.7 * plateau(u, 0.05, 0.7, 0.1);
      o.pitch += 0.12 * hump(u, 0.06, 0.6);
      break;
    }
    case "oops": {          // talked over: flinch back and duck, mouth snaps shut, a hard blink, then "oh!" eyes
      o.tilt -= 9 * hump(u, 0, 0.4);
      o.x += -14 * hump(u, 0, 0.42) + 4 * ring(u, 0.02, 12, 10);
      o.sq += -0.11 * hump(u, 0, 0.3) + 0.03 * hump(u, 0.28, 0.52);
      o.scale -= 0.05 * hump(u, 0, 0.42);
      o.pitch -= 0.1 * hump(u, 0, 0.32);
      o.open -= hump(u, 0, 0.14);
      o.wide += 0.5 * hump(u, 0.1, 0.56);
      o.hush = Math.max(o.hush, plateau(u, 0, 0.58, 0.03));
      break;
    }
    case "stretch": {       // wakes after a pause: crouch, a big stretch up with both arms and a yawn, a shake, bright eyes
      const up = plateau(u, 0.12, 0.85, 0.22);
      o.sq += -0.07 * hump(u, 0, 0.18) + 0.26 * up - 0.06 * hump(u, 0.8, 1.05);
      o.y += 8 * up;
      o.armL += up; o.armR += up;
      o.open -= 0.9 * plateau(u, 0.1, 0.85, 0.15);
      o.yawn = Math.max(o.yawn, plateau(u, 0.16, 0.85, 0.18));
      o.pitch += 0.15 * up;
      const shake = ring(u, 0.85, 6, 8);
      o.tilt += 7 * shake; o.x += 7 * shake; o.yaw += 0.2 * shake;
      o.wide += 0.45 * hump(u, 0.9, 1.4);
      break;
    }
    case "hello": {         // joins: pops in from nothing with overshoot, then waves with a happy rock
      o.vis += easeOutBack(u / 0.5) - 1;
      o.sq += 0.1 * hump(u, 0, 0.32) - 0.07 * hump(u, 0.3, 0.58);
      const w = plateau(u, 0.45, 1.55, 0.18);
      o.armR += w; o.wave += w * Math.sin(2 * Math.PI * 2.6 * (u - 0.45));
      o.tilt += 5 * w * Math.sin(2 * Math.PI * 1.3 * (u - 0.45));
      o.happy += plateau(u, 0.5, 1.55, 0.12);
      o.grin = Math.max(o.grin, plateau(u, 0.45, 1.55, 0.15));
      break;
    }
    case "bye": {           // leaves: waves, a little grow (anticipation), then shrinks away to nothing with a twirl
      const w = plateau(u, 0, 0.95, 0.15);
      o.armR += w; o.wave += w * Math.sin(2 * Math.PI * 2.6 * u);
      o.tilt += 4 * w * Math.sin(2 * Math.PI * 1.3 * u);
      o.happy += plateau(u, 0, 1.4, 0.12);
      o.grin = Math.max(o.grin, plateau(u, 0, 0.95, 0.15));
      const sh = clamp01((u - 0.86) / 0.5);
      o.vis += 0.08 * hump(u, 0.7, 0.92) - sh * sh;
      o.y += 90 * sh; o.tilt += 14 * sh * sh;   // floats up as it shrinks, so it shrinks toward its middle
      break;
    }
  }
}

/** Cartoon talking (no voice level given): a syllable every ~0.2 s, each with its own size, never a long silence
 *  while speaking (only a short breath now and then), so Max never looks idle mid-sentence. Deterministic in t. */
function hash01(i: number) { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }
function syllable(t: number) {
  const ph = t * 4.8 + 0.6 * Math.sin(t * 0.9);       // ~5 syllables a second, a little uneven
  const i = Math.floor(ph), u = ph - i;
  const pause = hash01(i * 7 + 3) < 0.07;             // a short breath (one syllable long), rarely
  const peak = pause ? 0.06 : 0.42 + 0.58 * hash01(i);
  return { i, u, peak, round: !pause && hash01(i * 13 + 5) > 0.78 };
}
function voiceAmp(t: number) {
  const s = syllable(t);
  return s.peak * Math.sin(Math.PI * s.u) ** 0.7;
}

function rng(seed: number) {
  let a = seed | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---------------------------------------------------------------- engine

const STEP = 1 / 120;
const GRAVITY = 2400;
const STAR = "M0 -15Q2.5 -2.5 15 0Q2.5 2.5 0 15Q-2.5 2.5 -15 0Q-2.5 -2.5 0 -15Z";
const QMARK = "M-13 -22C-13 -40 15 -40 15 -24C15 -12 1 -10 1 2";
const SPARK_COLORS = ["var(--max-sym)", "#FFB900", "var(--max-sym)", "#FFB900", "var(--max-sym)", "#FFB900", "var(--max-sym)", "#FFB900"];

interface EyeEls { g: SVGGElement; pill: SVGRectElement; arch: SVGPathElement; curve: SVGPathElement; lid: SVGRectElement; bow: SVGEllipseElement }
interface Timed { el: SVGElement; born: number }
interface Spark extends Timed { ang: number; d0: number; d1: number; size: number; spin: number; x: number; y: number }

class Engine {
  private q = <T extends Element>(name: string) => this.svg.querySelector(`[data-p="${name}"]`) as T;
  private qa = <T extends Element>(name: string) => [...this.svg.querySelectorAll(`[data-p="${name}"]`)] as T[];
  private attrCache = new WeakMap<Element, Record<string, string>>();

  private body: SVGGElement; private path: SVGPathElement; private shadow: SVGEllipseElement | null;
  private eyes: EyeEls[]; private fx: SVGGElement | null; private rings: Timed[]; private zs: Timed[];
  private sparks: Spark[];
  private mouth: { g: SVGGElement; path: SVGPathElement; clip: SVGPathElement; tongue: SVGEllipseElement } | null;
  private cheeks: SVGEllipseElement[];
  private fxEls: Record<string, SVGElement | null>;
  private burst: SVGLineElement[]; private dots: SVGCircleElement[];

  private bumps: Circle[];
  private bx: number[]; private by: number[]; private bvx: number[]; private bvy: number[];
  private bk: number[]; private pathDirty = false; private radii: number[] = [];

  private P: Record<PoseKey, Spring>;
  private state: MaxState = "idle";
  private t = 0; private stateT = -10;
  private air = 0; private vy = 0; private airborne = false;
  private jig = spring(0, 330, 0.24); private jigTarget = 0; private hopScale: number;
  private actions: { at: number; fn: () => void }[] = [];
  private breathPhase = 0; private swayPhase = 0;
  private sacYaw = spring(0, 420, 0.85); private sacPitch = spring(0, 420, 0.85); private sac = { y: 0, p: 0 };
  private nextSaccade = 1.2; private nextBlink = 2.2; private blinkStart = -10; private doubleBlink = false;
  private nextBeat = 0; private amp = spring(0, 520, 0.9); private softAmp = spring(0, 60, 1); private lvl = spring(0, 400, 0.9);
  private lastRing = -10; private ringIdx = 0; private zNext = 0; private zIdx = 0; private sparkIdx = 0;
  private prevTop = { x: 0, y: 0, vx: 0, vy: 0 };
  private rand = rng(7);
  private moves: Move[] = []; private off: Offsets = { ...NO_OFFSETS };
  private mShow = spring(0, 240, 0.55); private mOpen = spring(0, 900, 0.9); private mSmile = spring(0.3, 300, 0.8);
  private mRound = spring(0, 500, 0.8); private lastSyl = -1;
  private heardAt = -10; private lastNod = -10; private nextCurious = 3; private curious = 0;
  // listening styles: smoothed voice (ripple, cartoon lean-in), ripple phase, cartoon "ooh" / happy blink times
  private talk = spring(0, 40, 1); private ripPhase = 0; private oohAt = -10; private happyAt = -10; private nextHappy = 4;
  private ripDirty = false; private ripOn = false;
  // join / leave: gone = shrunk away after "bye" (until "hello" or a new state); appear springs him back in
  private gone = false; private appear = spring(1, 260, 0.5); private arms = { lx: 0, ly: 0, rx: 0, ry: 0 };
  private thinkK = -1; private thinkPulse = -10;

  // inputs
  level: number | undefined = undefined;
  listenStyle: ListenStyle | undefined = undefined;
  gaze: { x: number; y: number } | null = null;
  follow = false;
  reduced = false;
  onDark = false;
  private mouse = { yaw: 0, pitch: 0 };
  private hover = false;                   // pointer is over the character (lean toward it even without followCursor)
  private calm = false;                   // freeze/still: no random blinks or glances
  private entered = false;

  // loop
  private raf = 0; private last = 0; private acc = 0; private running = false; private destroyed = false;
  private visible = true; private onscreen = true; private io: IntersectionObserver | null = null;

  constructor(private svg: SVGSVGElement, private compact: boolean) {
    this.body = this.q("body"); this.path = this.q("path"); this.shadow = this.q("shadow");
    this.eyes = this.qa<SVGGElement>("eye").map((g) => ({
      g, pill: g.querySelector("[data-e=pill]")!, arch: g.querySelector("[data-e=arch]")!,
      curve: g.querySelector("[data-e=curve]")!, lid: g.querySelector("[data-e=lid]")!, bow: g.querySelector("[data-e=bow]")!,
    }));
    this.fx = this.q("fx");
    this.rings = this.qa<SVGElement>("ring").map((el) => ({ el, born: -10 }));
    this.zs = this.qa<SVGElement>("z").map((el) => ({ el, born: -10 }));
    this.sparks = this.qa<SVGElement>("spark").map((el) => ({ el, born: -10, ang: 0, d0: 0, d1: 0, size: 1, spin: 0, x: 0, y: 0 }));
    this.fxEls = Object.fromEntries(["ex", "q1", "q2", "b1", "b2", "b3", "sweat"].map((k) => [k, this.q(k)]));
    this.burst = this.qa("burst"); this.dots = this.qa("dot");
    const mg = this.q<SVGGElement>("mouth");
    this.mouth = mg ? { g: mg, path: this.q("mpath"), clip: this.q("mclip"), tongue: this.q("tongue") } : null;
    this.cheeks = this.qa("cheek");
    this.bumps = compact ? BUMPS_COMPACT : BUMPS_FULL;
    const n = this.bumps.length;
    this.bx = Array(n).fill(0); this.by = Array(n).fill(0); this.bvx = Array(n).fill(0); this.bvy = Array(n).fill(0);
    this.bk = [300, 260, 330, 280].slice(0, n);
    this.hopScale = compact ? 0.45 : 1;
    this.P = {} as Record<PoseKey, Spring>;
    for (const k of Object.keys(POSE0) as PoseKey[]) this.P[k] = spring(POSE0[k], SPRING_OF[k][0], SPRING_OF[k][1]);
    this.path.setAttribute("d", restPath(compact));
  }

  // ---------- public
  setState(name: MaxState) {
    if (name === this.state && this.entered) return;
    this.gone = false;   // after "bye", any new state brings Max back (he springs in)
    this.entered = true;
    this.enter(name);
  }
  setMouse(clientX: number, clientY: number) {
    const r = this.svg.getBoundingClientRect();
    const dx = (clientX - (r.left + r.width / 2)) / Math.max(40, r.width / 2);
    const dy = (clientY - (r.top + r.height / 2)) / Math.max(40, r.height / 2);
    this.mouse.yaw = Math.max(-0.65, Math.min(0.65, dx * 0.5));
    this.mouse.pitch = Math.max(-0.45, Math.min(0.45, -dy * 0.42));
  }
  /** Play an in-between move now (from outside: the meeting asks for a nod, a perk-up, ...). */
  play(kind: MoveKind) {
    if (kind === "hello" || kind === "bye") this.moves = this.moves.filter((m) => m.kind !== "hello" && m.kind !== "bye");
    if (kind === "hello" && this.gone) { this.gone = false; this.appear.v = 1; this.appear.vel = 0; }   // the pop-in starts from nothing
    if (kind === "stretch") {   // replaces the automatic wake-up (sleepy -> awake) and its hop when they arrive together
      const waking = this.moves.some((m) => m.kind === "wake" && this.t - m.t0 < 0.15);
      this.moves = this.moves.filter((m) => m.kind !== "wake" && m.kind !== "stretch");
      if (waking) { this.actions = []; this.jigTarget = 0; }
    }
    if (this.moves.length > 5) this.moves.shift();
    this.moves.push({ kind, t0: this.t });
  }
  hoverAt(clientX: number, clientY: number) { this.hover = true; this.setMouse(clientX, clientY); }
  hoverEnd() { this.hover = false; }
  /** Poke at a screen point (or the top of the head when no point is given, e.g. from the keyboard). */
  poke(clientX?: number, clientY?: number) {
    let x = 0, y = -200;
    const m = this.svg.getScreenCTM();
    if (clientX !== undefined && clientY !== undefined && m) {
      const p = new DOMPoint(clientX, clientY).matrixTransform(m.inverse());
      x = p.x; y = p.y;
    }
    if (this.moves.length > 3) this.moves.shift();
    this.moves.push({ kind: "poke", t0: this.t });
    if (this.reduced) return;
    // squash where poked: a dent in the nearest bumps, a push away from the finger, a squash that wobbles back
    const bx = x - this.P.shift.v, by = y + this.air;
    const side = Math.max(-1, Math.min(1, bx / 150));
    const top = clamp01((-by - 60) / 140);
    this.jig.vel -= 1.5 + 1.4 * top;
    this.P.lean.vel -= side * 120; this.P.shift.vel -= side * 70; this.P.tilt.vel -= side * 35;
    this.bumps.forEach((b, i) => {
      const dx = b.x + this.bx[i] - bx, dy = b.y + this.by[i] - by, d = Math.max(1, Math.hypot(dx, dy));
      const w = clamp01(1 - (d - b.r * 0.6) / 110);
      this.bvx[i] += (dx / d) * 520 * w; this.bvy[i] += (dy / d) * 520 * w;
    });
  }
  renderStill() { this.calm = true; this.render(); }
  freeze(state: MaxState, at: number, from?: MaxState) {
    this.calm = true;
    for (let t = 0; t < 0.4; t += STEP) this.step(STEP);        // settle in idle first
    if (from && from !== state) {                                // live in the "from" state for a while
      this.enter(from);
      for (let t = 0; t < 1.8; t += STEP) this.step(STEP);
    }
    this.enter(state);
    const steps = Math.round(at / STEP);
    for (let i = 0; i < steps; i++) this.step(STEP);
    this.render();
  }
  /** Studio: replay a script from a pre-roll to `t` (s) in fixed steps, then draw. Deterministic (seeded engine). */
  simulate(sc: MaxScript) {
    const pre = sc.preroll ?? 2;
    const first = sc.events.find((e) => e.state)?.state ?? "listening";
    this.setState(first);
    for (let i = 0, n = Math.round(pre / STEP); i < n; i++) { this.level = sc.level?.(-pre + i * STEP); this.step(STEP); }
    const evs = sc.events.filter((e) => e.at >= 0).sort((a, b) => a.at - b.at);
    let k = 0;
    const end = Math.min(sc.t, sc.until ?? Infinity);
    const n = Math.max(0, Math.round(end / STEP));
    for (let i = 0; i < n; i++) {
      const time = i * STEP;
      while (k < evs.length && evs[k].at <= time + 1e-9) {
        const e = evs[k++];
        if (e.state) this.setState(e.state);
        if (e.move) this.play(e.move);
      }
      this.level = sc.level?.(time);
      this.step(STEP);
    }
    this.render();
  }
  start() {
    this.running = true;
    document.addEventListener("visibilitychange", this.onVisibility);
    if ("IntersectionObserver" in window) {
      this.io = new IntersectionObserver((es) => { this.onscreen = es.some((e) => e.isIntersecting); this.kick(); });
      this.io.observe(this.svg);
    }
    this.render();
    this.kick();
  }
  destroy() {
    this.destroyed = true;
    cancelAnimationFrame(this.raf);
    this.io?.disconnect();
    document.removeEventListener("visibilitychange", this.onVisibility);
  }

  // ---------- loop
  private onVisibility = () => { this.visible = !document.hidden; this.kick(); };
  private kick() {
    const go = this.running && !this.destroyed && this.visible && this.onscreen;
    if (go && !this.raf) { this.last = 0; this.raf = requestAnimationFrame(this.frame); }
    if (!go && this.raf) { cancelAnimationFrame(this.raf); this.raf = 0; }
  }
  private frame = (now: number) => {
    this.raf = 0;
    const dt = this.last ? Math.min(0.05, (now - this.last) / 1000) : 1 / 60;
    this.last = now;
    this.acc += dt;
    while (this.acc >= STEP) { this.step(STEP); this.acc -= STEP; }
    this.render();
    this.kick();
  };

  // ---------- behaviour
  private at(delay: number, fn: () => void) { this.actions.push({ at: this.t + delay, fn }); }

  /** Anticipation crouch, launch, flight under gravity; landing squash comes from the physics. Returns landing delay. */
  private hop(v0: number, crouch: number, delay = 0, onLaunch?: () => void) {
    if (this.reduced) return delay;
    const v = v0 * this.hopScale, h = v0 / 560;
    this.at(delay, () => { this.jigTarget = -0.14 * h; });
    this.at(delay + crouch, () => {
      this.jigTarget = 0;
      this.vy = v; this.airborne = true;
      this.jig.vel += 2.6 * h;
      onLaunch?.();
    });
    return delay + crouch + (2 * v) / GRAVITY;
  }

  private celebrateBurst() {
    if (this.compact) return;
    for (let i = 0; i < 6; i++) {
      const s = this.sparks[this.sparkIdx++ % this.sparks.length];
      s.born = this.t; s.x = 0; s.y = -150;
      s.ang = (-158 + i * 27 + (this.rand() - 0.5) * 12) * (Math.PI / 180);
      s.d0 = 110; s.d1 = 150 + this.rand() * 30; s.size = 0.7 + this.rand() * 0.5; s.spin = this.rand() < 0.5 ? -1 : 1;
    }
  }
  private winkSparkle() {
    if (this.compact) return;
    [[118, -168, 1], [146, -136, 0.6]].forEach(([x, y, size], i) => {
      const s = this.sparks[this.sparkIdx++ % this.sparks.length];
      s.born = this.t + i * 0.1; s.x = x; s.y = y; s.ang = 0; s.d0 = 0; s.d1 = 0; s.size = size; s.spin = 1;
    });
  }

  private enter(name: MaxState) {
    const prev = this.state;
    this.state = name;
    this.stateT = this.t;
    this.actions = [];
    this.jigTarget = 0;
    this.nextBeat = this.t + (name === "idle" ? 8 + this.rand() * 5 : 3.4);
    if (this.reduced) return;
    // anticipation: wind up against the coming lean/shift, the springs then overshoot a little (follow-through)
    const tgt = { ...POSE0, ...STATE_POSE[name] };
    this.P.lean.vel -= (tgt.lean - this.P.lean.v) * 5;
    this.P.shift.vel -= (tgt.shift - this.P.shift.v) * 5;
    this.P.tilt.vel -= (tgt.tilt - this.P.tilt.v) * 3;
    if (prev === name) return;
    switch (name) {
      case "happy": this.hop(470, 0.14); break;
      case "celebrate": {
        const land = this.hop(560, 0.13, 0, () => this.celebrateBurst());
        this.hop(470, 0.08, land, () => this.celebrateBurst());
        break;
      }
      case "surprised": this.hop(380, 0.05); break;
      case "wink": this.hop(250, 0.07, 0, () => this.winkSparkle()); break;
      case "listening": this.jig.vel += 1.4; break;
      case "sorry": this.jig.vel -= 1.6; break;
      case "confused": this.P.tilt.vel -= 30; break;
      case "lookUp": this.jig.vel += 1.2; break;
      case "lookDown": this.jig.vel -= 1.0; break;
      case "sleepy": this.zNext = this.t + 1.9; this.at(1.15, () => { this.jig.vel += 1.3; }); break;   // the "catch myself" jolt
      default: this.jig.vel += 0.6;
    }
    // in-between move for this pair of states (layered on top; the old move, if any, finishes on its own)
    let move = moveFor(prev, name);
    if (move === "wake" && this.moves.some((m) => m.kind === "stretch")) move = null;   // a stretch is already waking him up
    if (!move) return;
    if (this.moves.length > 3) this.moves.shift();
    this.moves.push({ kind: move, t0: this.t });
    if (move === "wake") {
      this.P.closed.vel -= 10;                  // eyes pop open fast
      this.P.wide.vel += 4;
      if (!["happy", "celebrate", "surprised", "wink"].includes(name)) this.hop(300, 0.06);
    }
    if (move === "recover") this.at(0.42, () => { this.blinkStart = this.t; });
    if (move === "nod") this.jig.vel -= 0.5;
  }

  private beat() {
    switch (this.state) {
      case "idle": {   // a small wiggle now and then
        const dir = this.rand() < 0.5 ? -1 : 1;
        this.at(0, () => { this.P.lean.vel += 70 * dir; this.jig.vel += 0.9; });
        this.at(0.14, () => { this.P.lean.vel -= 120 * dir; });
        this.at(0.3, () => { this.P.lean.vel += 70 * dir; });
        this.nextBeat = this.t + 10 + this.rand() * 4;
        return;
      }
      case "happy": this.hop(340, 0.1); this.nextBeat = this.t + 3.4; return;
      case "celebrate": {
        const land = this.hop(560, 0.13, 0, () => this.celebrateBurst());
        this.hop(470, 0.08, land, () => this.celebrateBurst());
        this.nextBeat = this.t + 3.8;
        return;
      }
      case "wink": this.winkSparkle(); this.nextBeat = this.t + 2.8; return;
      default: this.nextBeat = this.t + 1e9;
    }
  }

  private targets(): Pose {
    const p: Pose = { ...POSE0, ...STATE_POSE[this.state] };
    const st = this.t - this.stateT, t = this.t;
    if (this.state === "surprised") {
      const ph = st < 0.05 ? 0 : st < 0.24 ? 1 : 2;     // squeeze, pop, settle
      p.wide = [0.6, 1.7, 1.32][ph];
      p.wideX = [1.18, 1.22, 1.1][ph];
    }
    if (this.state === "confused") p.yaw = 0.22 * Math.sin(t * 1.2);
    if (this.state === "thinking") {   // eyes up and to the side; after 2.5 s he looks to the other side now and then
      const k = st > 2.5 ? Math.floor((st - 2.5) / 2.2) : -1, side = k >= 0 && k % 2 === 0 ? -1 : 1;
      p.yaw = side * 0.44 + 0.06 * Math.sin(t * 0.8);
      p.tilt += side * 4;
      if (k >= 0) p.open = 0.72;
    }
    if (this.state === "sleepy") {     // falling asleep: heavy lids, a droop, one "catch myself" jolt, then the eyes close
      const heavy = smooth(st / 1.1), jolt = hump(st, 1.1, 1.6), asleep = smooth((st - 1.5) / 0.5);
      p.lid = (0.3 + 0.6 * heavy) * (1 - 0.8 * jolt);
      p.closed = asleep;
      p.pitch = -0.04 - 0.16 * heavy + 0.22 * jolt - 0.04 * asleep;
      p.sq = -0.03 - 0.06 * heavy + 0.05 * jolt - 0.03 * asleep;
      p.tilt = 2 + 5 * heavy - 4 * jolt + 2 * asleep;
      p.wide = 1 + 0.15 * jolt;
    }
    if (this.state === "speaking") {
      const a = Math.max(0, this.amp.v);
      p.pitch += 0.05 * a - 0.02;                       // the head bobs with the words
      p.wide -= Math.max(0, a - 0.7) * 0.35;            // a little squint on loud beats
      p.tilt += 2.2 * Math.sin(t * 1.9);                // a casual rock while talking
    }
    const ls = this.state === "listening" ? this.listenStyle ?? "ripple" : undefined;
    if (this.state === "listening") {
      const L = clamp01(this.lvl.v);
      if (ls === "attentive") {                  // a good listener: turned to the speaker, small head tilts, nods
        p.wide = 1.04; p.scale = 1.02; p.pitch += 0.06; p.breath = 0.02; p.swayLean = 0.6;
        p.tilt = 2 + 8 * this.curious;
        if (this.gaze) { p.yaw += this.gaze.x * 0.15; p.lean += this.gaze.x * 6; p.shift += this.gaze.x * 8; }
      } else if (ls === "ripple") {                     // calm face; the outline does the reacting
        p.wide = 1; p.scale = 1; p.sq = 0.02; p.tilt = 0; p.pitch += 0.04; p.swayLean = 0.5;
      } else if (ls === "cartoon") {                    // big playful reactions to the voice
        const T = clamp01(this.talk.v), pause = t - this.heardAt;
        const hmm = this.heardAt > 0 && T < 0.25 ? smooth((pause - 0.7) / 0.3) * (1 - smooth((pause - 3.2) / 0.4)) : 0;
        p.scale += 0.09 * T; p.sq += 0.04 * T; p.pitch += 0.08 + 0.1 * T;
        p.wide += 0.75 * clamp01((L - 0.4) / 0.45) + 0.1 * T;
        p.wideX = 1 + 0.12 * clamp01((L - 0.5) / 0.4);
        p.open *= 1 - 0.6 * hmm; p.wideX += 0.3 * hmm; p.lTilt = 9 * hmm; p.rTilt = -9 * hmm;
        p.tilt += 12 * hmm; p.yaw += 0.12 * hmm; p.pitch += 0.12 * hmm;
        p.happy = Math.max(p.happy, hump(t - this.happyAt, 0, 0.5));
        if (this.gaze) p.lean += this.gaze.x * 10;    // leans in hard toward the speaker
      } else {                                          // still: only breathing and blinks
        p.tilt = 0; p.breath = 0.034; p.swayLean = 0; p.swayTilt = 0; p.sq = 0; p.scale = 1; p.wide = 1; p.pitch = 0;
      }
    }
    if (this.gaze && !this.follow && ls !== "still") {  // turns to the person talking: eyes, head and body
      p.yaw += this.gaze.x * 0.55; p.pitch += this.gaze.y * 0.28;
      p.lean += this.gaze.x * 12; p.shift += this.gaze.x * 18;
    }
    if (this.follow) {
      p.yaw = this.mouse.yaw; p.pitch = this.mouse.pitch;
      p.lean += this.mouse.yaw * 9; p.shift += this.mouse.yaw * 8;
    } else if (this.hover) {   // gentler than followCursor: Max notices you, keeps its own pose
      p.yaw += this.mouse.yaw * 0.7; p.pitch += this.mouse.pitch * 0.6;
      p.lean += this.mouse.yaw * 6; p.shift += this.mouse.yaw * 5;
    } else {
      p.lean += this.sacYaw.v * 10; p.shift += this.sacYaw.v * 8;
    }
    if (this.reduced) {
      p.lean = 0; p.tilt = 0; p.shift = 0; p.swayLean = 0; p.swayTilt = 0;
      p.sq *= 0.5; p.scale = 1 + (p.scale - 1) * 0.5; p.breath *= 0.7;
    }
    return p;
  }

  private step(dt: number) {
    this.t += dt;
    const t = this.t;
    if (this.actions.length) {
      const due = this.actions.filter((a) => a.at <= t);
      if (due.length) { this.actions = this.actions.filter((a) => a.at > t); due.forEach((a) => a.fn()); }
    }
    if (t >= this.nextBeat && !(this.calm && this.state === "idle")) this.beat();

    // inputs
    stepSpring(this.lvl, this.state === "listening" || this.state === "speaking" ? clamp01(this.level ?? 0) : 0, dt);
    const speakSrc = this.state === "speaking" ? (this.level === undefined ? voiceAmp(t) : clamp01(this.level)) : 0;
    stepSpring(this.amp, speakSrc, dt);
    stepSpring(this.softAmp, speakSrc, dt);
    let round = 0;
    if (this.state === "speaking") {
      if (this.level === undefined) {
        const s = syllable(t);
        round = s.round ? 1 : 0;
        if (s.i !== this.lastSyl) {                       // a new syllable: loud ones give a small bounce
          this.lastSyl = s.i;
          if (!this.reduced && s.peak > 0.72) this.jig.vel += 0.55 * s.peak;
        }
      } else round = this.level > 0.85 ? 1 : 0;
    }
    const ooh = this.state === "listening" && this.listenStyle === "cartoon" && !this.reduced ? plateau(t - this.oohAt, 0, 0.5, 0.08) : 0;
    if (ooh > 0) round = 1;
    if (this.state === "sleepy" || this.off.yawn > 0.05) round = 1;
    stepSpring(this.mRound, round, dt);

    const ls = this.state === "listening" ? this.listenStyle ?? "ripple" : undefined;
    const lvIn = this.state === "listening" && ls !== "still" ? clamp01(this.level ?? 0) : 0;
    stepSpring(this.talk, lvIn > 0.12 ? Math.min(1, 0.4 + lvIn) : 0, dt);
    if (ls === "ripple") this.ripPhase += dt * (2.2 + 4 * clamp01(this.lvl.v)) * Math.PI;   // faster with a louder voice
    if (ls === "ripple" || this.ripOn) this.ripDirty = true;   // one more redraw after it stops, back to the rest shape
    this.ripOn = ls === "ripple";
    if (this.state === "listening" && ls !== "still") {
      const lv = this.level ?? 0;
      if (lv > 0.4) this.heardAt = t;
      const pause = t - this.heardAt;
      if (ls !== "ripple" && lv < 0.06 && pause > 0.18 && pause < 0.5 && t - this.lastNod > 1.6) { this.play("nod"); this.lastNod = t; if (!this.reduced) this.jig.vel -= 1.1; }
      if (ls === "attentive") {
        if (t > this.nextCurious) {
          this.curious = this.curious !== 0 ? 0 : this.rand() < 0.5 ? -1 : 1;
          this.nextCurious = t + (this.curious ? 1.6 : 3) + this.rand() * 3;
        }
      } else this.curious = 0;
      if (ls === "cartoon") {
        if (lv > 0.8 && t - this.oohAt > 0.5) this.oohAt = t;           // a strong peak: "ooh"
        if (t > this.nextHappy) {                                         // an occasional happy blink
          this.happyAt = t; this.nextHappy = t + 4 + this.rand() * 3;
          if (!this.reduced) this.jig.vel += 0.8;
        }
      }
    } else this.curious = 0;
    if (this.state === "thinking") {   // each look to the other side: a small bounce and the thought bubble pulses
      const st = t - this.stateT, k = st > 2.5 ? Math.floor((st - 2.5) / 2.2) : -1;
      if (k !== this.thinkK && k >= 0) { this.thinkPulse = t; if (!this.reduced) this.jig.vel += 0.9; }
      this.thinkK = k;
    } else this.thinkK = -1;

    // glances
    const glancing = !this.calm && !this.follow && !this.hover && !this.gaze && ls !== "still" &&
      (this.state === "idle" || this.state === "speaking" || this.state === "listening");
    if (glancing && t > this.nextSaccade) {
      const back = this.rand() < 0.4;
      const range = this.state === "listening" ? 0.15 : 0.3;
      this.sac = back ? { y: 0, p: 0 } : { y: (this.rand() * 2 - 1) * range, p: (this.rand() * 2 - 1) * 0.12 };
      this.nextSaccade = t + 2 + this.rand() * 3;
    }
    if (!glancing) this.sac = { y: 0, p: 0 };
    stepSpring(this.sacYaw, this.sac.y, dt);
    stepSpring(this.sacPitch, this.sac.p, dt);

    // blinks every 3-6 s, sometimes double
    const canBlink = !this.calm && !["happy", "celebrate", "sleepy", "wink"].includes(this.state);
    if (canBlink && t > this.nextBlink) {
      this.blinkStart = t;
      this.doubleBlink = this.rand() < 0.18;
      this.nextBlink = t + 3 + this.rand() * 3;
    }
    if (this.doubleBlink && t - this.blinkStart > 0.26) { this.blinkStart = t; this.doubleBlink = false; }

    // pose springs
    const tgt = this.targets();
    for (const k in this.P) stepSpring(this.P[k as PoseKey], tgt[k as PoseKey], dt);
    this.breathPhase += Math.PI * 2 * this.P.breathRate.v * dt;
    this.swayPhase += Math.PI * 2 * this.P.swayRate.v * dt;

    // jumping
    if (this.airborne) {
      this.vy -= GRAVITY * dt;
      this.air += this.vy * dt;
      if (this.air <= 0) {
        this.jig.vel -= Math.min(3.4, Math.abs(this.vy) * 0.0062);   // landing squash
        this.air = 0; this.vy = 0; this.airborne = false;
      }
    }
    stepSpring(this.jig, this.jigTarget, dt);

    // in-between moves and pokes: sum their offsets, drop the finished ones
    if (this.moves.length) {
      if (this.moves.some((m) => m.kind === "bye" && t - m.t0 >= MOVE_LEN.bye)) { this.gone = true; this.appear.v = 0; this.appear.vel = 0; }
      this.moves = this.moves.filter((m) => t - m.t0 < MOVE_LEN[m.kind]);
    }
    stepSpring(this.appear, this.gone ? 0 : 1, dt);
    const O: Offsets = { ...NO_OFFSETS };
    for (const m of this.moves) addMove(O, m.kind, t - m.t0, this.reduced);
    this.off = O;

    // mouth: while speaking, briefly when happy/celebrating (and in the air), and when giggling after a poke
    if (!this.compact) {
      const s = this.state, st = t - this.stateT;
      let show = 0, open = 0, smile = 0.25;
      if (s === "speaking") { show = 1; open = this.reduced ? 0.1 + 0.6 * this.softAmp.v : 0.12 + this.amp.v * 1.05; }
      else if ((s === "happy" || s === "celebrate") && (st < 1.5 || this.airborne)) {
        show = 1; open = this.airborne ? 0.75 : 0.5; smile = 1;
      }
      if (O.giggle > 0 && !this.reduced) {
        show = Math.max(show, O.giggle);
        open = Math.max(open, O.giggle * (0.3 + 0.45 * Math.sin(2 * Math.PI * 4.5 * t) ** 2));
        smile = Math.max(smile, O.giggle);
      }
      if (ooh > 0) { show = Math.max(show, ooh); open = Math.max(open, 0.62 * ooh); smile = 0; }
      if (O.grin > 0) { show = Math.max(show, O.grin); open = Math.max(open, 0.35 * O.grin); smile = Math.max(smile, O.grin); }
      if (O.yawn > 0) { show = Math.max(show, O.yawn); open = Math.max(open, 1.05 * O.yawn); smile = 0; }
      if (s === "sleepy" && !this.reduced) {   // asleep: a small round mouth that breathes
        const z = smooth((st - 1.9) / 0.6);
        show = Math.max(show, 0.75 * z); open = Math.max(open, z * (0.12 + 0.16 * (0.5 + 0.5 * Math.sin(this.breathPhase)))); smile = 0;
      }
      if (O.hush > 0) { open *= 1 - O.hush; show = Math.max(show, 0.85 * O.hush); smile = 0; this.mOpen.v *= 1 - 0.3 * O.hush; }
      stepSpring(this.mShow, show, dt); stepSpring(this.mOpen, open, dt); stepSpring(this.mSmile, smile, dt);
    }

    // secondary motion: bumps lag behind the top of the body, then jiggle back (too small to see in compact icons)
    if (!this.reduced && !this.compact) {
      const lean = (this.P.lean.v * Math.PI) / 180, tilt = ((this.P.tilt.v + O.tilt) * Math.PI) / 180;
      const topX = this.P.shift.v + O.x + 150 * (Math.tan(lean) + Math.sin(tilt));
      const topY = this.air + O.y + 150 * (this.jig.v + this.P.sq.v + O.sq + this.amp.v * 0.09);
      const vx = (topX - this.prevTop.x) / dt, vyTop = (topY - this.prevTop.y) / dt;
      const ax = (vx - this.prevTop.vx) / dt, ay = (vyTop - this.prevTop.vy) / dt;
      this.prevTop = { x: topX, y: topY, vx, vy: vyTop };
      const C = 0.0016;
      for (let i = 0; i < this.bumps.length; i++) {
        const w = 0.8 + 0.4 * ((this.bumps[i].r - 40) / 26) + (i % 2) * 0.15;
        const k = this.bk[i], c = 2 * 0.2 * Math.sqrt(k);
        this.bvx[i] += (-k * this.bx[i] - c * this.bvx[i] - ax * C * w * 60) * dt;
        this.bvy[i] += (-k * this.by[i] - c * this.bvy[i] + ay * C * w * 60) * dt;
        this.bx[i] = Math.max(-12, Math.min(12, this.bx[i] + this.bvx[i] * dt));
        this.by[i] = Math.max(-12, Math.min(12, this.by[i] + this.bvy[i] * dt));
      }
      this.pathDirty = true;
    }
    // arms: an outer bump lifted up and out (stretch, wave); the right one swings side to side when waving
    const A = this.arms, armsBefore = A.lx || A.ly || A.rx || A.ry;
    // the right arm turns round a shoulder point inside the body, so it never comes loose from the cloud
    const th = -0.85 + 0.6 * O.wave;
    A.lx = -14 * O.armL; A.ly = -54 * O.armL;
    A.rx = O.armR * (90 + 50 * Math.cos(th) - 110); A.ry = O.armR * (-122 + 50 * Math.sin(th) + 110);
    if (!this.compact && (armsBefore || A.lx || A.ly || A.rx || A.ry)) this.pathDirty = true;

    // speaking rings, sleepy z's
    if (this.state === "speaking" && !this.reduced && this.amp.v > 0.35 && t - this.lastRing > 0.5) {
      const r = this.rings[this.ringIdx++ % Math.max(1, this.rings.length)];
      if (r) r.born = t;
      this.lastRing = t;
    }
    if (this.state === "sleepy" && t > this.zNext && this.zs.length) {
      this.zs[this.zIdx++ % this.zs.length].born = t;
      this.zNext = t + 0.9;
    }
  }

  // ---------- drawing
  private set(el: Element | null, name: string, v: string) {
    if (!el) return;
    let c = this.attrCache.get(el);
    if (!c) { c = {}; this.attrCache.set(el, c); }
    if (c[name] !== v) { c[name] = v; el.setAttribute(name, v); }
  }
  private op(el: Element | null, o: number) { this.set(el, "opacity", clamp01(o).toFixed(3)); }
  private tf(el: Element | null, x: number, y: number, s: number, r = 0) {
    this.set(el, "transform", `translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${r.toFixed(2)}) scale(${Math.max(0.0001, s).toFixed(4)})`);
  }

  private render() {
    const P = this.P, t = this.t, st = t - this.stateT;
    // voice-driven body motion (stretch, rock, eye bounce) is off in reduced motion; only the mouth follows the voice
    const a = this.reduced ? 0 : Math.max(0, this.amp.v), L = this.reduced ? 0 : clamp01(this.lvl.v);

    // body shape
    const ls = this.state === "listening" ? this.listenStyle ?? "ripple" : undefined;
    const ripAmp = ls === "ripple" && !this.compact ? (this.reduced ? 4 : 1) * (0.6 * clamp01(this.talk.v) + clamp01(this.lvl.v)) * (this.reduced ? 1 : 9) : 0;
    if (this.pathDirty || this.ripDirty) {
      const A = this.arms, n = this.bumps.length;
      const ox = this.bx.map((v, i) => v + (i === 0 ? A.lx : i === n - 1 ? A.rx : 0));
      const oy = this.by.map((v, i) => v + (i === 0 ? A.ly : i === n - 1 ? A.ry : 0));
      const moving = ox.some((v, i) => Math.abs(v) > 0.04 || Math.abs(oy[i]) > 0.04);
      const ripple = ripAmp > 0.05 ? { amp: ripAmp, phase: this.ripPhase } : undefined;
      const kBase = SMOOTH_BASE + 0.75 * Math.max(Math.hypot(A.lx, A.ly), Math.hypot(A.rx, A.ry));
      if (moving || ripple) this.set(this.path, "d", cloudPath(this.bumps, ox, oy, this.radii, ripple, kBase));
      else this.set(this.path, "d", restPath(this.compact));
      this.pathDirty = false; this.ripDirty = false;
    }

    // squash & stretch (keeps area), lean, tilt
    const airStretch = Math.min(0.13, Math.abs(this.vy) / 4200);
    const listenPulse = ls === "cartoon" ? L * 0.1 : 0;
    const O = this.off;
    const breath = P.breath.v * Math.sin(this.breathPhase);
    const sq = Math.max(-0.3, Math.min(0.42, P.sq.v + this.jig.v + breath + a * 0.09 + airStretch + listenPulse + O.sq));
    const yaw = P.yaw.v + (this.follow ? 0 : this.sacYaw.v) + O.yaw;
    const sy = 1 + sq;
    const sx = (1 / sy) * (1 - Math.abs(yaw) * 0.03);
    const S = Math.max(0, (P.scale.v + O.scale) * (1 + O.vis) * this.appear.v);   // vis / appear: join and leave
    const lift = this.air + O.y;
    const lean = P.lean.v + P.swayLean.v * Math.sin(this.swayPhase);
    const tilt = P.tilt.v + P.swayTilt.v * Math.sin(this.swayPhase) + (this.state === "speaking" ? a * 1.5 : 0) + O.tilt;
    const shift = P.shift.v + O.x;
    this.set(this.body, "transform",
      `translate(${shift.toFixed(2)} ${(-lift).toFixed(2)}) rotate(${tilt.toFixed(2)}) skewX(${(-lean).toFixed(2)}) scale(${(sx * S).toFixed(4)} ${(sy * S).toFixed(4)})`);

    // ground shadow: smaller and lighter when high up, wider when squashed
    if (this.shadow) {
      this.set(this.shadow, "transform", `translate(${(shift * 0.9).toFixed(2)} 0) scale(${(sx * S * (1 - lift / 330)).toFixed(4)} 1)`);
      this.op(this.shadow, (this.onDark ? 0.42 : 0.13) * (1 - lift / 240));
    }

    // eyes on an imaginary sphere
    const pitch = P.pitch.v + (this.follow ? 0 : this.sacPitch.v) + a * 0.04 + O.pitch;
    const bp = (t - this.blinkStart) / 0.16;
    const blink = bp >= 0 && bp < 1 ? 1 - 0.92 * Math.sin(bp * Math.PI) : 1;
    const eyeK = this.compact ? 1.32 : 1;
    const baseYaw = this.compact ? 0.36 : 0.31;
    const EW = 32 * eyeK, EH = 61 * eyeK;
    [-1, 1].forEach((side, i) => {
      const e = this.eyes[i];
      if (!e) return;
      const isL = side < 0;
      const ey = yaw + side * baseYaw;
      const px = SPHERE_R * Math.sin(ey) * Math.cos(pitch);
      const py = FACE_Y - SPHERE_R * Math.sin(pitch) + (this.compact ? 4 : 0);
      const fxs = Math.max(0.25, Math.cos(ey)), fys = Math.max(0.25, Math.cos(pitch));
      const scale = isL ? P.lScale.v : P.rScale.v;
      const open = Math.max(0, P.open.v * (isL ? P.lOpen.v : P.rOpen.v) * blink * (1 + O.open));
      const tiltE = isL ? P.lTilt.v : P.rTilt.v;
      const happy = clamp01(P.happy.v + (isL ? P.lHappy.v : P.rHappy.v) + O.happy);
      const closed = clamp01(P.closed.v);
      const hide = Math.max(happy, closed);
      const w = EW * P.wideX.v * scale;
      const h = Math.max(3, EH * (P.wide.v + O.wide) * open * scale * (1 + a * 0.1) * (1 - hide * 0.75));
      this.set(e.pill, "x", (-w / 2).toFixed(2));
      this.set(e.pill, "y", (-h / 2).toFixed(2));
      this.set(e.pill, "width", w.toFixed(2));
      this.set(e.pill, "height", h.toFixed(2));
      this.set(e.pill, "rx", (Math.min(w, h) / 2).toFixed(2));
      // short cross-fade window, so pill and curve are never both half see-through for long
      const xf = (v: number) => smooth((v - 0.35) / 0.45);
      this.op(e.pill, 1 - xf(hide));

      const aw = EW * 1.3 * scale, ah = 15 * scale * eyeK;
      this.set(e.arch, "d", `M${(-aw / 2).toFixed(1)} ${(ah * 0.55).toFixed(1)}Q0 ${(-ah * 1.35).toFixed(1)} ${(aw / 2).toFixed(1)} ${(ah * 0.55).toFixed(1)}`);
      this.set(e.arch, "stroke-width", (EW * 0.42 * scale).toFixed(2));
      this.op(e.arch, xf(happy));
      const cw = EW * 1.4, ch = 12 * eyeK;
      this.set(e.curve, "d", `M${(-cw / 2).toFixed(1)} ${(-ch * 0.4).toFixed(1)}Q0 ${(ch * 1.1).toFixed(1)} ${(cw / 2).toFixed(1)} ${(-ch * 0.4).toFixed(1)}`);
      this.set(e.curve, "stroke-width", (EW * 0.38).toFixed(2));
      this.op(e.curve, xf(closed) * (1 - xf(happy)));

      // eyelid in body colour: droops for "sorry", flattens for "squint"
      const lid = clamp01(P.lid.v) * (1 - hide);
      this.set(e.lid, "x", (-w * 1.1).toFixed(2));
      this.set(e.lid, "width", (w * 2.2).toFixed(2));
      this.set(e.lid, "y", (-h / 2 - 16).toFixed(2));
      this.set(e.lid, "height", (16 + lid * h).toFixed(2));
      this.set(e.lid, "transform", `rotate(${(P.lidAngle.v * (isL ? -1 : 1)).toFixed(2)} 0 ${(-h / 2 + lid * h).toFixed(2)})`);
      this.op(e.lid, lid > 0.01 ? 1 : 0);
      // content (settle): a soft lower lid rises, so the eye reads as a relaxed smiling crescent
      const cont = clamp01(O.content) * (1 - hide), ry = h * 0.6;
      this.set(e.bow, "cy", (h / 2 + ry - cont * h * 0.45).toFixed(2));
      this.set(e.bow, "rx", (w * 1.05).toFixed(2));
      this.set(e.bow, "ry", ry.toFixed(2));
      this.op(e.bow, cont > 0.01 ? 1 : 0);

      this.set(e.g, "transform", `translate(${px.toFixed(2)} ${py.toFixed(2)}) scale(${fxs.toFixed(4)} ${fys.toFixed(4)}) rotate(${tiltE.toFixed(2)})`);
    });

    this.renderMouth(yaw, pitch);
    if (this.compact || !this.fx) return;

    // speaking rings
    this.rings.forEach((r) => {
      const age = t - r.born;
      if (age < 0 || age > 1.3) { this.op(r.el, 0); return; }
      const p = age / 1.3;
      this.set(r.el, "cx", shift.toFixed(1));
      this.set(r.el, "cy", (-108 - this.air).toFixed(1));
      this.set(r.el, "rx", (150 + p * 60).toFixed(1));
      this.set(r.el, "ry", (116 + p * 50).toFixed(1));
      this.op(r.el, 0.55 * (1 - p) * (1 - p * 0.3));
    });

    // symbols ride on the top of the body
    const leanR = (lean * Math.PI) / 180, tiltR = (tilt * Math.PI) / 180;
    const fxX = shift + 200 * (Math.tan(leanR) + Math.sin(tiltR)) * 0.8;
    const fxY = -lift - BODY_H * (sy * S - 1);
    this.set(this.fx, "transform", `translate(${fxX.toFixed(2)} ${fxY.toFixed(2)})`);
    this.op(this.fx, clamp01((1 + O.vis) * this.appear.v * 1.5));   // symbols leave with Max
    this.renderFx(t, st);
  }

  /** Soft "D" mouth on the face sphere below the eyes, plus two cheeks that squish up as it opens. */
  private renderMouth(yaw: number, pitch: number) {
    const M = this.mouth;
    if (!M) return;
    const show = this.mShow.v;
    if (show < 0.01) {
      this.op(M.g, 0);
      this.cheeks.forEach((c) => this.op(c, 0));
      return;
    }
    const o = clamp01(this.mOpen.v), sm = clamp01(this.mSmile.v);
    const mp = pitch - 0.45;
    const mx = SPHERE_R * Math.sin(yaw) * Math.cos(mp), my = FACE_Y - SPHERE_R * Math.sin(mp);
    const fxs = Math.max(0.3, Math.cos(yaw)), fys = Math.max(0.3, Math.cos(mp));
    const r = clamp01(this.mRound.v) * o;      // "O": narrower, rounder, corners down
    const w = 38 + sm * 10 - o * 6 - r * 16;   // a little narrower as it opens
    const c = (2 + sm * 5) * (1 - r);          // corners lift with the smile
    const depth = 6 + o * 27 + sm * 3 + r * 4;
    const k = (depth + 0.25 * c) / 0.75;      // cubic control depth that gives `depth` at the middle
    const f = (v: number) => v.toFixed(1);
    const d = `M${f(-w / 2)} ${f(-c)}Q0 ${f(c * 0.6)} ${f(w / 2)} ${f(-c)}C${f(w * 0.46)} ${f(k)} ${f(-w * 0.46)} ${f(k)} ${f(-w / 2)} ${f(-c)}Z`;
    this.set(M.path, "d", d);
    this.set(M.clip, "d", d);
    this.set(M.tongue, "cy", f(depth * 0.9));
    this.set(M.tongue, "rx", f(w * 0.3));
    this.set(M.tongue, "ry", f(depth * 0.36));
    this.op(M.tongue, clamp01((depth - 11) / 8));
    const sc = Math.max(0.0001, show) * (1 + 0.6 * clamp01(this.off.yawn));   // a yawn is a big "O"
    this.set(M.g, "transform", `translate(${mx.toFixed(2)} ${my.toFixed(2)}) scale(${(fxs * sc).toFixed(4)} ${(fys * sc).toFixed(4)})`);
    this.op(M.g, show * 2.5);

    const cp = pitch - 0.36;
    this.cheeks.forEach((el, i) => {
      const cy = yaw + (i ? 1 : -1) * 0.66;
      const x = SPHERE_R * Math.sin(cy) * Math.cos(cp), y = FACE_Y - SPHERE_R * Math.sin(cp) - 3.5 * o - 2 * sm;
      const s = Math.max(0.0001, Math.min(1.1, show));
      const sxC = s * Math.max(0.2, Math.cos(cy)) * (1 + 0.14 * o), syC = s * (1 - 0.24 * o);
      this.set(el, "transform", `translate(${x.toFixed(2)} ${y.toFixed(2)}) scale(${sxC.toFixed(4)} ${syC.toFixed(4)})`);
      this.op(el, clamp01(show) * 0.9);
    });
  }

  private renderFx(t: number, st: number) {
    const F = this.fxEls, s = this.state, still = this.reduced;
    // "!" pops with a wobble and burst lines
    const EX = [140, -236];
    const EX_AT = 0.15;   // "!" starts just before the startle flinch peaks (~0.19 s), so the pop lands on it
    if (s === "surprised") {
      const o = 1 - clamp01((st - 2.2) / 0.4);
      const sc = (still ? 1 : easeOutBack((st - EX_AT) / 0.16)) * (0.6 + 0.4 * o);
      const wob = still ? 0 : 12 * Math.sin(st * 20) * Math.exp(-st * 3.5);
      this.tf(F.ex, EX[0], EX[1], sc, wob); this.op(F.ex, still || st > EX_AT ? o : 0);
    } else this.op(F.ex, 0);
    const angles = [-160, -126, -54, -20];
    const perk = this.moves.find((m) => m.kind === "perk");
    const pa = perk && !still ? t - perk.t0 - 0.08 : -1;      // "heard you": pop lines round the head as he pops up
    this.burst.forEach((ln, i) => {
      if (s !== "surprised" && pa >= 0 && pa < 0.45) {
        const p = pa / 0.45, an = ([-150, -112, -68, -30][i] * Math.PI) / 180;
        const r1 = 142 + p * 40, r2 = r1 + 26 * (1 - p) + 4;
        this.set(ln, "x1", (Math.cos(an) * r1).toFixed(1)); this.set(ln, "y1", (-110 + Math.sin(an) * r1).toFixed(1));
        this.set(ln, "x2", (Math.cos(an) * r2).toFixed(1)); this.set(ln, "y2", (-110 + Math.sin(an) * r2).toFixed(1));
        this.op(ln, 1 - p * p);
      } else if (s === "surprised" && !still && st > EX_AT && st < EX_AT + 0.6) {
        const p = (st - EX_AT) / 0.6, an = (angles[i] * Math.PI) / 180;
        const r1 = 40 + p * 24, r2 = r1 + 16 * (1 - p) + 3;
        this.set(ln, "x1", (EX[0] + Math.cos(an) * r1).toFixed(1)); this.set(ln, "y1", (EX[1] - 22 + Math.sin(an) * r1).toFixed(1));
        this.set(ln, "x2", (EX[0] + Math.cos(an) * r2).toFixed(1)); this.set(ln, "y2", (EX[1] - 22 + Math.sin(an) * r2).toFixed(1));
        this.op(ln, 1 - p * p);
      } else this.op(ln, 0);
    });

    // "?" marks wobble
    if (s === "confused") {
      const m = still ? 0 : 1;
      const s1 = still ? 1 : easeOutBack((st - 0.05) / 0.35), s2 = still ? 1 : easeOutBack((st - 0.4) / 0.35);
      this.tf(F.q1, 136, -244 + 3 * Math.sin(t * 2.2) * m, s1, 12 * Math.sin(t * 2.4) * m);
      this.tf(F.q2, 96, -276 + 3 * Math.sin(t * 2 + 1) * m, 0.62 * s2, -14 * Math.sin(t * 2.1 + 1) * m);
      this.op(F.q1, st > 0.05 ? 1 : 0); this.op(F.q2, st > 0.4 ? 1 : 0);
    } else { this.op(F.q1, 0); this.op(F.q2, 0); }

    // thought bubble grows from the head, dots bounce
    if (s === "thinking") {   // a big thought bubble; dots bounce faster and the bubble pulses once he has thought a while
      const fl = still ? 0 : 3.5 * Math.sin(t * 1.6);
      const pulse = still ? 0 : 0.16 * hump(t - this.thinkPulse, 0, 0.5);
      const g1 = still ? 1 : easeOutBack(st / 0.25), g2 = still ? 1 : easeOutBack((st - 0.12) / 0.25), g3 = still ? 1 : easeOutBack((st - 0.24) / 0.35);
      this.tf(F.b1, 108, -208 + fl * 0.4, 1.3 * g1); this.op(F.b1, g1 > 0.01 ? 1 : 0);
      this.tf(F.b2, 130, -238 + fl * 0.7, 1.3 * g2); this.op(F.b2, g2 > 0.01 ? 1 : 0);
      this.tf(F.b3, 156, -276 + fl, 1.42 * g3 * (1 + pulse), 4 * Math.sin(t * 1.1) * (still ? 0 : 1)); this.op(F.b3, g3 > 0.01 ? 1 : 0);
      const speed = st > 2.5 ? 9 : 6.5;
      this.dots.forEach((d, i) => {
        const bounce = still ? 0.5 : Math.max(0, Math.sin(t * speed - i * 0.9));
        this.set(d, "cy", (2 - 7 * bounce).toFixed(2));
        this.set(d, "r", (4.8 + 1.4 * bounce).toFixed(2));
        this.op(d, 0.4 + 0.6 * bounce);
      });
    } else { this.op(F.b1, 0); this.op(F.b2, 0); this.op(F.b3, 0); }

    // z's float up and fade
    this.zs.forEach((z) => {
      const life = 2.8, age = t - z.born;
      if (s !== "sleepy" || age < 0 || age > life) { this.op(z.el, 0); return; }
      const p = age / life;
      this.tf(z.el, 100 + p * 70 + 9 * Math.sin(age * 3), -190 - p * 110, 0.9 + p * 1.5, -12 + 18 * p);
      this.op(z.el, Math.min(1, p / 0.15) * (1 - Math.max(0, (p - 0.6) / 0.4)));
    });

    // sweat drop for "sorry"
    if (s === "sorry") {
      const p = still ? 1 : easeOutCubic((st - 0.2) / 0.5);
      const slide = still ? 0 : 6 * Math.sin(t * 1.4);
      this.tf(F.sweat, -116, -190 + p * 10 + slide, 0.4 + 0.6 * p, -18);
      this.op(F.sweat, st > 0.2 ? p : 0);
    } else this.op(F.sweat, 0);

    // sparkles (celebrate burst, wink twinkle)
    this.sparks.forEach((sp) => {
      const age = t - sp.born, life = sp.d1 ? 0.95 : 1.1;
      if (age < 0 || age > life || (s !== "celebrate" && s !== "wink")) { this.op(sp.el, 0); return; }
      const p = age / life;
      const d = sp.d0 + (sp.d1 - sp.d0) * easeOutCubic(p);
      const x = sp.x + Math.cos(sp.ang) * d, y = sp.y + Math.sin(sp.ang) * d;
      const sc = easeOutBack(age / 0.25) * (1 - clamp01((p - 0.65) / 0.35)) * sp.size;
      this.tf(sp.el, x, y, sc, age * 160 * sp.spin);
      this.op(sp.el, 1);
    });
  }
}

// ---------------------------------------------------------------- React component

export function MaxCharacter({
  state = "idle", size = 160, level, followCursor = false, color = MAX_COLOR, still = false,
  freezeAt, freezeFrom, script, interactive, reducedMotion, onDark = false, title = "Max", className, style, gaze = null, move, listenStyle,
}: MaxCharacterProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const engRef = useRef<Engine | null>(null);
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const compact = size <= 40;
  const face = size >= 64;          // mouth and cheeks: too small to read below 64 px
  const tight = compact || still;
  const frozen = freezeAt !== undefined;
  const sysReduced = useReducedMotionPref();
  const reduced = reducedMotion ?? sysReduced;
  const playable = (interactive ?? size >= 64) && !still && !frozen && !script;
  const [focusRing, setFocusRing] = useState(false);

  const gazeRef = useRef(gaze);
  gazeRef.current = gaze;
  // live values the engine reads every frame
  const scriptRef = useRef(script);
  scriptRef.current = script;
  const live = useRef({ state, level, followCursor, reduced, onDark, listenStyle });
  live.current = { state, level, followCursor, reduced, onDark, listenStyle };

  useLayoutEffect(() => {
    const eng = new Engine(svgRef.current!, compact);
    engRef.current = eng;
    const l = live.current;
    eng.level = l.level; eng.gaze = gazeRef.current; eng.listenStyle = l.listenStyle; eng.follow = l.followCursor; eng.reduced = l.reduced; eng.onDark = l.onDark;
    if (still) { eng.renderStill(); }
    else if (frozen) { eng.freeze(l.state, freezeAt!, freezeFrom); }
    else if (scriptRef.current) { eng.simulate(scriptRef.current); }
    else { eng.setState(l.state); eng.start(); }
    return () => { eng.destroy(); engRef.current = null; };
  }, [compact, face, still, frozen, freezeAt, frozen ? state : null, frozen ? level : null, frozen ? reduced : null, frozen ? freezeFrom : null]);

  useEffect(() => { if (!still && !frozen && !scriptRef.current) engRef.current?.setState(state); }, [state, still, frozen]);
  useEffect(() => { if (engRef.current) engRef.current.level = level; }, [level]);
  useEffect(() => { if (engRef.current) engRef.current.listenStyle = listenStyle; }, [listenStyle]);
  useEffect(() => { if (engRef.current) engRef.current.gaze = gaze; }, [gaze?.x, gaze?.y]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (move && engRef.current && !scriptRef.current) engRef.current.play(move.kind); }, [move?.key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (engRef.current) engRef.current.reduced = reduced; }, [reduced]);
  useEffect(() => { if (engRef.current) engRef.current.onDark = onDark; }, [onDark]);
  useEffect(() => {
    if (engRef.current) engRef.current.follow = followCursor;
    if (!followCursor || still || frozen) return;
    const onMove = (e: PointerEvent) => engRef.current?.setMouse(e.clientX, e.clientY);
    window.addEventListener("pointermove", onMove);
    return () => window.removeEventListener("pointermove", onMove);
  }, [followCursor, still, frozen]);

  const light = luminance(color) > 0.55;
  const eyeCol = light ? "#1a1a1a" : "#ffffff";
  const sym = light ? mix(color, "#000000", 0.35) : color;
  const bubble = mix(color, "#ffffff", 0.8);
  const mouthCol = mix(color, "#000000", light ? 0.6 : 0.45);
  const grad = `max-body-${uid}`;
  const mclip = `max-mouth-${uid}`, blush = `max-blush-${uid}`;
  const mood = MAX_STATE_INFO[state].label.toLowerCase();
  const label = still ? title : `${title}, ${mood}`;

  const poke = (x?: number, y?: number) => engRef.current?.poke(x, y);
  const playProps = playable ? {
    tabIndex: 0,
    role: "button",
    "aria-label": `${label}. Press to poke.`,
    onPointerMove: (e: ReactPointerEvent) => { if (!followCursor && e.pointerType === "mouse") engRef.current?.hoverAt(e.clientX, e.clientY); },
    onPointerLeave: () => engRef.current?.hoverEnd(),
    onPointerDown: (e: ReactPointerEvent) => { if (e.button === 0) poke(e.clientX, e.clientY); },
    onKeyDown: (e: ReactKeyboardEvent) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); if (!e.repeat) poke(); }
    },
    onFocus: (e: ReactFocusEvent<SVGSVGElement>) => setFocusRing(e.currentTarget.matches(":focus-visible")),
    onBlur: () => setFocusRing(false),
  } : { role: "img", "aria-label": label };

  return (
    <svg
      ref={svgRef}
      viewBox={tight ? VIEW_TIGHT : VIEW_FULL}
      width={size}
      height={size}
      {...playProps}
      className={className}
      style={{
        display: "block", overflow: "visible", flexShrink: 0, ["--max-sym" as string]: sym,
        ...(playable ? { cursor: "pointer", touchAction: "manipulation", WebkitTapHighlightColor: "transparent", outline: "none", borderRadius: size * 0.12 } : null),
        ...(focusRing ? { outline: "2px solid #0F6CBD", outlineOffset: 2, boxShadow: "0 0 0 4px rgba(15,108,189,0.18)" } : null),
        ...style,
      }}
    >
      <defs>
        <linearGradient id={grad} gradientUnits="userSpaceOnUse" x1="0" y1={-BODY_H} x2="0" y2="-138">
          <stop offset="0" stopColor={mix(color, "#ffffff", 0.2)} />
          <stop offset="1" stopColor={color} />
        </linearGradient>
        {face && <clipPath id={mclip}><path data-p="mclip" /></clipPath>}
        {face && (
          <radialGradient id={blush}>
            <stop offset="0" stopColor={mix(color, "#E8336B", 0.5)} stopOpacity="0.95" />
            <stop offset="0.6" stopColor={mix(color, "#E8336B", 0.45)} stopOpacity="0.6" />
            <stop offset="1" stopColor={mix(color, "#E8336B", 0.4)} stopOpacity="0" />
          </radialGradient>
        )}
      </defs>
      {!tight && <ellipse data-p="shadow" cx="0" cy="3" rx="132" ry="11" fill="#000" opacity="0" />}
      {!compact && !still && (
        <g fill="none" stroke={color} strokeWidth="6">
          {[0, 1, 2, 3].map((i) => <ellipse key={i} data-p="ring" opacity="0" />)}
        </g>
      )}
      <g data-p="body">
        <path data-p="path" fill={`url(#${grad})`} />
        {face && [0, 1].map((i) => (
          <ellipse key={i} data-p="cheek" rx="21" ry="12" fill={`url(#${blush})`} opacity="0" />
        ))}
        {[0, 1].map((i) => (
          <g key={i} data-p="eye">
            <rect data-e="pill" fill={eyeCol} />
            <path data-e="arch" fill="none" stroke={eyeCol} strokeLinecap="round" opacity="0" />
            <path data-e="curve" fill="none" stroke={eyeCol} strokeLinecap="round" opacity="0" />
            <rect data-e="lid" fill={color} opacity="0" />
            <ellipse data-e="bow" cx="0" fill={color} opacity="0" />
          </g>
        ))}
        {face && (
          <g data-p="mouth" opacity="0">
            <path data-p="mpath" fill={mouthCol} stroke={mouthCol} strokeWidth="5" strokeLinejoin="round" />
            <ellipse data-p="tongue" cx="0" fill={mix(color, "#FF5A7A", 0.55)} clipPath={`url(#${mclip})`} opacity="0" />
          </g>
        )}
      </g>
      {!compact && !still && (
        <g data-p="fx">
          {[0, 1, 2, 3].map((i) => <line key={i} data-p="burst" stroke="var(--max-sym)" strokeWidth="6" strokeLinecap="round" opacity="0" />)}
          <g data-p="ex" opacity="0" fill="var(--max-sym)">
            <rect x="-8.5" y="-44" width="17" height="36" rx="8.5" />
            <circle cx="0" cy="8.5" r="8.5" />
          </g>
          {["q1", "q2"].map((k) => (
            <g key={k} data-p={k} opacity="0">
              <path d={QMARK} fill="none" stroke="var(--max-sym)" strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="1" cy="17" r="5.5" fill="var(--max-sym)" />
            </g>
          ))}
          <circle data-p="b1" r="8" fill={bubble} opacity="0" />
          <circle data-p="b2" r="12" fill={bubble} opacity="0" />
          <g data-p="b3" opacity="0">
            <g fill={bubble}>
              <circle cx="-22" cy="2" r="22" /><circle cx="0" cy="-10" r="26" />
              <circle cx="22" cy="2" r="21" /><circle cx="0" cy="12" r="22" />
            </g>
            {[-15, 0, 15].map((x) => <circle key={x} data-p="dot" cx={x} cy="2" r="4.6" fill="var(--max-sym)" />)}
          </g>
          {[0, 1, 2, 3].map((i) => (
            <path key={i} data-p="z" d="M-7 -7H7L-7 7H7" fill="none" stroke="var(--max-sym)" strokeWidth="4.2"
              strokeLinecap="round" strokeLinejoin="round" opacity="0" />
          ))}
          <g data-p="sweat" opacity="0">
            <path d="M0 -16C6 -6 11 0 11 6A11 11 0 0 1 -11 6C-11 0 -6 -6 0 -16Z" fill="#7CC4F8" />
            <ellipse cx="-4" cy="5" rx="2.6" ry="4" fill="#ffffff" opacity="0.8" />
          </g>
          {SPARK_COLORS.map((c, i) => <path key={i} data-p="spark" d={STAR} fill={c} opacity="0" />)}
        </g>
      )}
    </svg>
  );
}

/** True when the system asks for less motion; follows live changes. */
export function useReducedMotionPref() {
  const get = () => typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const [reduced, setReduced] = useState(get);
  useEffect(() => {
    const q = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (!q) return;
    const on = () => setReduced(q.matches);
    q.addEventListener("change", on);
    return () => q.removeEventListener("change", on);
  }, []);
  return reduced;
}
