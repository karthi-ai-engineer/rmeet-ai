// Listening lab (Max Meeting Part 4): the 4 listening styles side by side, live, while the same three people talk in
// turns. Karthi picks one by watching, not by reading.   ?view=listening
import { useEffect, useState } from "react";
import { Avatar, Text, makeStyles, mergeClasses } from "@fluentui/react-components";
import { MaxCharacter, type ListenStyle } from "./avatar/MaxCharacter";

type Who = "prince" | "rachitaa" | "karthi";
const PEOPLE: { id: Who; name: string; color: "brand" | "magenta" | "dark-red"; x: number }[] = [
  { id: "prince", name: "Prince", color: "brand", x: -0.8 },
  { id: "rachitaa", name: "Rachitaa", color: "magenta", x: 0 },
  { id: "karthi", name: "Karthi", color: "dark-red", x: 0.8 },
];
// who talks when (seconds, looping): turns with short pauses, like a real meeting
const SCRIPT: { from: number; to: number; who: Who; text: string }[] = [
  { from: 0.5, to: 3.6, who: "rachitaa", text: "Northwind asked again about the delivery date for the first batch." },
  { from: 4.3, to: 7.2, who: "karthi", text: "The parts look fine on our side, we just need the final date." },
  { from: 7.9, to: 10.2, who: "prince", text: "Okay. Let's settle the date today, then." },
  { from: 10.9, to: 13.4, who: "rachitaa", text: "Then I'll tell them by Friday." },
];
const LOOP = 14.5;

const STYLES: { id: ListenStyle; name: string; what: string }[] = [
  { id: "attentive", name: "1 · Attentive person", what: "Looks at whoever talks, blinks, nods at pauses. No effects." },
  { id: "ripple", name: "2 · Body ripples with the voice", what: "Calm face; his cloud outline moves softly with the voice." },
  { id: "cartoon", name: "3 · Cartoon reactions", what: "Leans in, wide eyes on loud words, “ooh” and “hmm” faces." },
  { id: "still", name: "4 · Almost still", what: "Only breathing and blinks; saves the energy for when he is called." },
];

function personVoice(t: number) {
  const ph = t * 4.4 + 0.5 * Math.sin(t * 0.8), i = Math.floor(ph), u = ph - i;
  const r = Math.sin(i * 91.7 + 17.3) * 43758.5453, h = r - Math.floor(r);
  return h < 0.08 ? 0.05 : (0.45 + 0.55 * h) * Math.sin(Math.PI * u) ** 0.7;
}

const useStyles = makeStyles({
  page: { minHeight: "100%", boxSizing: "border-box", overflowY: "auto", backgroundColor: "#141414", color: "#fff", padding: "20px 24px", display: "flex", flexDirection: "column", gap: "16px", fontFamily: "Segoe UI, sans-serif" },
  head: { display: "flex", flexDirection: "column", gap: "4px" },
  grid: { display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "18px" },
  box: { backgroundColor: "#242424", border: "1px solid #3b3a39", borderRadius: "14px", padding: "14px 16px 16px", display: "flex", flexDirection: "column", gap: "10px" },
  boxHead: { display: "flex", alignItems: "baseline", gap: "10px", flexWrap: "wrap" },
  sub: { color: "#c8c6c4" },
  people: { display: "flex", justifyContent: "center", gap: "14px" },
  person: { display: "flex", alignItems: "center", gap: "6px", padding: "5px 10px", borderRadius: "8px", border: "2px solid transparent", backgroundColor: "#2f2e2d" },
  talking: { border: "2px solid #6264a7" },
  stage: { display: "flex", justifyContent: "center", alignItems: "center", height: "250px", backgroundColor: "#1d1c1b", borderRadius: "10px" },
  caption: { textAlign: "center", minHeight: "40px", color: "#f3f2f1", fontSize: "13px" },
});

export function ListeningLab() {
  const s = useStyles();
  const [t, setT] = useState(0);
  useEffect(() => {
    const t0 = performance.now();
    let raf = 0, last = 0;
    const tick = (now: number) => {
      if (now - last > 33) { last = now; setT(((now - t0) / 1000) % LOOP); }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);
  const line = SCRIPT.find((l) => t >= l.from && t < l.to) ?? null;
  const level = line ? personVoice(t - line.from) : 0;
  const talker = line ? PEOPLE.find((p) => p.id === line.who)! : null;
  // the people sit above Max: the talker is up and to the side
  const gaze = talker ? { x: talker.x, y: 0.55 } : null;

  return (
    <div className={s.page} data-testid="listening-lab">
      <div className={s.head}>
        <Text size={600} weight="semibold">Max listening: 4 styles</Text>
        <Text className={s.sub}>The same meeting plays in every box (it loops). Pick the box you like.</Text>
      </div>
      <div className={s.grid}>
        {STYLES.map((st) => (
          <div key={st.id} className={s.box} data-testid={`listen-${st.id}`}>
            <div className={s.boxHead}>
              <Text size={500} weight="semibold">{st.name}</Text>
              <Text size={200} className={s.sub}>{st.what}</Text>
            </div>
            <div className={s.people}>
              {PEOPLE.map((p) => (
                <div key={p.id} className={mergeClasses(s.person, line?.who === p.id && s.talking)}>
                  <Avatar name={p.name} color={p.color} size={28} />
                  <Text size={200}>{p.name}</Text>
                </div>
              ))}
            </div>
            <div className={s.stage}>
              <MaxCharacter state="listening" listenStyle={st.id} size={210} level={level} gaze={gaze} onDark interactive={false} />
            </div>
            <div className={s.caption}>{line && <><b>{talker!.name}:</b> {line.text}</>}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
