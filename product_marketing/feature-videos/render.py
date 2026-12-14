"""Render a Max feature clip frame by frame: seek(t) -> 2 painted frames -> PNG screenshot -> ffmpeg.

Every frame is a pure function of t, so frames can be drawn in any order, on several pages at once, and the same
t always gives the same picture (software rendering, --disable-gpu). Camera motion blur: frames where the picture
moves get a few sub-frames inside a half-frame shutter, averaged.

Needs the dev server (npm run dev, port 4600). Run with the repo's venv:
  ..\\..\\.venv\\Scripts\\python.exe render.py C1                 full render: mp4, webm, gif, poster, sheet
  ..\\..\\.venv\\Scripts\\python.exe render.py C1 --from 8 --to 11 --scale 0.5   quick partial mp4
  ..\\..\\.venv\\Scripts\\python.exe render.py C1 --stills 2.5,6.8,10.2         single PNG frames to review
  ..\\..\\.venv\\Scripts\\python.exe render.py C1 --check                       determinism check (hashes)
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import ctypes
import hashlib
import io
import math
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
BELOW_NORMAL = 0x00004000
BROWSER_ARGS = [
    "--disable-gpu",                 # software rendering: identical frames every run
    "--force-color-profile=srgb",
    "--disable-lcd-text",            # greyscale text anti-aliasing (no colour fringes)
    "--hide-scrollbars",
    "--mute-audio",
]


def lower_priority() -> None:
    """Below-normal priority for this process; children (browsers, ffmpeg) inherit it."""
    if sys.platform == "win32":
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), BELOW_NORMAL)


def popen(args: list[str], **kw) -> subprocess.Popen:
    flags = BELOW_NORMAL if sys.platform == "win32" else 0
    # ffmpeg reads the keyboard (stdin) for "q to quit" unless told otherwise; when stdin is an inherited pipe it can
    # wait there forever (M2's sound mix hung 40+ min in a batch, 11 Dec 2026). Calls that feed frames pass stdin=PIPE.
    kw.setdefault("stdin", subprocess.DEVNULL)
    return subprocess.Popen(args, creationflags=flags, **kw)


def run(args: list[str]) -> None:
    p = popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, err = p.communicate()
    if p.returncode != 0:
        sys.exit(f"ffmpeg failed: {' '.join(args)}\n{err.decode(errors='replace')[-2000:]}")


# ---------------------------------------------------------------------------------------------- one page
class Worker:
    def __init__(self, pw, url: str, scale: float):
        self.pw, self.url, self.scale = pw, url, scale

    async def open(self) -> dict:
        self.browser = await self.pw.chromium.launch(channel="msedge", headless=True, args=BROWSER_ARGS)
        self.ctx = await self.browser.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=self.scale,
                                                  reduced_motion="no-preference")
        self.page = await self.ctx.new_page()
        errors: list[str] = []
        self.page.on("pageerror", lambda e: errors.append(str(e)))
        await self.page.goto(self.url, wait_until="load")
        await self.page.wait_for_function("window.clipReady !== undefined", timeout=60000)
        await self.page.evaluate("window.clipReady")
        info = await self.page.evaluate("({ ...window.clipInfo, duration: window.clipDuration })")
        if (info["w"], info["h"]) != (1920, 1080):
            await self.page.set_viewport_size({"width": info["w"], "height": info["h"]})
            await self.page.evaluate("window.clipReady")
        self.cdp = await self.ctx.new_cdp_session(self.page)
        self.w, self.h = int(round(info["w"] * self.scale)), int(round(info["h"] * self.scale))
        # warm up: seek frame 0 twice
        for _ in range(2):
            await self.page.evaluate("t => window.seek(t)", 0)
        if errors:
            raise RuntimeError("page errors: " + "; ".join(errors))
        return info

    # The dev server reloads the page when files change while a render runs (a clip added to src/clips/index.ts, another
    # clip edited). Every frame is a pure function of t, so after a reload: wait until the clip is ready again and draw
    # the same t again. Both png() and frame() (motion blur: several sub-frames) retry as a whole.
    RELOAD_SIGNS = ("context was destroyed", "navigation", "clipReady", "Target page, context or browser has been closed")

    async def _recover(self, t: float) -> None:
        print(f"  page reloaded at {t / 1000:.3f} s, waiting and drawing it again", flush=True)
        await self.page.wait_for_load_state("load")
        await self.page.wait_for_function("window.clipReady !== undefined", timeout=60000)
        await self.page.evaluate("window.clipReady")
        for _ in range(2):
            await self.page.evaluate("t => window.seek(t)", 0)

    async def _retry(self, t: float, make):
        for attempt in range(4):
            try:
                return await make()
            except Exception as e:  # noqa: BLE001  (playwright raises plain Error on a destroyed context)
                if attempt == 3 or not any(k in str(e) for k in self.RELOAD_SIGNS):
                    raise
                await self._recover(t)
        raise RuntimeError("unreachable")

    async def png(self, t: float, fresh: bool = True) -> bytes:
        return await self._retry(t, lambda: self._png(t, fresh))

    async def _png(self, t: float, fresh: bool = True) -> bytes:
        # Draw one compositor frame with the scene hidden first. Without it Chrome reuses layers (and their raster
        # scale) from the frame before, so blurs and edges came out 1-4 levels different depending on which frame
        # was drawn last: --check failed. A tiny screenshot is what forces that hidden frame to really be drawn.
        # (fresh=False for the 2nd+ motion-blur sub-frame: same order every time, so still deterministic)
        if fresh:
            await self.page.evaluate("document.getElementById('st-root').style.visibility = 'hidden'")
            await self.cdp.send("Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True,
                                                           "clip": {"x": 0, "y": 0, "width": 8, "height": 8, "scale": 1}})
            await self.page.evaluate("document.getElementById('st-root').style.visibility = ''")
        await self.page.evaluate("t => window.seek(t)", t)
        r = await self.cdp.send("Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True})
        return base64.b64decode(r["data"])

    async def frame(self, t: float, fps: float, blur: dict | None) -> np.ndarray:
        """The frame at t as an RGB array; averaged sub-frames while the picture moves (camera motion blur)."""
        return await self._retry(t, lambda: self._frame(t, fps, blur))

    async def _frame(self, t: float, fps: float, blur: dict | None) -> np.ndarray:
        samples = 1
        if blur:
            speed = await self.page.evaluate("t => window.motionAt(t)", t) * self.scale * (60.0 / fps)
            streak = speed * blur["shutter"]
            if streak >= blur["minPxPerFrame"]:
                samples = int(min(blur["maxSamples"], max(2, math.ceil(streak / blur["pxPerSample"]))))
        if samples == 1:
            return decode(await self._png(t))
        shutter_ms = blur["shutter"] * 1000.0 / fps
        acc = None
        for k in range(samples):
            tk = max(0.0, t + (k / (samples - 1) - 0.5) * shutter_ms)
            a = decode(await self._png(tk, fresh=k == 0)).astype(np.float32)
            acc = a if acc is None else acc + a
        return np.clip(np.rint(acc / samples), 0, 255).astype(np.uint8)

    async def close(self) -> None:
        await self.browser.close()


def decode(png: bytes) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGB"))


# ---------------------------------------------------------------------------------------------- sound
LOUD = {"lufs": -16.0, "tp": -1.0}      # broadcast level for the web: -16 LUFS integrated, true peak at most -1 dBTP


def loudness(wav: Path) -> tuple[float, float]:
    """(integrated LUFS, true peak dBTP) of a file, from ffmpeg's EBU R128 scanner."""
    p = popen(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af", "ebur128=peak=true", "-f", "null", "-"],
              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, err = p.communicate()
    txt = err.decode(errors="replace")
    summary = txt[txt.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summary).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary).group(1))
    return i, tp


def mix_audio(info: dict, work: Path, dur_s: float, start_s: float = 0.0) -> Path | None:
    """The clip's sound cues mixed on one timeline (48 kHz stereo), then one gain to -16 LUFS; a limiter only if the
    peaks would pass -1 dBTP. Returns the WAV, or None for a silent clip. Cue times come from the clip (ms)."""
    cues = info.get("audio") or []
    if not cues:
        return None
    args = ["ffmpeg", "-y", "-v", "error"]
    parts, labels = [], []
    for k, c in enumerate(cues):
        src = HERE / "public" / c["src"]
        if not src.is_file():
            sys.exit(f"sound file missing: {src} (run tools/make_voice.py)")
        args += ["-i", str(src)]
        parts.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={c.get('gainDb', 0)}dB,"
                     f"adelay=delays={int(round(c['at']))}:all=1[a{k}]")
        labels.append(f"[a{k}]")
    graph = ";".join(parts) + f";{''.join(labels)}amix=inputs={len(cues)}:normalize=0:duration=longest,apad,atrim=0:{info['duration'] / 1000:.3f}[m]"
    raw = work / "sound-raw.wav"
    run(args + ["-filter_complex", graph, "-map", "[m]", "-c:a", "pcm_s24le", str(raw)])
    i, tp = loudness(raw)
    gain = LOUD["lufs"] - i
    chain = f"volume={gain:.2f}dB"
    if tp + gain > LOUD["tp"] - 0.3:          # keep a little room: the encoders add a few tenths of a dB
        chain += f",alimiter=limit={10 ** ((LOUD['tp'] - 0.5) / 20):.4f}:attack=5:release=60:level=disabled"
    full = work / "sound.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", chain, "-c:a", "pcm_s24le", str(full)])
    i2, tp2 = loudness(full)
    print(f"  sound: {len(cues)} cues, mix {i:.1f} LUFS -> {i2:.1f} LUFS, true peak {tp2:.1f} dBTP", flush=True)
    if start_s > 0 or dur_s < info["duration"] / 1000 - 1e-3:
        part = work / "sound-part.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(full), "-af", f"atrim={start_s:.4f}:{start_s + dur_s:.4f},asetpts=PTS-STARTPTS",
             "-c:a", "pcm_s24le", str(part)])
        return part
    return full


# ---------------------------------------------------------------------------------------------- outputs
GIF = {"maxMB": 3.0, "ladder": [(720, 15, 128), (720, 12, 128), (640, 12, 128), (640, 10, 128), (640, 10, 96)], "bayer": 5}   # MP4 / WebM keep full quality


def encode_outputs(master: Path, out: Path, name: str, fps: float, formats: set[str], w: int, sound: Path | None = None) -> None:
    color = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    yuv = "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p"
    if "mp4" in formats:
        print("  mp4 (H.264, CRF 18)...", flush=True)
        a_in = ["-i", str(sound)] if sound else []
        a_out = ["-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"] if sound else []
        run(["ffmpeg", "-y", "-v", "error", "-i", str(master), *a_in, "-vf", yuv, "-c:v", "libx264", "-preset", "slow", "-crf", "18",
             "-profile:v", "high", "-threads", "4", *color, *a_out, "-movflags", "+faststart", str(out / f"{name}.mp4")])
    if "webm" in formats:
        print("  webm (VP9)...", flush=True)
        a_in = ["-i", str(sound)] if sound else []
        a_out = ["-map", "0:v", "-map", "1:a", "-c:a", "libopus", "-b:a", "128k", "-shortest"] if sound else []
        run(["ffmpeg", "-y", "-v", "error", "-i", str(master), *a_in, "-vf", yuv, "-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0",
             "-deadline", "good", "-cpu-used", "3", "-row-mt", "1", "-tile-columns", "2", "-threads", "4", *color, *a_out,
             str(out / f"{name}.webm")])
    if "gif" in formats:
        # silent GIF, two-pass palette with an ordered (bayer) dither: no banding on shadows and blurs, and it
        # compresses far better than error diffusion. Steps down the ladder until the file is <= GIF["maxMB"].
        pal = master.parent / "palette.png"
        gif = out / f"{name.split('-')[0]}.gif"
        for gw0, gfps, colors in GIF["ladder"]:
            gw = min(gw0, w)
            base = f"fps={gfps},scale={gw}:-1:flags=lanczos"
            print(f"  gif ({gw} wide, {gfps} fps, {colors} colours)...", flush=True)
            run(["ffmpeg", "-y", "-v", "error", "-i", str(master), "-vf", f"{base},palettegen=stats_mode=full:max_colors={colors}", str(pal)])
            run(["ffmpeg", "-y", "-v", "error", "-i", str(master), "-i", str(pal), "-lavfi",
                 f"{base}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale={GIF['bayer']}:diff_mode=rectangle", "-loop", "0", str(gif)])
            if gif.stat().st_size <= GIF["maxMB"] * 1e6:
                break


def contact_sheet(frames: list[tuple[float, np.ndarray]], path: Path, title: str) -> None:
    cols = 4
    tw, th = 480, 270
    rows = math.ceil(len(frames) / cols)
    pad, label = 16, 26
    W = cols * tw + (cols + 1) * pad
    H = 56 + rows * (th + label + pad) + pad
    sheet = Image.new("RGB", (W, H), (236, 238, 243))
    d = ImageDraw.Draw(sheet)
    try:
        f1 = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 22)
        f2 = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 15)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    d.text((pad, 16), title, fill=(20, 22, 27), font=f1)
    for i, (t, arr) in enumerate(frames):
        x = pad + (i % cols) * (tw + pad)
        y = 56 + (i // cols) * (th + label + pad)
        sheet.paste(Image.fromarray(arr).resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x, y + th + 4), f"{t / 1000:.2f} s", fill=(58, 61, 70), font=f2)
    sheet.save(path)


# ---------------------------------------------------------------------------------------------- render
async def render(args) -> None:
    url = f"{args.url.rstrip('/')}/clip/{args.clip}"
    out = HERE / "out" / args.clip
    out.mkdir(parents=True, exist_ok=True)
    work = out / ".work"
    work.mkdir(exist_ok=True)
    async with async_playwright() as pw:
        workers = [Worker(pw, url, args.scale) for _ in range(args.workers)]
        infos = await asyncio.gather(*(w.open() for w in workers))
        info = infos[0]
        dur, fps = info["duration"], args.fps
        blur = None if args.no_blur else info["blur"]
        W, H = workers[0].w, workers[0].h

        # ---- stills
        if args.stills:
            sdir = out / "stills"
            sdir.mkdir(exist_ok=True)
            times = [float(x) * 1000 for x in args.stills.split(",") if x.strip()]
            for i, t in enumerate(times):
                arr = await workers[i % len(workers)].frame(t, fps, blur)
                p = sdir / f"{args.clip}-{t / 1000:06.2f}s.png"
                Image.fromarray(arr).save(p)
                print(p)
            for w in workers:
                await w.close()
            return

        # ---- which frames
        n_total = int(math.floor(dur / 1000 * fps + 1e-6))
        f0 = 0 if args.start is None else int(round(args.start * fps))
        f1 = n_total if args.end is None else min(n_total, int(round(args.end * fps)))
        partial = args.start is not None or args.end is not None
        idx = list(range(f0, f1))
        tag = "" if args.scale == 1 else f"-{args.scale:g}x"
        name = f"{args.clip}-16x9{tag}" if info["format"] == "16x9" else f"{args.clip}-{info['format']}{tag}"
        master = work / f"{name}-master.mkv"
        print(f"{args.clip}: {len(idx)} frames at {fps:g} fps, {W}x{H}, {len(workers)} pages, motion blur {'on' if blur else 'off'}",
              flush=True)

        ff = popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", f"{fps:g}",
                    "-i", "-", "-c:v", "ffv1", "-level", "3", "-slices", "4", "-threads", "4", str(master)], stdin=subprocess.PIPE)

        keep_t = {} if partial else {t: None for t in info["sheet"] + [info["poster"]]}
        keep_i = {int(round(t / 1000 * fps)): t for t in keep_t}
        kept: dict[float, np.ndarray] = {}
        done: dict[int, np.ndarray] = {}
        queue: asyncio.Queue[int] = asyncio.Queue()
        for i in idx:
            queue.put_nowait(i)
        t0 = time.time()
        nxt = f0
        written = 0
        cond = asyncio.Condition()

        async def run_worker(w: Worker):
            while True:
                try:
                    i = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return
                arr = await w.frame(i * 1000.0 / fps, fps, blur)
                async with cond:
                    done[i] = arr
                    cond.notify_all()

        async def writer():
            nonlocal nxt, written
            loop = asyncio.get_running_loop()
            while nxt < f1:
                async with cond:
                    await cond.wait_for(lambda: nxt in done)
                    arr = done.pop(nxt)
                if nxt in keep_i:
                    kept[keep_i[nxt]] = arr
                await loop.run_in_executor(None, ff.stdin.write, arr.tobytes())
                nxt += 1
                written += 1
                if written % 60 == 0 or nxt == f1:
                    el = time.time() - t0
                    print(f"  {written}/{len(idx)} frames  {el:5.0f} s  ({written / el:.1f} fps)", flush=True)

        await asyncio.gather(writer(), *(run_worker(w) for w in workers))
        ff.stdin.close()
        ff.wait()
        for w in workers:
            await w.close()
        if ff.returncode != 0:
            sys.exit("ffmpeg (master) failed")
        print(f"  frames done in {time.time() - t0:.0f} s", flush=True)

    if partial:
        pdir = out / "parts"
        pdir.mkdir(exist_ok=True)
        pname = f"{name}-{f0 / fps:.2f}-{f1 / fps:.2f}"
        sound = mix_audio(info, work, (f1 - f0) / fps, f0 / fps)
        encode_outputs(master, pdir, pname, fps, {"mp4"}, W, sound)
        print(pdir / f"{pname}.mp4")
        return

    if args.gif_only:          # only the (silent) GIF, e.g. from a quick --scale 0.5 --fps 30 pass
        encode_outputs(master, out, name, fps, {"gif"}, W)
        shutil.rmtree(work, ignore_errors=True)
        print(f"  {args.clip}.gif {(out / f'{args.clip}.gif').stat().st_size / 1e6:.2f} MB")
        return
    sound = mix_audio(info, work, len(idx) / fps)
    encode_outputs(master, out, name, fps, {"mp4", "webm", "gif"}, W, sound)
    if info["poster"] in kept:
        Image.fromarray(kept[info["poster"]]).save(out / f"{args.clip}-poster.png")
    sheet = [(t, kept[t]) for t in info["sheet"] if t in kept]
    contact_sheet(sheet, out / f"{args.clip}-sheet.png", f"{args.clip} · {info['title']} · contact sheet")
    if not args.keep_master:
        shutil.rmtree(work, ignore_errors=True)
    for f in sorted(out.iterdir()):
        if f.is_file():
            print(f"  {f.name:28s} {f.stat().st_size / 1e6:7.2f} MB")


async def check(args) -> None:
    """Render sampled frames on two separate browsers (second one in shuffled order), compare hashes."""
    url = f"{args.url.rstrip('/')}/clip/{args.clip}"
    async with async_playwright() as pw:
        a, b = Worker(pw, url, args.scale), Worker(pw, url, args.scale)
        info, _ = await asyncio.gather(a.open(), b.open())
        dur = info["duration"]
        rnd = random.Random(20261209)
        times = sorted(set([round(t) for t in info["sheet"]] + [round(rnd.uniform(0, dur) / (1000 / 60)) * (1000 / 60) for _ in range(8)]))
        times = times[:20]
        ha = {}
        for t in times:
            ha[t] = hashlib.sha256(decode(await a.png(t)).tobytes()).hexdigest()
        order = times[:]
        rnd.shuffle(order)
        hb = {}
        for t in order:
            hb[t] = hashlib.sha256(decode(await b.png(t)).tobytes()).hexdigest()
        # and the first page again, after jumping around
        hc = {}
        for t in reversed(times):
            hc[t] = hashlib.sha256(decode(await a.png(t)).tobytes()).hexdigest()
        # motion-blurred frames (sub-frames after the first skip the fresh-frame reset): A and B must agree too
        mb = {}
        moving = []
        for k in range(0, int(dur), 50):
            if (await a.page.evaluate("t => window.motionAt(t)", k)) * info["blur"]["shutter"] >= 8:
                moving.append(k)
        moving = moving[:: max(1, len(moving) // 3)][:3]
        for t in moving:
            fa = hashlib.sha256((await a.frame(t, 60, info["blur"])).tobytes()).hexdigest()
            fb = hashlib.sha256((await b.frame(t, 60, info["blur"])).tobytes()).hexdigest()
            mb[t] = (fa, fb)
        await a.close(); await b.close()
    for t, (fa, fb) in mb.items():
        print(f"  {'ok  ' if fa == fb else 'DIFF'} {t / 1000:7.3f} s  motion-blurred  {fa[:16]}")
    times_ok = all(fa == fb for fa, fb in mb.values())
    same = sum(1 for t in times if ha[t] == hb[t] == hc[t])
    for t in times:
        mark = "ok  " if ha[t] == hb[t] == hc[t] else "DIFF"
        print(f"  {mark} {t / 1000:7.3f} s  {ha[t][:16]}")
    print(f"check: {same} of {len(times)} frames identical (2 browsers, shuffled order, re-seek); "
          f"{sum(fa == fb for fa, fb in mb.values())} of {len(mb)} motion-blurred frames identical")
    if same != len(times) or not times_ok:
        sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser(description="Render a Max feature clip to MP4 / WebM / GIF / poster / contact sheet.")
    ap.add_argument("clip", help="clip id, e.g. C1")
    ap.add_argument("--fps", type=float, default=60)
    ap.add_argument("--scale", type=float, default=1.0, help="device scale: 1 = 1920x1080, 0.5 = quick 960x540")
    ap.add_argument("--from", dest="start", type=float, help="start time in s (partial render: mp4 only, in out/<clip>/parts)")
    ap.add_argument("--to", dest="end", type=float, help="end time in s")
    ap.add_argument("--workers", type=int, default=3, help="parallel pages (2-4)")
    ap.add_argument("--stills", help="comma-separated times in s: save those frames as PNG to out/<clip>/stills")
    ap.add_argument("--check", action="store_true", help="determinism check: ~20 frames twice, compare hashes")
    ap.add_argument("--no-blur", action="store_true", help="no camera motion blur")
    ap.add_argument("--gif-only", action="store_true", help="write only the GIF (try --scale 0.5 --fps 30: the GIF is 720 wide, 15 fps at most)")
    ap.add_argument("--keep-master", action="store_true", help="keep the lossless master (out/<clip>/.work)")
    ap.add_argument("--url", default="http://localhost:4600")
    args = ap.parse_args()
    args.workers = max(1, min(4, args.workers))
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH")
    lower_priority()
    asyncio.run(check(args) if args.check else render(args))


if __name__ == "__main__":
    main()
