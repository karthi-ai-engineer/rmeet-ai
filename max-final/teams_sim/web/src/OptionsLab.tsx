// Options pages for Max Meeting's animations (Part 4): one moment, several ways, side by side in boxes, live on a
// loop. Karthi picks by watching. Each page is a config below; teams_sim/web/design_pages.py makes one HTML file each.
import { useEffect, useState } from "react";
import { Avatar, Text, makeStyles, mergeClasses } from "@fluentui/react-components";
import { MaxCharacter, MAX_COLOR, type MaxState, type MoveKind } from "./avatar/MaxCharacter";

type Who = "Prince" | "Rachitaa" | "Karthi" | "Max";
interface Line { from: number; to: number; who: Who; text: string }
interface Frame { state: MaxState; border?: boolean; dim?: boolean; small?: boolean; hidden?: boolean; slide?: boolean }
interface Variant { name: string; what: string; frame: (t: number) => Frame; moves?: [number, MoveKind][] }
export interface OptionsPage { title: string; sub: string; loop: number; lines: Line[]; variants: Variant[] }

const GAZE: Record<Exclude<Who, "Max">, { x: number; y: number }> = {
  Prince: { x: -0.8, y: 0.55 }, Rachitaa: { x: 0, y: 0.7 }, Karthi: { x: 0.8, y: 0.55 },
};
const COLOR: Record<Exclude<Who, "Max">, "brand" | "magenta" | "dark-red"> = { Prince: "brand", Rachitaa: "magenta", Karthi: "dark-red" };

const within = (t: number, a: number, b: number) => t >= a && t < b;

// ---------------------------------------------------------------- the pages
// Agreed so far: listening = ripple (default), hears his name = perk + orange tile border until he answers.
const ASK = "Max, how much did the 32 GB price go up?";
export const THINKING: OptionsPage = {
  title: "Max thinking: 3 ways",
  sub: "Prince asks; Max pops up (agreed), thinks for ~3 s, then answers. Watch the thinking part.",
  loop: 9,
  lines: [{ from: 0.4, to: 2.6, who: "Prince", text: ASK }, { from: 5.9, to: 8.0, who: "Max", text: "Up 2,700 yen: about 19 percent." }],
  variants: [
    { name: "1 · Thought bubble", what: "Eyes up to the side, a thought bubble with bouncing dots.", moves: [[0.7, "perk"]],
      frame: (t) => ({ state: within(t, 2.8, 5.9) ? "thinking" : within(t, 5.9, 8.0) ? "speaking" : "listening", border: within(t, 0.7, 8.0) }) },
    { name: "2 · Looking up", what: "Looks up as if searching his memory, no bubble.", moves: [[0.7, "perk"]],
      frame: (t) => ({ state: within(t, 2.8, 5.9) ? "lookUp" : within(t, 5.9, 8.0) ? "speaking" : "listening", border: within(t, 0.7, 8.0) }) },
    { name: "3 · “Hmm” squint", what: "Narrows his eyes and tilts: concentrating.", moves: [[0.7, "perk"]],
      frame: (t) => ({ state: within(t, 2.8, 5.9) ? "squint" : within(t, 5.9, 8.0) ? "speaking" : "listening", border: within(t, 0.7, 8.0) }) },
  ],
};

export const TALKED_OVER: OptionsPage = {
  title: "Max is talked over: 4 ways",
  sub: "Max is answering; Prince cuts in. Max always stops at once; how does he react?",
  loop: 7.5,
  lines: [
    { from: 0.4, to: 2.4, who: "Max", text: "Parts arrive three weeks before the launch, so around the middle of—" },
    { from: 2.4, to: 5.0, who: "Prince", text: "Sorry, quick one before I forget…" },
  ],
  variants: [
    { name: "1 · Oops flinch", what: "A blink and a small flinch back (“oh!”), mouth shut, then listens.", moves: [[2.4, "oops"]],
      frame: (t) => ({ state: within(t, 0.4, 2.4) ? "speaking" : "listening", border: within(t, 0.4, 2.4) }) },
    { name: "2 · Just stops and turns", what: "Simply stops and turns to Prince. Calm.",
      frame: (t) => ({ state: within(t, 0.4, 2.4) ? "speaking" : "listening", border: within(t, 0.4, 2.4) }) },
    { name: "3 · Small “sorry” face", what: "A quick apologetic look, then listens.",
      frame: (t) => ({ state: within(t, 0.4, 2.4) ? "speaking" : within(t, 2.4, 3.4) ? "sorry" : "listening", border: within(t, 0.4, 2.4) }) },
    { name: "4 · Surprised “oh!”", what: "A quick surprised jump, then listens.",
      frame: (t) => ({ state: within(t, 0.4, 2.4) ? "speaking" : within(t, 2.4, 3.0) ? "surprised" : "listening", border: within(t, 0.4, 2.4) }) },
  ],
};

export const PAUSED: OptionsPage = {
  title: "Max paused and resumed: 4 ways",
  sub: "Rachitaa presses Pause (Max hears nothing), then Resume.",
  loop: 10,
  lines: [
    { from: 0.2, to: 1.2, who: "Rachitaa", text: "Let me pause Max for a minute." },
    { from: 1.3, to: 6.2, who: "Rachitaa", text: "(paused: Max hears nothing)" },
    { from: 6.2, to: 7.2, who: "Rachitaa", text: "(pressed Resume)" },
  ],
  variants: [
    { name: "1 · Falls asleep, tile greys", what: "Droops and falls asleep (Zzz), tile goes grey; wakes with a big stretch.", moves: [[6.2, "stretch"]],
      frame: (t) => ({ state: within(t, 1.3, 6.2) ? "sleepy" : within(t, 6.2, 7.6) ? "happy" : "listening", dim: within(t, 1.3, 6.2) }) },
    { name: "2 · Falls asleep in colour", what: "Same sleep and stretch, the tile keeps its colour.", moves: [[6.2, "stretch"]],
      frame: (t) => ({ state: within(t, 1.3, 6.2) ? "sleepy" : within(t, 6.2, 7.6) ? "happy" : "listening" }) },
    { name: "3 · Looks down quietly", what: "Lowers his eyes, tile greys; pops back up on Resume.", moves: [[6.2, "perk"]],
      frame: (t) => ({ state: within(t, 1.3, 6.2) ? "lookDown" : "listening", dim: within(t, 1.3, 6.2) }) },
    { name: "4 · Shrinks small and sleeps", what: "Gets small and sleeps in the corner of his tile; grows back on Resume.", moves: [[6.2, "stretch"]],
      frame: (t) => ({ state: within(t, 1.3, 6.2) ? "sleepy" : within(t, 6.2, 7.6) ? "happy" : "listening", small: within(t, 1.3, 6.2) }) },
  ],
};

export const JOIN_LEAVE: OptionsPage = {
  title: "Max joins and leaves: 3 ways",
  sub: "Max joins the meeting, listens, and leaves at the end.",
  loop: 9,
  lines: [{ from: 1.6, to: 4.4, who: "Karthi", text: "Hi Max. Okay, let's start." }],
  variants: [
    { name: "1 · Pop in + wave / wave + shrink away", what: "Pops in with a wave; at the end waves and shrinks away twirling.", moves: [[0.5, "hello"], [5.4, "bye"]],
      frame: (t) => ({ state: within(t, 0.5, 2.1) ? "happy" : "listening", hidden: t < 0.4 }) },
    { name: "2 · Simple fade", what: "Fades in and out. Quiet, no moves.",
      frame: (t) => ({ state: "listening", hidden: t < 0.5 || t >= 5.4 }) },
    { name: "3 · Slide up with a wink / slide down", what: "Slides up from the bottom with a wink; slides down to leave.",
      frame: (t) => ({ state: within(t, 0.9, 1.9) ? "wink" : within(t, 5.0, 5.4) ? "happy" : "listening", slide: t < 0.5 || t >= 5.4 }) },
  ],
};

// ---------------------------------------------------------------- the page

function voice(t: number) {
  const ph = t * 4.4 + 0.5 * Math.sin(t * 0.8), i = Math.floor(ph), u = ph - i;
  const r = Math.sin(i * 91.7 + 17.3) * 43758.5453, h = r - Math.floor(r);
  return h < 0.08 ? 0.05 : (0.45 + 0.55 * h) * Math.sin(Math.PI * u) ** 0.7;
}

const useStyles = makeStyles({
  page: { minHeight: "100%", boxSizing: "border-box", backgroundColor: "#141414", color: "#fff", padding: "20px 24px", display: "flex", flexDirection: "column", gap: "16px", fontFamily: "Segoe UI, sans-serif" },
  sub: { color: "#c8c6c4" },
  grid: { display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "18px" },
  box: { backgroundColor: "#242424", border: "1px solid #3b3a39", borderRadius: "14px", padding: "14px 16px 16px", display: "flex", flexDirection: "column", gap: "10px" },
  boxHead: { display: "flex", alignItems: "baseline", gap: "10px", flexWrap: "wrap" },
  people: { display: "flex", justifyContent: "center", gap: "14px" },
  person: { display: "flex", alignItems: "center", gap: "6px", padding: "5px 10px", borderRadius: "8px", border: "2px solid transparent", backgroundColor: "#2f2e2d" },
  talking: { border: "2px solid #6264a7" },
  stage: {
    position: "relative", overflow: "hidden", display: "flex", justifyContent: "center", alignItems: "center", height: "250px",
    backgroundColor: "#1d1c1b", borderRadius: "10px", border: "3px solid transparent",
    transitionProperty: "border-color, filter, opacity", transitionDuration: "250ms, 900ms, 900ms",
  },
  lit: { border: `3px solid ${MAX_COLOR}` },
  dim: { filter: "grayscale(1) brightness(0.75)" },
  maxWrap: { transitionProperty: "transform, opacity", transitionDuration: "700ms", transitionTimingFunction: "cubic-bezier(0.34, 1.4, 0.64, 1)" },
  caption: { textAlign: "center", minHeight: "40px", color: "#f3f2f1", fontSize: "13px" },
  maxWho: { color: "#ffb27a" },
});

export function OptionsLab({ page }: { page: OptionsPage }) {
  const s = useStyles();
  const [t, setT] = useState(0);
  const [loop, setLoop] = useState(0);
  useEffect(() => {
    const t0 = performance.now();
    let raf = 0, last = 0, lastLoop = -1;
    const tick = (now: number) => {
      if (now - last > 33) {
        last = now;
        const all = (now - t0) / 1000, n = Math.floor(all / page.loop);
        if (n !== lastLoop) { lastLoop = n; setLoop(n); }
        setT(all - n * page.loop);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [page.loop]);

  const line = page.lines.find((l) => within(t, l.from, l.to)) ?? null;
  const person = line && line.who !== "Max" && !line.text.startsWith("(") ? line.who : null;
  const level = person ? voice(t - line!.from) : 0;
  const gaze = person ? GAZE[person] : null;

  return (
    <div className={s.page} data-testid="options-lab">
      <div>
        <Text size={600} weight="semibold" block>{page.title}</Text>
        <Text className={s.sub}>{page.sub} It loops. Pick the box you like.</Text>
      </div>
      <div className={s.grid}>
        {page.variants.map((v, vi) => {
          const f = v.frame(t);
          const done = (v.moves ?? []).map(([at, kind], i) => ({ at, kind, i })).filter((m) => t >= m.at);
          const m = done[done.length - 1];
          const move = m ? { kind: m.kind, key: loop * 10 + m.i } : undefined;
          const wrap = f.hidden ? { opacity: 0, transform: "scale(0.6)" } : f.slide ? { opacity: 0, transform: "translateY(160px)" }
            : f.small ? { opacity: 1, transform: "scale(0.5) translate(60%, 45%)" } : { opacity: 1, transform: "none" };
          return (
            <div key={vi} className={s.box} data-testid={`option-${vi + 1}`}>
              <div className={s.boxHead}>
                <Text size={500} weight="semibold">{v.name}</Text>
                <Text size={200} className={s.sub}>{v.what}</Text>
              </div>
              <div className={s.people}>
                {(["Prince", "Rachitaa", "Karthi"] as const).map((n) => (
                  <div key={n} className={mergeClasses(s.person, person === n && s.talking)}>
                    <Avatar name={n} color={COLOR[n]} size={28} />
                    <Text size={200}>{n}</Text>
                  </div>
                ))}
              </div>
              <div className={mergeClasses(s.stage, f.border && s.lit, f.dim && s.dim)}>
                <div className={s.maxWrap} style={wrap}>
                  <MaxCharacter state={f.state} size={210} level={f.state === "listening" ? level : undefined} gaze={gaze}
                    move={move} onDark interactive={false} />
                </div>
              </div>
              <div className={s.caption}>
                {line && <><b className={line.who === "Max" ? s.maxWho : undefined}>{line.who}:</b> {line.text}</>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
