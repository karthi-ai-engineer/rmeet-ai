// Copies every rendered "Watch Max" clip into the site and writes the list the /watch page is built from.
//
//   npm run sync-videos                 (after rendering clips in product_marketing/feature-videos)
//   npm run sync-videos -- --include-wait   (also publish clips tagged "Wait" in the scripts table)
//
// Source of truth:
//   - clip list, titles, tracks, order: ../research/10-video-scripts.md (the "Contents" table)
//   - rendered files: ../../feature-videos/out/<ID>/<ID>-16x9.mp4 (+ .webm, <ID>-poster.png)
// Output:
//   - public/videos/<ID>/  <ID>-16x9.mp4, <ID>-poster.jpg, <ID>-thumb.jpg (all in git; no WebM)
//   - src/data/videos.json (in git), with each clip's one-line description from src/data/video-notes.json
// Only clips that are rendered are listed; folders of clips that are gone are removed. Duration and "has sound"
// come from ffprobe when it is installed, else from the table (sound = meeting clips). Posters become JPEGs with
// ffmpeg when it is installed, else the PNG is copied as is. No dependencies beyond Node itself.
import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const SITE = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SCRIPTS_MD = resolve(SITE, "../research/10-video-scripts.md");
const OUT = resolve(SITE, "../../feature-videos/out");
const PUBLIC = join(SITE, "public/videos");
const JSON_OUT = join(SITE, "src/data/videos.json");
const NOTES = join(SITE, "src/data/video-notes.json");
const includeWait = process.argv.includes("--include-wait");

const TRACKS = {
  "In the meeting": "meetings",
  "Answers with sources": "answers",
  "Memory you control": "memory",
  "Keeps work moving": "follow",
  "Email & calendar": "mail",
  "You stay in control": "control",
  "For team leads & IT": "leads",
};

// ---------------------------------------------------------------- the scripts table
function readTable() {
  const md = readFileSync(SCRIPTS_MD, "utf8");
  const start = md.indexOf("## Contents");
  if (start < 0) throw new Error(`No "## Contents" table in ${SCRIPTS_MD}`);
  const rows = [];
  for (const line of md.slice(start).split(/\r?\n/).slice(1)) {
    if (line.startsWith("## ")) break;
    if (!line.startsWith("|")) continue;
    const cells = line.split("|").slice(1, -1).map((c) => c.trim());
    const [id, title, set, track, length, , wait] = cells;
    if (!/^[A-Z]\d+$/.test(id ?? "")) continue;   // header and divider rows
    rows.push({
      id,
      title: cleanTitle(title),
      track: TRACKS[track] ?? "brand",
      bestOf: /best-of/.test(set),
      seconds: parseFloat(length) || null,
      wait: /wait/i.test(wait ?? ""),
    });
  }
  return rows;
}

function cleanTitle(s) {
  return s
    .replace(/\(\s*\*\*[^)]*\*\*\s*\)/g, "")    // "(**first sample**)"
    .replace(/\*\*/g, "")
    .replace(/"([^"]*)"/g, "“$1”")      // straight quotes to curly
    .replace(/'/g, "’")
    .replace(/\s+/g, " ")
    .trim();
}

// ---------------------------------------------------------------- one-line descriptions (written by hand)
function readNotes() {
  if (!existsSync(NOTES)) throw new Error(`Missing ${NOTES}`);
  let j;
  try {
    j = JSON.parse(readFileSync(NOTES, "utf8").replace(/^﻿/, ""));
  } catch (e) {
    throw new Error(`${NOTES} is not valid JSON: ${e.message}`);
  }
  if (!j || typeof j !== "object" || Array.isArray(j)) throw new Error(`${NOTES}: expected { "<ID>": { "description": "…" } }`);
  for (const [id, v] of Object.entries(j)) {
    if (!v || typeof v.description !== "string") throw new Error(`${NOTES}: "${id}" needs a "description" string`);
  }
  return j;
}

// ---------------------------------------------------------------- tools
const has = (cmd) => spawnSync(cmd, ["-version"], { stdio: "ignore" }).status === 0;
const HAS_FFPROBE = has("ffprobe");
const HAS_FFMPEG = has("ffmpeg");

function probe(file) {
  if (!HAS_FFPROBE) return null;
  const r = spawnSync("ffprobe", ["-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
    "-of", "json", file], { encoding: "utf8" });
  if (r.status !== 0) return null;
  const j = JSON.parse(r.stdout);
  const v = j.streams.find((s) => s.codec_type === "video");
  return {
    seconds: Math.round(parseFloat(j.format.duration) * 10) / 10,
    sound: j.streams.some((s) => s.codec_type === "audio"),
    width: v?.width ?? 1920,
    height: v?.height ?? 1080,
  };
}

/** true when dest is missing or older than src (or a different size, for plain copies). */
function stale(src, dest, sameSize = false) {
  if (!existsSync(dest)) return true;
  const a = statSync(src), b = statSync(dest);
  return a.mtimeMs > b.mtimeMs || (sameSize && a.size !== b.size);
}

function copy(src, dest) {
  if (!stale(src, dest, true)) return false;
  copyFileSync(src, dest);
  return true;
}

function jpeg(src, dest, width) {
  if (!stale(src, dest)) return false;
  const r = spawnSync("ffmpeg", ["-v", "error", "-y", "-i", src, "-vf", `scale=${width}:-2`, "-q:v", "3", dest]);
  if (r.status !== 0) throw new Error(`ffmpeg could not convert ${src}`);
  return true;
}

// ---------------------------------------------------------------- run
const table = readTable();
const notes = readNotes();
const known = new Set(table.map((r) => r.id));
mkdirSync(PUBLIC, { recursive: true });
mkdirSync(dirname(JSON_OUT), { recursive: true });

const clips = [];
const log = [];
for (const row of table) {
  const dir = join(OUT, row.id);
  const mp4 = join(dir, `${row.id}-16x9.mp4`);
  const webm = join(dir, `${row.id}-16x9.webm`);
  const png = join(dir, `${row.id}-poster.png`);
  if (!existsSync(mp4) || !existsSync(png)) continue;   // not rendered yet: not listed
  if (row.wait && !includeWait) {
    log.push(`${row.id}: rendered but tagged "Wait" in the scripts table, skipped (use --include-wait)`);
    continue;
  }

  const dest = join(PUBLIC, row.id);
  mkdirSync(dest, { recursive: true });
  const changed = [];
  if (copy(mp4, join(dest, `${row.id}-16x9.mp4`))) changed.push("mp4");
  // WebM is not copied: the player plays the MP4 (14 Dec 2026: saves ~120 MB on the site and in git).
  const hasWebm = false;
  void webm;

  let poster, thumb;
  if (HAS_FFMPEG) {
    if (jpeg(png, join(dest, `${row.id}-poster.jpg`), 1920)) changed.push("poster");
    if (jpeg(png, join(dest, `${row.id}-thumb.jpg`), 960)) changed.push("thumb");
    poster = `${row.id}-poster.jpg`;
    thumb = `${row.id}-thumb.jpg`;
  } else {
    if (copy(png, join(dest, `${row.id}-poster.png`))) changed.push("poster");
    poster = thumb = `${row.id}-poster.png`;
  }

  const p = probe(mp4);
  const base = `/videos/${row.id}/`;
  const description = notes[row.id]?.description ?? null;
  if (!description) log.push(`${row.id}: WARNING no description in src/data/video-notes.json`);
  clips.push({
    id: row.id,
    title: row.title,
    track: row.track,
    bestOf: row.bestOf,
    seconds: p?.seconds ?? row.seconds ?? 0,
    sound: p?.sound ?? row.track === "meetings",
    width: p?.width ?? 1920,
    height: p?.height ?? 1080,
    mp4: `${base}${row.id}-16x9.mp4`,
    webm: hasWebm ? `${base}${row.id}-16x9.webm` : null,
    poster: base + poster,
    thumb: base + thumb,
    description,
  });
  log.push(`${row.id}: ${changed.length ? "updated " + changed.join(", ") : "up to date"}`);
}

// rendered folders that are not in the scripts table
if (existsSync(OUT)) {
  for (const name of readdirSync(OUT)) {
    if (/^[A-Z]\d+$/.test(name) && !known.has(name) && existsSync(join(OUT, name, `${name}-16x9.mp4`))) {
      log.push(`${name}: rendered but not in the scripts table, skipped`);
    }
  }
}

// notes for clips that are not in the scripts table
for (const id of Object.keys(notes)) {
  if (!known.has(id)) log.push(`${id}: WARNING description in video-notes.json, but no such clip in the scripts table`);
}

// remove folders of clips that are no longer listed
const listed = new Set(clips.map((c) => c.id));
for (const name of readdirSync(PUBLIC)) {
  if (!listed.has(name)) {
    rmSync(join(PUBLIC, name), { recursive: true, force: true });
    log.push(`${name}: removed from the site`);
  }
}

writeFileSync(JSON_OUT, JSON.stringify({ clips }, null, 2) + "\n", "utf8");
for (const l of log) console.log("  " + l);
if (!HAS_FFPROBE) console.log("  (ffprobe not found: durations and sound come from the scripts table)");
if (!HAS_FFMPEG) console.log("  (ffmpeg not found: posters copied as PNG)");
console.log(`sync-videos: ${clips.length} clip(s) listed in src/data/videos.json`);
