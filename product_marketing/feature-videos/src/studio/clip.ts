// What a clip is: data (beats with times, captions, end card) + a scene drawn from t alone.
import type { ComponentType } from "react";
import type { FormatId, TrackId } from "./frame";

export interface Beat { at: number; name: string }

/** A sound in the clip: a file under public/ (e.g. "audio/M1/chime.wav") starting at `at` ms, `gainDb` before the
 *  final loudness step (render.py mixes all cues, then sets the whole mix to -16 LUFS, peaks <= -1 dBTP). */
export interface AudioCue { src: string; at: number; gainDb?: number }

export interface ClipDef {
  id: string;
  title: string;
  track: TrackId;
  /** formats this clip has a layout for (16:9 now; square later) */
  formats: FormatId[];
  /** total length in ms (end card included) */
  duration: number;
  /** named moments, for the preview's beat list and for review */
  beats: Beat[];
  /** times (ms) for the contact sheet (~12) and the poster frame */
  sheet: number[];
  poster: number;
  /** sounds (meeting clips: Max's voice + the chime); none = a silent clip */
  audio?: AudioCue[];
  /** the scene: a pure function of t (ms) */
  Scene: ComponentType<{ t: number; format: FormatId }>;
}

// The scene tells the renderer how fast the picture moves (units per 1/60 s), for camera motion blur.
let motionFn: (t: number) => number = () => 0;
export function setMotion(fn: (t: number) => number) { motionFn = fn; }
export function motionAt(t: number): number { return motionFn(t); }
