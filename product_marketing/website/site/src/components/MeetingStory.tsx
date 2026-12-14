// "Max in your meetings": a big Teams-style call window that stays pinned while five short steps scroll beside it
// (on upright phones: above them, with the active step as a caption).
// Each step changes what happens in the call. Max in meetings is built and tested.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { motion, AnimatePresence, useReducedMotion } from "motion/react";
import { MaxCharacter, type MaxState, type MoveKind } from "./MaxCharacter";

type StepId = 0 | 1 | 2 | 3 | 4;
const STEPS: { title: string; body: string }[] = [
  {
    title: "Max sits in, quietly.",
    body: "Add Max to any Teams meeting. Everyone sees a “Max is listening” notice. He never talks on his own, and a line like “that’s the max budget” doesn’t wake him.",
  },
  {
    title: "Say his name.",
    body: "“Max, when is the launch?” A soft chime plays and his tile lights up orange, so the whole room knows he heard.",
  },
  {
    title: "Two sentences, out loud.",
    body: "Short, so the meeting keeps its pace. He answers from your team’s own chats, files and past meetings. Talk over him and he stops.",
  },
  {
    title: "The full answer lands in the chat.",
    body: "With sources you can click: the launch plan and Tuesday’s notes. Anyone who missed a word can read it back.",
  },
  {
    title: "After the call: decisions, saved.",
    body: "A short summary in the meeting chat: what was decided, who does what, by when. One click on “Save decisions” keeps them for the team. Only text is kept, never the audio.",
  },
];

type Person = { id: string; name: string; initials: string; color: string; ink: string };
const PEOPLE: Person[] = [
  { id: "prince", name: "Prince", initials: "P", color: "#2f5bea", ink: "#fff" },
  { id: "rachitaa", name: "Rachitaa", initials: "R", color: "#d6296f", ink: "#fff" },
  { id: "praga", name: "Praga", initials: "Pr", color: "#1fa463", ink: "#14161b" },
  { id: "karthi", name: "Karthi", initials: "K", color: "#ffc531", ink: "#14161b" },
];

type Scene = {
  speaker: string | null;
  caption: { who: string; text: string } | null;
  max: MaxState;
  edge: string;
  called: boolean;
  move?: MoveKind;
  chat: number;      // how many chat items are visible (1 = brief, 2 = + answer, 3 = + summary)
  ended: boolean;
};
const SCENES: Record<StepId, Scene> = {
  0: { speaker: "praga", caption: { who: "Praga", text: "The ads can’t go over the max budget, so I trimmed two." }, max: "listening", edge: "Listening", called: false, chat: 1, ended: false },
  1: { speaker: "rachitaa", caption: { who: "Rachitaa", text: "Max, when is the launch?" }, max: "surprised", edge: "Heard you", called: true, move: "perk", chat: 1, ended: false },
  2: { speaker: "max", caption: { who: "Max", text: "The launch is on 14 March. Prince owns the customer email." }, max: "speaking", edge: "Speaking", called: true, chat: 1, ended: false },
  3: { speaker: null, caption: { who: "Karthi", text: "Perfect, thanks Max." }, max: "happy", edge: "Answer in chat", called: true, move: "nod", chat: 2, ended: false },
  4: { speaker: null, caption: null, max: "celebrate", edge: "Summary ready", called: false, chat: 3, ended: true },
};

const W_FULL = 980, H_FULL = 610;
const W_COMPACT = 400, H_COMPACT = 560;

// Layouts (the same queries as meeting.css):
// "wide"  = desktop: steps left, window right, sized by width only.
// "stack" = phones and tablets held upright: window and a caption pinned on top, the steps are empty scroll spacers.
// "short" = phones turned sideways (and any short window): side by side like desktop, the window fits the height.
type Mode = "wide" | "stack" | "short";
const STACK_Q = "(max-width: 960px) and (orientation: portrait), (max-width: 960px) and (min-height: 561px)";
const SHORT_Q = "(orientation: landscape) and (max-height: 560px)";

type Box = { w: number; h: number };
/** An element's real size, or null until it has been measured in the browser (the server cannot know it). */
function useBox(ref: React.RefObject<HTMLElement | null>) {
  const [box, setBox] = useState<Box | null>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => {
      const { width: w, height: h } = e.contentRect;
      setBox((b) => (b && b.w === w && b.h === h ? b : { w, h }));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return box;
}

/** A soft, made-up voice level for whoever is speaking (drives voice bars and Max's listening ripple). */
function useVoiceLevel(active: boolean, reduced: boolean) {
  const [level, setLevel] = useState(0);
  useEffect(() => {
    if (!active || reduced) { setLevel(0); return; }
    let t = 0;
    const id = window.setInterval(() => {
      t += 1;
      setLevel(0.35 + 0.35 * Math.abs(Math.sin(t * 0.9)) + Math.random() * 0.25);
    }, 130);
    return () => window.clearInterval(id);
  }, [active, reduced]);
  return level;
}

export default function MeetingStory() {
  const reduced = useReducedMotion() ?? false;
  const [step, setStep] = useState<StepId>(0);
  const stepRefs = useRef<(HTMLLIElement | null)[]>([]);
  const frameRef = useRef<HTMLDivElement>(null);
  const stickyRef = useRef<HTMLDivElement>(null);
  const capRef = useRef<HTMLDivElement>(null);
  const frame = useBox(frameRef);
  const sticky = useBox(stickyRef);
  const cap = useBox(capRef);

  const [mode, setMode] = useState<Mode>("wide");
  useEffect(() => {
    const stack = window.matchMedia(STACK_Q), short = window.matchMedia(SHORT_Q);
    const on = () => setMode(stack.matches ? "stack" : short.matches ? "short" : "wide");
    on();
    stack.addEventListener("change", on);
    short.addEventListener("change", on);
    return () => { stack.removeEventListener("change", on); short.removeEventListener("change", on); };
  }, []);
  const fit = mode !== "wide";

  // Until the frame is measured, the window stays hidden and clipped, and CSS gives the frame its height
  // (meeting.css, .mframe-fit:not(.is-ready)), so the page never gets wider than the screen.
  const ready = frame !== null;
  const width = frame?.w ?? W_FULL;
  const compact = mode === "short" ? false : width < 640;
  const baseW = compact ? W_COMPACT : W_FULL;
  const baseH = compact ? H_COMPACT : H_FULL;
  // Wide: the width decides. Stack and short: CSS caps the frame's height (meeting.css), so the window fits both.
  const scale = fit && frame ? Math.min(1, width / baseW, frame.h / baseH) : Math.min(1, width / baseW);
  const left = fit ? Math.max(0, (width - baseW * scale) / 2) : 0;

  // Which step drives the call window.
  useEffect(() => {
    if (mode === "stack") {
      // A step counts once its spacer comes out from under the pinned window and caption, so each step
      // gets the same scroll distance and the last one shows before the pin lets go.
      let raf = 0;
      const read = () => {
        raf = 0;
        const el = stickyRef.current;
        if (!el) return;
        const line = el.getBoundingClientRect().bottom + 1;
        let s = 0;
        stepRefs.current.forEach((li, i) => { if (li && li.getBoundingClientRect().top <= line) s = i; });
        setStep(s as StepId);
      };
      const on = () => { if (!raf) raf = requestAnimationFrame(read); };
      read();
      window.addEventListener("scroll", on, { passive: true });
      window.addEventListener("resize", on);
      return () => {
        window.removeEventListener("scroll", on);
        window.removeEventListener("resize", on);
        cancelAnimationFrame(raf);
      };
    }
    // The step in the middle of the screen drives the call window.
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) setStep(Number((e.target as HTMLElement).dataset.step) as StepId);
        }
      },
      { rootMargin: "-45% 0px -45% 0px" },
    );
    stepRefs.current.forEach((el) => el && io.observe(el));
    return () => io.disconnect();
  }, [mode]);

  const scene = SCENES[step];
  const vars = fit
    ? ({
        ...(sticky ? { "--mstick-h": `${Math.round(sticky.h)}px` } : {}),
        ...(cap ? { "--mcap-h": `${Math.round(cap.h)}px` } : {}),
      } as React.CSSProperties)
    : undefined;
  const frameStyle: React.CSSProperties | undefined = !ready
    ? undefined
    : fit
      ? { aspectRatio: `${baseW} / ${baseH}` }
      : { height: baseH * scale };

  return (
    <div className={"mstory" + (compact ? " is-compact" : "")} style={vars}>
      {/* The step text lives here, once, for everyone. On upright phones the items are empty scroll spacers
          (text kept for screen readers) and the caption under the window shows the active step. */}
      <ol className="msteps">
        {STEPS.map((s, i) => (
          <li
            key={i}
            ref={(el) => { stepRefs.current[i] = el; }}
            data-step={i}
            className={"mstep" + (i === step ? " is-active" : "")}
          >
            <span className="mstep-num" aria-hidden="true">{i + 1}</span>
            <h3>{s.title}</h3>
            <p>{s.body}</p>
          </li>
        ))}
      </ol>
      <div className="mframe-sticky" ref={stickyRef}>
        <div className={"mframe-fit" + (ready ? " is-ready" : "")} ref={frameRef} style={frameStyle}>
          <div
            className={"mwin" + (compact ? " is-compact" : "")}
            style={ready ? ({ width: baseW, height: baseH, left, transform: `scale(${scale})`, "--s": scale } as React.CSSProperties) : undefined}
            aria-hidden="true"
          >
            {/* Drawn only once measured: its size and the reduce-motion setting are unknown on the server. */}
            {ready && <CallWindow scene={scene} step={step} reduced={reduced} compact={compact} />}
          </div>
        </div>
        <div className="mprogress" aria-hidden="true">
          {STEPS.map((_, i) => <i key={i} className={i <= step ? "on" : undefined} />)}
        </div>
        {/* Upright phones only (meeting.css). A copy of the step list above, so screen readers skip it. */}
        <div className="mcap" ref={capRef} aria-hidden="true">
          {STEPS.map((s, i) => (
            <div key={i} className={"mcap-item" + (i === step ? " is-active" : i < step ? " is-past" : "")}>
              <p className="mcap-title"><span className="mcap-num">{i + 1}</span>{s.title}</p>
              <p className="mcap-body">{s.body}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ the call window */

function CallWindow({ scene, step, reduced, compact }: { scene: Scene; step: StepId; reduced: boolean; compact: boolean }) {
  const speaking = scene.speaker && scene.speaker !== "max" ? scene.speaker : null;
  const level = useVoiceLevel(!!speaking && !scene.ended, reduced);
  const [moveKey, setMoveKey] = useState(0);
  useEffect(() => { if (scene.move) setMoveKey((k) => k + 1); }, [scene]);

  return (
    <div className="call">
      <div className="call-bar">
        <span className="call-dot" />
        <strong>Launch check-in</strong>
        <span className="call-time">{scene.ended ? "Ended · 24:10" : "12:04"}</span>
        {!scene.ended && <span className="call-notice"><i /> Max is listening</span>}
        <span className="call-people"><IconPeople /> 5</span>
        {!scene.ended && <span className="call-leave">Leave</span>}
      </div>

      <div className="call-body">
        <div className="call-stage">
          <div className={"call-grid" + (scene.ended ? " is-ended" : "")}>
            {PEOPLE.map((p) => (
              <div key={p.id} className={"ctile" + (speaking === p.id ? " is-speaking" : "")}>
                <span className="ctile-face" style={{ background: p.color, color: p.ink }}>{p.initials}</span>
                <span className="ctile-name">
                  {speaking === p.id ? <IconMic /> : <IconMicOff />} {p.name}
                </span>
                <Bars on={speaking === p.id} level={level} color={p.color} />
              </div>
            ))}
            <div className={"ctile ctile-max" + (scene.called ? " is-called" : "")}>
              {scene.called && !reduced && (
                <motion.span
                  key={"ring" + step}
                  className="chime-ring"
                  initial={{ opacity: 0.9, scale: 0.92 }}
                  animate={{ opacity: 0, scale: 1.18 }}
                  transition={{ duration: 1.1, ease: [0.16, 1, 0.3, 1] }}
                />
              )}
              <div className="ctile-max-char">
                <MaxCharacter
                  size={compact ? 124 : 210}
                  state={scene.max}
                  level={scene.max === "listening" ? level : undefined}
                  onDark
                  interactive={false}
                  listenStyle="ripple"
                  move={scene.move ? { kind: scene.move, key: moveKey } : undefined}
                />
              </div>
              <span className="ctile-name ctile-name-max"><span className="max-tag">AI</span> Max</span>
              <AnimatePresence mode="wait">
                <motion.span
                  key={scene.edge}
                  className={"ctile-edge" + (scene.called || scene.ended ? " is-lit" : "")}
                  initial={reduced ? false : { opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.25 }}
                >
                  {scene.edge}
                </motion.span>
              </AnimatePresence>
            </div>
            {scene.ended && <div className="call-ended">Meeting ended</div>}
          </div>

          <div className="call-caption">
            <span className="cc-label">Live captions</span>
            <AnimatePresence mode="wait">
              {scene.caption ? (
                <motion.p
                  key={scene.caption.text}
                  initial={reduced ? false : { opacity: 0, y: 8, filter: "blur(4px)" }}
                  animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
                >
                  <b className={scene.caption.who === "Max" ? "is-max" : undefined}>{scene.caption.who}</b>
                  {scene.caption.text}
                </motion.p>
              ) : (
                <motion.p key="none" className="cc-quiet" initial={false} animate={{ opacity: 1 }}>The call has ended.</motion.p>
              )}
            </AnimatePresence>
          </div>
        </div>

        <aside className="call-chat">
          <div className="chat-head">Meeting chat</div>
          <div className="chat-list">
            {scene.chat < (compact ? 2 : 3) && <ChatBrief dim={scene.chat > 1} />}
            <AnimatePresence>
              {scene.chat >= 2 && (
                <motion.div
                  key="answer"
                  className={"chat-card chat-answer" + (scene.chat > 2 ? " is-dim" : "")}
                  initial={reduced ? false : { opacity: 0, y: 24, scale: 0.96 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 12 }}
                  transition={{ type: "spring", stiffness: 260, damping: 24 }}
                >
                  <ChatFrom label="Max · 10:12" />
                  <p>The launch is on <b>14 March</b>. Prince owns the customer email, due Thursday.</p>
                  <div className="chat-src">
                    <span><i>1</i> Launch plan.xlsx</span>
                    <span><i>2</i> Tuesday check-in notes</span>
                  </div>
                </motion.div>
              )}
              {scene.chat >= 3 && (
                <motion.div
                  key="summary"
                  className="chat-card chat-summary"
                  initial={reduced ? false : { opacity: 0, y: 24, scale: 0.96 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 12 }}
                  transition={{ type: "spring", stiffness: 240, damping: 24, delay: 0.15 }}
                >
                  <ChatFrom label="Max · meeting summary" />
                  <dl>
                    <dt>Decided</dt>
                    <dd>Launch on 14 March</dd>
                    <dt>To do</dt>
                    <dd>Prince · customer email · Thu</dd>
                    <dd>Praga · final deck · Wed</dd>
                  </dl>
                  <span className="chat-btn">Save decisions</span>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </aside>
      </div>

      <div className="call-tools">
        <span className="tool"><IconMicOff /></span>
        <span className="tool"><IconCam /></span>
        <span className="tool"><IconShare /></span>
        <span className="tool is-on"><IconChat />{scene.chat > 1 && <i className="tool-badge">{scene.chat - 1}</i>}</span>
        <span className="tool tool-leave"><IconPhone /></span>
      </div>
    </div>
  );
}

function ChatBrief({ dim }: { dim: boolean }) {
  return (
    <div className={"chat-card chat-brief" + (dim ? " is-dim" : "")}>
      <ChatFrom label="Max · brief, 15 min before" />
      <p><b>Open from last time:</b> launch date, customer email owner.</p>
      <div className="chat-src"><span><i>1</i> Launch plan.xlsx</span></div>
    </div>
  );
}

function ChatFrom({ label }: { label: string }) {
  return (
    <div className="chat-from">
      <MaxCharacter size={22} still interactive={false} />
      <span>{label}</span>
    </div>
  );
}

function Bars({ on, level, color }: { on: boolean; level: number; color: string }) {
  const shape = [0.5, 1, 0.7, 0.85];
  return (
    <span className="cbars">
      {shape.map((k, i) => (
        <i key={i} style={{ height: on ? 4 + Math.round(16 * k * level) : 4, background: on ? color : "var(--room-3)" }} />
      ))}
    </span>
  );
}

/* ------------------------------------------------------------------ small authored icons (one stroke weight) */
const ic = { width: 18, height: 18, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
function IconMic() { return <svg {...ic} width={13} height={13}><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>; }
function IconMicOff() { return <svg {...ic} width={13} height={13}><path d="M3 3l18 18M9 9v2a3 3 0 0 0 5 2.2M15 10V6a3 3 0 0 0-5.7-1.3M5 11a7 7 0 0 0 11.3 5.5M19 11a7 7 0 0 1-.6 2.8M12 18v3" /></svg>; }
function IconCam() { return <svg {...ic}><rect x="3" y="6" width="12" height="12" rx="2" /><path d="M15 10l6-3v10l-6-3z" /></svg>; }
function IconShare() { return <svg {...ic}><rect x="3" y="4" width="18" height="13" rx="2" /><path d="M12 14V8M9 10l3-3 3 3M8 21h8" /></svg>; }
function IconChat() { return <svg {...ic}><path d="M4 5h16v11H9l-5 4z" /></svg>; }
function IconPhone() { return <svg {...ic}><path d="M3 15c5-5 13-5 18 0l-3 3-3-2v-2a10 10 0 0 0-6 0v2l-3 2z" /></svg>; }
function IconPeople() { return <svg {...ic} width={14} height={14}><circle cx="9" cy="8" r="3" /><path d="M3 19a6 6 0 0 1 12 0M16 5a3 3 0 0 1 0 6M18 19a6 6 0 0 0-2-4.5" /></svg>; }
