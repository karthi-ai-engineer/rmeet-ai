// Site top bar. Hides when scrolling down (after ~150 px), comes back on any upward scroll, when focus is inside,
// while the phone menu is open, and always under reduced motion. Links to sections on this page get
// aria-current while that section is in the middle of the screen; a link to the page you are on gets
// aria-current="page". "Watch Max" (/watch) is always in the bar, 3rd, after "In chat": a yellow pill with a tiny live
// preview (WatchNavLink.tsx; decided 11 Dec 2026, research/20-watch-link-options.md).
// Phone (≤900 px): a menu button opens a side sheet.
import { useEffect, useRef, useState } from "react";
import { motion, useMotionValueEvent, useReducedMotion, useScroll } from "motion/react";
import * as Dialog from "@radix-ui/react-dialog";
import { CloseIcon, MenuIcon } from "./Icons";
import { MaxCharacter } from "../MaxCharacter";
import { WatchPill, WatchRow } from "./WatchNavLink";
import "../../styles/watch-nav.css";

export interface TopLink { label: string; href: string }

export const DEFAULT_LINKS: TopLink[] = [
  { label: "In meetings", href: "#meetings" },
  { label: "In chat", href: "#chat" },
  { label: "What Max can do", href: "/capabilities" },
];

const WATCH: TopLink = { label: "Watch Max", href: "/watch" };

/** Adds "Watch Max" after "In chat" (else before "What Max can do", else at the end) unless the page already passed it. */
function withWatch(links: TopLink[]): TopLink[] {
  if (links.some((l) => l.href === WATCH.href)) return links;
  const chat = links.findIndex((l) => l.href.endsWith("#chat"));
  const caps = links.findIndex((l) => l.href === "/capabilities");
  const at = chat >= 0 ? chat + 1 : caps >= 0 ? caps : links.length;
  const out = [...links];
  out.splice(at, 0, WATCH);
  return out;
}

const HIDE_AFTER = 150;
const EASE = [0.16, 1, 0.3, 1] as const;

export default function TopBar({ links: given = DEFAULT_LINKS, ctaHref = "#get-max", homeHref = "/", watchMeta }: {
  links?: TopLink[]; ctaHref?: string; homeHref?: string;
  /** Short line under "Watch Max" in the phone menu, e.g. "18 clips · about 6 min". */
  watchMeta?: string;
}) {
  const [links] = useState(() => withWatch(given));
  const [path, setPath] = useState<string | null>(null);   // set after load, so the server HTML matches
  useEffect(() => setPath(window.location.pathname.replace(/\/$/, "") || "/"), []);
  const { scrollY } = useScroll();
  const reduced = useReducedMotion();
  const [scrolledDown, setScrolledDown] = useState(false);
  const [focusInside, setFocusInside] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [active, setActive] = useState<string | null>(null);
  const pendingHash = useRef<string | null>(null);

  useMotionValueEvent(scrollY, "change", (y) => {
    const prev = scrollY.getPrevious() ?? 0;
    if (y < prev) setScrolledDown(false);
    else if (y > prev && y > HIDE_AFTER) setScrolledDown(true);
  });

  const shown = !scrolledDown || focusInside || menuOpen || reduced === true;

  // Active section: the section crossing the middle band of the screen.
  useEffect(() => {
    const ids = links.filter((l) => l.href.startsWith("#")).map((l) => l.href.slice(1));
    const els = ids.map((id) => document.getElementById(id)).filter((el): el is HTMLElement => !!el);
    if (!els.length) return;
    const visible = new Set<string>();
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (e.isIntersecting) visible.add(e.target.id); else visible.delete(e.target.id);
      }
      setActive(ids.find((id) => visible.has(id)) ?? null);
    }, { rootMargin: "-45% 0px -50% 0px" });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [links]);

  const linkProps = (l: TopLink) => ({
    href: l.href,
    "aria-current": l.href.startsWith("/") && l.href === path ? ("page" as const)
      : active !== null && l.href === `#${active}` ? ("true" as const) : undefined,
  });

  return (
    <motion.header
      className="kit-top"
      data-shown={shown ? "true" : "false"}
      initial={false}
      animate={{ y: shown ? 0 : "-110%" }}
      transition={{ duration: reduced ? 0 : 0.32, ease: EASE }}
      onFocus={() => setFocusInside(true)}
      onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setFocusInside(false); }}
    >
      <div className="kit-top-inner">
        <a className="kit-logo" href={homeHref} aria-label="Max home">
          {/* Desktop keeps the small 38 px face; phones (900 px and below) get the full 44 px face, the same as the badge (14 Dec 2026). */}
          <span className="kit-logo-face kit-logo-desk" aria-hidden="true"><MaxCharacter size={38} still interactive={false} /></span>
          <span className="kit-logo-face kit-logo-phone" aria-hidden="true"><MaxCharacter size={44} still interactive={false} /></span>
          <span aria-hidden="true">Max</span>
        </a>
        <nav className="kit-top-links" aria-label="Main">
          {links.map((l) => l.href === WATCH.href
            ? <WatchPill key={l.href} label={l.label} {...linkProps(l)} />
            : <a key={l.href} {...linkProps(l)}>{l.label}</a>)}
        </nav>
        <a className="btn btn-ink kit-btn kit-top-cta" href={ctaHref} data-phone-swap={path === WATCH.href ? undefined : "true"}>Get Max</a>
        {/* Phones (and any width where the top links fold into the menu): the bar's button is "Watch Max" instead of
            "Get Max", so the videos are one tap away (Karthi, 14 Dec 2026). Get Max stays in the menu. Not on /watch. */}
        {path !== WATCH.href && (
          <a className="kit-watch-cta" href={WATCH.href}>
            <span className="kit-watch-play" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="100%" height="100%"><path d="M9.5 7.2v9.6c0 .6.66.97 1.17.65l7.5-4.8a.77.77 0 0 0 0-1.3l-7.5-4.8a.77.77 0 0 0-1.17.65Z" fill="currentColor" /></svg>
            </span>
            {WATCH.label}
          </a>
        )}

        <Dialog.Root open={menuOpen} onOpenChange={setMenuOpen}>
          <Dialog.Trigger className="kit-menu-btn">
            <MenuIcon size={22} />
            <span>Menu</span>
          </Dialog.Trigger>
          <Dialog.Portal>
            <Dialog.Overlay className="kit-sheet-overlay" />
            <Dialog.Content
              className="kit-sheet"
              aria-describedby={undefined}
              onCloseAutoFocus={(e) => {
                const hash = pendingHash.current;
                pendingHash.current = null;
                if (hash) { e.preventDefault(); window.location.hash = hash; }
              }}
            >
              <div className="kit-sheet-head">
                <Dialog.Title className="kit-sheet-title">Menu</Dialog.Title>
                <Dialog.Close className="kit-icon-btn" aria-label="Close menu">
                  <CloseIcon size={22} />
                </Dialog.Close>
              </div>
              <nav aria-label="Main" className="kit-sheet-links">
                {links.map((l) => l.href === WATCH.href ? (
                  <WatchRow key={l.href} label={l.label} meta={watchMeta} {...linkProps(l)} />
                ) : (
                  <a
                    key={l.href}
                    {...linkProps(l)}
                    onClick={(e) => {
                      if (!l.href.startsWith("#")) return;   // other pages: let the browser navigate
                      e.preventDefault();
                      pendingHash.current = l.href;
                      setMenuOpen(false);
                    }}
                  >
                    {l.label}
                  </a>
                ))}
              </nav>
              <a
                className="btn btn-primary kit-btn kit-sheet-cta"
                href={ctaHref}
                onClick={(e) => {
                  if (!ctaHref.startsWith("#")) return;
                  e.preventDefault();
                  pendingHash.current = ctaHref;
                  setMenuOpen(false);
                }}
              >
                Get Max
              </a>
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>
      </div>
    </motion.header>
  );
}
