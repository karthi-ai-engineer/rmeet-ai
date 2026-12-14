// Shared state of the /watch island. WatchApp holds it; the player, playlist and Up-next card read it with useWatch().
import { createContext, useContext } from "react";
import type { Target } from "./data";

export type Queue = "library" | "highlights";
export type SelectHow = "user" | "chain" | "hash";

export type WatchState = {
  clipId: string;             // the clip in the player
  queue: Queue;               // the play order: the whole library, or the highlights (from /watch#highlights)
  how: SelectHow | "init";    // how clipId was last chosen: "user" and "chain" start playing even under noAuto
  chainStopped: boolean;      // true after the viewer presses Pause, or Cancel on Up next; Play sets it to false
  autoplay: boolean;          // the playlist's Autoplay switch; default true; kept in sessionStorage
  heard: boolean;             // sound was turned on once in this visit (then it stays on)
  muted: boolean;
  noAuto: boolean;            // reduced motion OR Save-Data: nothing starts by itself, no countdown
};

export type WatchActions = {
  select(clipId: string, how: SelectHow): void;  // updates clipId, replaceState("#id"), announces "Now playing"
  setQueue(q: Queue): void;
  stopChain(): void;
  resumeChain(): void;
  setAutoplay(on: boolean): void;
  setSound(on: boolean): void;
  announce(text: string): void;         // writes into the one aria-live region
};

/**
 * A deep link to act on (the first load or a later hashchange). `seq` grows with every link, so the view reacts
 * once per link (player into view, the row or topic to the top of the list). WatchApp has already set `clipId`
 * (and `queue` for highlights) before this changes.
 */
export type Entry = { target: Target; seq: number } | null;

export type WatchCtx = { state: WatchState; act: WatchActions; entry: Entry };

export const WatchContext = createContext<WatchCtx | null>(null);

export function useWatch(): WatchCtx {
  const ctx = useContext(WatchContext);
  if (!ctx) throw new Error("useWatch() needs <WatchApp>");
  return ctx;
}
