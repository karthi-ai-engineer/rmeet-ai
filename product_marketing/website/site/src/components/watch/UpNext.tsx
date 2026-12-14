// "Up next" (research 18 §5): when a clip ends, the next clip's card sits over the frame with a 5 s ring around a
// play button (YouTube style). The ring button plays the next clip at once; Cancel (or Esc) sends the card away and
// nothing plays. The ring holds while the pointer is over the card, while focus is inside it, while the tab is
// hidden, and while the frame is under half on screen. Reduced motion, Save-Data, Autoplay off or a stopped chain:
// no countdown (mode "manual"), the same card waits for a click.
// Render it inside <AnimatePresence> as Player's `overlay`. EndCard closes the queue: no countdown.
import { useEffect, useId, useRef, useState } from "react";
import { motion, useIsPresent, useReducedMotion, useTransform, type Variants } from "motion/react";
import { PlayIcon } from "../kit/Icons";
import { ReplayIcon } from "./Icons";
import { DUR, EASE_OUT, RING_DELAY, SPRING_CARD, STAGGER, T } from "./motion";
import { UP_NEXT_SECONDS, bare, groupOf, toneVars, type Clip, type Group } from "./data";
import { useWatch } from "./state";
import { useFrame } from "./Player";
import { useCountdown } from "./useCountdown";

export type UpNextProps = {
  next: Clip;
  newGroup: Group | null;               // set = topic change → eyebrow "Next topic", the topic chip in its tone
  mode: "count" | "manual";             // manual = autoplay off (B switch), noAuto, or chainStopped
  seconds?: number;                     // default UP_NEXT_SECONDS
  hold?: boolean;                       // an extra pause from the parent (the frame's "under half in view" is built in)
  compact?: boolean;                    // phones / small frames: no thumbnail, smaller card, bigger ring
  onPlay(via: "click" | "key" | "timer"): void;
  onCancel(): void;
};

type Phase = "live" | "playing-next" | "cancelled";

/** Esc and Enter belong to the card unless focus sits in some other dialog (the mobile menu, say). */
function focusElsewhere(frame: HTMLElement | null) {
  const a = document.activeElement as HTMLElement | null;
  if (!a || a === document.body) return false;
  const dlg = a.closest('[role="dialog"]');
  return !!dlg && !(frame && dlg.contains(frame));
}

function useDocHidden() {
  const [hidden, setHidden] = useState(() => document.hidden);
  useEffect(() => {
    const f = () => setHidden(document.hidden);
    document.addEventListener("visibilitychange", f);
    return () => document.removeEventListener("visibilitychange", f);
  }, []);
  return hidden;
}

function Scrim() {
  const reduced = useReducedMotion();
  const t = reduced ? { duration: DUR.fast } : { duration: DUR.medium, ease: EASE_OUT };
  return (
    <motion.div className="wt-scrim" aria-hidden="true"
      initial={{ opacity: 0 }} animate={{ opacity: 1, transition: t }} exit={{ opacity: 0, transition: t }} />
  );
}

export function UpNext(p: UpNextProps) {
  const { act } = useWatch();
  const frame = useFrame();
  const reduced = useReducedMotion();
  const seconds = p.seconds ?? UP_NEXT_SECONDS;
  const mode = p.mode === "count" && !reduced ? "count" : "manual";
  const cardRef = useRef<HTMLDivElement>(null);
  const ids = useId();
  const [phase, setPhase] = useState<Phase>("live");
  const [landed, setLanded] = useState(false);
  const [hover, setHover] = useState(false);
  const [focusIn, setFocusIn] = useState(false);
  const hidden = useDocHidden();
  const present = useIsPresent();       // leaving (a seek, a new clip): the ring stops and nothing plays
  const held = hover || focusIn || hidden || !!p.hold || (frame ? !frame.inView : false);
  const running = mode === "count" && landed && !held && phase === "live" && present;
  const gone = useRef(false);

  const play = (via: "click" | "key" | "timer") => {
    if (gone.current || !present) return;
    gone.current = true;
    const inside = !!cardRef.current?.contains(document.activeElement);
    if (via === "timer") cd.stop(); else cd.finish();
    setPhase("playing-next");
    if (inside) frame?.focusFrame();
    p.onPlay(via);
  };
  const cancel = () => {
    if (gone.current || !present) return;
    gone.current = true;
    const inside = !!cardRef.current?.contains(document.activeElement);
    cd.stop();
    setPhase("cancelled");
    if (inside) frame?.focusAgain();
    act.announce("Autoplay cancelled.");
    p.onCancel();
  };
  const cd = useCountdown(seconds, running, () => play("timer"));
  const live = useRef({ play, cancel });
  live.current = { play, cancel };

  // the big Play button stays away while the card is up
  useEffect(() => frame?.register(), [frame?.register]); // eslint-disable-line react-hooks/exhaustive-deps

  // announced once, never every second
  useEffect(() => {
    const t = bare(p.next.title);
    act.announce(
      mode === "manual"
        ? `Up next: ${t}. Press Enter to play.`
        : p.newGroup
          ? `Next topic, ${p.newGroup.name}: ${t}. Plays in ${seconds} seconds. Press Escape to cancel.`
          : `Up next: ${t}. Plays in ${seconds} seconds. Press Escape to cancel.`,
    );
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Esc cancels; Enter on the page, the frame or the ring plays (Enter on other buttons keeps its own job).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (gone.current || e.repeat) return;
      const f = frame?.frame() ?? null;
      if (focusElsewhere(f)) return;
      if (e.key === "Escape") { live.current.cancel(); return; }
      if (e.key === "Enter") {
        const a = document.activeElement;
        if (!a || a === document.body || (f && f.contains(a) && !cardRef.current?.contains(a))) {
          e.preventDefault();
          live.current.play("key");
        }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [frame]);

  const g = p.newGroup ?? groupOf(p.next.id);
  const ringTone = g.id === "control" ? "#fff" : g.tone;   // the ink track would vanish on the ink disc

  const card: Variants = reduced
    ? {
        hidden: { opacity: 0 },
        shown: { opacity: 1, transition: T.fadeShort },
        out: { opacity: 0, transition: T.fadeFast },
      }
    : {
        hidden: { opacity: 0, y: 12, scale: 0.97 },
        shown: { opacity: 1, y: 0, scale: 1, transition: { ...SPRING_CARD, delayChildren: 0.05, staggerChildren: STAGGER.inner } },
        out: phase === "cancelled"
          ? { opacity: 0, y: 8, scale: 0.98, transition: T.exitShort }
          : { opacity: 0, scale: 0.98, transition: T.exitShort },
      };
  const inner: Variants = reduced
    ? { hidden: { opacity: 1 }, shown: { opacity: 1 } }
    : { hidden: { opacity: 0, y: 4 }, shown: { opacity: 1, y: 0, transition: T.enterBase } };

  const dataState = phase !== "live" ? phase : mode === "manual" ? "waiting" : held ? "held" : "counting";
  const eyebrowId = `${ids}-eb`, titleId = `${ids}-t`;

  return (
    <div className="wt-layer" data-compact={p.compact ? "true" : "false"}>
      <Scrim />
      <motion.div
        ref={cardRef}
        className="wt-upnext"
        role="group"
        aria-labelledby={`${eyebrowId} ${titleId}`}
        data-state={dataState}
        style={toneVars(g)}
        variants={card}
        initial="hidden"
        animate="shown"
        exit="out"
        onAnimationComplete={(def) => {
          if (def === "shown" && !landed) window.setTimeout(() => setLanded(true), RING_DELAY * 1000);
        }}
        onPointerEnter={(e) => { if (e.pointerType === "mouse") setHover(true); }}
        onPointerLeave={() => setHover(false)}
        onFocus={() => setFocusIn(true)}
        onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setFocusIn(false); }}
      >
        <motion.p className="wt-upnext-eyebrow" id={eyebrowId} variants={inner}>
          {p.newGroup ? (
            <>Next topic <span className="wt-chip wt-chip-s"><i aria-hidden="true" />{p.newGroup.name}</span></>
          ) : "Up next"}
        </motion.p>

        <motion.div className="wt-upnext-body" variants={inner}>
          {!p.compact && (
            <span className="wt-upnext-thumb">
              <img src={p.next.thumb} alt="" width={96} height={54} decoding="async" />
            </span>
          )}
          <span className="wt-upnext-text">
            <strong className="wt-upnext-title" id={titleId}>{p.next.title}</strong>
            {p.next.description && !p.compact && <span className="wt-upnext-desc">{p.next.description}</span>}
          </span>
        </motion.div>

        <motion.div className="wt-upnext-actions" variants={inner}>
          <button type="button" className="wt-ring" aria-label={`Play now: ${bare(p.next.title)}`}
            style={{ ["--ring" as string]: ringTone }} onClick={() => play("click")}>
            <Ring progress={cd.progress} held={held && mode === "count"} counting={mode === "count"} />
            <span className="wt-ring-icon"><PlayIcon size={p.compact ? 22 : 20} /></span>
          </button>
          <button type="button" className="wt-cancel" onClick={cancel}>Cancel</button>
        </motion.div>
      </motion.div>
    </div>
  );
}

function Ring({ progress, held, counting }: { progress: ReturnType<typeof useCountdown>["progress"]; held: boolean; counting: boolean }) {
  const offset = useTransform(progress, (v) => 1 - v);
  const show = useTransform(progress, (v) => (v > 0.002 ? 1 : 0));
  return (
    <svg className="wt-ring-svg" viewBox="0 0 52 52" aria-hidden="true" focusable="false">
      <circle className="wt-ring-track" cx="26" cy="26" r="22.5" pathLength={1} />
      {counting && (
        <motion.g animate={{ opacity: held ? 0.6 : 1 }} transition={{ duration: DUR.short }}>
          <motion.circle
            className="wt-ring-fill"
            cx="26" cy="26" r="22.5"
            pathLength={1}
            style={{ strokeDasharray: "1 1", strokeDashoffset: offset, opacity: show }}
          />
        </motion.g>
      )}
    </svg>
  );
}

/** After the last clip of the queue: no countdown. */
export function EndCard(p: { onReplay(): void }) {
  const frame = useFrame();
  const reduced = useReducedMotion();
  useEffect(() => frame?.register(), [frame?.register]); // eslint-disable-line react-hooks/exhaustive-deps
  const { act } = useWatch();
  useEffect(() => { act.announce("That’s every clip."); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const v: Variants = reduced
    ? { hidden: { opacity: 0 }, shown: { opacity: 1, transition: T.fadeShort }, out: { opacity: 0, transition: T.fadeFast } }
    : {
        hidden: { opacity: 0, y: 12, scale: 0.97 },
        shown: { opacity: 1, y: 0, scale: 1, transition: SPRING_CARD },
        out: { opacity: 0, scale: 0.98, transition: T.exitShort },
      };
  return (
    <div className="wt-layer wt-layer-end">
      <Scrim />
      <motion.div className="wt-endcard" role="group" aria-label="End of the clips" data-state="end"
        variants={v} initial="hidden" animate="shown" exit="out">
        <p className="wt-endcard-title">That’s every clip.</p>
        <p className="wt-endcard-line">Want Max on your team?</p>
        <div className="wt-endcard-actions">
          <a className="wt-endcard-go" href="/#get-max">Get Max</a>
          <button type="button" className="wt-cancel wt-cancel-light" onClick={p.onReplay}>
            <ReplayIcon size={18} />Watch again
          </button>
        </div>
      </motion.div>
    </div>
  );
}
