// Max app › Setup, step 4 "Limits" (teams_sim/web/src/SetupTab.tsx: the wizard, LimitsScreen, LimitBox), look D.
// Left: "Set up Max" and the six steps (1-3 done, 4 now). Right: "Limits", the line under it, the main limits as
// boxes in two columns: label, number box, unit, then "{why} · {range}". Texts from max/setup/service.py MAIN, the
// comments in limits.toml (the why lines) and limits.py (the ranges). Values are the default settings.
// Built for L2; pure in its props. Imported directly by path.
import type { CSSProperties } from "react";
import "./setup-limits.css";

type Mark = (k: string) => (el: HTMLElement | null) => void;
type Soft = (k: string) => CSSProperties | undefined;

const STEPS = ["Departments and chats", "Approvals", "Working hours", "Limits", "Style", "Review"];
const NOW = 3;

/** The main limits in the order Max sends them (service.py MAIN). `key` names a box for marks and focus. */
export const LIMITS = [
  { key: "l_budget", label: "Daily AI budget", value: "1.00", unit: "$ / day", why: "Max pauses new AI work for the day when reached (0 = no limit) · 0 to 1000" },
  { key: "l_test", label: "Weekly test budget", value: "5.00", unit: "$ / week", why: "nightly answer tests, separate from the daily budget · 0 to 1000" },
  { key: "l_priv", label: "Private messages per person", value: "3", unit: "per day", why: "chases, briefs and notices Max starts itself · 0 to 50" },
  { key: "l_chase", label: "Chases per task", value: "1", unit: "per day", why: "0 to 10" },
  { key: "l_rem", label: "Reminders per person", value: "40", unit: "active", why: "reminders and repeating jobs · 1 to 500" },
  { key: "l_exp", label: "Approvals expire after", value: "24", unit: "hours", why: "then: \"Expired, nothing was done\" · more than 0, up to 720" },
];

function Chevrons() {
  return (
    <span className="sl-chev" aria-hidden="true">
      <svg viewBox="0 0 10 6"><path d="M1.5 4.6 5 1.4l3.5 3.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" /></svg>
      <svg viewBox="0 0 10 6"><path d="M1.5 1.4 5 4.6l3.5-3.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" /></svg>
    </span>
  );
}

function Tick() {
  return <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.6 6.3 5 8.6l4.4-5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

/** `hl` 0..1 lights the Daily AI budget box (a ring and a soft tint in the leads colour). */
export function SetupLimits({ soft = () => undefined, mk, hl = 0 }: { soft?: Soft; mk?: Mark; hl?: number }) {
  return (
    <div className="sl">
      <nav className="sl-card sl-steps" style={soft("nav")}>
        <p className="sl-steps-title">Set up Max</p>
        <ol>
          {STEPS.map((name, i) => (
            <li key={name}>
              {i > 0 && <span className="sl-line" />}
              <span className={`sl-step${i === NOW ? " on" : ""}`} ref={i === NOW ? mk?.("step") : undefined}>
                <span className={`sl-bub${i < NOW ? " done" : i === NOW ? " now" : ""}`}>{i < NOW ? <Tick /> : i + 1}</span>
                <span>{name}</span>
              </span>
            </li>
          ))}
        </ol>
      </nav>
      <div className="sl-card sl-content">
        <div className="sl-h2" ref={mk?.("h2")} style={soft("h2")}>Limits</div>
        <span className="sl-sub" style={soft("sub")}>Every limit can be changed here at any time; changes apply at once, no restart.</span>
        <div className="sl-grid">
          {LIMITS.map((l, i) => (
            <div key={l.key} className="sl-box" ref={mk?.(l.key)} style={{
              ...soft(l.key),
              ...(i === 0 && hl > 0 ? {
                borderColor: `rgb(106 79 224 / ${hl})`,
                boxShadow: `0 0 0 ${2.5 * hl}px rgb(106 79 224 / ${0.22 * hl})`,
                background: `rgb(106 79 224 / ${0.06 * hl})`,
              } : null),
            }}>
              <div className="sl-top">
                <span className="sl-label">{l.label}</span>
                <span className="sl-spin" ref={i === 0 ? mk?.("spin") : undefined}><span>{l.value}</span><Chevrons /></span>
                <span className="sl-unit">{l.unit}</span>
              </div>
              <span className="sl-why">{l.why}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
