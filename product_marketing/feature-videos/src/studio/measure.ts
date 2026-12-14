// Layout measuring, done once (after fonts load), never per frame. Positions come from offsetLeft/offsetTop
// chains, so transforms (camera, stage scale) do not matter. The page is "ready" only when every measure is in.
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Box } from "./camera";

let pending = 0;

/** Hold the page's "ready" flag until the returned function is called. */
export function holdReady(): () => void {
  pending++;
  let done = false;
  return () => { if (!done) { done = true; pending--; } };
}

const raf = () => new Promise<void>((r) => requestAnimationFrame(() => r()));

/** Resolves when fonts are loaded, images decoded and every measure is in, plus two painted frames. */
export async function whenReady(): Promise<void> {
  await document.fonts.ready;
  await Promise.all([...document.images].map((i) => i.decode().catch(() => undefined)));
  for (let i = 0; i < 400 && pending > 0; i++) await new Promise((r) => setTimeout(r, 15));
  await raf(); await raf();
}

/** Box of `el` relative to `root` (layout only, transforms ignored). */
export function boxIn(el: HTMLElement, root: HTMLElement): Box {
  let x = 0, y = 0;
  let e: HTMLElement | null = el;
  while (e && e !== root) { x += e.offsetLeft; y += e.offsetTop; e = e.offsetParent as HTMLElement | null; }
  return { x, y, w: el.offsetWidth, h: el.offsetHeight };
}

/** Measure marked elements once, relative to `root`. `get(key, fallback)` returns the box (fallback before). */
export function useMeasure() {
  const root = useRef<HTMLElement | null>(null);
  const els = useRef<Record<string, HTMLElement | null>>({});
  const [boxes, setBoxes] = useState<Record<string, Box> | null>(null);
  const release = useRef<(() => void) | null>(null);
  if (release.current === null && typeof window !== "undefined") release.current = holdReady();

  const measure = useCallback(() => {
    const r = root.current;
    if (!r) return;
    const out: Record<string, Box> = {};
    for (const [k, el] of Object.entries(els.current)) if (el) out[k] = boxIn(el, r);
    setBoxes(out);
  }, []);

  useLayoutEffect(() => {
    let live = true;
    document.fonts.ready.then(() => { if (live) measure(); });
    return () => { live = false; };
  }, [measure]);
  useEffect(() => { if (boxes) release.current?.(); }, [boxes]);

  const setRoot = useCallback((el: HTMLElement | null) => { root.current = el; }, []);
  const mark = useCallback((k: string) => (el: HTMLElement | null) => { els.current[k] = el; }, []);
  const get = (k: string, fb: Box = { x: 0, y: 0, w: 0, h: 0 }): Box => boxes?.[k] ?? fb;
  return { root: setRoot, mark, get, ready: boxes !== null };
}
