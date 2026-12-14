// The /watch island: holds the shared state, reads the address hash (/watch#C1, #answers, #highlights), renders the
// player with its playlist, and owns the one aria-live region.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { MotionConfig } from "motion/react";
import { GROUPS, HIGHLIGHTS, LIBRARY, bare, clipById, resolveHash, spoken, type Target } from "./data";
import { WatchContext, type Entry, type Queue, type SelectHow, type WatchActions, type WatchCtx, type WatchState } from "./state";
import WatchView from "./WatchView";

const AUTOPLAY_KEY = "watch:autoplay";

function noAutoNow() {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const saveData = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData === true;
  return reduce || saveData;
}

function readAutoplay() {
  try { return sessionStorage.getItem(AUTOPLAY_KEY) !== "off"; } catch { return true; }
}

/** The clip and play order a link points at. */
function clipFor(t: Target): { clipId: string | null; queue: Queue } {
  if (t.kind === "clip") return { clipId: t.clipId, queue: "library" };
  if (t.kind === "highlights") return { clipId: HIGHLIGHTS[0]?.id ?? null, queue: "highlights" };
  const g = GROUPS.find((x) => x.id === t.groupId);
  return { clipId: g?.clips[0]?.id ?? null, queue: "library" };
}

function initialState(): { state: WatchState; entry: Entry } {
  const target = resolveHash(location.hash);
  const first = target ? clipFor(target) : { clipId: null, queue: "library" as Queue };
  return {
    state: {
      clipId: first.clipId ?? LIBRARY[0]?.id ?? "",
      queue: first.queue,
      how: target ? "hash" : "init",
      chainStopped: false,
      autoplay: readAutoplay(),
      heard: false,
      muted: true,
      noAuto: noAutoNow(),
    },
    entry: target ? { target, seq: 1 } : null,
  };
}

export default function WatchApp() {
  const [init] = useState(initialState);
  const [state, setState] = useState<WatchState>(init.state);
  const [entry, setEntry] = useState<Entry>(init.entry);
  const [live, setLive] = useState("");
  const seq = useRef(init.entry?.seq ?? 0);

  /** Merge a patch; keeps the same object when nothing changes (no needless re-render). */
  const patch = useCallback((p: Partial<WatchState>) => {
    setState((s) => {
      for (const k in p) if ((p as Record<string, unknown>)[k] !== (s as Record<string, unknown>)[k]) return { ...s, ...p };
      return s;
    });
  }, []);

  const announce = useCallback((text: string) => {
    setLive("");
    requestAnimationFrame(() => setLive(text));
  }, []);

  const act = useMemo<WatchActions>(() => ({
    select(clipId: string, how: SelectHow) {
      const c = clipById(clipId);
      if (!c) return;
      patch({ clipId, how, ...(how === "user" ? { chainStopped: false } : {}) });
      history.replaceState(history.state, "", `${location.pathname}${location.search}#${clipId}`);
      if (how !== "hash") announce(`Now playing: ${bare(c.title)}, ${spoken(c.seconds)}.`);
    },
    setQueue: (q) => patch({ queue: q }),
    stopChain: () => patch({ chainStopped: true }),
    resumeChain: () => patch({ chainStopped: false }),
    setAutoplay(on: boolean) {
      try { sessionStorage.setItem(AUTOPLAY_KEY, on ? "on" : "off"); } catch { /* private mode */ }
      patch({ autoplay: on });
    },
    setSound(on: boolean) {
      setState((s) => (on ? { ...s, muted: false, heard: true } : s.muted ? s : { ...s, muted: true }));
    },
    announce,
  }), [patch, announce]);

  // deep links after the first load (a "Watch it" link clicked while already on /watch)
  useEffect(() => {
    const onHash = () => {
      const t = resolveHash(location.hash);
      if (!t) return;
      const { clipId, queue } = clipFor(t);
      patch({ queue, ...(clipId ? { clipId, how: "hash" as const } : {}) });
      seq.current += 1;
      setEntry({ target: t, seq: seq.current });
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [patch]);

  // reduced motion can change mid-visit
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const f = () => patch({ noAuto: noAutoNow() });
    mq.addEventListener("change", f);
    return () => mq.removeEventListener("change", f);
  }, [patch]);

  const ctx = useMemo<WatchCtx>(() => ({ state, act, entry }), [state, act, entry]);

  if (!LIBRARY.length) return null;

  return (
    <MotionConfig reducedMotion="user">
      <WatchContext.Provider value={ctx}>
        <WatchView />
        <p className="sr-only" aria-live="polite">{live}</p>
      </WatchContext.Provider>
    </MotionConfig>
  );
}
