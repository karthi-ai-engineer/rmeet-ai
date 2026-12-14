// The Watch page: one player with a playlist beside it (YouTube / course style). The whole library plays in order,
// muted, while the player is on screen; when a clip ends the next one waits under an "Up next" card with a 5 s ring.
// Tablets: the player on top, the playlist box under it. Phones: the playlist in the page flow.
import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import Player from "./Player";
import Playlist from "./Playlist";
import { EndCard, UpNext } from "./UpNext";
import { HIGHLIGHTS, LIBRARY, clipById, indexIn, nextIn } from "./data";
import { DUR, LOAD, SPRING_STAGE } from "./motion";
import { useWatch } from "./state";
import type { PlayerPhase } from "./usePlayer";

export function useMedia(query: string) {
  const [on, setOn] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const f = () => setOn(mq.matches);
    mq.addEventListener("change", f);
    return () => mq.removeEventListener("change", f);
  }, [query]);
  return on;
}

export default function WatchView() {
  const { state, act, entry } = useWatch();
  const reduced = useReducedMotion();
  const phone = useMedia("(max-width: 900px)");
  const stageRef = useRef<HTMLDivElement>(null);

  const clip = clipById(state.clipId) ?? LIBRARY[0];
  const queue = state.queue === "highlights" && indexIn(HIGHLIGHTS, clip.id) >= 0 ? HIGHLIGHTS : LIBRARY;
  const next = nextIn(queue, clip.id);

  const [phase, setPhase] = useState<PlayerPhase>("idle");
  const [endedId, setEndedId] = useState<string | null>(null);   // the clip that ended (not the one after it)
  const [cancelled, setCancelled] = useState(false);
  useEffect(() => { setCancelled(false); }, [clip.id]);
  useEffect(() => { if (phase === "playing") setCancelled(false); }, [phase]);

  const cardUp = phase === "ended" && endedId === clip.id && !cancelled;
  const mode = state.autoplay && !state.noAuto && !state.chainStopped ? "count" : "manual";

  /** Bring the player on screen when most of it is not (phones, deep links). */
  const showStage = (smooth: boolean) => {
    const el = stageRef.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const visible = Math.min(r.bottom, innerHeight) - Math.max(r.top, 72);
    if (visible < r.height * 0.6) el.scrollIntoView({ block: "start", behavior: smooth && !reduced ? "smooth" : "auto" });
  };

  // a deep link: the player comes into view (the playlist scrolls its row, see Playlist)
  useEffect(() => {
    if (!entry) return;
    requestAnimationFrame(() => showStage(entry.seq > 1));
  }, [entry?.seq]); // eslint-disable-line react-hooks/exhaustive-deps

  const pick = (id: string) => {
    act.setQueue("library");
    act.select(id, "user");
    if (phone) showStage(true);
  };

  const overlay = (
    <AnimatePresence>
      {cardUp && next && (
        <UpNext
          key={`up-${clip.id}`}
          next={next.clip}
          newGroup={next.newGroup}
          mode={mode}
          compact={phone}
          onPlay={(via) => {
            if (via !== "timer") act.resumeChain();
            act.select(next.clip.id, "chain");
          }}
          onCancel={() => { setCancelled(true); act.stopChain(); }}
        />
      )}
      {cardUp && !next && (
        <EndCard key="end" onReplay={() => { act.setQueue("library"); act.select(LIBRARY[0].id, "user"); }} />
      )}
    </AnimatePresence>
  );

  const y = phone ? 8 : 16;
  return (
    <div className="wl" data-phone={phone ? "true" : "false"}>
      <motion.div
        ref={stageRef}
        className="wl-stage"
        initial={reduced ? { opacity: 0 } : { opacity: 0, scale: 0.985, y }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={reduced ? { duration: DUR.short } : { ...SPRING_STAGE, delay: LOAD.stage }}
      >
        <Player
          clip={clip}
          start={state.noAuto ? "never" : "in-view"}
          onState={(ph) => { setPhase(ph); setEndedId(ph === "ended" ? clip.id : null); }}
          onSeek={() => { if (phase === "ended") setCancelled(true); }}
          overlay={overlay}
          frameRadius={phone ? 14 : 22}
        />
      </motion.div>
      <Playlist clipId={clip.id} playing={phase === "playing"} phone={phone} onPick={pick} />
    </div>
  );
}
