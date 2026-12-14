// Player icons for /watch (same drawing rules as kit/Icons: 2 px stroke, currentColor, hidden from screen readers).
import type { ReactNode } from "react";

function Svg({ size = 20, children }: { size?: number; children: ReactNode }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      {children}
    </svg>
  );
}

const Speaker = () => <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor" />;

export const SoundOnIcon = ({ size }: { size?: number }) => (
  <Svg size={size}><Speaker /><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" /></Svg>
);
export const SoundOffIcon = ({ size }: { size?: number }) => (
  <Svg size={size}><Speaker /><path d="M16 9.5l5 5M21 9.5l-5 5" /></Svg>
);
export const FullscreenIcon = ({ size }: { size?: number }) => (
  <Svg size={size}><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" /></Svg>
);
export const ReplayIcon = ({ size }: { size?: number }) => (
  <Svg size={size}><path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4.5h4.5" /></Svg>
);
