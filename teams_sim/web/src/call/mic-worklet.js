// The call page's mic (Step 12): the browser's mic audio -> 16 kHz mono PCM16 in 20 ms frames (320 samples, 640
// bytes), posted to the page with the frame's loudness. The page asks for a 16 kHz AudioContext; if the browser runs
// it at another rate, this averages the input down to 16 kHz (a small resampler fallback).
// Muted ({muted: true}): frames keep coming, but silent, so Max's lane still sees the quiet (ends the sentence).
class MicFrames extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / 16000;      // input samples per output sample (1 at 16 kHz)
    this.phase = 0;
    this.acc = 0;
    this.cnt = 0;
    this.last = 0;
    this.frame = new Int16Array(320);
    this.n = 0;
    this.sq = 0;
    this.muted = false;
    this.port.onmessage = (e) => {
      if (e.data && typeof e.data.muted === "boolean") this.muted = e.data.muted;
    };
  }

  out(v) {
    this.sq += v * v;
    const s = this.muted ? 0 : Math.max(-1, Math.min(1, v));
    this.frame[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
    if (this.n === 320) {
      const level = Math.sqrt(this.sq / 320);
      this.port.postMessage({ frame: this.frame.buffer, level }, [this.frame.buffer]);
      this.frame = new Int16Array(320);
      this.n = 0;
      this.sq = 0;
    }
  }

  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    if (this.step === 1) {
      for (let i = 0; i < ch.length; i++) this.out(ch[i]);
      return true;
    }
    for (let i = 0; i < ch.length; i++) {
      this.acc += ch[i];
      this.cnt++;
      this.phase += 1;
      while (this.phase >= this.step) {
        this.phase -= this.step;
        if (this.cnt) this.last = this.acc / this.cnt;   // the average of the input samples it stands for
        this.out(this.last);
        this.acc = 0;
        this.cnt = 0;
      }
    }
    return true;
  }
}

registerProcessor("mic-frames", MicFrames);
