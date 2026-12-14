// "A day with Max": the colourful agenda strip from the home page, now a tab control.
// Pick a time and the panel below plays that moment in a small Teams-like window.
// Wording follows the real cards in max/ (brief countdown, "Approve and send", chase "Done / New date / Blocked").
// Every slot shows a built and tested part of Max.
import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { motion, AnimatePresence } from "motion/react";
import { MaxCharacter } from "./MaxCharacter";

type SlotId = "brief" | "room" | "answer" | "email" | "nudge";
type Slot = {
  id: SlotId; time: string; title: string; tone: string; coming?: boolean;
  heading: string; body: string; where: string;
};

const SLOTS: Slot[] = [
  {
    id: "brief", time: "08:45", title: "Meeting brief", tone: "meetings", where: "Meeting chat",
    heading: "The brief lands 15 minutes before.",
    body: "Max posts one short card in the meeting chat: open items, recent decisions and related files, each with its source. It counts down to the start and only uses places everyone in the meeting may see.",
  },
  {
    id: "nudge", time: "09:00", title: "A kind reminder", tone: "follow", where: "Praga's 1:1 chat with Max",
    heading: "A private nudge, never a public one.",
    body: "The day before a task is due, Max sends its owner a kind, private message with one-click answers. Never in the channel, never blaming, and “Stop these” turns them off.",
  },
  {
    id: "room", time: "10:00 · Room 1", title: "Max answers out loud", tone: "room", where: "Teams meeting",
    heading: "Say his name, and Max answers out loud.",
    body: "Max joins the call as a tile. Ask him something and he answers in two short sentences, then puts the full answer with sources in the meeting chat.",
  },
  {
    id: "answer", time: "11:00", title: "Answer with sources", tone: "answers", where: "Team channel",
    heading: "The answer first, then where it came from.",
    body: "Ask in a channel, a group chat or a 1:1. Max answers first, then adds numbered sources that open the exact message, rows or slide. Numbers are worked out, never guessed.",
  },
  {
    id: "email", time: "14:00", title: "Email you approve", tone: "mail", where: "1:1 chat with Max",
    heading: "Max writes it. You send it.",
    body: "Ask Max to email a colleague. The card is the email: exactly what you see goes out in your name, and only after you press Approve and send. Inside the company only.",
  },
];

const EASE = [0.16, 1, 0.3, 1] as const;

/** Reduced motion, read after mount so the server and first client render match. */
function useReduced() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const on = () => setReduced(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return reduced;
}

/** Steps a little scene forward: beat 0 at once, then one beat per delay. Reduced motion: the last beat at once. */
function useBeats(delays: number[], reduced: boolean) {
  const [beat, setBeat] = useState(0);
  useEffect(() => {
    if (reduced) { setBeat(delays.length); return; }
    setBeat(0);
    const ids = delays.map((ms, i) => window.setTimeout(() => setBeat(i + 1), ms));
    return () => ids.forEach((id) => window.clearTimeout(id));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reduced]);
  return beat;
}

export default function DayAgenda() {
  const [active, setActive] = useState<SlotId>("brief");
  const reduced = useReduced();
  const base = useId();
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const listRef = useRef<HTMLDivElement>(null);
  const panelId = `${base}-panel`;
  const tabId = (id: SlotId) => `${base}-tab-${id}`;
  const index = SLOTS.findIndex((s) => s.id === active);
  const slot = SLOTS[index];

  // On phones the strip scrolls sideways. A soft fade on each edge that still has slots behind it shows that
  // there is more. Server render: right fade on (the strip starts at the left), corrected once measured.
  const [edges, setEdges] = useState({ left: false, right: true });
  useEffect(() => {
    const list = listRef.current;
    if (!list) return;
    const measure = () => {
      const max = list.scrollWidth - list.clientWidth;
      const left = list.scrollLeft > 2, right = max > 2 && list.scrollLeft < max - 2;
      setEdges((e) => (e.left === left && e.right === right ? e : { left, right }));
    };
    measure();
    list.addEventListener("scroll", measure, { passive: true });
    const ro = new ResizeObserver(measure);
    ro.observe(list);
    return () => { list.removeEventListener("scroll", measure); ro.disconnect(); };
  }, []);

  // Keep the chosen slot in view without moving the page.
  useEffect(() => {
    const list = listRef.current, tab = tabRefs.current[index];
    if (!list || !tab || list.scrollWidth <= list.clientWidth) return;
    const left = tab.offsetLeft - (list.clientWidth - tab.offsetWidth) / 2;
    list.scrollTo({ left, behavior: reduced ? "auto" : "smooth" });
  }, [index, reduced]);

  function onKey(e: KeyboardEvent<HTMLDivElement>) {
    const last = SLOTS.length - 1;
    let next = -1;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") next = index === last ? 0 : index + 1;
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") next = index === 0 ? last : index - 1;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = last;
    if (next < 0) return;
    e.preventDefault();
    setActive(SLOTS[next].id);
    tabRefs.current[next]?.focus();
  }

  return (
    <div className={"da" + (reduced ? " is-reduced" : "")}>
      <div
        className={"da-strip" + (edges.left ? " has-more-left" : "") + (edges.right ? " has-more-right" : "")}
        role="tablist" aria-label="A day with Max" ref={listRef} onKeyDown={onKey}>
        {SLOTS.map((s, i) => {
          const on = s.id === active;
          return (
            <button
              key={s.id}
              ref={(el) => { tabRefs.current[i] = el; }}
              id={tabId(s.id)}
              type="button"
              role="tab"
              aria-selected={on}
              aria-controls={panelId}
              tabIndex={on ? 0 : -1}
              className={`da-slot da-slot-${s.tone}` + (on ? " is-on" : "")}
              onClick={() => setActive(s.id)}
            >
              <time>{s.time}</time>
              <strong>
                {s.title}
                {s.coming && <span className="da-soon">Coming</span>}
              </strong>
              {on && (
                <motion.span
                  layoutId="da-indicator"
                  className="da-indicator"
                  aria-hidden="true"
                  transition={reduced ? { duration: 0 } : { duration: 0.3, ease: EASE }}
                />
              )}
            </button>
          );
        })}
      </div>

      <div className={`da-panel da-panel-${slot.tone}`} id={panelId} role="tabpanel" aria-labelledby={tabId(active)} tabIndex={0}>
        <AnimatePresence initial={false}>
          <motion.div
            key={active}
            className="da-scene"
            initial={reduced ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reduced ? { opacity: 0, transition: { duration: 0 } } : { opacity: 0, y: -6, transition: { duration: 0.18, ease: EASE } }}
            transition={{ duration: reduced ? 0 : 0.3, ease: EASE }}
          >
            <div className="da-copy">
              <p className="da-meta">
                <span className="da-where">{slot.where}</span>
              </p>
              <h3>{slot.heading}</h3>
              <p>{slot.body}</p>
              {slot.coming && (
                <p className="da-honest">Max in meetings is not available yet. This scene shows how it is designed to work.</p>
              )}
            </div>
            <div className="da-view">
              <Scene id={active} reduced={reduced} />
            </div>
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}

function Scene({ id, reduced }: { id: SlotId; reduced: boolean }) {
  switch (id) {
    case "brief": return <BriefScene reduced={reduced} />;
    case "room": return <RoomScene reduced={reduced} />;
    case "answer": return <AnswerScene reduced={reduced} />;
    case "email": return <EmailScene reduced={reduced} />;
    case "nudge": return <NudgeScene reduced={reduced} />;
  }
}

/* ------------------------------------------------------------------ shared Teams-like parts */

const PEOPLE = {
  Prince: { initials: "P", color: "#2f5bea", ink: "#fff" },
  Rachitaa: { initials: "R", color: "#d6296f", ink: "#fff" },
  Praga: { initials: "Pr", color: "#1fa463", ink: "#14161b" },
  Karthi: { initials: "K", color: "#ffc531", ink: "#14161b" },
} as const;
type Name = keyof typeof PEOPLE;

function Win({ place, kind, children }: { place: string; kind: string; children: ReactNode }) {
  return (
    <div className="da-win" aria-hidden="true">
      <div className="da-win-bar">
        <span className="da-win-icon"><IconChat /></span>
        <strong>{place}</strong>
        <span>{kind}</span>
      </div>
      <div className="da-win-body">{children}</div>
    </div>
  );
}

function Msg({ who, time, children }: { who: Name | "Max"; time: string; children: ReactNode }) {
  const p = who === "Max" ? null : PEOPLE[who];
  return (
    <div className={"da-msg" + (p ? "" : " is-max")}>
      {p ? (
        <span className="da-face" style={{ background: p.color, color: p.ink }}>{p.initials}</span>
      ) : (
        <span className="da-face da-face-max"><MaxCharacter size={30} still interactive={false} /></span>
      )}
      <div className="da-msg-main">
        <div className="da-msg-head">
          <b>{who}</b>
          {!p && <span className="da-ai">AI</span>}
          <span>{time}</span>
        </div>
        {children}
      </div>
    </div>
  );
}

function Rise({ children, reduced, delay = 0 }: { children: ReactNode; reduced: boolean; delay?: number }) {
  return (
    <motion.div
      initial={reduced ? false : { opacity: 0, y: 14, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.32, ease: EASE, delay }}
    >
      {children}
    </motion.div>
  );
}

function Src({ n, label }: { n: number; label?: string }) {
  return label ? (
    <span className="da-src"><i>{n}</i>{label}</span>
  ) : (
    <sup className="da-ref">{n}</sup>
  );
}

/* ------------------------------------------------------------------ 08:45 meeting brief */

function BriefScene({ reduced }: { reduced: boolean }) {
  const beat = useBeats([450], reduced);
  return (
    <Win place="Weekly planning" kind="Meeting chat">
      <Msg who="Rachitaa" time="08:31"><p>I put the final deck on the agenda.</p></Msg>
      {beat >= 1 && (
        <Rise reduced={reduced}>
          <Msg who="Max" time="08:45">
            <div className="da-card">
              <div className="da-card-head">
                <IconCalendar />
                <b>Weekly planning · 09:00</b>
                <span className="da-count"><i />Starts in <b>15 min</b></span>
              </div>
              <p className="da-quiet">Prince, Rachitaa, Praga, Karthi</p>
              <h5>Open items</h5>
              <ul>
                <li>Praga · final deck · due tomorrow</li>
                <li>Prince · customer email · due Thu</li>
              </ul>
              <h5>Decided lately</h5>
              <ul><li>Launch on 14 March <Src n={1} /></li></ul>
              <div className="da-srcs"><Src n={1} label="Launch plan.xlsx" /></div>
              <p className="da-foot">Only from places everyone in this chat may see</p>
              <div className="da-actions"><span className="da-btn da-btn-quiet">Join meeting</span></div>
            </div>
          </Msg>
        </Rise>
      )}
    </Win>
  );
}

/* ------------------------------------------------------------------ 10:00 Max answers out loud */

function RoomScene({ reduced }: { reduced: boolean }) {
  const beat = useBeats([1500], reduced);
  const maxOn = beat >= 1;
  const tiles: Name[] = ["Prince", "Rachitaa", "Praga"];
  return (
    <div className="da-room" aria-hidden="true">
      <div className="da-room-bar">
        <span className="da-room-dot" />
        <strong>Launch check-in</strong>
        <span>Room 1</span>
      </div>
      <div className="da-tiles">
        {tiles.map((n) => {
          const p = PEOPLE[n];
          const talking = !maxOn && n === "Rachitaa";
          return (
            <div key={n} className={"da-tile" + (talking ? " is-talking" : "")}>
              <span className="da-face da-face-l" style={{ background: p.color, color: p.ink }}>{p.initials}</span>
              <span className="da-tile-name">{n}</span>
            </div>
          );
        })}
        <div className={"da-tile da-tile-max" + (maxOn ? " is-lit" : "")}>
          <div className="da-tile-char">
            <MaxCharacter size={92} state={maxOn ? "speaking" : "listening"} onDark interactive={false} reducedMotion={reduced || undefined} />
          </div>
          <span className="da-tile-name"><span className="da-ai">AI</span> Max</span>
          <AnimatePresence mode="wait" initial={false}>
            <motion.span
              key={maxOn ? "speaking" : "listening"}
              className="da-edge"
              initial={reduced ? false : { opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: reduced ? 0 : 0.22 }}
            >
              {maxOn ? "Speaking" : "Listening"}
            </motion.span>
          </AnimatePresence>
        </div>
      </div>
      <div className="da-caption">
        <AnimatePresence mode="wait" initial={false}>
          <motion.p
            key={maxOn ? "max" : "rachitaa"}
            initial={reduced ? false : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: reduced ? 0 : 0.28, ease: EASE }}
          >
            {maxOn ? (
              <><b className="is-max">Max</b>The launch is on 14 March. Prince owns the customer email.</>
            ) : (
              <><b>Rachitaa</b>Max, when is the launch?</>
            )}
          </motion.p>
        </AnimatePresence>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ 11:00 answer with sources */

function AnswerScene({ reduced }: { reduced: boolean }) {
  const beat = useBeats([500, 1700], reduced);
  return (
    <Win place="Launch team" kind="General channel">
      <Msg who="Rachitaa" time="10:58"><p><span className="da-mention">@Max</span> who owns the customer email?</p></Msg>
      <AnimatePresence mode="wait" initial={false}>
        {beat === 1 && (
          <motion.div
            key="status"
            initial={reduced ? false : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, transition: { duration: 0.15 } }}
            transition={{ duration: 0.25, ease: EASE }}
          >
            <Msg who="Max" time="10:58">
              <p className="da-status-line"><span className="da-spin" />Working on it: reading recent messages…<span className="da-stop"><IconStop /> Stop</span></p>
            </Msg>
          </motion.div>
        )}
        {beat >= 2 && (
          <motion.div
            key="answer"
            initial={reduced ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.32, ease: EASE }}
          >
            <Msg who="Max" time="10:58">
              <p><b>Prince</b> owns the customer email, due <b>Thursday</b>. Karthi handed it to him in this channel on Monday <Src n={1} />, and the plan shows the same <Src n={2} />.</p>
              <div className="da-srcs">
                <Src n={1} label="Karthi’s post · Monday" />
                <Src n={2} label="Launch plan.xlsx · row 5" />
              </div>
              <div className="da-thumbs"><span><IconThumb /></span><span className="is-down"><IconThumb /></span></div>
            </Msg>
          </motion.div>
        )}
      </AnimatePresence>
    </Win>
  );
}

/* ------------------------------------------------------------------ 14:00 email you approve */

function EmailScene({ reduced }: { reduced: boolean }) {
  const beat = useBeats([450], reduced);
  const [sent, setSent] = useState(false);
  return (
    <div className="da-interactive">
      <Win place="Max" kind="1:1 chat">
        <Msg who="Karthi" time="13:59"><p><span className="da-mention">@Max</span> email Praga the new launch date</p></Msg>
        {beat >= 1 && (
          <Rise reduced={reduced}>
            <Msg who="Max" time="14:00">
              <div className="da-card da-mail">
                <div className="da-card-head"><IconMail /><b>Send this email?</b></div>
                <dl>
                  <dt>From</dt><dd>Karthi</dd>
                  <dt>To</dt><dd>Praga</dd>
                  <dt>Subject</dt><dd>Launch date: 14 March</dd>
                </dl>
                <div className="da-mail-body">
                  <p>Hi Praga, the launch is confirmed for 14 March. Could the final deck be ready the day before?</p>
                  <p>Thanks, Karthi</p>
                  <p className="da-quiet">Written with Max</p>
                </div>
                <AnimatePresence mode="wait" initial={false}>
                  {sent ? (
                    <motion.p
                      key="sent"
                      className="da-done"
                      initial={reduced ? false : { opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.25, ease: EASE }}
                    >
                      <IconCheck /> Handed to Outlook · approved by Karthi, 14:02
                    </motion.p>
                  ) : (
                    <motion.div key="ask" className="da-actions" exit={{ opacity: 0, transition: { duration: reduced ? 0 : 0.12 } }}>
                      <span className="da-btn da-btn-go is-live" onClick={() => setSent(true)}>Approve and send</span>
                      <span className="da-btn da-btn-quiet">Edit</span>
                      <span className="da-btn da-btn-quiet">Deny</span>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </Msg>
          </Rise>
        )}
      </Win>
      <div className="da-try">
        <button type="button" className="da-try-btn" onClick={() => setSent((v) => !v)} aria-pressed={sent}>
          {sent ? "Show the card again" : "Press Approve and send"}
        </button>
        <span className="da-try-note" aria-live="polite">
          {sent ? "Sent from Karthi’s mailbox, only after his click." : "Only Karthi can approve. Nothing leaves before that."}
        </span>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ 09:00 a kind reminder */

function NudgeScene({ reduced }: { reduced: boolean }) {
  const beat = useBeats([450], reduced);
  const [done, setDone] = useState(false);
  return (
    <div className="da-interactive">
      <Win place="Max" kind="Praga’s 1:1 chat">
        <Msg who="Praga" time="Yesterday"><p>Thanks for the brief!</p></Msg>
        {beat >= 1 && (
          <Rise reduced={reduced}>
            <Msg who="Max" time="09:00">
              <div className="da-card da-nudge">
                <p>You’re getting this because you own this task in a team plan. Just a friendly heads-up, no pressure.</p>
                <p className="da-task"><b>Final deck</b> (Launch plan) · due tomorrow</p>
                <AnimatePresence mode="wait" initial={false}>
                  {done ? (
                    <motion.p
                      key="done"
                      className="da-done"
                      initial={reduced ? false : { opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.25, ease: EASE }}
                    >
                      <IconCheck /> Done · the plan card shows it for the team
                    </motion.p>
                  ) : (
                    <motion.div key="ask" className="da-actions" exit={{ opacity: 0, transition: { duration: reduced ? 0 : 0.12 } }}>
                      <span className="da-btn da-btn-follow is-live" onClick={() => setDone(true)}>Done</span>
                      <span className="da-btn da-btn-quiet">New date</span>
                      <span className="da-btn da-btn-quiet">Blocked</span>
                      <span className="da-stop-these">Stop these</span>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </Msg>
          </Rise>
        )}
      </Win>
      <div className="da-try">
        <button type="button" className="da-try-btn" onClick={() => setDone((v) => !v)} aria-pressed={done}>
          {done ? "Show the reminder again" : "Press Done for Praga"}
        </button>
        <span className="da-try-note" aria-live="polite">
          {done ? "One click. Nobody else was told." : "Only Praga sees this. Nothing is posted in the channel."}
        </span>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ icons (one 2px stroke) */
const ic = { width: 16, height: 16, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, "aria-hidden": true };
function IconChat() { return <svg {...ic}><path d="M4 5h16v11H9l-5 4z" /></svg>; }
function IconCalendar() { return <svg {...ic}><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></svg>; }
function IconMail() { return <svg {...ic}><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M3 7l9 6 9-6" /></svg>; }
function IconCheck() { return <svg {...ic} width={14} height={14}><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>; }
function IconStop() { return <svg {...ic} width={12} height={12}><rect x="6" y="6" width="12" height="12" rx="2" /></svg>; }
function IconThumb() { return <svg {...ic} width={15} height={15}><path d="M7 11v9H4v-9zM7 11l4-8a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7" /></svg>; }
