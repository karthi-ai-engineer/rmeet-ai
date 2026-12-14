// Max's Setup tab (Step 10): a 6-step wizard for the team lead, served and checked by Max (GET/POST /api/max/setup).
// Max decides who sees what: team owners and chat members only get the Places step; sections Max sends as null are
// not shown. Each screen sends only its changed fields with the version it loaded (409 = changed meanwhile).
// Showcase mode (?step=…) runs on SAMPLE_SETUP and saves nothing.
import { useEffect, useRef, useState, type JSX, type ReactNode } from "react";
import {
  Badge,
  Button,
  Checkbox,
  Field,
  Input,
  Link,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
  Radio,
  RadioGroup,
  Select,
  Spinner,
  SpinButton,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
  Text,
  makeStyles,
  mergeClasses,
  shorthands,
  tokens,
} from "@fluentui/react-components";
import {
  Checkmark12Filled,
  ChevronDown16Regular,
  ChevronRight16Regular,
  Clock20Regular,
  History16Regular,
  Info16Regular,
  LockClosed12Regular,
  LockClosed16Regular,
} from "@fluentui/react-icons";
import {
  ApiError, SHOWCASE, api, postTime, problemText,
  type ApiLimit, type ApiSetup, type ApiSetupChange, type ApiSetupPlace, type Approver, type SetupScreen,
} from "./api";

const fadeIn = { from: { opacity: 0, transform: "translateY(4px)" }, to: { opacity: 1, transform: "none" } };
const pulse = { "0%": { opacity: 1 }, "50%": { opacity: 0.35 }, "100%": { opacity: 1 } };

const useStyles = makeStyles({
  card: { backgroundColor: tokens.colorNeutralBackground1, borderRadius: tokens.borderRadiusXLarge, boxShadow: tokens.shadow4, padding: "22px 24px" },
  h2: { fontSize: tokens.fontSizeBase500, fontWeight: tokens.fontWeightSemibold, marginBottom: "4px" },
  sub: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase300, marginBottom: "18px", display: "block" },
  muted: { color: tokens.colorNeutralForeground3 },
  small: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, display: "block", lineHeight: tokens.lineHeightBase200 },
  wizard: { display: "grid", gridTemplateColumns: "260px minmax(0, 1fr)", gap: "20px", alignItems: "start" },
  steps: { padding: "14px 10px" },
  stepList: { listStyleType: "none", margin: 0, padding: 0 },
  step: {
    display: "flex", alignItems: "center", gap: "12px", padding: "10px 12px", width: "100%", textAlign: "left",
    borderRadius: tokens.borderRadiusLarge, cursor: "pointer", border: "none", backgroundColor: "transparent",
    color: tokens.colorNeutralForeground1, fontFamily: "inherit", fontSize: tokens.fontSizeBase300,
    transitionProperty: "background-color", transitionDuration: tokens.durationFaster,
    ":hover": { backgroundColor: tokens.colorNeutralBackground1Hover },
    ":focus-visible": { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: "-2px" },
  },
  stepActive: { backgroundColor: tokens.colorNeutralBackground1Selected, fontWeight: tokens.fontWeightSemibold },
  bubble: {
    width: "26px", height: "26px", borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0,
    fontSize: tokens.fontSizeBase200, fontWeight: tokens.fontWeightSemibold, border: `2px solid ${tokens.colorNeutralStroke1}`,
    color: tokens.colorNeutralForeground3, transitionProperty: "background-color, border-color", transitionDuration: tokens.durationNormal,
  },
  bubbleDone: { backgroundColor: tokens.colorBrandBackground, ...shorthands.borderColor(tokens.colorBrandBackground), color: tokens.colorNeutralForegroundOnBrand },
  bubbleNow: { ...shorthands.borderColor(tokens.colorBrandStroke1), color: tokens.colorBrandForeground1 },
  stepLine: { width: "2px", height: "14px", backgroundColor: tokens.colorNeutralStroke2, marginLeft: "24px" },
  unsaved: { marginLeft: "auto", fontSize: tokens.fontSizeBase100, color: tokens.colorPaletteMarigoldForeground2, fontWeight: tokens.fontWeightRegular },
  content: {
    animationName: fadeIn, animationDuration: tokens.durationNormal, animationTimingFunction: tokens.curveDecelerateMid,
    "@media (prefers-reduced-motion: reduce)": { animationName: "none" },
  },
  messages: { display: "flex", flexDirection: "column", gap: "8px", marginBottom: "16px", ":empty": { display: "none" } },
  footer: { display: "flex", alignItems: "center", gap: "8px", marginTop: "24px", paddingTop: "16px", borderTop: `1px solid ${tokens.colorNeutralStroke2}` },
  formGrid: { display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "18px 28px" },
  box: { padding: "14px 16px", borderRadius: tokens.borderRadiusLarge, border: `1px solid ${tokens.colorNeutralStroke2}`, display: "flex", flexDirection: "column", gap: "6px" },
  limitTop: { display: "flex", alignItems: "center", gap: "8px" },
  unit: { width: "72px", flexShrink: 0, color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200 },
  note: { display: "flex", gap: "10px", alignItems: "flex-start", padding: "12px 14px", borderRadius: tokens.borderRadiusLarge, backgroundColor: tokens.colorNeutralBackground3, marginTop: "18px" },
  error: { color: tokens.colorPaletteRedForeground1, fontSize: tokens.fontSizeBase200, display: "block" },
  stateHint: { display: "inline-flex", alignItems: "center", gap: "6px", color: tokens.colorBrandForeground1, fontSize: tokens.fontSizeBase200 },
  stateDot: {
    width: "6px", height: "6px", borderRadius: "50%", backgroundColor: tokens.colorBrandForeground1,
    animationName: pulse, animationDuration: "1.6s", animationIterationCount: "infinite",
    "@media (prefers-reduced-motion: reduce)": { animationName: "none" },
  },
  willChange: { color: tokens.colorPaletteMarigoldForeground2, fontSize: tokens.fontSizeBase200, display: "block" },
  days: { display: "flex", flexWrap: "wrap", gap: "2px 6px" },
  group: { display: "flex", flexDirection: "column", gap: "4px" },
  groupLabel: { fontSize: tokens.fontSizeBase300, lineHeight: tokens.lineHeightBase300, color: tokens.colorNeutralForeground1, padding: "1px 0" },
  digestRow: { display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" },
  disclosure: { marginTop: "22px" },
  section: { marginTop: "16px" },
  sectionTitle: { fontWeight: tokens.fontWeightSemibold, textTransform: "capitalize", marginBottom: "8px", display: "block" },
  reviewRow: { display: "grid", gridTemplateColumns: "20px 140px minmax(0, 1fr) auto", gap: "12px", alignItems: "start", padding: "12px 0", borderBottom: `1px solid ${tokens.colorNeutralStroke3}` },
  changes: { marginTop: "26px" },
  changeList: { listStyleType: "none", margin: "8px 0 0", padding: 0, maxHeight: "320px", overflowY: "auto" },
  change: { display: "flex", gap: "10px", alignItems: "baseline", padding: "8px 0", borderBottom: `1px solid ${tokens.colorNeutralStroke3}`, fontSize: tokens.fontSizeBase300 },
  changeWhen: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, whiteSpace: "nowrap", marginLeft: "auto", paddingLeft: "12px" },
});

// ------------------------------------------------------------------ steps, labels
type StepScreen = SetupScreen | "review";
const STEPS: { n: number; screen: StepScreen; name: string }[] = [
  { n: 1, screen: "places", name: "Departments and chats" },
  { n: 2, screen: "approvals", name: "Approvals" },
  { n: 3, screen: "time", name: "Working hours" },
  { n: 4, screen: "limits", name: "Limits" },
  { n: 5, screen: "style", name: "Style" },
  { n: 6, screen: "review", name: "Review" },
];
const SCREEN_LABEL: Record<string, string> = { places: "Places", approvals: "Approvals", time: "Working hours", limits: "Limits", style: "Style" };
const KIND_LABEL: Record<string, string> = { channel: "Channel", private_channel: "Private channel", group_chat: "Group chat" };
const APPROVER_LABEL: Record<string, string> = { asker: "The person who asked", lead: "The team lead", either: "Either of them" };
const ACTION_LABEL: Record<string, string> = {
  post_elsewhere: "Post in a different channel or chat",
  tasks: "Make or change tasks from a plan",
  email: "Send an email",
  meetings: "Book, move or cancel a meeting",
};
const WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** A value as text for people: lists joined, on/off, "—" for nothing. */
function show(v: unknown): string {
  if (v === null || v === undefined || v === "") return "—";
  if (typeof v === "boolean") return v ? "on" : "off";
  if (Array.isArray(v)) return v.join(", ");
  return String(v);
}
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

// ------------------------------------------------------------------ what the page holds while editing
type PlaceDraft = Partial<Pick<ApiSetupPlace, "reading" | "history_days">>;
interface Drafts {
  places: Record<string, PlaceDraft>;
  approvals: Record<string, unknown>;
  time: Record<string, unknown>;
  limits: Record<string, unknown>;
  style: Record<string, unknown>;
}
const NO_DRAFTS: Drafts = { places: {}, approvals: {}, time: {}, limits: {}, style: {} };

/** The saved values of a screen, flat, with the field names the POST uses. */
function savedValues(setup: ApiSetup, screen: Exclude<SetupScreen, "places">): Record<string, unknown> {
  if (screen === "approvals") return setup.approvals ? { post_elsewhere: setup.approvals.post_elsewhere, tasks: setup.approvals.tasks } : {};
  if (screen === "style") return setup.style ? { ...setup.style } : {};
  if (screen === "limits") {
    const out: Record<string, unknown> = {};
    for (const l of [...(setup.limits?.main ?? []), ...(setup.limits?.all ?? [])]) out[l.field] = l.value;
    return out;
  }
  const t = setup.time;
  if (!t) return {};
  return {
    team_timezone: t.team_timezone, work_days: t.work_days, work_start: t.work_start, work_end: t.work_end,
    nightly_check_at: t.nightly_check_at, digest_on: t.digest.on, digest_day: t.digest.day, digest_time: t.digest.time,
  };
}

/** Only the changed fields of a screen, as Max expects them (null = nothing changed). */
function changesOf(screen: SetupScreen, drafts: Drafts): Record<string, unknown> | null {
  if (screen === "places") {
    const rows = Object.entries(drafts.places).filter(([, c]) => Object.keys(c).length).map(([key, c]) => ({ key, ...c }));
    return rows.length ? { places: rows } : null;
  }
  const d = drafts[screen];
  return Object.keys(d).length ? { ...d } : null;
}
const hasDraft = (screen: SetupScreen, drafts: Drafts) => changesOf(screen, drafts) !== null;

/** The follow-up window as Max describes it (its kind, min and max come from the API, never fixed here). */
const FOLLOW_UP = "messages.follow_up_window_min";
function followUpLimit(setup: ApiSetup): ApiLimit {
  const row = setup.limits?.main.find((l) => l.field === FOLLOW_UP) ?? setup.limits?.all.find((l) => l.field === FOLLOW_UP);
  return {
    kind: "number", min: 0, step: 1, unit: "minutes",
    why: "Max answers follow-ups without @Max for this long after it answered the same person",
    ...row, field: "follow_up_window_min", label: "Follow-up window", value: setup.style?.follow_up_window_min ?? row?.value ?? 10,
  };
}

/** Checks the page can make itself before asking Max: a number box must hold a number (a whole number where the
 * field's kind says so). Ranges are Max's job (the page shows them, Max checks them). */
function localErrors(screen: SetupScreen, setup: ApiSetup, drafts: Drafts): Record<string, string> {
  const errors: Record<string, string> = {};
  const kinds: Record<string, string> = {};
  for (const l of [...(setup.limits?.main ?? []), ...(setup.limits?.all ?? [])]) kinds[l.field] = l.kind;
  if (screen === "style") kinds.follow_up_window_min = followUpLimit(setup).kind;
  if (screen !== "limits" && screen !== "style") return errors;
  for (const [field, v] of Object.entries(drafts[screen])) {
    const kind = kinds[field];
    if ((kind === "number" || kind === "int") && typeof v !== "number") errors[field] = "Enter a number";
    else if (kind === "int" && typeof v === "number" && !Number.isInteger(v)) errors[field] = "Enter a whole number";
  }
  return errors;
}

// ------------------------------------------------------------------ small parts
function StepBubble({ state, n }: { state: "done" | "now" | "later"; n: number }) {
  const s = useStyles();
  if (state === "done") return <span className={mergeClasses(s.bubble, s.bubbleDone)} aria-hidden><Checkmark12Filled /></span>;
  return <span className={mergeClasses(s.bubble, state === "now" && s.bubbleNow)} aria-hidden>{n}</span>;
}

/** A field's problem from Max (400) or the page, under the field. */
function fieldError(field: string, msg: string | undefined): JSX.Element | undefined {
  return msg ? <span data-testid="field-error" data-field={field}>{msg}</span> : undefined;
}

/** Any problems Max named that no field on the screen shows (so nothing is ever swallowed). */
function OtherErrors({ errors, shown }: { errors: Record<string, string>; shown: string[] }) {
  const s = useStyles();
  const rest = Object.entries(errors).filter(([f]) => !shown.includes(f));
  if (!rest.length) return null;
  return (
    <div role="alert" style={{ marginTop: 12 }}>
      {rest.map(([f, m]) => <span key={f} className={s.error} data-testid="field-error" data-field={f}>{f}: {m}</span>)}
    </div>
  );
}

// ------------------------------------------------------------------ 1. places
function PlacesScreen({ setup, drafts, editable, errors, onChange }: {
  setup: ApiSetup; drafts: Drafts; editable: boolean; errors: Record<string, string>;
  onChange: (key: string, change: PlaceDraft) => void;
}) {
  const s = useStyles();
  const choicesFor = (p: ApiSetupPlace) => [...new Set([...setup.history_choices, p.history_days])].sort((a, b) => a - b);
  const errorFor = (p: ApiSetupPlace) => {
    const k = Object.keys(errors).find((f) => f === p.key || f.includes(p.key));
    return k ? { field: k, msg: errors[k] } : null;
  };
  const owner = setup.viewer.role !== "admin";
  return (
    <>
      <div className={s.h2}>Which departments and chats should Max read?</div>
      <span className={s.sub}>
        {owner ? "You can change the places of your own team and the group chats you are in. " : "Max only reads the places you switch on. "}
        Messages older than the history window are not read; you can read further back any time.
      </span>
      {setup.places.length === 0 && <Text className={s.muted}>There are no places you can see.</Text>}
      {setup.places.length > 0 && (
        <Table size="small" aria-label="Places Max reads">
          <TableHeader><TableRow>
            <TableHeaderCell>Place</TableHeaderCell>
            <TableHeaderCell style={{ width: 140 }}>Kind</TableHeaderCell>
            <TableHeaderCell style={{ width: 150 }}>History to read</TableHeaderCell>
            <TableHeaderCell style={{ width: 110 }}>Max reads it</TableHeaderCell>
          </TableRow></TableHeader>
          <TableBody>
            {setup.places.map((p) => {
              const d = drafts.places[p.key] ?? {};
              const reading = d.reading ?? p.reading;
              const days = d.history_days ?? p.history_days;
              const can = editable && p.can_change;
              const err = errorFor(p);
              const willOff = p.reading && !reading;
              const willOn = !p.reading && reading;
              return (
                <TableRow key={p.key} data-testid="place-row" data-key={p.key} data-state={p.state}>
                  <TableCell>
                    <div style={{ padding: "6px 0" }}>
                      <span>{p.name}</span>{" "}
                      {p.kind === "private_channel" && <LockClosed12Regular aria-label="private" />}
                      {(p.state === "reading" || p.state === "forgetting") && (
                        <span className={s.stateHint} style={{ marginLeft: 8 }} role="status">
                          <span className={s.stateDot} aria-hidden />{p.state === "reading" ? "reading back…" : "forgetting…"}
                        </span>
                      )}
                      {willOff && <span className={s.willChange}>Max will forget what it read here.</span>}
                      {willOn && <span className={s.willChange}>Max will read back {days} days.</span>}
                      {!willOff && !willOn && reading && days < p.history_days && <span className={s.willChange}>Older messages will be forgotten.</span>}
                      {!willOff && !willOn && reading && days > p.history_days && <span className={s.willChange}>Max will read back {days} days.</span>}
                      {!p.can_change && editable && <span className={s.small}>Only its team's owners can change this</span>}
                      {p.changed_by && p.changed_at && <span className={s.small}>Changed by {p.changed_by} · {postTime(p.changed_at)}</span>}
                      {err && <span className={s.error} role="alert" data-testid="field-error" data-field={err.field}>{err.msg}</span>}
                    </div>
                  </TableCell>
                  <TableCell className={s.muted}>{KIND_LABEL[p.kind] ?? p.kind}</TableCell>
                  <TableCell>
                    <Select size="small" data-testid="place-history" aria-label={`History to read for ${p.name}`}
                      value={String(days)} disabled={!can || !reading} style={{ minWidth: 110 }}
                      onChange={(_, v) => onChange(p.key, { history_days: Number(v.value) })}>
                      {choicesFor(p).map((c) => <option key={c} value={String(c)}>{c} days</option>)}
                    </Select>
                  </TableCell>
                  <TableCell>
                    <Switch data-testid="place-switch" aria-label={`Max reads ${p.name}`} checked={reading} disabled={!can}
                      onChange={(_, v) => onChange(p.key, { reading: v.checked })} />
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      )}
      <OtherErrors errors={errors} shown={setup.places.map((p) => errorFor(p)?.field ?? "")} />
      <div className={s.note}><Info16Regular style={{ marginTop: 2, flexShrink: 0 }} />
        <Text size={200}>Switching a place off makes Max forget what it read there. Facts learned only from it are dropped at night
          and don't come back when it's switched on again. Decisions and plans from it are hidden until then.</Text></div>
    </>
  );
}

// ------------------------------------------------------------------ 2. approvals
function ApprovalsScreen({ setup, values, editable, errors, onChange }: {
  setup: ApiSetup; values: Record<string, unknown>; editable: boolean; errors: Record<string, string>;
  onChange: (field: string, v: unknown) => void;
}) {
  const s = useStyles();
  const a = setup.approvals!;
  const actions = (["post_elsewhere", "tasks"] as const).filter((k) => k in a.choices);
  return (
    <>
      <div className={s.h2}>Who approves what?</div>
      <span className={s.sub}>Actions that change something or reach other people wait for this person's OK on a card.
        "The team lead" means the owners of the team the place belongs to.</span>
      <Table size="small" aria-label="Approvals">
        <TableHeader><TableRow><TableHeaderCell style={{ width: "36%" }}>Action</TableHeaderCell><TableHeaderCell>Approved by</TableHeaderCell></TableRow></TableHeader>
        <TableBody>
          {actions.map((k) => (
            <TableRow key={k}>
              <TableCell><span id={`appr-${k}`}>{ACTION_LABEL[k] ?? k}</span></TableCell>
              <TableCell>
                <div style={{ padding: "4px 0" }}>
                  <RadioGroup layout="horizontal" data-testid="approval-choice" data-action={k} aria-labelledby={`appr-${k}`}
                    value={String(values[k] ?? "")} disabled={!editable} onChange={(_, d) => onChange(k, d.value as Approver)}>
                    {a.choices[k].map((c) => <Radio key={c} value={c} label={APPROVER_LABEL[c] ?? c} />)}
                  </RadioGroup>
                  {errors[k] && <span className={s.error} role="alert" data-testid="field-error" data-field={k}>{errors[k]}</span>}
                </div>
              </TableCell>
            </TableRow>
          ))}
          {a.fixed.map((f) => (
            <TableRow key={f.action} data-testid="approval-fixed" data-action={f.action}>
              <TableCell>{ACTION_LABEL[f.action] ?? f.action}</TableCell>
              <TableCell>
                <div style={{ padding: "8px 0", display: "flex", alignItems: "center", gap: 8 }}>
                  <LockClosed16Regular aria-hidden />
                  <span>{APPROVER_LABEL[f.who] ?? f.who}</span>
                  <span className={s.muted} style={{ fontSize: tokens.fontSizeBase200 }}>· {f.why}</span>
                </div>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <OtherErrors errors={errors} shown={[...actions]} />
      <div className={s.note}><Info16Regular style={{ marginTop: 2, flexShrink: 0 }} />
        <Text size={200}>Cards already waiting keep the approvers they were made with. Emails only go to people inside the company;
          deleting Teams messages or files is never allowed.</Text></div>
    </>
  );
}

// ------------------------------------------------------------------ 3. working hours + nightly check + digest
function timeZones(current: string): string[] {
  let all: string[] = [];
  try { all = Intl.supportedValuesOf("timeZone"); } catch { /* old browser: only the current one */ }
  return all.includes(current) ? all : [current, ...all];
}

function TimeScreen({ values, editable, errors, onChange }: {
  values: Record<string, unknown>; editable: boolean; errors: Record<string, string>; onChange: (field: string, v: unknown) => void;
}) {
  const s = useStyles();
  const days = (values.work_days as string[]) ?? [];
  const tz = String(values.team_timezone ?? "");
  const time = (field: string, label: string, hint?: string) => (
    <Field label={label} hint={hint} validationMessage={fieldError(field, errors[field])}>
      <Input type="time" data-testid="time-field" data-field={field} value={String(values[field] ?? "")} disabled={!editable}
        contentBefore={<Clock20Regular />} onChange={(_, d) => onChange(field, d.value)} />
    </Field>
  );
  const shown = ["team_timezone", "work_days", "work_start", "work_end", "nightly_check_at", "digest_on", "digest_day", "digest_time"];
  return (
    <>
      <div className={s.h2}>When does Max work?</div>
      <span className={s.sub}>Max only starts conversations (chases, briefs) inside working hours. Changes apply at once;
        reminders people set themselves keep their time.</span>
      <div className={s.formGrid}>
        <Field label="Time zone" validationMessage={fieldError("team_timezone", errors.team_timezone)}>
          <Select data-testid="time-field" data-field="team_timezone" value={tz} disabled={!editable}
            onChange={(_, d) => onChange("team_timezone", d.value)}>
            {timeZones(tz).map((z) => <option key={z} value={z}>{z.replaceAll("_", " ")}</option>)}
          </Select>
        </Field>
        {/* groups of several controls: not a Field (it would give them all one id and one label) */}
        <div role="group" aria-labelledby="setup-work-days" className={s.group}>
          <span id="setup-work-days" className={s.groupLabel}>Working days</span>
          <div className={s.days} data-testid="time-field" data-field="work_days">
            {WEEK.map((d) => (
              <Checkbox key={d} label={d} checked={days.includes(d)} disabled={!editable}
                onChange={(_, c) => onChange("work_days", WEEK.filter((w) => (w === d ? !!c.checked : days.includes(w))))} />
            ))}
          </div>
          {errors.work_days && <span className={s.error} role="alert" data-testid="field-error" data-field="work_days">{errors.work_days}</span>}
        </div>
        {time("work_start", "Starts")}
        {time("work_end", "Ends")}
        {time("nightly_check_at", "Nightly check", "Compares Max's copy with Teams. If the computer is off, it runs at the next start.")}
        <div role="group" aria-labelledby="setup-digest" className={s.group}>
          <span id="setup-digest" className={s.groupLabel}>Weekly digest</span>
          <div className={s.digestRow}>
            <Switch data-testid="time-field" data-field="digest_on" aria-label="Weekly digest on" checked={!!values.digest_on}
              disabled={!editable} onChange={(_, d) => onChange("digest_on", d.checked)} />
            <Select data-testid="time-field" data-field="digest_day" aria-label="Digest day" value={String(values.digest_day ?? "Mon")}
              disabled={!editable || !values.digest_on} style={{ width: 96 }} onChange={(_, d) => onChange("digest_day", d.value)}>
              {WEEK.map((d) => <option key={d} value={d}>{d}</option>)}
            </Select>
            <Input type="time" data-testid="time-field" data-field="digest_time" aria-label="Digest time" value={String(values.digest_time ?? "")}
              disabled={!editable || !values.digest_on} style={{ width: 130 }} onChange={(_, d) => onChange("digest_time", d.value)} />
          </div>
          {(["digest_on", "digest_day", "digest_time"] as const).map((f) => errors[f] &&
            <span key={f} className={s.error} role="alert" data-testid="field-error" data-field={f}>{errors[f]}</span>)}
        </div>
      </div>
      <OtherErrors errors={errors} shown={shown} />
    </>
  );
}

// ------------------------------------------------------------------ 4. limits
/** One limit's input, by its kind. Number boxes keep what was typed if it isn't a number (the page says so). */
function LimitInput({ l, value, editable, testid, onChange }: {
  l: ApiLimit; value: unknown; editable: boolean; testid: string; onChange: (v: unknown) => void;
}) {
  const common = { "data-testid": testid, "data-field": l.field, "aria-label": l.label, disabled: !editable };
  if (l.kind === "bool") return <Switch {...common} checked={!!value} onChange={(_, d) => onChange(d.checked)} />;
  if (l.kind === "text") return <Input {...common} value={String(value ?? "")} onChange={(_, d) => onChange(d.value)} />;
  if (l.kind === "list") {
    const numbers = Array.isArray(l.value) && l.value.every((x) => typeof x === "number");
    const text = Array.isArray(value) ? value.join(", ") : String(value ?? "");
    return <Input {...common} value={text} onChange={(_, d) => {
      const items = d.value.split(",").map((x) => x.trim()).filter(Boolean);
      onChange(numbers && items.every((x) => Number.isFinite(Number(x))) ? items.map(Number) : items);
    }} />;
  }
  return (
    <SpinButton {...common} style={{ width: 104 }}
      value={typeof value === "number" ? value : null} displayValue={typeof value === "number" ? undefined : String(value ?? "")}
      min={l.min ?? undefined} max={l.max ?? undefined} step={l.step ?? 1}
      precision={l.kind === "number" ? 2 : 0}
      onChange={(_, d) => {
        if (typeof d.value === "number") return onChange(d.value);
        const t = (d.displayValue ?? "").trim();
        const n = Number(t);
        onChange(t !== "" && Number.isFinite(n) ? n : t);
      }} />
  );
}

/** The allowed range as Max sent it: "more than 0" (min_exclusive) is not "0 or more". */
function range(l: ApiLimit): string {
  const lo = l.min != null ? (l.min_exclusive ? `more than ${l.min}` : `${l.min} or more`) : "";
  const hi = l.max != null ? (l.max_exclusive ? `less than ${l.max}` : `up to ${l.max}`) : "";
  if (l.min != null && l.max != null && !l.min_exclusive && !l.max_exclusive) return `${l.min} to ${l.max}`;
  return [lo, hi].filter(Boolean).join(", ");
}

function LimitBox({ l, value, editable, error, testid, onChange }: {
  l: ApiLimit; value: unknown; editable: boolean; error?: string; testid: string; onChange: (v: unknown) => void;
}) {
  const s = useStyles();
  const r = range(l);
  return (
    <div className={s.box}>
      <div className={s.limitTop}>
        <Text weight="semibold" style={{ flex: 1 }}>{l.label}</Text>
        <LimitInput l={l} value={value} editable={editable} testid={testid} onChange={onChange} />
        {(l.kind === "number" || l.kind === "int") && <span className={s.unit}>{l.unit ?? ""}</span>}
      </div>
      {(l.why || r) && <Text size={200} className={s.muted}>{l.why}{l.why && r ? " · " : ""}{r}</Text>}
      {error && <span className={s.error} role="alert" data-testid="field-error" data-field={l.field}>{error}</span>}
    </div>
  );
}

function LimitsScreen({ setup, values, editable, errors, onChange }: {
  setup: ApiSetup; values: Record<string, unknown>; editable: boolean; errors: Record<string, string>;
  onChange: (field: string, v: unknown) => void;
}) {
  const s = useStyles();
  const { main, all } = setup.limits!;
  const [open, setOpen] = useState(() => all.some((l) => l.field in errors));
  useEffect(() => { if (all.some((l) => l.field in errors)) setOpen(true); }, [errors, all]); // a problem below: show it
  const sections = new Map<string, ApiLimit[]>();
  for (const l of all) sections.set(l.section ?? "other", [...(sections.get(l.section ?? "other") ?? []), l]);
  const box = (l: ApiLimit) => (
    <LimitBox key={l.field} l={l} value={values[l.field]} editable={editable} error={errors[l.field]} testid="limit-field"
      onChange={(v) => onChange(l.field, v)} />
  );
  return (
    <>
      <div className={s.h2}>Limits</div>
      <span className={s.sub}>Every limit can be changed here at any time; changes apply at once, no restart.</span>
      <div className={s.formGrid}>{main.map(box)}</div>
      {all.length > 0 && (
        <div className={s.disclosure}>
          <Button appearance="subtle" icon={open ? <ChevronDown16Regular /> : <ChevronRight16Regular />}
            aria-expanded={open} aria-controls="all-limits" onClick={() => setOpen((o) => !o)}>
            All limits ({all.length})
          </Button>
          {open && (
            <div id="all-limits" className={s.content}>
              {[...sections.entries()].map(([name, list]) => (
                <section key={name} className={s.section} aria-label={name.replaceAll("_", " ")}>
                  <span className={s.sectionTitle}>{name.replaceAll("_", " ")}</span>
                  <div className={s.formGrid}>{list.map(box)}</div>
                </section>
              ))}
            </div>
          )}
        </div>
      )}
      <OtherErrors errors={errors} shown={[...main, ...all].map((l) => l.field)} />
    </>
  );
}

// ------------------------------------------------------------------ 5. style
function StyleScreen({ setup, values, editable, errors, onChange }: {
  setup: ApiSetup; values: Record<string, unknown>; editable: boolean; errors: Record<string, string>; onChange: (field: string, v: unknown) => void;
}) {
  const s = useStyles();
  const followUp = followUpLimit(setup);
  return (
    <>
      <div className={s.h2}>Style</div>
      <span className={s.sub}>How Max writes in this team.</span>
      <div className={s.formGrid}>
        <div className={s.box}>
          <Switch data-testid="style-field" data-field="emoji" checked={!!values.emoji} disabled={!editable}
            label="Emoji signposts (✅ ⚠️ 📌 📅 ⏰ 🔍)" onChange={(_, d) => onChange("emoji", d.checked)} />
          <Text size={200} className={s.muted}>A few emoji at the start of lines, never as decoration. Off: none in answers or cards.</Text>
          {errors.emoji && <span className={s.error} role="alert" data-testid="field-error" data-field="emoji">{errors.emoji}</span>}
        </div>
        <LimitBox l={followUp} value={values.follow_up_window_min} editable={editable} error={errors.follow_up_window_min} testid="style-field"
          onChange={(v) => onChange("follow_up_window_min", v)} />
      </div>
      <OtherErrors errors={errors} shown={["emoji", "follow_up_window_min"]} />
    </>
  );
}

// ------------------------------------------------------------------ 6. review
function summary(screen: SetupScreen, setup: ApiSetup, v: Record<string, unknown>, drafts: Drafts): string {
  if (screen === "places") {
    const rows = setup.places.map((p) => ({ ...p, ...drafts.places[p.key] }));
    const on = rows.filter((p) => p.reading);
    const off = rows.length - on.length;
    const windows = [...new Set(on.map((p) => p.history_days))].sort((a, b) => a - b);
    const win = windows.length === 0 ? "" : windows.length === 1 ? ` · history ${windows[0]} days` : ` · history ${windows[0]}-${windows[windows.length - 1]} days`;
    return `${on.length} on · ${off} off${win}`;
  }
  if (screen === "approvals") {
    const who = (x: unknown) => (APPROVER_LABEL[String(x)] ?? show(x)).toLowerCase();
    const fixed = (setup.approvals?.fixed ?? []).map((f) => `${f.action === "email" ? "Emails" : f.action === "meetings" ? "Meetings" : f.action}: always ${who(f.who)}`);
    return [`Posting elsewhere: ${who(v.post_elsewhere)}`, `Tasks: ${who(v.tasks)}`, ...fixed].join(" · ");
  }
  if (screen === "time") {
    const d = (v.work_days as string[]) ?? [];
    const idx = d.map((x) => WEEK.indexOf(x)).sort((a, b) => a - b);
    const run = idx.length > 1 && idx.every((x, i) => i === 0 || x === idx[i - 1] + 1);
    const daysText = run ? `${WEEK[idx[0]]}-${WEEK[idx[idx.length - 1]]}` : d.join(", ") || "no days";
    return `${daysText} ${show(v.work_start)}-${show(v.work_end)} (${show(v.team_timezone)}) · nightly check ${show(v.nightly_check_at)} · ` +
      (v.digest_on ? `digest ${show(v.digest_day)} ${show(v.digest_time)}` : "digest off");
  }
  if (screen === "limits") {
    const withUnit = (l: ApiLimit) => {
      const val = show(v[l.field]);
      if (l.unit?.startsWith("$")) return `$${val}${l.unit.slice(1)}`; // "$ / day" -> "$1 / day"
      return l.unit ? `${val} ${l.unit}` : val;
    };
    return (setup.limits?.main ?? []).map((l) => `${l.label} ${withUnit(l)}`).join(" · ");
  }
  return `Emoji ${v.emoji ? "on" : "off"} · follow-up window ${show(v.follow_up_window_min)} min`;
}

function ReviewScreen({ me, setup, screens, values, drafts, onGo }: {
  me: string; setup: ApiSetup; screens: SetupScreen[]; values: (s: SetupScreen) => Record<string, unknown>; drafts: Drafts;
  onGo: (screen: SetupScreen) => void;
}) {
  const s = useStyles();
  const [changes, setChanges] = useState<ApiSetupChange[] | null>(SHOWCASE ? SAMPLE_CHANGES : null);
  const [problem, setProblem] = useState("");
  useEffect(() => {
    if (SHOWCASE) return;
    let gone = false;
    api.setupChanges(me).then((r) => { if (!gone) { setChanges(r.changes); setProblem(""); } },
      (e) => { if (!gone) { setChanges([]); setProblem(problemText(e)); } });
    return () => { gone = true; };
  }, [me, setup.version]);
  return (
    <>
      <div className={s.h2}>Review</div>
      <span className={s.sub}>Saved screens apply at once. Max reads newly switched-on places in the background; the Health tab shows its progress.</span>
      {screens.map((sc) => {
        const unsaved = !SHOWCASE && hasDraft(sc, drafts);
        const name = SCREEN_LABEL[sc];
        return (
          <div key={sc} className={s.reviewRow} data-testid="review-row" data-screen={sc}>
            {unsaved ? <History16Regular primaryFill={tokens.colorPaletteMarigoldForeground2} aria-hidden />
              : <Checkmark12Filled primaryFill={tokens.colorPaletteGreenForeground1} aria-hidden style={{ marginTop: 3 }} />}
            <Text weight="semibold">{name}</Text>
            <div>
              <Text>{summary(sc, setup, values(sc), drafts)}</Text>
              {unsaved && <Badge appearance="tint" color="warning" size="small" style={{ marginLeft: 8 }}>not saved yet</Badge>}
            </div>
            <Link data-testid="review-change" data-screen={sc} onClick={() => onGo(sc)} aria-label={`Change ${name}`}>Change</Link>
          </div>
        );
      })}
      <div className={s.changes}>
        <Text weight="semibold" block>Recent changes</Text>
        {changes === null && <Spinner size="tiny" label="Loading…" labelPosition="after" style={{ justifyContent: "flex-start", marginTop: 8 }} />}
        {problem && <Text size={200} className={s.muted} block style={{ marginTop: 6 }}>Can't show the changes right now: {problem}</Text>}
        {changes && changes.length === 0 && !problem && <Text size={200} className={s.muted} block style={{ marginTop: 6 }}>No changes yet: Max runs on its starting values.</Text>}
        {changes && changes.length > 0 && (
          <ul className={s.changeList} aria-label="Recent setup changes">
            {changes.map((c, i) => (
              <li key={`${c.at}-${i}`} className={s.change} data-testid="setup-change">
                <span><b>{c.by_name}</b> changed <b>{c.what}</b> ({SCREEN_LABEL[c.screen] ?? c.screen}) from {show(c.old)} to {show(c.new)}</span>
                <span className={s.changeWhen}>{postTime(c.at)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}

// ------------------------------------------------------------------ the wizard
type Message = { intent: "error" | "warning"; text: string; reload?: ApiSetup | "fetch" };

export function SetupTab({ me, setup, onSetup, initialStep = 0 }: {
  me: string; setup: ApiSetup; onSetup: (s: ApiSetup) => void; initialStep?: number;
}) {
  const s = useStyles();
  const [drafts, setDrafts] = useState<Drafts>(NO_DRAFTS);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<Message | null>(null);
  const [saved, setSaved] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false); // a second click before React re-renders: still one save

  // A place reading back or forgetting: look again every few seconds until it's done. An older answer is ignored (a
  // save is never undone by a slow look); a newer one only when nothing is being edited (else the save gets its 409).
  const version = useRef(setup.version);
  version.current = setup.version;
  const editing = useRef(false);
  editing.current = (["places", "approvals", "time", "limits", "style"] as const).some((sc) => hasDraft(sc, drafts));
  const working = setup.places.some((p) => p.state === "reading" || p.state === "forgetting");
  useEffect(() => {
    if (!working || SHOWCASE) return;
    const t = window.setInterval(() => {
      api.setup(me).then((fresh) => {
        if (saving.current) return;
        if (fresh.version === version.current || (fresh.version > version.current && !editing.current)) onSetup(fresh);
      }, () => {});
    }, 3000);
    return () => window.clearInterval(t);
  }, [working, me, onSetup]);

  const shows = (screen: StepScreen): boolean => {
    if (screen === "places") return !!setup.may_edit.places || setup.places.length > 0;
    if (screen === "review") return !!(setup.approvals || setup.time || setup.limits || setup.style);
    return setup[screen] !== null && setup[screen] !== undefined;
  };
  const steps = STEPS.filter((st) => shows(st.screen));
  const [stepN, setStepN] = useState(() => STEPS[initialStep]?.n ?? 1);
  const index = Math.max(0, steps.findIndex((st) => st.n === stepN));
  const current = steps[index] ?? STEPS[0];
  const screen = current.screen;
  const editable = screen !== "review" && !!setup.may_edit[screen];
  const last = index === steps.length - 1;

  const values = (sc: SetupScreen): Record<string, unknown> => (sc === "places" ? {} : { ...savedValues(setup, sc), ...drafts[sc] });

  const go = (n: number) => { setStepN(n); setErrors({}); setMessage(null); setSaved(""); };
  const goScreen = (sc: SetupScreen) => { const st = STEPS.find((x) => x.screen === sc); if (st) go(st.n); };

  const edit = (sc: Exclude<SetupScreen, "places">, field: string, v: unknown) => {
    const was = savedValues(setup, sc)[field];
    setDrafts((d) => {
      const next = { ...d[sc] };
      if (same(v, was)) delete next[field]; else next[field] = v;
      return { ...d, [sc]: next };
    });
    setErrors(({ [field]: _gone, ...rest }) => rest);
    setSaved("");
  };
  const editPlace = (key: string, change: PlaceDraft) => {
    const p = setup.places.find((x) => x.key === key);
    if (!p) return;
    setDrafts((d) => {
      const next: PlaceDraft = { ...d.places[key], ...change };
      if (next.reading !== undefined && next.reading === p.reading) delete next.reading;
      if (next.history_days !== undefined && next.history_days === p.history_days) delete next.history_days;
      return { ...d, places: { ...d.places, [key]: next } };
    });
    setErrors((e) => Object.fromEntries(Object.entries(e).filter(([f]) => !f.includes(key))));
    setSaved("");
  };
  const dropDraft = (sc: SetupScreen) => setDrafts((d) => ({ ...d, [sc]: {} }));

  const next = () => { if (!last) go(steps[index + 1].n); };

  async function saveAndContinue() {
    if (saving.current || screen === "review") return;
    const changes = editable ? changesOf(screen, drafts) : null;
    if (!changes) { next(); return; }
    const local = localErrors(screen, setup, drafts);
    if (Object.keys(local).length) {
      setErrors(local);
      setMessage({ intent: "error", text: "Some values are not right" });
      return;
    }
    if (SHOWCASE) { next(); return; } // design showcase: nothing to save to
    saving.current = true;
    setBusy(true);
    setMessage(null);
    try {
      const r = await api.saveSetup(me, screen, setup.version, changes);
      onSetup(r.setup);
      dropDraft(screen);
      const note = r.note ? `Saved. ${r.note}` : "Saved.";
      if (last) { setErrors({}); setSaved(note); } else { go(steps[index + 1].n); setSaved(note); }
    } catch (e) {
      const err = e instanceof ApiError ? e : null;
      if (err?.status === 400) {
        setErrors(err.fields);
        setMessage({ intent: "error", text: problemText(e) });
      } else if (err?.status === 409) {
        const fresh = err.body?.setup as ApiSetup | undefined;
        setMessage({ intent: "warning", text: problemText(e), reload: fresh && typeof fresh === "object" ? fresh : "fetch" });
      } else {
        setMessage({ intent: "error", text: problemText(e) });
      }
    } finally {
      saving.current = false;
      setBusy(false);
    }
  }

  const reload = (what: ApiSetup | "fetch") => {
    const apply = (fresh: ApiSetup) => { onSetup(fresh); dropDraft(screen as SetupScreen); setErrors({}); setMessage(null); };
    if (what !== "fetch") return apply(what);
    api.setup(me).then(apply, (e) => setMessage({ intent: "error", text: problemText(e) }));
  };

  let content: ReactNode = null;
  const props = { editable, errors };
  if (screen === "places") content = <PlacesScreen setup={setup} drafts={drafts} onChange={editPlace} {...props} />;
  else if (screen === "approvals") content = <ApprovalsScreen setup={setup} values={values("approvals")} onChange={(f, v) => edit("approvals", f, v)} {...props} />;
  else if (screen === "time") content = <TimeScreen values={values("time")} onChange={(f, v) => edit("time", f, v)} {...props} />;
  else if (screen === "limits") content = <LimitsScreen setup={setup} values={values("limits")} onChange={(f, v) => edit("limits", f, v)} {...props} />;
  else if (screen === "style") content = <StyleScreen setup={setup} values={values("style")} onChange={(f, v) => edit("style", f, v)} {...props} />;
  else content = <ReviewScreen me={me} setup={setup} drafts={drafts} values={values} onGo={goScreen}
    screens={steps.map((st) => st.screen).filter((x): x is SetupScreen => x !== "review")} />;

  const problems = [setup.problem, setup.home_team && !setup.home_team.ok ? setup.home_team.problem : null].filter((p): p is string => !!p);
  const primary = !editable ? "Continue" : last ? "Save" : "Save and continue";

  return (
    <div className={s.wizard}>
      <nav className={mergeClasses(s.card, s.steps)} aria-label="Setup steps">
        <Text weight="semibold" size={300} style={{ padding: "4px 12px 10px", display: "block" }}>Set up Max</Text>
        <ol className={s.stepList}>
          {steps.map((st, i) => (
            <li key={st.n}>
              {i > 0 && <div className={s.stepLine} aria-hidden />}
              <button type="button" className={mergeClasses(s.step, i === index && s.stepActive)} data-testid="setup-step" data-step={st.n}
                aria-current={i === index ? "step" : undefined} onClick={() => go(st.n)}>
                <StepBubble state={i < index ? "done" : i === index ? "now" : "later"} n={i + 1} />
                <span>{st.name}</span>
                {st.screen !== "review" && !SHOWCASE && hasDraft(st.screen, drafts) && <span className={s.unsaved}>not saved</span>}
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <div className={s.card}>
        <div className={s.messages} aria-live="polite">
          {problems.map((p) => <MessageBar key={p} intent="warning"><MessageBarBody>{p}</MessageBarBody></MessageBar>)}
          {message && (
            <MessageBar intent={message.intent} data-testid="setup-message" politeness="assertive">
              <MessageBarBody>{message.text}</MessageBarBody>
              {message.reload && (
                <MessageBarActions>
                  <Button size="small" onClick={() => reload(message.reload!)}>Load the latest (drops your changes here)</Button>
                </MessageBarActions>
              )}
            </MessageBar>
          )}
          {saved && <MessageBar intent="success" data-testid="setup-saved"><MessageBarBody>{saved}</MessageBarBody></MessageBar>}
        </div>
        <div key={current.n} className={s.content}>{content}</div>
        <div className={s.footer}>
          <Text size={200} className={s.muted}>Step {index + 1} of {steps.length}</Text>
          <div style={{ flex: 1 }} />
          {index > 0 && <Button data-testid="back" disabled={busy} onClick={() => go(steps[index - 1].n)}>Back</Button>}
          {screen !== "review" && (
            <Button appearance="primary" data-testid="save-continue" disabled={busy} onClick={saveAndContinue}
              icon={busy ? <Spinner size="tiny" /> : undefined}>
              {busy ? "Saving…" : primary}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ showcase data (?step=…): the agreed mock-up, nothing saved
const SAMPLE_PLACES: [string, string, ApiSetupPlace["kind"], boolean, number][] = [
  ["channel:pp/general", "Product Planning › General", "channel", true, 30],
  ["channel:pp/new-models", "Product Planning › New models", "channel", true, 30],
  ["channel:pp/pricing", "Product Planning › Pricing", "channel", true, 60],
  ["channel:pp/budget", "Product Planning › Budget", "private_channel", true, 30],
  ["chat:new-model-sync", "New model sync", "group_chat", true, 30],
  ["chat:friday-lunch", "Friday lunch", "group_chat", false, 30],
];
const lim = (field: string, label: string, value: number, unit: string, kind: "number" | "int", why: string, max: number, step = 1, section?: string): ApiLimit =>
  ({ field, label, value, unit, kind, min: 0, max, step, why, section });

export function sampleSetup(admin: boolean): ApiSetup {
  return {
    viewer: { id: "sample", name: "Prince", role: admin ? "admin" : "member" },
    can_open: admin,
    home_team: { name: "Product Planning", ok: true, problem: null },
    may_edit: { places: admin, approvals: admin, time: admin, limits: admin, style: admin },
    version: 1,
    problem: null,
    places: SAMPLE_PLACES.map(([key, name, kind, reading, days]) => ({
      key, name, kind, team: kind === "group_chat" ? null : "Product Planning", reading, history_days: days, default_history_days: 30,
      state: reading ? "ready" : "off", can_change: true, changed_by: null, changed_at: null,
    })),
    history_choices: [15, 30, 60, 90],
    approvals: {
      post_elsewhere: "asker", tasks: "lead",
      choices: { post_elsewhere: ["asker", "lead", "either"], tasks: ["asker", "lead", "either"] },
      fixed: [{ action: "email", who: "asker", why: "Emails go out in the asker's name" },
        { action: "meetings", who: "asker", why: "Meetings are booked in the asker's name" }],
    },
    time: { team_timezone: "Asia/Tokyo", work_days: ["Mon", "Tue", "Wed", "Thu", "Fri"], work_start: "09:00", work_end: "18:00",
      nightly_check_at: "02:00", digest: { on: true, day: "Mon", time: "09:00" } },
    limits: {
      main: [
        lim("ai.daily_budget_usd", "Daily AI budget", 1, "$ / day", "number", "Max pauses new AI work for the day when reached", 100, 0.5),
        lim("ai.test_budget_usd", "Test budget", 5, "$ / week", "number", "Separate from the daily budget", 100),
        lim("messages.private_per_person_day", "Private messages per person", 3, "per day", "int", "Chases, briefs and notices Max starts itself", 20),
        lim("chases.per_task_day", "Chases per task", 1, "per day", "int", "Never more than one reminder a day", 5),
        lim("timers.per_person", "Timers and jobs per person", 40, "active", "int", "Reminders and repeating jobs", 200, 5),
        lim("approvals.expire_hours", "Approval cards expire after", 24, "hours", "int", "Then: \"Expired, nothing was done\"", 168),
        lim("messages.follow_up_window_min", "Follow-up window", 10, "minutes", "number", "Max answers follow-ups without @Max", 240, 1),
        lim("agent.searches_per_question", "Searches per question", 3, "max", "int", "Max digs deeper at most this often", 10),
      ],
      all: [
        lim("chases.quiet_days", "Quiet days before a chase", 2, "days", "int", "", 14, 1, "chases"),
        lim("briefs.lead_min", "Brief before a meeting", 15, "minutes", "int", "", 120, 5, "briefs"),
      ],
    },
    style: { emoji: true, follow_up_window_min: 10 },
  };
}
const SAMPLE_CHANGES: ApiSetupChange[] = [
  { at: new Date(Date.now() - 3_600_000).toISOString(), by_name: "Prince", screen: "places", what: "Product Planning › Pricing history", old: 30, new: 60 },
  { at: new Date(Date.now() - 86_400_000).toISOString(), by_name: "Prince", screen: "time", what: "Nightly check", old: "03:00", new: "02:00" },
];
