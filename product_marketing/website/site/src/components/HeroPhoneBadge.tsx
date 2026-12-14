// Phones only (<= 560 px): Max's ID badge hangs from the top bar in the top-right corner of the hero, in front of the
// headline (agreed 14 Dec 2026, research/26-hero-phone-options.md, option A). Wider screens render nothing here: the
// desktop and tablet hero keep the big badge in HeroStage.tsx.
//   - drops in on its lanyard, then sways gently; Max says hello, and every few seconds glances or winks
//   - tap / click / Enter / Space: the lanyard pulls the card up and lets it drop back (about 1 s), so the words
//     under it can be read; Max is happy. Reduced motion: no drop, no sway, no glances; tap fades the card instead.
//   - loops run only while the badge is on screen and the tab is visible
// Styles: styles/hero.css ("phone badge"). Sizes below and in the CSS go together (card 118 x 182, lanyard 78).
import { useEffect, useId, useRef, useState } from "react";
import { motion, useAnimate, useReducedMotion } from "motion/react";
import { MaxCharacter, type MaxState, type MoveKind } from "./MaxCharacter";
import { useSeen } from "./HeroStage";

const PHONE_QUERY = "(max-width: 560px)";   // same as HeroStage.tsx

const W = 118;               // card width; the lanyard is drawn in the same width
const STRAP = 78;            // lanyard length above the card
const STRAP_W = 15;          // width of each woven strap
const SPREAD = 34;           // where the straps start, from the centre
const TILT = -1.5;           // resting angle (deg)
const SWAY = 1.8;            // gentle swing either way (deg)
const DROP_FROM = -260;      // the drop starts this far above (px)
const DROP_DELAY = 0.25;     // s
const LIFT_Y = -190;         // tap: how far the card goes up (clears the line it covers)
const LIFT_UP = 0.34;        // s up
const LIFT_PAUSE = 100;      // ms at the top, then it drops back with a soft bounce
const FADE_FOR = 900;        // reduced motion: ms the card stays at 15 %

const HELLO_AFTER = 1.3;     // s after the drop starts
const HELLO_FOR = 1800;      // ms of the happy face
const IDLE_EVERY: [number, number] = [5200, 8400];   // ms between glances
const GLANCES: { state: MaxState; ms: number }[] = [
  { state: "lookLeft", ms: 1300 }, { state: "lookRight", ms: 1300 }, { state: "wink", ms: 1000 }, { state: "lookUp", ms: 1100 },
];

function usePhone() {
  const [phone, setPhone] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia(PHONE_QUERY);
    const on = () => setPhone(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return phone;
}

export default function HeroPhoneBadge() {
  const phone = usePhone();   // false on the server and on wider screens: nothing is drawn
  return phone ? <Badge /> : null;
}

function Badge() {
  const reduced = useReducedMotion() ?? false;
  const ref = useRef<HTMLButtonElement>(null);
  const seen = useSeen(ref);
  const [mood, setMood] = useState<MaxState>("idle");
  const [move, setMove] = useState<{ kind: MoveKind; key: number } | undefined>(undefined);
  const [greeted, setGreeted] = useState(false);
  const busy = useRef(false);         // a tap reaction is playing: the glances wait
  const lifting = useRef(false);
  const [faded, setFaded] = useState(false);
  const [scope, animate] = useAnimate();
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  // Hello once, when the badge has landed and someone can see it.
  useEffect(() => {
    if (reduced || greeted || !seen) return;
    const at = (DROP_DELAY + HELLO_AFTER) * 1000;
    const t1 = window.setTimeout(() => { setMood("happy"); setMove((m) => ({ kind: "hello", key: (m?.key ?? 0) + 1 })); }, at);
    const t2 = window.setTimeout(() => { setMood("idle"); setGreeted(true); }, at + HELLO_FOR);
    return () => { window.clearTimeout(t1); window.clearTimeout(t2); };
  }, [reduced, greeted, seen]);

  // Now and then a glance or a wink (idle already breathes and blinks).
  useEffect(() => {
    if (!greeted || reduced || !seen) return;
    let t: number;
    const next = () => {
      t = window.setTimeout(() => {
        if (busy.current) return next();
        const g = GLANCES[Math.floor(Math.random() * GLANCES.length)];
        setMood(g.state);
        t = window.setTimeout(() => { if (!busy.current) setMood("idle"); next(); }, g.ms);
      }, IDLE_EVERY[0] + Math.random() * (IDLE_EVERY[1] - IDLE_EVERY[0]));
    };
    next();
    return () => { window.clearTimeout(t); setMood((m) => (busy.current ? m : "idle")); };
  }, [greeted, reduced, seen]);

  const settle = (ms: number, then?: () => void) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => { then?.(); busy.current = false; setMood("idle"); }, ms);
  };
  const onTap = () => {
    const el = scope.current;
    if (lifting.current) return;
    lifting.current = true;
    busy.current = true;
    setMood("happy");
    if (reduced || !el) {
      setFaded(true);
      return settle(FADE_FOR, () => { setFaded(false); lifting.current = false; });
    }
    setMove((m) => ({ kind: "perk", key: (m?.key ?? 0) + 1 }));
    animate(el, { y: LIFT_Y }, { duration: LIFT_UP, ease: [0.16, 1, 0.3, 1] }).then(() => {
      window.setTimeout(() => {
        animate(el, { y: 0 }, { type: "spring", stiffness: 320, damping: 15, mass: 0.8 });
        lifting.current = false;
      }, LIFT_PAUSE);
    });
    settle(1300);
  };

  const cx = W / 2;
  const left = `${cx - SPREAD},-2 ${cx - SPREAD + STRAP_W},-2 ${cx + 1},${STRAP - 5} ${cx + 1 - STRAP_W * 0.75},${STRAP - 5}`;
  const right = `${cx + SPREAD},-2 ${cx + SPREAD - STRAP_W},-2 ${cx - 1},${STRAP - 5} ${cx - 1 + STRAP_W * 0.75},${STRAP - 5}`;

  return (
    <button type="button" className="pb" ref={ref} onClick={onTap} aria-label="Lift Max's badge to read the headline">
      <motion.span
        className="pb-drop"
        aria-hidden="true"
        initial={reduced ? false : { y: DROP_FROM, rotate: TILT - 6 }}
        animate={{ y: 0, rotate: TILT }}
        transition={{
          y: { type: "spring", stiffness: 80, damping: 13, mass: 0.9, delay: DROP_DELAY },
          rotate: { type: "spring", stiffness: 42, damping: 6, mass: 1.1, delay: DROP_DELAY },
        }}
      >
        <span className={"pb-lift" + (faded ? " is-faded" : "")} ref={scope}>
          <motion.span
            className="pb-sway"
            animate={reduced || !seen ? undefined : { rotate: [0, SWAY, 0, -SWAY, 0] }}
            transition={{ duration: 6.5, repeat: Infinity, ease: "easeInOut", delay: DROP_DELAY + 2.4 }}
          >
            <svg className="pb-straps" width={W} height={STRAP + 6} viewBox={`0 0 ${W} ${STRAP + 6}`}>
              <defs>
                <pattern id={`w${id}`} width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(20)">
                  <rect width="5" height="5" fill="#2f5bea" />
                  <rect width="5" height="1.6" fill="#2850d6" />
                </pattern>
                <linearGradient id={`s${id}`} x1="0" x2="1" y1="0" y2="1">
                  <stop offset="0" stopColor="#eef0f3" />
                  <stop offset="0.5" stopColor="#a7adb8" />
                  <stop offset="1" stopColor="#6f7684" />
                </linearGradient>
                <path id={`pl${id}`} d={`M${cx - SPREAD + STRAP_W / 2} -2 L${cx + 1 - STRAP_W * 0.375} ${STRAP - 5}`} />
                <path id={`pr${id}`} d={`M${cx + SPREAD - STRAP_W / 2} -2 L${cx - 1 + STRAP_W * 0.375} ${STRAP - 5}`} />
              </defs>
              <polygon points={left} fill={`url(#w${id})`} />
              <polygon points={right} fill={`url(#w${id})`} />
              <text className="pb-print" dy="2.4"><textPath href={`#pl${id}`} startOffset="4">MAX · TEAMMATE · MAX</textPath></text>
              <text className="pb-print" dy="2.4"><textPath href={`#pr${id}`} startOffset="4">MAX · TEAMMATE · MAX</textPath></text>
              <rect x={cx - 9} y={STRAP - 9} width="18" height="8" rx="3" fill={`url(#s${id})`} />
              <rect x={cx - 3} y={STRAP - 2} width="6" height="9" rx="2" fill={`url(#s${id})`} />
            </svg>
            <span className="pb-card">
              <span className="pb-slot" />
              <span className="pb-head">Hello, I'm</span>
              <span className="pb-photo">
                <MaxCharacter size={64} state={mood} interactive={false} move={move} />
              </span>
              <span className="pb-name">Max</span>
              <span className="pb-role">AI teammate</span>
              <span className="pb-where">Microsoft Teams</span>
              <span className="pb-stripe">
                <i style={{ background: "var(--t-meetings)" }} />
                <i style={{ background: "var(--t-answers)" }} />
                <i style={{ background: "var(--t-memory)" }} />
                <i style={{ background: "var(--t-follow)" }} />
                <i style={{ background: "var(--t-mail)" }} />
                <i style={{ background: "var(--t-control)" }} />
              </span>
            </span>
          </motion.span>
        </span>
      </motion.span>
    </button>
  );
}
