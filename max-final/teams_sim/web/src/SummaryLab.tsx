// After-meeting summary: 4 formats of the SAME summary, as real Adaptive Cards (the JSON Teams receives), side by
// side in boxes. Karthi picks one format; it then stays fixed. Content follows the research (4 Dec 2026): a short
// recap, decisions, next steps (owner and date only if said), open questions, each linked to its transcript moment.
import { useState } from "react";
import { FluentProvider, Switch, Text, makeStyles, teamsDarkTheme, teamsLightTheme } from "@fluentui/react-components";
import { RenderedCard } from "./RenderedCard";
import { MaxCharacter } from "./avatar/MaxCharacter";

type Json = Record<string, unknown>;
const T = (text: string, extra: Json = {}): Json => ({ type: "TextBlock", text, wrap: true, ...extra });
const sub = (text: string, extra: Json = {}): Json => T(text, { isSubtle: true, size: "Small", spacing: "None", ...extra });
const head = (text: string): Json => T(text, { weight: "Bolder", spacing: "Medium" });
const card = (body: Json[], actions: Json[] = []): Json => ({
  type: "AdaptiveCard", $schema: "http://adaptivecards.io/schemas/adaptive-card.json", version: "1.5", body, actions,
});
const at = (time: string) => `[${time}](https://max.thirdwave.test/meeting/launch-sync#${time.replace(":", "")})`;
const open = { type: "Action.OpenUrl", title: "Open transcript", url: "https://max.thirdwave.test/meeting/launch-sync" };

// the meeting (the same in every format)
const MEETING = "Launch sync";
const WHEN = "Thu 4 Dec · 10:00-10:32 · Prince, Rachitaa, Karthi";
const RECAP = "The launch moves to 8 January because the parts arrive three weeks late. Northwind gets the new date by Friday.";
const DECISIONS: [string, string][] = [
  ["Launch moves from 18 Dec to **8 January**", "10:42"],
  ["Northwind hears it from Rachitaa, not by email", "10:51"],
];
const STEPS: [string, string, string, string][] = [   // what, who, when, transcript
  ["Tell Northwind the new date", "Rachitaa", "Fri 6 Dec", "10:51"],
  ["Update the launch plan", "Prince", "Mon 9 Dec", "10:55"],
  ["Check the 32 GB price after the delay", "Owner not clear", "", "11:02"],
];
const OPEN_Q: [string, string][] = [["Do we keep the December promo or move it too?", "11:05"]];
const FOOT = "AI draft · checked by Prince · times link to the transcript";

// 1 · Clean list: plain sections, nothing extra
const clean = card([
  T(`**${MEETING}**: summary`, { size: "Medium" }),
  sub(WHEN),
  T(RECAP, { spacing: "Medium" }),
  head("Decisions"),
  T(DECISIONS.map(([d, t]) => `- ${d} · ${at(t)}`).join("\n"), { spacing: "Small" }),
  head("Next steps"),
  T(STEPS.map(([w, o, d, t]) => `- ${w}: **${o}**${d ? `, ${d}` : ""} · ${at(t)}`).join("\n"), { spacing: "Small" }),
  head("Open question"),
  T(OPEN_Q.map(([q, t]) => `- ${q} · ${at(t)}`).join("\n"), { spacing: "Small" }),
  sub(FOOT, { spacing: "Medium" }),
], [open]);

// 2 · Coloured header + icon sections
const section = (icon: string, label: string, items: Json[]): Json => ({
  type: "Container", spacing: "Medium", items: [T(`${icon}  **${label}**`), ...items],
});
const iconRow = (text: string, time: string): Json => ({
  type: "ColumnSet", spacing: "Small", columns: [
    { type: "Column", width: "stretch", items: [T(text)] },
    { type: "Column", width: "auto", items: [sub(at(time))] },
  ],
});
const icons = card([
  { type: "Container", style: "accent", bleed: true, items: [T(`**${MEETING}**`, { size: "Medium" }), sub(WHEN)] },
  T(RECAP, { spacing: "Medium" }),
  section("✅", "Decided", DECISIONS.map(([d, t]) => iconRow(d, t))),
  section("📌", "Next steps", STEPS.map(([w, o, d, t]) => iconRow(`${w}: **${o}**${d ? ` · ${d}` : ""}`, t))),
  section("❓", "Still open", OPEN_Q.map(([q, t]) => iconRow(q, t))),
  sub(FOOT, { spacing: "Medium" }),
], [open]);

// 3 · Table for next steps (who / what / when)
const cell = (text: string, extra: Json = {}): Json => ({ type: "Column", width: "stretch", items: [T(text, { size: "Small", ...extra })] });
const tableRow = (a: string, b: string, c: string, header = false): Json => ({
  type: "ColumnSet", spacing: header ? "Small" : "None", separator: !header, columns: [
    { ...cell(a, header ? { weight: "Bolder" } : {}), width: 5 }, { ...cell(b, header ? { weight: "Bolder" } : {}), width: 2 },
    { ...cell(c, header ? { weight: "Bolder" } : {}), width: 2 },
  ],
});
const table = card([
  T(`**${MEETING}**`, { size: "Medium" }),
  sub(WHEN),
  T(RECAP, { spacing: "Medium" }),
  head("Decisions"),
  T(DECISIONS.map(([d, t]) => `- ${d} · ${at(t)}`).join("\n"), { spacing: "Small" }),
  head("Next steps"),
  tableRow("What", "Who", "By", true),
  ...STEPS.map(([w, o, d, t]) => tableRow(`${w} · ${at(t)}`, o, d || "-")),
  head("Open question"),
  T(OPEN_Q.map(([q, t]) => `- ${q} · ${at(t)}`).join("\n"), { spacing: "Small" }),
  sub(FOOT, { spacing: "Medium" }),
], [open]);

// 4 · Short first: recap + counts, details on one click
const short = card([
  T(`**${MEETING}**`, { size: "Medium" }),
  sub(WHEN),
  T(RECAP, { spacing: "Medium" }),
  T(`**${DECISIONS.length}** decisions · **${STEPS.length}** next steps · **${OPEN_Q.length}** open question`, { spacing: "Medium" }),
  {
    type: "Container", id: "details", isVisible: false, items: [
      head("Decisions"),
      T(DECISIONS.map(([d, t]) => `- ${d} · ${at(t)}`).join("\n"), { spacing: "Small" }),
      head("Next steps"),
      T(STEPS.map(([w, o, d, t]) => `- ${w}: **${o}**${d ? `, ${d}` : ""} · ${at(t)}`).join("\n"), { spacing: "Small" }),
      head("Open question"),
      T(OPEN_Q.map(([q, t]) => `- ${q} · ${at(t)}`).join("\n"), { spacing: "Small" }),
    ],
  },
  sub(FOOT, { spacing: "Medium" }),
], [{ type: "Action.ToggleVisibility", title: "Show details", targetElements: ["details"] }, open]);

// 2 + 3 merged (Karthi, 4 Dec): colour header + icons, next steps as a who / what / by table
const tableHead = (): Json => ({
  type: "ColumnSet", spacing: "Small", columns: [
    { type: "Column", width: 5, items: [sub("What", { weight: "Bolder" })] },
    { type: "Column", width: 2, items: [sub("Who", { weight: "Bolder" })] },
    { type: "Column", width: 2, items: [sub("By", { weight: "Bolder" })] },
    { type: "Column", width: "44px", items: [sub("")] },
  ],
});
const stepRow = ([w, o, d, t]: [string, string, string, string]): Json => ({
  type: "ColumnSet", spacing: "Small", separator: true, columns: [
    { type: "Column", width: 5, items: [T(w)] },
    { type: "Column", width: 2, items: [o === "Owner not clear" ? T("not clear", { isSubtle: true }) : T(`**${o}**`)] },
    { type: "Column", width: 2, items: [T(d || "-")] },
    { type: "Column", width: "44px", items: [sub(at(t), { wrap: false, spacing: "None" })] },
  ],
});
const merged = card([
  { type: "Container", style: "accent", bleed: true, items: [T(`**${MEETING}**`, { size: "Medium" }), sub(WHEN)] },
  T(RECAP, { spacing: "Medium" }),
  section("✅", "Decided", DECISIONS.map(([d, t]) => iconRow(d, t))),
  { type: "Container", spacing: "Medium", items: [T("📌  **Next steps**"), tableHead(), ...STEPS.map(stepRow)] },
  section("❓", "Still open", OPEN_Q.map(([q, t]) => iconRow(q, t))),
  sub("AI summary · times link to the transcript", { spacing: "Medium" }),
], [open]);

const FORMATS: { name: string; what: string; json: Json }[] = [
  { name: "★ 2 + 3 merged (Karthi's pick)", what: "Colour header and icons; next steps as a who / what / by table.", json: merged },
  { name: "1 · Clean list", what: "Plain sections with bullets. Calm, nothing extra.", json: clean },
  { name: "2 · Colour header + icons", what: "A coloured title bar; ✅ decided, 📌 next steps, ❓ still open; times on the right.", json: icons },
  { name: "3 · Next steps as a table", what: "Like 1, but next steps in a who / what / by table.", json: table },
  { name: "4 · Short first", what: "Only the recap and the counts; one click shows the details.", json: short },
];

const useStyles = makeStyles({
  page: { minHeight: "100%", boxSizing: "border-box", padding: "20px 24px", display: "flex", flexDirection: "column", gap: "16px", fontFamily: "Segoe UI, sans-serif" },
  head: { display: "flex", alignItems: "flex-end", justifyContent: "space-between", gap: "16px", flexWrap: "wrap" },
  grid: { display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "18px", alignItems: "start" },
  box: { borderRadius: "14px", padding: "14px 16px 18px", display: "flex", flexDirection: "column", gap: "10px" },
  msg: { display: "flex", gap: "10px", alignItems: "flex-start" },
  face: { flexShrink: 0, width: "40px", height: "40px", borderRadius: "50%", overflow: "hidden", display: "flex", alignItems: "center", justifyContent: "center", backgroundColor: "#fff3eb" },
  bubble: { flex: 1, minWidth: 0, maxWidth: "540px" },
  meta: { display: "flex", gap: "8px", alignItems: "baseline", marginBottom: "4px" },
  frame: { borderRadius: "8px", overflow: "hidden" },
});

export function SummaryLab() {
  const s = useStyles();
  const [dark, setDark] = useState(false);
  const bg = dark ? "#1f1f1f" : "#f5f5f5", boxBg = dark ? "#292929" : "#ffffff", line = dark ? "#3d3d3d" : "#e0e0e0";
  const fg = dark ? "#ffffff" : "#242424", subFg = dark ? "#adadad" : "#616161";
  return (
    <FluentProvider theme={dark ? teamsDarkTheme : teamsLightTheme} style={{ minHeight: "100%", backgroundColor: bg }}>
      <div className={s.page} data-testid="summary-lab" style={{ color: fg }}>
        <div className={s.head}>
          <div>
            <Text size={600} weight="semibold" block>After the meeting: the summary, 4 formats</Text>
            <Text style={{ color: subFg }}>The same meeting in every box, as Max would post it in the meeting chat (real Teams cards). Pick the box you like; the format then stays fixed.</Text>
          </div>
          <Switch checked={dark} onChange={(_, d) => setDark(d.checked)} label="Dark theme" />
        </div>
        <div className={s.grid}>
          {FORMATS.map((f, i) => (
            <div key={i} className={s.box} style={{ backgroundColor: boxBg, border: `1px solid ${line}` }} data-testid={`summary-${i + 1}`}>
              <div>
                <Text size={500} weight="semibold" block>{f.name}</Text>
                <Text size={200} style={{ color: subFg }}>{f.what}</Text>
              </div>
              <div className={s.msg}>
                <div className={s.face}><MaxCharacter state="happy" size={40} interactive={false} /></div>
                <div className={s.bubble}>
                  <div className={s.meta}><Text weight="semibold" size={300}>Max</Text><Text size={200} style={{ color: subFg }}>10:34</Text></div>
                  <div className={s.frame} style={{ border: `1px solid ${line}` }}><RenderedCard json={f.json} dark={dark} /></div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </FluentProvider>
  );
}
