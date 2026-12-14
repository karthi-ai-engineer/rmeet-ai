// Max app › Knowledge (everyone): search what Max has read, as the person being played (only what they may see),
// plus what Max has read so far. Real mode only: talks to Max through the simulator (/api/max/*).
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Badge, Button, SearchBox, Spinner, Text, Tooltip, makeStyles, mergeClasses, tokens } from "@fluentui/react-components";
import {
  ArrowSync16Regular,
  Channel24Regular,
  Chat24Regular,
  ChevronDown16Regular,
  ChevronRight16Regular,
  LockClosed12Regular,
  PlugDisconnected20Regular,
  Search20Regular,
  Search24Regular,
} from "@fluentui/react-icons";
import {
  ApiError, SHOWCASE, api, fileTime,
  type KnowledgeHit, type KnowledgeLocation, type KnowledgeStatus, type World,
} from "./api";
import { FileIcon, kindOf } from "./ChannelTabs";
import { personName } from "./ui";

const rise = { from: { opacity: 0, transform: "translateY(4px)" }, to: { opacity: 1, transform: "none" } };

const useStyles = makeStyles({
  layout: { display: "grid", gridTemplateColumns: "minmax(0, 1fr) 320px", gap: "20px", alignItems: "start" },
  card: { backgroundColor: tokens.colorNeutralBackground1, borderRadius: tokens.borderRadiusXLarge, boxShadow: tokens.shadow4, padding: "20px 22px" },
  h2: { fontSize: tokens.fontSizeBase500, fontWeight: tokens.fontWeightSemibold },
  muted: { color: tokens.colorNeutralForeground3 },
  queryRow: { display: "flex", gap: "10px", alignItems: "center", marginTop: "14px" },
  asLine: { display: "flex", alignItems: "center", gap: "6px", marginTop: "10px", color: tokens.colorNeutralForeground3 },
  results: { marginTop: "18px", display: "flex", flexDirection: "column", gap: "8px" },
  hit: {
    display: "grid", gridTemplateColumns: "28px minmax(0, 1fr) auto", gap: "2px 12px", padding: "12px 14px",
    borderRadius: tokens.borderRadiusLarge, border: `1px solid ${tokens.colorNeutralStroke2}`, cursor: "pointer",
    backgroundColor: tokens.colorNeutralBackground1, textAlign: "left",
    transitionProperty: "background-color, border-color", transitionDuration: tokens.durationFaster,
    ":hover": { backgroundColor: tokens.colorNeutralBackground1Hover },
    ":focus-visible": { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: "1px" },
    animationName: rise, animationDuration: "220ms", animationTimingFunction: tokens.curveDecelerateMid, animationFillMode: "both",
    "@media (prefers-reduced-motion: reduce)": { animationName: "none" },
  },
  hitOpen: { backgroundColor: tokens.colorNeutralBackground1Selected, ":hover": { backgroundColor: tokens.colorNeutralBackground1Selected } },
  icon: { gridColumn: "1", gridRow: "1 / span 3", paddingTop: "1px", color: tokens.colorNeutralForeground2 },
  title: { gridColumn: "2", gridRow: "1", display: "flex", alignItems: "center", gap: "4px", minWidth: 0, fontWeight: tokens.fontWeightSemibold },
  titleText: { overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" },
  badges: { gridColumn: "3", gridRow: "1 / span 2", display: "flex", gap: "4px", alignItems: "flex-start" },
  meta: { fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground3, gridColumn: "2", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" },
  snippet: { gridColumn: "2 / span 2", marginTop: "4px", fontSize: tokens.fontSizeBase300, color: tokens.colorNeutralForeground2, lineHeight: tokens.lineHeightBase300 },
  full: {
    gridColumn: "2 / span 2", marginTop: "8px", padding: "10px 12px", borderRadius: tokens.borderRadiusMedium,
    backgroundColor: tokens.colorNeutralBackground3, whiteSpace: "pre-wrap", maxHeight: "420px", overflowY: "auto",
    fontSize: tokens.fontSizeBase300, lineHeight: tokens.lineHeightBase300, cursor: "text",
  },
  mono: { fontFamily: tokens.fontFamilyMonospace, fontSize: tokens.fontSizeBase200 },
  table: { borderCollapse: "collapse", margin: "2px 0 6px", fontSize: tokens.fontSizeBase200, fontVariantNumeric: "tabular-nums", whiteSpace: "normal" },
  td: { border: `1px solid ${tokens.colorNeutralStroke2}`, padding: "3px 8px", textAlign: "left", backgroundColor: tokens.colorNeutralBackground1 },
  th: { backgroundColor: tokens.colorNeutralBackground2, fontWeight: tokens.fontWeightSemibold },
  mark: { backgroundColor: tokens.colorPaletteYellowBackground2, color: "inherit", borderRadius: "2px", padding: "0 1px" },
  center: { display: "flex", flexDirection: "column", alignItems: "center", gap: "8px", padding: "40px 16px", textAlign: "center", color: tokens.colorNeutralForeground3 },
  note: { display: "flex", gap: "8px", alignItems: "flex-start", padding: "10px 12px", borderRadius: tokens.borderRadiusLarge, backgroundColor: tokens.colorNeutralBackground3, marginTop: "14px" },
  // status panel
  status: { position: "sticky", top: "0" },
  statusHead: { display: "flex", alignItems: "center", gap: "8px", marginBottom: "12px" },
  stateLine: { display: "flex", alignItems: "center", gap: "8px", padding: "10px 12px", borderRadius: tokens.borderRadiusLarge, backgroundColor: tokens.colorNeutralBackground2 },
  dot: { width: "10px", height: "10px", borderRadius: "50%", flexShrink: 0 },
  pulse: {
    animationName: { "0%": { opacity: 1 }, "50%": { opacity: 0.35 }, "100%": { opacity: 1 } },
    animationDuration: "1.4s", animationIterationCount: "infinite",
    "@media (prefers-reduced-motion: reduce)": { animationName: "none" },
  },
  counts: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px", margin: "12px 0" },
  count: { padding: "8px 10px", borderRadius: tokens.borderRadiusMedium, backgroundColor: tokens.colorNeutralBackground2, display: "flex", flexDirection: "column" },
  countNum: { fontSize: tokens.fontSizeBase500, fontWeight: tokens.fontWeightSemibold, fontVariantNumeric: "tabular-nums", lineHeight: 1.2 },
  row: { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px", padding: "6px 0", borderTop: `1px solid ${tokens.colorNeutralStroke3}` },
  subHead: { display: "block", marginTop: "14px", marginBottom: "4px", fontWeight: tokens.fontWeightSemibold, fontSize: tokens.fontSizeBase200 },
  small: { fontSize: tokens.fontSizeBase200 },
});

// ------------------------------------------------------------------ helpers

const STOP = new Set(["the", "and", "for", "what", "how", "was", "did", "does", "are", "with", "from", "this", "that", "about", "our", "who", "when", "where", "which", "is", "of", "to", "in", "on", "at", "a", "an", "we", "do"]);

/** The words worth highlighting ("32 GB memory price" -> 32, gb, memory, price). */
function queryWords(q: string): string[] {
  const words = q.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter((w) => w.length >= 2 && !STOP.has(w));
  return [...new Set(words)].sort((a, b) => b.length - a.length); // longest first, so the regex prefers them
}

const escape = (w: string) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Text with the query words marked. */
function Marked({ text, words }: { text: string; words: string[] }) {
  const s = useStyles();
  if (!words.length) return <>{text}</>;
  const re = new RegExp(`(${words.map(escape).join("|")})`, "giu");
  return <>{text.split(re).map((p, i) => (i % 2 ? <mark key={i} className={s.mark}>{p}</mark> : p))}</>;
}

const isRule = (line: string) => /^\s*\|?[\s|:-]+\|?\s*$/.test(line) && line.includes("-");
const cells = (line: string) => line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

/** Plain reading text: table rows as "a · b · c", no table rules or heading marks. */
function plain(text: string): string {
  return text.split("\n").filter((l) => l.trim() && !isRule(l))
    .map((l) => (l.trim().startsWith("|") ? cells(l).filter(Boolean).join(" · ") : l.replace(/^#+\s*/, "")))
    .join(" / ").replace(/\s+/g, " ").trim();
}

/** About 300 characters around the first query word (or the start when only meaning search found it). */
function snippetOf(text: string, words: string[], size = 300): string {
  const flat = plain(text);
  const low = flat.toLowerCase();
  const at = Math.min(...words.map((w) => low.indexOf(w)).filter((i) => i >= 0), Infinity);
  if (flat.length <= size) return flat;
  let start = at === Infinity ? 0 : Math.max(0, at - 90);
  if (start > 0) { const sp = flat.indexOf(" ", start); if (sp > 0 && sp < at) start = sp + 1; }
  const end = Math.min(flat.length, start + size);
  return `${start > 0 ? "… " : ""}${flat.slice(start, end).trim()}${end < flat.length ? " …" : ""}`;
}

/** The exact spot inside a file ("sheet Memory, rows 2-4", "slide 3", "page 1", "picture", "summary"). */
function spotIn(l: KnowledgeLocation): string {
  if (l.sheet) return `sheet ${l.sheet}${l.rows ? `, rows ${l.rows[0]}-${l.rows[1]}` : ""}`;
  if (l.slide != null) return `slide ${l.slide}`;
  if (l.page != null) return `page ${l.page}`;
  if (l.section) return `section "${l.section}"`;
  if (l.image) return typeof l.image === "string" ? `picture ${l.image}` : "picture";
  if (l.summary) return "summary of the whole file";
  return "";
}

/** Place names by place key, from what this person can see ("channel:<team>/19:pp-budget@thread.tacv2" -> "Product Planning > Budget"). */
function placeNames(world: World | null, me: string): (key: string) => string | undefined {
  const byId = new Map<string, string>();
  for (const t of world?.teams ?? []) for (const c of t.channels) byId.set(c.id, `${t.name} > ${c.name}`);
  for (const c of world?.chats ?? []) {
    const others = c.members.filter((m) => m !== me);
    byId.set(c.id, c.title ?? (c.kind === "max" ? "Chat: Max" : `Chat: ${others.map(personName).join(", ")}`));
  }
  return (key) => { const m = key.match(/19:([^@]+)@/); return m ? byId.get(m[1]) : undefined; };
}

function SourceIcon({ hit }: { hit: KnowledgeHit }) {
  const p = hit.piece;
  if (p.source === "file") return <FileIcon kind={kindOf(p.location.name ?? "")} />;
  return p.source === "chat" ? <Chat24Regular /> : <Channel24Regular />;
}

/** The whole piece: text as written, Markdown tables (Excel rows) as real tables. */
function FullText({ text, words }: { text: string; words: string[] }) {
  const s = useStyles();
  const blocks: { table: boolean; lines: string[] }[] = [];
  for (const line of text.split("\n")) {
    const table = line.trim().startsWith("|");
    const last = blocks[blocks.length - 1];
    if (last && last.table === table) last.lines.push(line); else blocks.push({ table, lines: [line] });
  }
  return (
    <>
      {blocks.map((b, i) => {
        if (!b.table) return <div key={i}><Marked text={b.lines.join("\n")} words={words} /></div>;
        const rows = b.lines.filter((l) => !isRule(l)).map(cells);
        const head = b.lines.length > 1 && isRule(b.lines[1]);
        return (
          <table key={i} className={s.table}>
            <tbody>
              {rows.map((r, ri) => (
                <tr key={ri}>{r.map((c, ci) => <td key={ci} className={mergeClasses(s.td, head && ri === 0 && s.th)}><Marked text={c} words={words} /></td>)}</tr>
              ))}
            </tbody>
          </table>
        );
      })}
    </>
  );
}

// ------------------------------------------------------------------ one result

function Hit({ hit, words, where, index }: { hit: KnowledgeHit; words: string[]; where: string; index: number }) {
  const s = useStyles();
  const [open, setOpen] = useState(false);
  const p = hit.piece;
  const toggle = () => setOpen((o) => !o);
  return (
    <div
      className={mergeClasses(s.hit, open && s.hitOpen)} style={{ animationDelay: `${index * 30}ms` }}
      role="button" tabIndex={0} aria-expanded={open} onClick={toggle}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } }}
      data-testid="knowledge-hit" data-source={p.source} data-title={p.title}
    >
      <span className={s.icon}><SourceIcon hit={hit} /></span>
      <span className={s.title}>
        {open ? <ChevronDown16Regular /> : <ChevronRight16Regular />}
        <span className={s.titleText} title={p.title}>{p.title}</span>
      </span>
      <span className={s.badges}>
        {hit.keyword_rank != null && <Tooltip content="Found by keyword search (rank)" relationship="label"><Badge size="small" appearance="tint" color="brand">keyword #{hit.keyword_rank}</Badge></Tooltip>}
        {hit.meaning_rank != null && <Tooltip content="Found by meaning search (rank)" relationship="label"><Badge size="small" appearance="tint" color="informative">meaning #{hit.meaning_rank}</Badge></Tooltip>}
      </span>
      <span className={s.meta} title={where}>{where}</span>
      <span className={s.meta}>{p.author} · {fileTime(p.modified)} · <span className={s.mono}>score {hit.score.toFixed(4)}</span></span>
      {!open && <div className={s.snippet}><Marked text={snippetOf(p.text, words)} words={words} /></div>}
      {open && (
        <div className={s.full} onClick={(e) => e.stopPropagation()}>
          <FullText text={p.text} words={words} />
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ status panel

const STATE_LABEL: Record<string, string> = { loading: "Checking…", starting: "Starting", reading: "Reading…", ready: "Ready", error: "Error", offline: "Max isn't running" };
const QUALITY_LABEL: Record<string, string> = { partly_ocr: "read by OCR", retry: "will try again", failed: "could not be read" };

function StatusPanel({ status, offline, loading, onRefresh }: {
  status: KnowledgeStatus | null; offline: boolean; loading: boolean; onRefresh: () => void;
}) {
  const s = useStyles();
  const state = offline ? "offline" : status?.state ?? "loading";
  const colour = state === "ready" ? tokens.colorPaletteGreenForeground1
    : state === "error" || state === "offline" ? tokens.colorPaletteRedForeground1 : tokens.colorPaletteMarigoldForeground1;
  const odd = (status?.files ?? []).filter((f) => f.quality !== "ok");
  const n = (v: number | undefined) => (v == null ? "—" : v.toLocaleString("en-US"));
  const onOff = (on: boolean | undefined) => <Badge size="small" appearance="tint" color={on ? "success" : "subtle"}>{on ? "On" : "Off"}</Badge>;
  return (
    <div className={mergeClasses(s.card, s.status)} data-testid="knowledge-status" data-state={state}>
      <div className={s.statusHead}>
        <span className={s.h2} style={{ flex: 1, fontSize: tokens.fontSizeBase400 }}>What Max has read</span>
        <Tooltip content="Refresh" relationship="label">
          <Button size="small" appearance="subtle" icon={loading ? <Spinner size="extra-tiny" /> : <ArrowSync16Regular />} onClick={onRefresh} aria-label="Refresh" />
        </Tooltip>
      </div>
      <div className={s.stateLine}>
        <span className={mergeClasses(s.dot, (state === "reading" || state === "starting" || state === "loading") && s.pulse)} style={{ backgroundColor: colour }} />
        <Text weight="semibold">{STATE_LABEL[state] ?? state}</Text>
        {status?.last_update && !offline && (
          <Text size={200} className={s.muted} style={{ marginLeft: "auto" }}>
            {fileTime(status.last_update)}{status.seconds != null ? ` · ${Math.round(status.seconds)} s` : ""}
          </Text>
        )}
      </div>
      {offline && <Text size={200} className={s.muted} block style={{ marginTop: 8 }}>Start it with <span className={s.mono}>python run.py start</span>. This panel checks again every few seconds.</Text>}
      {status?.error && !offline && <Text size={200} block style={{ marginTop: 8, color: tokens.colorPaletteRedForeground1 }}>{status.error}</Text>}
      {status && !offline && (
        <>
          <div className={s.counts}>
            {([["Places", status.stats.places], ["Messages", status.stats.messages ?? 0], ["Files", status.stats.files], ["Pieces", status.stats.pieces], ["Vectors (meaning)", status.stats.vectors]] as const).map(([k, v]) => (
              <div key={k} className={s.count}><span className={s.countNum}>{n(v)}</span><Text size={200} className={s.muted}>{k}</Text></div>
            ))}
          </div>
          {status.read.messages != null && (
            <Text size={200} className={s.muted} block style={{ marginBottom: 10 }}>
              Last update: {n(status.read.messages)} new or changed messages{status.read.skipped_old ? ` · ${n(status.read.skipped_old)} older than the reading window, not read` : ""}
            </Text>
          )}
          <div className={s.row}><Text size={200}>Meaning search</Text>{onOff(status.meaning_search)}</div>
          <div className={s.row}><Text size={200}>AI vision (charts, pictures)</Text>{onOff(status.ai_vision)}</div>
          {status.stats.extractions_failed > 0 && (
            <div className={s.row}><Text size={200}>Files that failed to read</Text><Text size={200} weight="semibold" style={{ color: tokens.colorPaletteRedForeground1 }}>{status.stats.extractions_failed}</Text></div>
          )}
          {odd.length > 0 && (
            <>
              <span className={s.subHead}>Files not read fully ({odd.length})</span>
              {odd.map((f) => (
                <div key={f.name} className={s.row}>
                  <span style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0 }}>
                    <FileIcon kind={kindOf(f.name)} />
                    <Text size={200} truncate wrap={false} title={f.name}>{f.name}</Text>
                  </span>
                  <Tooltip content={f.note || "No details"} relationship="description">
                    <Badge size="small" appearance="tint" color={f.quality === "failed" ? "danger" : "warning"} style={{ flexShrink: 0 }}>
                      {f.quality ? QUALITY_LABEL[f.quality] ?? f.quality : "not checked"}
                    </Badge>
                  </Tooltip>
                </div>
              ))}
            </>
          )}
          {status.places.length > 0 && (
            <>
              <span className={s.subHead}>Places you can see ({status.places.length})</span>
              {status.places.map((p) => (
                <div key={p.name} className={s.row}>
                  <Text size={200} truncate wrap={false} title={p.name}>{p.name} {p.private && <LockClosed12Regular />}</Text>
                  <Text size={200} className={s.muted} style={{ flexShrink: 0 }}>{p.members} {p.members === 1 ? "person" : "people"}</Text>
                </div>
              ))}
            </>
          )}
        </>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ the tab

export function KnowledgeTab({ me, initialQuery }: { me: string; initialQuery?: string }) {
  const s = useStyles();
  const name = personName(me);
  const [status, setStatus] = useState<KnowledgeStatus | null>(null);
  const [offline, setOffline] = useState(false);
  const [statusLoading, setStatusLoading] = useState(false);
  const [statusKey, setStatusKey] = useState(0);
  const [world, setWorld] = useState<World | null>(null);
  const [query, setQuery] = useState(initialQuery ?? "");
  const [result, setResult] = useState<{ q: string; hits: KnowledgeHit[] } | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  // status: load, and check again every 3 s while Max is starting, reading or not reachable
  useEffect(() => {
    if (SHOWCASE) return;
    let gone = false;
    let timer = 0;
    const load = () => {
      setStatusLoading(true);
      api.maxStatus(me)
        .then((st) => { if (gone) return; setStatus(st); setOffline(false); if (st.state === "reading" || st.state === "starting") timer = window.setTimeout(load, 3000); })
        .catch(() => { if (gone) return; setOffline(true); timer = window.setTimeout(load, 3000); })
        .finally(() => { if (!gone) setStatusLoading(false); });
    };
    load();
    return () => { gone = true; window.clearTimeout(timer); };
  }, [statusKey]);

  // place names this person can see (for the "where" line)
  useEffect(() => {
    if (SHOWCASE) return;
    let gone = false;
    api.state(me).then((w) => { if (!gone) setWorld(w); }).catch(() => {});
    return () => { gone = true; };
  }, [me]);
  const placeOf = useMemo(() => placeNames(world, me), [world, me]);

  const search = (q = query) => {
    const text = q.trim();
    if (!text || searching) return;
    setSearching(true);
    setSearchError(null);
    api.maxSearch(me, text, 8)
      .then((r) => setResult({ q: text, hits: r.hits }))
      .catch((e: unknown) => {
        setResult(null);
        const code = e instanceof ApiError ? e.status : -1;
        setSearchError(code === 503 || code === 502 || code === 0 ? "Max isn't running, so there is nothing to search." : `Search failed (${e instanceof Error ? e.message : e}).`);
        setStatusKey((k) => k + 1);
      })
      .finally(() => setSearching(false));
  };
  useEffect(() => { if (initialQuery?.trim() && !SHOWCASE) search(initialQuery); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (SHOWCASE) {
    return (
      <div className={s.card} style={{ maxWidth: 760 }}>
        <div className={s.h2}>Knowledge</div>
        <div className={s.note}><PlugDisconnected20Regular /><Text size={200}>Search needs the live simulator. Open this page without the showcase settings in the address.</Text></div>
      </div>
    );
  }

  const words = result ? queryWords(result.q) : [];
  const meaningOnly = !!result?.hits.length && result.hits.every((h) => h.keyword_rank == null);
  const whereOf = (h: KnowledgeHit) => {
    const l = h.piece.location;
    const place = placeOf(h.piece.place_key) ?? (h.piece.source !== "file" ? h.piece.title.split(": ")[0] : undefined);
    if (h.piece.source !== "file") return place ?? "";
    const spot = spotIn(l);
    return [l.name && `${l.name}${l.version ? ` v${l.version}` : ""}`, spot, place && `in ${place}`].filter(Boolean).join(" · ");
  };

  let body: ReactNode;
  if (searching) {
    body = <div className={s.center}><Spinner size="small" label="Searching…" /></div>;
  } else if (searchError) {
    body = (
      <div className={s.center}>
        <PlugDisconnected20Regular />
        <Text>{searchError}</Text>
        {status && !offline && <Text size={200}>Max is {STATE_LABEL[status.state]?.toLowerCase() ?? status.state}.</Text>}
      </div>
    );
  } else if (result && !result.hits.length) {
    body = (
      <div className={s.center} data-testid="knowledge-empty">
        <Search24Regular />
        <Text weight="semibold">Nothing found for "{result.q}"</Text>
        <Text size={200}>Nothing {name} may see matches. Try other words.</Text>
      </div>
    );
  } else if (result) {
    body = (
      <>
        <Text size={200} className={s.muted}>{result.hits.length} best {result.hits.length === 1 ? "piece" : "pieces"} for "{result.q}" · click one to read all of it</Text>
        {meaningOnly && (
          <div className={s.note}>
            <Search20Regular />
            <Text size={200}>No piece {name} may see contains these words. These are only the closest by meaning, so they may not be related.</Text>
          </div>
        )}
        <div className={s.results} key={result.q}>
          {result.hits.map((h, i) => <Hit key={h.piece.id} hit={h} words={words} where={whereOf(h)} index={i} />)}
        </div>
      </>
    );
  } else {
    body = (
      <div className={s.center}>
        <Search24Regular />
        <Text weight="semibold">Search everything Max has read</Text>
        <Text size={200}>Channel threads, chats and files: Excel rows, slides, pages, even scans and pictures.</Text>
      </div>
    );
  }

  return (
    <div className={s.layout}>
      <div className={s.card}>
        <div className={s.h2}>Knowledge</div>
        <Text size={200} className={s.muted}>What Max knows from the team's channels, chats and files, and exactly where it comes from.</Text>
        <div className={s.queryRow}>
          <SearchBox
            style={{ flex: 1, maxWidth: "none" }} size="large" placeholder="Search Max's knowledge, e.g. 32 GB memory price"
            value={query} onChange={(_, d) => setQuery(d.value)}
            onKeyDown={(e) => { if (e.key === "Enter") search(); }}
            data-testid="knowledge-search" aria-label="Search Max's knowledge"
          />
          <Button appearance="primary" size="large" onClick={() => search()} disabled={!query.trim() || searching} data-testid="knowledge-search-go">Search</Button>
        </div>
        <div className={s.asLine}>
          <LockClosed12Regular />
          <Text size={200}>Searching as <b>{name}</b> — you only see what {name} may see.</Text>
          {status?.state === "reading" && !offline && <Text size={200}>· Max is still reading, results may be incomplete.</Text>}
        </div>
        <div style={{ marginTop: 16 }}>{body}</div>
      </div>
      <StatusPanel status={status} offline={offline} loading={statusLoading} onRefresh={() => setStatusKey((k) => k + 1)} />
    </div>
  );
}
