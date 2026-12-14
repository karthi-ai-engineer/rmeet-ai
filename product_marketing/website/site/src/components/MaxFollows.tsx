// "Max follows you": Max watches the visitor's pointer, waves when he first comes into view,
// dozes off after a quiet spell and wakes up as soon as the visitor moves again.
import { useEffect, useRef, useState } from "react";
import { MaxCharacter, type MaxState, type MoveKind } from "./MaxCharacter";

const IDLE_MS = 12000;    // how long without any movement before Max dozes off (default; a prop)

interface Props {
  /** Milliseconds without any movement before Max dozes off. */
  idleMs?: number;
  /** Max's size in px. */
  size?: number;
}

export default function MaxFollows({ idleMs = IDLE_MS, size = 280 }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<MaxState>("idle");
  const [move, setMove] = useState<{ kind: MoveKind; key: number } | undefined>();
  const [fine, setFine] = useState(false);     // a real mouse (not touch): only then he follows the pointer
  const [visible, setVisible] = useState(false);
  const waved = useRef(false);

  useEffect(() => {
    const mq = window.matchMedia("(hover: hover) and (pointer: fine)");
    const on = () => setFine(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  // Wave hello the first time Max comes into view.
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => {
      setVisible(e.isIntersecting);
      if (e.isIntersecting && !waved.current) {
        waved.current = true;
        window.setTimeout(() => setMove({ kind: "hello", key: Date.now() }), 400);
      }
    }, { threshold: 0.5 });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  // Doze off after a quiet spell; any pointer, key or scroll wakes him (the character plays its own wake-up).
  useEffect(() => {
    if (!visible) return;
    let timer = window.setTimeout(() => setState("sleepy"), idleMs);
    const wake = () => {
      window.clearTimeout(timer);
      setState((s) => (s === "sleepy" ? "idle" : s));
      timer = window.setTimeout(() => setState("sleepy"), idleMs);
    };
    const events = ["pointermove", "pointerdown", "keydown", "scroll"] as const;
    events.forEach((ev) => window.addEventListener(ev, wake, { passive: true }));
    return () => {
      window.clearTimeout(timer);
      events.forEach((ev) => window.removeEventListener(ev, wake));
    };
  }, [visible, idleMs]);

  const asleep = state === "sleepy";
  return (
    <div className="follow" ref={ref}>
      <div className="follow-stage">
        <MaxCharacter size={size} state={state} followCursor={fine} move={move} title="Max" />
      </div>
      <p className="follow-status" aria-live="polite">
        {asleep ? "Max dozed off. Move or tap to wake him." : fine ? "Move your mouse: Max keeps an eye on it. Click him to poke." : "Tap Max to poke him."}
      </p>
    </div>
  );
}
