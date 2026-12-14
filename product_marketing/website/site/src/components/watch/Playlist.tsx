// B's playlist: every clip grouped by topic, sticky group headers, topic jump chips and the Autoplay switch.
// Desktop: its own scroll box beside the player (layoutScroll, so the active-row indicator slides true).
// Phones: in the page flow; the indicator just slides.
// The list follows the player: the active row scrolls into view (unless the viewer scrolled the list in the last
// 3 s); when the chain enters a new topic, that topic's header scrolls to the top.
import { useEffect, useRef, useState } from "react";
import { LayoutGroup, motion, useReducedMotion } from "motion/react";
import { GROUPS, LIBRARY, clock, groupOf, toneVars, type GroupId } from "./data";
import { DUR, EASE_OUT, LIST_SCROLL_QUIET_MS, LOAD, SPRING_PILL } from "./motion";
import { useWatch } from "./state";
import PlaylistRow from "./PlaylistRow";
import TrackJump from "./TrackJump";

type Props = {
  clipId: string;
  playing: boolean;
  phone: boolean;
  onPick(clipId: string): void;
};

const TOTAL = LIBRARY.reduce((s, c) => s + c.seconds, 0);

export default function Playlist(p: Props) {
  const { state, act, entry } = useWatch();
  const reduced = useReducedMotion();
  const boxRef = useRef<HTMLDivElement>(null);
  const userAt = useRef(0);
  const [jumped, setJumped] = useState<GroupId | null>(null);
  const current = groupOf(p.clipId);
  const prev = useRef(p.clipId);

  useEffect(() => { setJumped(null); }, [p.clipId]);

  const behavior = (): ScrollBehavior => (reduced ? "auto" : "smooth");
  const box = () => boxRef.current;
  const section = (g: GroupId) => box()?.querySelector<HTMLElement>(`[data-group="${g}"]`) ?? null;
  const row = (id: string) => box()?.querySelector<HTMLElement>(`[data-clip="${id}"]`) ?? null;
  const headH = (g: GroupId) => section(g)?.querySelector<HTMLElement>(".wl-group-head")?.offsetHeight ?? 0;

  /** Inside the box (desktop) or the page (phones). */
  const scrollToY = (el: HTMLElement, offset: number) => {
    const b = box();
    if (!b) return;
    if (!p.phone) {
      b.scrollTo({ top: Math.max(0, el.offsetTop - offset), behavior: behavior() });
    } else {
      const bar = document.querySelector<HTMLElement>(".kit-top")?.offsetHeight ?? 0;
      const y = el.getBoundingClientRect().top + window.scrollY - bar - offset;
      window.scrollTo({ top: y, behavior: behavior() });
    }
  };

  const toGroup = (g: GroupId) => { const s = section(g); if (s) scrollToY(s, 0); };
  const rowToTop = (id: string) => {
    const r = row(id);
    if (r) scrollToY(r, headH(groupOf(id).id) + 4);
  };
  const rowNearest = (id: string) => {
    const b = box(), r = row(id);
    if (!b || !r) return;
    const top = r.offsetTop, bottom = top + r.offsetHeight;
    const head = headH(groupOf(id).id);
    if (top - head < b.scrollTop) b.scrollTo({ top: top - head - 4, behavior: behavior() });
    else if (bottom > b.scrollTop + b.clientHeight) b.scrollTo({ top: bottom - b.clientHeight + 8, behavior: behavior() });
  };

  // follow the player (desktop only: on phones the page belongs to the viewer)
  useEffect(() => {
    const was = prev.current;
    prev.current = p.clipId;
    if (was === p.clipId || p.phone) return;
    if (Date.now() - userAt.current < LIST_SCROLL_QUIET_MS) return;
    if (groupOf(was).id !== groupOf(p.clipId).id && state.how === "chain") toGroup(groupOf(p.clipId).id);
    else rowNearest(p.clipId);
  }, [p.clipId]); // eslint-disable-line react-hooks/exhaustive-deps

  // a deep link: its row (or its topic) to the top of the list
  useEffect(() => {
    if (!entry || p.phone) return;
    const t = entry.target;
    requestAnimationFrame(() => {
      if (t.kind === "group") toGroup(t.groupId);
      else rowToTop(p.clipId);
    });
  }, [entry?.seq]); // eslint-disable-line react-hooks/exhaustive-deps

  const markUser = () => { userAt.current = Date.now(); };

  const jump = (g: GroupId) => {
    setJumped(g);
    toGroup(g);
    markUser();
  };

  let n = 0;
  return (
    <motion.aside
      className="wl-list"
      aria-labelledby="wl-list-title"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: DUR.base, ease: EASE_OUT, delay: LOAD.stage }}
    >
      <div className="wl-list-inner">
        <header className="wl-list-head">
          <h2 id="wl-list-title">
            All clips <span className="wl-count">{LIBRARY.length} · {clock(TOTAL)}</span>
          </h2>
          <button
            type="button"
            role="switch"
            aria-checked={state.autoplay}
            className="wl-auto"
            onClick={() => act.setAutoplay(!state.autoplay)}
          >
            <span className="wl-auto-label">Autoplay</span>
            <span className="wl-auto-track" aria-hidden="true">
              <motion.span className="wl-auto-thumb" initial={false} animate={{ x: state.autoplay ? 16 : 0 }} transition={SPRING_PILL} />
            </span>
          </button>
        </header>

        {GROUPS.length > 1 && <TrackJump active={jumped ?? current.id} onJump={jump} phone={p.phone} />}

        <LayoutGroup id="wl-list">
          <motion.div
            ref={boxRef}
            className="wl-scroll"
            layoutScroll
            onWheel={markUser}
            onTouchStart={markUser}
            onPointerDown={(e) => { if (e.target === e.currentTarget) markUser(); }}
            onKeyDown={(e) => { if (["ArrowDown", "ArrowUp", "PageDown", "PageUp", "Home", "End"].includes(e.key)) markUser(); }}
          >
            {GROUPS.map((g) => (
              <section key={g.id} className="wl-group" data-group={g.id} style={toneVars(g)} aria-labelledby={`wl-h-${g.id}`}>
                <h3 className="wl-group-head" id={`wl-h-${g.id}`}>
                  <i aria-hidden="true" />
                  <span className="wl-group-name">{g.name}</span>
                  <span className="wl-group-count">
                    {g.clips.length} · {clock(g.seconds)}
                  </span>
                </h3>
                <ol className="wl-rows">
                  {g.clips.map((c) => {
                    n += 1;
                    return (
                      <PlaylistRow
                        key={c.id}
                        clip={c}
                        n={n}
                        active={c.id === p.clipId}
                        playing={p.playing}
                        enter={n <= 8 ? n - 1 : null}
                        onPick={p.onPick}
                      />
                    );
                  })}
                </ol>
              </section>
            ))}
          </motion.div>
        </LayoutGroup>
      </div>
    </motion.aside>
  );
}
