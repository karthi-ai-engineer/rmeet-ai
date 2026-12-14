import type React from "react";
// Small pieces shared by the Teams and Chat screens: names, Max's icon, message text with citations, the
// "N references" fold-out, Teams' 👍/👎 with its default feedback form, and jumping to a linked message.
import { createContext, useContext, useEffect, useId, useRef, useState } from "react";
import {
  Button, Dialog, DialogActions, DialogBody, DialogContent, DialogSurface, DialogTitle, DialogTrigger, Field, Link, Popover,
  PopoverSurface, PopoverTrigger, Spinner, Text, Textarea, Tooltip, makeStyles, mergeClasses, tokens,
} from "@fluentui/react-components";
import {
  Chat16Regular, ChevronDown12Regular, Dismiss24Regular, Document16Regular, DocumentPdf16Regular, DocumentText16Regular, Image16Regular,
  Open16Regular, PeopleTeam16Regular, SlideText16Regular, Table16Regular, ThumbDislike16Filled, ThumbDislike16Regular,
  ThumbDislike20Filled, ThumbLike16Filled, ThumbLike16Regular, ThumbLike20Filled,
} from "@fluentui/react-icons";
import { BACKGROUND, PEOPLE, type Source } from "./mock";
import { MaxCharacter } from "./avatar/MaxCharacter";
import { api, type ApiCitation, type Reaction } from "./api";
import { RenderedCard } from "./RenderedCard";

export const MAX_ORANGE = "#F7630C";

const EASE = "cubic-bezier(0.33, 0, 0.1, 1)"; // Fluent's "decelerate max": quick start, soft landing
const noMotion = { "@media (prefers-reduced-motion: reduce)": { transitionDuration: "0.01ms", animationDuration: "0.01ms" } };

const useStyles = makeStyles({
  text: { whiteSpace: "pre-wrap", lineHeight: tokens.lineHeightBase300, marginTop: "2px" },
  // ---- the [n] citation pill (Teams: a small grey rounded number; brand tint while its card is open)
  cite: {
    display: "inline-flex", alignItems: "center", justifyContent: "center", minWidth: "16px", height: "16px",
    padding: "0 4px", margin: "0 1px", boxSizing: "border-box", border: "none", borderRadius: tokens.borderRadiusCircular,
    fontFamily: tokens.fontFamilyBase, fontSize: "10px", fontWeight: tokens.fontWeightSemibold, lineHeight: "16px",
    verticalAlign: "1px", backgroundColor: tokens.colorNeutralStencil1, color: tokens.colorNeutralForeground2,
    cursor: "pointer", transitionProperty: "background-color, color, transform", transitionDuration: tokens.durationFaster,
    transitionTimingFunction: EASE,
    ":hover": { backgroundColor: tokens.colorNeutralStroke1, color: tokens.colorNeutralForeground1 },
    ":active": { transform: "scale(0.92)" },
    ":focus-visible": { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: "1px" },
    ...noMotion,
  },
  citeOpen: {
    backgroundColor: tokens.colorBrandBackground2, color: tokens.colorBrandForeground2,
    ":hover": { backgroundColor: tokens.colorBrandBackground2Hover, color: tokens.colorBrandForeground2 },
  },
  citeStatic: { cursor: "default", ":hover": { backgroundColor: tokens.colorNeutralStencil1, color: tokens.colorNeutralForeground2 }, ":active": { transform: "none" } },
  // ---- the citation card
  card: { width: "320px", maxWidth: "calc(100vw - 32px)", padding: "12px 14px 10px", boxSizing: "border-box" },
  cardHead: { display: "flex", alignItems: "flex-start", gap: "8px" },
  cardIcon: { display: "inline-flex", marginTop: "2px", flexShrink: 0 },
  cardTitle: {
    fontWeight: tokens.fontWeightSemibold, lineHeight: tokens.lineHeightBase300, minWidth: 0,
    display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden", textAlign: "left",
  },
  abstract: {
    marginTop: "6px", color: tokens.colorNeutralForeground2, fontSize: tokens.fontSizeBase200, lineHeight: tokens.lineHeightBase200,
    display: "-webkit-box", WebkitLineClamp: 4, WebkitBoxOrient: "vertical", overflow: "hidden",
  },
  keywords: { marginTop: "8px", display: "flex", flexWrap: "wrap", gap: "4px" },
  keyword: {
    padding: "0 6px", borderRadius: tokens.borderRadiusSmall, fontSize: tokens.fontSizeBase100, lineHeight: "18px",
    backgroundColor: tokens.colorSubtleBackgroundHover, color: tokens.colorNeutralForeground3,
  },
  cardFoot: { display: "flex", justifyContent: "flex-end", marginTop: "8px", marginRight: "-6px" },
  // ---- footer under a message: "N references" + 👍/👎, and the fold-out list
  footer: { marginTop: "6px" },
  footRow: { display: "flex", alignItems: "center", gap: "4px", minHeight: "24px" },
  refsToggle: {
    display: "inline-flex", alignItems: "center", gap: "4px", padding: "2px 6px", marginLeft: "-6px", border: "none",
    borderRadius: tokens.borderRadiusMedium, background: "transparent", cursor: "pointer",
    fontFamily: tokens.fontFamilyBase, fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground2,
    transitionProperty: "background-color, color", transitionDuration: tokens.durationFaster,
    ":hover": { backgroundColor: tokens.colorSubtleBackgroundHover, color: tokens.colorNeutralForeground1 },
    ":focus-visible": { outline: `2px solid ${tokens.colorStrokeFocus2}` },
  },
  chevron: { transitionProperty: "transform", transitionDuration: tokens.durationNormal, transitionTimingFunction: EASE, ...noMotion },
  chevronOpen: { transform: "rotate(180deg)" },
  refsWrap: {
    display: "grid", gridTemplateRows: "0fr", opacity: 0, contain: "inline-size", minWidth: "260px",
    transitionProperty: "grid-template-rows, opacity", transitionDuration: tokens.durationNormal, transitionTimingFunction: EASE,
    ...noMotion,
  },
  refsWrapOpen: { gridTemplateRows: "1fr", opacity: 1 },
  refsInner: { overflow: "hidden", minHeight: 0 },
  refList: {
    listStyleType: "none", margin: "4px 0 0", padding: "4px 0 0", display: "flex", flexDirection: "column", gap: "1px",
    borderTop: `1px solid ${tokens.colorNeutralStroke3}`,
  },
  refRow: {
    display: "flex", alignItems: "center", gap: "8px", width: "100%", padding: "5px 6px", margin: "0 -6px", boxSizing: "content-box",
    border: "none", borderRadius: tokens.borderRadiusMedium, background: "transparent", textAlign: "left",
    fontFamily: tokens.fontFamilyBase, fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground1,
  },
  refRowLink: {
    cursor: "pointer", transitionProperty: "background-color", transitionDuration: tokens.durationFaster,
    ":hover": { backgroundColor: tokens.colorSubtleBackgroundHover },
    ":hover .ref-title": { color: tokens.colorBrandForegroundLinkHover, textDecorationLine: "underline" },
    ":focus-visible": { outline: `2px solid ${tokens.colorStrokeFocus2}` },
  },
  refTitle: { minWidth: 0, flexShrink: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" },
  refTitleLink: { color: tokens.colorBrandForegroundLink },
  refWhere: { flexShrink: 0, color: tokens.colorNeutralForeground3, whiteSpace: "nowrap" },
  // ---- 👍/👎
  thumbs: { display: "flex", alignItems: "center", gap: "2px" },
  thumbOn: { color: tokens.colorBrandForeground1 },
  thumbPop: {
    animationName: { "0%": { transform: "scale(1)" }, "40%": { transform: "scale(1.3)" }, "100%": { transform: "scale(1)" } },
    animationDuration: "320ms", animationTimingFunction: EASE, ...noMotion,
  },
  thanks: {
    fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground3, marginLeft: "4px",
    animationName: { "0%": { opacity: 0, transform: "translateX(-4px)" }, "12%": { opacity: 1, transform: "none" }, "85%": { opacity: 1 }, "100%": { opacity: 0 } },
    animationDuration: "3200ms", animationTimingFunction: "ease-out", animationFillMode: "both",
    "@media (prefers-reduced-motion: reduce)": { animationName: { "0%, 90%": { opacity: 1 }, "100%": { opacity: 0 } } },
  },
  dialogTitle: { display: "flex", alignItems: "center", gap: "10px" },
  dialogIcon: {
    display: "inline-flex", alignItems: "center", justifyContent: "center", width: "32px", height: "32px", borderRadius: "50%",
    backgroundColor: tokens.colorBrandBackground2, color: tokens.colorBrandForeground1, flexShrink: 0,
  },
  sources: { marginTop: "8px", display: "flex", flexDirection: "column", gap: "2px" },
});

/** Everyone's display name by id (playable, background people, Max). Real mode: App fills it from /api/state.
 *  Empty in showcase mode, so the mock names are used there. */
let directory: Record<string, string> = {};
export function setDirectory(d: Record<string, string> | undefined) { directory = d ?? {}; }

export function personName(id: string): string {
  if (id === "max") return "Max";
  return directory[id] ?? PEOPLE.find((p) => p.id === id)?.name ?? BACKGROUND[id] ?? id;
}

/** Max's still icon (chats, lists, mail, activity, headers). Real Teams only shows a still bot icon here;
 *  the living Max is on Max's own pages. At 40 px and below the character uses its simpler 3-bump shape. */
export function MaxAvatar({ size = 32 }: { size?: number }) {
  return <MaxCharacter still size={size} title="Max" />;
}

// ---------------------------------------------------------------- citations

/** Max's citations (server shape) as the screens' sources: "where" = the keywords (place · date). */
export function toSources(cs: ApiCitation[] | undefined): Source[] | undefined {
  if (!cs?.length) return undefined;
  return cs.map((c) => ({ n: c.n, title: c.title, where: c.keywords.join(" · "), keywords: c.keywords, abstract: c.abstract, url: c.url }));
}

/** Opens a citation's link. App gives the real one (inside the simulator); none = the links can't be opened. */
export const OpenLinkContext = createContext<((url: string) => void) | null>(null);

/** What a link points at, for its icon: a channel post, a chat message, or a file (by its name). */
function linkKind(url?: string | null): "channel" | "chat" | "xlsx" | "pptx" | "docx" | "pdf" | "image" | "doc" {
  if (!url) return "doc";
  try {
    const u = new URL(url);
    if (u.pathname.startsWith("/l/message/")) return decodeURIComponent(u.pathname.split("/")[3] ?? "").includes("@thread.tacv2") ? "channel" : "chat";
    const name = (u.searchParams.get("name") ?? decodeURIComponent(u.pathname.split("/").pop() ?? "")).toLowerCase();
    const ext = name.split(".").pop() ?? "";
    if (["xlsx", "pptx", "docx", "pdf"].includes(ext)) return ext as "xlsx";
    if (["png", "jpg", "jpeg", "gif", "webp"].includes(ext)) return "image";
  } catch { /* not a URL */ }
  return "doc";
}
const LINK_ICONS = {
  channel: { icon: <PeopleTeam16Regular />, color: tokens.colorBrandForeground1 },
  chat: { icon: <Chat16Regular />, color: tokens.colorBrandForeground1 },
  xlsx: { icon: <Table16Regular />, color: "#107C41" },
  pptx: { icon: <SlideText16Regular />, color: "#C43E1C" },
  docx: { icon: <DocumentText16Regular />, color: "#185ABD" },
  pdf: { icon: <DocumentPdf16Regular />, color: "#D13438" },
  image: { icon: <Image16Regular />, color: "#8764B8" },
  doc: { icon: <Document16Regular />, color: tokens.colorNeutralForeground2 },
};
function SourceIcon({ url }: { url?: string | null }) {
  const k = LINK_ICONS[linkKind(url)];
  return <span aria-hidden style={{ color: k.color, display: "inline-flex" }}>{k.icon}</span>;
}

/** The card a citation opens (Teams: number, title, the quote, keywords, a way to the exact spot). */
function CitationCard({ src, onDone }: { src: Source; onDone?: () => void }) {
  const s = useStyles();
  const openLink = useContext(OpenLinkContext);
  const canOpen = !!src.url && !!openLink;
  const open = () => { onDone?.(); openLink?.(src.url!); };
  const keywords = src.keywords ?? (src.where ? [src.where] : []);
  return (
    <div data-testid="citation-card">
      <div className={s.cardHead}>
        <span className={mergeClasses(s.cite, s.citeStatic)} style={{ marginTop: 2 }}>{src.n}</span>
        <span className={s.cardIcon}><SourceIcon url={src.url} /></span>
        {canOpen
          ? <Link className={s.cardTitle} onClick={open}>{src.title}</Link>
          : <Text className={s.cardTitle}>{src.title}</Text>}
      </div>
      {src.abstract && <div className={s.abstract}>“{src.abstract}”</div>}
      {keywords.length > 0 && (
        <div className={s.keywords}>{keywords.map((k) => <span key={k} className={s.keyword}>{k}</span>)}</div>
      )}
      {canOpen && (
        <div className={s.cardFoot}>
          <Button size="small" appearance="subtle" icon={<Open16Regular />} onClick={open} data-testid="citation-open">Open</Button>
        </div>
      )}
    </div>
  );
}

const DEMO_CITE = typeof window !== "undefined" && new URLSearchParams(window.location.search).get("demo") === "cite";

/** A [n] citation pill; with a matching source it opens the citation card (hover, click, Enter / Space). */
function Cite({ n, sources, first }: { n: string; sources?: Source[]; first: boolean }) {
  const s = useStyles();
  const src = sources?.find((x) => String(x.n) === n);
  const [open, setOpen] = useState(DEMO_CITE && first);
  if (!src) return <Tooltip content={`Source ${n}`} relationship="label"><span className={mergeClasses(s.cite, s.citeStatic)}>{n}</span></Tooltip>;
  return (
    <Popover open={open} onOpenChange={(_, d) => setOpen(d.open)} openOnHover mouseLeaveDelay={300} withArrow positioning="above">
      <PopoverTrigger disableButtonEnhancement>
        <button type="button" className={mergeClasses(s.cite, open && s.citeOpen)} aria-label={`Citation ${n}: ${src.title}`}
          data-testid="citation">{n}</button>
      </PopoverTrigger>
      <PopoverSurface className={s.card}><CitationCard src={src} onDone={() => setOpen(false)} /></PopoverSurface>
    </Popover>
  );
}

const MARKERS = /^(\S*?) ?((?:\[\d+\])+)([.,;:!?)]?)$/;

/** Message text: **bold** and [n] citation markers (also [1][2]). */
export function RichText({ text, after, sources }: { text: string; after?: React.ReactNode; sources?: Source[] }) {
  let citeCount = 0;
  const s = useStyles();
  const parts = text.replace(/ (?=\[\d+\])/g, " ").split(/(\*\*[^*]+\*\*|\S+ (?:\[\d+\])+[.,;:!?)]?|(?:\[\d+\])+[.,;:!?)]?)/g);
  return (
    <div className={s.text}>
      {parts.map((p, i) => {
        if (p.startsWith("**") && p.endsWith("**") && p.length > 4) return <b key={i}>{p.slice(2, -2)}</b>;
        const m = p.match(MARKERS);
        if (m) {
          // keep the word before, the citation pills and the punctuation together (no lonely pill or "." on a new line)
          const ns = [...m[2].matchAll(/\[(\d+)\]/g)].map((x) => x[1]);
          return (
            <span key={i} style={{ whiteSpace: "nowrap" }}>
              {m[1] && <>{m[1].startsWith("**") ? <b>{m[1].replace(/\*\*/g, "")}</b> : m[1]}{" "}</>}
              {ns.map((n, j) => <Cite key={j} n={n} sources={sources} first={citeCount++ === 0} />)}
              {m[3]}
            </span>
          );
        }
        return <span key={i}>{p}</span>;
      })}
      {after}
    </div>
  );
}

/** One row of the references list: number, icon, title (opens the exact spot), place · date. */
function ReferenceRow({ src }: { src: Source }) {
  const s = useStyles();
  const openLink = useContext(OpenLinkContext);
  const canOpen = !!src.url && !!openLink;
  const body = (
    <>
      <span className={mergeClasses(s.cite, s.citeStatic)}>{src.n}</span>
      <SourceIcon url={src.url} />
      <span className={mergeClasses(s.refTitle, canOpen && s.refTitleLink, "ref-title")}>{src.title}</span>
      {src.where && <span className={s.refWhere}>· {src.where}</span>}
    </>
  );
  if (!canOpen) return <div className={s.refRow}>{body}</div>;
  return (
    <button type="button" className={mergeClasses(s.refRow, s.refRowLink)} onClick={() => openLink!(src.url!)}
      title={src.abstract ? `${src.title}\n“${src.abstract}”` : src.title} data-testid="reference">
      {body}
    </button>
  );
}

/** Under a message: the folded "N references" list (click to open) and the message's actions (👍/👎). */
export function MessageFooter({ sources, actions, defaultOpen = false }: { sources?: Source[]; actions?: React.ReactNode; defaultOpen?: boolean }) {
  const s = useStyles();
  const [open, setOpen] = useState(defaultOpen);
  const id = useId();
  const listRef = useRef<HTMLDivElement>(null);
  const n = sources?.length ?? 0;
  const toggle = () => {
    setOpen((o) => !o);
    if (!open) { // opened at the bottom of the view: bring the list in once it has grown
      const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      window.setTimeout(() => listRef.current?.scrollIntoView({ block: "nearest", behavior: reduce ? "auto" : "smooth" }), reduce ? 0 : 220);
    }
  };
  if (!n && !actions) return null;
  return (
    <div className={s.footer}>
      <div className={s.footRow}>
        {n > 0 && (
          <button type="button" className={s.refsToggle} aria-expanded={open} aria-controls={id} onClick={toggle}
            data-testid="references-toggle">
            {n} {n === 1 ? "reference" : "references"}
            <ChevronDown12Regular className={mergeClasses(s.chevron, open && s.chevronOpen)} />
          </button>
        )}
        <div style={{ flex: 1 }} />
        {actions}
      </div>
      {n > 0 && (
        <div id={id} ref={listRef} className={mergeClasses(s.refsWrap, open && s.refsWrapOpen)} inert={!open} data-testid="references">
          <div className={s.refsInner}>
            <ol className={s.refList} aria-label="References">
              {sources!.map((src) => <li key={src.n}><ReferenceRow src={src} /></li>)}
            </ol>
          </div>
        </div>
      )}
    </div>
  );
}

/** The design mock-ups' plain list of sources (meeting briefs). */
export function Sources({ sources }: { sources: Source[] }) {
  const s = useStyles();
  return (
    <div className={s.sources}>
      {sources.map((src) => (
        <Text key={src.n} size={200}>
          <span className={mergeClasses(s.cite, s.citeStatic)}>{src.n}</span> <Link>{src.title}</Link>{" "}
          <span style={{ color: tokens.colorNeutralForeground3 }}>· {src.where}</span>
        </Text>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- 👍/👎: Teams' feedback loop (default form)

/** Teams' default feedback form: one text box, Submit. An empty box is fine. */
function FeedbackForm({ reaction, onClose, onSubmit }: { reaction: Reaction | null; onClose: () => void; onSubmit: (text: string) => Promise<void> }) {
  const s = useStyles();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (reaction) { setText(""); setError(null); setBusy(false); } }, [reaction]);
  const like = reaction === "like";
  const submit = async () => {
    setBusy(true);
    setError(null);
    try { await onSubmit(text.trim()); } catch (e) {
      setError(e instanceof Error && /503|502|not reachable/.test(e.message) ? "Max isn't reachable right now. Try again in a moment." : "Couldn't send your feedback. Try again.");
      setBusy(false);
    }
  };
  return (
    <Dialog open={!!reaction} onOpenChange={(_, d) => { if (!d.open && !busy) onClose(); }}>
      <DialogSurface style={{ maxWidth: 480 }} data-testid="feedback-dialog">
        <DialogBody>
          <DialogTitle action={
            <DialogTrigger action="close" disableButtonEnhancement>
              <Button appearance="subtle" aria-label="Close" icon={<Dismiss24Regular />} disabled={busy} />
            </DialogTrigger>
          }>
            <span className={s.dialogTitle}>
              <span className={s.dialogIcon}>{like ? <ThumbLike20Filled /> : <ThumbDislike20Filled />}</span>
              Submit feedback
            </span>
          </DialogTitle>
          <DialogContent>
            <Field label={like ? "What did you like?" : "What went wrong?"} validationMessage={error ?? undefined}
              validationState={error ? "error" : "none"} hint="Your feedback goes to Max.">
              <Textarea value={text} onChange={(_, d) => setText(d.value)} resize="vertical" rows={4} autoFocus
                placeholder="Add details (optional)" data-testid="feedback-text"
                onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && !busy) submit(); }} />
            </Field>
          </DialogContent>
          <DialogActions>
            <Button appearance="secondary" onClick={onClose} disabled={busy}>Cancel</Button>
            <Button appearance="primary" onClick={submit} disabled={busy} data-testid="feedback-submit"
              icon={busy ? <Spinner size="extra-tiny" /> : undefined}>Submit</Button>
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}

/** Max's own feedback form (Teams' custom feedback loop): Teams asks Max for the dialog (message/fetchTask), shows
 *  Max's Adaptive Card in it, and sends what was filled in back to Max (message/submitAction). */
function MaxFeedbackForm({ me, messageId, reaction, dark, onClose, onSubmit }: {
  me: string; messageId: string; reaction: Reaction | null; dark: boolean; onClose: () => void;
  onSubmit: (inputs: Record<string, unknown>) => Promise<void>;
}) {
  const s = useStyles();
  const [form, setForm] = useState<{ title: string; card: object } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!reaction) return;
    let live = true;
    setForm(null); setError(null); setBusy(false);
    api.feedbackForm({ as: me, message_id: messageId, reaction })
      .then((f) => { if (live) setForm(f); })
      .catch(() => { if (live) setError("Max isn't reachable right now. Try again in a moment."); });
    return () => { live = false; };
  }, [reaction, me, messageId]);
  const like = reaction === "like";
  return (
    <Dialog open={!!reaction} onOpenChange={(_, d) => { if (!d.open && !busy) onClose(); }}>
      <DialogSurface style={{ maxWidth: 480 }} data-testid="feedback-dialog">
        <DialogBody>
          <DialogTitle action={
            <DialogTrigger action="close" disableButtonEnhancement>
              <Button appearance="subtle" aria-label="Close" icon={<Dismiss24Regular />} disabled={busy} />
            </DialogTrigger>
          }>
            <span className={s.dialogTitle}>
              <span className={s.dialogIcon}>{like ? <ThumbLike20Filled /> : <ThumbDislike20Filled />}</span>
              {form?.title ?? "Submit feedback"}
            </span>
          </DialogTitle>
          <DialogContent data-testid="feedback-card">
            {form ? (
              <RenderedCard json={form.card} dark={dark} busy={busy} onAction={async (_verb, action) => {
                if (action.type !== "Action.Submit" || busy) return;
                setBusy(true); setError(null);
                try { await onSubmit(action.data); } catch {
                  setError("Couldn't send your feedback. Try again.");
                  setBusy(false);
                }
              }} />
            ) : !error && <Spinner size="small" label="Asking Max for the form…" />}
            {error && <Text role="alert" style={{ color: tokens.colorPaletteRedForeground1 }}>{error}</Text>}
          </DialogContent>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}

/** 👍/👎 under one of Max's answers (real mode): opens Teams' form (or Max's own form when Max asked for it);
 *  Submit sends it to Max. Shows what you chose. */
export function FeedbackButtons({ me, messageId, reaction, custom, dark }: { me: string; messageId: string; reaction?: Reaction | null; custom?: boolean; dark?: boolean }) {
  const s = useStyles();
  const [mine, setMine] = useState<Reaction | null>(reaction ?? null);
  const [asking, setAsking] = useState<Reaction | null>(null);
  const [sent, setSent] = useState(0); // bump = show "Thanks" and the little pop once
  useEffect(() => { if (reaction) setMine(reaction); }, [reaction]); // a live update has no reaction: keep yours
  const send = async (text: string, inputs?: Record<string, unknown>) => {   // Teams' form or Max's own
    const r = await api.feedback({ as: me, message_id: messageId, reaction: asking!, text, inputs });
    setMine(r.reaction);
    setAsking(null);
    setSent((n) => n + 1);
  };
  const thumb = (r: Reaction) => {
    const on = mine === r;
    const Icon = r === "like" ? (on ? ThumbLike16Filled : ThumbLike16Regular) : (on ? ThumbDislike16Filled : ThumbDislike16Regular);
    const label = r === "like" ? "Like" : "Dislike";
    return (
      <Tooltip content={label} relationship="label">
        <Button size="small" appearance="subtle" aria-pressed={on} onClick={() => setAsking(r)} data-testid={`feedback-${r}`}
          icon={<Icon key={on ? `${sent}` : "off"} className={mergeClasses(on && s.thumbOn, on && sent > 0 && s.thumbPop)} />} />
      </Tooltip>
    );
  };
  return (
    <div className={s.thumbs}>
      {sent > 0 && <span key={sent} className={s.thanks} role="status">Thanks for your feedback</span>}
      {thumb("like")}
      {thumb("dislike")}
      {custom ? (
        <MaxFeedbackForm me={me} messageId={messageId} reaction={asking} dark={!!dark} onClose={() => setAsking(null)}
          onSubmit={(inputs) => send("", inputs)} />
      ) : (
        <FeedbackForm reaction={asking} onClose={() => setAsking(null)} onSubmit={(text) => send(text)} />
      )}
    </div>
  );
}

// ---------------------------------------------------------------- jumping to a linked message / file

/** Scroll an element into view and highlight it briefly (Teams does this when a link opens a message).
 *  Waits for it to appear (the place may still be loading). A child with data-flash is highlighted instead. */
export function flashTarget(selector: string, waitMs = 4000) {
  const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const until = Date.now() + waitMs;
  const tick = () => {
    const el = document.querySelector<HTMLElement>(selector);
    if (!el) { if (Date.now() < until) window.setTimeout(tick, 60); return; }
    el.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
    const target = el.querySelector<HTMLElement>("[data-flash]") ?? el;
    const css = getComputedStyle(target);
    const bg = css.getPropertyValue("--colorBrandBackground2").trim() || "rgba(91, 95, 199, 0.18)";
    const ring = css.getPropertyValue("--colorBrandStroke2").trim() || "rgba(91, 95, 199, 0.5)";
    // a chat bubble gets a ring around it; a channel post (inside its thread card) an accent bar on the left
    const lit = { backgroundColor: bg, boxShadow: target !== el ? `0 0 0 2px ${ring}` : `inset 3px 0 0 ${ring}` };
    target.dataset.flashing = "1";
    const done = () => { delete target.dataset.flashing; };
    target.animate([{ ...lit, offset: 0 }, { ...lit, offset: reduce ? 0.9 : 0.45 }], { duration: reduce ? 2000 : 2400, easing: "ease-out" })
      .finished.then(done, done);
  };
  window.setTimeout(tick, 0);
}

export const flashMessage = (id: string) => flashTarget(`[data-msg-id="${CSS.escape(id)}"]`);

/** A message list that is scrolled to the newest message stays there when something in it grows by itself (a card
 *  Max refreshed for you, a note under a card), like Teams. `atBottom` says whether you are reading the newest. */
export function useStayAtBottom(scroller: React.RefObject<HTMLElement | null>, atBottom: () => boolean, deps: unknown[]) {
  useEffect(() => {
    const el = scroller.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => { if (atBottom()) el.scrollTop = el.scrollHeight; });
    Array.from(el.children).forEach((c) => ro.observe(c));
    return () => ro.disconnect();
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
}
