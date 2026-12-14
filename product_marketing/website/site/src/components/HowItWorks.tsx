// "How it works": where people ask (left) → Max reads what the team already shared (centre) → what Max does (right).
// Curved SVG paths join the columns; an orange light pulse runs along them, one question per pass.
// Paths are measured from the real cards (ResizeObserver), so they stay right at every width. On phones the flow
// turns vertical. Reduced motion: paths drawn, no pulse, Max idle, no Pause button (nothing moves).
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { MaxCharacter, type MaxState } from "./MaxCharacter";

/* ------------------------------------------------------------------ content */

type Icon = (props: { size?: number }) => React.ReactElement;

const INPUTS: { id: string; title: string; sub: string; icon: Icon; coming?: boolean }[] = [
  { id: "chat", title: "Chat", sub: "1:1 or group chat", icon: ChatIcon },
  { id: "channel", title: "Channel", sub: "@Max in any post", icon: HashIcon },
  { id: "meeting", title: "Meeting", sub: "“Max, …” in a call", icon: CameraIcon },
];

const READS: { label: string; icon: Icon }[] = [
  { label: "Chats", icon: ChatIcon },
  { label: "Files", icon: FileIcon },
  { label: "Decisions", icon: FlagIcon },
  { label: "Plans", icon: ListIcon },
];

const RESULTS: { id: string; title: string; sub: string; icon: Icon; track: string }[] = [
  { id: "answer", title: "Answer with sources", sub: "Each source opens the exact message or file.", icon: SourceIcon, track: "answers" },
  { id: "approve", title: "Asks before acting", sub: "Emails and bookings wait for your Approve.", icon: ShieldIcon, track: "control" },
  { id: "follow", title: "Follows up", sub: "Kind, private reminders to owners.", icon: BellIcon, track: "follow" },
];

const CAPTIONS = [
  { title: "You ask", text: "In a chat or a channel, like asking anyone." },
  { title: "Max reads", text: "Your team’s own chats, files, decisions and plans." },
  { title: "Max acts", text: "He answers, asks first, and keeps work moving." },
];

/* One pass = one question: which place it comes from, which result it ends in, and what Max's status line says. */
const PASSES = [
  { from: 0, to: 0, done: "Answer posted with 2 sources" },
  { from: 1, to: 1, done: "Email drafted, waiting for your OK" },
  { from: 0, to: 2, done: "Reminder set for Thursday" },
];
// ms inside one pass
const T_IN = 1000;      // pulse: place → Max
const T_READ = 2100;    // Max reads (chips fan in)
const T_OUT = 3100;     // pulse: Max → result
const T_PASS = 4300;    // short rest on the result, then the next question
const CYCLE = T_PASS * PASSES.length;

type Phase = "rest" | "in" | "read" | "out" | "done";
const MAX_FOR: Record<Phase, MaxState> = { rest: "idle", in: "idle", read: "thinking", out: "thinking", done: "happy" };

/* ------------------------------------------------------------------ geometry */

type Geo = { w: number; h: number; vertical: boolean; ins: string[]; outs: string[] };

function measure(root: HTMLElement, inEls: HTMLElement[], disc: HTMLElement, hub: HTMLElement, outEls: HTMLElement[]): Geo {
  const r = root.getBoundingClientRect();
  const rel = (el: HTMLElement) => {
    const b = el.getBoundingClientRect();
    return { l: b.left - r.left, t: b.top - r.top, r: b.right - r.left, b: b.bottom - r.top, cx: b.left - r.left + b.width / 2, cy: b.top - r.top + b.height / 2 };
  };
  const d = rel(disc);
  const h = rel(hub);
  const ins = inEls.map(rel);
  const outs = outEls.map(rel);
  const vertical = h.t > ins[0].b - 1;
  const f = (n: number) => n.toFixed(1);
  if (!vertical) {
    // side by side: card edge → disc edge, horizontal tangents
    const inD = ins.map((a) => {
      const x1 = a.r, y1 = a.cy, x2 = d.l - 6, y2 = d.cy, k = (x2 - x1) * 0.55;
      return `M${f(x1)} ${f(y1)} C${f(x1 + k)} ${f(y1)} ${f(x2 - k)} ${f(y2)} ${f(x2)} ${f(y2)}`;
    });
    const outD = outs.map((a) => {
      const x1 = d.r + 6, y1 = d.cy, x2 = a.l, y2 = a.cy, k = (x2 - x1) * 0.55;
      return `M${f(x1)} ${f(y1)} C${f(x1 + k)} ${f(y1)} ${f(x2 - k)} ${f(y2)} ${f(x2)} ${f(y2)}`;
    });
    return { w: r.width, h: r.height, vertical, ins: inD, outs: outD };
  }
  // stacked (phones): cards above → disc top; hub bottom → a trunk on the left → into each result card
  const inD = ins.map((a) => {
    const x1 = a.cx, y1 = a.b, x2 = d.cx, y2 = d.t - 6, k = (y2 - y1) * 0.55;
    return `M${f(x1)} ${f(y1)} C${f(x1)} ${f(y1 + k)} ${f(x2)} ${f(y2 - k)} ${f(x2)} ${f(y2)}`;
  });
  const sx = h.cx, sy = h.b;
  const gx = Math.max(10, outs[0].l - 22);
  const rr = 14;
  const outD = outs.map((a) => {
    const turn = sy + 22;
    return [
      `M${f(sx)} ${f(sy)}`,
      `L${f(sx)} ${f(turn - rr)}`,
      `Q${f(sx)} ${f(turn)} ${f(sx - rr)} ${f(turn)}`,
      `L${f(gx + rr)} ${f(turn)}`,
      `Q${f(gx)} ${f(turn)} ${f(gx)} ${f(turn + rr)}`,
      `L${f(gx)} ${f(a.cy - rr)}`,
      `Q${f(gx)} ${f(a.cy)} ${f(gx + rr)} ${f(a.cy)}`,
      `L${f(a.l)} ${f(a.cy)}`,
    ].join(" ");
  });
  return { w: r.width, h: r.height, vertical, ins: inD, outs: outD };
}

/* ------------------------------------------------------------------ component */

export default function HowItWorks() {
  const rootRef = useRef<HTMLDivElement>(null);
  const discRef = useRef<HTMLDivElement>(null);
  const hubRef = useRef<HTMLDivElement>(null);
  const inRefs = useRef<(HTMLLIElement | null)[]>([]);
  const outRefs = useRef<(HTMLLIElement | null)[]>([]);
  const inPulse = useRef<(SVGGElement | null)[]>([]);
  const outPulse = useRef<(SVGGElement | null)[]>([]);

  const [geo, setGeo] = useState<Geo | null>(null);
  // Server and first client render match: nothing playing yet. Effects then read the visitor's settings.
  const [reduced, setReduced] = useState(false);
  const [playing, setPlaying] = useState(true);
  const [inView, setInView] = useState(false);
  const [beat, setBeat] = useState<{ pass: number; phase: Phase }>({ pass: 0, phase: "rest" });
  const clock = useRef(0);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const on = () => setReduced(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  // Paths follow the real cards.
  const remeasure = useCallback(() => {
    const root = rootRef.current, disc = discRef.current, hub = hubRef.current;
    const ins = inRefs.current.filter(Boolean) as HTMLElement[];
    const outs = outRefs.current.filter(Boolean) as HTMLElement[];
    if (!root || !disc || !hub || ins.length < 3 || outs.length < 3) return;
    setGeo(measure(root, ins, disc, hub, outs));
  }, []);
  useLayoutEffect(() => {
    remeasure();
    const ro = new ResizeObserver(() => remeasure());
    [rootRef.current, hubRef.current, ...inRefs.current, ...outRefs.current].forEach((el) => el && ro.observe(el));
    document.fonts?.ready.then(remeasure).catch(() => {});
    return () => ro.disconnect();
  }, [remeasure]);

  // Plays only while on screen.
  useEffect(() => {
    const el = rootRef.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setInView(e.isIntersecting), { threshold: 0.35 });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  // One clock drives the pulses (written straight to the SVG) and the beats (React state, a few per pass).
  const running = playing && inView && !reduced;
  useEffect(() => {
    if (!running) return;
    let raf = 0;
    let last = performance.now();
    let shown = "";
    const tick = (now: number) => {
      // The first frame's timestamp can be a little earlier than `last`: never let the clock run backwards
      // (a negative clock gave pass -1 and crashed).
      clock.current = (clock.current + Math.max(0, Math.min(64, now - last))) % CYCLE;
      last = now;
      const pass = Math.floor(clock.current / T_PASS);
      const t = clock.current - pass * T_PASS;
      const phase: Phase = t < T_IN ? "in" : t < T_READ ? "read" : t < T_OUT ? "out" : "done";
      const p = PASSES[pass];
      paint(inPulse.current, p.from, phase === "in" ? t / T_IN : null);
      paint(outPulse.current, p.to, phase === "out" ? (t - T_READ) / (T_OUT - T_READ) : null);
      const key = pass + phase;
      if (key !== shown) { shown = key; setBeat({ pass, phase }); }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [running]);

  // Reduced motion: the still picture, no pulse.
  useEffect(() => {
    if (!reduced) return;
    paint(inPulse.current, -1, null);
    paint(outPulse.current, -1, null);
    setBeat({ pass: 0, phase: "rest" });
  }, [reduced]);

  const { pass, phase } = beat;
  const cur = PASSES[pass];
  const inActive = phase === "in" || phase === "read" ? cur.from : -1;
  const outLit = phase === "out" || phase === "done" ? cur.to : -1;
  const outActive = phase === "done" ? cur.to : -1;     // the card lights when the pulse arrives
  const status = phase === "rest" ? "Ready when you ask" : phase === "in" ? "New question" : phase === "read" ? "Reading chats and files…" : phase === "out" ? "Writing back…" : cur.done;

  return (
    <div className={"hiw" + (reduced ? " is-reduced" : "") + (geo?.vertical ? " is-vertical" : "")}>
      <p className="sr-only">
        Diagram: people ask Max in a Teams chat, a channel or a meeting. Max reads the team's chats, files,
        decisions and plans. Then he answers with sources, asks before acting, and follows up with reminders.
      </p>
      {!reduced && (
        <div className="hiw-tools">
          <button type="button" className="hiw-play" onClick={() => setPlaying((v) => !v)}>
            {playing ? (
              <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><rect x="2" y="1" width="3" height="10" rx="1" fill="currentColor" /><rect x="7" y="1" width="3" height="10" rx="1" fill="currentColor" /></svg>
            ) : (
              <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.5v9l7.5-4.5z" fill="currentColor" /></svg>
            )}
            <span>{playing ? "Pause animation" : "Play animation"}</span>
          </button>
        </div>
      )}

      <div className="hiw-flow" ref={rootRef}>
        <svg className="hiw-wires" width={geo?.w ?? 0} height={geo?.h ?? 0} aria-hidden="true">
          {geo?.ins.map((d, i) => (
            <Wire key={"i" + i} d={d} quiet={INPUTS[i].coming} lit={i === inActive} gRef={(el) => { inPulse.current[i] = el; }} />
          ))}
          {geo?.outs.map((d, i) => (
            <Wire key={"o" + i} d={d} lit={i === outLit} gRef={(el) => { outPulse.current[i] = el; }} />
          ))}
        </svg>

        <ul className="hiw-col hiw-in" aria-label="Where people ask Max">
          {INPUTS.map((n, i) => (
            <li key={n.id} ref={(el) => { inRefs.current[i] = el; }} className={"hiw-node" + (i === inActive ? " is-active" : "") + (n.coming ? " is-coming" : "")}>
              <span className="hiw-ico"><n.icon /></span>
              <span className="hiw-node-text">
                <strong>{n.title}{n.coming && <em className="hiw-soon">Coming</em>}</strong>
                <span>{n.sub}</span>
              </span>
            </li>
          ))}
        </ul>

        <div className="hiw-col hiw-hub" ref={hubRef}>
          <ul className={"hiw-reads" + (phase === "read" || phase === "out" ? " is-reading" : "")} aria-label="What Max reads">
            {READS.map((c, i) => (
              <li key={c.label} className="hiw-chip" style={{ ["--i" as string]: i }}>
                <c.icon size={15} />
                <span>{c.label}</span>
              </li>
            ))}
          </ul>
          <div className="hiw-disc" ref={discRef} aria-hidden="true">
            <MaxCharacter size={120} state={reduced ? "idle" : MAX_FOR[phase]} interactive={false} />
          </div>
          <p className="hiw-status" aria-hidden="true">
            <i className={"hiw-status-dot is-" + phase} />
            <span key={status}>{status}</span>
          </p>
        </div>

        <ul className="hiw-col hiw-out" aria-label="What Max does">
          {RESULTS.map((n, i) => (
            <li key={n.id} ref={(el) => { outRefs.current[i] = el; }} className={"hiw-result t-" + n.track + (i === outActive ? " is-active" : "")}>
              <span className="hiw-ico"><n.icon /></span>
              <span className="hiw-node-text">
                <strong>{n.title}</strong>
                <span>{n.sub}</span>
              </span>
            </li>
          ))}
        </ul>

        <ol className="hiw-caps">
          {CAPTIONS.map((c, i) => (
            <li key={c.title}>
              <b className="hiw-num" aria-hidden="true">{i + 1}</b>
              <span><strong>{c.title}.</strong> {c.text}</span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ wire + pulse */

const HEAD = 10;   // pulse head, in % of the path (pathLength = 100)
const TRAIL = 30;  // soft tail behind it

function Wire({ d, quiet, lit, gRef }: { d: string; quiet?: boolean; lit: boolean; gRef: (el: SVGGElement | null) => void }) {
  return (
    <g className={"hiw-wire" + (quiet ? " is-quiet" : "") + (lit ? " is-lit" : "")}>
      <path className="hiw-wire-base" d={d} />
      {!quiet && (
        <g ref={gRef} className="hiw-pulse" style={{ opacity: 0 }}>
          <path className="hiw-pulse-tail" d={d} pathLength={100} strokeDasharray={`${TRAIL} 400`} strokeDashoffset={TRAIL} />
          <path className="hiw-pulse-head" d={d} pathLength={100} strokeDasharray={`${HEAD} 400`} strokeDashoffset={HEAD} />
        </g>
      )}
    </g>
  );
}

const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

/** Moves the pulse on wire `active` to progress p (0..1); hides every other pulse. */
function paint(groups: (SVGGElement | null)[], active: number, p: number | null) {
  groups.forEach((g, i) => {
    if (!g) return;
    if (i !== active || p === null) { g.style.opacity = "0"; return; }
    const e = easeInOut(Math.min(1, Math.max(0, p)));
    const s = e * (100 + TRAIL);               // where the front of the light is
    const [tail, head] = g.children as unknown as SVGPathElement[];
    tail.setAttribute("stroke-dashoffset", String(TRAIL - s));
    head.setAttribute("stroke-dashoffset", String(HEAD - s));
    g.style.opacity = String(Math.min(1, p * 8, (1 - p) * 8 + 0.2));
  });
}

/* ------------------------------------------------------------------ icons (24 grid, 2px stroke) */

function Svg({ size = 22, children }: { size?: number; children: React.ReactNode }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  );
}
function ChatIcon({ size }: { size?: number }) {
  return <Svg size={size}><path d="M5 4.5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2Z" /></Svg>;
}
function HashIcon({ size }: { size?: number }) {
  return <Svg size={size}><path d="M5 9h15M4 15h15M10 3.5 8 20.5M16 3.5l-2 17" /></Svg>;
}
function CameraIcon({ size }: { size?: number }) {
  return <Svg size={size}><rect x="2.5" y="6" width="13" height="12" rx="2.5" /><path d="m15.5 10.5 6-3.5v10l-6-3.5" /></Svg>;
}
function FileIcon({ size }: { size?: number }) {
  return <Svg size={size}><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Z" /><path d="M14 3v5h5" /></Svg>;
}
function FlagIcon({ size }: { size?: number }) {
  return <Svg size={size}><path d="M5 21V4M5 4h11l-2 4 2 4H5" /></Svg>;
}
function ListIcon({ size }: { size?: number }) {
  return <Svg size={size}><path d="m4 6 1.5 1.5L8 5M4 12.5 5.5 14 8 11.5M11 6.5h9M11 13h9M11 19h9M4.5 19h2" /></Svg>;
}
function SourceIcon({ size }: { size?: number }) {
  return <Svg size={size}><path d="M10 14a4.5 4.5 0 0 0 6.4 0l3.2-3.2a4.5 4.5 0 0 0-6.4-6.4l-1.1 1.1" /><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3.2 3.2a4.5 4.5 0 0 0 6.4 6.4l1.1-1.1" /></Svg>;
}
function ShieldIcon({ size }: { size?: number }) {
  return <Svg size={size}><path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.2 7.5 9.5 4.3-1.3 7.5-4.9 7.5-9.5V6Z" /><path d="m8.5 12 2.5 2.5 4.5-5" /></Svg>;
}
function BellIcon({ size }: { size?: number }) {
  return <Svg size={size}><path d="M6 9.5a6 6 0 0 1 12 0c0 5 2 6.5 2 6.5H4s2-1.5 2-6.5Z" /><path d="M10 20a2.2 2.2 0 0 0 4 0" /></Svg>;
}
