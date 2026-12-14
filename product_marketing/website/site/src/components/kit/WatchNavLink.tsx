// "Watch Max" in the top bar: a yellow pill with a round play icon (Karthi, 11 Dec 2026: the tiny video crop looked
// odd, "just a icon is fine"). Desktop: the pill. Phone menu: a yellow row with a bigger icon and "31 clips · about 11 min".
// Styles: styles/watch-nav.css.
import type { AnchorHTMLAttributes, MouseEventHandler } from "react";

function PlayIcon({ big = false }: { big?: boolean }) {
  return (
    <span className={big ? "kit-watch-play kit-watch-play-big" : "kit-watch-play"} aria-hidden="true">
      <svg viewBox="0 0 24 24" width="100%" height="100%">
        <path d="M9.5 7.2v9.6c0 .6.66.97 1.17.65l7.5-4.8a.77.77 0 0 0 0-1.3l-7.5-4.8a.77.77 0 0 0-1.17.65Z" fill="currentColor" />
      </svg>
    </span>
  );
}

type LinkProps = Pick<AnchorHTMLAttributes<HTMLAnchorElement>, "href" | "aria-current">;

/** The pill in the desktop bar. */
export function WatchPill({ label, ...link }: LinkProps & { label: string }) {
  return (
    <a className="kit-watch" {...link}>
      <PlayIcon />
      <span>{label}</span>
    </a>
  );
}

/** The row in the phone menu sheet: a bigger play icon, the name, and a short line (e.g. "31 clips · about 11 min"). */
export function WatchRow({ label, meta, onClick, ...link }: LinkProps & {
  label: string; meta?: string; onClick?: MouseEventHandler<HTMLAnchorElement>;
}) {
  return (
    <a className="kit-watch-row" {...link} onClick={onClick}>
      <PlayIcon big />
      <span className="kit-watch-row-text">
        <span className="kit-watch-row-name">{label}</span>
        {meta && <span className="kit-watch-row-meta">{meta}</span>}
      </span>
    </a>
  );
}
