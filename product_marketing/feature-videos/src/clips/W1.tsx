// W1 · A to-do list that keeps itself up to date · library · Keeps work moving (scripts v4, 10-video-scripts.md).
// Rachitaa wrote her launch to-dos in Product Planning › New models and asked "@Max make a plan from this". Max asks
// first (one card, Approve all), then posts the living plan card: who does what, by when. She presses Done on her first
// task: it leaves the list, "1 of 3 done", "+ 1 done". The channel's Plans tab (List view) holds the same plan.
// Texts: truth sheet 12 (1.7 plans: batch approval, living plan card; §4 row W1; §5 Plans Board / Timeline = mock-ups,
// not drawn), copied from the code: max/teams/plan_cards.py (task_approval, approval_done, task_line, plan),
// max/agent/plan_cards.py (_approval_rows "· from {source}", the source of a message here "{place}, what was said",
// footer "Updated {hh:mm} ({last change})", "{n} tasks added, approved by {name}", "{name}: {task} done"),
// max/agent/service.py until_text ("open until Thu 10 Dec, 10:11"), max/plans/tasks.py (order: open by due date;
// progress), teams_sim ChannelTabs.tsx ChannelPlans / RealPlan (the Plans tab, read-only) + max/sim_routes.py.
// Story (W1 → W4 → W5 → W3): Wed 9 Dec; the plan card is "Max · 10:12" (W3 shows the same card a week later).
// Her own rows carry her buttons (owners get a personal view); Prince's row says "not confirmed yet" (he gets a private
// card to confirm, not shown). Max's one-line reply after the approval is left out: the plan is confirmed once (the
// card turns into "✅ Plan …: 3 tasks", then the plan card itself).
//
// Viewer review 16: the opening is the whole window, sharp (her to-dos and her ask readable, 2.1 s before Max answers);
// a corner chip sets today, so the card's real foot "open until Thu 10 Dec, 10:11" reads as tomorrow; times only run
// forward (10:09 → 10:11 → 10:12 → 10:14); the plan card (the payoff) is in by 4.5 s; "+ 1 done" is highlighted with
// the counter, so the viewer sees where the task went.
//
// Voice-over (research 19): Max narrates, first person (tools/make_voice.py, W1.audio.json); each caption is the short
// form of its line and starts with it. Re-timed for the voice: "One click" lands on Approve all, "Press Done" on Done;
// the payoff (the Plans tab) holds calm for ~4 s before the end card. Her name is not spoken (pronunciation pending).
//
// Beats (ms): 0 the thread, whole window (a slow drift in) · 2100 Max's approval card arrives, the thread moves up ·
// 2600 camera to the feed · 4750 Approve all pressed · 4900 "✅ Plan "Launch to-dos": 3 tasks" · 5200 the plan card
// arrives (rows stagger) · 6250 camera on the plan card · 10450 Done pressed · 10600 the row leaves, 0 → 1 of 3 done,
// "+ 1 done", footer "Updated 10:14 (…)" · 11250 highlight on both counts · 12700 camera back to the whole window ·
// 13350 fade through to the Plans tab · 14300 slow drift in while it holds · 18100 end card.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./W1.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, chain, enter, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AppWindow, Avatar, Bubble, Btn, DayLine, Mention, Msg, PEOPLE, Roll, Swap, WIN, feedBox } from "../studio/ui";
import { AcActions, AcCard, AcFoot, AcHead, AcWhy, Tick } from "../studio/ui/approval-card";
import { CardBox, Emoji, ItemButtons } from "../studio/ui/plan-parts";
import "./W1.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  CARD_IN: 2100, CAM_A: 2600,
  CUR_IN: 4000, CUR_GO: 4050, PRESS_A: 4750, APPROVED: 4900,
  PLAN_IN: 5200, CAM_P: 6250,
  CUR2_IN: 9450, CUR2_GO: 9500, PRESS_D: 10450, DONE: 10600, HL: 11250, HL_OUT: 12300,
  CAM_W: 12700, FADE: 13350, CAM_T: 14300,          // 0.6 s less on the card after Done (fourth review)
  END: 18100,
};
// end card: Max waves and says the end line
const DURATION = T.END + KIT.endCard.voiceHoldMs;

// ---------------------------------------------------------------- voice-over (W1.audio.json)
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "ask", at: 300 },                     // "Ask me to turn your to-dos into a plan."  (her post and ask on screen)
  { id: "approve", at: T.CAM_A + 950 },       // "I ask first. One click, and it's made."  ("One click" ≈ Approve all)
  { id: "who", at: T.CAM_P + 850 },           // "Who does what, and by when."  (the plan card, camera still)
  { id: "done", at: 9100 },                   // "Finished one? Press Done, and it leaves the list."  ("Done" ≈ the press)
  { id: "tab", at: T.FADE + 750 },            // "The whole plan is also in the channel's Plans tab."
  { id: "end", at: T.END + KIT.endCard.sayMs },
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (code texts, truth sheet 1.7)
const POST = "Launch to-dos: I send Northwind the new launch date by Fri 11 Dec. Prince signs off the launch deck by Fri 18 Dec. I finish the launch post by Thu 17 Dec.";
const PLAN = "Launch to-dos";
const PLACE = "Product Planning > New models";
const FROM = `from ${PLACE}, what was said`;
// the tasks in her order (the approval card lists them as the model read them)
const TASKS = {
  n: { title: "Send Northwind the new launch date", who: "Rachitaa", day: "Fri 11 Dec" },
  d: { title: "Sign off the launch deck", who: "Prince", day: "Fri 18 Dec" },
  p: { title: "Finish the launch post", who: "Rachitaa", day: "Thu 17 Dec" },
};
const FOOT0 = "Updated 10:12 (3 tasks added, approved by Rachitaa)";
const FOOT1 = `Updated 10:14 (Rachitaa: ${TASKS.n.title} done)`;
const TODAY = "Wed 9 Dec, 10:11";

// captions (the viewer's own words for what is on screen; 1 s + chars / 15 each)
const CUES: Cue[] = [
  { text: "Turn your to-dos into a plan.", from: 150, to: AT.approve },          // one name everywhere: "plan" (fourth review)
  { text: "He asks first. One click, and it’s made.", from: AT.approve, to: AT.who },
  { text: "Who does what, by when.", from: AT.who, to: AT.done },
  { text: "Done? It leaves the list.", from: AT.done, to: T.FADE },
  { text: "The whole plan, in the channel’s Plans tab.", from: AT.tab, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
const FEED = feedBox(WIN);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + card margin 4
const AP_W = 500;                // the approval card (its rows wrap, as in Teams)
const CARD_W = 470;              // the plan card: its longest line (Prince's row) fits on one line
const GAP = 12;
const PAGE_H = WIN.h - WIN.top;  // the Plans tab has no composer
const HEAD: CSSProperties = { whiteSpace: "normal", alignItems: "flex-start", fontSize: 15, lineHeight: 1.25 };

type Mark = (k: string) => (el: HTMLElement | null) => void;
const relBox = (b: Box, r: Box): Box => ({ x: b.x - r.x, y: b.y - r.y, w: b.w, h: b.h });

/** Highlight behind words (highlight.sweep, the track's green): `p` sweeps it in from the left, `a` fades it out. */
const Hl = ({ p, a = 1, children }: { p: number; a?: number; children: ReactNode }) => {
  const c = `rgb(31 164 99 / ${0.26 * a})`;
  return <span className="w1-hl" style={{ backgroundImage: `linear-gradient(${c}, ${c})`, backgroundSize: `${100 * p}% 100%` }}>{children}</span>;
};

// ---------------------------------------------------------------- the approval card (truth 1.7, task_approval)
function ApproveAsk({ t, groups = [], okRef }: { t: number; groups?: (CSSProperties | undefined)[]; okRef?: (el: HTMLElement | null) => void }) {
  return (
    <div className="ac-in">
      <div style={groups[0]}>
        <AcHead icon="⚠️" style={HEAD}>Make the plan "{PLAN}" in {PLACE}?</AcHead>
        <AcWhy>Rachitaa asked me to.</AcWhy>
      </div>
      <div style={groups[1]}>
        <div className="w1-rows">
          {[TASKS.n, TASKS.d, TASKS.p].map((x) => <p key={x.title}>• <b>{x.title}</b> · {x.who} · {x.day} · {FROM}</p>)}
        </div>
      </div>
      <div style={groups[2]}>
        <AcFoot>Only Rachitaa can approve · open until Thu 10 Dec, 10:11</AcFoot>
        <AcActions><Btn t={t} at={T.PRESS_A} primary innerRef={okRef}>Approve all</Btn><Btn t={t}>Deny</Btn></AcActions>
      </div>
    </div>
  );
}

function ApproveDone({ t, tickAt, groups = [] }: { t: number; tickAt?: number; groups?: (CSSProperties | undefined)[] }) {
  return (
    <div className="ac-in">
      <div style={groups[0]}><AcHead icon={<Tick t={t} atMs={tickAt} size={15} />}>Plan "{PLAN}": 3 tasks</AcHead></div>
      <div style={groups[1]}><AcWhy>Approved by Rachitaa, 10:12</AcWhy></div>
    </div>
  );
}

// ---------------------------------------------------------------- the living plan card (truth 1.7, plan)
// Rachitaa's view: her own open rows carry Done / New date / Blocked. Order: open tasks by due date (tasks.order).
const KEYS0 = ["title", "sub", "sep", "r1", "r2", "r3", "foot"] as const;
const KEYS1 = ["title", "sub", "sep", "r2", "r3", "plus", "foot"] as const;
type PartKey = "title" | "sub" | "sep" | "r1" | "r2" | "r3" | "plus" | "foot";

function planPart(k: PartKey, t: number, o: { done: 0 | 1 | "live"; hl?: number; hlA?: number; doneRef?: (el: HTMLElement | null) => void }): ReactNode {
  const hl = o.hl ?? 0, hlA = o.hlA ?? 1;
  switch (k) {
    case "title": return <p className="pp-title"><Emoji>📅</Emoji> {PLAN}</p>;
    case "sub": return (
      <p className="pp-sub">
        <Hl p={hl} a={hlA}>{o.done === "live" ? <Roll t={t} at={T.DONE + 250} from={0} to={1} /> : o.done} of 3 done</Hl> · owner Rachitaa
      </p>
    );
    case "sep": return <div style={{ paddingTop: 10, paddingBottom: 2 }}><div className="pp-sep" style={{ marginTop: 0 }} /></div>;
    case "r1": return (
      <>
        <p className="pp-line">• <b>{TASKS.n.title}</b> · {TASKS.n.who} · due {TASKS.n.day}</p>
        <ItemButtons t={t} doneAt={o.done === "live" ? T.PRESS_D : undefined} doneRef={o.doneRef} />
      </>
    );
    case "r2": return (
      <>
        <p className="pp-line">• <b>{TASKS.p.title}</b> · {TASKS.p.who} · due {TASKS.p.day}</p>
        <ItemButtons t={t} />
      </>
    );
    case "r3": return <p className="pp-line">• <b>{TASKS.d.title}</b> · {TASKS.d.who} · due {TASKS.d.day} · not confirmed yet</p>;
    case "plus": return <p className="pp-small"><Hl p={hl} a={hlA}>+ 1 done</Hl></p>;
    case "foot": return (
      <p className="pp-small">
        {o.done === "live"
          ? <Swap t={t} items={[{ at: -1, node: <>{FOOT0}</> }, { at: T.DONE + 300, node: <>{FOOT1}</> }]} />
          : o.done ? FOOT1 : FOOT0}
      </p>
    );
  }
}

/** The card in one state, laid out as Teams would (measured once in the probe). */
function PlanFlow({ state, mk, prefix }: { state: 0 | 1; mk: Mark; prefix: string }) {
  const keys = state ? KEYS1 : KEYS0;
  return (
    <div ref={mk(prefix)} className="pp-card" style={{ width: CARD_W }}>
      <CardBox />
      <div className="pp-in">
        {keys.map((k) => <div key={k} ref={mk(`${prefix}_${k}`)}>{planPart(k, 0, { done: state, doneRef: k === "r1" ? mk(`${prefix}_done`) : undefined })}</div>)}
      </div>
    </div>
  );
}

interface PlanGeo { y0: Partial<Record<PartKey, number>>; y1: Partial<Record<PartKey, number>>; h0: number; h1: number }

/** The live card at t: it comes in (rows stagger), then Done: the row fades (150 ms), the rows below slide up while the
 *  box shrinks (250 ms, transform only), the counter rolls, "+ 1 done" comes in, the footer swaps. */
function PlanLive({ t, g }: { t: number; g: PlanGeo }) {
  const fade = at(t, T.DONE, 150, EASE.std);
  const col = at(t, T.DONE + 150, 250, EASE.std);
  const hl = at(t, T.HL, KIT.highlight.inMs + 350, EASE.inOut);
  const hlA = 1 - at(t, T.HL_OUT, KIT.highlight.outMs, EASE.std);
  const plusIn = enter(t, T.DONE + 330, 6, 300);
  const order: PartKey[] = ["title", "sub", "sep", "r1", "r2", "r3", "plus", "foot"];
  const inAt: Record<PartKey, number> = {
    title: T.PLAN_IN + 40, sub: T.PLAN_IN + 40, sep: T.PLAN_IN + 70, r1: T.PLAN_IN + 100, r2: T.PLAN_IN + 150,
    r3: T.PLAN_IN + 200, plus: 0, foot: T.PLAN_IN + 250,
  };
  return (
    <div className="pp-card" style={{ width: CARD_W, height: mix(g.h0, g.h1, col) }}>
      <CardBox h={mix(g.h0, g.h1, col)} />
      <div className="pp-in w1-live">
        {order.map((k) => {
          const a = g.y0[k], b = g.y1[k];
          if (k === "r1" && fade >= 1) return null;
          if (k === "plus" && t < T.DONE + 330) return null;
          const y = a !== undefined && b !== undefined ? mix(a, b, col) : (a ?? b ?? 0);
          const e = k === "plus" ? plusIn : enter(t, inAt[k], 8, 300);
          const op = Number(e.opacity) * (k === "r1" ? 1 - fade : 1);
          const dy = k === "plus" ? 6 * (1 - at(t, T.DONE + 330, 300)) : 8 * (1 - at(t, inAt[k], 300));
          return (
            <div key={k} className="w1-part" style={{ opacity: op, transform: `translateY(${y + dy}px)` }}>
              {planPart(k, t, { done: "live", hl, hlA })}
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- the channel's Plans tab (List view, read-only)
const Chevron = () => (
  <svg className="w1-pt-chev" width="14" height="14" viewBox="0 0 16 16" aria-hidden="true">
    <path d="M3.5 6 L8 10.5 L12.5 6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);
const SmallAv = ({ who }: { who: "R" | "P" }) => <span className="w1-pt-av" style={{ background: PEOPLE[who].color }}>{who}</span>;

function PlansPage({ t }: { t: number }) {
  const fill = at(t, T.FADE + 420, 800, EASE.out);
  const rows: { title: string; who: "R" | "P"; day: string; done?: boolean; note?: string }[] = [
    { title: TASKS.p.title, who: "R", day: TASKS.p.day },
    { title: TASKS.d.title, who: "P", day: TASKS.d.day, note: "not confirmed yet" },
    { title: TASKS.n.title, who: "R", day: TASKS.n.day, done: true },
  ];
  return (
    <div className="w1-pt" style={{ width: FEED.w }}>
      <div className="w1-pt-bar">
        <span className="w1-pt-max"><Avatar who="M" /></span>
        <b>Plans</b>
        <span className="w1-muted">kept up to date by Max · change tasks on the plan card</span>
        <span className="w1-pt-fl"><span className="on">All</span><span>Late or blocked</span><span>Mine</span></span>
      </div>
      <div className="w1-pt-plan">
        <div className="w1-pt-head">
          <Chevron />
          <div style={{ flex: 1 }}>
            <p className="w1-pt-title">{PLAN}</p>
            <p className="w1-muted">Owner Rachitaa</p>
          </div>
          <div className="w1-pt-prog">
            <span className="w1-pt-track"><span className="w1-pt-fill" style={{ transform: `scaleX(${fill / 3})` }} /></span>
            <span>1 of 3 done</span>
          </div>
          <Avatar who="R" />
        </div>
        <div className="w1-pt-row w1-pt-th"><span>Task</span><span>Owner</span><span>Due</span><span>Status</span></div>
        {rows.map((r) => (
          <div key={r.title} className="w1-pt-row w1-pt-td">
            <span style={r.done ? { color: "var(--ink-3)" } : undefined}>{r.title}{r.note && <small className="w1-pt-note">{r.note}</small>}</span>
            <span className="w1-pt-who"><SmallAv who={r.who} />{PEOPLE[r.who].name}</span>
            <span>{r.day}</span>
            <span><span className={`w1-badge ${r.done ? "done" : "open"}`}>{r.done ? "Done" : "Open"}</span></span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- the scene
function W1Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const H = {
    post: m.get("post", { x: 0, y: 0, w: COL, h: 100 }).h,
    reply: m.get("reply", { x: 0, y: 0, w: COL, h: 58 }).h,
    ap: m.get("ap", { x: 0, y: 0, w: AP_W, h: 280 }).h,
    apd: m.get("apd", { x: 0, y: 0, w: AP_W, h: 64 }).h,
  };
  const apBox = m.get("ap", { x: 0, y: 0, w: AP_W, h: 280 });
  const okBox = relBox(m.get("ap_ok", { x: 16, y: 230, w: 90, h: 26 }), apBox);
  const p0 = m.get("p0", { x: 0, y: 0, w: CARD_W, h: 240 });
  const p1 = m.get("p1", { x: 0, y: 0, w: CARD_W, h: 220 });
  const doneBox = relBox(m.get("p0_done", { x: 16, y: 110, w: 60, h: 28 }), p0);
  const pg: PlanGeo = { y0: {}, y1: {}, h0: p0.h, h1: p1.h };
  for (const k of KEYS0) pg.y0[k] = m.get(`p0_${k}`, { x: 0, y: p0.y, w: 0, h: 0 }).y - p0.y;
  for (const k of KEYS1) pg.y1[k] = m.get(`p1_${k}`, { x: 0, y: p1.y, w: 0, h: 0 }).y - p1.y;

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    // feed-local tops: Today · her post · her ask · Max's approval card · Max's plan card (after the approval shrank)
    const d0 = 8, post = d0 + 30 + 6;
    const reply = post + H.post + GAP;
    const ap = reply + H.reply + GAP;
    const plan = ap + NAME_H + H.apd + GAP;
    const scroll1 = Math.max(0, ap + NAME_H + H.ap + 14 - FEED.h);
    const scroll2 = Math.max(scroll1, plan + NAME_H + p0.h + 14 - FEED.h);
    const colX = FEED.x + PADX;
    // the opening: the whole window as look D draws it (logo top left, window bottom above the caption), a slow drift in
    // (a hair under 1, so the corner chip sits on the green above the window's top edge)
    const camOpen0: Cam = { z: 0.97, cx: stage.uw / 2, cy: stage.uh / 2 };
    const camOpen: Cam = { z: 0.985, cx: stage.uw / 2, cy: stage.uh / 2 };
    // A: the feed, closer: the frame's top edge on the top bar's lower edge (the bar is out of the shot, not cut
    // through), the window's bottom edge at 85.5 % of the frame (the caption sits on the green below it)
    const zA = (0.855 * stage.uh) / (WIN.y + WIN.h - FEED.y);
    const camA: Cam = { z: zA, cx: WIN.x - 6 + stage.uw / 2 / zA, cy: FEED.y + stage.uh / 2 / zA };
    // P: the plan card, closer
    const planW: Box = { x: colX, y: FEED.y + plan - scroll2, w: BODY_X + CARD_W, h: NAME_H + p0.h };
    const camP = frameBox(planW, stage, { fill: 0.93, maxZ: 1.6, screenY: 0.44 });
    // W / T: the whole window again (the Plans tab lit in the top bar), window bottom at 85.5 % of the frame, the logo
    // in the frame; then a slow drift in while the payoff holds
    const onEdge = (z: number, cx: number): Cam => ({ z, cx, cy: WIN.y + WIN.h - (0.855 * stage.uh - stage.uh / 2) / z });
    const camW = onEdge(1.02, 458);
    const camT = onEdge(1.06, 455);
    const okC = { x: colX + BODY_X + okBox.x + okBox.w * 0.78, y: FEED.y + ap - scroll1 + NAME_H + okBox.y + okBox.h * 0.62 };
    const doneC = { x: colX + BODY_X + doneBox.x + doneBox.w * 0.5, y: FEED.y + plan - scroll2 + NAME_H + doneBox.y + doneBox.h * 0.6 };
    return { d0, post, reply, ap, plan, scroll1, scroll2, camOpen0, camOpen, camA, camP, camW, camT, okC, doneC };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots: Shot[] = [
    { at: 0, cam: g.camOpen, s: { vd: 3, bounce: 0 } },        // a slow drift in on the thread
    { at: T.CAM_A, cam: g.camA, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_P, cam: g.camP },
    { at: T.CAM_W, cam: g.camW, s: { vd: 0.7, bounce: 0 } },
    { at: T.CAM_T, cam: g.camT, s: { vd: 2.6, bounce: 0 } },       // a slow drift in while the payoff holds
  ];
  const cam: Cam = camAt(t, g.camOpen0, shots);
  setMotion((tt) => camSpeed(tt, g.camOpen0, shots, stage));

  // ------------------------------------------------ the thread at t (the list moves up on message.in's spring)
  const scroll = chain(t, 0, [{ at: T.CARD_IN, to: g.scroll1 }, { at: T.PLAN_IN, to: g.scroll2 }], KIT.messageIn.spring);
  const blk = (top: number, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${top - scroll}px)${more ? " " + more : ""}`,
  });
  const cardIn = (start: number) => {
    const p = sp(t, start, KIT.cardIn.spring);
    return { op: at(t, start, KIT.cardIn.fadeMs), more: `translateY(${KIT.cardIn.dy * (1 - p)}px) scale(${mix(KIT.cardIn.scaleFrom, 1, p)})` };
  };
  const apIn = cardIn(T.CARD_IN), plIn = cardIn(T.PLAN_IN);
  const apGroups = [0, 1, 2].map((i) => enter(t, T.CARD_IN + 60 + i * KIT.cardIn.staggerMs));
  // the approval card turns into its record (screen.morph: the box shrinks around its top, the contents cross-fade)
  const morph = at(t, T.APPROVED, KIT.morph.ms, EASE.decel);
  const apH = mix(H.ap, H.apd, morph);
  const askA = 1 - at(t, T.APPROVED, 150, EASE.std);
  const doneGroups = [0, 1].map((i) => enter(t, T.APPROVED + 140 + i * KIT.cardIn.staggerMs));

  // ------------------------------------------------ the two screens (screen.fadeThrough: out 150, in 300, scale-in)
  const aOp = 1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);
  const bIn = at(t, T.FADE + 120, KIT.fadeThrough.inMs, EASE.out);
  const bScale = mix(0.96, 1, bIn);

  // ------------------------------------------------ cursors: Approve all, then Done
  const cur1 = cursorAt(t, { x: g.okC.x + 150, y: g.okC.y + 60 }, [{ at: T.CUR_GO, dur: 600, to: g.okC }]);
  const cur1A = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS_A + 260, 180, EASE.std));
  const cur2 = cursorAt(t, { x: g.doneC.x + 170, y: g.doneC.y + 70 }, [{ at: T.CUR2_GO, dur: 650, to: g.doneC }]);
  const cur2A = at(t, T.CUR2_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS_D + 260, 180, EASE.std));

  // the corner chip sets today (the card's "open until Thu 10 Dec" then reads as tomorrow); it leaves with the push-in
  const chip = at(t, 150, 300, EASE.decel) * (1 - at(t, T.CAM_A, 300, EASE.std));

  const shell = { team: "Product Planning", title: "New models", tabs: ["Posts", "Files", "Plans"] };

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* one window shell (same title, no tab underline); the two screens fade through on top of it */}
          <div className="st-abs" style={{ isolation: "isolate" }}>
            <AppWindow {...shell} on={-1} composer={<div />}>{null}</AppWindow>
          </div>

          {aOp > 0 && (
            <div className="w1-ns st-abs" style={{ opacity: aOp, isolation: "isolate" }}>
              <AppWindow {...shell} on={0} z={cam.z}>
                <div style={blk(g.d0)}><DayLine>Today</DayLine></div>
                <div style={blk(g.post)}><Msg who="R" name="Rachitaa · 10:09"><Bubble>{POST}</Bubble></Msg></div>
                <div style={blk(g.reply)}><Msg who="R" name="Rachitaa · 10:11"><Bubble><Mention /> make a plan from this</Bubble></Msg></div>
                {t >= T.CARD_IN && (
                  <div style={blk(g.ap, { opacity: apIn.op, transformOrigin: "0 0" }, apIn.more)}>
                    <Msg who="M" name="Max · 10:11">
                      <AcCard style={{ marginTop: 4, width: AP_W, height: apH, overflow: "hidden" }}>
                        {askA > 0 && (
                          <div style={{ position: "absolute", left: 0, top: 0, width: AP_W, opacity: askA,
                            filter: askA < 1 ? `blur(${2 * (1 - askA)}px)` : undefined }}>
                            <ApproveAsk t={t} groups={apGroups} />
                          </div>
                        )}
                        {t >= T.APPROVED + 140 && (
                          <div style={{ position: "absolute", left: 0, top: 0, width: AP_W }}>
                            <ApproveDone t={t} tickAt={T.APPROVED + 160} groups={doneGroups} />
                          </div>
                        )}
                      </AcCard>
                    </Msg>
                  </div>
                )}
                {t >= T.PLAN_IN && (
                  <div style={blk(g.plan, { opacity: plIn.op, transformOrigin: "0 0" }, plIn.more)}>
                    <Msg who="M" name="Max · 10:12"><div style={{ paddingTop: 4 }}><PlanLive t={t} g={pg} /></div></Msg>
                  </div>
                )}
              </AppWindow>
            </div>
          )}

          {bIn > 0 && (
            <div className="w1-ns st-abs" style={{ opacity: bIn, isolation: "isolate" }}>
              <AppWindow {...shell} on={2} z={cam.z} win={{ ...WIN, composer: 0 }} composer={<div />}>
                <div className="st-abs" style={{ width: FEED.w, height: PAGE_H, transform: bScale !== 1 ? `scale(${bScale})` : undefined,
                  transformOrigin: `${FEED.w / 2}px ${PAGE_H * 0.4}px` }}>
                  <PlansPage t={t} />
                </div>
              </AppWindow>
            </div>
          )}

          <Logo x={16} y={23} track="follow" />
          <Cursor p={cur1} t={t} pressAt={[T.PRESS_A]} opacity={cur1A} />
          <Cursor p={cur2} t={t} pressAt={[T.PRESS_D]} opacity={cur2A} />
        </Camera>
        {chip > 0 && <p className="st-when" style={{ left: 92, top: 5, opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>{TODAY}</p>}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <VoiceNote stage={stage} />
      <EndCard t={t} start={T.END} track="follow" line="From to-dos to a plan in one click." say={{ at: AT.end, file: V.end }} />

      {/* layout probe: every block in its states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("post")} style={{ width: COL }}><Msg who="R" name="Rachitaa · 10:09"><Bubble>{POST}</Bubble></Msg></div>
        <div ref={m.mark("reply")} style={{ width: COL }}><Msg who="R" name="Rachitaa · 10:11"><Bubble><Mention /> make a plan from this</Bubble></Msg></div>
        <div style={{ width: AP_W }}><AcCard innerRef={m.mark("ap")}><ApproveAsk t={0} okRef={m.mark("ap_ok")} /></AcCard></div>
        <div style={{ width: AP_W }}><AcCard innerRef={m.mark("apd")}><ApproveDone t={0} /></AcCard></div>
        <div style={{ width: CARD_W }}><PlanFlow state={0} mk={m.mark} prefix="p0" /></div>
        <div style={{ width: CARD_W }}><PlanFlow state={1} mk={m.mark} prefix="p1" /></div>
      </div>
    </>
  );
}

export const W1: ClipDef = {
  id: "W1",
  title: "A to-do list that keeps itself up to date",
  track: "follow",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "The thread: her to-dos, @Max make a plan" },
    { at: T.CARD_IN, name: "Approval card arrives" },
    { at: T.CAM_A, name: "Camera: the approval card" },
    { at: T.PRESS_A, name: "Approve all" },
    { at: T.APPROVED, name: "✅ Plan: 3 tasks" },
    { at: T.PLAN_IN, name: "Plan card arrives" },
    { at: T.CAM_P, name: "Camera: the plan card" },
    { at: T.PRESS_D, name: "Done" },
    { at: T.DONE, name: "Row leaves, 1 of 3 done, + 1 done" },
    { at: T.CAM_W, name: "Camera: the window" },
    { at: T.FADE, name: "Fade through to the Plans tab" },
    { at: T.CAM_T, name: "Camera: the plan in the tab" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 1500, 3500, 4700, 5300, 7000, 9600, 10500, 11700, 13100, 14000, 16000, 19800],
  poster: 11700,
  Scene: W1Scene,
};
