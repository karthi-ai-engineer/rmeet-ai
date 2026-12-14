// A number that counts up once, quickly (0.9s), when its tile is at least 60% on screen, so it is not read mid-count.
// The tile is the closest element marked [data-ticker-tile] (else the number itself).
// Screen readers get the final value straight away (visually hidden text); the counting digits are hidden from them.
// The final value also sits invisibly underneath, so the width never jumps while counting. Without JavaScript, and
// with reduced motion, the final value simply shows.
import { useEffect, useRef, useState } from "react";
import { animate } from "motion/react";

export interface NumberTickerProps {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  /** seconds */
  duration?: number;
  className?: string;
}

export default function NumberTicker({ value, decimals = 0, prefix = "", suffix = "", duration = 0.9, className }: NumberTickerProps) {
  const ref = useRef<HTMLSpanElement>(null);
  const fmt = (n: number) =>
    prefix + n.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix;
  const final = fmt(value);
  // Server and first client render both show the final value.
  const [shown, setShown] = useState(value);

  useEffect(() => {
    const el = ref.current;
    if (!el || value === 0 || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    // Already counted past (scrolled by before hydration)? Leave the final value.
    if (el.getBoundingClientRect().bottom < 0) return;
    const tile = el.closest<HTMLElement>("[data-ticker-tile]") ?? el;
    setShown(0);
    let stop: (() => void) | undefined;
    const io = new IntersectionObserver(
      ([e]) => {
        // 60% of the tile on screen (or, for a tile taller than the screen, 60% of the screen filled by it)
        const screen = e.rootBounds?.height ?? window.innerHeight;
        if (!e.isIntersecting || (e.intersectionRatio < 0.6 && e.intersectionRect.height < screen * 0.6)) return;
        io.disconnect();
        const controls = animate(0, value, { duration, ease: [0.16, 1, 0.3, 1], onUpdate: setShown });
        stop = () => controls.stop();
      },
      { threshold: [0, 0.2, 0.4, 0.6, 0.8, 1] },
    );
    io.observe(tile);
    return () => { io.disconnect(); stop?.(); setShown(value); };
  }, [value, duration]);

  return (
    <span ref={ref} className={"ticker" + (className ? " " + className : "")}>
      <span className="sr-only">{final}</span>
      <span className="ticker-stack" aria-hidden="true">
        <span className="ticker-ghost">{final}</span>
        <span className="ticker-live">{fmt(shown)}</span>
      </span>
    </span>
  );
}
