// E3 parts (imported by path, not listed in ui/index.ts): the email approval card in each of its states (the summary
// card it follows is M6's, studio/ui/m6-summary.tsx; Prince's inbox is e3-inbox.tsx). Only the content: the clip
// draws the boxes (so one card can change height between states). Built from the approval-card kit; nothing here animates on its own: every changing
// value (markers, selection, caret, the cut collapsing) comes in as a number the clip computes from t.
//
// Truth (12-truth-sheet 1.5, 3.11-3.12; read in the code, read only):
// - max/teams/mail_cards.py email(): "⚠️ Send this email?" · "{asker} asked me to email {Prince, Karthi}. It goes out
//   in {asker}'s name, from their mailbox." · a note / warnings ("⚠️ …", colour Warning) · FactSet From / To / (Cc) /
//   Subject (addresses: names only, by rule) · the body + footer in an emphasis box · "Sources: 1. {title} ({place})
//   · …" · "Only {asker} can approve · open {until …} · only people inside the company" · Approve and send / Edit /
//   Deny. Edit (personal, editing): inputs To / Cc / Subject / "The email" (multiline) + "Max adds at the end: Written
//   with Max" · Check the new copy / Cancel. sending(): "Sending… approved by {name}, {at}" + To / Subject (names).
//   handed_over(): "✅ Handed to Outlook · approved by {name}, {at}" · To / Subject · the body (subtle, 3 lines at
//   most) · "Sent from {name}'s mailbox · a copy is in their Sent Items".
// - max/agent/mail_tools.py body_with_footer(): the body ends with the asker's name, then "— Written with Max" (footer
//   setting, limits.toml [mail] footer); an edit can't remove it. Sent as plain text (max/mail/outlook.py "Text").
// Prefix: e3-
import type { CSSProperties, ReactNode, Ref } from "react";
import { EASE, at, mix, sp } from "../kit";
import { Btn } from "./card";
import { AcActions, AcFacts, AcFoot, AcHead, AcHl, AcWhy } from "./approval-card";
import "./e3-email.css";

/** The marker colour (the kit's yellow), faded by `a`. */
export const e3Yellow = (a = 1) => `rgb(255 197 49 / ${0.6 * a})`;

/** The email (the draft is AI words; the card's frame texts are code texts). `step2` is split around the words
 *  Rachitaa removes: [before, the cut, after]. */
export interface E3Mail {
  asker: string; from: string; to: string; subject: string; expires: string; sources: string; approvedAt: string;
  intro: string; decided: string; next: string; step1: string; step2: [string, string, string];
  sign: [string, string]; footer: string;
}

/** Markers over the body's parts: sweeps 0..1 each, and one fade (1..0) for all of them. */
export interface BodyHl { dec?: number; s1?: number; s2?: number; fade?: number }

/** The email's text as the card shows it (body + footer, plain text lines). `cut` false = the words are gone. */
function BodyText({ m, cut = true, hl = {}, footer = true, decRef, stepsRef }: {
  m: E3Mail; cut?: boolean; hl?: BodyHl; footer?: boolean; decRef?: Ref<HTMLParagraphElement>; stepsRef?: Ref<HTMLParagraphElement>;
}) {
  const y = () => e3Yellow(hl.fade ?? 1);
  return (
    <>
      <p>{m.intro}</p>
      <p ref={decRef}><AcHl p={hl.dec ?? 0} color={y()}>{m.decided}</AcHl></p>
      <p ref={stepsRef}>
        {m.next}<br />
        <AcHl p={hl.s1 ?? 0} color={y()}>{m.step1}</AcHl><br />
        <AcHl p={hl.s2 ?? 0} color={y()}>{m.step2[0]}{cut && m.step2[1]}{m.step2[2]}</AcHl>
      </p>
      <p>{m.sign[0]}<br />{m.sign[1]}</p>
      {footer && <p>— {m.footer}</p>}
    </>
  );
}

/** The card's top: head and the "why" line (the same in every open view, so a swap between views keeps it still). */
function Top({ m }: { m: E3Mail }) {
  return (
    <>
      <AcHead icon="⚠️">Send this email?</AcHead>
      <AcWhy>{m.asker} asked me to email {m.to}. It goes out in {m.asker}'s name, from their mailbox.</AcWhy>
    </>
  );
}

/** The card's lower part: sources and the foot. */
function Feet({ m }: { m: E3Mail }) {
  return (
    <>
      <AcFoot>Sources: {m.sources}</AcFoot>
      <AcFoot style={{ marginTop: "3px" }}>Only {m.asker} can approve · open {m.expires} · only people inside the company</AcFoot>
    </>
  );
}

/** The open card, personal view (Rachitaa's: she asked, so she sees the buttons). `note` = the line after an Edit
 *  ("This is the new copy…"), `noteHl` marks `noteKey` inside it; `cut` false = the edited copy. */
export function E3Ask({ t, m, note, noteKey, noteHl = 0, noteFade = 1, cut = true, hl, approveAt, editAt, refs = {}, style }: {
  t: number; m: E3Mail; note?: string; noteKey?: string; noteHl?: number; noteFade?: number; cut?: boolean; hl?: BodyHl;
  approveAt?: number; editAt?: number; style?: CSSProperties;
  refs?: { box?: Ref<HTMLDivElement>; dec?: Ref<HTMLParagraphElement>; steps?: Ref<HTMLParagraphElement>; note?: Ref<HTMLParagraphElement>;
    approve?: Ref<HTMLSpanElement>; edit?: Ref<HTMLSpanElement>; feet?: Ref<HTMLDivElement>; acts?: Ref<HTMLDivElement> };
}) {
  let noteBody: ReactNode = note;
  if (note && noteKey && note.includes(noteKey)) {
    const [a, b] = note.split(noteKey);
    noteBody = <>{a}<AcHl p={noteHl} color={e3Yellow(noteFade)}>{noteKey}</AcHl>{b}</>;
  }
  return (
    <div className="ac-in e3-card" style={style}>
      <Top m={m} />
      {note && <p ref={refs.note} className="e3-warn"><span className="st-emoji">⚠️</span> {noteBody}</p>}
      <AcFacts rows={[["From", m.from], ["To", m.to], ["Subject", m.subject]]} />
      <div ref={refs.box} className="e3-box"><BodyText m={m} cut={cut} hl={hl} decRef={refs.dec} stepsRef={refs.steps} /></div>
      <div ref={refs.feet}><Feet m={m} /></div>
      <div ref={refs.acts}>
        <AcActions>
          <Btn t={t} at={approveAt} primary innerRef={refs.approve}>Approve and send</Btn>
          <Btn t={t} at={editAt} innerRef={refs.edit}>Edit</Btn>
          <Btn t={t}>Deny</Btn>
        </AcActions>
      </div>
    </div>
  );
}

/** One input as an Adaptive Card draws it: the label above, the field. */
function Field({ label, children, focus = 0, multi = false, innerRef }: {
  label: string; children?: ReactNode; focus?: number; multi?: boolean; innerRef?: Ref<HTMLDivElement>;
}) {
  return (
    <div className="e3-field">
      <p className="e3-flabel">{label}</p>
      <div ref={innerRef} className={`e3-input${multi ? " e3-input-multi" : ""}`}
        style={focus > 0 ? { boxShadow: `inset 0 0 0 ${mix(1, 2, focus)}px rgb(47 91 234 / ${mix(0, 1, focus)}), inset 0 0 0 1px var(--line)` } : undefined}>
        {children}
      </div>
    </div>
  );
}

/** The edit view (Edit pressed): To / Cc / Subject / "The email", the footer note, Check the new copy / Cancel.
 *  In "The email": `sel` 0..1 = the selection over the cut words (dragged from the left), `gone` 0..1 = the cut words
 *  collapse after Backspace (`cutW` = their measured width), `caret` = where the text caret shows ("start" before the
 *  drag, "end" after the cut, none while text is selected), `focus` 0..1 = the field's focus ring. */
export function E3Edit({ t, m, sel = 0, gone = 0, cutW = 0, caret, focus = 0, checkAt, refs = {}, style }: {
  t: number; m: E3Mail; sel?: number; gone?: number; cutW?: number; caret?: "start" | "end"; focus?: number; checkAt?: number;
  style?: CSSProperties;
  refs?: { cut?: Ref<HTMLSpanElement>; field?: Ref<HTMLDivElement>; check?: Ref<HTMLSpanElement> };
}) {
  const caretEl = <span className="e3-caret" />;
  const collapsing = gone > 0;
  return (
    <div className="ac-in e3-card" style={style}>
      <Top m={m} />
      <Field label="To">{m.to}</Field>
      <Field label="Cc" />
      <Field label="Subject">{m.subject}</Field>
      <Field label="The email" multi focus={focus} innerRef={refs.field}>
        <p>{m.intro}</p>
        <p>{m.decided}</p>
        <p>
          {m.next}<br />
          {m.step1}<br />
          {m.step2[0]}
          {caret === "start" && caretEl}
          {gone < 1 && (
            <span ref={refs.cut} className="e3-cut" style={collapsing ? { width: mix(cutW, 0, gone), opacity: 1 - Math.min(1, gone * 1.6) } : undefined}>
              <span className="e3-sel" style={{ backgroundSize: `${100 * sel}% 100%` }}>{m.step2[1]}</span>
            </span>
          )}
          {caret === "end" && caretEl}{m.step2[2]}
        </p>
        <p>{m.sign[0]}<br />{m.sign[1]}</p>
      </Field>
      <p className="e3-adds">Max adds at the end: {m.footer}</p>
      <Feet m={m} />
      <AcActions>
        <Btn t={t} at={checkAt} primary innerRef={refs.check}>Check the new copy</Btn>
        <Btn t={t}>Cancel</Btn>
      </AcActions>
    </div>
  );
}

/** After Approve, while Outlook takes it (mail_cards.py sending()). */
export function E3Sending({ m, style }: { m: E3Mail; style?: CSSProperties }) {
  return (
    <div className="ac-in e3-card" style={style}>
      <p className="e3-state">Sending… approved by {m.asker}, {m.approvedAt}</p>
      <AcFacts rows={[["To", m.to], ["Subject", m.subject]]} />
    </div>
  );
}

/** success.tick without the bounce (this clip keeps zero bounce): the green box grows from 0.6 on a no-bounce spring,
 *  then the check draws. Before `atMs` (or with no time) it is still. */
export function E3Tick({ t, atMs, size = 15 }: { t: number; atMs?: number; size?: number }) {
  const box = atMs === undefined ? 1 : sp(t, atMs, { vd: 0.22, bounce: 0 });
  const draw = atMs === undefined ? 1 : at(t, atMs + 110, 280, EASE.out);
  const a = atMs === undefined ? 1 : at(t, atMs, 90, EASE.out);
  return (
    <svg className="ac-tick" width={size} height={size} viewBox="0 0 16 16" aria-label="done" style={{ opacity: a }}>
      <g transform={`translate(8 8) scale(${mix(0.6, 1, box)}) translate(-8 -8)`}>
        <rect x="0.5" y="0.5" width="15" height="15" rx="3.6" fill="#1fa463" />
        <path d="M4.1 8.3 L6.9 11 L12 5.2" fill="none" stroke="#fff" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round"
          pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - draw} />
      </g>
    </svg>
  );
}

/** The record after Approve (mail_cards.py handed_over()). `groups` styles head / facts / text / foot (card.in
 *  stagger); the ✅ is drawn at `tickAt`. */
/** `hlSent` 0..1 marks the foot "Sent from {from}'s mailbox…" (the proof for "It comes from your mailbox"). */
export function E3Done({ t, m, tickAt, groups = [], hlSent = 0, style }: {
  t: number; m: E3Mail; tickAt?: number; groups?: (CSSProperties | undefined)[]; hlSent?: number; style?: CSSProperties;
}) {
  const text = [m.intro, m.decided, m.next, m.step1].join("\n");
  return (
    <div className="ac-in e3-card e3-done" style={style}>
      <div style={groups[0]}><AcHead icon={<E3Tick t={t} atMs={tickAt} size={15} />}>Handed to Outlook · approved by {m.asker}, {m.approvedAt}</AcHead></div>
      <div style={groups[1]}><AcFacts rows={[["To", m.to], ["Subject", m.subject]]} /></div>
      <p className="e3-done-txt" style={groups[2]}>{text}</p>
      <div style={groups[3]}><AcFoot><AcHl p={hlSent} color={e3Yellow(1)}>Sent from {m.from}'s mailbox</AcHl> · a copy is in their Sent Items</AcFoot></div>
    </div>
  );
}
