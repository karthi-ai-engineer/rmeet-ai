// Max's own app (left rail "Max"): Home and Knowledge (everyone; Knowledge is real), Setup (real, Step 10: Max says
// who may open it), Health and Costs (mock-ups, static data; admins by Max's answer), My settings (mock-up).
import { useCallback, useEffect, useState, type ReactNode } from "react";
import {
  Avatar,
  Badge,
  Button,
  ProgressBar,
  Spinner,
  Switch,
  Tab,
  TabList,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
  Text,
  Tooltip,
  makeStyles,
  mergeClasses,
  tokens,
} from "@fluentui/react-components";
import {
  ArrowSync16Regular,
  BookSearch20Regular,
  CheckmarkCircle20Filled,
  Clock20Regular,
  DataBarVertical20Regular,
  ErrorCircle20Filled,
  HeartPulse20Regular,
  Home20Regular,
  Code20Regular,
  Search20Regular,
  Person20Regular,
  Settings20Regular,
  Warning20Filled,
} from "@fluentui/react-icons";
import { PEOPLE, type PersonId } from "./mock";
import { MAX_ORANGE, MaxAvatar, personName } from "./ui";
import { RunViewer, SearchTester } from "./DevTools";
import { MaxHome } from "./MaxHome";
import { KnowledgeTab } from "./KnowledgeTab";
import { SetupTab, sampleSetup } from "./SetupTab";
import { SHOWCASE, api, useLive, type ApiSetup } from "./api";
import type { NavTarget } from "./ChatScreen";

const ADMINS: PersonId[] = ["prince", "karthi"]; // showcase mode only (no server): team lead + developer

const useStyles = makeStyles({
  page: { flex: 1, display: "flex", flexDirection: "column", minWidth: 0, backgroundColor: tokens.colorNeutralBackground3 },
  hero: {
    display: "flex", alignItems: "center", gap: "16px", padding: "18px 28px 0", flexShrink: 0,
    backgroundColor: tokens.colorNeutralBackground1, borderBottom: `1px solid ${tokens.colorNeutralStroke2}`,
    backgroundImage: `linear-gradient(90deg, ${MAX_ORANGE}14 0%, transparent 45%)`,
  },
  heroText: { paddingBottom: "14px", minWidth: 0, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }, // many tabs: the subtitle gives way
  heroName: { fontSize: tokens.fontSizeBase600, fontWeight: tokens.fontWeightBold, color: MAX_ORANGE, lineHeight: 1.1 },
  tabs: { marginLeft: "auto", alignSelf: "flex-end", flexShrink: 0 },
  body: { flex: 1, overflowY: "auto", padding: "24px 28px 40px" },
  inner: { maxWidth: "1180px", margin: "0 auto" },
  card: { backgroundColor: tokens.colorNeutralBackground1, borderRadius: tokens.borderRadiusXLarge, boxShadow: tokens.shadow4, padding: "22px 24px" },
  h2: { fontSize: tokens.fontSizeBase500, fontWeight: tokens.fontWeightSemibold, marginBottom: "4px" },
  sub: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase300, marginBottom: "18px", display: "block" },
  muted: { color: tokens.colorNeutralForeground3 },
  note: { display: "flex", gap: "10px", alignItems: "flex-start", padding: "12px 14px", borderRadius: tokens.borderRadiusLarge, backgroundColor: tokens.colorNeutralBackground3, marginTop: "18px" },
  // health + costs
  tiles: { display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: "16px", marginBottom: "20px" },
  tile: { backgroundColor: tokens.colorNeutralBackground1, borderRadius: tokens.borderRadiusXLarge, boxShadow: tokens.shadow4, padding: "18px 20px", display: "flex", flexDirection: "column", gap: "6px" },
  tileLabel: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, fontWeight: tokens.fontWeightSemibold, display: "flex", alignItems: "center", gap: "6px" },
  tileValue: { fontSize: "32px", fontWeight: tokens.fontWeightSemibold, lineHeight: 1.1, fontVariantNumeric: "tabular-nums" },
  two: { display: "grid", gridTemplateColumns: "minmax(0, 1.6fr) minmax(0, 1fr)", gap: "20px", marginTop: "20px" },
  chart: { display: "flex", alignItems: "flex-end", gap: "6px", height: "180px", padding: "8px 0 0", marginLeft: "46px", borderBottom: `1px solid ${tokens.colorNeutralStroke2}`, position: "relative" },
  barWrap: { flex: 1, height: "100%", display: "flex", position: "relative", zIndex: 1, maxWidth: "34px", margin: "0 auto", flexDirection: "column", justifyContent: "flex-end", alignItems: "stretch", cursor: "default" },
  bar: { borderRadius: "4px 4px 0 0", backgroundColor: tokens.colorBrandBackground, minHeight: "2px", transitionProperty: "opacity", transitionDuration: tokens.durationFaster, ":hover": { opacity: 0.8 } },
  barToday: { backgroundColor: tokens.colorBrandBackground, opacity: 0.55 },
  capLine: { position: "absolute", left: 0, right: 0, borderTop: `2px dashed ${tokens.colorNeutralStroke1}` },
  yLabel: { position: "absolute", left: "-46px", width: "40px", textAlign: "right", transform: "translateY(-50%)", fontSize: tokens.fontSizeBase100, color: tokens.colorNeutralForeground3 },
  gridLine: { position: "absolute", left: 0, right: 0, borderTop: `1px solid ${tokens.colorNeutralStroke3}`, pointerEvents: "none" },
  capLabel: { position: "absolute", right: 0, transform: "translateY(-120%)", fontSize: tokens.fontSizeBase100, color: tokens.colorNeutralForeground3 },
  xLabels: { display: "flex", gap: "6px", marginTop: "6px", marginLeft: "46px" },
  xLabel: { flex: 1, textAlign: "center", fontSize: tokens.fontSizeBase100, color: tokens.colorNeutralForeground3 },
  hbarRow: { display: "grid", gridTemplateColumns: "120px 1fr 64px", alignItems: "center", gap: "10px", padding: "7px 0" },
  hbarTrack: { height: "10px", borderRadius: "5px", backgroundColor: tokens.colorNeutralBackground4, overflow: "hidden" },
  hbarFill: { height: "100%", borderRadius: "5px", backgroundColor: tokens.colorBrandBackground },
  num: { textAlign: "right", fontVariantNumeric: "tabular-nums" },
});

// ------------------------------------------------------------------ health
const CHATS_HEALTH = [
  { name: "Product Planning › General", updated: "11:14", behind: "—", horizon: "27 Oct", status: "ok" },
  { name: "Product Planning › New models", updated: "11:12", behind: "—", horizon: "27 Oct", status: "ok" },
  { name: "Product Planning › Pricing", updated: "08:10", behind: "3 h", horizon: "27 Sep", status: "behind" },
  { name: "Product Planning › Budget", updated: "10:58", behind: "—", horizon: "27 Oct", status: "ok" },
  { name: "New model sync", updated: "11:15", behind: "—", horizon: "27 Oct", status: "ok" },
  { name: "Procurement › Suppliers", updated: "11:09", behind: "—", horizon: "27 Oct", status: "ok" },
  { name: "Sales › Big accounts", updated: "—", behind: "—", horizon: "—", status: "error" },
];

function Tile({ label, icon, value, foot, tone }: { label: string; icon: ReactNode; value: ReactNode; foot: ReactNode; tone?: string }) {
  const s = useStyles();
  return (
    <div className={s.tile}>
      <span className={s.tileLabel}>{icon}{label}</span>
      <span className={s.tileValue} style={tone ? { color: tone } : undefined}>{value}</span>
      <Text size={200} className={s.muted}>{foot}</Text>
    </div>
  );
}

function HealthTab() {
  const s = useStyles();
  const status = (st: string) =>
    st === "ok" ? <Badge appearance="tint" color="success" icon={<CheckmarkCircle20Filled />}>Up to date</Badge>
      : st === "behind" ? <Badge appearance="tint" color="warning" icon={<Warning20Filled />}>Catching up</Badge>
        : <Badge appearance="tint" color="danger" icon={<ErrorCircle20Filled />}>No access</Badge>;
  return (
    <>
      <div className={s.tiles}>
        <Tile label="Places up to date" icon={<CheckmarkCircle20Filled primaryFill={tokens.colorPaletteGreenForeground1} />} value="5 of 7" foot="Updated within 30 s of a change" />
        <Tile label="Catching up" icon={<Warning20Filled primaryFill={tokens.colorPaletteMarigoldForeground1} />} value="1" foot="#Pricing: 3 h behind, ~2 min left" />
        <Tile label="Needs attention" icon={<ErrorCircle20Filled primaryFill={tokens.colorPaletteRedForeground1} />} value="1" foot="Sales › Big accounts: Max was removed" />
        <Tile label="Last nightly check" icon={<Clock20Regular />} value="02:00" foot="0 differences fixed · target 0" />
      </div>
      <div className={s.card}>
        <div className={s.h2}>Every place Max reads</div>
        <span className={s.sub}>"Read back to" is Max's knowledge horizon: older messages are not read.</span>
        <Table aria-label="Health per place">
          <TableHeader><TableRow>
            <TableHeaderCell>Place</TableHeaderCell><TableHeaderCell style={{ width: 130 }}>Last update</TableHeaderCell>
            <TableHeaderCell style={{ width: 110 }}>Behind by</TableHeaderCell><TableHeaderCell style={{ width: 130 }}>Read back to</TableHeaderCell>
            <TableHeaderCell style={{ width: 150 }}>Status</TableHeaderCell><TableHeaderCell style={{ width: 150 }} />
          </TableRow></TableHeader>
          <TableBody>
            {CHATS_HEALTH.map((c) => (
              <TableRow key={c.name}>
                <TableCell>{c.name}</TableCell>
                <TableCell>{c.updated}</TableCell>
                <TableCell style={c.status === "behind" ? { color: tokens.colorPaletteMarigoldForeground1, fontWeight: 600 } : undefined}>{c.behind}</TableCell>
                <TableCell>{c.horizon}</TableCell>
                <TableCell>{status(c.status)}</TableCell>
                <TableCell>
                  {c.status === "behind" && <Button size="small" icon={<ArrowSync16Regular />}>Catch up now</Button>}
                  {c.status === "error" && <Button size="small">How to fix</Button>}
                  {c.status === "ok" && <Button size="small" appearance="subtle">Read further back</Button>}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </>
  );
}

// ------------------------------------------------------------------ costs
const DAYS = [
  ["13", 0.21], ["14", 0.34], ["15", 0.05], ["16", 0.04], ["17", 0.41], ["18", 0.52], ["19", 0.38],
  ["20", 0.61], ["21", 0.47], ["22", 0.06], ["23", 0.03], ["24", 0.44], ["25", 0.58], ["26", 0.37],
] as const;
const BY_TASK = [["Answers", 0.19], ["Summaries", 0.07], ["Plans", 0.05], ["Briefs + digest", 0.03], ["Search (re-rank)", 0.02], ["Memory", 0.01]] as const;

function CostsTab() {
  const s = useStyles();
  const max = 1.0; // daily cap
  const scale = (v: number) => `${(v / max) * 100}%`;
  return (
    <>
      <div className={s.tiles}>
        <div className={s.tile}>
          <span className={s.tileLabel}>Today</span>
          <span className={s.tileValue}>$0.37</span>
          <ProgressBar value={0.37} thickness="large" />
          <Text size={200} className={s.muted}>37% of the $1.00 daily budget</Text>
        </div>
        <Tile label="This week" icon={null} value="$2.29" foot="Mon-Wed · last week $2.71" />
        <Tile label="Per answer (average)" icon={null} value="$0.006" foot="Target ≤ $0.01 · 61 answers today" />
        <div className={s.tile}>
          <span className={s.tileLabel}>Test budget (this week)</span>
          <span className={s.tileValue}>$1.80</span>
          <ProgressBar value={0.36} thickness="large" color="success" />
          <Text size={200} className={s.muted}>of $5.00 · nightly answer tests</Text>
        </div>
      </div>
      <div className={s.two}>
        <div className={s.card}>
          <div className={s.h2}>Spend per day</div>
          <span className={s.sub}>Last 14 days · dashed line = daily budget ($1.00)</span>
          <div className={s.chart}>
            {[0.25, 0.5, 0.75].map((g) => (
              <div key={g} className={s.gridLine} style={{ bottom: `${g * 100}%` }}><span className={s.yLabel}>${g.toFixed(2)}</span></div>
            ))}
            <div className={s.capLine} style={{ bottom: "100%" }}><span className={s.capLabel}>$1.00 budget</span></div>
            {DAYS.map(([d, v], i) => (
              <Tooltip key={d} content={`${d} Nov: $${v.toFixed(2)}`} relationship="label">
                <div className={s.barWrap}>
                  <div className={mergeClasses(s.bar, i === DAYS.length - 1 && s.barToday)} style={{ height: scale(v) }} />
                </div>
              </Tooltip>
            ))}
          </div>
          <div className={s.xLabels}>{DAYS.map(([d], i) => <span key={d} className={s.xLabel}>{i === DAYS.length - 1 ? "Today" : d}</span>)}</div>
        </div>
        <div className={s.card}>
          <div className={s.h2}>Today by kind of work</div>
          <span className={s.sub}>Where today's $0.37 went</span>
          {BY_TASK.map(([k, v]) => (
            <div key={k} className={s.hbarRow}>
              <Text size={200}>{k}</Text>
              <div className={s.hbarTrack}><div className={s.hbarFill} style={{ width: `${(v / 0.19) * 100}%` }} /></div>
              <Text size={200} className={s.num}>${v.toFixed(2)}</Text>
            </div>
          ))}
          <div className={s.note}>
            <DataBarVertical20Regular />
            <Text size={200}>Main model handled 98% of calls; the backup model 2% (2 time-outs). Speech and the local voice are free.</Text>
          </div>
        </div>
      </div>
    </>
  );
}

// ------------------------------------------------------------------ my settings (everyone)
function MySettingsTab({ me }: { me: PersonId }) {
  const s = useStyles();
  return (
    <div className={s.card} style={{ maxWidth: 760 }}>
      <div className={s.h2}>My settings</div>
      <span className={s.sub}>Only for you, {personName(me)}.</span>
      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <Switch defaultChecked label="Reminders and chases about my tasks" />
        <Switch defaultChecked label="Meeting briefs before my meetings" />
        <Switch defaultChecked label="Morning summary of my day" />
        <Switch defaultChecked={false} label="Weekly digest also as a private message" />
      </div>
      <div className={s.note}><Person20Regular />
        <Text size={200}>To see or correct what Max remembers about you, ask Max in your chat: "What do you know about me?"</Text></div>
    </div>
  );
}

const EVERYONE_TABS = ["home", "knowledge", "mine"];
const MAX_SAYS_TABS = ["setup", "health", "costs"]; // shown by Max's answer (GET /setup), never by a list in the page
const ROLE_LABEL: Record<string, string> = { admin: "Team lead", owner: "Team owner", member: "Member" };

export function MaxApp({ me, initialTab, initialStep, onOpen }: { me: PersonId; initialTab?: string; initialStep?: number; onOpen?: (to: NavTarget) => void }) {
  const s = useStyles();
  // Who may open what: Max's answer (real mode); the showcase has no server, so the old fixed list stands in.
  const [setup, setSetup] = useState<ApiSetup | null>(() => (SHOWCASE ? sampleSetup(ADMINS.includes(me)) : null));
  const [setupLoaded, setSetupLoaded] = useState(SHOWCASE);
  const loadSetup = useCallback(() => {
    if (SHOWCASE) return;
    api.setup(me).then(setSetup, () => setSetup(null)).finally(() => setSetupLoaded(true)); // Max down: no admin tabs
  }, [me]);
  useEffect(loadSetup, [loadSetup]);
  useLive((e) => { if (e.type === "reset" || e.type === "connected") loadSetup(); }, !SHOWCASE);
  const role = setup?.viewer.role;
  const admin = role === "admin";
  const canOpenSetup = !!setup?.can_open;

  const allowed = (t: string) => EVERYONE_TABS.includes(t) || (t === "setup" && canOpenSetup) ||
    ((t === "health" || t === "costs") && admin) || ((t === "search" || t === "runs") && me === "karthi");
  const [tab, setTab] = useState(initialTab ?? "home");
  const waiting = !setupLoaded && MAX_SAYS_TABS.includes(tab); // asked for an admin tab: wait for Max's answer
  const shown = waiting ? tab : allowed(tab) ? tab : "home";
  // ?mtab=knowledge&q=... opens Knowledge and runs that search (first open only)
  const [initialQuery] = useState(() => (tab === "knowledge" ? new URLSearchParams(window.location.search).get("q") ?? undefined : undefined));
  const person = PEOPLE.find((p) => p.id === me)!;
  const badge = !role ? null : admin && me === "karthi" ? "Developer and admin" : ROLE_LABEL[role] ?? "Member";
  return (
    <div className={s.page}>
      <div className={s.hero}>
        <div style={{ paddingBottom: 14 }}><MaxAvatar size={52} /></div>
        <div className={s.heroText}>
          <div className={s.heroName}>Max</div>
          <Text className={s.muted} wrap={false} truncate block>Your AI teammate · Thirdwave · Product Planning</Text>
        </div>
        <div style={{ paddingBottom: 14, marginLeft: 12, flexShrink: 0, whiteSpace: "nowrap" }}>
          {badge && (
            <Badge appearance="outline" icon={<Avatar size={16} name={person.name} color={person.color} />} data-testid="max-role">
              {badge}
            </Badge>
          )}
        </div>
        <TabList className={s.tabs} selectedValue={shown} onTabSelect={(_, d) => setTab(String(d.value))}>
          <Tab value="home" icon={<Home20Regular />}>Home</Tab>
          <Tab value="knowledge" icon={<BookSearch20Regular />} data-testid="knowledge-tab">Knowledge</Tab>
          {canOpenSetup && <Tab value="setup" icon={<Settings20Regular />} data-testid="setup-tab">Setup</Tab>}
          {admin && <Tab value="health" icon={<HeartPulse20Regular />}>Health</Tab>}
          {admin && <Tab value="costs" icon={<DataBarVertical20Regular />}>Costs</Tab>}
          {me === "karthi" && <Tab value="search" icon={<Search20Regular />}>Search tester</Tab>}
          {me === "karthi" && <Tab value="runs" icon={<Code20Regular />}>Runs</Tab>}
          <Tab value="mine" icon={<Person20Regular />}>My settings</Tab>
        </TabList>
      </div>
      <div className={s.body}>
        <div className={s.inner}>
          {waiting && <Spinner size="small" label="Loading…" style={{ marginTop: 40 }} />}
          {!waiting && <>
            {shown === "home" && <MaxHome me={me} onOpen={onOpen} onSettings={() => setTab("mine")} />}
            {shown === "knowledge" && <KnowledgeTab me={me} initialQuery={initialQuery} />}
            {shown === "setup" && setup && <SetupTab me={me} setup={setup} onSetup={setSetup} initialStep={initialStep ?? 0} />}
            {shown === "health" && <HealthTab />}
            {shown === "costs" && <CostsTab />}
            {shown === "mine" && <MySettingsTab me={me} />}
            {shown === "search" && <SearchTester />}
            {shown === "runs" && <RunViewer />}
          </>}
        </div>
      </div>
    </div>
  );
}
