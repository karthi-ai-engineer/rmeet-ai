// "Get Max" form: name, work email, company, optional note, plus a hidden honeypot field for bots.
// Fields are checked when you leave them (not on every key); once a field shows an error it re-checks as you type so
// the error clears as soon as it is fixed. On submit: the first error gets focus. A second press while sending does
// nothing. Success shows an inline "Thanks" card; a failed send shows the reason and a Try again button.
import { useId, useRef, useState, type FormEvent } from "react";
import { MaxCharacter } from "../MaxCharacter";
import { SendButton } from "./SendButton";
import { AlertIcon, RetryIcon } from "./Icons";

export interface WaitlistData {
  name: string;
  email: string;
  company: string;
  note: string;
}

/**
 * Sends one waitlist entry to our own Vercel Function (api/waitlist.ts), which emails it to Karthi through Resend
 * (decided 14 Dec 2026). In development (`astro dev`, where /api does not run) it only waits ~1.2 s and stores nothing;
 * there the email fail@example.com makes it fail so the error state can be checked.
 */
export async function sendWaitlist(data: WaitlistData): Promise<void> {
  if (import.meta.env.DEV) {
    await new Promise((r) => setTimeout(r, 1200));
    if (data.email.trim().toLowerCase() === "fail@example.com") throw new Error("The server did not answer.");
    return;
  }
  let res: Response;
  try {
    res = await fetch("/api/waitlist", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(data),
    });
  } catch {
    throw new Error("We couldn't reach our server. Check your connection and try again.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}) as { error?: string });
    throw new Error((body as { error?: string }).error || "We couldn't send your details. Please try again.");
  }
}

type Field = "name" | "email" | "company";
type Errors = Partial<Record<Field, string>>;
type Phase = "editing" | "sending" | "sent" | "failed";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function check(field: Field, v: string): string | undefined {
  const value = v.trim();
  if (field === "name") return value ? undefined : "Please enter your name.";
  if (field === "company") return value ? undefined : "Please enter your company.";
  if (!value) return "Please enter your work email.";
  if (!EMAIL_RE.test(value)) return "This email looks incomplete, for example name@company.com.";
  return undefined;
}

const FIELDS: { id: Field; label: string; type: string; autoComplete: string }[] = [
  { id: "name", label: "Name", type: "text", autoComplete: "name" },
  { id: "email", label: "Work email", type: "email", autoComplete: "email" },
  { id: "company", label: "Company", type: "text", autoComplete: "organization" },
];

export default function WaitlistForm() {
  const uid = useId();
  const [values, setValues] = useState<WaitlistData>({ name: "", email: "", company: "", note: "" });
  const [errors, setErrors] = useState<Errors>({});
  const [phase, setPhase] = useState<Phase>("editing");
  const [failure, setFailure] = useState("");
  const busy = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);
  const honeypot = useRef<HTMLInputElement>(null);
  const thanksRef = useRef<HTMLHeadingElement>(null);
  const failRef = useRef<HTMLParagraphElement>(null);

  const idFor = (f: string) => `${uid}-${f}`;

  const setField = (f: keyof WaitlistData, v: string) => {
    setValues((s) => ({ ...s, [f]: v }));
    if (f !== "note" && errors[f as Field]) setErrors((e) => ({ ...e, [f]: check(f as Field, v) }));
  };

  // Pressing the send button blurs the field first. If that blur showed an error, the button would move down
  // under the pointer and the click would be lost, so a blur caused by pressing it skips the check (submit checks all).
  const pressingSend = useRef(false);
  const holdSend = () => {
    pressingSend.current = true;
    const release = () => setTimeout(() => { pressingSend.current = false; }, 0);
    window.addEventListener("pointerup", release, { once: true });
    window.addEventListener("pointercancel", release, { once: true });
  };

  const blur = (f: Field) => {
    if (pressingSend.current) return;
    setErrors((e) => ({ ...e, [f]: check(f, values[f]) }));
  };

  const submit = async (e?: FormEvent) => {
    e?.preventDefault();
    if (busy.current) return;                          // double submit: ignored
    const next: Errors = {};
    for (const f of FIELDS) next[f.id] = check(f.id, values[f.id]);
    setErrors(next);
    const first = FIELDS.find((f) => next[f.id]);
    if (first) {
      formRef.current?.querySelector<HTMLInputElement>(`#${CSS.escape(idFor(first.id))}`)?.focus();
      return;
    }
    busy.current = true;
    setPhase("sending");
    try {
      if (!honeypot.current?.value) await sendWaitlist(values);   // a bot filled the hidden field: pretend it worked
      setPhase("sent");
      requestAnimationFrame(() => thanksRef.current?.focus());
    } catch (err) {
      const why = err instanceof Error && err.message ? err.message : "We couldn't send your details. Please try again.";
      setFailure(`${why} Nothing was saved.`);
      setPhase("failed");
      requestAnimationFrame(() => failRef.current?.focus());
    } finally {
      busy.current = false;
    }
  };

  const sending = phase === "sending";

  return (
    <div className="kit-form-wrap">
      <div role="status" aria-live="polite" className="kit-form-status">
        {phase === "sent" && (
          <div className="kit-thanks">
            <MaxCharacter state="happy" size={96} interactive={false} title="Max, happy" />
            <div>
              <h3 ref={thanksRef} tabIndex={-1}>Thanks, we'll be in touch</h3>
              <p>Max is looking forward to meeting {values.company.trim() || "your team"}.</p>
            </div>
          </div>
        )}
      </div>

      {phase !== "sent" && (
        <form ref={formRef} className="kit-form" noValidate onSubmit={submit} aria-labelledby={`${uid}-title`}>
          <h3 id={`${uid}-title`} className="kit-form-title">Get Max for your team</h3>
          <p className="kit-form-lead">Leave your details and we'll get in touch. Fields marked optional can stay empty.</p>

          {FIELDS.map((f) => {
            const err = errors[f.id];
            return (
              <div key={f.id} className="kit-field" data-invalid={err ? "true" : undefined}>
                <label htmlFor={idFor(f.id)}>{f.label}</label>
                <input
                  id={idFor(f.id)}
                  name={f.id}
                  type={f.type}
                  autoComplete={f.autoComplete}
                  spellCheck={f.id === "email" ? false : undefined}
                  value={values[f.id]}
                  onChange={(e) => setField(f.id, e.target.value)}
                  onBlur={() => blur(f.id)}
                  aria-invalid={err ? true : undefined}
                  aria-describedby={err ? idFor(`${f.id}-err`) : undefined}
                  required
                />
                {err && (
                  <p className="kit-field-error" id={idFor(`${f.id}-err`)}>
                    <AlertIcon size={16} />{err}
                  </p>
                )}
              </div>
            );
          })}

          <div className="kit-field">
            <label htmlFor={idFor("note")}>Anything we should know? <span className="kit-optional">(optional)</span></label>
            <textarea id={idFor("note")} name="note" rows={3} value={values.note}
              onChange={(e) => setField("note", e.target.value)} />
          </div>

          {/* Honeypot: hidden from people and screen readers; bots tend to fill every field. */}
          <div className="kit-hp" aria-hidden="true">
            <label htmlFor={idFor("website")}>Website</label>
            <input ref={honeypot} id={idFor("website")} name="website" type="text" tabIndex={-1} autoComplete="off" />
          </div>

          {phase === "failed" && (
            <div className="kit-form-fail" role="alert" onPointerDown={holdSend}>
              <p ref={failRef} tabIndex={-1}><AlertIcon size={18} />{failure}</p>
              <button type="button" className="btn btn-outline kit-btn kit-retry" onClick={() => submit()}>
                <RetryIcon size={18} /> Try again
              </button>
            </div>
          )}

          <div className="kit-form-actions" onPointerDown={holdSend}>
            <SendButton type="submit" loading={sending} loadingLabel="Sending…">Join the list</SendButton>
            <p className="kit-form-small">We use your details only to contact you about Max.</p>
          </div>
        </form>
      )}
    </div>
  );
}
