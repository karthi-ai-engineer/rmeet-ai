// Typing in the composer (research 13): 16 chars/s ±30 % (seeded), our own caret (solid while typing,
// then 530 ms on / off). Untyped characters are kept invisible so the line never reflows.
import { caretOn, typedCount } from "../kit";

export function Caret({ on = true }: { on?: boolean }) {
  return <span className="st-caret" style={{ opacity: on ? 1 : 0 }} />;
}

export function TypedText({ t, text, times, caret = true }: { t: number; text: string; times: number[]; caret?: boolean }) {
  const n = typedCount(t, times);
  const last = n > 0 ? times[n - 1] : -Infinity;
  return (
    <span style={{ whiteSpace: "pre" }}>
      {text.slice(0, n)}
      {caret && <Caret on={caretOn(t, last)} />}
      <span style={{ visibility: "hidden" }}>{text.slice(n)}</span>
    </span>
  );
}
