// Topic chips over the playlist: a click scrolls the list to that topic (nothing plays). The pill slides to the
// chosen chip, and to the new topic when the chain moves on. Phones: one sideways row (the page's only one).
import { useEffect, useRef } from "react";
import { LayoutGroup, motion } from "motion/react";
import { FAMILIES } from "../capabilities/data";
import { GROUPS, toneVars, type GroupId } from "./data";
import { SPRING_PILL } from "./motion";

const SHORT = new Map<string, string>([["start", "Start here"], ...FAMILIES.map((f) => [f.tone, f.chip] as [string, string])]);

export default function TrackJump({ active, onJump, phone }: { active: GroupId; onJump(g: GroupId): void; phone: boolean }) {
  const rowRef = useRef<HTMLDivElement>(null);

  // phones: keep the chosen chip in view inside the sideways row (never scrolls the page)
  useEffect(() => {
    const row = rowRef.current;
    if (!phone || !row) return;
    const chip = row.querySelector<HTMLElement>(`[data-g="${active}"]`);
    if (!chip) return;
    const left = chip.offsetLeft - 16, right = chip.offsetLeft + chip.offsetWidth + 16;
    if (left < row.scrollLeft) row.scrollTo({ left, behavior: "smooth" });
    else if (right > row.scrollLeft + row.clientWidth) row.scrollTo({ left: right - row.clientWidth, behavior: "smooth" });
  }, [active, phone]);

  return (
    <nav className="wl-jump" aria-label="Jump to a topic in the list">
      <div className="wl-jump-row" ref={rowRef}>
        <LayoutGroup id="wl-jump">
          {GROUPS.map((g) => {
            const on = g.id === active;
            return (
              <button
                key={g.id}
                type="button"
                className="wl-chip"
                data-g={g.id}
                data-on={on ? "true" : "false"}
                aria-current={on ? "true" : undefined}
                style={toneVars(g)}
                onClick={() => onJump(g.id)}
              >
                {on && <motion.span layoutId="wl-jump-pill" className="wl-chip-pill" transition={SPRING_PILL} aria-hidden="true" />}
                <i aria-hidden="true" />
                <span className="wl-chip-text">{SHORT.get(g.id) ?? g.name}</span>
              </button>
            );
          })}
        </LayoutGroup>
      </div>
    </nav>
  );
}
