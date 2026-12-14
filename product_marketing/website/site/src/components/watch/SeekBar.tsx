// The seek bar ("running line") under the player: the played part in the track colour with a small handle.
//   - Click anywhere to jump there; drag the handle to scrub (the picture follows, a bubble shows "0:07 / 0:18").
//     A drag pauses and resumes the way YouTube does; seeking back from the end plays again.
//   - Mouse hover shows the time under the pointer and a light preview fill up to it.
//   - A focusable slider: ← / → 1 s, Shift + arrow or Page Up / Down 5 s, Home / End.
//   - The fill and the handle follow the player's Motion value (every animation frame), never a CSS transition.
// The hit area is 24 px tall (44 px on touch); the line is thin and thickens on hover, focus or drag.
import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { AnimatePresence, motion, useReducedMotion, useTransform } from "motion/react";
import { clock } from "./data";
import { DUR, EASE_OUT, EASE_STD, SEEK_STEP } from "./motion";
import type { PlayerApi } from "./usePlayer";

type Props = {
  api: PlayerApi;
  title: string;            // for the slider's name: "Seek: <title>"
  onSeek(): void;           // any seek (the view cancels a showing Up-next card)
};

export default function SeekBar({ api, title, onSeek }: Props) {
  const reduced = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<number | null>(null);   // 0..1 under the mouse
  const [drag, setDrag] = useState<number | null>(null);     // 0..1 while dragging
  const frame = useRef(0);
  const headX = useTransform(api.progress, (v) => `${v * 100}%`);

  const dur = Math.max(api.duration, 0.1);
  const at = (clientX: number) => {
    const r = ref.current!.getBoundingClientRect();
    return Math.max(0, Math.min(1, (clientX - r.left) / r.width));
  };

  const onDown = (e: PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    ref.current?.setPointerCapture(e.pointerId);
    const f = at(e.clientX);
    onSeek();
    api.beginScrub();
    api.scrubTo(f * dur);
    setDrag(f);
    setHover(null);
  };
  const onMove = (e: PointerEvent<HTMLDivElement>) => {
    const f = at(e.clientX);
    if (drag != null) {
      cancelAnimationFrame(frame.current);
      frame.current = requestAnimationFrame(() => { api.scrubTo(f * dur); setDrag(f); });
    } else if (e.pointerType === "mouse") {
      setHover(f);
    }
  };
  const onUp = () => {
    if (drag == null) return;
    cancelAnimationFrame(frame.current);
    setDrag(null);
    api.endScrub();
  };

  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const v = api.videoRef.current;
    if (!v) return;
    const t = v.currentTime;
    const big = SEEK_STEP.big, small = SEEK_STEP.small;
    let to: number | null = null;
    switch (e.key) {
      case "ArrowLeft": case "ArrowDown": to = t - (e.shiftKey ? big : small); break;
      case "ArrowRight": case "ArrowUp": to = t + (e.shiftKey ? big : small); break;
      case "PageDown": to = t - big; break;
      case "PageUp": to = t + big; break;
      case "Home": to = 0; break;
      case "End": to = dur; break;
    }
    if (to == null) return;
    e.preventDefault();
    onSeek();
    api.seekTo(to);
  };

  const total = Math.round(dur);
  const bubble = drag != null
    ? { f: drag, text: `${clock(drag * dur)} / ${clock(dur)}` }
    : hover != null ? { f: hover, text: clock(hover * dur) } : null;

  return (
    <div
      ref={ref}
      className="wt-seek"
      role="slider"
      tabIndex={0}
      aria-label={`Seek: ${title}`}
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={Math.min(api.now, total)}
      aria-valuetext={`${Math.min(api.now, total)} second${api.now === 1 ? "" : "s"} of ${total}`}
      data-drag={drag != null ? "true" : "false"}
      onPointerDown={onDown}
      onPointerMove={onMove}
      onPointerUp={onUp}
      onPointerCancel={onUp}
      onPointerLeave={() => setHover(null)}
      onLostPointerCapture={onUp}
      onKeyDown={onKey}
    >
      <span className="wt-seek-track" aria-hidden="true">
        <span className="wt-seek-ghost" style={{ transform: `scaleX(${hover ?? 0})`, opacity: hover != null ? 1 : 0 }} />
        <motion.span className="wt-seek-fill" style={{ scaleX: api.progress }} />
      </span>
      <span className="wt-seek-head-clip" aria-hidden="true">
        <motion.span className="wt-seek-head-rail" style={{ x: headX }}>
          <span className="wt-seek-head" />
        </motion.span>
      </span>
      <AnimatePresence>
        {bubble && (
          <motion.span
            key="bubble"
            className="wt-seek-bubble"
            aria-hidden="true"
            style={{ left: `clamp(44px, ${bubble.f * 100}%, calc(100% - 44px))` }}
            initial={{ opacity: 0, y: reduced ? 0 : 4 }}
            animate={{ opacity: 1, y: 0, transition: { duration: DUR.fast, ease: EASE_OUT } }}
            exit={{ opacity: 0, transition: { duration: DUR.fast, ease: EASE_STD } }}
          >
            {bubble.text}
          </motion.span>
        )}
      </AnimatePresence>
    </div>
  );
}
