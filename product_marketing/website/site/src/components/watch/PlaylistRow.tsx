// One playlist row: number (or the now-playing glyph), thumbnail with its length, title and the one-line
// description. The active row holds the sliding indicator (layoutId "wl-now": a tone bar plus a light tint).
import { motion, useReducedMotion } from "motion/react";
import { bare, clock, spoken, type Clip } from "./data";
import { DUR, EASE_OUT, LOAD, SPRING_PILL, STAGGER } from "./motion";
import NowPlaying from "./NowPlaying";

type Props = {
  clip: Clip;
  n: number;
  active: boolean;
  playing: boolean;
  enter: number | null;     // page load: this row's place in the entrance stagger (first 8 rows only)
  onPick(clipId: string): void;
};

export default function PlaylistRow({ clip, n, active, playing, enter, onPick }: Props) {
  const reduced = useReducedMotion();
  const descId = `wl-d-${clip.id}`;
  return (
    <motion.li
      className="wl-item"
      data-clip={clip.id}
      initial={enter == null ? false : reduced ? { opacity: 0 } : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={
        enter == null ? undefined
          : reduced ? { duration: DUR.short }
          : { duration: DUR.base, ease: EASE_OUT, delay: LOAD.rows + enter * STAGGER.rows }
      }
    >
      <button
        type="button"
        className="wl-row"
        data-active={active ? "true" : "false"}
        aria-current={active ? "true" : undefined}
        aria-label={`${bare(clip.title)}, ${spoken(clip.seconds)}${active ? (playing ? ", playing" : ", in the player") : ""}`}
        aria-describedby={clip.description ? descId : undefined}
        onClick={() => onPick(clip.id)}
      >
        {active && <motion.span layoutId="wl-now" className="wl-now" transition={SPRING_PILL} aria-hidden="true" />}
        <span className="wl-num" aria-hidden="true">{active ? <NowPlaying playing={playing} /> : n}</span>
        <span className="wl-thumb" aria-hidden="true">
          <img src={clip.thumb} alt="" width={160} height={90} loading="lazy" decoding="async" />
          <span className="wl-time">{clock(clip.seconds)}</span>
        </span>
        <span className="wl-text">
          <span className="wl-row-title">{clip.title}</span>
          {clip.description && <span className="wl-row-desc" id={descId}>{clip.description}</span>}
        </span>
      </button>
    </motion.li>
  );
}
