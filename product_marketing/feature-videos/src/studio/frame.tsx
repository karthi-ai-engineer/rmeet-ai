// The frame: track-colour background, the stage scaled from units to output pixels, a small Max logo.
// A clip is laid out in units (16:9 = 960×540); one transform scales the stage to the output size, so text is
// laid out once and rasterised sharp at the final size (the camera scales the DOM, never a bitmap).
import type { CSSProperties, ReactNode } from "react";
import { MaxCharacter } from "../../../website/site/src/components/MaxCharacter";

export type FormatId = "16x9" | "1x1";
/** Output sizes. Square is a later option: a clip that supports it gives its own layout for 540×540 units. */
export const FORMATS: Record<FormatId, { w: number; h: number; uw: number; uh: number }> = {
  "16x9": { w: 1920, h: 1080, uw: 960, uh: 540 },
  "1x1": { w: 1080, h: 1080, uw: 540, uh: 540 },
};

export type TrackId = "meetings" | "answers" | "memory" | "follow" | "mail" | "control" | "leads";
/** Track colours and the text colour that sits on them (same pairs as the website's capabilities page).
 *  `dark`: the background is ink, the same colour as look D's rail and the caption pill; the frame then carries
 *  `data-dark` and studio.css lifts those parts a step off the background (see "dark tracks" there). */
export const TRACKS: Record<TrackId, { bg: string; on: string; name: string; dark?: boolean }> = {
  meetings: { bg: "#f7630c", on: "#14161b", name: "In the meeting" },
  answers: { bg: "#2f5bea", on: "#ffffff", name: "Answers with sources" },
  memory: { bg: "#d6296f", on: "#ffffff", name: "Memory you control" },
  follow: { bg: "#1fa463", on: "#14161b", name: "Follow-through" },
  mail: { bg: "#ffc531", on: "#14161b", name: "Email and calendar" },
  control: { bg: "#14161b", on: "#ffffff", name: "You stay in control", dark: true },
  leads: { bg: "#6a4fe0", on: "#ffffff", name: "For team leads & IT" },
};

/** The whole frame at output size. `stage` children are in units; `scale` = output px per unit. */
export function Frame({ format, track, children, style }: {
  format: FormatId; track: TrackId; children: ReactNode; style?: CSSProperties;
}) {
  const f = FORMATS[format];
  const s = f.w / f.uw;
  return (
    <div className="st-frame" data-track={track} data-dark={TRACKS[track].dark ? "" : undefined}
      style={{ width: f.w, height: f.h, background: TRACKS[track].bg, ...style }}>
      <div className="st-stage" style={{ width: f.uw, height: f.uh, transform: `scale(${s})` }}>
        {children}
      </div>
    </div>
  );
}

/** Small Max logo: the character + wordmark, in the track's text colour. Lives in the world (look D: top-left
 *  of the frame, beside the window), so the camera can move past it. */
export function Logo({ x, y, track, style }: { x: number; y: number; track: TrackId; style?: CSSProperties }) {
  return (
    <p className="st-logo" style={{ left: x, top: y, color: TRACKS[track].on, ...style }}>
      <span className="st-logo-ico"><MaxCharacter still size={22} /></span>Max
    </p>
  );
}
