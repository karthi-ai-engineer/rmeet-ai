// "Ask Max": a Teams-style chat with Max. The visitor clicks one of four sample questions and watches Max answer:
// a thinking moment, the answer revealed in small word groups, then numbered sources that open a short snippet.
// Two answers end in an approval card, because Max asks before anything is created or leaves the chat.
// Every answer is written by hand (sample team: Prince, Rachitaa, Praga, Karthi); nothing calls an AI.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { motion, AnimatePresence, useReducedMotion } from "motion/react";
import * as Popover from "@radix-ui/react-popover";
import { MaxCharacter } from "./MaxCharacter";

/* ------------------------------------------------------------------ content */

type Track = "answers" | "memory" | "follow" | "mail";
const TRACKS: Record<Track, string> = {
  answers: "Answers",
  memory: "Memory",
  follow: "Follow-through",
  mail: "Email & calendar",
};

type Source = { kind: "file" | "message"; name: string; where: string; quote: string };
type Card = "plan" | "email";
type QId = "launch" | "decided" | "plan" | "email";
type Question = {
  id: QId;
  ask: string;
  track: Track;
  status: string;      // the live status line while Max works
  answer: string;      // "\n" = new line; "[n]" = source n
  sources: Source[];
  card?: Card;
};

const LAUNCH_ROW: Source = {
  kind: "file", name: "Launch plan.xlsx", where: "Sheet “Dates”, row 4",
  quote: "Public launch · 14 March · Owner: Rachitaa",
};

const QUESTIONS: Question[] = [
  {
    id: "launch",
    ask: "When is the launch?",
    track: "answers",
    status: "Working on it: reading a file",
    answer: "The launch is on 14 March [1]. It moved from 7 March at Tuesday’s check-in, so the final deck is now due on Wednesday [2].",
    sources: [
      LAUNCH_ROW,
      {
        kind: "file", name: "Tuesday check-in notes.docx", where: "Page 1, “Decisions”",
        quote: "Launch moves to 14 March. Praga finishes the final deck by Wednesday.",
      },
    ],
  },
  {
    id: "decided",
    ask: "What did we decide last Tuesday?",
    track: "memory",
    status: "Working on it: searching the decisions",
    answer: "Two decisions from Tuesday, both in the decisions log:\n1. The launch moves from 7 March to 14 March [1].\n2. Praga owns the final deck, Prince owns the customer email [2].",
    sources: [
      {
        kind: "message", name: "#launch, Rachitaa", where: "Tuesday, 10:42",
        quote: "Agreed: we move the launch to 14 March.",
      },
      {
        kind: "message", name: "#launch, Prince", where: "Tuesday, 10:51 (same thread)",
        quote: "I’ll take the customer email. Praga has the final deck.",
      },
    ],
  },
  {
    id: "plan",
    ask: "Make a plan from this chat",
    track: "follow",
    status: "Working on it: reading recent messages",
    answer: "I found 3 tasks with owners and dates in this chat [1]. Nothing is created until you approve.",
    sources: [
      {
        kind: "message", name: "#launch thread", where: "14 messages, Tuesday to today",
        quote: "Praga: “I’ll have the final deck done by Wednesday.”",
      },
    ],
    card: "plan",
  },
  {
    id: "email",
    ask: "Draft an email to the sales team about the launch date",
    track: "mail",
    status: "Working on it: writing the email",
    answer: "Here is the email, written in your name with the date from the launch plan [1]. It goes only after you approve.",
    sources: [LAUNCH_ROW],
    card: "email",
  },
];
const byId = (id: QId) => QUESTIONS.find((q) => q.id === id)!;

const PLAN_TASKS = [
  { task: "Final deck", owner: "Praga", due: "Wednesday" },
  { task: "Customer email", owner: "Prince", due: "12 March" },
  { task: "Launch checklist", owner: "Rachitaa", due: "13 March" },
];
const EMAIL_SUBJECT = "Launch date: 14 March";
const EMAIL_BODY =
  "Hi all,\n\nThe launch is now on 14 March (it moved from 7 March). The final deck follows on Wednesday, so you have it before your customer calls.\n\nThanks";

/* ------------------------------------------------------------------ answer text: lines of words */

type Word = { text: string; cite?: number };
type Line = Word[];

function parse(answer: string): Line[] {
  return answer.split("\n").map((line) =>
    line.split(" ").flatMap((w): Word[] => {
      const m = w.match(/^\[(\d)\](.*)$/);
      return m ? [{ text: m[2], cite: Number(m[1]) }] : [{ text: w }];
    }),
  );
}
const wordCount = (lines: Line[]) => lines.reduce((n, l) => n + l.length, 0);
const plain = (answer: string) => answer.replace(/\s?\[(\d)\]/g, " (source $1)").replace(/\n/g, " ");

const GROUP = 3;              // words per reveal step
const THINK_MS = 900;
const REVEAL_MS = 1000;       // whole answer

/* ------------------------------------------------------------------ state */

type Phase = "thinking" | "revealing" | "done";
type Action = "pending" | "editing" | "approved" | "denied";
type Msg =
  | { id: number; kind: "user"; q: QId }
  | { id: number; kind: "max"; q: QId; phase: Phase; shown: number; action: Action; body: string };

export default function AskMax() {
  const reducedPref = useReducedMotion();
  const reduced = reducedPref ?? false;
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [said, setSaid] = useState("");          // text for the polite live region
  const logRef = useRef<HTMLDivElement>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const nextId = useRef(1);

  const active = msgs.find((m): m is Extract<Msg, { kind: "max" }> => m.kind === "max" && m.phase !== "done");
  const asked = new Set(msgs.filter((m) => m.kind === "user").map((m) => m.q));
  const busy = !!active;

  const update = (id: number, patch: Partial<Extract<Msg, { kind: "max" }>>) =>
    setMsgs((all) => all.map((m) => (m.id === id && m.kind === "max" ? { ...m, ...patch } : m)));

  function ask(q: Question) {
    if (busy || asked.has(q.id)) return;
    const total = wordCount(parse(q.answer));
    const u: Msg = { id: nextId.current++, kind: "user", q: q.id };
    const instant = reduced;
    const m: Msg = {
      id: nextId.current++, kind: "max", q: q.id,
      phase: instant ? "done" : "thinking", shown: instant ? total : 0,
      action: "pending", body: EMAIL_BODY,
    };
    setMsgs((all) => [...all, u, m]);
    setSaid(instant ? announce(q) : "Max is thinking.");
  }

  // Drive the active answer: thinking → revealing word groups → done.
  useEffect(() => {
    if (!active) return;
    const q = byId(active.q);
    const total = wordCount(parse(q.answer));
    if (active.phase === "thinking") {
      const t = window.setTimeout(() => update(active.id, { phase: "revealing", shown: 0 }), THINK_MS);
      return () => window.clearTimeout(t);
    }
    const steps = Math.ceil(total / GROUP);
    const every = Math.max(40, Math.round(REVEAL_MS / steps));
    const t = window.setTimeout(() => {
      const shown = Math.min(total, active.shown + GROUP);
      if (shown >= total) {
        update(active.id, { shown, phase: "done" });
        setSaid(announce(q));
      } else update(active.id, { shown });
    }, every);
    return () => window.clearTimeout(t);
  }, [active?.id, active?.phase, active?.shown]); // eslint-disable-line react-hooks/exhaustive-deps

  // Keep the newest exchange in view, inside the chat only (never scroll the page): follow the answer down, but
  // keep the visitor's own question in sight while the answer comes in.
  function follow(smooth: boolean) {
    const el = logRef.current;
    if (!el) return;
    const rows = el.querySelectorAll<HTMLElement>(".am-row-user");
    const q = rows[rows.length - 1];
    const bottom = el.scrollHeight - el.clientHeight;
    // An approval card needs its buttons in view; otherwise keep the question on top.
    const last = msgs[msgs.length - 1];
    const cardShown = last?.kind === "max" && last.phase === "done" && !!byId(last.q).card;
    const top = q && !cardShown ? Math.min(bottom, q.offsetTop - 14) : bottom;
    el.scrollTo({ top, behavior: smooth && !reduced ? "smooth" : "auto" });
  }
  const lastKey = msgs.map((m) => (m.kind === "max" ? `${m.id}${m.phase}${m.action}` : m.id)).join("|");
  useEffect(() => {
    if (msgs.length === 0) return;
    // let the entering card lay out first
    const t = window.setTimeout(() => follow(true), 40);
    return () => window.clearTimeout(t);
  }, [lastKey]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (active?.phase === "revealing") follow(false);
  }, [active?.shown]); // eslint-disable-line react-hooks/exhaustive-deps

  function act(m: Extract<Msg, { kind: "max" }>, action: Action, body?: string) {
    update(m.id, body === undefined ? { action } : { action, body });
    const card = byId(m.q).card;
    if (action === "approved") setSaid(card === "plan" ? "Plan created. Each owner gets a private card to confirm their date." : "Email sent in your name to the sales team.");
    if (action === "denied") setSaid(card === "plan" ? "Denied. No plan was created." : "Denied. Nothing was sent.");
  }

  function reset() {
    if (msgs.length === 0) return;
    setMsgs([]);
    setSaid("Conversation cleared. Pick a question to start again.");
    logRef.current?.scrollTo({ top: 0 });
    // The inline Start over button disappears with the reset: hand focus to the first question.
    if (allAsked) window.requestAnimationFrame(() => rootRef.current?.querySelector<HTMLButtonElement>(".am-chip")?.focus());
  }

  const allAsked = asked.size === QUESTIONS.length && !busy;

  return (
    <div className="am" ref={rootRef}>
      <div className="am-window">
        <header className="am-head">
          <span className="am-head-avatar" aria-hidden="true"><MaxCharacter size={36} still title="Max" /></span>
          <div className="am-head-text">
            <strong>Max</strong>
            <span>AI teammate · Launch team</span>
          </div>
          <nav className="am-tabs" aria-label="Chat views">
            <span className="am-tab is-on" aria-current="page">Chat</span>
          </nav>
          {!allAsked && (
            <button type="button" className="am-reset" onClick={reset} aria-disabled={msgs.length === 0}>
              <IconRestart /> Start over
            </button>
          )}
        </header>

        <div className="am-log" ref={logRef} tabIndex={0} role="region" aria-label="Conversation with Max">
          <MaxRow track={null}>
            <div className="am-bubble">
              <p>Hi, I’m Max, this team’s AI teammate. Pick a question below. I answer with sources you can open, and I ask before anything is created or leaves this chat.</p>
            </div>
          </MaxRow>

          {msgs.map((m) =>
            m.kind === "user" ? (
              <motion.div
                key={m.id}
                className="am-row am-row-user"
                initial={reduced ? false : { opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
              >
                <div className="am-user">
                  <span className="am-who">You</span>
                  <p className="am-bubble am-bubble-user">{byId(m.q).ask}</p>
                </div>
              </motion.div>
            ) : (
              <MaxAnswer key={m.id} m={m} reduced={reduced} onAct={act} />
            ),
          )}
        </div>

        <div className="am-ask">
          <div className="am-ask-top">
            <h3 id="am-ask-label">{allAsked ? "That’s all four. Start over to see them again." : "Ask Max"}</h3>
            {allAsked && (
              <button type="button" className="am-reset am-reset-inline" onClick={reset}>
                <IconRestart /> Start over
              </button>
            )}
          </div>
          <ul className="am-chips" aria-labelledby="am-ask-label">
            {QUESTIONS.map((q) => {
              const used = asked.has(q.id);
              const off = used || busy;
              return (
                <li key={q.id}>
                  <button
                    type="button"
                    className={"am-chip" + (used ? " is-used" : "")}
                    data-track={q.track}
                    aria-disabled={off}
                    onClick={() => ask(q)}
                  >
                    <span className="am-chip-dot" aria-hidden="true" />
                    <span className="am-chip-text">{q.ask}</span>
                    {used && (
                      <span className="am-chip-used">
                        <IconCheck /> <span>Asked</span>
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      </div>

      <p className="am-note">Sample answers, written to show how Max works.</p>
      <div className="sr-only" aria-live="polite" aria-atomic="true">{said}</div>
    </div>
  );
}

function announce(q: Question) {
  const card = q.card === "plan" ? " Approval needed: create this plan? Approve or Deny."
    : q.card === "email" ? " Approval needed: send this email? Approve and send, Edit or Deny." : "";
  return `Max: ${plain(q.answer)}${card}`;
}

/* ------------------------------------------------------------------ Max's messages */

function MaxRow({ track, children }: { track: Track | null; children: ReactNode }) {
  return (
    <div className="am-row am-row-max">
      <span className="am-avatar" aria-hidden="true"><MaxCharacter size={32} still title="Max" /></span>
      <div className="am-max">
        <div className="am-meta">
          <span className="am-who">Max</span>
          {track && <span className="am-track" data-track={track}>{TRACKS[track]}</span>}
        </div>
        {children}
      </div>
    </div>
  );
}

const EASE = [0.16, 1, 0.3, 1] as const;

function MaxAnswer({ m, reduced, onAct }: {
  m: Extract<Msg, { kind: "max" }>;
  reduced: boolean;
  onAct: (m: Extract<Msg, { kind: "max" }>, a: Action, body?: string) => void;
}) {
  const q = byId(m.q);
  const lines = parse(q.answer);
  const done = m.phase === "done";

  if (m.phase === "thinking") {
    return (
      <motion.div
        className="am-row am-row-max am-thinking"
        initial={reduced ? false : { opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: EASE }}
      >
        <span className="am-think-max" aria-hidden="true"><MaxCharacter size={56} state="thinking" interactive={false} /></span>
        <div className="am-think-bubble">
          <span className="am-dots" aria-hidden="true"><i /><i /><i /></span>
          <span className="am-status">{q.status}…</span>
        </div>
      </motion.div>
    );
  }

  let i = 0;
  return (
    <MaxRow track={q.track}>
      <div className="am-bubble">
        {lines.map((line, li) => (
          <p key={li} className={li > 0 ? "am-line" : undefined}>
            {line.map((w, wi) => {
              const on = i++ < m.shown;
              return (
                <span key={wi} className={"am-w" + (on ? " on" : "")}>
                  {w.cite ? (
                    <span className="am-cite"><span className="sr-only">source </span>{w.cite}</span>
                  ) : null}
                  {w.text}
                  {wi < line.length - 1 ? " " : ""}
                </span>
              );
            })}
          </p>
        ))}

        <AnimatePresence>
          {done && (
            <motion.ul
              className="am-sources"
              aria-label="Sources"
              initial={reduced ? false : { opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: EASE }}
            >
              {q.sources.map((s, si) => (
                <li key={si}><SourceChip n={si + 1} s={s} /></li>
              ))}
            </motion.ul>
          )}
        </AnimatePresence>
      </div>

      {done && q.card && (
        <motion.div
          initial={reduced ? false : { opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, ease: EASE, delay: reduced ? 0 : 0.12 }}
        >
          {q.card === "plan" ? <PlanCard m={m} onAct={onAct} /> : <EmailCard m={m} onAct={onAct} />}
        </motion.div>
      )}
    </MaxRow>
  );
}

function SourceChip({ n, s }: { n: number; s: Source }) {
  return (
    <Popover.Root>
      <Popover.Trigger className="am-src" aria-label={`Source ${n}: ${s.name}, ${s.where}`}>
        <span className="am-src-n" aria-hidden="true">{n}</span>
        {s.kind === "file" ? <IconFile /> : <IconMessage />}
        <span className="am-src-name">{s.name}</span>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content className="am-pop" side="top" align="start" sideOffset={8} collisionPadding={12}>
          <div className="am-pop-head">
            {s.kind === "file" ? <IconFile /> : <IconMessage />}
            <strong>{s.name}</strong>
          </div>
          <p className="am-pop-where">{s.where}</p>
          <blockquote className="am-pop-quote">{s.quote}</blockquote>
          <p className="am-pop-foot">In Teams, this opens the exact {s.kind === "file" ? "spot in the file" : "message"}.</p>
          <Popover.Close className="am-pop-close" aria-label="Close source"><IconX /></Popover.Close>
          <Popover.Arrow className="am-pop-arrow" width={14} height={7} />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

/* ------------------------------------------------------------------ approval cards */

function Outcome({ ok, children }: { ok: boolean; children: ReactNode }) {
  const ref = useRef<HTMLParagraphElement>(null);
  // The buttons that were clicked are gone: keep keyboard focus on the result.
  useEffect(() => { ref.current?.focus({ preventScroll: true }); }, []);
  return (
    <p className={"am-outcome" + (ok ? " is-ok" : "")} ref={ref} tabIndex={-1}>
      {ok ? <IconCheck /> : <IconX />} {children}
    </p>
  );
}

function PlanCard({ m, onAct }: { m: Extract<Msg, { kind: "max" }>; onAct: (m: Extract<Msg, { kind: "max" }>, a: Action) => void }) {
  const approved = m.action === "approved";
  return (
    <section className={"am-card" + (m.action === "denied" ? " is-denied" : "")} aria-label={approved ? "Launch plan" : "Approval: create this plan?"}>
      <div className="am-card-head">
        <IconList />
        <h4>{approved ? "Launch plan · 14 March" : "Create this plan?"}</h4>
      </div>
      <ul className="am-tasks">
        {PLAN_TASKS.map((t) => (
          <li key={t.task}>
            <span className="am-task">{t.task}</span>
            <span className="am-owner">{t.owner}</span>
            <span className="am-due">{t.due}</span>
            {approved && <span className="am-pill">Not confirmed</span>}
          </li>
        ))}
      </ul>
      {m.action === "pending" && (
        <>
          <p className="am-card-note">Each owner gets a private card to confirm their date.</p>
          <div className="am-card-actions">
            <button type="button" className="am-btn am-btn-ink" onClick={() => onAct(m, "approved")}>Approve</button>
            <button type="button" className="am-btn am-btn-line" onClick={() => onAct(m, "denied")}>Deny</button>
          </div>
        </>
      )}
      {approved && <Outcome ok>Plan created. Praga, Prince and Rachitaa each get a private card to confirm.</Outcome>}
      {m.action === "denied" && <Outcome ok={false}>Denied. No plan was created.</Outcome>}
    </section>
  );
}

function EmailCard({ m, onAct }: { m: Extract<Msg, { kind: "max" }>; onAct: (m: Extract<Msg, { kind: "max" }>, a: Action, body?: string) => void }) {
  const [draft, setDraft] = useState(m.body);
  const taRef = useRef<HTMLTextAreaElement>(null);
  const editing = m.action === "editing";
  const open = m.action === "pending" || editing;
  useEffect(() => {
    const ta = taRef.current;
    if (!editing || !ta) return;
    ta.focus();
    ta.setSelectionRange(ta.value.length, ta.value.length);   // type at the end of the email
  }, [editing]);
  return (
    <section className={"am-card" + (m.action === "denied" ? " is-denied" : "")} aria-label="Approval: send this email?">
      <div className="am-card-head">
        <IconMail />
        <h4>{m.action === "approved" ? "Email sent" : "Send this email?"}</h4>
      </div>
      <dl className="am-mail-meta">
        <div><dt>From</dt><dd>You</dd></div>
        <div><dt>To</dt><dd>Sales team <span className="am-inside">inside the company</span></dd></div>
        <div><dt>Subject</dt><dd>{EMAIL_SUBJECT}</dd></div>
      </dl>
      {editing ? (
        <label className="am-mail-edit">
          <span className="sr-only">Email text</span>
          <textarea ref={taRef} value={draft} onChange={(e) => setDraft(e.target.value)} rows={7} />
        </label>
      ) : (
        <div className="am-mail-body">{m.body.split("\n").map((l, i) => (l ? <p key={i}>{l}</p> : <br key={i} />))}</div>
      )}
      {open && (
        <div className="am-card-actions">
          <button type="button" className="am-btn am-btn-ink" onClick={() => onAct(m, "approved", editing ? draft : undefined)}>
            Approve and send
          </button>
          {!editing && <button type="button" className="am-btn am-btn-line" onClick={() => onAct(m, "editing")}>Edit</button>}
          <button type="button" className="am-btn am-btn-line" onClick={() => onAct(m, "denied")}>Deny</button>
        </div>
      )}
      {m.action === "approved" && <Outcome ok>Sent in your name to the sales team.</Outcome>}
      {m.action === "denied" && <Outcome ok={false}>Denied. Nothing was sent.</Outcome>}
    </section>
  );
}

/* ------------------------------------------------------------------ icons (2px stroke) */

const svg = { width: 16, height: 16, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true } as const;
const IconFile = () => <svg {...svg}><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5" /></svg>;
const IconMessage = () => <svg {...svg}><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1.1-4.4A8 8 0 1 1 21 12z" /></svg>;
const IconCheck = () => <svg {...svg}><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>;
const IconX = () => <svg {...svg}><path d="M6 6l12 12M18 6L6 18" /></svg>;
const IconRestart = () => <svg {...svg}><path d="M4 12a8 8 0 1 0 2.4-5.7" /><path d="M4 4v5h5" /></svg>;
const IconList = () => <svg {...svg}><path d="M9 6h11M9 12h11M9 18h11" /><path d="M4 6h.01M4 12h.01M4 18h.01" /></svg>;
const IconMail = () => <svg {...svg}><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M3.5 6.5L12 13l8.5-6.5" /></svg>;
