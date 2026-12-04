// Max Meeting design demo (Part 4 of docs/plans/meeting/01-overview.md): the 10 moments of how Max acts in a
// Teams meeting, played on mock data with the agreed animated character. Not wired to Max: a design to agree on.
//
//   ?view=meeting            (Next / Back / Play all; Sound = the "heard you" chime; Voice = the browser reads
//                             Max's lines, the real voice will be the local Kokoro server)
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Avatar, Button, Switch, Text, makeStyles, mergeClasses } from "@fluentui/react-components";
import {
  ArrowLeftRegular, ArrowRightRegular, CallEndRegular, ChatRegular, MicRegular, MoreHorizontalRegular,
  PauseRegular, PlayRegular, VideoRegular,
} from "@fluentui/react-icons";
import { MaxCharacter, MAX_COLOR, useReducedMotionPref, type MaxState, type MoveKind } from "./avatar/MaxCharacter";
import { MaxAvatar } from "./ui";

type Who = "prince" | "rachitaa" | "karthi" | "praga" | "max";
const NAMES: Record<Who, string> = { prince: "Prince", rachitaa: "Rachitaa", karthi: "Karthi", praga: "Praga", max: "Max" };
const COLORS = { prince: "brand", rachitaa: "magenta", karthi: "dark-red", praga: "teal" } as const;

type Msg =
  | { kind: "notice"; text: string; button?: string }
  | { kind: "status"; text: string }
  | { kind: "answer"; text: string; sources: string[] }
  | { kind: "card"; title: string; body: string; buttons: string[] }
  | { kind: "person"; who: Who; text: string };

interface Scene {
  max: MaxState;
  maxHere: boolean;
  grey: boolean;
  speaker: Who | null;
  caption: { who: Who; text: string } | null;
  chat: Msg[];
  rec: "off" | "on" | "paused";
  praga: boolean;
  dm: string | null;       // Praga's private 1:1 chat with Max
  heard: boolean;          // Max was called: his tile border stays lit (Teams style) until he is done or talked over
}

type Step = { at: number; set?: Partial<Scene>; add?: Msg; chime?: boolean; say?: string; move?: MoveKind };
interface Moment { title: string; what: string; steps: Step[] }

const START: Scene = {
  max: "idle", maxHere: false, grey: false, speaker: null, caption: null, chat: [], rec: "off", praga: false, dm: null, heard: false,
};

const ANSWER = "We moved the launch to Friday 8 January. Prince decided it on 1 December; it replaced 18 December.";

const MOMENTS: Moment[] = [
  {
    title: "Max joins", what: "His tile pops in and he waves hello; the chat says how to ask him; Teams shows recording.",
    steps: [
      { at: 300, set: { maxHere: true, max: "happy" }, move: "hello" },
      { at: 1500, set: { rec: "on" } },
      { at: 1900, add: { kind: "notice", text: "Max is listening. Say “Max, …” to ask. Max only answers when called; notes are shared with everyone here for review.", button: "Pause" } },
      { at: 3000, set: { max: "listening" } },
    ],
  },
  {
    title: "Listening", what: "Silent, but clearly listening: turns to whoever talks, reacts to their voice, nods at their pauses.",
    steps: [
      { at: 200, set: { speaker: "rachitaa", caption: { who: "rachitaa", text: "Northwind asked again about the delivery date for the first batch." } } },
      { at: 3300, set: { speaker: null } },
      { at: 3900, set: { speaker: "karthi", caption: { who: "karthi", text: "The parts look fine on our side, we just need the final date." } } },
      { at: 6900, set: { speaker: null } },
      { at: 7500, set: { speaker: "prince", caption: { who: "prince", text: "Okay. Let's settle the date today, then." } } },
      { at: 9600, set: { speaker: null, caption: null } },
    ],
  },
  {
    title: "Hears “Max, …”", what: "He perks up and looks at the speaker; his tile lights orange. No “Yes?”: the speaker is not interrupted.",
    steps: [
      { at: 200, set: { speaker: "prince", caption: { who: "prince", text: "Max," } } },
      { at: 450, set: { max: "listening", heard: true }, chime: true, move: "perk" },
      { at: 1300, set: { caption: { who: "prince", text: "Max, what did we decide about the launch date?" } } },
      { at: 3000, set: { speaker: null } },
    ],
  },
  {
    title: "Thinking", what: "A thinking look; after about 2 seconds he says “One moment” once; the chat shows what he is doing.",
    steps: [
      { at: 100, set: { max: "thinking", caption: null, heard: true } },
      { at: 400, add: { kind: "status", text: "Checking the decisions log…" } },
      { at: 2000, set: { max: "speaking", caption: { who: "max", text: "One moment…" } }, say: "One moment." },
      { at: 3000, set: { max: "thinking", caption: null } },
      { at: 4200, set: {} },
    ],
  },
  {
    title: "Answers", what: "Speaks 1-2 sentences; the full answer with sources goes to the meeting chat.",
    steps: [
      { at: 100, set: { max: "speaking", speaker: "max", caption: { who: "max", text: ANSWER } }, say: ANSWER },
      { at: 500, add: { kind: "answer", text: `${ANSWER} Parts arrive three weeks before (mid December); the launch post goes out one week before.`, sources: ["Decisions log · 1 Dec", "Launch timeline.docx", "New models · Prince, 1 Dec"] } },
      { at: 7200, set: { max: "listening", speaker: null, caption: null, heard: false } },
    ],
  },
  {
    title: "Someone talks over him", what: "He stops at once with a small “oops” and listens. The full answer is still in the chat.",
    steps: [
      { at: 100, set: { speaker: "karthi", caption: { who: "karthi", text: "Max, and when do the parts arrive?" } } },
      { at: 350, set: { heard: true }, chime: true, move: "perk" },
      { at: 2000, set: { speaker: "max", max: "speaking", caption: { who: "max", text: "Parts arrive three weeks before the launch, so around the middle of" } }, say: "Parts arrive three weeks before the launch, so around the middle of December, and" },
      { at: 3600, set: { speaker: "prince", max: "listening", heard: false, caption: { who: "prince", text: "Sorry, quick one before I forget…" } }, say: "", move: "oops" },
      { at: 3800, add: { kind: "answer", text: "Parts arrive three weeks before the launch: around Fri 18 December.", sources: ["Launch timeline.docx"] } },
      { at: 6400, set: { speaker: null, caption: null } },
    ],
  },
  {
    title: "“Max, note that…”", what: "A small nod, one short line, and a card in the chat to confirm. Nothing is saved before that.",
    steps: [
      { at: 100, set: { speaker: "prince", caption: { who: "prince", text: "Max, note that: Rachitaa sends Northwind the new date by Friday." } } },
      { at: 350, set: { heard: true }, chime: true, move: "perk" },
      { at: 2800, set: { speaker: null, max: "happy", caption: null }, move: "nod" },
      { at: 3600, set: { speaker: "max", max: "speaking", caption: { who: "max", text: "I've put it in the chat to confirm." } }, say: "I've put it in the chat to confirm." },
      { at: 3900, add: { kind: "card", title: "Task: tell Northwind the new launch date", body: "Rachitaa · due Fri 11 Dec · said by Prince", buttons: ["Confirm", "Edit"] } },
      { at: 5900, set: { speaker: null, max: "listening", caption: null, heard: false } },
    ],
  },
  {
    title: "Paused", what: "Someone presses Pause: grey and asleep; nothing is heard or kept until Resume, then he stretches awake.",
    steps: [
      { at: 200, add: { kind: "person", who: "rachitaa", text: "(pressed Pause)" } },
      { at: 500, set: { max: "sleepy", grey: true, rec: "paused" } },
      { at: 700, add: { kind: "notice", text: "Paused by Rachitaa. Max hears nothing until someone presses Resume.", button: "Resume" } },
      { at: 2200, set: { speaker: "rachitaa", caption: { who: "rachitaa", text: "(an off-the-record talk: Max does not hear it)" } } },
      { at: 5400, set: { speaker: null, caption: null } },
      { at: 5800, add: { kind: "person", who: "rachitaa", text: "(pressed Resume)" } },
      { at: 6100, set: { max: "happy", grey: false, rec: "on" }, move: "stretch", add: { kind: "notice", text: "Resumed by Rachitaa. Max is listening again." } },
      { at: 7800, set: { max: "listening" } },
    ],
  },
  {
    title: "Someone joins late", what: "Nothing in the room. Praga gets “what you missed” in his own chat with Max.",
    steps: [
      { at: 300, set: { praga: true } },
      { at: 1600, set: { dm: "You joined 12 min late. So far: the launch is Fri 8 Jan (decided 1 Dec); Rachitaa tells Northwind by Friday; parts arrive around 18 Dec. Full notes after the meeting." } },
      { at: 6500, set: {} },
    ],
  },
  {
    title: "Meeting ends", what: "He waves goodbye and his tile leaves; the organizer gets the notes to review before anything is saved.",
    steps: [
      { at: 200, set: { dm: null, max: "happy" } },
      { at: 800, move: "bye" },
      { at: 1900, set: { maxHere: false, rec: "off" } },
      { at: 2700, add: { kind: "card", title: "Notes ready to review (Prince only)", body: "1 decision confirmed · 1 task confirmed · summary of 32 min. Nothing is shared until you approve.", buttons: ["Review notes"] } },
    ],
  },
];

function sceneBefore(k: number): Scene {
  let s = START;
  for (let i = 0; i < k; i++) for (const st of MOMENTS[i].steps) s = apply(s, st);
  return s;
}

function apply(s: Scene, st: Step): Scene {
  let chat = s.chat;
  if (st.add) {                                       // the "Checking..." line turns into the answer (Teams streaming)
    const last = chat[chat.length - 1];
    chat = st.add.kind === "answer" && last?.kind === "status" ? [...chat.slice(0, -1), st.add] : [...chat, st.add];
  }
  return { ...s, ...(st.set ?? {}), chat };
}

function chime() {
  try {
    const ctx = new AudioContext();
    [[880, 0], [1320, 0.11]].forEach(([f, t]) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, ctx.currentTime + t);
      g.gain.exponentialRampToValueAtTime(0.12, ctx.currentTime + t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + t + 0.35);
      o.connect(g).connect(ctx.destination); o.start(ctx.currentTime + t); o.stop(ctx.currentTime + t + 0.4);
    });
    setTimeout(() => ctx.close(), 900);
  } catch { /* no audio: fine */ }
}

/** A person's voice loudness while they talk (cartoon: syllables with small gaps); Max listens to it. */
function personVoice(t: number) {
  const ph = t * 4.4 + 0.5 * Math.sin(t * 0.8), i = Math.floor(ph), u = ph - i;
  const r = Math.sin(i * 91.7 + 17.3) * 43758.5453, h = r - Math.floor(r);
  return h < 0.08 ? 0.05 : (0.45 + 0.55 * h) * Math.sin(Math.PI * u) ** 0.7;
}

const STAGE = "#1b1a19", TILE = "#2b2a29";
const EASE_OUT = "cubic-bezier(0.22, 1, 0.36, 1)";
const SPRING = "cubic-bezier(0.34, 1.56, 0.64, 1)";      // a small overshoot
const NO_MOTION = "@media (prefers-reduced-motion: reduce)";
const useStyles = makeStyles({
  page: { flex: 1, display: "flex", flexDirection: "column", backgroundColor: STAGE, color: "#fff", minHeight: 0 },
  top: { display: "flex", alignItems: "center", gap: "14px", padding: "10px 18px", borderBottom: "1px solid #3b3a39" },
  rec: { display: "flex", alignItems: "center", gap: "6px", padding: "3px 10px", borderRadius: "999px", fontSize: "12px", backgroundColor: "#3b1e1e", color: "#ffb3b3" },
  dot: { width: "8px", height: "8px", borderRadius: "50%", backgroundColor: "#e74856" },
  paused: { backgroundColor: "#3b3a39", color: "#d2d0ce" },
  body: { flex: 1, display: "flex", minHeight: 0 },
  stage: { flex: 1, display: "flex", flexDirection: "column", padding: "16px", gap: "12px", minWidth: 0 },
  grid: { flex: 1, display: "grid", gridAutoRows: "1fr", gap: "12px", minHeight: 0 },
  tile: {
    position: "relative", backgroundColor: TILE, borderRadius: "10px", display: "flex", alignItems: "center",
    justifyContent: "center", border: "2px solid transparent", transitionProperty: "border-color, box-shadow, opacity, transform, filter",
    transitionDuration: "250ms", transitionTimingFunction: EASE_OUT, overflow: "hidden",
    [NO_MOTION]: { transitionDuration: "1ms", animationDuration: "1ms" },
  },
  talking: { border: "2px solid #6264a7" },
  inner: { position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center" },   // FLIP counter-scales this
  // a person joins: the tile rises in (the others make room, see the FLIP in MeetingDemo)
  tileIn: {
    animationName: { from: { opacity: 0, transform: "translateY(28px) scale(0.86)" }, to: { opacity: 1, transform: "none" } },
    animationDuration: "520ms", animationTimingFunction: SPRING, animationFillMode: "backwards", animationDelay: "120ms",
  },
  maxTile: { background: "radial-gradient(circle at 50% 45%, #3a2a20 0%, #2b2a29 70%)" },
  maxLit: { border: `2px solid ${MAX_COLOR}`, boxShadow: `inset 0 0 0 1px ${MAX_COLOR}` },   // Teams-style (3 px): called or speaking
  // Max joins: the tile pops in with a small overshoot (the character's own hello plays inside)
  maxIn: {
    animationName: {
      "0%": { opacity: 0, transform: "scale(0.55)" },
      "55%": { opacity: 1, transform: "scale(1.05)" },
      "78%": { transform: "scale(0.985)" },
      "100%": { opacity: 1, transform: "scale(1)" },
    },
    animationDuration: "650ms", animationTimingFunction: EASE_OUT, animationFillMode: "backwards",
  },
  // paused: dims and desaturates slowly, like falling asleep; Resume brings the colour back a little faster
  grey: { filter: "grayscale(1) brightness(0.8)", opacity: 0.6, transitionDuration: "900ms" },
  awake: { transitionDuration: "600ms" },
  // Max leaves: shrinks away and fades after his wave
  gone: { opacity: 0, transform: "scale(0.6)", transitionDuration: "520ms", transitionTimingFunction: "cubic-bezier(0.55, 0, 0.75, 0.3)" },
  name: { position: "absolute", left: "10px", bottom: "8px", fontSize: "12px", padding: "2px 8px", borderRadius: "4px", backgroundColor: "rgba(0,0,0,0.55)" },
  caption: { minHeight: "44px", display: "flex", alignItems: "center", justifyContent: "center", gap: "8px", fontSize: "15px", color: "#f3f2f1", textAlign: "center" },
  capWho: { fontWeight: 600, color: "#c7c6f4" },
  capMax: { color: "#ffb27a" },
  bar: { display: "flex", justifyContent: "center", gap: "8px" },
  barBtn: { minWidth: "40px", color: "#fff" },
  side: { width: "380px", display: "flex", flexDirection: "column", borderLeft: "1px solid #3b3a39", backgroundColor: "#252423" },
  sideHead: { padding: "12px 16px", fontWeight: 600, borderBottom: "1px solid #3b3a39" },
  chat: { flex: 1, overflowY: "auto", padding: "12px", display: "flex", flexDirection: "column", gap: "10px" },
  msg: { display: "flex", gap: "8px", alignItems: "flex-start", animationName: { from: { opacity: 0, transform: "translateY(6px)" }, to: { opacity: 1, transform: "none" } }, animationDuration: "250ms" },
  bubble: { backgroundColor: "#323130", borderRadius: "6px", padding: "8px 10px", fontSize: "13px", lineHeight: "18px", flex: 1 },
  status: { fontSize: "12px", color: "#c8c6c4", fontStyle: "italic" },
  chips: { display: "flex", flexWrap: "wrap", gap: "4px", marginTop: "6px" },
  chip: { fontSize: "11px", padding: "1px 6px", borderRadius: "4px", backgroundColor: "#3b3a39", color: "#d2d0ce" },
  cardTitle: { fontWeight: 600, marginBottom: "2px" },
  btns: { display: "flex", gap: "6px", marginTop: "8px" },
  dm: {
    position: "absolute", right: "396px", top: "16px", width: "340px", backgroundColor: "#fff", color: "#242424",
    borderRadius: "10px", boxShadow: "0 12px 32px rgba(0,0,0,0.45)", padding: "12px 14px", fontSize: "13px", lineHeight: "18px",
    opacity: 0, transform: "translateX(48px) scale(0.96)", pointerEvents: "none",
    transitionProperty: "opacity, transform", transitionDuration: "320ms", transitionTimingFunction: "ease-in",
    [NO_MOTION]: { transitionDuration: "1ms" },
  },
  dmShow: { opacity: 1, transform: "none", pointerEvents: "auto", transitionDuration: "560ms", transitionTimingFunction: SPRING },
  dmHead: { display: "flex", alignItems: "center", gap: "10px", fontWeight: 600, marginBottom: "6px" },
  dmFace: { flexShrink: 0, width: "52px", height: "52px", display: "flex", alignItems: "center", justifyContent: "center", borderRadius: "50%", backgroundColor: "#fff1e8" },
  dmSub: { display: "block", fontWeight: 400, fontSize: "11px", color: "#616161" },
  controls: {
    display: "flex", alignItems: "center", gap: "12px", padding: "10px 18px", backgroundColor: "#faf9f8", color: "#242424",
    borderTop: "3px solid " + MAX_COLOR,
  },
  ctlTitle: { flex: 1, minWidth: 0 },
});

export function MeetingDemo() {
  const s = useStyles();
  const [k, setK] = useState(0);
  const [scene, setScene] = useState<Scene>(START);
  const [auto, setAuto] = useState(false);
  const [run, setRun] = useState(0);          // Replay: the same moment again
  const [sound, setSound] = useState(true);
  const [voice, setVoice] = useState(true);
  const opts = useRef({ sound, voice });
  opts.current = { sound, voice };
  const chatEnd = useRef<HTMLDivElement>(null);
  // Max talks exactly while his voice plays: from the start of the voice until it really ends (never idle mid-sentence)
  const [voiceOn, setVoiceOn] = useState(false);
  const utt = useRef(0);
  const speak = (text: string) => {
    const id = ++utt.current;
    window.speechSynthesis?.cancel();
    if (!text || !("speechSynthesis" in window)) { setVoiceOn(false); return; }
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 1.05;
    u.onend = u.onerror = () => { if (utt.current === id) setVoiceOn(false); };
    setVoiceOn(true);
    window.speechSynthesis.speak(u);
  };

  // in-between moves of the character (hello, perk, oops, stretch, bye, nod): a new key plays the move once
  const [move, setMove] = useState<{ kind: MoveKind; key: number }>();
  const moveKey = useRef(0);

  useEffect(() => {                                   // play moment k from the scene before it
    let cur = sceneBefore(k);
    setScene(cur);
    utt.current++;
    setVoiceOn(false);
    window.speechSynthesis?.cancel();
    const timers = MOMENTS[k].steps.map((st) => window.setTimeout(() => {
      cur = apply(cur, st);
      setScene(cur);
      if (st.chime && opts.current.sound) chime();
      if (st.say !== undefined && opts.current.voice) speak(st.say);
      if (st.move) setMove({ kind: st.move, key: ++moveKey.current });
    }, st.at));
    const last = Math.max(...MOMENTS[k].steps.map((st) => st.at));
    if (auto && k < MOMENTS.length - 1) timers.push(window.setTimeout(() => setK(k + 1), last + 1800));
    return () => timers.forEach(clearTimeout);
  }, [k, auto, run]);

  // the voice in the room right now (whoever talks), ~30 times a second; Max reacts to it while listening
  const [room, setRoom] = useState(0);
  const talker = scene.speaker && scene.speaker !== "max" ? scene.speaker : null;
  useEffect(() => {
    if (!talker) { setRoom(0); return; }
    const t0 = performance.now();
    let raf = 0, last = 0;
    const tick = (now: number) => {
      if (now - last > 33) { last = now; setRoom(personVoice((now - t0) / 1000)); }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [talker, scene.caption?.text]);

  useEffect(() => { chatEnd.current?.scrollIntoView({ behavior: "smooth" }); }, [scene.chat.length]);

  const people = useMemo(() => (["prince", "rachitaa", "karthi", ...(scene.praga ? ["praga"] : [])] as Who[]), [scene.praga]);
  const m = MOMENTS[k];
  const byVoice = voice && "speechSynthesis" in window;       // with the voice on, the voice decides when he talks
  const maxState: MaxState = byVoice ? (voiceOn ? "speaking" : scene.max === "speaking" ? "listening" : scene.max) : scene.max;
  const maxTalks = maxState === "speaking";
  // where the talker's tile is, seen from Max's tile (Max is the last tile in the grid)
  const cols = people.length + 1 <= 4 ? 2 : 3;
  const gaze = useMemo(() => {
    const i = talker ? people.indexOf(talker) : -1;
    if (i < 0 || scene.grey) return null;
    const mi = people.length, dx = (i % cols) - (mi % cols), dy = Math.floor(mi / cols) - Math.floor(i / cols);
    const n = Math.max(1, Math.hypot(dx, dy));
    return { x: dx / n, y: dy / n };
  }, [talker, people, cols, scene.grey]);
  const hearing = maxState === "listening" && !scene.grey ? room : 0;

  // FLIP: when someone joins, the grid reflows; every tile glides from its old place and size to the new one
  const reduced = useReducedMotionPref();
  const tiles = useRef(new Map<string, HTMLDivElement>());
  const rects = useRef(new Map<string, DOMRect>());
  const measure = () => {
    const m = new Map<string, DOMRect>();
    tiles.current.forEach((el, id) => { if (el.isConnected) m.set(id, el.getBoundingClientRect()); });
    return m;
  };
  // the old places are read while rendering the change, before React touches the DOM (so they are never stale)
  const lastLen = useRef(people.length);
  if (lastLen.current !== people.length) { lastLen.current = people.length; rects.current = measure(); }
  useLayoutEffect(() => {
    const now = measure();
    if (!reduced) now.forEach((r, id) => {
      const was = rects.current.get(id), el = tiles.current.get(id);
      if (!was || !el || (Math.abs(was.left - r.left) < 1 && Math.abs(was.top - r.top) < 1 && Math.abs(was.width - r.width) < 1)) return;
      // the tile moves and resizes; its content is counter-scaled (and kept centred) so avatars never squash
      const outer: Keyframe[] = [], inner: Keyframe[] = [];
      for (let i = 0; i <= 16; i++) {
        const e = 1 - (1 - i / 16) ** 3, lerp = (a: number) => a + (1 - a) * e;
        const sx = lerp(was.width / r.width), sy = lerp(was.height / r.height);
        const dx = (was.left - r.left) * (1 - e), dy = (was.top - r.top) * (1 - e);
        outer.push({ transformOrigin: "0 0", transform: `translate(${dx}px, ${dy}px) scale(${sx}, ${sy})` });
        inner.push({ transformOrigin: "0 0", transform: `translate(${(r.width * (sx - 1)) / (2 * sx)}px, ${(r.height * (sy - 1)) / (2 * sy)}px) scale(${1 / sx}, ${1 / sy})` });
      }
      el.animate(outer, { duration: 520, easing: "linear" });
      el.firstElementChild?.animate(inner, { duration: 520, easing: "linear" });
    });
    rects.current = new Map();
  }, [people.length, reduced]);
  const tileRef = (id: string) => (el: HTMLDivElement | null) => { if (el) tiles.current.set(id, el); else tiles.current.delete(id); };

  // Praga's private message: stays mounted after it is closed, so it can slide out
  const lastDm = useRef<string | null>(null);
  if (scene.dm) lastDm.current = scene.dm;

  return (
    <div className={s.page} data-testid="meeting-demo">
      <div className={s.top}>
        <Text weight="semibold">Launch sync · Product Planning</Text>
        <Text size={200} style={{ color: "#c8c6c4" }}>32:10</Text>
        {scene.rec !== "off" && (
          <span className={mergeClasses(s.rec, scene.rec === "paused" && s.paused)} data-testid="rec">
            {scene.rec === "on" ? <span className={s.dot} /> : <PauseRegular />}
            {scene.rec === "on" ? "Recording · Max is listening" : "Max paused · nothing is heard"}
          </span>
        )}
      </div>
      <div className={s.body} style={{ position: "relative" }}>
        <div className={s.stage}>
          <div className={s.grid} style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
            {people.map((p) => (
              <div key={p} ref={tileRef(p)} className={mergeClasses(s.tile, p === "praga" && s.tileIn, scene.speaker === p && s.talking)} data-testid={`tile-${p}`}>
                <div className={s.inner}>
                  <Avatar name={NAMES[p]} color={COLORS[p as keyof typeof COLORS]} size={96} />
                  <span className={s.name}>{NAMES[p]}{scene.speaker === p ? " · speaking" : ""}</span>
                </div>
              </div>
            ))}
            <div ref={tileRef("max")} data-testid="max-tile" data-state={maxState} className={mergeClasses(s.tile, s.maxTile,
              (maxTalks || scene.heard) && !scene.grey && s.maxLit, scene.grey ? s.grey : s.awake, scene.maxHere ? s.maxIn : s.gone)}>
              <div className={s.inner}>
                <MaxCharacter state={maxState} size={220} listenStyle="ripple" level={maxState === "listening" ? hearing : undefined} gaze={gaze} move={move} />
                <span className={s.name}>Max (bot){scene.grey ? " · paused" : maxState === "thinking" ? " · thinking" : maxTalks ? " · speaking" : scene.maxHere ? " · listening" : ""}</span>
              </div>
            </div>
          </div>
          <div className={s.caption} data-testid="caption">
            {scene.caption && <>
              <span className={mergeClasses(s.capWho, scene.caption.who === "max" && s.capMax)}>{NAMES[scene.caption.who]}:</span>
              <span>{scene.caption.text}</span>
            </>}
          </div>
          <div className={s.bar}>
            {[MicRegular, VideoRegular, ChatRegular, MoreHorizontalRegular].map((I, i) => <Button key={i} appearance="subtle" className={s.barBtn} icon={<I />} />)}
            <Button appearance="primary" icon={<CallEndRegular />} style={{ backgroundColor: "#c4314b" }}>Leave</Button>
          </div>
        </div>
        <div className={s.side}>
          <div className={s.sideHead}>Meeting chat</div>
          <div className={s.chat} data-testid="meeting-chat">
            {scene.chat.map((c, i) => <ChatMsg key={i} c={c} />)}
            <div ref={chatEnd} />
          </div>
        </div>
        {lastDm.current && (
          <div className={mergeClasses(s.dm, !!scene.dm && s.dmShow)} data-testid="dm" aria-hidden={!scene.dm}>
            <div className={s.dmHead}>
              <span className={s.dmFace}><MaxCharacter state={scene.dm ? "happy" : "idle"} size={46} interactive={false} /></span>
              <span>Max<span className={s.dmSub}>In Praga's own chat · only he sees this</span></span>
            </div>
            {lastDm.current}
          </div>
        )}
      </div>
      <div className={s.controls}>
        <Button icon={<ArrowLeftRegular />} disabled={k === 0} onClick={() => { setAuto(false); setK(k - 1); }}>Back</Button>
        <div className={s.ctlTitle}>
          <Text weight="semibold">{k + 1} / {MOMENTS.length} · {m.title}</Text>
          <Text block size={200} style={{ color: "#605e5c" }}>{m.what}</Text>
        </div>
        <Button appearance="subtle" onClick={() => { setAuto(false); setRun((r) => r + 1); }}>Replay</Button>
        <Button icon={auto ? <PauseRegular /> : <PlayRegular />} onClick={() => { if (!auto && k === MOMENTS.length - 1) setK(0); setAuto(!auto); }}>{auto ? "Stop" : "Play all"}</Button>
        <Button appearance="primary" icon={<ArrowRightRegular />} iconPosition="after" disabled={k === MOMENTS.length - 1} onClick={() => { setAuto(false); setK(k + 1); }}>Next moment</Button>
        <Switch checked={sound} onChange={(_, d) => setSound(d.checked)} label="Chime" />
        <Switch checked={voice} onChange={(_, d) => setVoice(d.checked)} label="Voice" />
      </div>
    </div>
  );
}

function ChatMsg({ c }: { c: Msg }) {
  const s = useStyles();
  if (c.kind === "person") {
    return <div className={s.msg}><Avatar name={NAMES[c.who]} color={COLORS[c.who as keyof typeof COLORS]} size={28} />
      <div className={s.bubble}><Text size={200} weight="semibold" block>{NAMES[c.who]}</Text>{c.text}</div></div>;
  }
  return (
    <div className={s.msg}>
      <MaxAvatar size={28} />
      <div className={s.bubble}>
        <Text size={200} weight="semibold" block>Max</Text>
        {c.kind === "status" && <span className={s.status}>{c.text}</span>}
        {c.kind === "notice" && <>{c.text}{c.button && <div className={s.btns}><Button size="small">{c.button}</Button></div>}</>}
        {c.kind === "answer" && <>{c.text}<div className={s.chips}>{c.sources.map((x) => <span key={x} className={s.chip}>{x}</span>)}</div>
          <Text size={100} block style={{ color: "#a19f9d", marginTop: 4 }}>AI generated</Text></>}
        {c.kind === "card" && <><div className={s.cardTitle}>{c.title}</div><div>{c.body}</div>
          <div className={s.btns}>{c.buttons.map((b, i) => <Button key={b} size="small" appearance={i === 0 ? "primary" : "secondary"}>{b}</Button>)}</div></>}
      </div>
    </div>
  );
}
