// The virtual camera: zoom and pan as a pure function of t. It transforms the DOM (never a bitmap), so text is
// re-laid-out sharp at every zoom. Moves are springs without overshoot (bounce 0); zoom is interpolated in
// log space so a push-in feels even. Motion blur is added by the renderer only while the camera moves:
// it asks `speedPx(t)` and averages sub-frames when the frame moves more than a pixel or so.
import type { ReactNode } from "react";
import { KIT, clamp, mix, sp, type Spring } from "./kit";

/** World point (cx, cy) is shown at the centre of the stage, zoomed z times. */
export interface Cam { z: number; cx: number; cy: number }
export interface Box { x: number; y: number; w: number; h: number }
/** At time `at` the camera starts moving to `cam` (spring `s`, default the kit's camera spring). */
export interface Shot { at: number; cam: Cam; s?: Spring }

export const unionBox = (...bs: Box[]): Box => {
  const x = Math.min(...bs.map((b) => b.x)), y = Math.min(...bs.map((b) => b.y));
  const r = Math.max(...bs.map((b) => b.x + b.w)), btm = Math.max(...bs.map((b) => b.y + b.h));
  return { x, y, w: r - x, h: btm - y };
};

/** A camera that frames `box`: fills `fill` of the free area, zoom within [minZ, maxZ], and puts the box's centre
 *  at `screenY` (0..1 of the stage height), above the caption. */
export function frameBox(box: Box, stage: { uw: number; uh: number }, o: {
  fill?: number; minZ?: number; maxZ?: number; screenX?: number; screenY?: number; freeH?: number; z?: number;
} = {}): Cam {
  const { fill = 0.86, minZ = 1, maxZ = KIT.camera.zoomRange[1], screenX = 0.5, screenY = 0.44, freeH = stage.uh * 0.84 } = o;
  const z = o.z ?? clamp(minZ, maxZ, Math.min((stage.uw * fill) / box.w, (freeH * fill) / box.h));
  const bx = box.x + box.w / 2, by = box.y + box.h / 2;
  return { z, cx: bx + (stage.uw / 2 - screenX * stage.uw) / z, cy: by + (stage.uh / 2 - screenY * stage.uh) / z };
}

/** Camera at time t: each shot springs from wherever the camera is when it starts. */
export function camAt(t: number, start: Cam, shots: Shot[]): Cam {
  let lz = Math.log(start.z), cx = start.cx, cy = start.cy;
  for (const s of shots) {
    if (t <= s.at) break;
    const p = sp(t, s.at, s.s ?? KIT.camera.spring);
    lz = mix(lz, Math.log(s.cam.z), p);
    cx = mix(cx, s.cam.cx, p);
    cy = mix(cy, s.cam.cy, p);
  }
  return { z: Math.exp(lz), cx, cy };
}

/** World → stage (units). */
export function toStage(c: Cam, p: { x: number; y: number }, stage: { uw: number; uh: number }) {
  return { x: stage.uw / 2 + (p.x - c.cx) * c.z, y: stage.uh / 2 + (p.y - c.cy) * c.z };
}
/** Stage (units) → world. */
export function toWorld(c: Cam, p: { x: number; y: number }, stage: { uw: number; uh: number }) {
  return { x: c.cx + (p.x - stage.uw / 2) / c.z, y: c.cy + (p.y - stage.uh / 2) / c.z };
}

/** How far the picture moves in one frame (1/60 s), in units: the largest move of the four stage corners. */
export function camSpeed(t: number, start: Cam, shots: Shot[], stage: { uw: number; uh: number }): number {
  const a = camAt(t, start, shots), b = camAt(t + 1000 / 60, start, shots);
  let m = 0;
  for (const [x, y] of [[0, 0], [stage.uw, 0], [0, stage.uh], [stage.uw, stage.uh], [stage.uw / 2, stage.uh / 2]]) {
    const w = toWorld(a, { x, y }, stage);
    const s = toStage(b, w, stage);
    m = Math.max(m, Math.hypot(s.x - x, s.y - y));
  }
  return m;
}

export function Camera({ cam, stage, children }: { cam: Cam; stage: { uw: number; uh: number }; children: ReactNode }) {
  const tx = stage.uw / 2 - cam.cx * cam.z, ty = stage.uh / 2 - cam.cy * cam.z;
  return (
    <div className="st-world" style={{ transform: `translate(${tx}px, ${ty}px) scale(${cam.z})` }}>
      {children}
    </div>
  );
}
