// The call page's audio (Step 12): one AudioContext at 16 kHz, the mic as 20 ms PCM16 frames (mic-worklet.js), and
// a player that mixes everyone's voice (player-worklet.js). Frames on the wire: a 16-byte header (version, kind,
// speaker lane, seq, ms; little-endian) + PCM16 mono 16 kHz (docs/plans/step-12-contract.md §3).

// The worklets as their own files (never inlined as data: URLs; an AudioWorklet loads a real script best).
import micWorklet from "./mic-worklet.js?url&no-inline";
import playerWorklet from "./player-worklet.js?url&no-inline";

export const HEADER_BYTES = 16;
export const MAX_LANE = 0;

/** Make the context inside the Join click (browsers only let a page play sound after a click), and resume it. */
export function newCallContext(): AudioContext {
  let ctx: AudioContext;
  try {
    ctx = new AudioContext({ sampleRate: 16000, latencyHint: "interactive" });
  } catch {
    ctx = new AudioContext();            // no 16 kHz here: the worklets resample
  }
  void ctx.resume();
  return ctx;
}

export interface CallAudio {
  ctx: AudioContext;
  player: AudioWorkletNode;
  mic: AudioWorkletNode | null;          // null: no mic (refused or none); the call still works
  micProblem: string | null;
  close: () => void;
}

/** Start the player and (if allowed) the mic. onFrame gets each 640-byte mic frame with its loudness. Some browsers
 *  can't connect a mic to a 16 kHz context: then everything is built again on a context at the default rate (the
 *  worklets resample), so the call still has a mic. The returned ctx is the one in use. */
export async function startCallAudio(
  ctx: AudioContext,
  onFrame: (frame: ArrayBuffer, level: number) => void,
  onPlayer: (levels: Record<string, number>, playing: boolean) => void,
): Promise<CallAudio> {
  let stream: MediaStream | null = null;
  let micProblem: string | null = null;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
  } catch (e) {
    micProblem = e instanceof DOMException && e.name === "NotAllowedError"
      ? "The browser did not allow the mic." : "No mic found.";
  }
  const build = async (c: AudioContext) => {
    await c.audioWorklet.addModule(playerWorklet);
    await c.audioWorklet.addModule(micWorklet);
    const player = new AudioWorkletNode(c, "call-player", { numberOfInputs: 0, outputChannelCount: [1] });
    player.port.onmessage = (e) => onPlayer(e.data.levels ?? {}, !!e.data.playing);
    player.connect(c.destination);
    let mic: AudioWorkletNode | null = null;
    if (stream) {
      const source = c.createMediaStreamSource(stream);   // may throw at 16 kHz (another rate than the mic's)
      mic = new AudioWorkletNode(c, "mic-frames", { numberOfOutputs: 1, outputChannelCount: [1] });
      mic.port.onmessage = (e) => onFrame(e.data.frame as ArrayBuffer, e.data.level as number);
      const silent = c.createGain();     // keeps the mic node running without playing it back
      silent.gain.value = 0;
      source.connect(mic).connect(silent).connect(c.destination);
    }
    return { player, mic };
  };
  let nodes: { player: AudioWorkletNode; mic: AudioWorkletNode | null };
  try {
    nodes = await build(ctx);
  } catch (e) {
    if (!stream || ctx.sampleRate !== 16000) {
      stream?.getTracks().forEach((t) => t.stop());
      throw e;
    }
    void ctx.close().catch(() => {});
    ctx = new AudioContext({ latencyHint: "interactive" });   // the default rate: the worklets resample
    void ctx.resume();
    try {
      nodes = await build(ctx);
    } catch (again) {
      stream.getTracks().forEach((t) => t.stop());
      void ctx.close().catch(() => {});
      throw again;
    }
  }
  const used = ctx;
  return {
    ctx: used, player: nodes.player, mic: nodes.mic, micProblem,
    close: () => {
      stream?.getTracks().forEach((t) => t.stop());
      void used.close().catch(() => {});
    },
  };
}

/** The lane (speaker index) of a frame from the call socket. */
export function laneOf(frame: ArrayBuffer): number {
  return new DataView(frame).getUint16(2, true);
}

/** Queue one frame for playing (the header is cut off; the PCM is moved, not copied). */
export function play(player: AudioWorkletNode, frame: ArrayBuffer): void {
  if (frame.byteLength <= HEADER_BYTES) return;
  const pcm = frame.slice(HEADER_BYTES);
  player.port.postMessage({ lane: laneOf(frame), pcm }, [pcm]);
}

/** Stop one lane at once (Step 12b: Max talked over): what is queued for it is dropped; other voices play on. */
export function clearLane(player: AudioWorkletNode, lane: number): void {
  player.port.postMessage({ clear: true, lane });
}

/** The two-note "Max heard you" chime (the agreed one, from the meeting design). */
export function chime(ctx: AudioContext | null): void {
  try {
    const c = ctx && ctx.state !== "closed" ? ctx : new AudioContext();
    [[880, 0], [1320, 0.11]].forEach(([f, at]) => {
      const o = c.createOscillator(), g = c.createGain();
      o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, c.currentTime + at);
      g.gain.exponentialRampToValueAtTime(0.12, c.currentTime + at + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + at + 0.35);
      o.connect(g).connect(c.destination); o.start(c.currentTime + at); o.stop(c.currentTime + at + 0.4);
    });
  } catch { /* no audio: fine */ }
}
