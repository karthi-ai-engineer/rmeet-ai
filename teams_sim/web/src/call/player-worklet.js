// The call page's speaker (Step 12): voices arrive as 16 kHz PCM16 pieces, one queue per lane (person); all lanes
// are mixed. A lane starts once it has 60 ms queued (or after 100 ms), so pieces arriving a little late never click.
// Played at the AudioContext's rate (16 kHz asked; any other rate: each sample is held, a small fallback).
// Posts ~20 times a second: {levels: {lane: loudness}, playing: bool}. {clear: true} drops everything queued;
// {clear: true, lane: n} drops only that lane (Step 12b: Max, lane 0, is talked over and stops at once).
const START_SAMPLES = 960;             // mechanics (a jitter buffer, not a limit): 60 ms at 16 kHz
const START_WAIT_S = 0.1;

class CallPlayer extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = 16000 / sampleRate;    // source samples per output sample
    this.lanes = new Map();            // lane -> { chunks, pos, queued, started, since, sq, n }
    this.tick = 0;
    this.port.onmessage = (e) => {
      const d = e.data;
      if (d.clear) {
        if (typeof d.lane === "number") this.lanes.delete(d.lane); else this.lanes.clear();
        return;
      }
      const pcm = new Int16Array(d.pcm);
      const f = new Float32Array(pcm.length);
      for (let i = 0; i < pcm.length; i++) f[i] = pcm[i] / 32768;
      let lane = this.lanes.get(d.lane);
      if (!lane) {
        lane = { chunks: [], pos: 0, queued: 0, started: false, since: 0, sq: 0, n: 0 };
        this.lanes.set(d.lane, lane);
      }
      if (!lane.chunks.length && !lane.started) lane.since = currentTime;
      lane.chunks.push(f);
      lane.queued += f.length;
    };
  }

  process(_inputs, outputs) {
    const out = outputs[0][0];
    for (const lane of this.lanes.values()) {
      if (!lane.chunks.length) { lane.started = false; continue; }
      if (!lane.started && lane.queued < START_SAMPLES && currentTime - lane.since < START_WAIT_S) continue;
      lane.started = true;
      for (let i = 0; i < out.length && lane.chunks.length; i++) {
        const c = lane.chunks[0];
        const v = c[Math.floor(lane.pos)];
        out[i] += v;
        lane.sq += v * v;
        lane.n++;
        lane.pos += this.step;
        if (lane.pos >= c.length) {
          lane.pos -= c.length;
          lane.queued -= c.length;
          lane.chunks.shift();
        }
      }
    }
    for (let c = 1; c < outputs[0].length; c++) outputs[0][c].set(out);
    this.tick += out.length;
    if (this.tick >= sampleRate / 20) {
      this.tick = 0;
      const levels = {};
      let playing = false;
      for (const [k, lane] of this.lanes) {
        if (lane.chunks.length) playing = true;
        levels[k] = lane.n ? Math.sqrt(lane.sq / lane.n) : 0;
        lane.sq = 0;
        lane.n = 0;
      }
      this.port.postMessage({ levels, playing });
    }
    return true;
  }
}

registerProcessor("call-player", CallPlayer);
