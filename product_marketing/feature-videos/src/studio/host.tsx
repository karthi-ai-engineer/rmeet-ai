// The two pages around a clip.
// ClipPage: only the frame at full size, for the renderer: window.seek(ms) draws the frame at t and resolves after
//   two painted frames; window.clipDuration (ms); window.clipReady (fonts, images, measures); window.motionAt(t)
//   (how far the picture moves in one 1/60 s frame, in output px at scale 1, for camera motion blur).
// PreviewPage: the frame scaled to fit + scrubber + play/pause + time readout, for review.
import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { CLIPS } from "../clips";
import { motionAt } from "./clip";
import { FORMATS, Frame, type FormatId } from "./frame";
import { KIT } from "./kit";
import { whenReady } from "./measure";

declare global {
  interface Window {
    seek?: (ms: number) => Promise<number>;
    clipDuration?: number;
    clipReady?: Promise<void>;
    motionAt?: (ms: number) => number;
    clipInfo?: { id: string; title: string; format: FormatId; w: number; h: number; sheet: number[]; poster: number; beats: { at: number; name: string }[];
      blur: { shutter: number; minPxPerFrame: number; maxSamples: number; pxPerSample: number };
      audio: { src: string; at: number; gainDb?: number }[] };
  }
}

const raf = () => new Promise<void>((r) => requestAnimationFrame(() => r()));

function formatFromUrl(ok: FormatId[]): FormatId {
  const f = new URLSearchParams(location.search).get("format") as FormatId | null;
  return f && ok.includes(f) ? f : ok[0];
}

export function ClipPage({ id }: { id: string }) {
  const clip = CLIPS[id];
  const [format] = useState<FormatId>(() => formatFromUrl(clip.formats));
  const [t, setT] = useState(() => Number(new URLSearchParams(location.search).get("t") ?? 0));
  const F = FORMATS[format];

  useEffect(() => {
    const scale = F.w / F.uw;
    window.clipDuration = clip.duration;
    window.clipInfo = { id: clip.id, title: clip.title, format, w: F.w, h: F.h, sheet: clip.sheet, poster: clip.poster, beats: clip.beats, blur: KIT.motionBlur, audio: clip.audio ?? [] };
    window.motionAt = (ms: number) => motionAt(ms) * scale;
    window.seek = async (ms: number) => {
      const v = Math.max(0, Math.min(clip.duration, ms));
      // (render.py first draws one hidden frame, so every frame is built fresh: see Worker.png there)
      flushSync(() => setT(v));
      await raf(); await raf();
      return v;
    };
    window.clipReady = whenReady();
  }, [clip, format, F]);

  return (
    <div id="st-root"><Frame format={format} track={clip.track}><clip.Scene t={t} format={format} /></Frame></div>
  );
}

export function PreviewPage({ id }: { id: string }) {
  const clip = CLIPS[id];
  const [format] = useState<FormatId>(() => formatFromUrl(clip.formats));
  const F = FORMATS[format];
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [fit, setFit] = useState(0.5);
  const box = useRef<HTMLDivElement>(null);
  const raf0 = useRef(0);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setFit(e.contentRect.width / F.w));
    ro.observe(el);
    return () => ro.disconnect();
  }, [F.w]);

  // sound in the preview (review only; the video's sound is mixed by render.py): each cue starts at its time
  const sounds = useRef<{ el: HTMLAudioElement; timer: number }[]>([]);
  const hush = useCallback(() => {
    for (const s of sounds.current) { clearTimeout(s.timer); s.el.pause(); }
    sounds.current = [];
  }, []);
  const stop = useCallback(() => { cancelAnimationFrame(raf0.current); setPlaying(false); hush(); }, [hush]);
  const play = useCallback((from: number) => {
    cancelAnimationFrame(raf0.current);
    hush();
    for (const c of clip.audio ?? []) {
      const el = new Audio(`/${c.src}`);
      el.volume = Math.min(1, Math.pow(10, (c.gainDb ?? 0) / 20));
      const wait = c.at - from;
      if (wait >= 0) sounds.current.push({ el, timer: window.setTimeout(() => el.play().catch(() => undefined), wait) });
      else { el.currentTime = -wait / 1000; sounds.current.push({ el, timer: 0 }); el.play().catch(() => undefined); }
    }
    const start = performance.now() - from;
    setPlaying(true);
    const tick = (now: number) => {
      const nt = Math.min(clip.duration, now - start);
      setT(nt);
      if (nt < clip.duration) raf0.current = requestAnimationFrame(tick);
      else setPlaying(false);
    };
    raf0.current = requestAnimationFrame(tick);
  }, [clip.duration, clip.audio, hush]);
  const toggle = useCallback(() => (playing ? stop() : play(t >= clip.duration ? 0 : t)), [playing, stop, play, t, clip.duration]);
  const step = useCallback((ms: number) => { stop(); setT((v) => Math.max(0, Math.min(clip.duration, v + ms))); }, [stop, clip.duration]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement && e.key !== " ") return;
      if (e.key === " ") { e.preventDefault(); toggle(); }
      else if (e.key === "ArrowRight") { e.preventDefault(); step(e.shiftKey ? 1000 : 1000 / 60); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); step(e.shiftKey ? -1000 : -1000 / 60); }
      else if (e.key === "Home") { e.preventDefault(); stop(); setT(0); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggle, step, stop]);
  useEffect(() => () => { cancelAnimationFrame(raf0.current); hush(); }, [hush]);

  return (
    <div className="pv">
      <header className="pv-head">
        <h1><span>{clip.id}</span>{clip.title}</h1>
        <p>{F.w}×{F.h} · {(clip.duration / 1000).toFixed(2)} s · track {clip.track}. Space = play / pause, ← → = one frame (Shift = 1 s).</p>
      </header>
      <div className="pv-stage" ref={box} style={{ aspectRatio: `${F.w} / ${F.h}` }}>
        <div style={{ width: F.w, height: F.h, transform: `scale(${fit})`, transformOrigin: "0 0" }}>
          <Frame format={format} track={clip.track}><clip.Scene t={t} format={format} /></Frame>
        </div>
      </div>
      <div className="pv-ctrl">
        <button type="button" className="pv-btn" onClick={toggle} aria-label={playing ? "Pause" : "Play"}>{playing ? "Pause" : "Play"}</button>
        <input className="pv-scrub" type="range" min={0} max={clip.duration} step={1000 / 60} value={t} aria-label="Time"
          onChange={(e) => { stop(); setT(Number(e.currentTarget.value)); }} />
        <output className="pv-t">{(t / 1000).toFixed(2)} s</output>
      </div>
      <ol className="pv-beats">
        {clip.beats.map((b) => (
          <li key={b.at}><button type="button" onClick={() => { stop(); setT(b.at); }} className={t >= b.at ? "on" : undefined}>
            <b>{(b.at / 1000).toFixed(2)}</b> {b.name}</button></li>
        ))}
      </ol>
    </div>
  );
}
