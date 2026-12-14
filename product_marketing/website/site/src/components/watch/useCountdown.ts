// The Up-next countdown (research 18 §5.5): a Motion value 0 → 1 over `seconds`, linear, driven by a pausable
// animate(). `running` false pauses it exactly where it is; true continues with the remaining time (we never count
// wall-clock time, so a hidden tab costs nothing). onDone fires once, even if a click and the timer meet.
import { useEffect, useRef } from "react";
import { animate, useMotionValue, type AnimationPlaybackControls, type MotionValue } from "motion/react";
import { DUR, LINEAR } from "./motion";

export function useCountdown(seconds: number, running: boolean, onDone: () => void): {
  progress: MotionValue<number>;
  remaining(): number;
  // ---- additions to the spec
  stop(): void;               // freeze for good (Cancel, Play now)
  finish(): void;             // Play now clicked early: the ring closes to full, `fast`, linear
} {
  const progress = useMotionValue(0);
  const ctl = useRef<AnimationPlaybackControls | null>(null);
  const done = useRef(false);
  const stopped = useRef(false);
  const onDoneRef = useRef(onDone);
  onDoneRef.current = onDone;

  useEffect(() => {
    if (stopped.current) return;
    if (!running) { ctl.current?.pause(); return; }
    if (!ctl.current) {
      ctl.current = animate(progress, 1, {
        duration: seconds * (1 - progress.get()),
        ease: LINEAR,
        onComplete: () => {
          if (done.current || stopped.current) return;
          done.current = true;
          onDoneRef.current();
        },
      });
    } else {
      ctl.current.play();
    }
  }, [running, seconds, progress]);

  useEffect(() => () => ctl.current?.stop(), []);

  return {
    progress,
    remaining: () => seconds * (1 - progress.get()),
    stop: () => { stopped.current = true; ctl.current?.stop(); },
    finish: () => {
      stopped.current = true;
      ctl.current?.stop();
      animate(progress, 1, { duration: DUR.fast, ease: LINEAR });
    },
  };
}
