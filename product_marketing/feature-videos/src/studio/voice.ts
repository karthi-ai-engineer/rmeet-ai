// Narration (Max's voice-over, research 19-voiceover-guide.md): the lines a clip says and when, read from the clip's
// <ID>.audio.json (tools/make_voice.py). Everything here is plain maths on t: the sound itself is mixed by render.py.
import type { AudioCue } from "./clip";
import { mix } from "./kit";

/** One generated voice file, as make_voice.py writes it. Times in ms from the file's start. */
export interface VoiceFile {
  file: string; ms: number; text: string;
  sentences: { text: string; from: number; to: number }[];
  /** level (RMS) per 10 ms */
  env: number[];
}
export type VoiceSet = Record<string, VoiceFile>;

/** A line of the voice-over: which file (its id in the JSON) and when the file starts (clip ms). */
export interface Line { id: string; at: number; gainDb?: number }

/** The sound cues for render.py and the preview. */
export function cuesOf(v: VoiceSet, lines: Line[]): AudioCue[] {
  return lines.map((l) => ({ src: v[l.id].file, at: l.at, gainDb: l.gainDb ?? 0 }));
}

/** When the words of a line are heard (clip ms): first sentence start to last sentence end (no file padding). */
export function speechOf(v: VoiceSet, l: Line): { from: number; to: number } {
  const s = v[l.id].sentences;
  return { from: l.at + s[0].from, to: l.at + s[s.length - 1].to };
}

/** A voice file's level (RMS, 10 ms steps) at t, for a file that starts at `start`. */
export function levelAt(t: number, start: number, f: VoiceFile): number {
  const k = (t - start) / 10;
  if (k < 0 || k >= f.env.length - 1) return 0;
  const i = Math.floor(k);
  return mix(f.env[i], f.env[i + 1], k - i);
}

/** How wide Max's mouth opens for a level (teams_sim CallScreen mouthOf, as in M1). */
export const mouthOf = (rms: number) => (rms > 0.012 ? Math.min(1, Math.sqrt(rms * 5)) : 0);
