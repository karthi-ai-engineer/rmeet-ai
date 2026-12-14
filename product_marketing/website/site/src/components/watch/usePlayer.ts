// The one <video> of the /watch page. One element for the whole visit: a new clip changes its src, so the
// browser's "the viewer allowed sound" state carries to the next clip.
//   - Autoplay is muted. start "in-view": plays while at least half of the frame is on screen; "never" (reduced
//     motion, Save-Data): only when the viewer asks. A clip the viewer picked ("user") or the chain moved to
//     ("chain") always plays. It pauses while the tab is hidden.
//   - Sound on: the first time, the clip restarts from the top; then sound stays on across clips. If the browser
//     refuses to play with sound, the player mutes, plays, and shows "Sound on" again.
//   - Pause stops the chain; Play resumes it.
//   - progress is a Motion value updated every animation frame while playing (no React re-render); `now` (whole
//     seconds) re-renders only when the second changes.
//   - Seeking: seekTo (click, keys) and beginScrub / scrubTo / endScrub (drag). A drag pauses and then resumes if it
//     was playing; seeking back from the end plays again.
import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
import { useMotionValue, type MotionValue } from "motion/react";
import type { Clip } from "./data";
import { useWatch } from "./state";

export type PlayerPhase = "idle" | "playing" | "paused" | "ended";

export type PlayerOptions = {
  clip: Clip;
  start: "in-view" | "never";
};

export type PlayerApi = {
  videoRef: RefObject<HTMLVideoElement | null>;
  phase: PlayerPhase;
  playing: boolean;
  ended: boolean;
  muted: boolean;
  posterUp: boolean;        // the poster layer covers the video (a clip was loaded and has not started yet)
  inView: boolean;          // at least half of the frame is on screen
  progress: MotionValue<number>;   // 0..1
  now: number;              // whole seconds played (for labels)
  duration: number;         // seconds
  play(fromTop?: boolean): void;
  pause(): void;
  toggle(): void;
  soundOn(): void;
  soundOff(): void;
  fullscreen(): void;
  seekTo(seconds: number): void;
  beginScrub(): void;
  scrubTo(seconds: number): void;
  endScrub(): void;
  wantsPlay(): boolean;     // a start is on its way (used to delay the big Play button)
};

type WebkitVideo = HTMLVideoElement & { webkitEnterFullscreen?: () => void };

export function usePlayer(o: PlayerOptions): PlayerApi {
  const { state, act } = useWatch();
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [phase, setPhase] = useState<PlayerPhase>("idle");
  const [posterUp, setPosterUp] = useState(true);
  const [inView, setInView] = useState(true);
  const [now, setNow] = useState(0);
  const [duration, setDuration] = useState(o.clip.seconds);
  const progress = useMotionValue(0);
  const phaseRef = useRef(phase);
  phaseRef.current = phase;

  const want = useRef(false);        // the viewer (or autoplay) wants it playing
  const force = useRef(false);       // the viewer asked: play even if under half of it is on screen
  const seen = useRef(false);        // at least half of the frame is on screen
  const scrub = useRef<{ resume: boolean } | null>(null);
  const loaded = useRef<string | null>(null);
  const raf = useRef(0);

  // latest values for event handlers
  const live = useRef({ o, state, act });
  live.current = { o, state, act };

  const dur = () => {
    const v = videoRef.current;
    return v && Number.isFinite(v.duration) && v.duration > 0 ? v.duration : live.current.o.clip.seconds;
  };
  /** Bar and label follow the element's time. */
  const mirror = useCallback(() => {
    const v = videoRef.current;
    if (!v) return;
    const d = dur();
    progress.set(d ? Math.min(1, v.currentTime / d) : 0);
    setNow(Math.floor(v.currentTime + 0.001));
  }, [progress]); // eslint-disable-line react-hooks/exhaustive-deps

  const tryPlay = useCallback(() => {
    const v = videoRef.current;
    if (!v) return;
    v.play()?.catch((err: DOMException) => {
      // sound refused: mute, play, and offer "Sound on" again
      if (err?.name === "NotAllowedError" && !v.muted) {
        v.muted = true;
        live.current.act.setSound(false);
        v.play().catch(() => {});
      }
    });
  }, []);

  const sync = useCallback(() => {
    const v = videoRef.current;
    if (!v || scrub.current) return;
    const ok = want.current && !document.hidden
      && (live.current.o.start !== "in-view" || seen.current || force.current);
    if (ok && v.paused && !v.ended) tryPlay();
    else if (!ok && !v.paused) v.pause();
  }, [tryPlay]);

  // ---- load a clip (the element is never remounted)
  useEffect(() => {
    const v = videoRef.current;
    if (!v || loaded.current === o.clip.id) return;
    loaded.current = o.clip.id;
    const { state } = live.current;

    progress.jump(0);
    setNow(0);
    setDuration(o.clip.seconds);
    setPhase("idle");
    setPosterUp(true);
    v.poster = o.clip.poster;
    v.muted = state.muted;
    v.src = o.clip.mp4;

    if (state.how === "user" || state.how === "chain") {
      want.current = true;
      force.current = true;
      act.resumeChain();
    } else {
      want.current = o.start !== "never" && !state.noAuto;
      force.current = false;
    }
    sync();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [o.clip.id]);

  // ---- media events, in view, tab hidden, full screen
  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;

    const tick = () => {
      mirror();
      raf.current = requestAnimationFrame(tick);
    };
    const stopTick = () => cancelAnimationFrame(raf.current);

    const onPlaying = () => {
      setPhase("playing");
      setPosterUp(false);
      stopTick();
      raf.current = requestAnimationFrame(tick);
    };
    const onPause = () => {
      stopTick();
      mirror();
      if (!v.ended && !scrub.current) setPhase(v.currentTime > 0.05 ? "paused" : "idle");
    };
    const onEnded = () => {
      stopTick();
      progress.set(1);
      setNow(Math.floor(dur()));
      want.current = false;
      force.current = false;
      setPhase("ended");
    };
    const onMeta = () => setDuration(dur());
    const onSeeked = () => { if (v.paused) mirror(); };
    v.addEventListener("playing", onPlaying);
    v.addEventListener("pause", onPause);
    v.addEventListener("ended", onEnded);
    v.addEventListener("loadedmetadata", onMeta);
    v.addEventListener("seeked", onSeeked);

    const io = new IntersectionObserver(([e]) => {
      const inside = e.intersectionRatio >= 0.5;
      if (inside !== seen.current) force.current = false;   // the viewer scrolled: back to the in-view rule
      seen.current = inside;
      setInView(inside);
      sync();
    }, { threshold: [0, 0.5, 1] });
    io.observe(v);

    const onVis = () => sync();
    document.addEventListener("visibilitychange", onVis);
    // native controls only while full screen (the page has its own buttons)
    const onFs = () => { v.controls = document.fullscreenElement === v; };
    document.addEventListener("fullscreenchange", onFs);

    return () => {
      stopTick();
      io.disconnect();
      v.removeEventListener("playing", onPlaying);
      v.removeEventListener("pause", onPause);
      v.removeEventListener("ended", onEnded);
      v.removeEventListener("loadedmetadata", onMeta);
      v.removeEventListener("seeked", onSeeked);
      document.removeEventListener("visibilitychange", onVis);
      document.removeEventListener("fullscreenchange", onFs);
    };
  }, [progress, sync, mirror]); // eslint-disable-line react-hooks/exhaustive-deps

  // keep the element's muted flag in step with the shared state
  useEffect(() => {
    const v = videoRef.current;
    if (v) v.muted = state.muted;
  }, [state.muted]);

  // reduced motion turned on mid-visit: stop an autoplay the viewer did not ask for
  useEffect(() => {
    if (state.noAuto && !state.heard && state.how !== "user" && state.how !== "chain") {
      want.current = false;
      sync();
    }
  }, [state.noAuto, state.heard, state.how, sync]);

  const play = useCallback((fromTop = false) => {
    const v = videoRef.current;
    if (!v) return;
    if (fromTop || v.ended) v.currentTime = 0;
    want.current = true;
    force.current = true;
    live.current.act.resumeChain();
    tryPlay();
  }, [tryPlay]);

  const pause = useCallback(() => {
    want.current = false;
    videoRef.current?.pause();
    live.current.act.stopChain();
  }, []);

  const toggle = useCallback(() => {
    const v = videoRef.current;
    if (!v) return;
    if (!v.paused && !v.ended) pause();
    else play();
  }, [pause, play]);

  const soundOn = useCallback(() => {
    const v = videoRef.current;
    if (!v) return;
    const first = !live.current.state.heard;
    v.muted = false;
    live.current.act.setSound(true);
    if (first || v.ended || v.paused) play(first);
  }, [play]);

  const soundOff = useCallback(() => {
    const v = videoRef.current;
    if (!v) return;
    v.muted = true;
    live.current.act.setSound(false);
  }, []);

  const fullscreen = useCallback(() => {
    const v = videoRef.current as WebkitVideo | null;
    if (!v) return;
    if (v.requestFullscreen) v.requestFullscreen().catch(() => {});
    else v.webkitEnterFullscreen?.();
  }, []);

  // ---- seeking
  const clampT = (t: number) => Math.max(0, Math.min(dur(), t));
  /** Move the picture and the bar at once (the bar does not wait for the browser's seek). */
  const place = (t: number) => {
    const v = videoRef.current;
    if (!v) return;
    const d = dur();
    v.currentTime = t;
    progress.set(d ? t / d : 0);
    setNow(Math.floor(t + 0.001));
  };

  const seekTo = useCallback((t: number) => {
    const v = videoRef.current;
    if (!v) return;
    const wasEnded = v.ended || phaseRef.current === "ended";
    const to = clampT(t);
    place(to);
    if (wasEnded && to < dur() - 0.05) play();     // back from the end: plays again
    else if (!wasEnded && to >= dur() - 0.05) {
      // to the very end: a paused element never fires "ended" by itself, so the clip ends here (Up next shows)
      v.pause();
      v.dispatchEvent(new Event("ended"));
    }
  }, [play]); // eslint-disable-line react-hooks/exhaustive-deps

  const beginScrub = useCallback(() => {
    const v = videoRef.current;
    if (!v || scrub.current) return;
    const ended = v.ended || phaseRef.current === "ended";
    scrub.current = { resume: (!v.paused && !v.ended) || ended };
    if (!v.paused) v.pause();
  }, []);

  const scrubTo = useCallback((t: number) => {
    if (!scrub.current) return;
    place(clampT(t));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const endScrub = useCallback(() => {
    const v = videoRef.current;
    const s = scrub.current;
    scrub.current = null;
    if (!v || !s) return;
    if (v.currentTime >= dur() - 0.05) v.dispatchEvent(new Event("ended"));   // dropped at the very end
    else if (s.resume) play();
    else setPhase(v.currentTime > 0.05 ? "paused" : "idle");
  }, [play]); // eslint-disable-line react-hooks/exhaustive-deps

  const wantsPlay = useCallback(
    () => want.current && (seen.current || force.current || live.current.o.start !== "in-view"),
    [],
  );

  return {
    videoRef,
    phase,
    playing: phase === "playing",
    ended: phase === "ended",
    muted: state.muted,
    posterUp, inView, progress, now, duration,
    play, pause, toggle, soundOn, soundOff, fullscreen,
    seekTo, beginScrub, scrubTo, endScrub, wantsPlay,
  };
}
