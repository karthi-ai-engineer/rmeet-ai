// "Hears Max" lab (Max Meeting Part 4): 4 ways Max shows he heard his name, side by side, live, on a loop.
// Prince says "Max, what did we decide about the launch date?"; at "Max," each box reacts its own way, then Max
// thinks for a moment and goes back to listening. Karthi picks one by watching.
import { useEffect, useRef, useState } from "react";
import { Avatar, Switch, Text, makeStyles, mergeClasses } from "@fluentui/react-components";
import { MaxCharacter, MAX_COLOR, type MaxState, type MoveKind } from "./avatar/MaxCharacter";

const LOOP = 7.5;
const NAME_AT = 0.9;                 // Prince says "Max,"
const ASK = { from: 0.6, to: 3.6 };  // the whole question
const THINK = { from: 3.9, to: 6.3 };

interface Variant { id: string; name: string; what: string; move?: MoveKind; moveAt?: number; surprised?: boolean; border?: boolean }
const VARIANTS: Variant[] = [
  { id: "pop", name: "1 · Pop up", what: "Squash, a big pop up with wide eyes and small “pop” lines, then settles.", move: "perk", moveAt: NAME_AT },
  { id: "turn", name: "2 · Turn and nod", what: "Calm: turns to the speaker with a small nod. Subtle.", move: "nod", moveAt: NAME_AT + 0.15 },
  { id: "jump", name: "3 · Surprised jump", what: "A quick startled jump with big eyes (“oh, me?”), then listens.", surprised: true },
  { id: "border", name: "4 · Pop up + orange tile border", what: "Like 1, and his tile border turns orange until he answers (Teams style).", move: "perk", moveAt: NAME_AT, border: true },
];

function voice(t: number) {
  const ph = t * 4.4 + 0.5 * Math.sin(t * 0.8), i = Math.floor(ph), u = ph - i;
  const r = Math.sin(i * 91.7 + 17.3) * 43758.5453, h = r - Math.floor(r);
  return h < 0.08 ? 0.05 : (0.45 + 0.55 * h) * Math.sin(Math.PI * u) ** 0.7;
}

function chime() {
  try {
    const ctx = new AudioContext();
    [[880, 0], [1320, 0.11]].forEach(([f, at]) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, ctx.currentTime + at);
      g.gain.exponentialRampToValueAtTime(0.12, ctx.currentTime + at + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + at + 0.35);
      o.connect(g).connect(ctx.destination); o.start(ctx.currentTime + at); o.stop(ctx.currentTime + at + 0.4);
    });
    setTimeout(() => ctx.close(), 900);
  } catch { /* no audio */ }
}

const useStyles = makeStyles({
  page: { minHeight: "100%", boxSizing: "border-box", backgroundColor: "#141414", color: "#fff", padding: "20px 24px", display: "flex", flexDirection: "column", gap: "16px", fontFamily: "Segoe UI, sans-serif" },
  head: { display: "flex", alignItems: "flex-end", justifyContent: "space-between", gap: "16px", flexWrap: "wrap" },
  sub: { color: "#c8c6c4" },
  grid: { display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "18px" },
  box: { backgroundColor: "#242424", border: "1px solid #3b3a39", borderRadius: "14px", padding: "14px 16px 16px", display: "flex", flexDirection: "column", gap: "10px" },
  boxHead: { display: "flex", alignItems: "baseline", gap: "10px", flexWrap: "wrap" },
  people: { display: "flex", justifyContent: "center", gap: "14px" },
  person: { display: "flex", alignItems: "center", gap: "6px", padding: "5px 10px", borderRadius: "8px", border: "2px solid transparent", backgroundColor: "#2f2e2d" },
  talking: { border: "2px solid #6264a7" },
  stage: {
    display: "flex", justifyContent: "center", alignItems: "center", height: "250px", backgroundColor: "#1d1c1b", borderRadius: "10px",
    border: "3px solid transparent", transitionProperty: "border-color", transitionDuration: "200ms",
  },
  lit: { border: `3px solid ${MAX_COLOR}` },
  caption: { textAlign: "center", minHeight: "40px", color: "#f3f2f1", fontSize: "13px" },
  maxWho: { color: "#ffb27a" },
});

export function HearsMaxLab() {
  const s = useStyles();
  const [t, setT] = useState(0);
  const [loop, setLoop] = useState(0);
  const [sound, setSound] = useState(false);
  const soundRef = useRef(sound);
  soundRef.current = sound;
  useEffect(() => {
    const t0 = performance.now();
    let raf = 0, last = 0, lastLoop = -1, chimed = -1;
    const tick = (now: number) => {
      if (now - last > 33) {
        last = now;
        const all = (now - t0) / 1000, n = Math.floor(all / LOOP), tt = all - n * LOOP;
        if (n !== lastLoop) { lastLoop = n; setLoop(n); }
        if (tt >= NAME_AT && chimed !== n) { chimed = n; if (soundRef.current) chime(); }
        setT(tt);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  const asking = t >= ASK.from && t < ASK.to;
  const thinking = t >= THINK.from && t < THINK.to;
  const level = asking ? voice(t - ASK.from) : 0;
  const words = "Max, what did we decide about the launch date?";
  const shown = asking ? (t < NAME_AT + 0.1 ? "Max," : words) : "";

  return (
    <div className={s.page} data-testid="hears-lab">
      <div className={s.head}>
        <div>
          <Text size={600} weight="semibold" block>Max hears his name: 4 ways</Text>
          <Text className={s.sub}>Prince asks Max a question (it loops). Watch the moment he says &ldquo;Max,&rdquo; and pick the box you like.</Text>
        </div>
        <Switch checked={sound} onChange={(_, d) => setSound(d.checked)} label="Chime when he hears &ldquo;Max&rdquo; (like Alexa)" />
      </div>
      <div className={s.grid}>
        {VARIANTS.map((v) => {
          const reacted = t >= NAME_AT;
          let state: MaxState = thinking ? "thinking" : "listening";
          if (v.surprised && t >= NAME_AT && t < NAME_AT + 0.75) state = "surprised";
          const move = v.move && t >= (v.moveAt ?? 0) ? { kind: v.move, key: loop } : undefined;
          const lit = v.border && reacted && t < THINK.to;
          return (
            <div key={v.id} className={s.box} data-testid={`hears-${v.id}`}>
              <div className={s.boxHead}>
                <Text size={500} weight="semibold">{v.name}</Text>
                <Text size={200} className={s.sub}>{v.what}</Text>
              </div>
              <div className={s.people}>
                {[["Prince", "brand"], ["Rachitaa", "magenta"], ["Karthi", "dark-red"]].map(([n, c]) => (
                  <div key={n} className={mergeClasses(s.person, asking && n === "Prince" && s.talking)}>
                    <Avatar name={n} color={c as "brand"} size={28} />
                    <Text size={200}>{n}</Text>
                  </div>
                ))}
              </div>
              <div className={mergeClasses(s.stage, lit && s.lit)}>
                <MaxCharacter state={state} size={210} level={asking ? level : 0} gaze={asking ? { x: -0.8, y: 0.55 } : null}
                  move={move} onDark interactive={false} />
              </div>
              <div className={s.caption}>
                {shown && <><b>Prince:</b> {shown}</>}
                {thinking && <span className={s.maxWho}>Max is thinking…</span>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
