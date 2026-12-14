// Max app › Setup, step 6 "Review" (teams_sim/web/src/SetupTab.tsx ReviewScreen + summary(); max/setup/service.py), look D.
// Built for C15 (a copy of setup-limits.tsx's wizard look, with the Review step on). Left: "Set up Max" and the six
// steps (1-5 done, 6 now). Right: "Review", the line under it, one row per screen (tick, name, its summary, "Change"),
// then "Recent changes" with one line in the real format "{name} changed {what} ({screen}) from {old} to {new}" + the
// time (SetupTab.tsx:634; "what" = service.py MAIN label "Approvals expire after"; a change made today shows the bare
// time, api.ts postTime). Summaries are SetupTab.tsx summary() over the default settings (limits.toml) with the one
// change applied (Approvals expire after 48 hours). Places: Max is in every channel of the three teams plus the group
// chat (world/model.py), all reading, 30 days (knowledge.history_window_days). The Places list never holds 1:1 chats
// with Max (service.py:216). The team's time zone is left out of "Working hours" (never on screen, scripts v4).
// Pure in its props. Imported directly by path.
import type { CSSProperties } from "react";
import "./c15-setup-review.css";

type Mark = (k: string) => (el: HTMLElement | null) => void;
type Soft = (k: string) => CSSProperties | undefined;

const STEPS = ["Departments and chats", "Approvals", "Working hours", "Limits", "Style", "Review"];
const NOW = 5;

export const SUB = "Saved screens apply at once. Max reads newly switched-on places in the background; the Health tab shows its progress.";

/** The Review rows (SCREEN_LABEL + summary()). `key` names a row for marks and focus. */
export const ROWS = [
  { key: "r_places", name: "Places", text: "9 on · 0 off · history 30 days" },
  { key: "r_appr", name: "Approvals", text: "Posting elsewhere: the person who asked · Tasks: the person who asked · Emails: always the person who asked · Meetings: always the person who asked" },
  { key: "r_time", name: "Working hours", text: "Mon-Fri 09:00-18:00 · nightly check 02:00 · digest Mon 09:00" },
  { key: "r_limits", name: "Limits", text: "Daily AI budget $1 / day · Weekly test budget $5 / week · Private messages per person 3 per day · Chases per task 1 per day · Reminders per person 40 active · Approvals expire after 48 hours · Follow-up window 10 minutes · Searches per question 3 searches" },
  { key: "r_style", name: "Style", text: "Emoji on · follow-up window 10 min" },
];

/** The one recent change (Prince raised the approval time this morning). */
export const CHANGE = { by: "Prince", what: "Approvals expire after", screen: "Limits", from: "24", to: "48", when: "10:02" };

function Tick() {
  return <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.6 6.3 5 8.6l4.4-5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

/** `hl` 0..1: a marker sweeps (left to right) behind the change line, in `hlColor`. */
export function SetupReview({ soft = () => undefined, mk, hl = 0, hlColor = "rgb(214 41 111 / 0.16)" }: {
  soft?: Soft; mk?: Mark; hl?: number; hlColor?: string;
}) {
  return (
    <div className="c15sr">
      <nav className="c15sr-card c15sr-steps" style={soft("nav")}>
        <p className="c15sr-steps-title">Set up Max</p>
        <ol>
          {STEPS.map((name, i) => (
            <li key={name}>
              {i > 0 && <span className="c15sr-line" />}
              <span className={`c15sr-step${i === NOW ? " on" : ""}`} ref={i === NOW ? mk?.("step") : undefined}>
                <span className={`c15sr-bub${i < NOW ? " done" : i === NOW ? " now" : ""}`}>{i < NOW ? <Tick /> : i + 1}</span>
                <span>{name}</span>
              </span>
            </li>
          ))}
        </ol>
      </nav>
      <div className="c15sr-card c15sr-content" ref={mk?.("content")}>
        <div className="c15sr-h2" ref={mk?.("h2")} style={soft("h2")}>Review</div>
        <span className="c15sr-sub" style={soft("sub")}>{SUB}</span>
        <div className="c15sr-rows">
          {ROWS.map((r) => (
            <div key={r.key} className="c15sr-row" ref={mk?.(r.key)} style={soft(r.key)}>
              <span className="c15sr-ok"><Tick /></span>
              <b className="c15sr-name">{r.name}</b>
              <span className="c15sr-sum" style={soft("sum")}>{r.text}</span>
              <span className="c15sr-link">Change</span>
            </div>
          ))}
        </div>
        <div className="c15sr-changes" ref={mk?.("changes")} style={soft("changes")}>
          <b className="c15sr-ch-title" ref={mk?.("ch_title")}>Recent changes</b>
          <ul aria-label="Recent setup changes">
            <li className="c15sr-change" ref={mk?.("change")}>
              {hl > 0 && <span className="c15sr-hl" style={{ background: hlColor, transform: `scaleX(${hl})` }} />}
              <span className="c15sr-ch-txt">
                <b>{CHANGE.by}</b> changed <b>{CHANGE.what}</b> ({CHANGE.screen}) from {CHANGE.from} to {CHANGE.to}
              </span>
              <span className="c15sr-when">{CHANGE.when}</span>
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
}
