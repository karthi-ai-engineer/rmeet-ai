// Talking to the simulator server (teams_sim/server.py): plain fetch helpers + one live connection per tab.
// URLs are relative, so this works when the server serves the screens (port 5100) and through the Vite proxy (npm run dev).
import { useEffect, useRef } from "react";

/** Showcase mode: the agreed design showcases (fake Max answers, scripted moments) run on mock data.
 *  Any of these URL params turns it on. Without them the screens use the real server (real mode). */
export const SHOWCASE = ["demo", "fresh", "step"].some((p) => new URLSearchParams(window.location.search).has(p));

// ---------------------------------------------------------------- shapes (as the server sends them)

export interface ApiPerson { id: string; name: string; role: string; is_bot: number; teams_id?: string } // teams_id: "29:…" (only `me`)
export interface ApiChannel { id: string; team_id: string; name: string; private: number; pos: number }
export interface ApiTeam { id: string; name: string; members: string[]; owners: string[]; channels: ApiChannel[] }
export interface ApiChat { id: string; kind: "max" | "group" | "oneToOne" | "meeting"; title: string | null; members: string[] } // meeting = a Teams meeting's chat
export interface World { me: ApiPerson; people: ApiPerson[]; directory: Record<string, string>; teams: ApiTeam[]; chats: ApiChat[] }

/** A file in a channel's Files tab (newest change first). `version` = latest; `versions` = every version, oldest first. */
export interface ApiFileVersion { v: number; by: string; at: string; size: number }
export interface ApiFile { id: string; name: string; place: string; version: number; by: string; at: string; size: number; versions: ApiFileVersion[] }

/** One of Max's citations (Teams' citation entity): the [n] marker in the text, the card it opens, the exact spot. */
export interface ApiCitation { n: number; title: string; abstract: string; url: string | null; keywords: string[] }
export type Reaction = "like" | "dislike";

/** Max's answer to a card button or refresh (Teams' adaptiveCard/action invoke response): a card shown in place of
 *  this one (to this person only), or a short message Teams shows under the card. */
export type CardActionResponse =
  | { statusCode: 200; type: "application/vnd.microsoft.card.adaptive"; value: object }
  | { statusCode: 200; type: "application/vnd.microsoft.activity.message"; value: string };
export const CARD_TYPE = "application/vnd.microsoft.card.adaptive";
/** A message's Adaptive Card (the first one), if it has one. */
export const cardOf = (m: { attachments: { contentType?: string; content?: object }[] }) =>
  m.attachments.find((a) => a.contentType === CARD_TYPE && a.content)?.content;

export interface ApiMessage {
  id: string;
  where_kind: "channel" | "chat";
  where_id: string;
  thread_id: string | null;
  author: string;
  text: string;
  mentions: string[];
  attachments: { contentType?: string; content?: object }[];
  quote: { id: string; author: string; text: string } | null;
  created_at: string; // UTC ISO
  edited_at: string | null;
  deleted: number;
  ai_label: number; // the bot marked it "AI generated"
  feedback: number; // the bot asked for 👍/👎: 1 = Teams' form, 2 = its own form (Teams asks it: message/fetchTask)
  citations: ApiCitation[];
  my_reaction?: Reaction | null; // lists only: the thumb this person sent (live events don't carry it)
}

/** ApiMessage.feedback: the bot asked for its OWN 👍/👎 form (Teams asks it for the dialog: message/fetchTask). */
export const FEEDBACK_CUSTOM = 2;

/** Where a Teams / SharePoint link points (GET /api/links). */
export type LinkTarget =
  | { type: "message"; kind: "channel" | "chat"; where: string; thread_id: string | null; message_id: string; deleted: boolean }
  | { type: "file"; channel: string; file_id: string }
  | { type: "meeting"; kind: "chat"; where: string }; // a Teams meeting's join link: its meeting chat

/** A meeting as the Calendar screen shows it to one person (GET /api/calendar). Times UTC ISO. */
export type Answer = "organizer" | "none" | "accepted" | "tentativelyAccepted" | "declined";
export interface ApiMeeting {
  id: string; subject: string; start: string; end: string; organizer: string; is_organizer: boolean;
  people: { id: string | null; name: string; address: string; response: Answer; outside: boolean }[];
  my_response: Answer; show_as: "free" | "tentative" | "busy" | "oof" | "workingElsewhere";
  online: boolean; join_url: string | null; chat_id: string | null; cancelled: boolean; by_max: boolean;
  location: string; private: boolean; series: string | null; agenda: string[]; notes: string;
  brief: boolean; // Max posted in the meeting chat (the brief)
}
/** A mail as the Mail screen shows it (GET /api/mail). body = the mail's HTML. */
export interface ApiMail {
  id: string; subject: string; from: { name: string; address: string };
  to: { name: string; address: string }[]; cc: { name: string; address: string }[];
  at: string; body: string; preview: string; is_read: boolean; folder: "inbox" | "sentitems";
  meeting_type: "meetingRequest" | "meetingCancelled" | null;
  written_with_max: boolean; approved_by: string | null; approved_at: string | null;
}
export interface ApiThread extends ApiMessage { replies: ApiMessage[] }

export type LiveEvent =
  | { type: "message"; message: ApiMessage; stream_id?: string | null }
  | { type: "update"; message: ApiMessage }
  | { type: "typing"; kind: string; where: string; thread_id: string | null; who: string }
  | { type: "stream"; kind: string; where: string; thread_id: string | null; stream_id: string; text: string }
  | { type: "reset" }
  | { type: "clock" } // time travel: the simulated time moved
  | { type: "calendar" } // a meeting in my calendar changed
  | { type: "mail" } // new mail in my mailbox
  | { type: "chats" } // a meeting chat I'm in was made or renamed
  | { type: "outbound" } // something was sent (the "Mail sent outside" counter)
  | { type: "connected" }; // made here: the connection is (again) open, so reload: anything sent before it opened was missed
/** The simulated time. team_timezone and brief_lead_min come from Max's settings ([time], [briefs] lead_min). */
export interface SimClock { now: string; offset_s: number; tz: string; team_timezone: string; brief_lead_min: number; start: string }

// ---------------- Max's knowledge (the simulator passes these through to Max: /api/max/*)

/** Where a piece comes from, exactly (file pieces: sheet + rows, slide, page, section, picture or summary). */
export interface KnowledgeLocation {
  kind: "thread" | "chat" | "file";
  place: string;
  messages?: string[]; root?: string;
  name?: string; version?: string; sheet?: string; rows?: [number, number];
  slide?: number; page?: number; section?: string; image?: boolean | string; summary?: boolean;
}
export interface KnowledgePiece {
  id: number; title: string; text: string; author: string;
  modified: string; // UTC ISO
  source: "thread" | "chat" | "file"; location: KnowledgeLocation; place_key: string;
}
/** One search result. The ranks say which search found it (keyword, meaning or both). */
export interface KnowledgeHit { piece: KnowledgePiece; score: number; keyword_rank?: number | null; meaning_rank?: number | null }
export interface KnowledgeSearch { question: string; hits: KnowledgeHit[] }
export type FileQuality = "ok" | "partly_ocr" | "failed";
export interface KnowledgeStatus {
  state: "starting" | "reading" | "ready" | "error";
  last_update: string | null; seconds: number | null; error: string | null;
  read: { places?: number; messages?: number; files?: number; file_versions?: number; skipped_old?: number };
  stats: { places: number; messages?: number; pieces: number; vectors: number; files: number; extractions_failed: number };
  meaning_search: boolean; ai_vision: boolean;
  files: { name: string; version: string; quality: FileQuality | null; note: string }[];
  places: { name: string; private: boolean; members: number }[];
}

// ---------------------------------------------------------------- fetch helpers

/** A failed call; `status` is the HTTP status (0 = the server could not be reached). */
/** A plan in the Plans tab (Step 8), as Max keeps it. status "late" is worked out by Max from the due date. */
export interface ApiPlanTask {
  id: number; title: string; owner: string; owner_id: string; due: string | null; due_text: string;
  status: "late" | "blocked" | "open" | "done"; note: string; confirmed: boolean;
}
export interface ApiPlan { id: number; title: string; owner: string; progress: string; updated: string; tasks: ApiPlanTask[] }

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) { super(message); this.status = status; }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try { r = await fetch(path, init); } catch { throw new ApiError(`${init?.method ?? "GET"} ${path}: not reachable`, 0); }
  if (!r.ok) throw new ApiError(`${init?.method ?? "GET"} ${path}: ${r.status}`, r.status);
  return r.json() as Promise<T>;
}
const as = (me: string) => `as=${encodeURIComponent(me)}`;

export const api = {
  state: (me: string) => call<World>(`/api/state?${as(me)}`),
  threads: (me: string, channel: string) => call<ApiThread[]>(`/api/channels/${encodeURIComponent(channel)}/threads?${as(me)}`),
  chatMessages: (me: string, chat: string) => call<ApiMessage[]>(`/api/chats/${encodeURIComponent(chat)}/messages?${as(me)}`),
  files: (me: string, channel: string) => call<ApiFile[]>(`/api/channels/${encodeURIComponent(channel)}/files?${as(me)}`),
  /** The file itself (opens in the browser for PDF/images, downloads for Office files). No `v` = latest version. */
  fileUrl: (me: string, id: string, v?: number) => `/api/files/${encodeURIComponent(id)}?${as(me)}${v ? `&v=${v}` : ""}`,
  post: (body: { as: string; kind: "channel" | "chat"; where: string; text: string; thread_id?: string; quote_id?: string }) =>
    call<ApiMessage>("/api/messages", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  /** The feedback form was sent: the server hands it to Max (invoke message/submitAction). Max's own form: its inputs. */
  feedback: (body: { as: string; message_id: string; reaction: Reaction; text: string; inputs?: Record<string, unknown> }) =>
    call<{ message_id: string; reaction: Reaction }>("/api/feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  /** Max's own feedback form: the server asks Max for it like Teams does (invoke message/fetchTask). */
  feedbackForm: (body: { as: string; message_id: string; reaction: Reaction }) =>
    call<{ title: string; card: object }>("/api/feedback-form", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  /** A card button (trigger "manual") or a card refreshing for this person ("automatic"): Teams' invoke to Max. */
  cardAction: (body: { as: string; message_id: string; verb?: string; data?: Record<string, unknown>; trigger: "manual" | "automatic" }) =>
    call<CardActionResponse>("/api/card-action", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  /** Where a link points, if `me` may open it (403 = no access, 404 = not in this Teams). */
  link: (me: string, url: string) => call<LinkTarget>(`/api/links?url=${encodeURIComponent(url)}&${as(me)}`),
  reset: () => call<{ ok: boolean }>("/api/reset", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }),
  /** The simulated time (time travel: simulator only; Max shares it). */
  clock: () => call<SimClock>("/api/clock"),
  travel: (to: "hour" | "tomorrow_9" | "monday_9" | "back") =>
    call<SimClock>("/api/clock", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ to }) }),
  /** Time travel to just before Max's brief for `me`'s next meeting: brief lead + 1 min before it (404 = none). */
  beforeMeeting: (me: string) =>
    call<SimClock>("/api/clock", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ to: "before_meeting", as: me }) }),
  /** Time travel to an exact moment (forward only). */
  travelTo: (at: string) =>
    call<SimClock>("/api/clock", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ at }) }),
  /** My meetings between two days (YYYY-MM-DD, days in the team's time zone; `to` not included). */
  calendar: (me: string, from: string, to: string) =>
    call<ApiMeeting[]>(`/api/calendar?${as(me)}&from=${from}&to=${to}`),
  respond: (me: string, id: string, response: "accepted" | "tentativelyAccepted" | "declined") =>
    call<ApiMeeting>(`/api/calendar/${encodeURIComponent(id)}/respond`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ as: me, response }) }),
  cancelMeeting: (me: string, id: string, comment: string) =>
    call<ApiMeeting>(`/api/calendar/${encodeURIComponent(id)}/cancel`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ as: me, comment }) }),
  mail: (me: string, folder: "inbox" | "sent") => call<ApiMail[]>(`/api/mail?${as(me)}&folder=${folder}`),
  mailRead: (me: string, id: string) =>
    call<{ ok: boolean }>(`/api/mail/${encodeURIComponent(id)}/read`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ as: me, read: true }) }),
  /** Mail addressed outside the company (simulator only: never delivered, should stay 0). */
  outbound: () => call<{ count: number; items: { mail_id: string; address: string; at: string; subject: string }[] }>("/api/outbound"),
  /** What Max has read and how far it is (503 = Max is not running). */
  maxStatus: (me?: string) => call<KnowledgeStatus>(`/api/max/status${me ? `?${as(me)}` : ""}`), // names: only what `me` may see
  /** Search Max's knowledge as a person: only what that person may see. */
  maxSearch: (me: string, q: string, top = 8) =>
    call<KnowledgeSearch>(`/api/max/search?q=${encodeURIComponent(q)}&${as(me)}&top=${top}`),
  /** A channel's plans, from Max (the Plans tab, read-only): only for people in the channel. */
  maxPlans: (me: string, channel: string) =>
    call<{ plans: ApiPlan[] }>(`/api/max/plans?channel=${encodeURIComponent(channel)}&${as(me)}`),
};

// ---------------------------------------------------------------- live updates: one WebSocket per tab

const listeners = new Set<(e: LiveEvent) => void>();
let socket: WebSocket | null = null;
let liveAs = "";
let retryTimer = 0;
let retries = 0;

const emit = (e: LiveEvent) => listeners.forEach((fn) => fn(e));

/** Open (or switch) the live connection for this person. Reconnects by itself after a drop. */
export function startLive(me: string) {
  if (liveAs === me && socket) return;
  stopLive();
  liveAs = me;
  const open = () => {
    const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/live?${as(me)}`);
    socket = ws;
    ws.onopen = () => { retries = 0; emit({ type: "connected" }); }; // also the first time: closes the gap between loading and connecting
    ws.onmessage = (m) => { try { emit(JSON.parse(m.data)); } catch { /* not ours */ } };
    ws.onclose = () => {
      if (socket !== ws) return; // replaced on purpose
      socket = null;
      retryTimer = window.setTimeout(open, Math.min(10_000, 500 * 2 ** retries++));
    };
  };
  open();
}

export function stopLive() {
  window.clearTimeout(retryTimer);
  const ws = socket;
  socket = null;
  liveAs = "";
  ws?.close();
}

/** Listen to live events while the component is shown (and `enabled`). The latest handler is always used. */
export function useLive(handler: (e: LiveEvent) => void, enabled = true) {
  const ref = useRef(handler);
  ref.current = handler;
  useEffect(() => {
    if (!enabled) return;
    const fn = (e: LiveEvent) => ref.current(e);
    listeners.add(fn);
    return () => { listeners.delete(fn); };
  }, [enabled]);
}

// ---------------------------------------------------------------- times, shown in JST like the rest of the screens

const JST = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Tokyo", weekday: "short", day: "numeric", month: "short", year: "numeric",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
function parts(d: Date) {
  const p = Object.fromEntries(JST.formatToParts(d).map((x) => [x.type, x.value]));
  return { date: `${p.weekday} ${p.day} ${p.month}`, key: `${p.year}-${p.month}-${p.day}`, time: `${p.hour}:${p.minute}` };
}

/** "14:32" today, "Thu 20 Nov 14:32" on other days (channel posts). */
export function postTime(iso: string): string {
  const t = parts(new Date(iso));
  return t.key === parts(new Date()).key ? t.time : `${t.date} ${t.time}`;
}

/** Files tab: like posts, but "Today 14:32" (a bare time looks odd in a list of dates). */
export function fileTime(iso: string): string {
  const t = postTime(iso);
  return t.length <= 5 ? `Today ${t}` : t;
}

/** "84 KB", "2.1 MB" (at least 1 KB, like Teams). */
export function fileSize(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/** Chat bubbles: the time ("14:32") and the day divider ("Today", "Yesterday", "Thu 20 Nov"). */
export function chatTime(iso: string): { time: string; day: string } {
  const t = parts(new Date(iso));
  const today = parts(new Date()).key;
  const yesterday = parts(new Date(Date.now() - 86_400_000)).key;
  return { time: t.time, day: t.key === today ? "Today" : t.key === yesterday ? "Yesterday" : t.date };
}
