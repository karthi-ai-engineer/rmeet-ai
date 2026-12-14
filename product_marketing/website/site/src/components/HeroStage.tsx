// The hero stage: Max's badge on its lanyard, hanging in front of the "Room 1 · Now" meeting screen.
// The meeting plays a short scripted scene (someone asks "Max, ...", Max answers, the full answer lands in the
// meeting chat). Max in meetings is built and tested.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { motion, AnimatePresence, useReducedMotion } from "motion/react";
import { MaxCharacter, type MaxState, type MoveKind } from "./MaxCharacter";

const STAGE_W = 720;
const STAGE_H = 760;

type Person = { id: string; name: string; initials: string; color: string; ink: string };
const PEOPLE: Person[] = [
  { id: "prince", name: "Prince", initials: "P", color: "#2f5bea", ink: "#fff" },
  { id: "rachitaa", name: "Rachitaa", initials: "R", color: "#d6296f", ink: "#fff" },
  { id: "praga", name: "Praga", initials: "Pr", color: "#1fa463", ink: "#14161b" },
  { id: "karthi", name: "Karthi", initials: "K", color: "#ffc531", ink: "#14161b" },
];

export type Step = {
  at: number;                 // ms from the start of the scene
  speaker: string | null;     // person id, "max" or null
  caption: { who: string; text: string } | null;
  max: MaxState;
  edge: string | null;        // state painted on Max's tile edge
  called: boolean;
  answer: boolean;
  move?: MoveKind;
};
export const SCENE: Step[] = [
  { at: 0, speaker: "prince", caption: { who: "Prince", text: "Okay, the launch plan. Where are we on dates?" }, max: "listening", edge: null, called: false, answer: false },
  { at: 3400, speaker: "rachitaa", caption: { who: "Rachitaa", text: "Max, when is the launch?" }, max: "listening", edge: "Heard you", called: true, answer: false, move: "perk" },
  { at: 5600, speaker: null, caption: { who: "Rachitaa", text: "Max, when is the launch?" }, max: "thinking", edge: "Thinking", called: true, answer: false },
  { at: 7200, speaker: "max", caption: { who: "Max", text: "The launch is on 14 March. Prince owns the customer email." }, max: "speaking", edge: "Speaking", called: true, answer: false },
  { at: 10600, speaker: null, caption: { who: "Max", text: "The launch is on 14 March. Prince owns the customer email." }, max: "happy", edge: "Answer in chat", called: true, answer: true, move: "nod" },
];
export const SCENE_LENGTH = 15600;
export const FINAL = SCENE.length - 1;

// Narrow stages get their own arrangement (badge above, meeting screen below at full width), so text stays readable.
// Phones (<= 560 px wide) leave this big badge out: HeroPhoneBadge.tsx hangs a small one over the headline instead.
const COMPACT_BELOW = 480;
const PHONE_QUERY = "(max-width: 560px)";
const BADGE_W = 300;
const BADGE_H = 714;
const ROOM_COMPACT_W = 420;
const ROOM_COMPACT_H = 540;

function useWrapWidth(ref: React.RefObject<HTMLDivElement | null>) {
  const [width, setWidth] = useState(STAGE_W);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return width;
}

function useMediaQuery(query: string) {
  const [matches, setMatches] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const on = () => setMatches(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [query]);
  return matches;
}

// True while the element is on screen and the tab is visible: loops only run when someone can see them.
export function useSeen(ref: React.RefObject<HTMLElement | null>) {
  const [onScreen, setOnScreen] = useState(true);
  const [tabShown, setTabShown] = useState(true);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([entry]) => setOnScreen(entry.isIntersecting));
    io.observe(el);
    const onVis = () => setTabShown(document.visibilityState !== "hidden");
    onVis();
    document.addEventListener("visibilitychange", onVis);
    return () => { io.disconnect(); document.removeEventListener("visibilitychange", onVis); };
  }, [ref]);
  return onScreen && tabShown;
}

export default function HeroStage() {
  // The stage is drawn only after the page is live in the browser: the reduce-motion setting is unknown on the
  // server, and the badge's first frame depends on it (drop-in or already hanging still).
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const prefersReduced = useReducedMotion() ?? false;
  const reduced = mounted && prefersReduced;
  const wrapRef = useRef<HTMLDivElement>(null);
  const width = useWrapWidth(wrapRef);
  const phone = useMediaQuery(PHONE_QUERY);
  const seen = useSeen(wrapRef);
  const compact = width < COMPACT_BELOW || phone;
  const showBadge = !(compact && phone);
  const scale = Math.min(1, width / STAGE_W);
  const badgeScale = 0.62;
  const roomScale = Math.min(1, width / ROOM_COMPACT_W);
  // Server and first client render must match: start at step 0, then jump to the still final moment if the
  // visitor prefers reduced motion.
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(true);
  useEffect(() => {
    if (reduced) { setStep(FINAL); setPlaying(false); }
  }, [reduced]);
  const [hello, setHello] = useState(0);

  // Badge says hello once it has settled on the lanyard.
  useEffect(() => {
    if (reduced) return;
    const t = window.setTimeout(() => setHello(1), 1500);
    return () => window.clearTimeout(t);
  }, [reduced]);

  // The scene loops while playing and seen; pausing (or scrolling away, or hiding the tab) freezes it on the
  // current moment. It picks up again when seen, unless the visitor pressed pause.
  const live = playing && seen;
  useEffect(() => {
    if (!live) return;
    const current = SCENE[step];
    const next = step + 1;
    const wait = next < SCENE.length ? SCENE[next].at - current.at : SCENE_LENGTH - current.at;
    const t = window.setTimeout(() => setStep(next < SCENE.length ? next : 0), wait + (step === 0 ? 900 : 0));
    return () => window.clearTimeout(t);
  }, [step, live]);

  const s = SCENE[step];

  const room = <Room step={s} reduced={reduced} playing={playing} live={live} onToggle={() => setPlaying((p) => !p)} compact={compact} />;
  const badgeHeight = showBadge ? BADGE_H * badgeScale + 12 : 0;
  // --s: how much the meeting screen is scaled, so small labels can keep a fixed on-screen size (hero.css).
  return (
    <div
      className={"stage-wrap" + (compact ? " is-compact" : "")}
      ref={wrapRef}
      style={{ height: compact ? badgeHeight + ROOM_COMPACT_H * roomScale : STAGE_H * scale, "--s": compact ? roomScale : scale } as React.CSSProperties}
    >
      <p className="sr-only">
        Illustration: Max's name badge hangs in front of a meeting screen. In the meeting, Rachitaa asks "Max, when is
        the launch?". Max answers out loud, and the full answer with its sources appears in the meeting chat.
      </p>
      {!mounted ? null : compact ? (
        <>
          {showBadge && (
            <div className="stage-badge" style={{ height: BADGE_H * badgeScale }}>
              <div style={{ width: BADGE_W, transform: `scale(${badgeScale})`, transformOrigin: "top center", position: "relative", margin: "0 auto" }}>
                <Badge reduced={reduced} hello={hello} seen={seen} />
              </div>
            </div>
          )}
          <div className="stage-room" style={{ marginTop: showBadge ? 12 : 0, height: ROOM_COMPACT_H * roomScale }}>
            <div style={{ width: ROOM_COMPACT_W, transform: `scale(${roomScale})`, transformOrigin: "top left", margin: "0 auto" }}>{room}</div>
          </div>
        </>
      ) : (
        <div className="stage" style={{ transform: `scale(${scale})` }}>
          {room}
          <Badge reduced={reduced} hello={hello} seen={seen} />
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ badge on its lanyard */

function Badge({ reduced, hello, seen }: { reduced: boolean; hello: number; seen: boolean }) {
  // Max on the badge keeps an eye on the visitor's mouse (real mouse only, never on touch).
  const [fine, setFine] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(hover: hover) and (pointer: fine)");
    const on = () => setFine(mq.matches && !reduced);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [reduced]);
  return (
    <motion.div
      className="lanyard"
      aria-hidden="true"
      style={{ transformOrigin: "150px 0px" }}
      initial={reduced ? false : { y: -560, rotate: -16 }}
      animate={{ y: 0, rotate: -3 }}
      transition={{
        y: { type: "spring", stiffness: 70, damping: 13, mass: 1 },
        rotate: { type: "spring", stiffness: 38, damping: 4.2, mass: 1.4 },
      }}
    >
      <motion.div
        className="lanyard-sway"
        style={{ transformOrigin: "150px 0px" }}
        animate={reduced || !seen ? undefined : { rotate: [0, 1.1, 0, -1.1, 0] }}
        transition={{ duration: 7, repeat: Infinity, ease: "easeInOut", delay: 3.2 }}
      >
        <Straps />
        <div className="badge">
          <div className="badge-slot" />
          <div className="badge-head">
            <span>Hello, I'm</span>
          </div>
          <div className="badge-id">
            <b>Team</b>
            <span>Everyone</span>
          </div>
          <div className="badge-photo">
            <MaxCharacter size={116} state="idle" interactive={false} followCursor={fine} move={hello ? { kind: "hello", key: hello } : undefined} />
          </div>
          <div className="badge-name">Max</div>
          <div className="badge-role">
            <strong>AI teammate</strong>
            <span>Microsoft Teams · every channel</span>
          </div>
          <div className="badge-access">
            <span className="badge-access-label">Access</span>
            <span className="badge-chip">Chats</span>
            <span className="badge-chip">Files</span>
            <span className="badge-chip">Meetings</span>
          </div>
          <div className="badge-stripe">
            <i style={{ background: "var(--t-meetings)" }} />
            <i style={{ background: "var(--t-answers)" }} />
            <i style={{ background: "var(--t-memory)" }} />
            <i style={{ background: "var(--t-follow)" }} />
            <i style={{ background: "var(--t-mail)" }} />
            <i style={{ background: "var(--t-control)" }} />
          </div>
        </div>
        <div className="ribbons">
          <div className="ribbon" style={{ background: "var(--t-answers)", color: "#fff" }}>Ask me anything</div>
          <div className="ribbon" style={{ background: "var(--t-follow)", color: "var(--ink)" }}>Always asks first</div>
          <div className="ribbon" style={{ background: "var(--t-memory)", color: "#fff" }}>Sources included</div>
        </div>
      </motion.div>
    </motion.div>
  );
}

function Straps() {
  // Two woven straps from the top of the window to the swivel clip, with "MAX · TEAMMATE" printed along them.
  return (
    <svg className="straps" width="300" height="214" viewBox="0 0 300 214">
      <defs>
        <pattern id="weave" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(20)">
          <rect width="6" height="6" fill="#2f5bea" />
          <rect width="6" height="2" fill="#2850d6" />
        </pattern>
        <linearGradient id="steel" x1="0" x2="1" y1="0" y2="1">
          <stop offset="0" stopColor="#eef0f3" />
          <stop offset="0.5" stopColor="#a7adb8" />
          <stop offset="1" stopColor="#6f7684" />
        </linearGradient>
        <path id="strapL" d="M86 -4 L141 186" />
        <path id="strapR" d="M214 -4 L159 186" />
      </defs>
      <polygon points="74,-4 98,-4 152,186 130,186" fill="url(#weave)" />
      <polygon points="202,-4 226,-4 170,186 148,186" fill="url(#weave)" />
      <text className="strap-print"><textPath href="#strapL" startOffset="6">MAX · TEAMMATE · MAX · TEAMMATE</textPath></text>
      <text className="strap-print"><textPath href="#strapR" startOffset="6">MAX · TEAMMATE · MAX · TEAMMATE</textPath></text>
      <rect x="134" y="176" width="32" height="14" rx="4" fill="url(#steel)" />
      <circle cx="150" cy="196" r="8" fill="none" stroke="url(#steel)" strokeWidth="4" />
      <rect x="146" y="200" width="8" height="16" rx="3" fill="url(#steel)" />
    </svg>
  );
}

/* ------------------------------------------------------------------ the meeting room screen */

export function Room({ step, reduced, playing, live, onToggle, compact }: { step: Step; reduced: boolean; playing: boolean; live: boolean; onToggle: () => void; compact: boolean }) {
  return (
    <motion.div
      className={"room" + (compact ? " room-compact" : "")}
      initial={reduced ? false : { opacity: 0, y: 40, rotate: compact ? 0 : 2 }}
      animate={{ opacity: 1, y: 0, rotate: compact ? 0 : 1.2 }}
      transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1], delay: 0.35 }}
    >
      <div className="room-head">
        <span className="room-where">Room 1 · Now</span>
        <button className="room-play" type="button" onClick={onToggle} aria-label={playing ? "Pause the meeting scene" : "Play the meeting scene"}>
          {playing ? (
            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><rect x="2" y="1" width="3" height="10" rx="1" fill="currentColor" /><rect x="7" y="1" width="3" height="10" rx="1" fill="currentColor" /></svg>
          ) : (
            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.5v9l7.5-4.5z" fill="currentColor" /></svg>
          )}
        </button>
      </div>
      <div className="room-title" aria-hidden="true">
        <strong>Launch check-in</strong>
        <span>10:00 – 10:30 · 6 people</span>
      </div>

      <div className="tiles" aria-hidden="true">
        {PEOPLE.slice(0, 3).map((p) => <PersonTile key={p.id} p={p} speaking={step.speaker === p.id} still={reduced || !live} />)}
        <PersonTile p={PEOPLE[3]} speaking={step.speaker === "karthi"} still={reduced || !live} />
        <MaxTile step={step} />
        <div className="tile tile-more"><span>+2</span></div>
      </div>

      <div className="caption" aria-hidden="true">
        <AnimatePresence mode="wait">
          {step.caption && (
            <motion.p
              key={step.caption.who + step.caption.text}
              initial={reduced ? false : { opacity: 0, y: 6, filter: "blur(4px)" }}
              animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
            >
              <b className={step.caption.who === "Max" ? "is-max" : undefined}>{step.caption.who}</b> {step.caption.text}
            </motion.p>
          )}
        </AnimatePresence>
      </div>

      <div className="chat-slot" aria-hidden="true">
        <AnimatePresence>
          {step.answer ? (
            <motion.div
              key="answer"
              className="answer"
              initial={reduced ? false : { opacity: 0, y: 18, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8 }}
              transition={{ type: "spring", stiffness: 260, damping: 24 }}
            >
              <div className="answer-head">
                <MaxCharacter size={22} still interactive={false} />
                <span>Max · in the meeting chat</span>
              </div>
              <p>The launch is on <b>14 March</b>. Prince owns the customer email, due Thursday.</p>
              <div className="answer-sources">
                <span><i>1</i> Launch plan.xlsx</span>
                <span><i>2</i> Tuesday check-in notes</span>
              </div>
            </motion.div>
          ) : (
            <motion.div key="empty" className="chat-empty" initial={false} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              The full answer, with sources, lands in the meeting chat
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.div>
  );
}

function PersonTile({ p, speaking, still }: { p: Person; speaking: boolean; still: boolean }) {
  return (
    <div className={"tile" + (speaking ? " is-speaking" : "")}>
      <span className="tile-face" style={{ background: p.color, color: p.ink }}>{p.initials}</span>
      <span className="tile-name">{p.name}</span>
      <VoiceBars active={speaking} still={still} color={p.color} />
    </div>
  );
}

function VoiceBars({ active, still, color }: { active: boolean; still: boolean; color: string }) {
  const heights = [[4, 12, 6, 14, 5], [6, 16, 9, 12, 6], [4, 9, 15, 7, 4], [5, 13, 7, 11, 5]];
  return (
    <span className="bars">
      {heights.map((h, i) => (
        <motion.i
          key={i}
          style={{ background: active ? color : "var(--room-3)" }}
          animate={active && !still ? { height: h } : { height: 4 }}
          transition={active && !still ? { duration: 0.9 + i * 0.13, repeat: Infinity, ease: "easeInOut" } : { duration: 0.3 }}
        />
      ))}
    </span>
  );
}

function MaxTile({ step }: { step: Step }) {
  const [moveKey, setMoveKey] = useState(0);
  useEffect(() => { if (step.move) setMoveKey((k) => k + 1); }, [step]);
  return (
    <div className={"tile tile-max" + (step.called ? " is-called" : "")}>
      <div className="tile-max-char">
        <MaxCharacter
          size={78}
          state={step.max}
          onDark
          interactive={false}
          listenStyle="ripple"
          move={step.move ? { kind: step.move, key: moveKey } : undefined}
        />
      </div>
      <span className="tile-name">Max</span>
      <AnimatePresence>
        {step.edge && (
          <motion.span
            key={step.edge}
            className="tile-edge"
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.25 }}
          >
            {step.edge}
          </motion.span>
        )}
      </AnimatePresence>
    </div>
  );
}
