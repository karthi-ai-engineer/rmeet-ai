// The 7 tiny demos of /capabilities (one per family): the demo window at the top (CapabilityIndex.tsx) and the deep
// blocks (FamilyDemo.tsx). Built and picked in research/22 and 25.
// Each is a 300 x 188 scene of real HTML/SVG in the site's Teams-like card look. It plays once (about 3 s) and rests
// on an end frame that explains itself. Only transform and opacity move; the two light pulses reuse the
// HowItWorks wire + paint() idea (stroke-dashoffset on one short SVG path). Every text is a real product text from
// research/12-truth-sheet.md, or AI words in the style the prompt asks for.
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { MaxCharacter, MAX_FREEZE_POSE } from "../MaxCharacter";
import { PULSE_MS, useSteps } from "./motion";
import type { DemoId as GroupId, IconName } from "./data";

export const DEMO_W = 300;
export const DEMO_H = 188;

type SceneProps = { s: number; run: boolean; token: number };
const on = (s: number, k: number) => (s >= k ? " is-on" : "");
const at = (s: number, k: number) => (s === k ? " is-now" : "");

/* ------------------------------------------------------------------ frame */

/** One demo. `run` false = its end frame. aria-hidden: the caller puts the plain sentence beside it. */
export function Demo({ group, run, token }: { group: GroupId; run: boolean; token: number }) {
  const { s, snap } = useSteps(group, run, token);
  const Scene = SCENES[group];
  return (
    <div className={`cxd cxd-${group}` + (snap ? " is-snap" : "")} data-s={s} data-run={run ? "1" : undefined} aria-hidden="true">
      <Scene s={s} run={run} token={token} />
    </div>
  );
}

/** Scales the 300 x 188 scene to the width it is given (never above `max`). */
export function DemoFit({ children, max = 1.6, className = "" }: { children: ReactNode; max?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [k, setK] = useState(1);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setK(Math.min(max, e.contentRect.width / DEMO_W)));
    ro.observe(el);
    return () => ro.disconnect();
  }, [max]);
  return (
    <div ref={ref} className={"cxd-fit " + className} style={{ height: DEMO_H * k } as CSSProperties}>
      <div className="cxd-fit-in" style={{ transform: `scale(${k})`, width: DEMO_W, height: DEMO_H }}>{children}</div>
    </div>
  );
}

/* ------------------------------------------------------------------ shared bits */

function Face({ who, tone }: { who: string; tone: string }) {
  return <span className="cxd-face" style={{ background: tone }}>{who}</span>;
}
/** Max's tiny avatar: the orange cloud's colour with the two pill eyes (no animation engine). */
function MaxDot({ size = 22 }: { size?: number }) {
  return (
    <svg className="cxd-maxdot" width={size} height={size} viewBox="0 0 22 22">
      <circle cx="11" cy="11" r="11" fill="#F7630C" />
      <rect x="6.6" y="7" width="3" height="6.4" rx="1.5" fill="#fff" />
      <rect x="12.4" y="7" width="3" height="6.4" rx="1.5" fill="#fff" />
    </svg>
  );
}
/** A pointer that glides between spots; `press` shows a tap ring. */
function Cursor({ x, y, show, press }: { x: number; y: number; show: boolean; press: boolean }) {
  return (
    <span className={"cxd-cursor" + (show ? " is-on" : "") + (press ? " is-press" : "")} style={{ transform: `translate(${x}px, ${y}px)` }}>
      <i className="cxd-tap" />
      <svg width="16" height="18" viewBox="0 0 16 18"><path d="M1.5 1.5v13l3.6-3.2 2.4 5.2 2.4-1.1-2.4-5.1H13z" fill="#14161b" stroke="#fff" strokeWidth="1.3" strokeLinejoin="round" /></svg>
    </span>
  );
}

const HEAD = 16, TRAIL = 42;
/** A wire with the HowItWorks light pulse. `fire` runs the pulse once (per token); `lit` = travelled. */
function Wire({ d, fire, lit, token, ms = PULSE_MS }: { d: string; fire: boolean; lit: boolean; token: number; ms?: number }) {
  const g = useRef<SVGGElement>(null);
  useEffect(() => {
    if (!fire) return;
    let raf = 0;
    const t0 = performance.now();
    const tick = (now: number) => {
      const p = (now - t0) / ms;
      paint(g.current, p >= 1 ? null : p);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); paint(g.current, null); };
  }, [fire, token, ms]);
  return (
    <g className={"cxd-wire" + (lit ? " is-lit" : "")}>
      <path className="cxd-wire-base" d={d} />
      <path className="cxd-wire-lit" d={d} />
      <g ref={g} className="cxd-pulse" style={{ opacity: 0 }}>
        <path d={d} pathLength={100} strokeDasharray={`${TRAIL} 400`} strokeDashoffset={TRAIL} className="cxd-pulse-tail" />
        <path d={d} pathLength={100} strokeDasharray={`${HEAD} 400`} strokeDashoffset={HEAD} className="cxd-pulse-head" />
      </g>
    </g>
  );
}
const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
function paint(g: SVGGElement | null, p: number | null) {
  if (!g) return;
  if (p === null) { g.style.opacity = "0"; return; }
  const s = easeInOut(Math.min(1, Math.max(0, p))) * (100 + TRAIL);
  const [tail, head] = g.children as unknown as SVGPathElement[];
  tail.setAttribute("stroke-dashoffset", String(TRAIL - s));
  head.setAttribute("stroke-dashoffset", String(HEAD - s));
  g.style.opacity = String(Math.min(1, p * 8, (1 - p) * 8 + 0.2));
}

/* ------------------------------------------------------------------ 1 · In the meeting */
// listening -> "Max, when is the launch?" -> Max speaks (two short sentences) -> the full answer lands in the chat.
function Meetings({ s, run }: SceneProps) {
  const speaking = s >= 2;
  return (
    <>
      <div className="cxd-room">
        <div className={"cxd-maxtile" + (speaking ? " is-speaking" : "")}>
          <span className="cxd-ring" />
          <span className="cxd-maxface">
            {run
              ? <MaxCharacter size={62} state={speaking ? "speaking" : "listening"} interactive={false} onDark title="" />
              : <MaxCharacter size={62} state="speaking" freezeAt={MAX_FREEZE_POSE.speaking} interactive={false} onDark title="" />}
          </span>
          <span className="cxd-name">Max</span>
          <span className="cxd-pill">
            <i className={"cxd-dot" + (speaking ? " is-speak" : "")} />
            <span className={"cxd-swap" + (speaking ? "" : " is-on")}>Listening</span>
            <span className={"cxd-swap" + (speaking ? " is-on" : "")}>Speaking</span>
          </span>
        </div>
        <div className={"cxd-person" + (s === 1 ? " is-talking" : "")}><Face who="R" tone="#6a4fe0" /><span>Rachitaa</span></div>
        <div className="cxd-person"><Face who="P" tone="#2f5bea" /><span>Prince</span></div>
        <p className="cxd-sub">
          <span className={"cxd-swap" + (s === 1 ? " is-on" : "")}><b>Rachitaa:</b> Max, when is the launch?</span>
          <span className={"cxd-swap" + (s >= 2 ? " is-on" : "")}><b>Max:</b> Friday 14 March. The details are in the chat.</span>
        </p>
      </div>
      <div className={"cxd-chatline" + on(s, 3)}>
        <MaxDot size={18} />
        <span className="cxd-chatline-text">Launch is <b>Fri 14 March</b> <i className="cxd-ref">1</i></span>
        <span className="cxd-chatline-src">Meeting chat</span>
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ 2 · Answers with sources */
// question -> typing -> answer with [1] -> the pulse runs from [1] to the source -> the source lights up.
function Answers({ s, run, token }: SceneProps) {
  return (
    <div className="cxd-chat">
      <div className="cxd-msg cxd-q is-on"><Face who="P" tone="#2f5bea" /><p className="cxd-bubble">When do we launch?</p></div>
      <div className="cxd-msg cxd-a">
        <MaxDot />
        <div className="cxd-bubble cxd-bubble-max">
          <span className={"cxd-typing" + (s === 1 ? " is-on" : "")}><i /><i /><i /></span>
          <span className={"cxd-answer" + on(s, 2)}>Launch is <b>Fri 14 March</b>.</span>
          <i className={"cxd-ref cxd-ref-a" + on(s, 2) + (s >= 3 ? " is-hot" : "")}>1</i>
        </div>
      </div>
      <svg className="cxd-wires" width={DEMO_W} height={DEMO_H}>
        <Wire d="M232 84 C232 104 176 102 176 122" fire={run && s === 3} lit={s >= 4} token={token} />
      </svg>
      <div className={"cxd-source" + on(s, 2) + (s >= 4 ? " is-lit" : "")}>
        <span className="cxd-src-ico"><Icon name="file" size={15} /></span>
        <span className="cxd-src-text">
          <b><i className="cxd-ref">1</i> Launch plan.xlsx › sheet Dates</b>
          <span>“Launch: Fri 14 March” · row 4</span>
        </span>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ 3 · Memory you control */
// "What I know about you" -> pointer on Delete -> the fact leaves -> "Deleted. I won't learn it again…"
function Memory({ s }: SceneProps) {
  const cur = s === 0 ? { x: 150, y: 150 } : { x: 236, y: 118 };
  return (
    <div className="cxd-card cxd-mem">
      <p className="cxd-card-title">What I know about you <span>(work only)</span></p>
      <div className="cxd-fact">
        <p>Handles the launch deck</p>
        <small>as of 2026-12-02 · from Prince</small>
        <span className="cxd-btns"><span className="cxd-btn">Correct</span><span className="cxd-btn">Delete</span></span>
      </div>
      <div className={"cxd-fact cxd-fact-2" + (s >= 3 ? " is-gone" : "")}>
        <p>Runs the pricing review</p>
        <small>as of 2026-11-30 · from Karthi</small>
        <span className="cxd-btns"><span className="cxd-btn">Correct</span><span className={"cxd-btn cxd-btn-del" + (s === 2 ? " is-press" : "")}>Delete</span></span>
      </div>
      <p className={"cxd-note" + on(s, 3)}><Icon name="eraser" size={13} /> Deleted. I won’t learn it again unless you say it yourself.</p>
      <Cursor x={cur.x} y={cur.y} show={s >= 1 && s <= 2} press={s === 2} />
    </div>
  );
}

/* ------------------------------------------------------------------ 4 · Keeps work moving */
// two promises in a chat -> pulse into a plan card -> the owner presses Done -> "1 of 2 done", "+ 1 done".
function Follow({ s, run, token }: SceneProps) {
  return (
    <>
      <div className={"cxd-promises" + on(s, 1)}>
        <p className="cxd-mini"><Face who="R" tone="#6a4fe0" /> I’ll send Northwind the date by Fri.</p>
        <p className="cxd-mini"><Face who="P" tone="#2f5bea" /> I’ll sign off the deck Tue.</p>
      </div>
      <svg className="cxd-wires" width={DEMO_W} height={DEMO_H}>
        <Wire d="M40 58 C40 66 40 66 40 74" fire={run && s === 1} lit={s >= 2} token={token} ms={480} />
      </svg>
      <div className={"cxd-card cxd-plan" + on(s, 1)}>
        <p className="cxd-card-title"><Icon name="calendar" size={13} /> Launch to-dos</p>
        <p className="cxd-plan-count">
          <span className={"cxd-swap" + (s < 4 ? " is-on" : "")}>0 of 2 done · owner Rachitaa</span>
          <span className={"cxd-swap" + (s >= 4 ? " is-on" : "")}>1 of 2 done · owner Rachitaa</span>
        </p>
        <div className={"cxd-task cxd-task-1" + (s >= 4 ? " is-gone" : "")}>
          <span><b>Send Northwind the date</b> · Rachitaa · due Fri 11 Dec</span>
          <span className={"cxd-btn cxd-btn-done" + (s === 3 ? " is-press" : "")}>Done</span>
        </div>
        <div className={"cxd-task cxd-task-2" + (s >= 4 ? " is-up" : "")}>
          <span><b>Sign off the deck</b> · Prince · due Tue 15 Dec</span>
        </div>
        <p className={"cxd-done" + on(s, 4)}><span className="cxd-tick"><Icon name="check" size={11} /></span> <b>+ 1 done</b></p>
      </div>
      <Cursor x={s < 3 ? 200 : 250} y={s < 3 ? 160 : 114} show={s >= 2 && s <= 3} press={s === 3} />
    </>
  );
}

/* ------------------------------------------------------------------ 5 · Email & calendar */
// the draft card writes itself -> pointer on "Approve and send" -> press -> "Handed to Outlook", sent from your mailbox.
function Mail({ s }: SceneProps) {
  const sent = s >= 4;
  return (
    <div className={"cxd-card cxd-mail" + (sent ? " is-sent" : "")}>
      <span className="cxd-card-wash" />
      <p className="cxd-card-title cxd-swapbox">
        <span className={"cxd-swap" + (sent ? "" : " is-on")}>⚠️ Send this email?</span>
        <span className={"cxd-swap" + (sent ? " is-on" : "")}>✅ Handed to Outlook</span>
      </p>
      <dl className="cxd-facts">
        <div><dt>From</dt><dd>Rachitaa</dd></div>
        <div><dt>To</dt><dd>Prince, Karthi</dd></div>
        <div><dt>Subject</dt><dd>New launch date</dd></div>
      </dl>
      <div className="cxd-body">
        <i className={"cxd-line" + on(s, 0)} style={{ width: "92%" }} />
        <i className={"cxd-line cxd-line-2" + on(s, 1)} style={{ width: "64%" }} />
        <small className={"cxd-sign" + on(s, 1)}>— Written with Max</small>
      </div>
      <div className={"cxd-btns cxd-mail-btns" + (sent ? " is-gone" : "")}>
        <span className={"cxd-btn cxd-btn-go" + (s === 3 ? " is-press" : "")}>Approve and send</span>
        <span className="cxd-btn">Edit</span><span className="cxd-btn">Deny</span>
      </div>
      <p className={"cxd-sent" + on(s, 4)}>Sent from Rachitaa’s mailbox · approved by Rachitaa, 10:12</p>
      <span className={"cxd-plane" + (s === 4 ? " is-fly" : "")}><Icon name="mail" size={14} /></span>
      <Cursor x={s < 2 ? 210 : 74} y={s < 2 ? 170 : 150} show={s >= 2 && s <= 3} press={s === 3} />
    </div>
  );
}

/* ------------------------------------------------------------------ 6 · You stay in control */
// "Post this in Sales > General?" -> press Approve -> the card turns green -> the pulse carries the post to the channel.
function Control({ s, run, token }: SceneProps) {
  const ok = s >= 3;
  return (
    <>
      <div className={"cxd-card cxd-ask" + (ok ? " is-ok" : "")}>
        <span className="cxd-card-wash" />
        <p className="cxd-card-title cxd-swapbox">
          <span className={"cxd-swap" + (ok ? "" : " is-on")}>⚠️ Post this in Sales › General?</span>
          <span className={"cxd-swap" + (ok ? " is-on" : "")}>✅ Posted in Sales › General</span>
        </p>
        <p className="cxd-small">Rachitaa asked me to post this.</p>
        <p className="cxd-quote">New launch date: Fri 14 March.</p>
        <div className={"cxd-btns" + (ok ? " is-gone" : "")}>
          <span className={"cxd-btn cxd-btn-go" + (s === 2 ? " is-press" : "")}>Approve and post</span>
          <span className="cxd-btn">Deny</span>
        </div>
        <p className={"cxd-small cxd-ok-line" + on(s, 3)}>Approved by Rachitaa, 10:15</p>
      </div>
      <svg className="cxd-wires" width={DEMO_W} height={DEMO_H}>
        <Wire d="M196 72 C232 72 252 84 252 112" fire={run && s === 3} lit={s >= 4} token={token} />
      </svg>
      <div className={"cxd-channel" + (s >= 4 ? " is-lit" : "")}>
        <span className="cxd-channel-ico"><Icon name="hash" size={14} /></span>
        <b>Sales › General</b>
        <span className="cxd-swapbox cxd-channel-state">
          <span className={"cxd-swap" + (s >= 4 ? "" : " is-on")}><Icon name="lock" size={11} /> waiting</span>
          <span className={"cxd-swap" + (s >= 4 ? " is-on" : "")}><Icon name="check" size={11} /> posted</span>
        </span>
      </div>
      <Cursor x={s < 1 ? 150 : 50} y={s < 1 ? 176 : 142} show={s >= 1 && s <= 2} press={s === 2} />
    </>
  );
}

/* ------------------------------------------------------------------ 7 · For team leads & IT */
// Setup, step 1 of 6 -> switch a channel on -> "Max will read back 30 days." -> "Changed by Prince · 10:12".
function Leads({ s }: SceneProps) {
  const onNow = s >= 2;
  return (
    <div className="cxd-card cxd-setup">
      <div className="cxd-setup-head">
        <p className="cxd-card-title">Setup · Departments and chats</p>
        <span className="cxd-steps" aria-hidden="true">{[0, 1, 2, 3, 4, 5].map((i) => <i key={i} className={i === 0 ? "is-on" : ""} />)}</span>
      </div>
      <p className="cxd-small">Step 1 of 6 · Max only reads the places you switch on.</p>
      <div className="cxd-place">
        <span><Icon name="hash" size={12} /> Sales › General</span>
        <span className="cxd-switch is-on"><i /></span>
      </div>
      <div className="cxd-place">
        <span><Icon name="hash" size={12} /> Product Planning › New models</span>
        <span className={"cxd-switch" + (onNow ? " is-on" : "") + (s === 2 ? " is-press" : "")}><i /></span>
      </div>
      <p className={"cxd-will" + on(s, 3)}>Max will read back 30 days.</p>
      <p className={"cxd-log" + on(s, 4)}><Icon name="clock" size={12} /> Changed by Prince · 10:12</p>
      <Cursor x={s < 1 ? 190 : 262} y={s < 1 ? 176 : 104} show={s >= 1 && s <= 2} press={s === 2} />
    </div>
  );
}

const SCENES: Record<GroupId, (p: SceneProps) => ReactNode> = {
  meetings: Meetings, answers: Answers, memory: Memory, follow: Follow, mail: Mail, control: Control, leads: Leads,
};

/* ------------------------------------------------------------------ icons (24 grid, 2 px stroke, like HowItWorks) */

const P: Record<IconName | "check" | "hash", ReactNode> = {
  mic: <><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" /></>,
  chat: <path d="M5 4.5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2Z" />,
  pin: <><path d="M9 3h6l-1 6 3 3H7l3-3z" /><path d="M12 12v9" /></>,
  pause: <><rect x="6" y="5" width="4" height="14" rx="1" /><rect x="14" y="5" width="4" height="14" rx="1" /></>,
  at: <><circle cx="12" cy="12" r="3.6" /><path d="M15.6 12v1.6a2.6 2.6 0 0 0 5.2 0V12a8.8 8.8 0 1 0-3.4 6.9" /></>,
  pulse: <path d="M3 12h4l2.5-6 5 12 2.5-6h4" />,
  calc: <><rect x="5" y="3" width="14" height="18" rx="2" /><path d="M8.5 7h7M8.5 12h.01M12 12h.01M15.5 12h.01M8.5 16h.01M12 16h.01M15.5 16h.01" /></>,
  file: <><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Z" /><path d="M14 3v5h5M9 13h6M9 17h4" /></>,
  refresh: <><path d="M20 12a8 8 0 1 1-2.3-5.7" /><path d="M20 4v4.5h-4.5" /></>,
  question: <><circle cx="12" cy="12" r="9" /><path d="M9.6 9.3a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .8-1 1.5v.4M12 16.8h.01" /></>,
  reply: <><path d="M9 7 4 12l5 5" /><path d="M4 12h10a6 6 0 0 1 6 6v1" /></>,
  fast: <><path d="m4 6 7 6-7 6zM13 6l7 6-7 6z" /></>,
  thumb: <><path d="M7 11v9H4v-9zM7 11l4-8a2.5 2.5 0 0 1 2.5 2.5V9h5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7" /></>,
  note: <><path d="M5 4h14v16H5z" /><path d="M8.5 8.5h7M8.5 12h7M8.5 15.5h4" /></>,
  people: <><circle cx="9" cy="8" r="3.2" /><path d="M3.5 19.5a5.5 5.5 0 0 1 11 0" /><path d="M15.5 5.2a3.2 3.2 0 0 1 0 5.6M17.5 14.3a5.5 5.5 0 0 1 3 5.2" /></>,
  eye: <><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="3" /></>,
  bulb: <><path d="M9 18h6M10 21h4" /><path d="M12 3a6 6 0 0 0-3.6 10.8c.7.6 1.1 1.4 1.1 2.2h5c0-.8.4-1.6 1.1-2.2A6 6 0 0 0 12 3Z" /></>,
  eraser: <><path d="m4.5 15.5 9-9a2 2 0 0 1 2.8 0l3.2 3.2a2 2 0 0 1 0 2.8l-6.5 6.5H8.5Z" /><path d="M9 11l5 5M13 19h7" /></>,
  bell: <><path d="M6 9.5a6 6 0 0 1 12 0c0 5 2 6.5 2 6.5H4s2-1.5 2-6.5Z" /><path d="M10 20a2.2 2.2 0 0 0 4 0" /></>,
  flag: <path d="M5 21V4M5 4h11l-2 4 2 4H5" />,
  list: <path d="m4 6 1.5 1.5L8 5M4 12.5 5.5 14 8 11.5M11 6.5h9M11 13h9M11 19h9M4.5 19h2" />,
  table: <><rect x="3" y="4.5" width="18" height="15" rx="2" /><path d="M3 9.5h18M9 9.5v10" /></>,
  nudge: <><path d="M5 4.5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2Z" /><path d="m8.5 10.5 2.2 2.2 4.8-4.7" /></>,
  calendar: <><rect x="3.5" y="5" width="17" height="15" rx="2" /><path d="M3.5 10h17M8 3v4M16 3v4" /></>,
  mail: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3.5 6.5 8.5 6.5 8.5-6.5" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3.2 2" /></>,
  brief: <><rect x="3.5" y="7" width="17" height="13" rx="2" /><path d="M9 7V5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5v2M3.5 12.5h17" /></>,
  layers: <><path d="m12 3 9 5-9 5-9-5z" /><path d="m3 13 9 5 9-5" /></>,
  shield: <><path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.2 7.5 9.5 4.3-1.3 7.5-4.9 7.5-9.5V6Z" /><path d="m8.5 12 2.5 2.5 4.5-5" /></>,
  stop: <><circle cx="12" cy="12" r="9" /><rect x="8.8" y="8.8" width="6.4" height="6.4" rx="1" /></>,
  lock: <><rect x="5" y="10.5" width="14" height="10" rx="2" /><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3" /></>,
  log: <><path d="M4 5h16M4 10h16M4 15h10M4 20h7" /><circle cx="18.5" cy="18.5" r="2.5" /></>,
  sliders: <><path d="M4 7h9M17 7h3M4 17h3M11 17h9" /><circle cx="15" cy="7" r="2.2" /><circle cx="9" cy="17" r="2.2" /></>,
  gauge: <><path d="M4 17a8 8 0 1 1 16 0" /><path d="m12 17 4-5" /><path d="M7 20h10" /></>,
  swap: <><path d="M4 8h13l-3.5-3.5M20 16H7l3.5 3.5" /></>,
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  hash: <path d="M5 9h15M4 15h15M10 3.5 8 20.5M16 3.5l-2 17" />,
};

export function Icon({ name, size = 20 }: { name: IconName | "check" | "hash"; size?: number }) {
  return (
    <svg className="cxd-icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {P[name]}
    </svg>
  );
}
