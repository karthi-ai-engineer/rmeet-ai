// E3 parts (imported by path): Prince's inbox, the email as it lands. A plain mail app (no brand), as E4 draws one: a
// message list (the new email on top, selected) and the reading pane (E4's e4m- reading-pane styles, reused). The
// email is exactly what the card sent: plain text, signed with Rachitaa's name, then "— Written with Max"
// (max/agent/mail_tools.py body_with_footer(); max/mail/outlook.py sends contentType "Text"). Names only, no addresses.
// Pure in the values passed. Prefix: e3i-
import type { CSSProperties, Ref } from "react";
import { AcHl } from "./approval-card";
import { e3Yellow, type E3Mail } from "./e3-email";
import "./e4-mail.css";
import "./e3-inbox.css";

export interface InboxRow { from: string; subject: string; preview: string; when: string; unread?: boolean }

/** The message list. Row 0 is the open one (selected). */
export function E3List({ rows, style }: { rows: InboxRow[]; style?: CSSProperties }) {
  return (
    <div className="e3i-list" style={style}>
      <p className="e3i-list-h">Focused</p>
      {rows.map((r, i) => (
        <div key={r.subject} className={`e3i-row${i === 0 ? " on" : ""}${r.unread ? " unread" : ""}`}>
          <p className="e3i-row-top"><b>{r.from}</b><time>{r.when}</time></p>
          <p className="e3i-row-subj">{r.subject}</p>
          <p className="e3i-row-pre">{r.preview}</p>
        </div>
      ))}
    </div>
  );
}

/** The reading pane: subject, sender row, the email. `hlFrom` marks the sender's name, `hlFoot` the footer line. */
export function E3Read({ m, who, color, when, hlFrom = 0, hlFoot = 0, fromRef, footRef, style }: {
  m: E3Mail; who: string; color: string; when: string; hlFrom?: number; hlFoot?: number;
  fromRef?: Ref<HTMLElement>; footRef?: Ref<HTMLParagraphElement>; style?: CSSProperties;
}) {
  return (
    <div className="e4m e3i-read" style={style}>
      <h3 className="e4m-subj">{m.subject}</h3>
      <div className="e4m-from">
        <span className="cb-av" style={{ background: color }}>{who}</span>
        <div><b ref={fromRef}><AcHl p={hlFrom} color={e3Yellow(1)}>{m.from}</AcHl></b><small>To: {m.to}</small></div>
        <time>{when}</time>
      </div>
      <div className="e4m-body">
        <p>{m.intro}</p>
        <p>{m.decided}</p>
        <p>{m.next}<br />{m.step1}<br />{m.step2[0]}{m.step2[2]}</p>
        <p>{m.sign[0]}<br />{m.sign[1]}</p>
        <p ref={footRef} className="e3i-foot"><AcHl p={hlFoot} color={e3Yellow(1)}>— {m.footer}</AcHl></p>
      </div>
    </div>
  );
}
