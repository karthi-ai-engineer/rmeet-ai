// A button with a loading state: "Sending…" + spinner inside, same width (both labels share one grid cell),
// aria-disabled while busy (it keeps focus, a second press does nothing), and a polite status line next to it.
import type { MouseEvent, ReactNode } from "react";
import { Spinner } from "./Icons";

interface Props {
  loading: boolean;
  children: ReactNode;
  loadingLabel?: string;
  /** Text for the screen-reader status line; defaults to the loading label while busy. */
  status?: string;
  variant?: "primary" | "outline" | "ink";
  type?: "button" | "submit";
  shine?: boolean;
  className?: string;
  onClick?: (e: MouseEvent<HTMLButtonElement>) => void;
}

export function SendButton({
  loading, children, loadingLabel = "Sending…", status, variant = "primary", type = "button",
  shine = variant === "primary", className = "", onClick,
}: Props) {
  return (
    <>
      <button
        type={type}
        className={`btn btn-${variant} kit-btn${shine ? " kit-shine" : ""} ${className}`.trim()}
        aria-disabled={loading || undefined}
        data-loading={loading || undefined}
        onClick={(e) => {
          if (loading) { e.preventDefault(); return; }
          onClick?.(e);
        }}
      >
        <span className="kit-send-stack">
          <span className="kit-send-label">{children}</span>
          <span className="kit-send-busy"><Spinner />{loadingLabel}</span>
        </span>
      </button>
      <span role="status" className="sr-only">{status ?? (loading ? loadingLabel : "")}</span>
    </>
  );
}
