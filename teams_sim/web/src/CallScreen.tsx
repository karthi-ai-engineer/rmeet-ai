// The call page (Step 12, simulator): a Teams meeting call with Max in it. ?view=call&event=<calendar id>; the
// Calendar's Join opens it. Lobby -> Join (the audio starts on that click) -> tiles for the people in the call and
// Max (the agreed character: ripple while listening; heard = pop up + orange border + chime; joins with a wave),
// your mic to the call as 16 kHz frames (muted while any voice plays, a [calls] setting), everyone's voice played,
// "make someone say…" (simulated people speak through the local voice server) and a developer panel: what Max heard.
// Step 12b: Max answers out loud (his mouth follows his voice), the panel shows "Max said …", and when someone talks
// over him (clear) his voice stops at once. The side pane has the meeting's Chat (the normal chat view, so Max's answers,
// cards and buttons work as in Chat) and the developer view "What Max heard".
// Step 13a: Max can be paused (Pause / Resume on his card in the Chat). Max drives it with his face: asleep = paused
// (his tile sleeps, "Max (bot) · paused", a calm banner "Max is paused · nothing is heard", the pill says so), then
// listening + stretch when someone resumes.
import { useEffect, useMemo, useRef, useState } from "react";
import {
  Avatar, Badge, Button, FluentProvider, Input, Select, Spinner, Tab, TabList, Text, makeStyles, mergeClasses, teamsDarkTheme,
} from "@fluentui/react-components";
import { ArrowLeftRegular, CallEndRegular, MicOffRegular, MicRegular, Send20Regular, WeatherMoonRegular } from "@fluentui/react-icons";
import { MaxCharacter, MAX_COLOR, type MaxState, type MoveKind } from "./avatar/MaxCharacter";
import { ChatScreen } from "./ChatScreen";
import type { PersonId } from "./mock";
import { ApiError, api, callApi, useLive, type ApiCallLobby, type ApiChat, type ApiHeardLine, type ApiSaidLine, type CallEvent, type CallPerson, type MaxFace, type MaxPresence } from "./api";
import { MAX_LANE, chime, clearLane, newCallContext, play, startCallAudio, type CallAudio } from "./call/audio";

const STAGE = "#1b1a19", TILE = "#2b2a29", LINE = "#3b3a39";
const NIGHT = "#262a3d", NIGHT_LINE = "#3a4060", NIGHT_TEXT = "#c9cff5";   // paused: calm night blues
const EASE_OUT = "cubic-bezier(0.22, 1, 0.36, 1)";
const SPRING = "cubic-bezier(0.34, 1.56, 0.64, 1)";
const NO_MOTION = "@media (prefers-reduced-motion: reduce)";
const TALKING = 0.012;                 // display mechanics: a lane louder than this lights its tile
const COLORS = ["brand", "magenta", "dark-red", "teal", "lavender", "peach", "forest", "cornflower"] as const;

const useStyles = makeStyles({
  page: { flex: 1, display: "flex", flexDirection: "column", backgroundColor: STAGE, color: "#fff", minHeight: 0, minWidth: 0 },
  top: { display: "flex", alignItems: "center", gap: "14px", padding: "10px 18px", borderBottom: `1px solid ${LINE}`, minHeight: "28px" },
  rec: {
    display: "flex", alignItems: "center", gap: "6px", padding: "3px 10px", borderRadius: "999px", fontSize: "12px", backgroundColor: "#3b1e1e", color: "#ffb3b3",
    transitionProperty: "background-color, color", transitionDuration: "600ms", transitionTimingFunction: EASE_OUT,
    [NO_MOTION]: { transitionDuration: "1ms" },
  },
  recPaused: { backgroundColor: NIGHT, color: NIGHT_TEXT },
  recText: {
    animationName: { from: { opacity: 0, transform: "translateY(3px)" }, to: { opacity: 1, transform: "none" } }, animationDuration: "320ms", animationTimingFunction: EASE_OUT,
    [NO_MOTION]: { animationDuration: "1ms" },
  },
  dot: {
    width: "8px", height: "8px", borderRadius: "50%", backgroundColor: "#e74856",
    transitionProperty: "background-color", transitionDuration: "600ms", [NO_MOTION]: { transitionDuration: "1ms" },
  },
  dotPaused: { backgroundColor: "#8890c4" },
  // the paused banner: opens and closes smoothly (its row grows from 0; the stage's gap is taken back while closed)
  bannerRow: {
    display: "grid", gridTemplateRows: "0fr", marginBottom: "-12px", opacity: 0,
    transitionProperty: "grid-template-rows, margin-bottom, opacity", transitionDuration: "450ms", transitionTimingFunction: EASE_OUT,
    [NO_MOTION]: { transitionDuration: "1ms" },
  },
  bannerOpen: { gridTemplateRows: "1fr", marginBottom: "0px", opacity: 1 },
  bannerClip: { overflow: "hidden", minHeight: 0 },
  banner: {
    display: "flex", alignItems: "center", gap: "12px", padding: "9px 14px", borderRadius: "10px",
    backgroundColor: NIGHT, border: `1px solid ${NIGHT_LINE}`, color: NIGHT_TEXT, fontSize: "13px",
  },
  moon: {
    display: "flex", alignItems: "center", justifyContent: "center", width: "28px", height: "28px", borderRadius: "50%",
    backgroundColor: "#323858", color: "#dfe3ff", fontSize: "16px", flexShrink: 0,
    animationName: { "0%, 100%": { opacity: 0.75 }, "50%": { opacity: 1 } }, animationDuration: "4s", animationIterationCount: "infinite", animationTimingFunction: "ease-in-out",
    [NO_MOTION]: { animationName: "none" },
  },
  bannerHint: { color: "#9aa1cc", fontSize: "12px", marginLeft: "auto" },
  muted: { color: "#c8c6c4", fontSize: "12px" },
  body: { flex: 1, display: "flex", minHeight: 0 },
  stage: { flex: 1, display: "flex", flexDirection: "column", padding: "16px", gap: "12px", minWidth: 0 },
  grid: { flex: 1, display: "grid", gridAutoRows: "1fr", gap: "12px", minHeight: 0 },
  tile: {
    position: "relative", backgroundColor: TILE, borderRadius: "10px", display: "flex", alignItems: "center",
    justifyContent: "center", border: "3px solid transparent", overflow: "hidden", minHeight: "120px",
    transitionProperty: "border-color, box-shadow, opacity, transform", transitionDuration: "250ms", transitionTimingFunction: EASE_OUT,
    [NO_MOTION]: { transitionDuration: "1ms", animationDuration: "1ms" },
  },
  tileIn: {
    animationName: { from: { opacity: 0, transform: "translateY(24px) scale(0.9)" }, to: { opacity: 1, transform: "none" } },
    animationDuration: "480ms", animationTimingFunction: SPRING, animationFillMode: "backwards",
  },
  talking: { border: "3px solid #7f85f5" },
  maxTile: { background: "radial-gradient(circle at 50% 45%, #3a2a20 0%, #2b2a29 70%)" },
  // asleep (paused): a night sky fades over his warm tile; he stays above it
  night: {
    position: "absolute", inset: 0, pointerEvents: "none", opacity: 0,
    background: "radial-gradient(circle at 50% 45%, #2c3150 0%, #23263a 70%)",
    transitionProperty: "opacity", transitionDuration: "900ms", transitionTimingFunction: EASE_OUT,
    [NO_MOTION]: { transitionDuration: "1ms" },
  },
  nightOn: { opacity: 1 },
  above: { position: "relative", display: "flex" },
  maxLit: { border: `3px solid ${MAX_COLOR}` },
  maxIn: {
    animationName: {
      "0%": { opacity: 0, transform: "scale(0.55)" }, "55%": { opacity: 1, transform: "scale(1.05)" },
      "78%": { transform: "scale(0.985)" }, "100%": { opacity: 1, transform: "scale(1)" },
    },
    animationDuration: "650ms", animationTimingFunction: EASE_OUT, animationFillMode: "backwards",
  },
  gone: { opacity: 0, transform: "scale(0.6)", transitionDuration: "520ms", transitionTimingFunction: "cubic-bezier(0.55, 0, 0.75, 0.3)", transitionDelay: "500ms" },
  name: { position: "absolute", left: "10px", bottom: "8px", fontSize: "12px", padding: "2px 8px", borderRadius: "4px", backgroundColor: "rgba(0,0,0,0.55)", display: "flex", alignItems: "center", gap: "4px" },
  notice: { textAlign: "center", color: "#c8c6c4", fontSize: "13px", minHeight: "20px" },
  bar: { display: "flex", justifyContent: "center", alignItems: "center", gap: "10px" },
  leave: { backgroundColor: "#c4314b", ":hover": { backgroundColor: "#a4262c" } },
  side: { width: "420px", flexShrink: 0, display: "flex", flexDirection: "column", borderLeft: `1px solid ${LINE}`, backgroundColor: "#252423", minHeight: 0 },
  section: { padding: "12px 16px", borderBottom: `1px solid ${LINE}`, display: "flex", flexDirection: "column", gap: "8px" },
  sideHead: { display: "flex", alignItems: "center", gap: "8px", fontWeight: 600 },
  tabs: { padding: "4px 8px 0", borderBottom: `1px solid ${LINE}`, flexShrink: 0 },
  tabPane: { flex: 1, display: "flex", flexDirection: "column", minHeight: 0 },
  unreadDot: {
    display: "inline-block", width: "7px", height: "7px", borderRadius: "50%", backgroundColor: MAX_COLOR, marginLeft: "6px",
    verticalAlign: "middle",
    animationName: { from: { transform: "scale(0)" }, to: { transform: "scale(1)" } }, animationDuration: "240ms", animationTimingFunction: SPRING,
  },
  sayRow: { display: "flex", gap: "6px" },
  error: { color: "#ff99a4", fontSize: "12px" },
  heard: { flex: 1, overflowY: "auto", padding: "8px 12px 12px", display: "flex", flexDirection: "column", gap: "6px" },
  line: {
    padding: "6px 8px", borderRadius: "6px", backgroundColor: "#2f2e2d", fontSize: "13px", lineHeight: "18px", borderLeft: "3px solid transparent",
    animationName: { from: { opacity: 0, transform: "translateY(6px)" }, to: { opacity: 1, transform: "none" } }, animationDuration: "220ms",
  },
  lineForMax: { borderLeft: `3px solid ${MAX_COLOR}` },
  lineByMax: { backgroundColor: "#3a2a20", borderLeft: `3px solid ${MAX_COLOR}` },
  maxName: { color: MAX_COLOR },
  cut: { color: "#c8c6c4", fontStyle: "italic" },
  lineHead: { display: "flex", alignItems: "center", gap: "6px", fontSize: "12px", color: "#c8c6c4" },
  lobby: { flex: 1, display: "flex", alignItems: "center", justifyContent: "center", backgroundColor: STAGE, color: "#fff" },
  card: { width: "min(460px, 90%)", backgroundColor: "#252423", borderRadius: "12px", padding: "24px", display: "flex", flexDirection: "column", gap: "12px", boxShadow: "0 12px 32px rgba(0,0,0,0.45)" },
  row: { display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" },
});

type Phase = "lobby" | "joining" | "in" | "over";

function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    const d = e.body?.detail;
    if (typeof d === "string") return d;
    if (e.status === 0) return "The simulator is not reachable.";
    return `Something went wrong (${e.status}).`;
  }
  return e instanceof Error ? e.message : String(e);
}

/** How wide Max's mouth opens for his voice's loudness (RMS of lane 0): quiet syllables still show, loud ones open
 *  it fully. Display mechanics, not a limit. */
function mouthOf(rms: number): number {
  return rms > TALKING ? Math.min(1, Math.sqrt(rms * 5)) : 0;
}

/** Max's face from the call: heard is drawn as listening + a pop up (the move) + the orange border. */
function faceState(face: MaxFace, talking: boolean): MaxState {
  if (talking || face === "speaking") return "speaking";
  if (face === "thinking") return "thinking";
  if (face === "asleep") return "sleepy";
  return "listening";
}

/** What Max heard and what he said, in the call's time order (both on the call's audio clock). */
type PanelItem = { kind: "heard"; line: ApiHeardLine; ms: number } | { kind: "said"; line: ApiSaidLine; ms: number };
function timeline(heard: ApiHeardLine[], said: ApiSaidLine[]): PanelItem[] {
  const items: PanelItem[] = [
    ...heard.map((line) => ({ kind: "heard" as const, line, ms: line.start_ms })),
    ...said.map((line) => ({ kind: "said" as const, line, ms: line.ms })),
  ];
  return items.sort((a, b) => a.ms - b.ms);          // stable: equal times keep their order
}

export function CallScreen(props: { me: string; eventId: string | null; onLeave: () => void }) {
  return (
    <FluentProvider theme={teamsDarkTheme} style={{ flex: 1, display: "flex", minWidth: 0, minHeight: 0, backgroundColor: STAGE }}>
      <Call {...props} />
    </FluentProvider>
  );
}

function Call({ me, eventId, onLeave }: { me: string; eventId: string | null; onLeave: () => void }) {
  const s = useStyles();
  const [lobby, setLobby] = useState<ApiCallLobby | null>(null);
  const [phase, setPhase] = useState<Phase>("lobby");
  const [problem, setProblem] = useState<string | null>(null);
  const [over, setOver] = useState("");
  const [callId, setCallId] = useState<string | null>(null);
  const [people, setPeople] = useState<CallPerson[]>([]);
  const [meIndex, setMeIndex] = useState<number | null>(null);
  const [presence, setPresence] = useState<{ state: MaxPresence; reason: string | null }>({ state: "connecting", reason: null });
  const [maxTile, setMaxTileState] = useState<"hidden" | "in" | "leaving">("hidden");
  const tileNow = useRef<"hidden" | "in" | "leaving">("hidden");
  const setMaxTile = (t: "hidden" | "in" | "leaving") => { tileNow.current = t; setMaxTileState(t); };
  const [recording, setRecording] = useState(false);
  const [face, setFace] = useState<MaxFace>("listening");
  const [move, setMove] = useState<{ kind: MoveKind; key: number }>();
  const [heard, setHeard] = useState<ApiHeardLine[]>([]);
  const [said, setSaid] = useState<ApiSaidLine[]>([]);
  const [levels, setLevels] = useState<Record<string, number>>({});
  const [myLevel, setMyLevel] = useState(0);
  const [userMuted, setUserMuted] = useState(false);
  const [autoMuted, setAutoMuted] = useState(false);
  const [micProblem, setMicProblem] = useState<string | null>(null);
  const [voiceOff, setVoiceOff] = useState(false);
  const [elapsed, setElapsed] = useState("00:00");
  const [tz, setTz] = useState("Asia/Tokyo");
  const [sayWho, setSayWho] = useState("");
  const [sayText, setSayText] = useState("");
  const [saying, setSaying] = useState(false);
  const [sayError, setSayError] = useState<string | null>(null);
  const [sideTab, setSideTab] = useState<"chat" | "heard">("chat");
  const [unread, setUnread] = useState(false);

  const ws = useRef<WebSocket | null>(null);
  const audio = useRef<CallAudio | null>(null);
  const why = useRef<string | null>(null);              // why the call is over (set before the socket closes)
  const moveKey = useRef(0);
  const started = useRef({ utc: 0, skew: 0 });
  const live = useRef({ levels: {} as Record<string, number>, my: 0, playing: false, lastPlay: -1e9, lastArrival: -1e9, sentMuted: false, userMuted: false, setting: true, afterMs: 300 });
  const heardEnd = useRef<HTMLDivElement>(null);

  // ---- the lobby: the meeting and whether it can be joined
  useEffect(() => {
    if (!eventId) return;
    let gone = false;
    callApi.lobby(me, eventId).then((l) => {
      if (gone) return;
      setLobby(l);
      live.current.setting = l.mute_mic_while_playing;
      live.current.afterMs = l.mute_after_ms;            // [calls] mute_after_ms
      const others = l.people.filter((p) => p.id !== me);
      setSayWho((w) => w || (others.find((p) => p.id === "prince") ?? others[0])?.id || "");
    }, (e) => { if (!gone) setProblem(errorText(e)); });
    api.clock().then((c) => {
      if (gone) return;
      setTz(c.tz);
      started.current.skew = Date.parse(c.now) - Date.now();
    }, () => {});
    return () => { gone = true; };
  }, [me, eventId]);

  // the meeting's chat, for the Chat pane (the normal chat view, one chat; memoised: a new list would load it again)
  const meetingChat = useMemo<ApiChat[] | null>(() => (lobby?.chat_id ? [{
    id: lobby.chat_id, kind: "meeting", title: lobby.subject, members: lobby.people.map((p) => p.id),
  }] : null), [lobby]);
  useLive((e) => {                                      // a new message while "What Max heard" is open: a dot on Chat
    if (e.type === "message" && e.message.where_kind === "chat" && e.message.where_id === lobby?.chat_id && e.message.author !== me) {
      setUnread(true);
    }
  }, sideTab !== "chat" && !!lobby?.chat_id);
  const pickTab = (t: "chat" | "heard") => { setSideTab(t); if (t === "chat") setUnread(false); };

  const doMove = (kind: MoveKind) => setMove({ kind, key: ++moveKey.current });

  // ---- the mic is muted while any voice plays, and a little after (no voice is heard twice)
  const syncMute = () => {
    const l = live.current, now = performance.now();
    const auto = l.setting && (l.playing || now - l.lastPlay < l.afterMs || now - l.lastArrival < l.afterMs);
    const muted = l.userMuted || auto;
    if (muted !== l.sentMuted) {
      l.sentMuted = muted;
      audio.current?.mic?.port.postMessage({ muted });
    }
    setAutoMuted(auto);
  };

  const finish = (text: string) => {
    const sock = ws.current;
    ws.current = null;
    sock?.close();
    audio.current?.close();
    audio.current = null;
    setOver(text);
    setPhase("over");
  };

  const handle = (ev: CallEvent) => {
    switch (ev.type) {
      case "state":
        setPeople(ev.people);
        setMeIndex(ev.me_index);
        setPresence(ev.max);
        setMaxTile(ev.max.state === "in" ? "in" : "hidden");
        if (ev.max.state === "in" && ev.face?.state !== "asleep") doMove("hello");   // paused: he sleeps on
        setRecording(ev.recording);
        setFace(ev.face?.state ?? "listening");
        setHeard(ev.heard);
        setSaid(ev.said ?? []);
        started.current.utc = Date.parse(ev.started_utc);
        break;
      case "person":
        setPeople((ps) => ps.some((p) => p.index === ev.index)
          ? ps.map((p) => (p.index === ev.index ? { index: ev.index, id: ev.id, name: ev.name, here: ev.here } : p))
          : [...ps, { index: ev.index, id: ev.id, name: ev.name, here: ev.here }]);
        break;
      case "max":
        setPresence({ state: ev.state, reason: ev.reason });
        if (ev.state === "in") { setMaxTile("in"); doMove("hello"); }
        if (ev.state === "absent") {
          setFace("listening");                           // a pause ends with Max leaving the call
          if (tileNow.current === "in") {                 // he waves goodbye, then his tile leaves
            doMove("bye");
            setMaxTile("leaving");
            window.setTimeout(() => { if (tileNow.current === "leaving") setMaxTile("hidden"); }, 1100);
          } else {
            setMaxTile("hidden");
          }
        }
        break;
      case "recording":
        setRecording(ev.on);
        break;
      case "face":
        setFace(ev.state);
        if (ev.state === "heard") {
          doMove((ev.move as MoveKind) || "perk");
          live.current.lastPlay = performance.now() + 500;   // the chime is a sound too: the mic waits
          syncMute();
          chime(audio.current?.ctx ?? null);
        } else if (ev.move) {
          doMove(ev.move as MoveKind);
        }
        break;
      case "heard":
        setHeard((h) => [...h, ev.line].slice(-300));
        break;
      case "say":
        setSaid((l) => [...l, { id: ev.id, text: ev.text, ms: ev.ms, utc: ev.utc, cut: false }].slice(-300));
        break;
      case "clear": {                                     // talked over: Max's voice stops now, his mouth closes
        if (audio.current) clearLane(audio.current.player, MAX_LANE);
        const { [MAX_LANE]: _gone, ...rest } = live.current.levels;
        live.current.levels = rest;
        setLevels(rest);
        if (ev.id != null) setSaid((l) => l.map((x) => (x.id === ev.id ? { ...x, cut: true } : x)));
        break;
      }
      case "replaced":
        why.current = "You joined this call in another tab, so this tab left it.";
        break;
      case "ended":
        why.current = "The call has ended.";
        break;
    }
  };

  // join() waits for the mic and the server: if the page is gone by then, it undoes what it started
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  const join = async () => {
    if (!lobby || !eventId || phase === "joining") return;
    setPhase("joining");
    setProblem(null);
    why.current = null;
    const ctx = newCallContext();                       // inside the click: the browser lets it play sound
    let a: CallAudio | null = null;
    try {
      a = await startCallAudio(ctx, (frame, level) => {
        live.current.my = level;
        const sock = ws.current;
        if (sock && sock.readyState === WebSocket.OPEN) sock.send(frame);
      }, (lv, playing) => {
        live.current.levels = lv;
        live.current.playing = playing;
        if (playing) { live.current.lastPlay = performance.now(); syncMute(); }
      });
      if (!mounted.current) { a.close(); return; }
      audio.current = a;
      live.current.sentMuted = false;
      setMicProblem(a.micProblem);
      if (live.current.userMuted) a.mic?.port.postMessage({ muted: true });
      const j = await callApi.join(me, eventId);
      if (!mounted.current) {                           // left while joining: leave the call again
        a.close();
        audio.current = null;
        callApi.leave(me, j.call_id).catch(() => {});
        return;
      }
      setCallId(j.call_id);
      started.current.utc = Date.parse(j.started_utc);
      const sock = new WebSocket(callApi.socketUrl(me, j.call_id));
      sock.binaryType = "arraybuffer";
      ws.current = sock;
      sock.onmessage = (m) => {
        if (typeof m.data !== "string") {                 // a voice to play
          live.current.lastArrival = performance.now();
          syncMute();
          if (audio.current) play(audio.current.player, m.data as ArrayBuffer);
          return;
        }
        try { handle(JSON.parse(m.data) as CallEvent); } catch { /* not ours */ }
      };
      sock.onclose = () => {
        if (ws.current !== sock) return;                  // closed on purpose
        finish(why.current ?? "The connection to the call was lost.");
      };
      setPhase("in");
      callApi.voice().then((v) => setVoiceOff(!v.ok || !v.model), () => setVoiceOff(true));
    } catch (e) {
      if (a) a.close(); else void ctx.close().catch(() => {});
      audio.current = null;
      if (!mounted.current) return;
      setProblem(errorText(e));
      setPhase("lobby");
    }
  };

  const leave = () => {
    why.current = "You left the call.";
    if (callId) callApi.leave(me, callId).catch(() => {});
    finish("You left the call.");
    onLeave();
  };

  // leaving the page = leaving the call
  useEffect(() => () => {
    const sock = ws.current;
    ws.current = null;
    sock?.close();
    audio.current?.close();
    audio.current = null;
  }, []);

  // ~10 times a second: loudness to the screen, the mic's mute, the call's clock
  useEffect(() => {
    if (phase !== "in") return;
    const t = window.setInterval(() => {
      syncMute();
      setLevels(live.current.levels);
      setMyLevel(live.current.my);
      const ms = Date.now() + started.current.skew - started.current.utc;
      if (started.current.utc && ms >= 0) {
        const sec = Math.floor(ms / 1000);
        setElapsed(`${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`);
      }
    }, 100);
    return () => window.clearInterval(t);
  }, [phase]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { heardEnd.current?.scrollIntoView({ block: "end" }); }, [heard.length, said.length, sideTab]);

  const toggleMute = () => {
    const m = !userMuted;
    setUserMuted(m);
    live.current.userMuted = m;
    syncMute();
  };

  const say = () => {
    const text = sayText.trim();
    if (!callId || !sayWho || !text || saying) return;
    setSaying(true);
    setSayError(null);
    callApi.say(callId, sayWho, text).then(() => setSayText(""), (e) => setSayError(errorText(e))).finally(() => setSaying(false));
  };

  // ---------------------------------------------------------------- the lobby
  if (phase !== "in") {
    const start = lobby ? new Date(lobby.start) : null, end = lobby ? new Date(lobby.end) : null;
    const hm = (d: Date) => d.toLocaleTimeString("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit" });
    return (
      <div className={s.lobby} data-testid="call-lobby">
        <div className={s.card}>
          {!eventId && <Text>No meeting chosen. Open a meeting in the Calendar and press Join.</Text>}
          {eventId && !lobby && !problem && <Spinner size="small" label="Loading the meeting…" />}
          {lobby && <>
            <Text size={500} weight="semibold">{lobby.subject}</Text>
            {start && end && <Text className={s.muted}>{hm(start)} – {hm(end)} · {lobby.people.map((p) => p.name).join(", ")}</Text>}
            {phase === "over" && <Text data-testid="call-over">{over}</Text>}
            {!lobby.can_join && !lobby.call_id && <Text className={s.error}>{lobby.why}</Text>}
            <Text className={s.muted}>Your mic is used in this call (you can mute it). Max listens when he joins; he keeps text only, never the audio.</Text>
          </>}
          {problem && <Text className={s.error} data-testid="call-problem">{problem}</Text>}
          <div className={s.row}>
            <Button appearance="primary" data-testid="call-join" disabled={!lobby || phase === "joining" || (!lobby.can_join && !lobby.call_id)}
              onClick={join} icon={phase === "joining" ? <Spinner size="extra-tiny" /> : undefined}>
              {phase === "over" ? "Rejoin" : "Join now"}
            </Button>
            <Button appearance="subtle" icon={<ArrowLeftRegular />} onClick={onLeave} disabled={phase === "joining"}>Back to calendar</Button>
          </div>
        </div>
      </div>
    );
  }

  // ---------------------------------------------------------------- in the call
  const here = people.filter((p) => p.here);
  const others = (lobby?.people ?? []).filter((p) => p.id !== me);
  const maxLevel = levels[MAX_LANE] ?? 0;
  const maxTalking = maxLevel > TALKING;
  const roomLevel = Math.max(0, ...Object.entries(levels).filter(([k]) => Number(k) !== MAX_LANE).map(([, v]) => v),
    userMuted || autoMuted ? 0 : myLevel);
  const maxState = faceState(face, maxTalking);
  const lit = face === "heard" || face === "thinking" || face === "speaking" || maxTalking;
  const paused = presence.state === "in" && face === "asleep";
  const tiles = here.length + (maxTile !== "hidden" ? 1 : 0);
  const cols = tiles <= 1 ? 1 : tiles <= 4 ? 2 : 3;
  const clockFmt = new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
  return (
    <div className={s.page} data-testid="call-page" data-call-id={callId ?? ""} data-max={presence.state}>
      <div className={s.top}>
        <Text weight="semibold">{lobby?.subject ?? "Meeting"}</Text>
        <Text size={200} className={s.muted}>{elapsed}</Text>
        {(recording || paused) && (
          <span className={mergeClasses(s.rec, paused && s.recPaused)} data-testid="recording" data-paused={paused ? "yes" : "no"}>
            <span className={mergeClasses(s.dot, paused && s.dotPaused)} />
            <span key={paused ? "p" : "r"} className={s.recText}>{paused ? "Max is paused" : "Recording · Max is listening"}</span>
          </span>
        )}
        <div style={{ flex: 1 }} />
        {micProblem ? <Text className={s.error}>{micProblem}</Text>
          : <Text className={s.muted} data-testid="mic-state">{userMuted ? "Your mic is off" : autoMuted ? "Mic paused while a voice plays" : "Your mic is on"}</Text>}
      </div>
      <div className={s.body}>
        <div className={s.stage}>
          <div className={mergeClasses(s.bannerRow, paused && s.bannerOpen)} aria-hidden={!paused}>
            <div className={s.bannerClip}>
              <div className={s.banner} data-testid={paused ? "paused-banner" : undefined} role={paused ? "status" : undefined}>
                <span className={s.moon}><WeatherMoonRegular /></span>
                <span><Text weight="semibold" style={{ color: "inherit" }}>Max is paused</Text> · nothing is heard</span>
                <span className={s.bannerHint}>Resume on Max's card in the Chat</span>
              </div>
            </div>
          </div>
          <div className={s.grid} style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
            {here.map((p) => {
              const talking = (levels[p.index] ?? 0) > TALKING || (p.index === meIndex && !userMuted && !autoMuted && myLevel > TALKING * 2);
              return (
                <div key={p.index} className={mergeClasses(s.tile, s.tileIn, talking && s.talking)} data-testid={`tile-${p.id}`} data-talking={talking ? "yes" : "no"}>
                  <Avatar name={p.name} color={COLORS[p.index % COLORS.length]} size={96} />
                  <span className={s.name}>
                    {p.index === meIndex && userMuted && <MicOffRegular />}
                    {p.name}{p.index === meIndex ? " (you)" : ""}
                  </span>
                </div>
              );
            })}
            {maxTile !== "hidden" && (
              <div className={mergeClasses(s.tile, s.maxTile, lit && s.maxLit, maxTile === "in" ? s.maxIn : s.gone)}
                data-testid="max-tile" data-state={maxState} data-face={face}>
                <div className={mergeClasses(s.night, paused && s.nightOn)} />
                <div className={s.above}>
                  <MaxCharacter state={maxState} size={200} listenStyle="ripple" onDark interactive={false}
                    level={maxState === "listening" ? Math.min(1, roomLevel * 6) : maxState === "speaking" ? mouthOf(maxLevel) : undefined}
                    move={move} />
                </div>
                <span className={s.name} data-testid="max-label">
                  Max (bot){maxState === "thinking" ? " · thinking" : maxState === "speaking" ? " · speaking" : maxState === "sleepy" ? " · paused" : " · listening"}
                </span>
              </div>
            )}
          </div>
          <div className={s.notice}>
            {presence.state === "connecting" && <span>Asking Max to join…</span>}
            {presence.state === "absent" && maxTile === "hidden" && (
              <span data-testid="max-absent">Max is not in this call{presence.reason ? ` (${presence.reason})` : ""}.</span>
            )}
          </div>
          <div className={s.bar}>
            <Button appearance="subtle" icon={userMuted ? <MicOffRegular /> : <MicRegular />} onClick={toggleMute} disabled={!!micProblem}
              data-testid="call-mic" aria-label={userMuted ? "Turn your mic on" : "Turn your mic off"}>
              {userMuted ? "Unmute" : "Mute"}
            </Button>
            <Button appearance="primary" className={s.leave} icon={<CallEndRegular />} onClick={leave} data-testid="call-leave">Leave</Button>
          </div>
        </div>
        <div className={s.side}>
          <div className={s.section}>
            <div className={s.sideHead}>Make someone say…<Badge appearance="tint" size="small" color="informative">simulator</Badge></div>
            <div className={s.sayRow}>
              <Select value={sayWho} onChange={(_, d) => setSayWho(d.value)} data-testid="say-person" style={{ width: 130 }} aria-label="Who says it">
                {others.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </Select>
              <Input style={{ flex: 1, minWidth: 0 }} value={sayText} placeholder="Max, when is the launch?" data-testid="say-text"
                onChange={(_, d) => setSayText(d.value)} onKeyDown={(e) => { if (e.key === "Enter") say(); }} />
              <Button appearance="primary" icon={saying ? <Spinner size="extra-tiny" /> : <Send20Regular />} disabled={!sayText.trim() || saying || !sayWho}
                onClick={say} data-testid="say-send" aria-label="Say it" />
            </div>
            {sayError && <Text className={s.error} data-testid="say-error">{sayError}</Text>}
            {!sayError && voiceOff && <Text className={s.error}>The voice server is off: people can't speak (python run.py models, then start).</Text>}
          </div>
          <TabList className={s.tabs} size="small" selectedValue={sideTab} onTabSelect={(_, d) => pickTab(d.value as "chat" | "heard")}>
            <Tab value="chat" data-testid="call-tab-chat">Chat{unread && <span className={s.unreadDot} data-testid="chat-unread" aria-label="new messages" />}</Tab>
            <Tab value="heard" data-testid="call-tab-heard">What Max heard</Tab>
          </TabList>
          {/* both stay mounted (the chat keeps its live updates and scroll); only the chosen one is shown */}
          <div className={s.tabPane} style={{ display: sideTab === "chat" ? "flex" : "none" }} data-testid="call-chat">
            {meetingChat
              ? <ChatScreen me={me as PersonId} initialChat={meetingChat[0].id} live={meetingChat} pane dark />
              : <Text className={s.muted} style={{ padding: 16 }}>This meeting has no chat.</Text>}
          </div>
          <div className={s.tabPane} style={{ display: sideTab === "heard" ? "flex" : "none" }}>
            <div className={s.section} style={{ borderBottom: "none", paddingBottom: 4 }}>
              <div className={s.sideHead}><Badge appearance="tint" size="small" color="informative">developer view</Badge></div>
              {!heard.length && !said.length && <Text className={s.muted}>Nothing yet. Lines appear as Max understands them; lines meant for him are marked.</Text>}
            </div>
            <div className={s.heard} data-testid="heard-list">
              {timeline(heard, said).map((item) => {
                const time = Number.isNaN(Date.parse(item.line.utc)) ? "" : clockFmt.format(new Date(item.line.utc));
                if (item.kind === "said") {
                  const l = item.line;
                  return (
                    <div key={`said-${l.id}-${l.ms}`} className={mergeClasses(s.line, s.lineByMax)} data-testid="said-line" data-cut={l.cut ? "yes" : "no"}>
                      <div className={s.lineHead}>
                        <span>{time}</span>
                        <Text size={200} weight="semibold" className={s.maxName}>Max said</Text>
                        {l.cut && <span className={s.cut}>· stopped, someone spoke</span>}
                      </div>
                      <div>{l.text}</div>
                    </div>
                  );
                }
                const l = item.line;
                return (
                  <div key={`${l.n}-${l.start_ms}`} className={mergeClasses(s.line, !!l.for_max && s.lineForMax)} data-testid="heard-line" data-for-max={l.for_max ?? ""}>
                    <div className={s.lineHead}>
                      <span>{time}</span>
                      <Text size={200} weight="semibold">{l.name}</Text>
                      {l.for_max && <Badge appearance="filled" size="small" style={{ backgroundColor: MAX_COLOR }}>{l.for_max === "called" ? "for Max" : "follow-up for Max"}</Badge>}
                    </div>
                    <div>{l.text}</div>
                  </div>
                );
              })}
              <div ref={heardEnd} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
