"""Review pack: check a clip BEFORE the slow final render.

Takes a frame every --step seconds straight from the studio (no video encode), and lines them up with what is
heard at that moment (the clip's voice lines, from <ID>.audio.json with exact sentence times). Writes:
  out/<ID>/review/storyboard-01.png ...   12 frames per page; under each frame: its time + the words being spoken
  out/<ID>/review/review.md               every voice line with start/end, then frame by frame what is seen/heard
A reviewer reads the storyboard pages in order (eyes) next to the spoken lines (ears). Fix, run again, and only
render.py the clip once the pack is approved.

Needs the dev server (npm run dev, port 4600). From the feature-videos folder:
  ..\\..\\.venv\\Scripts\\python.exe tools\\review_pack.py C1            (every 0.5 s)
  ..\\..\\.venv\\Scripts\\python.exe tools\\review_pack.py C1 --step 0.25
"""
from __future__ import annotations

import argparse
import asyncio
import io
import json
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import render  # noqa: E402  (Worker, lower_priority)

COLS, ROWS = 4, 3
TILE_W = 480
CAPTION_H = 74


def font(size: int) -> ImageFont.ImageFont:
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def voice_lines(clip: str, info: dict) -> list[dict]:
    """Every spoken sentence with absolute times (ms), from the clip's audio cues + <ID>.audio.json."""
    path = HERE / "src" / "clips" / f"{clip}.audio.json"
    if not path.exists():
        return []
    files = {v["file"]: v for v in json.loads(path.read_text(encoding="utf-8")).values()}
    out = []
    for cue in info.get("audio") or []:
        entry = files.get(cue["src"])
        if not entry:
            continue
        for s in entry.get("sentences", []):
            out.append({"from": cue["at"] + s["from"], "to": cue["at"] + s["to"],
                        "who": entry.get("who", "?"), "text": s["text"]})
    return sorted(out, key=lambda x: x["from"])


def heard_at(lines: list[dict], t: float) -> str:
    now = [f'{x["who"]}: "{x["text"]}"' for x in lines if x["from"] <= t <= x["to"]]
    return " / ".join(now) if now else "(silence)"


async def grab(clip: str, url: str, step: float) -> tuple[dict, list[tuple[float, Image.Image]]]:
    async with async_playwright() as pw:
        w = render.Worker(pw, f"{url.rstrip('/')}/clip/{clip}", 0.5)
        info = await w.open()
        dur = info["duration"]
        frames, t = [], 0.0
        while t <= dur:
            img = Image.open(io.BytesIO(await w.png(t))).convert("RGB").resize((TILE_W, TILE_W * 9 // 16))
            frames.append((t, img))
            t += step * 1000
        await w.close()
    return info, frames


def sec(ms: float) -> str:
    return f"{ms / 1000:5.2f}s"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("--step", type=float, default=0.5, help="seconds between frames")
    ap.add_argument("--url", default="http://localhost:4600")
    a = ap.parse_args()
    render.lower_priority()
    info, frames = asyncio.run(grab(a.clip, a.url, a.step))
    lines = voice_lines(a.clip, info)

    out = HERE / "out" / a.clip / "review"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("storyboard-*.png"):
        old.unlink()

    th = TILE_W * 9 // 16
    f_time, f_text = font(17), font(14)
    per = COLS * ROWS
    for p in range(0, len(frames), per):
        page = Image.new("RGB", (COLS * TILE_W, ROWS * (th + CAPTION_H)), "white")
        d = ImageDraw.Draw(page)
        for i, (t, img) in enumerate(frames[p:p + per]):
            x, y = (i % COLS) * TILE_W, (i // COLS) * (th + CAPTION_H)
            page.paste(img, (x, y))
            d.text((x + 8, y + th + 4), sec(t).strip(), fill="black", font=f_time)
            words = textwrap.wrap(heard_at(lines, t), 62)[:3]
            for k, ln in enumerate(words):
                d.text((x + 8, y + th + 24 + k * 16), ln, fill=(90, 90, 90), font=f_text)
        page.save(out / f"storyboard-{p // per + 1:02d}.png")

    md = [f"# Review pack: {a.clip}", "", f"Duration {sec(info['duration']).strip()}, a frame every {a.step} s,"
          f" {len(frames)} frames, {(len(frames) + per - 1) // per} storyboard pages.", "", "## What is heard", ""]
    md += [f"- {sec(x['from'])} to {sec(x['to'])} · {x['who']}: \"{x['text']}\"" for x in lines] or ["- (no voice)"]
    md += ["", "## Frame by frame", "", "| time | heard |", "|---|---|"]
    md += [f"| {sec(t).strip()} | {heard_at(lines, t)} |" for t, _ in frames]
    (out / "review.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"review pack: {out} ({len(frames)} frames, {len(lines)} voice lines)")


if __name__ == "__main__":
    main()
