// Max app › Setup, all six steps (teams_sim/web/src/SetupTab.tsx; max/setup/service.py), look D. Built for L1.
// The wizard look is copied from setup-limits.css (L2) and c15-setup-review.css (C15), so the three clips draw the
// same Setup page; the Limits boxes reuse L2's classes and data (LIMITS). Every text is the code's own:
// - Steps (STEPS), "Set up Max", "Step n of 6", Back / "Save and continue" / "Saving…" (SetupTab wizard), the step's
//   "not saved" marker while a screen has an unsaved change, the "Saved." bar on the next step ("Saved. {note}"; the
//   approvals save has no note).
// - 1 Places (PlacesScreen, admin view): the team's channels and the group chat Max is in (world/facts.yaml), names as
//   service.py lists them ("Team > Channel"), all on, history 30 days (knowledge.history_window_days). Prince switches
//   the private Budget channel off (tenth review): the switch turns off, its history box greys out (disabled), the row
//   says "Max will forget what it read here." (PlacesScreen willOff); after the save the next step's bar reads "Saved.
//   Max stops reading Product Planning > Budget and forgets what he read there" (service.py _save_places note), Review's
//   Places row "8 on · 1 off · history 30 days" and the log line "Prince changed Reading: Product Planning > Budget
//   (Places) from on to off".
// - 2 Approvals (ApprovalsScreen; ACTION_LABEL, APPROVER_LABEL; service.py FIXED; limits.toml post_elsewhere = tasks =
//   "asker").
// - 3 Working hours (TimeScreen; limits.toml [time], nightly_check_at, [digest]). The time zone box is drawn empty and
//   soft (scripts v4: the zone is never on screen).
// - 4 Limits (LimitsScreen: the main limits, as L2 draws them).
// - 5 Style (StyleScreen; followUpLimit: kind "number" so the box shows 10.00; why from limits.toml, range limits.py).
// - 6 Review (ReviewScreen + summary(); the zone left out of "Working hours", as C15) and "Recent changes": one line in
//   the real format "{by} changed {what} ({screen}) from {old} to {new}" + the bare time of a change made today
//   (service.py APPROVALS label "Posts in another place", values as stored: asker → either).
// Pure in its props. Imported directly by path.
import type { CSSProperties, ReactNode } from "react";
import { LIMITS } from "./setup-limits";
import { Spinner } from "./status";
import "./setup-limits.css";
import "./l1-setup.css";

type Mark = (k: string) => (el: HTMLElement | null) => void;
type Soft = (k: string) => CSSProperties | undefined;
const none: Soft = () => undefined;

export const STEPS = ["Departments and chats", "Approvals", "Working hours", "Limits", "Style", "Review"];

// ---------------------------------------------------------------- small controls (Fluent, drawn in look D)
function Tick({ size = 11 }: { size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 12 12" aria-hidden="true"><path d="M2.6 6.3 5 8.6l4.4-5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}
function Chevron() {
  return <svg className="l1s-chev" viewBox="0 0 10 6" aria-hidden="true"><path d="M1.5 1.4 5 4.6l3.5-3.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}
function Lock() {
  return (
    <svg className="l1s-lock" viewBox="0 0 12 12" aria-hidden="true">
      <rect x="2.4" y="5.2" width="7.2" height="5.3" rx="1.2" fill="none" stroke="currentColor" strokeWidth="1.1" />
      <path d="M4.1 5.2V3.9a1.9 1.9 0 0 1 3.8 0v1.3" fill="none" stroke="currentColor" strokeWidth="1.1" />
    </svg>
  );
}
function Info() {
  return (
    <svg className="l1s-info-i" viewBox="0 0 16 16" aria-hidden="true">
      <circle cx="8" cy="8" r="6.3" fill="none" stroke="currentColor" strokeWidth="1.1" />
      <path d="M8 7.2v4" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" /><circle cx="8" cy="5" r="0.8" fill="currentColor" />
    </svg>
  );
}
function Clock() {
  return (
    <svg className="l1s-clock" viewBox="0 0 16 16" aria-hidden="true">
      <circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeWidth="1.1" />
      <path d="M8 4.6V8l2.3 1.5" fill="none" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" />
    </svg>
  );
}
/** A switch; `off` 0..1 slides it off (the knob to the left, the track grey). */
const Switch = ({ off = 0 }: { off?: number }) => (
  <span className="l1s-switch" style={off > 0 ? { background: `color-mix(in srgb, var(--t-leads), #c4c6cd ${Math.round(100 * off)}%)` } : undefined}>
    <span style={off > 0 ? { transform: `translateX(${-12 * off}px)` } : undefined} />
  </span>
);
/** A select box (value + chevron); `w` its width. */
const Select = ({ children, w }: { children?: ReactNode; w?: number }) => (
  <span className="l1s-select" style={{ width: w }}><span>{children}</span><Chevron /></span>
);
/** A time box (clock icon + time). */
const Time = ({ children }: { children: ReactNode }) => <span className="l1s-select l1s-time"><Clock /><span>{children}</span></span>;
/** A checkbox with its label. */
const Check = ({ on, children }: { on: boolean; children: ReactNode }) => (
  <span className="l1s-check"><span className={`l1s-box${on ? " on" : ""}`}>{on && <Tick size={9} />}</span>{children}</span>
);
/** A radio: `on` 0..1 (the dot grows in / out). */
function Radio({ on, children, innerRef }: { on: number; children: ReactNode; innerRef?: (el: HTMLElement | null) => void }) {
  return (
    <span className="l1s-radio" ref={innerRef}>
      <span className="l1s-ring" style={{ borderColor: on > 0.5 ? "var(--t-leads)" : undefined }}>
        {on > 0.001 && <span className="l1s-dot" style={{ opacity: on, transform: `scale(${0.4 + 0.6 * on})` }} />}
      </span>
      {children}
    </span>
  );
}
/** The note under a screen (info icon + small text). */
const Note = ({ children, innerRef, style }: { children: ReactNode; innerRef?: (el: HTMLElement | null) => void; style?: CSSProperties }) => (
  <div className="l1s-note" ref={innerRef} style={style}><Info /><span>{children}</span></div>
);

// ---------------------------------------------------------------- the steps list (left)
/** `on[i]` 0..1: the step's highlight (the current step); `done[i]` 0..1: its bubble is ticked; `notSaved` 0..1: the
 *  "not saved" marker beside Approvals (`notSaved0`: beside Departments and chats). */
export function L1Nav({ on, done, notSaved = 0, notSaved0 = 0, mk, style }: {
  on: number[]; done: number[]; notSaved?: number; notSaved0?: number; mk?: Mark; style?: CSSProperties;
}) {
  return (
    <nav className="sl-card sl-steps l1s-nav" ref={mk?.("nav")} style={style}>
      <p className="sl-steps-title">Set up Max</p>
      <ol>
        {STEPS.map((name, i) => (
          <li key={name}>
            {i > 0 && <span className="sl-line" />}
            <span className="sl-step l1s-step" ref={mk?.(`st${i}`)}>
              {on[i] > 0 && <span className="l1s-step-bg" style={{ opacity: on[i] }} />}
              <span className="l1s-bub">
                <span className="sl-bub">{i + 1}</span>
                {on[i] > 0 && <span className="sl-bub now" style={{ opacity: on[i] * (1 - done[i]) }}>{i + 1}</span>}
                {done[i] > 0 && <span className="sl-bub done" style={{ opacity: done[i] }}><Tick /></span>}
              </span>
              <span className="l1s-name" style={{ fontWeight: on[i] > 0.5 ? 700 : undefined, color: on[i] > 0.5 ? "var(--ink)" : undefined }}>{name}</span>
              {i === 1 && notSaved > 0 && <span className="l1s-unsaved" style={{ opacity: notSaved }}>not saved</span>}
              {i === 0 && notSaved0 > 0 && <span className="l1s-unsaved" style={{ opacity: notSaved0 }}>not saved</span>}
            </span>
          </li>
        ))}
      </ol>
    </nav>
  );
}

// ---------------------------------------------------------------- footer (each screen)
export interface Primary { label?: string; scale?: number; dark?: number; saving?: number; t?: number }
function Foot({ n, primary, mk, k }: { n: number; primary?: Primary; mk?: Mark; k: string }) {
  const p = primary;
  const saving = p?.saving ?? 0;
  return (
    <div className="l1s-foot" ref={mk?.(`${k}_foot`)}>
      <span className="l1s-stepn">Step {n} of 6</span>
      <span style={{ flex: 1 }} />
      {n > 1 && <span className="l1s-btn" style={{ opacity: saving > 0.5 ? 0.45 : 1 }}>Back</span>}
      {p && (
        <span className="l1s-btn l1s-btn-p" ref={mk?.(`${k}_save`)} style={{
          transform: p.scale && p.scale !== 1 ? `scale(${p.scale})` : undefined,
          background: `color-mix(in srgb, var(--t-leads), #1e1150 ${Math.round(28 * (p.dark ?? 0))}%)`,
        }}>
          {saving > 0 ? <span className="l1s-saving"><Spinner t={p.t ?? 0} size={11} color="#fff" />Saving…</span> : (p.label ?? "Save and continue")}
        </span>
      )}
    </div>
  );
}

/** The content card of one step. */
function Card({ k, mk, style, children }: { k: string; mk?: Mark; style?: CSSProperties; children: ReactNode }) {
  return <div className="sl-card l1s-card" ref={mk?.(`${k}_card`)} style={style}>{children}</div>;
}

// ---------------------------------------------------------------- 1 Places
export const PLACES = [
  { name: "Product Planning > General", kind: "Channel" },
  { name: "Product Planning > New models", kind: "Channel" },
  { name: "Product Planning > Pricing", kind: "Channel" },
  { name: "Product Planning > Budget", kind: "Private channel", lock: true },
  { name: "Procurement > General", kind: "Channel" },
  { name: "Procurement > Suppliers", kind: "Channel" },
  { name: "Sales > General", kind: "Channel" },
  { name: "Sales > Big accounts", kind: "Channel" },
  { name: "New model sync", kind: "Group chat" },
];

/** `off` 0..1: the private Budget channel (row 3) switched off, not saved yet; `primary`: its Save and continue. */
export function L1Places({ off = 0, primary, mk, soft = none, style }: {
  off?: number; primary?: Primary; mk?: Mark; soft?: Soft; style?: CSSProperties;
}) {
  return (
    <Card k="pl" mk={mk} style={style}>
      <div className="sl-h2" ref={mk?.("pl_h2")}>Which departments and chats should Max read?</div>
      <span className="l1s-sub" style={soft("pl_sub")}>Max only reads the places you switch on. Messages older than the history window are not read;
        you can read further back any time.</span>
      <div className="l1s-table l1s-places">
        <div className="l1s-tr l1s-th" ref={mk?.("pl_head")}>
          <span>Place</span><span>Kind</span><span ref={mk?.("pl_hist_h")}>History to read</span><span ref={mk?.("pl_read_h")}>Max reads it</span>
        </div>
        {PLACES.map((p, i) => {
          const o = i === 3 ? off : 0;
          return (
            <div key={p.name} className="l1s-tr" ref={mk?.(`pl_r${i}`)}>
              <span className="l1s-place-cell">
                <span className="l1s-place">{p.name}{p.lock && <Lock />}</span>
                {o > 0 && <span className="l1s-will" style={{ height: 13 * o, opacity: o }}>Max will forget what it read here.</span>}
              </span>
              <span className="l1s-muted">{p.kind}</span>
              <span style={o > 0 ? { opacity: 1 - 0.55 * o } : undefined}><Select w={70}>30 days</Select></span>
              <span ref={i === 3 ? mk?.("pl_sw3") : undefined}><Switch off={o} /></span>
            </div>
          );
        })}
      </div>
      <Note>Switching a place off makes Max forget what it read there. Facts learned only from it are dropped at night and don't
        come back when it's switched on again. Decisions and plans from it are hidden until then.</Note>
      <Foot n={1} k="pl" mk={mk} primary={primary ?? {}} />
    </Card>
  );
}

// ---------------------------------------------------------------- 2 Approvals
const WHO = ["The person who asked", "The team lead", "Either of them"];
/** `pick` 0..1: "Post in a different channel or chat" moves from "The person who asked" (0) to "Either of them" (1). */
export function L1Approvals({ pick = 0, saved = 0, savedNote, primary, mk, soft = none, style }: {
  pick?: number; saved?: number; savedNote?: string; primary?: Primary; mk?: Mark; soft?: Soft; style?: CSSProperties;
}) {
  const row = (k: string, action: string, i: number, sel: number[]) => (
    <div className="l1s-tr" ref={mk?.(`ap_r${i}`)} style={soft(`ap_r${i}`)}>
      <span className="l1s-action">{action}</span>
      <span className="l1s-radios" data-k={k}>
        {WHO.map((w, j) => <Radio key={w} on={sel[j]} innerRef={i === 0 ? mk?.(`ap_o${j}`) : undefined}>{w}</Radio>)}
      </span>
    </div>
  );
  return (
    <Card k="ap" mk={mk} style={style}>
      {saved > 0 && <SavedBar a={saved} note={savedNote} innerRef={mk?.("ap_saved")} />}
      <div className="sl-h2" ref={mk?.("ap_h2")}>Who approves what?</div>
      <span className="l1s-sub" style={soft("ap_sub")}>Actions that change something or reach other people wait for this person's OK on a card.
        "The team lead" means the owners of the team the place belongs to.</span>
      <div className="l1s-table l1s-appr">
        <div className="l1s-tr l1s-th"><span>Action</span><span>Approved by</span></div>
        {row("post_elsewhere", "Post in a different channel or chat", 0, [1 - pick, 0, pick])}
        {row("tasks", "Make or change tasks from a plan", 1, [1, 0, 0])}
        <div className="l1s-tr" ref={mk?.("ap_r2")} style={soft("ap_r2")}>
          <span className="l1s-action">Send an email</span>
          <span className="l1s-fixed"><Lock /><span>The person who asked</span><span className="l1s-muted">· Emails go out in the asker's name</span></span>
        </div>
        <div className="l1s-tr" ref={mk?.("ap_r3")} style={soft("ap_r3")}>
          <span className="l1s-action">Book, move or cancel a meeting</span>
          <span className="l1s-fixed"><Lock /><span>The person who asked</span><span className="l1s-muted">· Meetings are booked in the asker's name</span></span>
        </div>
      </div>
      <Note innerRef={mk?.("ap_note")} style={soft("ap_note")}>Cards already waiting keep the approvers they were made with. Emails only go to people inside the
        company; deleting Teams messages or files is never allowed.</Note>
      <Foot n={2} k="ap" mk={mk} primary={primary ?? {}} />
    </Card>
  );
}

/** The "Saved." bar a step opens with after the previous step's save ("Saved. {note}" when the save has a note). */
function SavedBar({ a, h = 1, note, innerRef }: { a: number; h?: number; note?: string; innerRef?: (el: HTMLElement | null) => void }) {
  return (
    <div className="l1s-saved-wrap" style={note ? undefined : { height: 34 * h }}>
      <div className={`l1s-saved${note ? " l1s-saved-note" : ""}`} ref={innerRef} style={{ opacity: a, transform: `translateY(${-4 * (1 - a)}px)` }}>
        <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="7" fill="#107c10" /><path d="M4.8 8.2 7 10.3l4.2-4.6" fill="none" stroke="#fff" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
        <span>Saved.{note ? ` ${note}` : ""}</span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- 3 Working hours
const WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
/** `saved` 0..1: the "Saved." bar (after Save and continue on Approvals). `hl[k]` 0..1 lights a field's box. */
export function L1Hours({ saved = 0, savedH = 1, hl = {}, mk, soft = none, style }: {
  saved?: number; savedH?: number; hl?: Record<string, number>; mk?: Mark; soft?: Soft; style?: CSSProperties;
}) {
  const lit = (k: string): CSSProperties | undefined => {
    const a = hl[k] ?? 0;
    if (a <= 0) return undefined;
    return { boxShadow: `0 0 0 ${2.5 * a}px rgb(106 79 224 / ${0.22 * a}), inset 0 0 0 1px rgb(106 79 224 / ${a})`, background: `rgb(106 79 224 / ${0.06 * a})` };
  };
  return (
    <Card k="hr" mk={mk} style={style}>
      {saved > 0 && <SavedBar a={saved} h={savedH} innerRef={mk?.("hr_saved")} />}
      <div className="sl-h2" ref={mk?.("hr_h2")}>When does Max work?</div>
      <span className="l1s-sub" style={soft("hr_sub")}>Max only starts conversations (chases, briefs) inside working hours. Changes apply at once;
        reminders people set themselves keep their time.</span>
      <div className="l1s-form" ref={mk?.("hr_grid")}>
        <label className="l1s-field" style={soft("hr_tz")}><span>Time zone</span><Select /></label>
        <div className="l1s-field l1s-lit" ref={mk?.("hr_days")} style={lit("days")}><span>Working days</span>
          <span className="l1s-days">{WEEK.map((d, i) => <Check key={d} on={i < 5}>{d}</Check>)}</span>
        </div>
        <label className="l1s-field l1s-lit" ref={mk?.("hr_start")} style={lit("start")}><span>Starts</span><Time>09:00</Time></label>
        <label className="l1s-field l1s-lit" ref={mk?.("hr_end")} style={lit("end")}><span>Ends</span><Time>18:00</Time></label>
        <label className="l1s-field" style={soft("hr_night")}><span>Nightly check</span><Time>02:00</Time>
          <small>Compares Max's copy with Teams. If the computer is off, it runs at the next start.</small></label>
        <div className="l1s-field" style={soft("hr_digest")}><span>Weekly digest</span>
          <span className="l1s-digest"><Switch /><Select w={50}>Mon</Select><Time>09:00</Time></span>
        </div>
      </div>
      <Foot n={3} k="hr" mk={mk} primary={{}} />
    </Card>
  );
}

// ---------------------------------------------------------------- 4 Limits (L2's boxes and data)
/** `hl` 0..1 lights the Daily AI budget box (as L2). */
export function L1Limits({ hl = 0, mk, soft = none, style }: { hl?: number; mk?: Mark; soft?: Soft; style?: CSSProperties }) {
  return (
    <Card k="li" mk={mk} style={style}>
      <div className="sl-h2" ref={mk?.("li_h2")}>Limits</div>
      <span className="sl-sub" ref={mk?.("li_sub")} style={soft("li_sub")}>Every limit can be changed here at any time; changes apply at once, no restart.</span>
      <div className="sl-grid">
        {LIMITS.map((l, i) => (
          <div key={l.key} className="sl-box" ref={mk?.(i === 0 ? "li_budget" : `li_${i}`)} style={{
            ...(i > 0 ? soft("li_rest") : null),
            ...(i === 0 && hl > 0 ? {
              borderColor: `rgb(106 79 224 / ${hl})`,
              boxShadow: `0 0 0 ${2.5 * hl}px rgb(106 79 224 / ${0.22 * hl})`,
              background: `rgb(106 79 224 / ${0.06 * hl})`,
            } : null),
          }}>
            <div className="sl-top">
              <span className="sl-label">{l.label}</span>
              <span className="sl-spin"><span>{l.value}</span>
                <span className="sl-chev" aria-hidden="true">
                  <svg viewBox="0 0 10 6"><path d="M1.5 4.6 5 1.4l3.5 3.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" /></svg>
                  <svg viewBox="0 0 10 6"><path d="M1.5 1.4 5 4.6l3.5-3.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" /></svg>
                </span>
              </span>
              <span className="sl-unit">{l.unit}</span>
            </div>
            <span className="sl-why">{l.why}</span>
          </div>
        ))}
      </div>
      <Foot n={4} k="li" mk={mk} primary={{}} />
    </Card>
  );
}

// ---------------------------------------------------------------- 5 Style
export function L1Style({ mk, style }: { mk?: Mark; style?: CSSProperties }) {
  return (
    <Card k="sy" mk={mk} style={style}>
      <div className="sl-h2" ref={mk?.("sy_h2")}>Style</div>
      <span className="l1s-sub">How Max writes in this team.</span>
      <div className="sl-grid" ref={mk?.("sy_grid")}>
        <div className="sl-box">
          <span className="l1s-emoji"><Switch /><span>Emoji signposts (<span className="l1s-em">✅ ⚠️ 📌 📅 ⏰ 🔍</span>)</span></span>
          <span className="sl-why">A few emoji at the start of lines, never as decoration. Off: none in answers or cards.</span>
        </div>
        <div className="sl-box">
          <div className="sl-top">
            <span className="sl-label">Follow-up window</span>
            <span className="sl-spin"><span>10.00</span>
              <span className="sl-chev" aria-hidden="true">
                <svg viewBox="0 0 10 6"><path d="M1.5 4.6 5 1.4l3.5 3.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" /></svg>
                <svg viewBox="0 0 10 6"><path d="M1.5 1.4 5 4.6l3.5-3.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" /></svg>
              </span>
            </span>
            <span className="sl-unit">minutes</span>
          </div>
          <span className="sl-why">Max answers follow-ups without @Max for this long · 0 to 240</span>
        </div>
      </div>
      <Foot n={5} k="sy" mk={mk} primary={{}} />
    </Card>
  );
}

// ---------------------------------------------------------------- 6 Review
export const REVIEW = [
  { key: "rv_places", name: "Places", text: "8 on · 1 off · history 30 days" },
  { key: "rv_appr", name: "Approvals", text: "Posting elsewhere: either of them · Tasks: the person who asked · Emails: always the person who asked · Meetings: always the person who asked" },
  { key: "rv_time", name: "Working hours", text: "Mon-Fri 09:00-18:00 · nightly check 02:00 · digest Mon 09:00" },
  { key: "rv_limits", name: "Limits", text: "Daily AI budget $1 / day · Weekly test budget $5 / week · Private messages per person 3 per day · Chases per task 1 per day · Reminders per person 40 active · Approvals expire after 24 hours · Follow-up window 10 minutes · Searches per question 3 searches" },
  { key: "rv_style", name: "Style", text: "Emoji on · follow-up window 10 min" },
];
/** The clip's two changes, newest first (as the change log lists them): Approvals, then the Budget channel off. */
export const CHANGES = [
  { by: "Prince", what: "Posts in another place", screen: "Approvals", from: "asker", to: "either", when: "10:12" },
  { by: "Prince", what: "Reading: Product Planning > Budget", screen: "Places", from: "on", to: "off", when: "10:11" },
];

/** `hlRow` 0..1 lights the Approvals row; `hl[i]` 0..1 sweeps a marker behind change line i. */
export function L1Review({ hl = [], hlRow = 0, mk, soft = none, style }: {
  hl?: number[]; hlRow?: number; mk?: Mark; soft?: Soft; style?: CSSProperties;
}) {
  return (
    <Card k="rv" mk={mk} style={style}>
      <div className="sl-h2" ref={mk?.("rv_h2")}>Review</div>
      <span className="l1s-sub" style={soft("rv_sub")}>Saved screens apply at once. Max reads newly switched-on places in the background; the Health tab
        shows its progress.</span>
      <div className="l1s-rows">
        {REVIEW.map((r) => (
          <div key={r.key} className="l1s-rrow" ref={mk?.(r.key)} style={soft(r.key)}>
            {r.key === "rv_appr" && hlRow > 0 && <span className="l1s-hl" style={{ transform: `scaleX(${hlRow})` }} />}
            <span className="l1s-ok"><Tick size={12} /></span>
            <b className="l1s-rname">{r.name}</b>
            <span className="l1s-sum" style={r.key === "rv_appr" ? undefined : soft("rv_sum")}>{r.text}</span>
            <span className="l1s-link">Change</span>
          </div>
        ))}
      </div>
      <div className="l1s-changes" ref={mk?.("rv_changes")}>
        <b className="l1s-ch-title">Recent changes</b>
        <ul aria-label="Recent setup changes">
          {CHANGES.map((c, i) => (
            <li key={c.what} className="l1s-change" ref={mk?.(`rv_change${i}`)}>
              {(hl[i] ?? 0) > 0 && <span className="l1s-hl" style={{ transform: `scaleX(${hl[i]})` }} />}
              <span className="l1s-ch-txt"><b>{c.by}</b> changed <b>{c.what}</b> ({c.screen}) from {c.from} to {c.to}</span>
              <span className="l1s-when">{c.when}</span>
            </li>
          ))}
        </ul>
      </div>
      <Foot n={6} k="rv" mk={mk} />
    </Card>
  );
}
