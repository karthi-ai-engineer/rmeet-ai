// The trust section's signature: a real-looking approval card the visitor can use.
// Max found three free times; nothing is booked until the visitor picks a time and approves.
// Approve or Deny stamps the card, the buttons go away (the first click wins), and "Show the card again" resets it.
// Written by hand for the sample team (Praga, Rachitaa); nothing calls an AI or a calendar.
import { useEffect, useRef, useState } from "react";
import { MaxCharacter } from "./MaxCharacter";

const TIMES = ["Wednesday 14:00", "Thursday 10:00", "Thursday 15:30"] as const;
type Time = (typeof TIMES)[number];
type State = "pending" | "approved" | "denied";

export default function ControlScene() {
  const [state, setState] = useState<State>("pending");
  const [time, setTime] = useState<Time>(TIMES[1]);
  const [said, setSaid] = useState("");
  const outcomeRef = useRef<HTMLDivElement>(null);
  const timesRef = useRef<HTMLFieldSetElement>(null);
  const moved = useRef(false);   // only move focus after the visitor acted, never on load

  useEffect(() => {
    if (!moved.current) return;
    if (state === "pending") timesRef.current?.querySelector<HTMLInputElement>("input:checked")?.focus({ preventScroll: true });
    else outcomeRef.current?.focus({ preventScroll: true });
  }, [state]);

  function decide(next: State) {
    moved.current = true;
    setState(next);
    setSaid(next === "approved"
      ? `Approved. Launch deck review booked for ${time}. Praga and Rachitaa got the invite, sent in your name.`
      : next === "denied" ? "Denied. Nothing was booked and no one was invited." : "The approval card is back. Nothing is booked yet.");
  }

  const done = state !== "pending";

  return (
    <div className="cs">
      <div className="cs-msg">
        <span className="cs-avatar" aria-hidden="true"><MaxCharacter size={34} still title="Max" /></span>
        <div className="cs-msg-body">
          <span className="cs-who">Max</span>
          <p className="cs-bubble">You, Praga and Rachitaa are free at these times. I book only after you approve.</p>
        </div>
      </div>

      <section className={"cs-card is-" + state} aria-labelledby="cs-title">
        <div className="cs-card-head">
          <span className="cs-card-icon" aria-hidden="true"><IconCalendar /></span>
          <div>
            <h3 id="cs-title">{done ? "Launch deck review" : "Book “Launch deck review”?"}</h3>
            <p>30 minutes · Teams meeting</p>
          </div>
        </div>

        <dl className="cs-meta">
          <div><dt>Who</dt><dd>You, Praga, Rachitaa</dd></div>
          <div><dt>Invite</dt><dd>Sent in your name</dd></div>
          {state === "approved" && <div><dt>When</dt><dd>{time}</dd></div>}
        </dl>

        {!done && (
        <fieldset className="cs-times" ref={timesRef}>
          <legend>Pick a time</legend>
          <div className="cs-time-list">
            {TIMES.map((t) => (
              <label key={t} className={"cs-time" + (t === time ? " is-on" : "")}>
                <input
                  type="radio" name="cs-time" value={t}
                  checked={t === time}
                  onChange={() => setTime(t)}
                />
                <span>{t}</span>
              </label>
            ))}
          </div>
        </fieldset>
        )}

        {!done && (
          <>
            <div className="cs-actions">
              <button type="button" className="cs-btn cs-btn-go" onClick={() => decide("approved")}>Approve and book</button>
              <button type="button" className="cs-btn cs-btn-line" onClick={() => decide("denied")}>Deny</button>
            </div>
            <p className="cs-foot"><IconLock /> Only you can approve this. The card expires in 24 hours.</p>
          </>
        )}

        {done && (
          <div className="cs-outcome" ref={outcomeRef} tabIndex={-1}>
            <span className={"cs-stamp" + (state === "denied" ? " is-denied" : "")} aria-hidden="true">
              {state === "approved" ? "Approved" : "Denied"}
            </span>
            <p className="cs-result">
              {state === "approved"
                ? <>Booked for <b>{time}</b>. Praga and Rachitaa got the invite, sent in your name.</>
                : <>Nothing was booked. No one was invited.</>}
            </p>
            <p className="cs-result-note">The buttons are gone for everyone: the first click wins.</p>
            <button type="button" className="cs-again" onClick={() => decide("pending")}>
              <IconRestart /> Show the card again
            </button>
          </div>
        )}
      </section>

      <p className="cs-note">A sample card, written to show how approvals work.</p>
      <div className="sr-only" aria-live="polite" aria-atomic="true">{said}</div>
    </div>
  );
}

const svg = { width: 18, height: 18, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true } as const;
const IconCalendar = () => <svg {...svg} width={22} height={22}><rect x="3.5" y="5" width="17" height="15.5" rx="2.5" /><path d="M3.5 10h17M8 3v4M16 3v4" /></svg>;
const IconLock = () => <svg {...svg} width={15} height={15}><rect x="5" y="10.5" width="14" height="10" rx="2" /><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" /></svg>;
const IconRestart = () => <svg {...svg} width={16} height={16}><path d="M4 12a8 8 0 1 0 2.4-5.7" /><path d="M4 4v5h5" /></svg>;
