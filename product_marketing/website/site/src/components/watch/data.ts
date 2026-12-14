// The "Watch Max" clips. The list is written by scripts/sync-videos.mjs (npm run sync-videos) into
// src/data/videos.json, with one description per clip from src/data/video-notes.json. This file groups the clips
// into "Start here" plus the seven colour tracks (same names and colours as /capabilities) and gives the play order.
import type { CSSProperties } from "react";
import videos from "../../data/videos.json";
import { FAMILIES } from "../capabilities/data";

export type TrackId = "meetings" | "answers" | "memory" | "follow" | "mail" | "control" | "leads";
export type GroupId = TrackId | "start";                 // "start" = B1 "Meet Max", outside the tracks

export type Clip = {
  id: string;
  title: string;
  track: string;          // a TrackId, or "brand" for clips outside the tracks
  bestOf: boolean;
  seconds: number;
  sound: boolean;
  width: number;
  height: number;
  mp4: string;
  webm: string | null;
  poster: string;         // full-size poster (the player)
  thumb: string;          // small poster (playlist rows, the Up-next card)
  description: string | null;   // one line, from src/data/video-notes.json
};

export type Group = {
  id: GroupId;
  name: string;
  line: string;           // "start": ""
  tone: string;           // CSS colour value
  on: string;             // text colour on the tone
  clips: Clip[];
  seconds: number;        // total length, for "3 clips · 0:44"
};

/** Up-next countdown, seconds (Karthi, 10 Dec 2026). */
export const UP_NEXT_SECONDS = 5;

const ON_DARK = new Set(["answers", "memory", "control", "leads"]);

export const CLIPS: Clip[] = ((videos as { clips: Partial<Clip>[] }).clips).map((c) => ({
  description: null,
  ...c,
} as Clip));

const sum = (clips: Clip[]) => clips.reduce((s, c) => s + c.seconds, 0);

const startClips = CLIPS.filter((c) => c.track === "brand");
const trackGroups: Group[] = FAMILIES.map((f) => {
  const clips = CLIPS.filter((c) => c.track === f.tone);
  return {
    id: f.tone as TrackId,
    name: f.name,
    line: f.heading,
    tone: `var(--t-${f.tone})`,
    on: ON_DARK.has(f.tone) ? "#fff" : "var(--ink)",
    clips,
    seconds: sum(clips),
  };
});

/** "start" first (when B1 is live), then the seven tracks in page order; empty groups left out. */
export const GROUPS: Group[] = [
  ...(startClips.length
    ? [{ id: "start" as const, name: "Start here", line: "", tone: "var(--orange)", on: "var(--ink)", clips: startClips, seconds: sum(startClips) }]
    : []),
  ...trackGroups,
].filter((g) => g.clips.length > 0);

/** The play order: every group's clips in turn. */
export const LIBRARY: Clip[] = GROUPS.flatMap((g) => g.clips);

const HIGHLIGHT_IDS = ["M5", "M6", "E3", "M1", "C1", "W3", "E2", "C2"];
const byId = new Map(LIBRARY.map((c) => [c.id, c]));
const liveHighlights = HIGHLIGHT_IDS.map((id) => byId.get(id)).filter((c): c is Clip => !!c);
/** The best-of clips that are live; C15 joins as the spare while fewer than 6 are live. */
export const HIGHLIGHTS: Clip[] =
  liveHighlights.length < 6 && byId.has("C15") ? [...liveHighlights, byId.get("C15")!] : liveHighlights;

export function clipById(clipId: string): Clip | undefined {
  return byId.get(clipId);
}

export function groupOf(clipId: string): Group {
  return GROUPS.find((g) => g.clips.some((c) => c.id === clipId)) ?? GROUPS[0];
}

export function indexIn(queue: Clip[], clipId: string): number {
  return queue.findIndex((c) => c.id === clipId);
}

/** The clip after `clipId` in `queue`; `newGroup` is set when it sits in another group. null at the end. */
export function nextIn(queue: Clip[], clipId: string): { clip: Clip; newGroup: Group | null } | null {
  const i = indexIn(queue, clipId);
  const clip = i >= 0 ? queue[i + 1] : undefined;
  if (!clip) return null;
  const now = groupOf(clipId), then = groupOf(clip.id);
  return { clip, newGroup: now.id === then.id ? null : then };
}

export type Target = { kind: "clip"; clipId: string } | { kind: "group"; groupId: GroupId } | { kind: "highlights" };

/** "#C1" → clip, "#answers" → group, "#highlights" → highlights, unknown (or not live yet) → null. */
export function resolveHash(hash: string): Target | null {
  const id = decodeURIComponent(hash.replace(/^#/, "")).trim();
  if (!id) return null;
  if (id === "highlights") return HIGHLIGHTS.length ? { kind: "highlights" } : null;
  if (byId.has(id)) return { kind: "clip", clipId: id };
  const g = GROUPS.find((x) => x.id === id);
  return g ? { kind: "group", groupId: g.id } : null;
}

/** 24.9 → "0:25" */
export function clock(seconds: number) {
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** "17 seconds" / "1 minute 5 seconds", for screen readers. */
export function spoken(seconds: number) {
  const s = Math.round(seconds);
  const m = Math.floor(s / 60), r = s % 60;
  const sec = `${r} second${r === 1 ? "" : "s"}`;
  return m ? `${m} minute${m === 1 ? "" : "s"}${r ? " " + sec : ""}` : sec;
}

/** Title without its outer curly quotes, for labels ("Play now: …"). */
export const bare = (title: string) => title.replace(/^[“"]|[”"]$/g, "");

/** --tone / --on for a group, as a style object. */
export const toneVars = (g: Group) => ({ "--tone": g.tone, "--on": g.on }) as CSSProperties;
