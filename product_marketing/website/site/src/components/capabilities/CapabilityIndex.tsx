// Top of /capabilities (decided by Karthi, 11 Dec 2026; research/25): all 35 capabilities as short labels in 7
// coloured groups (3 columns), and beside them ONE sticky demo window. Click (or tap, or Enter on) a group or an item to
// select it: the group gets a clear coloured outline and the window plays its demo once (2.6 to 3.1 s) and shows the
// item's sentence. Pointing alone selects nothing, and nothing changes on its own (Karthi, 11 Dec 2026).
// Phones: the demo window on top, the groups as accordions (one open).
// Hash links keep working: /capabilities#memory (or an alias such as #work, #email) marks that group, shows its demo
// and scrolls to it; each group carries its FAMILIES id.
import { useEffect, useRef, useState } from "react";
import { CAPS, FAMILIES, familyFromHash, type Cap } from "./data";
import { Demo, DemoFit, Icon } from "./demos";
import { demoMs, demoPlayer, useDeepRun, useInView, useMedia, useReducedMotion, useSpotlight } from "./motion";

const ORDER = FAMILIES.map((f) => f.tone);
const ITEMS: Cap[][] = FAMILIES.map((f) => CAPS.filter((c) => c.family === f.id));

export default function CapabilityIndex() {
  const root = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const inView = useInView(root, 0.3);
  const deep = useDeepRun();
  const sp = useSpotlight(ORDER, inView, reduced, deep !== null);
  const phone = useMedia("(max-width: 760px)");
  const [item, setItem] = useState<{ g: number; i: number } | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [active, setActive] = useState(false);   // the window's demo is running its timeline right now
  const [pending, setPending] = useState<{ id: string; smooth: boolean } | null>(null);

  // One demo at a time on the page: the window's demo moves only for its 2.6 to 3.1 s timeline (then it rests on its
  // still end frame), and while it moves the deep blocks wait.
  useEffect(() => {
    if (!sp.playing || !inView) { setActive(false); demoPlayer.setWindowBusy(false); return; }
    setActive(true);
    demoPlayer.setWindowBusy(true);
    const t = window.setTimeout(() => { setActive(false); demoPlayer.setWindowBusy(false); }, demoMs(ORDER[sp.index]));
    return () => clearTimeout(t);
  }, [sp.playing, sp.token, sp.index, inView]);

  // /capabilities#<family id or alias>: mark that group, show its demo, scroll to it (on load and on every change).
  const jump = useRef(sp.jump);
  jump.current = sp.jump;
  useEffect(() => {
    const go = (e?: Event) => {
      const id = familyFromHash(location.hash.replace(/^#/, ""));
      if (!id) return;
      const gi = FAMILIES.findIndex((f) => f.id === id);
      setItem(null);
      setOpen(gi);
      jump.current(gi);
      setPending({ id, smooth: e !== undefined });
    };
    go();
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);

  // Scroll once the layout has settled (on phones the groups fold up right after the first render).
  useEffect(() => {
    if (!pending) return;
    let r2 = 0;
    const r1 = requestAnimationFrame(() => { r2 = requestAnimationFrame(() => {
      const smooth = pending.smooth && !matchMedia("(prefers-reduced-motion: reduce)").matches;
      document.getElementById(pending.id)?.scrollIntoView({ block: "start", behavior: smooth ? "smooth" : "instant" });
      setPending(null);
    }); });
    return () => { cancelAnimationFrame(r1); cancelAnimationFrame(r2); };
  }, [pending, phone, open]);

  const f = FAMILIES[sp.index];
  const it = item && item.g === sp.index ? ITEMS[sp.index][item.i] : null;
  const choose = (gi: number, ii: number | null, _how: "pick") => {
    setItem(ii === null ? null : { g: gi, i: ii });
    sp.pick(gi, true);   // play it (again) on every click
  };

  return (
    <div className={"cxb" + (reduced ? " is-reduced" : "") + (phone ? " is-phone" : "")} ref={root}>
      <div className="cxb-grid">
        <aside className={`cxb-stage cxt-${f.tone}`} aria-label="Demo window">
          <div className="cxb-stage-top">
            <span className="cxb-chip">{f.name}</span>
            <span className="cxb-n">{sp.index + 1} of 7</span>
          </div>
          {reduced ? (
            <div className="cxb-demo" role="img" aria-label={f.shows}>
              <DemoFit max={1.45}><Demo group={f.tone} run={false} token={0} /></DemoFit>
            </div>
          ) : (
            <button type="button" className="cxb-demo" onClick={() => sp.pick(sp.index, true)} aria-label={`Play again: ${f.shows}`}>
              <DemoFit max={1.45}><Demo group={f.tone} run={active} token={sp.token} /></DemoFit>
            </button>
          )}
          <div className="cxb-caption">
            <p className="cxb-cap-title">{it ? it.short : f.promise}</p>
            <p className="cxb-cap-line">{it ? it.line : f.shows}</p>
          </div>
          <div className="cxb-stage-foot">
            <span className="cxb-dots">
              {FAMILIES.map((x, i) => (
                <button key={x.id} type="button" className={`cxb-dot cxt-${x.tone}` + (i === sp.index ? " is-on" : "")}
                  aria-label={`Show ${x.name}`} aria-current={i === sp.index ? "true" : undefined} onClick={() => choose(i, null, "pick")} />
              ))}
            </span>
          </div>
        </aside>

        <div className="cxb-index">
          {FAMILIES.map((x, gi) => {
            const isOpen = !phone || open === gi;
            const items = ITEMS[gi];
            return (
              <section key={x.id} id={x.id} className={`cxb-group cxt-${x.tone}` + (gi === sp.index ? " is-spot" : "") + (isOpen ? " is-open" : "")}
                aria-labelledby={`cxb-h-${x.id}`} onClick={() => { if (!phone) choose(gi, null, "pick"); }}>
                <h3 id={`cxb-h-${x.id}`}>
                  <button type="button" className="cxb-group-head"
                    aria-expanded={phone ? isOpen : undefined} aria-controls={phone && isOpen ? `cxb-l-${x.id}` : undefined}
                    aria-pressed={phone ? undefined : gi === sp.index}
                    onClick={(e) => { e.stopPropagation(); if (phone) setOpen(open === gi ? null : gi); choose(gi, null, "pick"); }}>
                    <span className="cxb-swatch" aria-hidden="true" />
                    <span className="cxb-group-name">{x.name}</span>
                    <span className="cxb-group-n">{items.length}<span className="sr-only"> capabilities</span></span>
                    {phone && <svg className="cxb-caret" width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>}
                  </button>
                </h3>
                {isOpen && (
                  <ul className="cxb-items" id={`cxb-l-${x.id}`}>
                    {items.map((c, ii) => (
                      <li key={c.title}>
                        <button type="button" className={"cxb-item" + (item && item.g === gi && item.i === ii && gi === sp.index ? " is-on" : "")}
                          aria-pressed={item !== null && item.g === gi && item.i === ii && gi === sp.index}
                          onClick={(e) => { e.stopPropagation(); choose(gi, ii, "pick"); }}>
                          <Icon name={c.icon} size={16} />
                          <span>{c.short}</span>
                        </button>
                      </li>
                    ))}
                    {x.soon && <li className="cxb-soon"><b>Soon</b> {x.soon}</li>}
                  </ul>
                )}
              </section>
            );
          })}
        </div>
      </div>
    </div>
  );
}
