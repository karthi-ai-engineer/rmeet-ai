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

// ---------------- Teams calls (Step 12: teams_sim/cloud/calls.py)

/** The call page's lobby: the meeting, who is invited, the running call (if any), whether it can be joined now. */
export interface ApiCallLobby {
  event_id: string; subject: string; start: string; end: string;
  chat_id: string | null;          // the meeting's chat (the call page shows it in its Chat pane)
  people: { id: string; name: string; voice: string }[];
  call_id: string | null; can_join: boolean; why: string | null;
  mute_mic_while_playing: boolean; // [calls]: the mic is muted while any voice plays ...
  mute_after_ms: number;           // ... and this long after ([calls] mute_after_ms)
  max_voice: string;
}
/** One line of what Max understood (Max's developer view; the real Teams never sees it). */
export interface ApiHeardLine {
  n: number; speaker: number; name: string; start_ms: number; end_ms: number; utc: string; text: string;
  for_max: "called" | "follow_up" | null;
}
/** A line Max said in the call (Step 12b; developer view). cut = someone talked over him and he stopped. */
export interface ApiSaidLine { id: number | string | null; text: string; ms: number; utc: string; cut: boolean }
export interface CallPerson { index: number; id: string; name: string; here: boolean }
export type MaxPresence = "connecting" | "in" | "absent";
/** Max's face in the call: heard = pop up + orange border + chime (the page draws it). */
export type MaxFace = "listening" | "heard" | "thinking" | "speaking" | "asleep";
/** JSON on the call socket (binary messages are voices to play: 16-byte header + PCM16). */
export type CallEvent =
  | { type: "state"; call_id: string; event_id: string; subject: string; started_utc: string; me_index: number | null;
      people: CallPerson[]; max: { state: MaxPresence; reason: string | null }; recording: boolean;
      face: { state: MaxFace; move: string | null } | null; heard: ApiHeardLine[]; said?: ApiSaidLine[] }
  | ({ type: "person" } & CallPerson)
  | { type: "max"; state: MaxPresence; reason: string | null }
  | { type: "recording"; on: boolean }
  | { type: "face"; state: MaxFace; move: string | null }
  | { type: "heard"; line: ApiHeardLine }
  | { type: "say"; id: number | string | null; text: string; ms: number; utc: string }   // Max starts saying this
  | { type: "clear"; id: number | string | null }                                       // stop Max's voice now
  | { type: "replaced" }
  | { type: "ended" };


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

/** A plan in the Plans tab (Step 8), as Max keeps it. status "late" is worked out by Max from the due date. */
export interface ApiPlanTask {
  id: number; title: string; owner: string; owner_id: string; due: string | null; due_text: string;
  status: "late" | "blocked" | "open" | "done"; note: string; confirmed: boolean;
}
export interface ApiPlan { id: number; title: string; owner: string; progress: string; updated: string; tasks: ApiPlanTask[] }

/** A decision in a channel's Plans tab (Step 10): removed ones are never sent. */
export interface ApiDecision {
  id: number; what: string; topic: string; decided_by_name: string; logged_by_name: string;
  decided_at: string; day_text: string; state: "active" | "replaced"; replaced_by: number | null; can_remove: boolean;
}

/** A failed call. `status` is the HTTP status (0 = the server could not be reached). The JSON error body is kept:
 *  `error` = Max's sentence for people, `fields` = per-field problems (400), `body` = the whole body (409 carries `setup`). */
export class ApiError extends Error {
  status: number;
  error: string | null;
  fields: Record<string, string>;
  body: Record<string, unknown> | null;
  constructor(message: string, status: number, body: Record<string, unknown> | null = null) {
    super(message);
    this.status = status;
    this.body = body;
    this.error = typeof body?.error === "string" ? body.error : null;
    this.fields = body?.fields && typeof body.fields === "object" ? body.fields as Record<string, string> : {};
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try { r = await fetch(path, init); } catch { throw new ApiError(`${init?.method ?? "GET"} ${path}: not reachable`, 0); }
  if (!r.ok) {
    let body: Record<string, unknown> | null = null;
    try { const j = await r.json(); if (j && typeof j === "object" && !Array.isArray(j)) body = j; } catch { /* not JSON */ }
    throw new ApiError(`${init?.method ?? "GET"} ${path}: ${r.status}`, r.status, body);
  }
  return r.json() as Promise<T>;
}
const as = (me: string) => `as=${encodeURIComponent(me)}`;
const postJson = <T,>(path: string, body: object) =>
  call<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

/** What a person sees when a call failed: Max's own sentence if it sent one, else a plain fallback. */
export function problemText(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.error) return e.error;
    if (e.status === 0 || e.status === 502 || e.status === 503) return "Max isn't reachable right now. Try again in a moment.";
    return `Something went wrong (${e.status}). Try again.`;
  }
  return "Something went wrong. Try again.";
}

// ---------------- Max's setup page (Step 10): GET /api/max/setup, POST /api/max/setup/<screen>

export type SetupScreen = "places" | "approvals" | "time" | "limits" | "style";
export type Approver = "asker" | "lead" | "either";
export interface ApiSetupPlace {
  key: string; name: string; kind: "channel" | "private_channel" | "group_chat"; team: string | null;
  reading: boolean; history_days: number; default_history_days: number;
  state: "ready" | "reading" | "forgetting" | "off"; can_change: boolean;
  changed_by: string | null; changed_at: string | null;
}
export type LimitValue = number | boolean | string | (string | number)[];
export interface ApiLimit {
  field: string; label: string; value: LimitValue; unit?: string | null;
  kind: "number" | "int" | "bool" | "text" | "list";
  min?: number | null; max?: number | null; step?: number | null; why?: string | null; section?: string;
  /** true: "more than min" / "less than max" (min itself is not allowed) */
  min_exclusive?: boolean; max_exclusive?: boolean;
}
export interface ApiSetupTime {
  team_timezone: string; work_days: string[]; work_start: string; work_end: string; nightly_check_at: string;
  digest: { on: boolean; day: string; time: string };
}
export interface ApiSetupApprovals {
  post_elsewhere: Approver; tasks: Approver;
  choices: { post_elsewhere: Approver[]; tasks: Approver[] };
  fixed: { action: string; who: Approver; why: string }[];
}
export interface ApiSetup {
  viewer: { id: string; name: string; role: "admin" | "owner" | "member" };
  can_open: boolean;
  home_team: { name: string | null; ok: boolean; problem: string | null } | null;
  may_edit: Partial<Record<SetupScreen, boolean>>;
  version: number;
  problem: string | null;
  places: ApiSetupPlace[];
  history_choices: number[];
  approvals: ApiSetupApprovals | null; // null: not for this viewer (team owners, chat members)
  time: ApiSetupTime | null;
  limits: { main: ApiLimit[]; all: ApiLimit[] } | null;
  style: { emoji: boolean; follow_up_window_min: number } | null;
}
export interface ApiSetupSaved { ok: true; changed: { field: string; old: unknown; new: unknown }[]; note?: string | null; setup: ApiSetup }
export interface ApiSetupChange { at: string; by_name: string; screen: string; what: string; old: unknown; new: unknown }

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
    call<{ plans: ApiPlan[]; decisions?: ApiDecision[] }>(`/api/max/plans?channel=${encodeURIComponent(channel)}&${as(me)}`),
  /** Remove a wrong decision (team lead, the channel's owners, who logged it, who made it). 409 = already removed. */
  removeDecision: (me: string, id: number, channel: string) =>
    postJson<{ ok: true; removed: number; restored: number | null }>(`/api/max/plans/decisions/${id}/remove`, { as: me, channel }),
  /** Max's settings as this person may see and change them (everyone gets 200; `can_open` says if Setup shows). */
  setup: (me: string) => call<ApiSetup>(`/api/max/setup?${as(me)}`),
  /** Save one screen: only the changed fields, with the version the page loaded (409 = changed meanwhile). */
  saveSetup: (me: string, screen: SetupScreen, version: number, changes: Record<string, unknown>) =>
    postJson<ApiSetupSaved>(`/api/max/setup/${screen}`, { as: me, version, changes }),
  /** Recent setup changes, newest first (only what this person may see). */
  setupChanges: (me: string) => call<{ changes: ApiSetupChange[] }>(`/api/max/setup/changes?${as(me)}`),
};

/** Teams calls (Step 12): the call page. */
export const callApi = {
  lobby: (me: string, event: string) => call<ApiCallLobby>(`/api/calls/meeting/${encodeURIComponent(event)}?${as(me)}`),
  /** Join the meeting's call (a second join: the same call). 403 not invited, 409 ended / too early. */
  join: (me: string, event: string) =>
    postJson<{ call_id: string; event_id: string; subject: string; started_utc: string; max: MaxPresence }>("/api/calls/join", { event_id: event, as: me }),
  leave: (me: string, callId: string) => postJson<{ ok: boolean }>(`/api/calls/${encodeURIComponent(callId)}/leave`, { as: me }),
  /** A simulated person says a line (the local voice server speaks it; 503 = voice server off). */
  say: (callId: string, who: string, text: string) =>
    postJson<{ ok: boolean; index: number; ms: number }>(`/api/calls/${encodeURIComponent(callId)}/say`, { as: who, text }),
  voice: () => call<{ ok: boolean; model: boolean }>("/api/calls/voice"),
  socketUrl: (me: string, callId: string) =>
    `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/calls/${encodeURIComponent(callId)}/live?${as(me)}`,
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
