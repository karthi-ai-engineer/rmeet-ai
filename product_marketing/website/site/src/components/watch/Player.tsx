// The player of /watch: the frame (video, poster layer, big Play, overlay slot), the seek bar, the control bar,
// then the clip info. The overlay slot (Up next / End card) sits inside the frame, before the controls in DOM
// order, and reaches the frame through FrameContext (in view, focus moves, "a card is up").
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { PauseIcon, PlayIcon } from "../kit/Icons";
import { FullscreenIcon, ReplayIcon, SoundOffIcon, SoundOnIcon } from "./Icons";
import { DESC_DELAY, DUR, EASE_OUT, EASE_STD, T } from "./motion";
import { HIGHLIGHTS, LIBRARY, bare, clock, groupOf, indexIn, spoken, toneVars } from "./data";
import { useWatch } from "./state";
import { usePlayer, type PlayerOptions, type PlayerPhase } from "./usePlayer";
import SeekBar from "./SeekBar";

export type PlayerProps = PlayerOptions & {
  overlay?: ReactNode;            // UpNext / EndCard, inside the frame
  frameRadius?: number;           // 22 desktop, 14 phones
  onState?(phase: PlayerPhase): void;   // idle | playing | paused | ended, for the view (Up next, the row glyph)
  onSeek?(): void;                // the viewer moved the seek bar
};

/** What the overlay (UpNext, EndCard) may ask of the frame it sits in. */
export type FrameCtx = {
  inView: boolean;                // under half on screen holds the countdown
  frame: () => HTMLElement | null;
  register(): () => void;         // a card is up: hide the big Play button while it shows
  focusFrame(): void;             // after Play now, when focus was in the card
  focusAgain(): void;             // after Cancel, when focus was in the card: the big "Play again" button
};
export const FrameContext = createContext<FrameCtx | null>(null);
export const useFrame = () => useContext(FrameContext);

export default function Player(p: PlayerProps) {
  const { state } = useWatch();
  const api = usePlayer(p);
  const reduced = useReducedMotion();
  const { clip } = p;
  const group = groupOf(clip.id);
  const frameRef = useRef<HTMLDivElement>(null);
  const [cards, setCards] = useState(0);
  const wantAgainFocus = useRef(false);

  useEffect(() => { p.onState?.(api.phase); }, [api.phase]); // eslint-disable-line react-hooks/exhaustive-deps

  const register = useCallback(() => {
    setCards((n) => n + 1);
    return () => setCards((n) => n - 1);
  }, []);
  const frameCtx = useMemo<FrameCtx>(() => ({
    inView: api.inView,
    frame: () => frameRef.current,
    register,
    focusFrame: () => api.videoRef.current?.focus({ preventScroll: true }),
    focusAgain: () => { wantAgainFocus.current = true; },
  }), [api.inView, register, api.videoRef]);

  const queue = state.queue === "highlights" && indexIn(HIGHLIGHTS, clip.id) >= 0 ? HIGHLIGHTS : LIBRARY;
  const pos = indexIn(queue, clip.id);
  const label = `${bare(clip.title)}. ${group.name} clip, ${spoken(clip.seconds)}, captions in the picture.`;

  /** Big button and a click on the picture: the first start brings the sound with it. */
  const bigPlay = () => {
    if (api.playing) api.pause();
    else if (api.muted && !state.heard && clip.sound) api.soundOn();
    else api.play(api.ended);
  };

  const showBig = !api.playing && cards === 0;
  const bigLabel = api.ended ? "Play again" : !state.heard && clip.sound ? "Play with sound" : "Play";
  // after a Cancel the button follows the card out (+0.1 s); while a start is on its way it waits, so it never flashes
  const bigDelay = api.ended ? 0.1 : api.wantsPlay() ? 0.8 : 0;

  const onVideoKey = (e: KeyboardEvent) => {
    if (cards > 0) return;                    // Up next owns Enter; Space does nothing under the card
    if (e.key === " " || e.key === "Enter") { e.preventDefault(); api.toggle(); }
  };

  const enterY = reduced ? 0 : 6;
  return (
    <figure className="wt-player" data-state={api.phase} style={toneVars(group)}>
      <div ref={frameRef} className="wt-frame" data-state={api.phase} style={{ borderRadius: p.frameRadius ?? 22 }}>
        <video
          ref={api.videoRef}
          className="wt-video"
          tabIndex={0}
          playsInline
          muted
          preload="metadata"
          poster={clip.poster}
          width={clip.width}
          height={clip.height}
          aria-label={label}
          onClick={() => (cards > 0 ? undefined : bigPlay())}
          onKeyDown={onVideoKey}
        />

        <AnimatePresence initial={false}>
          {api.posterUp && (
            <motion.img
              key={clip.id}
              className="wt-poster"
              src={clip.poster}
              alt=""
              aria-hidden="true"
              decoding="async"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1, transition: reduced ? { duration: 0 } : T.fadeShort }}
              exit={{ opacity: 0, transition: reduced ? { duration: 0 } : { duration: DUR.short, ease: EASE_STD } }}
            />
          )}
        </AnimatePresence>

        <AnimatePresence>
          {showBig && (
            <motion.button
              key="big"
              type="button"
              className="wt-bigplay"
              ref={(el) => { if (el && wantAgainFocus.current) { wantAgainFocus.current = false; el.focus({ preventScroll: true }); } }}
              onClick={bigPlay}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1, transition: { duration: DUR.short, ease: EASE_OUT, delay: bigDelay } }}
              exit={{ opacity: 0, transition: { duration: DUR.fast, ease: EASE_STD } }}
            >
              <span className="wt-bigplay-dot">{api.ended ? <ReplayIcon size={30} /> : <PlayIcon size={34} />}</span>
              <span className="wt-bigplay-label">{bigLabel}</span>
            </motion.button>
          )}
        </AnimatePresence>

        <FrameContext.Provider value={frameCtx}>{p.overlay}</FrameContext.Provider>
      </div>

      <SeekBar api={api} title={bare(clip.title)} onSeek={() => p.onSeek?.()} />

      <div className="wt-bar" role="group" aria-label="Player">
        <button type="button" className="wt-ctl wt-ctl-play" onClick={api.toggle}>
          {api.playing ? <PauseIcon size={18} /> : <PlayIcon size={18} />}
          <span className="wt-ctl-text">{api.playing ? "Pause" : "Play"}</span>
        </button>
        <button type="button" className="wt-ctl wt-ctl-icon" onClick={() => { p.onSeek?.(); api.play(true); }} aria-label="Replay from the start">
          <ReplayIcon size={18} />
        </button>
        <span className="wt-time" aria-hidden="true">
          {clock(api.ended ? api.duration : Math.min(api.now, api.duration))}<span className="wt-time-sep"> / </span>{clock(api.duration)}
        </span>
        <span className="wt-bar-gap" />
        {clip.sound && (
          <button type="button" className="wt-ctl wt-ctl-sound" data-on={api.muted ? "false" : "true"}
            onClick={api.muted ? api.soundOn : api.soundOff}>
            {api.muted ? <SoundOffIcon size={18} /> : <SoundOnIcon size={18} />}
            <span>{api.muted ? "Sound on" : "Sound off"}</span>
          </button>
        )}
        <button type="button" className="wt-ctl wt-ctl-icon" onClick={api.fullscreen} aria-label="Full screen">
          <FullscreenIcon size={18} />
        </button>
      </div>
      <figcaption className="wt-info">
        <div className="wt-info-stack">
          <AnimatePresence initial={false}>
            <motion.div
              key={clip.id}
              className="wt-info-item"
              initial={{ opacity: 0, y: enterY, filter: reduced ? "none" : "blur(2px)" }}
              animate={{ opacity: 1, y: 0, filter: "blur(0px)", transition: reduced ? T.fadeFast : T.enterBase }}
              exit={{ opacity: 0, y: reduced ? 0 : -6, filter: "blur(0px)", transition: T.fadeFast }}
            >
              <span className="wt-info-top">
                <span className="wt-chip"><i aria-hidden="true" />{group.name}</span>
                <span className="wt-meta">
                  {clip.sound ? "Max speaks, with captions" : "Captions, no sound needed"}
                  {pos >= 0 && ` · clip ${pos + 1} of ${queue.length}`}
                </span>
              </span>
              <strong className="wt-title">{clip.title}</strong>
              {clip.description && (
                <motion.span
                  className="wt-desc"
                  initial={{ opacity: 0, y: reduced ? 0 : 4, filter: reduced ? "none" : "blur(2px)" }}
                  animate={{
                    opacity: 1, y: 0, filter: "blur(0px)",
                    transition: reduced ? T.fadeFast : { ...T.enterBase, delay: DESC_DELAY },
                  }}
                >
                  {clip.description}
                </motion.span>
              )}
            </motion.div>
          </AnimatePresence>
        </div>
      </figcaption>
    </figure>
  );
}
