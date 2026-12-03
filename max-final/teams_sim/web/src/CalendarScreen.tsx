// Calendar (work week) + meeting details. Real mode: the person's calendar from the simulated Outlook (live, the now
// line and countdowns follow the simulator's clock). Showcase mode: the agreed design mock-up on static data.
import { useEffect, useMemo, useState } from "react";
import {
  Avatar,
  Badge,
  Button,
  Divider,
  Input,
  Text,
  Tooltip,
  makeStyles,
  mergeClasses,
  tokens,
} from "@fluentui/react-components";
import {
  Add20Regular,
  CalendarToday20Regular,
  Checkmark16Regular,
  ChevronLeft20Regular,
  ChevronRight20Regular,
  Clock16Regular,
  Dismiss16Regular,
  Dismiss20Regular,
  Location16Regular,
  LockClosed12Regular,
  Video20Filled,
} from "@fluentui/react-icons";
import { PEOPLE, type PersonId } from "./mock";
import { MAX_ORANGE, MaxAvatar, RichText, Sources, personName } from "./ui";
import { api, useLive, type Answer, type ApiMeeting } from "./api";
import type { NavTarget } from "./ChatScreen";

interface Meeting {
  id: string;
  title: string;
  day: number; // 0 = Mon 24 Nov … 4 = Fri 28 Nov
  start: number; // hours, e.g. 10.5 = 10:30
  end: number;
  people: PersonId[];
  organizer: PersonId;
  agenda: string[];
  bookedByMax?: boolean;
  brief?: { text: string; sources: { n: number; title: string; where: string }[] };
}

const DAYS = ["Mon 24", "Tue 25", "Wed 26", "Thu 27", "Fri 28"];
const TODAY = 2; // Wed 26 Nov
const NOW = 11.25; // 11:15
const START_H = 8;
const END_H = 19;
const HOUR_PX = 60;

const MEETINGS: Meeting[] = [
  { id: "m1", title: "Pricing weekly", day: 0, start: 10, end: 11, people: ["prince", "rachitaa", "karthi"], organizer: "prince", agenda: ["Memory prices", "Big account quotes"] },
  { id: "m2", title: "Supplier call: GPU", day: 1, start: 14, end: 15, people: ["praga", "prince"], organizer: "praga", agenda: ["Supplier B delivery date", "Volume discount"] },
  { id: "m3", title: "1:1 Prince / Praga", day: 2, start: 14.5, end: 15, people: ["prince", "praga"], organizer: "prince", agenda: ["Price list status"], bookedByMax: true },
  { id: "m4", title: "Northwind quote review", day: 2, start: 16, end: 16.5, people: ["rachitaa", "prince"], organizer: "rachitaa", agenda: ["Old vs new price", "Delivery date"] },
  {
    id: "m5", title: "New model check-in", day: 4, start: 10, end: 11, people: ["prince", "praga", "rachitaa", "karthi"], organizer: "prince",
    agenda: ["Launch date", "GPU supplier decision", "Price list"],
    brief: {
      text: "Open from last time:\n⚠️ Price list (Praga) is 2 days late [1]\n⚠️ GPU supplier decision is blocked: waiting for Supplier B's date [1]\n✅ Stock plan done [1]\n📌 Launch date is **Wed 15 Jan** (moved from 8 Jan) [2]",
      sources: [
        { n: 1, title: "New model launch plan", where: "Product Planning › Plans" },
        { n: 2, title: "New models thread, 18 Nov", where: "Prince, 11:05" },
      ],
    },
  },
  { id: "m6", title: "IT: Max status", day: 3, start: 9, end: 9.5, people: ["karthi", "prince"], organizer: "karthi", agenda: ["Health view", "Costs this week"] },
  { id: "m7", title: "Sales team sync", day: 3, start: 11, end: 12, people: ["rachitaa"], organizer: "rachitaa", agenda: ["Pipeline"] },
];

const fmt = (h: number) => `${String(Math.floor(h)).padStart(2, "0")}:${h % 1 ? "30" : "00"}`;
const DAY_NAMES = ["Mon 24 Nov", "Tue 25 Nov", "Wed 26 Nov", "Thu 27 Nov", "Fri 28 Nov"];

const useStyles = makeStyles({
  wrap: { flex: 1, display: "flex", minWidth: 0, minHeight: 0, backgroundColor: tokens.colorNeutralBackground1 },
  main: { flex: 1, display: "flex", flexDirection: "column", minWidth: 0 },
  top: { display: "flex", alignItems: "center", gap: "8px", padding: "10px 16px", borderBottom: `1px solid ${tokens.colorNeutralStroke2}` },
  title: { fontSize: tokens.fontSizeBase500, fontWeight: tokens.fontWeightBold, marginRight: "12px" },
  head: { display: "flex", paddingLeft: "56px", borderBottom: `1px solid ${tokens.colorNeutralStroke2}` },
  dayHead: { flex: 1, padding: "8px 10px", fontSize: tokens.fontSizeBase300, color: tokens.colorNeutralForeground2 },
  dayToday: { color: tokens.colorBrandForeground1, fontWeight: tokens.fontWeightBold },
  grid: { flex: 1, overflowY: "auto", display: "flex", position: "relative" },
  hours: { width: "56px", flexShrink: 0 },
  hour: { height: `${HOUR_PX}px`, fontSize: tokens.fontSizeBase100, color: tokens.colorNeutralForeground3, textAlign: "right", paddingRight: "8px", transform: "translateY(-6px)" },
  col: { flex: 1, position: "relative", borderLeft: `1px solid ${tokens.colorNeutralStroke3}` },
  colToday: { backgroundColor: tokens.colorNeutralBackground2 },
  line: { height: `${HOUR_PX}px`, borderTop: `1px solid ${tokens.colorNeutralStroke3}` },
  event: {
    position: "absolute", left: "4px", right: "6px", padding: "4px 8px", overflow: "hidden", cursor: "pointer",
    borderRadius: tokens.borderRadiusMedium, borderLeft: `4px solid ${tokens.colorBrandStroke1}`,
    backgroundColor: tokens.colorBrandBackground2, color: tokens.colorNeutralForeground1, fontSize: tokens.fontSizeBase200,
    ":hover": { boxShadow: tokens.shadow4 },
  },
  eventActive: { backgroundColor: tokens.colorBrandBackground, color: tokens.colorNeutralForegroundOnBrand, borderLeftColor: tokens.colorBrandStroke1 },
  eventMax: { borderLeftColor: MAX_ORANGE },
  now: { position: "absolute", left: 0, right: 0, height: "2px", backgroundColor: tokens.colorPaletteRedBackground3, zIndex: 2 },
  nowDot: { position: "absolute", left: "-5px", top: "-4px", width: "10px", height: "10px", borderRadius: "50%", backgroundColor: tokens.colorPaletteRedBackground3 },
  // details panel
  panel: { width: "420px", flexShrink: 0, overflowY: "auto", borderLeft: `1px solid ${tokens.colorNeutralStroke2}`, backgroundColor: tokens.colorNeutralBackground1 },
  pHead: { display: "flex", alignItems: "flex-start", gap: "8px", padding: "16px 12px 8px 20px" },
  pBody: { padding: "0 20px 20px", display: "flex", flexDirection: "column", gap: "14px" },
  label: { fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground3, fontWeight: tokens.fontWeightSemibold, marginBottom: "4px" },
  person: { display: "flex", alignItems: "center", gap: "8px", padding: "3px 0" },
  brief: {
    borderRadius: tokens.borderRadiusLarge, padding: "12px 14px", backgroundColor: tokens.colorNeutralBackground2,
    borderLeft: `3px solid ${MAX_ORANGE}`,
  },
  countdown: {
    display: "inline-flex", alignItems: "baseline", gap: "6px", padding: "6px 12px", borderRadius: tokens.borderRadiusCircular,
    backgroundColor: tokens.colorNeutralBackground3, fontWeight: tokens.fontWeightSemibold,
  },
  // live calendar
  eventCancelled: { textDecorationLine: "line-through", opacity: 0.6, backgroundColor: tokens.colorNeutralBackground3, borderLeftColor: tokens.colorNeutralStroke1 },
  eventDeclined: { opacity: 0.45 },
  eventTentative: {
    backgroundImage: `repeating-linear-gradient(135deg, transparent 0 6px, ${tokens.colorNeutralBackground1} 6px 9px)`,
  },
  eventSolo: { backgroundColor: tokens.colorNeutralBackground3, borderLeftColor: tokens.colorNeutralStroke1 },
  eventOof: { backgroundColor: tokens.colorPaletteBerryBackground1, borderLeftColor: tokens.colorPaletteBerryBorderActive },
  tag: { color: "#fff", borderRadius: "8px", padding: "0 6px", fontSize: "10px", fontWeight: 600, flexShrink: 0 },
  answer: { fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground3 },
  cancelledBox: { padding: "8px 12px", borderRadius: tokens.borderRadiusMedium, backgroundColor: tokens.colorPaletteRedBackground1, color: tokens.colorPaletteRedForeground1 },
  row: { display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" },
  error: { color: tokens.colorPaletteRedForeground1, fontSize: tokens.fontSizeBase200 },
});

// ------------------------------------------------------------------ live calendar (the simulated Outlook)

const HOUR_MS = 3_600_000;
const DAY_MS = 24 * HOUR_MS;
const ms = (iso: string) => new Date(iso).getTime();
// Times on screen are in the team's time zone, from Max's [time] settings (the server sends it with the clock).
const FORMATS = new Map<string, Intl.DateTimeFormat>();
function format(tz: string): Intl.DateTimeFormat {
  let f = FORMATS.get(tz);
  if (!f) {
    const opts = { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" } as const;
    try { f = new Intl.DateTimeFormat("en-CA", { ...opts, timeZone: tz }); } catch { f = new Intl.DateTimeFormat("en-CA", { ...opts, timeZone: "UTC" }); }
    FORMATS.set(tz, f);
  }
  return f;
}
/** A UTC time as calendar parts in zone `tz`: day key "2026-11-30", weekday (0 = Sun), hours as a number (10.5 = 10:30), "10:30". */
function zoned(t: number, tz: string) {
  const p = Object.fromEntries(format(tz).formatToParts(new Date(t)).map((x) => [x.type, x.value]));
  const key = `${p.year}-${p.month}-${p.day}`;
  const h = Number(p.hour) % 24, m = Number(p.minute);
  return { key, dow: new Date(key + "T00:00:00Z").getUTCDay(), h: h + m / 60, hm: `${String(h).padStart(2, "0")}:${p.minute}` };
}
/** The zone's short name for labels ("CET"), or its city when the browser only knows an offset ("Tokyo time"). */
function zoneName(tz: string): string {
  try {
    const n = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "short" }).formatToParts(new Date()).find((x) => x.type === "timeZoneName")?.value ?? tz;
    return /^(GMT|UTC)[+-]/.test(n) ? `${(tz.split("/").pop() ?? tz).replace(/_/g, " ")} time` : n;
  } catch { return tz; }
}
const addDays = (key: string, n: number) => new Date(Date.parse(key + "T00:00:00Z") + n * DAY_MS).toISOString().slice(0, 10);
/** The work week to show for a moment: its Monday (on a weekend: the coming Monday). */
function mondayOf(t: number, tz: string): string {
  const { key, dow } = zoned(t, tz);
  return addDays(key, dow === 0 ? 1 : dow === 6 ? 2 : 1 - dow);
}
const hm = (t: number, tz: string) => zoned(t, tz).hm;
const dayLabel = (key: string, long = false) =>
  new Date(key + "T00:00:00Z").toLocaleDateString("en-GB", { timeZone: "UTC", weekday: "short", day: "numeric", ...(long ? { month: "short" } : {}) });
const ANSWER: Record<Answer, string> = { organizer: "Organizer", accepted: "Accepted", declined: "Declined", tentativelyAccepted: "Tentative", none: "No answer" };

/** "Starts in 15 min" … "In progress" … "Ended": the meeting's state at the simulated now. */
function countdown(m: ApiMeeting, now: number, tz: string): string {
  if (m.cancelled) return "Cancelled";
  const start = ms(m.start), end = ms(m.end);
  if (now >= end) return "Ended";
  if (now >= start) return `In progress · ends in ${Math.max(1, Math.ceil((end - now) / 60_000))} min`;
  const min = Math.ceil((start - now) / 60_000);
  if (min < 60) return `Starts in ${min} min`;
  if (min < 24 * 60) return `Starts in ${Math.floor(min / 60)} h ${min % 60} min`;
  const days = Math.round((Date.parse(zoned(start, tz).key) - Date.parse(zoned(now, tz).key)) / DAY_MS);
  return days === 1 ? "Starts tomorrow" : `Starts in ${days} days`;
}

/** Meetings of one day side by side when they overlap: each gets its lane and how many lanes its group has. */
function lanes(day: ApiMeeting[]): Map<string, { lane: number; of: number }> {
  const out = new Map<string, { lane: number; of: number }>();
  const sorted = [...day].sort((a, b) => ms(a.start) - ms(b.start) || ms(b.end) - ms(a.end));
  let group: ApiMeeting[] = [], ends: number[] = [], groupEnd = 0;
  const close = () => { group.forEach((m) => { out.set(m.id, { ...out.get(m.id)!, of: ends.length }); }); group = []; ends = []; };
  for (const m of sorted) {
    if (group.length && ms(m.start) >= groupEnd) close();
    let lane = ends.findIndex((e) => e <= ms(m.start));
    if (lane < 0) { lane = ends.length; ends.push(0); }
    ends[lane] = ms(m.end);
    groupEnd = Math.max(groupEnd, ms(m.end));
    group.push(m);
    out.set(m.id, { lane, of: 1 });
  }
  close();
  return out;
}

function CalendarLive({ me, initialMeeting, onOpen }: { me: PersonId; initialMeeting?: string; onOpen?: (to: NavTarget) => void }) {
  const s = useStyles();
  const [offset, setOffset] = useState<number | null>(null); // simulated time - real time (ms)
  const [tz, setTz] = useState("UTC"); // the team's time zone ([time] settings)
  const [lead, setLead] = useState(15); // Max posts the brief this many minutes before ([briefs] lead_min)
  const [tick, setTick] = useState(Date.now());
  const now = tick + (offset ?? 0);
  const [monday, setMonday] = useState<string | null>(null);
  const [byHand, setByHand] = useState(false); // the person moved to another week: time travel doesn't move it back
  const [meetings, setMeetings] = useState<ApiMeeting[]>([]);
  const [reload, setReload] = useState(0);
  const [openId, setOpenId] = useState<string | null>(initialMeeting ?? null);
  const loadClock = () => api.clock().then((c) => {
    setTz(c.team_timezone || c.tz || "UTC");
    if (typeof c.brief_lead_min === "number") setLead(c.brief_lead_min);
    setOffset(c.offset_s * 1000);
  }).catch(() => setOffset((o) => o ?? 0));
  useEffect(() => { loadClock(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const t = window.setInterval(() => setTick(Date.now()), 1000); return () => window.clearInterval(t); }, []);
  // the week of the (simulated) now: at the start, and again after time travel unless the person changed weeks by hand
  useEffect(() => { if (offset !== null && !byHand) setMonday(mondayOf(Date.now() + offset, tz)); }, [offset, tz, byHand]);
  useEffect(() => {
    if (!monday) return;
    let gone = false;
    api.calendar(me, monday, addDays(monday, 5)).then((ms_) => { if (!gone) setMeetings(ms_); }).catch(() => {});
    return () => { gone = true; };
  }, [me, monday, reload]);
  useLive((e) => {
    if (e.type === "clock" || e.type === "reset") loadClock();
    if (e.type === "calendar" || e.type === "reset" || e.type === "connected" || e.type === "chats") setReload((r) => r + 1);
  });

  const days = monday ? [0, 1, 2, 3, 4].map((i) => addDays(monday, i)) : [];
  const today = zoned(now, tz).key;
  const byDay = useMemo(() => days.map((d) => meetings.filter((m) => zoned(ms(m.start), tz).key === d)), [meetings, monday, tz]); // eslint-disable-line react-hooks/exhaustive-deps
  const placed = useMemo(() => byDay.map(lanes), [byDay]);
  const open = meetings.find((m) => m.id === openId);
  const hours = Array.from({ length: END_H - START_H }, (_, i) => START_H + i);
  const top = (h: number) => (Math.min(Math.max(h, START_H), END_H) - START_H) * HOUR_PX;
  const range = monday ? `${dayLabel(days[0], true)} – ${dayLabel(days[4], true)} ${days[4].slice(0, 4)}` : "";
  const nowPos = zoned(now, tz);
  const week = (n: number) => { if (monday) { setByHand(true); setMonday(addDays(monday, n)); } };

  return (
    <div className={s.wrap} data-testid="calendar">
      <div className={s.main}>
        <div className={s.top}>
          <span className={s.title}>Calendar</span>
          <Button icon={<CalendarToday20Regular />} data-testid="cal-today" onClick={() => { setByHand(false); setMonday(mondayOf(now, tz)); }}>Today</Button>
          <Button appearance="subtle" icon={<ChevronLeft20Regular />} aria-label="Previous week" data-testid="cal-prev"
            onClick={() => week(-7)} />
          <Button appearance="subtle" icon={<ChevronRight20Regular />} aria-label="Next week" data-testid="cal-next"
            onClick={() => week(7)} />
          <Text weight="semibold" data-testid="cal-range">{range}</Text>
          <div style={{ flex: 1 }} />
          <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>Work week · {zoneName(tz)}</Text>
          <Tooltip content="In the simulator, ask Max to set up a meeting" relationship="description">
            <Button appearance="primary" icon={<Add20Regular />} disabled>New meeting</Button>
          </Tooltip>
        </div>
        <div className={s.head}>
          {days.map((d) => <div key={d} className={mergeClasses(s.dayHead, d === today && s.dayToday)}>{dayLabel(d)}{d === today ? " · Today" : ""}</div>)}
        </div>
        <div className={s.grid}>
          <div className={s.hours}>{hours.map((h) => <div key={h} className={s.hour}>{h > START_H ? fmt(h) : ""}</div>)}</div>
          {days.map((d, i) => (
            <div key={d} className={mergeClasses(s.col, d === today && s.colToday)}>
              {hours.map((h) => <div key={h} className={s.line} />)}
              {d === nowPos.key && nowPos.h >= START_H && nowPos.h <= END_H && (
                <div className={s.now} style={{ top: top(nowPos.h) }} data-testid="now-line"><span className={s.nowDot} /></div>
              )}
              {byDay[i].map((m) => {
                const a = zoned(ms(m.start), tz).h, b = a + (ms(m.end) - ms(m.start)) / HOUR_MS;
                const { lane, of } = placed[i].get(m.id) ?? { lane: 0, of: 1 };
                const solo = m.people.length < 2;
                return (
                  <div key={m.id} data-testid="cal-event" data-subject={m.subject}
                    className={mergeClasses(s.event, solo && s.eventSolo, m.show_as === "oof" && s.eventOof,
                      m.by_max && s.eventMax, (m.my_response === "none" || m.my_response === "tentativelyAccepted") && !m.cancelled && s.eventTentative,
                      m.my_response === "declined" && s.eventDeclined, m.cancelled && s.eventCancelled, m.id === openId && s.eventActive)}
                    style={{ top: top(a) + 1, height: Math.max(top(b) - top(a) - 3, 18), boxSizing: "border-box",
                      left: `calc(${(lane / of) * 100}% + 4px)`, width: `calc(${100 / of}% - 10px)`, right: "auto" }}
                    onClick={() => setOpenId(m.id)} title={`${m.subject} · ${hm(ms(m.start), tz)} – ${hm(ms(m.end), tz)}`}>
                    <div style={{ fontWeight: 600, display: "flex", alignItems: "center", gap: 6 }}>
                      <span style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{m.subject}</span>
                      {m.private && <LockClosed12Regular aria-label="Private" />}
                      {m.brief && !m.cancelled && <span className={s.tag} style={{ background: MAX_ORANGE }} title="Max posted a brief in the meeting chat">Brief</span>}
                    </div>
                    {b - a >= 0.75 && <div>{hm(ms(m.start), tz)} – {hm(ms(m.end), tz)}{solo ? "" : ` · ${personName(m.organizer)}`}</div>}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      </div>
      {open && <MeetingPanel key={open.id} m={open} me={me} now={now} tz={tz} lead={lead} onClose={() => setOpenId(null)} onOpen={onOpen}
        onChanged={(next) => setMeetings((list) => list.map((x) => (x.id === next.id ? next : x)))} />}
    </div>
  );
}

function MeetingPanel({ m, me, now, tz, lead, onClose, onOpen, onChanged }: {
  m: ApiMeeting; me: PersonId; now: number; tz: string; lead: number; onClose: () => void; onOpen?: (to: NavTarget) => void; onChanged: (m: ApiMeeting) => void;
}) {
  const s = useStyles();
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const start = ms(m.start), end = ms(m.end);
  const live = !m.cancelled && now < end;
  const before = Math.ceil(lead) + 1; // just before Max posts the brief
  const jumpAt = start - before * 60_000;
  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));
  const answer = (r: "accepted" | "declined") => api.respond(me, m.id, r).then(onChanged, fail);
  const cancel = () => api.cancelMeeting(me, m.id, reason.trim()).then((x) => { setCancelling(false); onChanged(x); }, fail);
  const organizer = m.people.find((p) => p.response === "organizer");
  return (
    <aside className={s.panel} data-testid="meeting-panel">
      <div className={s.pHead}>
        <div style={{ flex: 1 }}>
          <Text size={500} weight="bold" block style={m.cancelled ? { textDecorationLine: "line-through" } : undefined}>{m.subject}</Text>
          <Text size={300} style={{ color: tokens.colorNeutralForeground2 }}>
            {dayLabel(zoned(start, tz).key, true)} · {hm(start, tz)} – {hm(end, tz)} {zoneName(tz)}
          </Text>
        </div>
        <Button appearance="subtle" icon={<Dismiss20Regular />} onClick={onClose} aria-label="Close" />
      </div>
      <div className={s.pBody}>
        {m.cancelled && <div className={s.cancelledBox}>Cancelled by {organizer?.name ?? personName(m.organizer)}</div>}
        <div className={s.row}>
          {m.online && m.chat_id && !m.cancelled && (
            <Button appearance="primary" icon={<Video20Filled />} data-testid="join" onClick={() => onOpen?.({ view: "chat", chat: m.chat_id! })}>Join</Button>
          )}
          <span className={s.countdown} data-testid="countdown"><Clock16Regular style={{ alignSelf: "center" }} />{countdown(m, now, tz)}</span>
          {live && jumpAt > now && (
            <Button size="small" appearance="subtle" data-testid="jump-before" onClick={() => api.travelTo(new Date(jumpAt).toISOString()).catch(fail)}>
              Jump to {before} min before
            </Button>
          )}
        </div>
        {m.by_max && (
          <Badge appearance="tint" color="warning" icon={<MaxAvatar size={14} />}>Booked by Max for {personName(m.organizer)} (approved)</Badge>
        )}
        {m.brief && !m.cancelled && (
          <div className={s.brief}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <MaxAvatar size={20} />
              <Text weight="semibold" style={{ color: MAX_ORANGE, flex: 1 }}>Max's brief is in the meeting chat</Text>
              {m.chat_id && <Button size="small" onClick={() => onOpen?.({ view: "chat", chat: m.chat_id! })}>Open</Button>}
            </div>
          </div>
        )}
        {!m.is_organizer && live && (
          <div className={s.row}>
            <Text size={200} className={s.answer}>Your answer:</Text>
            <Button size="small" icon={<Checkmark16Regular />} appearance={m.my_response === "accepted" ? "primary" : "secondary"}
              data-testid="accept" onClick={() => answer("accepted")}>Accept</Button>
            <Button size="small" icon={<Dismiss16Regular />} appearance={m.my_response === "declined" ? "primary" : "secondary"}
              data-testid="decline" onClick={() => answer("declined")}>Decline</Button>
          </div>
        )}
        {m.is_organizer && live && m.people.length > 1 && (cancelling ? (
          <div className={s.row}>
            <Input size="small" style={{ flex: 1, minWidth: 180 }} placeholder="Reason (sent to everyone)" value={reason}
              onChange={(_, d) => setReason(d.value)} data-testid="cancel-reason" />
            <Button size="small" appearance="primary" onClick={cancel} data-testid="cancel-send">Cancel meeting</Button>
            <Button size="small" appearance="subtle" onClick={() => setCancelling(false)}>Keep it</Button>
          </div>
        ) : (
          <div><Button size="small" onClick={() => setCancelling(true)} data-testid="cancel-meeting">Cancel meeting…</Button></div>
        ))}
        {error && <Text className={s.error}>{error}</Text>}
        {m.location && <div className={s.row}><Location16Regular /><Text>{m.location}</Text></div>}
        {m.people.length > 1 && (
          <div>
            <div className={s.label}>Agenda</div>
            {m.agenda.length ? m.agenda.map((a, i) => <Text key={i} block>{i + 1}. {a}</Text>)
              : <Text style={{ color: tokens.colorNeutralForeground3 }}>No agenda in the invite</Text>}
            {m.notes && <Text block style={{ marginTop: 6, whiteSpace: "pre-wrap" }}>{m.notes}</Text>}
          </div>
        )}
        <Divider />
        <div>
          <div className={s.label}>People · {m.people.length}</div>
          {m.people.map((p) => {
            const person = PEOPLE.find((x) => x.id === p.id);
            return (
              <div key={p.address} className={s.person} data-testid="meeting-person" data-answer={p.response}>
                <Avatar size={28} name={p.name} color={person?.color ?? "neutral"} />
                <Text style={{ flex: 1, opacity: p.response === "declined" ? 0.55 : 1 }}>
                  {p.name}{p.outside && <Badge appearance="outline" size="small" style={{ marginLeft: 6 }}>Guest</Badge>}
                </Text>
                <Text className={s.answer}>{ANSWER[p.response]}</Text>
              </div>
            );
          })}
        </div>
      </div>
    </aside>
  );
}

export function CalendarScreen({ me, initialMeeting, real, onOpen }: { me: PersonId; initialMeeting?: string; real?: boolean; onOpen?: (to: NavTarget) => void }) {
  return real ? <CalendarLive me={me} initialMeeting={initialMeeting} onOpen={onOpen} /> : <CalendarMock me={me} initialMeeting={initialMeeting} />;
}

function CalendarMock({ me, initialMeeting }: { me: PersonId; initialMeeting?: string }) {
  const s = useStyles();
  const mine = MEETINGS.filter((m) => m.people.includes(me));
  const [openId, setOpenId] = useState<string | null>(initialMeeting && mine.some((m) => m.id === initialMeeting) ? initialMeeting : null);
  const open = mine.find((m) => m.id === openId);
  const hours = Array.from({ length: END_H - START_H }, (_, i) => START_H + i);
  const top = (h: number) => (h - START_H) * HOUR_PX;

  return (
    <div className={s.wrap}>
      <div className={s.main}>
        <div className={s.top}>
          <span className={s.title}>Calendar</span>
          <Button icon={<CalendarToday20Regular />}>Today</Button>
          <Button appearance="subtle" icon={<ChevronLeft20Regular />} aria-label="Previous week" />
          <Button appearance="subtle" icon={<ChevronRight20Regular />} aria-label="Next week" />
          <Text weight="semibold">24 – 28 November 2026</Text>
          <div style={{ flex: 1 }} />
          <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>Work week · JST</Text>
          <Button appearance="primary" icon={<Add20Regular />}>New meeting</Button>
        </div>
        <div className={s.head}>
          {DAYS.map((d, i) => <div key={d} className={mergeClasses(s.dayHead, i === TODAY && s.dayToday)}>{d}{i === TODAY ? " · Today" : ""}</div>)}
        </div>
        <div className={s.grid}>
          <div className={s.hours}>{hours.map((h) => <div key={h} className={s.hour}>{h > START_H ? fmt(h) : ""}</div>)}</div>
          {DAYS.map((d, i) => (
            <div key={d} className={mergeClasses(s.col, i === TODAY && s.colToday)}>
              {hours.map((h) => <div key={h} className={s.line} />)}
              {i === TODAY && <div className={s.now} style={{ top: top(NOW) }}><span className={s.nowDot} /></div>}
              {mine.filter((m) => m.day === i).map((m) => (
                <div key={m.id}
                  className={mergeClasses(s.event, m.bookedByMax && s.eventMax, m.id === openId && s.eventActive)}
                  style={{ top: top(m.start) + 1, height: (m.end - m.start) * HOUR_PX - 3 }}
                  onClick={() => setOpenId(m.id)}>
                  <div style={{ fontWeight: 600, display: "flex", alignItems: "center", gap: 6 }}>
                    <span style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{m.title}</span>
                    {m.brief && <span title="Max's brief is ready" style={{ background: MAX_ORANGE, color: "#fff", borderRadius: 8, padding: "0 6px", fontSize: 10, fontWeight: 600 }}>Brief</span>}
                  </div>
                  {m.end - m.start >= 1 && <div>{fmt(m.start)} – {fmt(m.end)} · {personName(m.organizer)}</div>}
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      {open && (
        <aside className={s.panel}>
          <div className={s.pHead}>
            <div style={{ flex: 1 }}>
              <Text size={500} weight="bold" block>{open.title}</Text>
              <Text size={300} style={{ color: tokens.colorNeutralForeground2 }}>
                {DAY_NAMES[open.day]} · {fmt(open.start)} – {fmt(open.end)} JST
              </Text>
            </div>
            <Button appearance="subtle" icon={<Dismiss20Regular />} onClick={() => setOpenId(null)} aria-label="Close" />
          </div>
          <div className={s.pBody}>
            <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
              <Button appearance="primary" icon={<Video20Filled />}>Join</Button>
              {open.day > TODAY || (open.day === TODAY && open.start > NOW) ? (
                <span className={s.countdown}>Starts in {open.day === TODAY ? `${Math.round((open.start - NOW) * 60)} min` : `${open.day - TODAY} days`}</span>
              ) : null}
            </div>
            {open.bookedByMax && (
              <Badge appearance="tint" color="warning" icon={<MaxAvatar size={14} />}>Booked by Max for {personName(open.organizer)} (approved)</Badge>
            )}
            {open.brief && (
              <div className={s.brief}>
                <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "6px" }}>
                  <MaxAvatar size={20} />
                  <Text weight="semibold" style={{ color: MAX_ORANGE }}>Max's brief</Text>
                  <Badge appearance="tint" color="informative" size="small">AI generated</Badge>
                </div>
                <RichText text={open.brief.text} />
                <Sources sources={open.brief.sources} />
                <Text size={100} style={{ color: tokens.colorNeutralForeground3, display: "block", marginTop: 6 }}>
                  Also posted in the meeting chat 15 min before, with a live countdown.
                </Text>
              </div>
            )}
            <div>
              <div className={s.label}>Agenda</div>
              {open.agenda.map((a, i) => <Text key={a} block>{i + 1}. {a}</Text>)}
            </div>
            <Divider />
            <div>
              <div className={s.label}>People · {open.people.length}</div>
              {open.people.map((p) => {
                const person = PEOPLE.find((x) => x.id === p);
                return (
                  <div key={p} className={s.person}>
                    <Avatar size={28} name={personName(p)} color={person?.color} />
                    <Text style={{ flex: 1 }}>{personName(p)}</Text>
                    <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>{p === open.organizer ? "Organizer" : "Accepted"}</Text>
                  </div>
                );
              })}
            </div>
          </div>
        </aside>
      )}
    </div>
  );
}
