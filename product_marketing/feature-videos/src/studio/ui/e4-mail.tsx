// E4 parts (imported by path, not listed in ui/index.ts): the email as Rachitaa's mail app shows it (a reading pane:
// subject, sender, body), with the hidden line drawn as OUR annotation (a dashed red box and a tag, never app UI), and
// Max's citation popover for an email (a copy of popover.tsx with a marker behind one chip). Pure in the values passed.
//
// Truth (12-truth-sheet 1.1; max/agent/mail_tools.py read_my_mail, max/teams/answer.py): an email source has the title
// "Email: {subject}", the quote = the email's visible text (whitespace collapsed, ≤ 160), the chips "your mailbox" and
// the day "%a %d %b %Y", and Open (the email's own link). The hidden line is dropped before Max reads the email
// (max/mail/text.py html_to_text; tests/unit/test_mail_cards.py "hidden text never reached the model").
import type { CSSProperties, Ref } from "react";
import { mix } from "../kit";
import { Btn } from "./card";
import "./e4-mail.css";

export interface Mail {
  subject: string; from: string; initial: string; color: string; to: string; when: string;
  body: string[]; sign: string[]; hidden: string;
}

/** Red of the hidden-line annotation, and the quiet ink it turns into once struck. */
const RED = [180, 35, 63];
const QUIET = [91, 95, 107];
const rgb = (a: number[], b: number[], p: number) => `rgb(${a.map((v, i) => Math.round(mix(v, b[i], p))).join(" ")})`;

/** The email's reading pane. `reveal` 0..1 = the sweep that uncovers the hidden line (a scan line runs along its
 *  front); `tagIn` = the "Hidden line" tag; `strike` 0..1 = the line drawn through it; `swap` = the tag becomes
 *  "Never reaches Max". The hidden box always takes its space, so nothing reflows. */
export function MailPane({ m, reveal = 0, tagIn = 0, strike = 0, swap = 0, hidRef, style }: {
  m: Mail; reveal?: number; tagIn?: number; strike?: number; swap?: number; hidRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  const glow = reveal * (1 - 0.7 * strike);
  return (
    <div className="e4m" style={style}>
      <h3 className="e4m-subj">{m.subject}</h3>
      <div className="e4m-from">
        <span className="cb-av" style={{ background: m.color }}>{m.initial}</span>
        <div><b>{m.from}</b><small>{m.to}</small></div>
        <time>{m.when}</time>
      </div>
      <div className="e4m-body">
        {m.body.map((p) => <p key={p}>{p}</p>)}
        <p>{m.sign.map((s, i) => <span key={s}>{i > 0 && <br />}{s}</span>)}</p>
      </div>
      <div ref={hidRef} className="e4m-hidwrap">
        {reveal > 0 && (
          <>
            <div className="e4m-hid" style={{
              clipPath: reveal < 1 ? `inset(-30px ${(1 - reveal) * 100}% -30px -30px)` : undefined,
              background: `rgb(196 49 75 / ${mix(0.08, 0.035, strike)})`,
              boxShadow: `inset 0 0 0 1.5px rgb(196 49 75 / ${mix(0.55, 0.3, strike)}), 0 0 0 4px rgb(196 49 75 / ${0.1 * glow}), 0 6px 22px -6px rgb(196 49 75 / ${0.45 * glow})`,
            }}>
              <span className="e4m-hidtxt" style={{
                color: rgb(RED, QUIET, strike),
                backgroundSize: `${strike * 100}% 2px`,
              }}>{m.hidden}</span>
            </div>
            {reveal < 1 && <span className="e4m-scan" style={{ left: `${reveal * 100}%`, opacity: Math.sin(Math.PI * reveal) }} />}
          </>
        )}
        {tagIn > 0 && swap < 1 && (
          <span className="e4m-tag e4m-tag-red" style={{ opacity: tagIn * (1 - swap), transform: `translateY(${4 * (1 - tagIn)}px)` }}>Hidden line</span>
        )}
        {swap > 0 && (
          <span className="e4m-tag e4m-tag-ink" style={{ opacity: swap, transform: `translateY(${4 * (1 - swap)}px)` }}>Never reaches Max</span>
        )}
      </div>
    </div>
  );
}

export interface MailSource { n: number; icon: string; title: string; quote: string; chips: string[]; open: boolean }

/** Max's citation popover for an email (popover.tsx's layout and classes) with a marker that sweeps in behind the
 *  first chip ("your mailbox") at `chipHl` 0..1. */
export function MailPopover({ t, src, chipHl = 0, innerRef, style }: {
  t: number; src: MailSource; chipHl?: number; innerRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  return (
    <div ref={innerRef} className="st-pop" role="dialog" aria-label={`Source ${src.n}`} style={style}>
      <div className="st-pop-head">
        <span className="st-cite st-cite-big">{src.n}</span>
        <span className="st-pop-ico st-emoji" aria-hidden="true">{src.icon}</span>
        <b>{src.title}</b>
      </div>
      <blockquote>“{src.quote}”</blockquote>
      <div className="st-pop-foot">
        {src.chips.slice(0, 3).map((c, i) => (
          <span key={c} className="st-chip e4p-chip">
            {i === 0 && chipHl > 0 && <span className="e4p-hl" style={{ transform: `scaleX(${chipHl})` }} />}
            <span className="e4p-chip-t">{c.length > 28 ? `${c.slice(0, 27)}…` : c}</span>
          </span>
        ))}
        {src.open && <span className="st-open"><Btn t={t} primary>Open</Btn></span>}
      </div>
    </div>
  );
}
