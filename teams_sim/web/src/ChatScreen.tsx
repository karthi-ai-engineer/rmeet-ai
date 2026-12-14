// The Chat screen (1:1 with Max, group chats, 1:1 chats). Real mode (`live` given): chats and messages from the
// simulator server, live updates, the real Max answers. Showcase mode: the agreed design demos on mock data.
// `pane`: one chat in a side pane (the call page's meeting Chat, Step 12b): no chat list, no header, tighter spacing.
import { useEffect, useMemo, useRef, useState } from "react";
import {
  Avatar,
  AvatarGroup,
  AvatarGroupItem,
  Badge,
  Button,
  Input,
  Tab,
  TabList,
  Text,
  Textarea,
  Tooltip,
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogSurface,
  DialogTitle,
  Checkbox,
  ToggleButton,
  Popover,
  PopoverSurface,
  PopoverTrigger,
  makeStyles, shorthands,
  mergeClasses,
  tokens,
} from "@fluentui/react-components";
import {
  ArrowCounterclockwise16Regular,
  ArrowReply16Regular,
  CalendarLtr20Regular,
  Attach20Regular,
  Call20Regular,
  Compose20Regular,
  Dismiss12Regular,
  Emoji20Regular,
  Filter20Regular,
  Search16Regular,
  Send20Filled,
  TextEditStyle20Regular,
  ThumbDislike16Regular,
  ThumbLike16Regular,
  Video20Regular,
  Sparkle20Regular,
  ThumbLike16Filled,
  ThumbDislike16Filled,
} from "@fluentui/react-icons";
import { CHATS, maxChatFor, type Chat, type ChatMessage } from "./chatMock";
import { PEOPLE, type PersonId } from "./mock";
import { FeedbackButtons, MAX_ORANGE, MaxAvatar, MessageFooter, RichText, personName, toSources, useStayAtBottom } from "./ui";
import { CardFrame } from "./CardsGallery";
import { LiveCard } from "./LiveCard";
import { CARDS, SORRY_CARD, SORRY_RETRIED_CARD, celebrateCard, welcomeCard } from "./cards";
import { FEEDBACK_CUSTOM, api, cardOf, chatTime, useLive, type ApiChat, type ApiMessage } from "./api";

const useStyles = makeStyles({
  wrap: { display: "flex", flex: 1, minWidth: 0, minHeight: 0 },
  // ---- left: chat list
  list: {
    width: "320px", flexShrink: 0, display: "flex", flexDirection: "column",
    backgroundColor: tokens.colorNeutralBackground2, borderRight: `1px solid ${tokens.colorNeutralStroke2}`,
  },
  listTop: { display: "flex", alignItems: "center", padding: "14px 12px 8px 16px", gap: "4px" },
  listTitle: { flex: 1, fontSize: tokens.fontSizeBase500, fontWeight: tokens.fontWeightBold },
  listSearch: { margin: "0 12px 8px" },
  section: {
    padding: "10px 16px 4px", fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground3,
    fontWeight: tokens.fontWeightSemibold,
  },
  item: {
    display: "flex", alignItems: "center", gap: "10px", padding: "8px 12px", margin: "0 6px", cursor: "pointer",
    borderRadius: tokens.borderRadiusMedium, ":hover": { backgroundColor: tokens.colorNeutralBackground1Hover },
  },
  itemActive: { backgroundColor: tokens.colorNeutralBackground1Selected, ":hover": { backgroundColor: tokens.colorNeutralBackground1Selected } },
  itemBody: { flex: 1, minWidth: 0 },
  itemTop: { display: "flex", alignItems: "baseline", gap: "6px" },
  itemName: { flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" },
  itemPreview: {
    display: "block", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
    color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200,
  },
  unread: { fontWeight: tokens.fontWeightBold, color: tokens.colorNeutralForeground1 },
  // ---- right: conversation
  conv: { flex: 1, display: "flex", flexDirection: "column", minWidth: 0, backgroundColor: tokens.colorNeutralBackground3 },
  convPane: { backgroundColor: "transparent", minHeight: 0 },
  scrollPane: { padding: "0 12px 12px" },
  colPane: { maxWidth: "calc(100% - 42px)" },
  composePane: { padding: "6px 12px 12px" },
  head: {
    display: "flex", alignItems: "center", gap: "12px", padding: "8px 16px 0 20px", flexShrink: 0,
    backgroundColor: tokens.colorNeutralBackground1, borderBottom: `1px solid ${tokens.colorNeutralStroke2}`,
  },
  headName: { fontSize: tokens.fontSizeBase400, fontWeight: tokens.fontWeightBold, whiteSpace: "nowrap" },
  headRight: { marginLeft: "auto", display: "flex", gap: "4px", paddingBottom: "8px" },
  scroll: { flex: 1, overflowY: "auto", padding: "8px 24px 16px" },
  inner: { maxWidth: "980px", margin: "0 auto", display: "flex", flexDirection: "column" },
  day: {
    display: "flex", alignItems: "center", gap: "12px", margin: "18px 0 8px",
    color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200,
    "::before": { content: '""', flex: 1, height: "1px", backgroundColor: tokens.colorNeutralStroke2 },
    "::after": { content: '""', flex: 1, height: "1px", backgroundColor: tokens.colorNeutralStroke2 },
  },
  row: { display: "flex", gap: "10px", marginTop: "2px", position: "relative" },
  rowFirst: { marginTop: "14px" },
  rowMine: { justifyContent: "flex-end" },
  avatarSlot: { width: "32px", flexShrink: 0 },
  col: { display: "flex", flexDirection: "column", maxWidth: "min(680px, 75%)", minWidth: 0 },
  colMine: { alignItems: "flex-end" },
  meta: { display: "flex", alignItems: "baseline", gap: "8px", marginBottom: "2px", fontSize: tokens.fontSizeBase200 },
  maxName: { color: MAX_ORANGE, fontWeight: tokens.fontWeightSemibold },
  bubble: {
    position: "relative", padding: "8px 12px", borderRadius: tokens.borderRadiusLarge, boxShadow: tokens.shadow2,
    backgroundColor: tokens.colorNeutralBackground1, color: tokens.colorNeutralForeground1,
    ":hover > .msg-actions": { opacity: 1 },
  },
  bubbleMine: { backgroundColor: tokens.colorBrandBackground2, boxShadow: "none" },
  actions: {
    position: "absolute", top: "-16px", right: "8px", display: "flex", gap: "2px", padding: "2px",
    opacity: 0, transitionProperty: "opacity", transitionDuration: tokens.durationFaster,
    backgroundColor: tokens.colorNeutralBackground1, borderRadius: tokens.borderRadiusMedium, boxShadow: tokens.shadow8,
  },
  react: {
    minWidth: "28px", height: "28px", border: "none", background: "transparent", cursor: "pointer",
    borderRadius: tokens.borderRadiusMedium, fontSize: "15px", ":hover": { backgroundColor: tokens.colorNeutralBackground1Hover },
  },
  quote: {
    borderLeft: `3px solid ${tokens.colorBrandStroke1}`, padding: "4px 8px", marginBottom: "6px",
    backgroundColor: tokens.colorNeutralBackground3, borderRadius: tokens.borderRadiusSmall, fontSize: tokens.fontSizeBase200,
  },
  reactions: { display: "flex", gap: "4px", marginTop: "4px" },
  reactionChip: {
    display: "inline-flex", alignItems: "center", gap: "4px", padding: "1px 8px", fontSize: tokens.fontSizeBase200,
    borderRadius: tokens.borderRadiusCircular, backgroundColor: tokens.colorNeutralBackground1,
    border: `1px solid ${tokens.colorNeutralStroke2}`,
  },
  // a reaction Max puts on the person's message (Teams agent reactions): pops in once, no loop
  botChip: {
    cursor: "default", ...shorthands.borderColor(tokens.colorBrandStroke2), backgroundColor: tokens.colorBrandBackground2,
    animationName: {
      "0%": { transform: "scale(0.3)", opacity: 0 },
      "60%": { transform: "scale(1.15)", opacity: 1 },
      "100%": { transform: "scale(1)", opacity: 1 },
    },
    animationDuration: "360ms", animationTimingFunction: "cubic-bezier(0.2, 0.9, 0.3, 1)", animationFillMode: "both",
    "@media (prefers-reduced-motion: reduce)": { animationName: "none" },
  },
  feedback: { display: "flex", gap: "2px" },
  time: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase100 },
  typing: { display: "inline-flex", gap: "4px", padding: "12px 14px" },
  dot: {
    width: "6px", height: "6px", borderRadius: "50%", backgroundColor: tokens.colorNeutralForeground3,
    animationName: { "0%, 60%, 100%": { opacity: 0.3, transform: "translateY(0)" }, "30%": { opacity: 1, transform: "translateY(-3px)" } },
    animationDuration: "1.2s", animationIterationCount: "infinite",
  },
  // ---- compose
  compose: { padding: "8px 24px 18px", flexShrink: 0 },
  composeBox: {
    maxWidth: "980px", margin: "0 auto", borderRadius: tokens.borderRadiusLarge, overflow: "hidden",
    backgroundColor: tokens.colorNeutralBackground1, border: `1px solid ${tokens.colorNeutralStroke1}`,
    borderBottom: `2px solid ${tokens.colorBrandStroke1}`,
  },
  replyingTo: {
    display: "flex", alignItems: "center", gap: "8px", margin: "8px 8px 0", padding: "4px 8px",
    borderLeft: `3px solid ${tokens.colorBrandStroke1}`, backgroundColor: tokens.colorNeutralBackground3,
    borderRadius: tokens.borderRadiusSmall, fontSize: tokens.fontSizeBase200,
  },
  composeText: { width: "100%", "& textarea": { maxHeight: "160px" } },
  composeBar: { display: "flex", alignItems: "center", gap: "2px", padding: "0 6px 6px" },
  hint: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase100, marginLeft: "6px" },
  // showcase controls: simulator chrome (same striped look as the simulator bar), never part of Teams
  showcase: {
    display: "flex", alignItems: "center", gap: "8px", height: "28px", padding: "0 4px 0 10px", borderRadius: tokens.borderRadiusCircular,
    color: "#ffffff", fontSize: tokens.fontSizeBase200, whiteSpace: "nowrap",
    backgroundImage: "repeating-linear-gradient(135deg, #1b1a19 0 10px, #252423 10px 20px)",
  },
  showcaseTag: { fontWeight: tokens.fontWeightSemibold, letterSpacing: "0.04em", color: "#ffd8a8", fontSize: tokens.fontSizeBase100 },
  showcaseBtn: { color: "#ffffff", minWidth: "auto", ":hover": { color: "#ffd8a8" } },
});

interface Canned {
  statuses: string[]; text: string; sources?: { n: number; title: string; where: string }[]; followUps?: string[];
  card?: { before: object; after?: object; done?: boolean; afterText?: string; retry?: string };
  statusMs?: number; // how long each status line shows (default 0.8 s)
  long?: boolean;    // a long task: Max reacts ⏳ on the question, then ✅ when done (Teams reactions)
  system?: boolean;  // a notice, not AI-written text (no AI label, no 👍/👎)
  error?: boolean;   // the answer fails: Max sends the "sorry" card instead (Try again re-asks `retry`)
}
const EMAIL_CARD = CARDS.find((c) => c.id === "email")!;
const NAMES: Record<PersonId, string> = { prince: "Prince", praga: "Praga", rachitaa: "Rachitaa", karthi: "Karthi" };
function cannedAnswer(q: string, me: PersonId = "prince"): Canned {
  const s = q.toLowerCase();
  if (s.includes("what can you do")) return {
    statuses: ["Getting my list…"],
    text: "Here's what I can do for you:\n🔎 **Find answers** in your team's chats, files and plans, always with sources\n📋 **Keep plans up to date** and remind owners, kindly\n📅 **Prepare meeting briefs** before your meetings\n✉️ **Write emails and book meetings**, only after you approve\n⏰ **Remind you** about anything, at the time you pick",
    followUps: ["What did I miss?", "What's on my plate this week?", "Summarise all supplier threads this month"],
  };
  if (s.includes("summar") && s.includes("supplier")) return {
    long: true, statusMs: 1200,
    statuses: ["Finding supplier threads from November…", "Reading 14 threads in Procurement and New model sync…", "Reading Supplier B quote.pdf…", "Pulling out prices, dates and open questions…", "Checking the summary against the sources…"],
    text: "**Supplier threads in November (14 threads, 2 suppliers):**\n📦 **Supplier A:** GPU price fixed until March, delivery on time for **15 Jan** [1]\n💴 **Supplier B:** **6% cheaper**, but ships **2 weeks later**, which would push the launch [2]\n🧠 **Memory:** prices up **16%** since October; the 5% price rise from 1 Jan covers it [3]\n❓ **Open:** Supplier B hasn't confirmed a firm delivery date yet [2]",
    sources: [
      { n: 1, title: "Procurement › Suppliers, 12 Nov", where: "Praga, 10:14" },
      { n: 2, title: "New model sync", where: "Praga, yesterday 16:10" },
      { n: 3, title: "Parts prices.xlsx › Memory", where: "rows 2-4, Oct and Nov" },
    ],
    followUps: ["Ask Praga to chase Supplier B", "Compare both suppliers in a table"],
  };
  if (s.includes("mark") && s.includes("done")) return {
    system: true, statuses: ["Updating the New model launch plan…"],
    text: "✅ Done: **Price list** is marked done.",
    card: { before: celebrateCard(NAMES[me]) },
  };
  if (s.includes("northwind")) return {
    error: true, statuses: ["Searching team chats and files…", "Reading 3 threads…"],
    text: "📅 Northwind last heard from us on **12 Nov**, and that message still says **8 Jan** [1]. Nobody has told them the new date (**15 Jan**) yet.",
    sources: [{ n: 1, title: "Sales › Big accounts", where: "Rachitaa, 12 Nov" }],
    followUps: ["Draft an update to Northwind", "Who owns the Northwind account?"],
  };
  if (s.includes("email")) return {
    statuses: ["Searching team chats and files…", "Writing the email…", "Checking the facts…"],
    text: "Here's the email to Prince. **It's only sent after you approve it.**",
    card: { before: EMAIL_CARD.before, after: EMAIL_CARD.after, afterText: "✅ Done. The email went to Prince from Max's mailbox." },
  };
  if (s.includes("plate") || s.includes("tasks")) return {
    statuses: ["Checking your plans…", "Reading your calendar…"],
    text: "**3 open items this week:**\n⚠️ Price list (new model launch) was due **Mon 24 Nov** [1]\n⏰ Supplier report due **Mon 1 Dec** [1]\n📅 New model check-in **Fri 28 Nov, 10:00 JST** [2]",
    sources: [{ n: 1, title: "Launch plan", where: "Product Planning › Plans" }, { n: 2, title: "Calendar", where: "New model check-in" }],
    followUps: ["Remind me about the price list tomorrow", "What's late in the launch plan?"],
  };
  if (s.includes("decide") || s.includes("decision")) return {
    statuses: ["Searching team chats and files…", "Reading 3 threads…", "Checking the answer…"],
    text: "📌 **Decided on 20 Nov:** all desktop models go up **5% from 1 Jan**, because of the memory price rise [1].\nQuotes sent **before 1 Dec** keep the old price [1].",
    sources: [{ n: 1, title: "Pricing thread, 20 Nov", where: "Prince, 14:32 and 14:52" }],
    followUps: ["Who tells the big accounts?", "Show the memory price change"],
  };
  if (s.includes("cost") || s.includes("price") || s.includes("total")) return {
    statuses: ["Searching team chats and files…", "Reading Parts prices.xlsx › Memory…", "Calculating…", "Checking the numbers…"],
    text: "**Total memory cost in November: ¥57,600** per set of one of each module (16 GB ¥9,100 + 32 GB ¥16,900 + 64 GB ¥31,600) [1].\nThat's **+16%** on October (¥49,600).",
    sources: [{ n: 1, title: "Parts prices.xlsx › Memory", where: "rows 2-4, Oct and Nov (sum by code)" }],
    followUps: ["Compare with September", "Show the GPU prices too", "Who decided the 5% price rise?"],
  };
  return {
    statuses: ["Searching team chats and files…", "Reading 2 threads…"],
    text: "This is a design mock-up, so I'm not connected yet. In the real simulator I'd answer here, with sources.",
  };
}

export const PROMPT_STARTERS = [
  { title: "What did I miss?", prompt: "Catch me up on my departments since yesterday" },
  { title: "What's on my plate?", prompt: "What are my open tasks and meetings this week?" },
  { title: "Find a decision", prompt: "What did we decide about desktop prices?" },
  { title: "Numbers from a file", prompt: "What's the total memory cost in November in Parts prices?" },
  { title: "Make a plan", prompt: "Make a plan for the new model launch by 15 Jan" },
  { title: "Remind me", prompt: "Remind me tomorrow at 10:00 to check the supplier report" },
];

const useWelcome = makeStyles({
  wrap: { display: "flex", flexDirection: "column", alignItems: "center", textAlign: "center", padding: "48px 16px 24px", gap: "6px" },
  name: { fontSize: tokens.fontSizeBase600, fontWeight: tokens.fontWeightSemibold, marginTop: "10px" },
  desc: { maxWidth: "520px", color: tokens.colorNeutralForeground2, marginTop: "6px" },
  grid: { display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: "10px", marginTop: "26px", width: "100%", maxWidth: "820px", textAlign: "left" },
  tile: {
    padding: "12px 14px", borderRadius: tokens.borderRadiusLarge, cursor: "pointer", backgroundColor: tokens.colorNeutralBackground1,
    border: `1px solid ${tokens.colorNeutralStroke2}`, display: "flex", flexDirection: "column", gap: "4px",
    transitionProperty: "box-shadow, border-color", transitionDuration: tokens.durationFaster,
    ":hover": { boxShadow: tokens.shadow8, border: `1px solid ${tokens.colorBrandStroke1}` },
  },
  label: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, marginTop: "26px" },
  list: { display: "flex", flexDirection: "column", gap: "2px", width: "320px" },
  listItem: { padding: "8px 10px", borderRadius: tokens.borderRadiusMedium, cursor: "pointer", ":hover": { backgroundColor: tokens.colorNeutralBackground1Hover } },
});

/** What Teams shows at the top of a new chat with Max: app icon, name, description (from the manifest). */
function MaxIntro() {
  const w = useWelcome();
  return (
    <div className={w.wrap}>
      <MaxAvatar size={72} />
      <div className={w.name}>Max</div>
      <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>AI teammate · Thirdwave</Text>
      <Text className={w.desc}>
        Ask me about your team's chats, files and plans. I answer with sources, and I always ask before I send or change anything.
      </Text>
    </div>
  );
}

/** Prompt starters (from the manifest), shown while the chat has no question yet. */
function Starters({ onPick }: { onPick: (text: string) => void }) {
  const w = useWelcome();
  return (
    <div className={w.wrap} style={{ paddingTop: 4 }}>
      <span className={w.label} style={{ marginTop: 10 }}>Try one of these</span>
      <div className={w.grid} style={{ marginTop: 10 }}>
        {PROMPT_STARTERS.map((p) => (
          <div key={p.title} className={w.tile} onClick={() => onPick(p.prompt)} role="button" tabIndex={0}>
            <Text weight="semibold">{p.title}</Text>
            <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>{p.prompt}</Text>
          </div>
        ))}
      </div>
    </div>
  );
}

function PromptList({ onPick }: { onPick: (text: string) => void }) {
  const w = useWelcome();
  return (
    <div className={w.list}>
      <Text weight="semibold" style={{ padding: "4px 10px 6px" }}>Prompts</Text>
      {PROMPT_STARTERS.map((p) => (
        <div key={p.title} className={w.listItem} onClick={() => onPick(p.prompt)}>
          <Text weight="semibold" block size={300}>{p.title}</Text>
          <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>{p.prompt}</Text>
        </div>
      ))}
    </div>
  );
}

const plain = (t: string) => t.replace(/\*\*/g, "").replace(/\s*\[\d+\]/g, "").split("\n")[0];

// ---- real mode: server chats and messages in the shape this screen uses
const toChat = (c: ApiChat): Chat => ({
  id: c.id, kind: c.kind, title: c.title ?? undefined, withMax: c.members.includes("max"),
  members: c.members.filter((m) => m !== "max") as PersonId[], messages: [],
});
function toChatMessage(m: ApiMessage): ChatMessage {
  const card = cardOf(m);
  return {
    id: m.id, author: m.author as PersonId | "max", ...chatTime(m.created_at), at: m.created_at, text: m.text,
    quote: m.quote ? { author: personName(m.quote.author), text: plain(m.quote.text) } : undefined,
    card: card ? { before: card } : undefined,
    system: !m.ai_label, feedback: !!m.feedback, feedbackForm: m.feedback === FEEDBACK_CUSTOM, // what Max marked, like Teams does
    sources: toSources(m.citations), real: true, myReaction: m.my_reaction, version: m.edited_at ?? m.created_at,
  };
}
/** A new or changed message merged into a chat's messages (same id = replace, deleted = remove). */
function mergeChatMessage(list: ChatMessage[], m: ApiMessage): ChatMessage[] {
  if (m.deleted) return list.filter((x) => x.id !== m.id);
  const msg = toChatMessage(m);
  // live events don't say which thumb you pressed: keep it
  return list.some((x) => x.id === m.id) ? list.map((x) => (x.id === m.id ? { ...msg, myReaction: msg.myReaction ?? x.myReaction } : x)) : [...list, msg];
}
const MAX_WAIT_MS = 20_000; // the compose box in the Max chat unlocks by itself if no answer comes

function chatTitle(c: Chat, me: PersonId) {
  if (c.kind === "max") return "Max";
  if (c.kind === "group") return c.title ?? "Group chat";
  if (c.kind === "meeting") return c.title ?? "Meeting";
  return personName(c.members.find((m) => m !== me) ?? me);
}

function ChatAvatar({ c, me, size = 36 }: { c: Chat; me: PersonId; size?: 28 | 32 | 36 }) {
  if (c.kind === "max") return <MaxAvatar size={size} />;
  if (c.kind === "meeting") { // like Teams: a meeting chat shows a calendar icon
    return (
      <span aria-label="Meeting chat" data-testid="meeting-chat-icon" style={{
        width: size, height: size, borderRadius: "50%", flexShrink: 0, display: "inline-flex", alignItems: "center", justifyContent: "center",
        backgroundColor: tokens.colorBrandBackground2, color: tokens.colorBrandForeground2 }}>
        <CalendarLtr20Regular />
      </span>
    );
  }
  if (c.kind === "group") {
    return (
      <AvatarGroup layout="pie" size={size}>
        {c.members.filter((m) => m !== me).map((m) => <AvatarGroupItem key={m} name={personName(m)} />)}
      </AvatarGroup>
    );
  }
  const other = c.members.find((m) => m !== me)!;
  const p = PEOPLE.find((x) => x.id === other);
  return <Avatar name={personName(other)} color={p?.color} size={size} badge={{ status: "available" }} />;
}

function TypingBubble() {
  const s = useStyles();
  return (
    <div className={mergeClasses(s.row, s.rowFirst)} data-testid="typing">
      <MaxAvatar size={32} />
      <div className={s.col}>
        <div className={s.meta}><span className={s.maxName}>Max</span><span className={s.time}>is typing…</span></div>
        <div className={mergeClasses(s.bubble, s.typing)}>
          {[0, 1, 2].map((i) => <span key={i} className={s.dot} style={{ animationDelay: `${i * 0.15}s` }} />)}
        </div>
      </div>
    </div>
  );
}

function MessageRow({ m, me, first, onReply, latest, onPick, fb, onThumb, onCard, dark, pane }: { m: ChatMessage; me: PersonId; first: boolean; onReply: (m: ChatMessage) => void; latest?: boolean; onPick?: (t: string) => void; fb?: string; onThumb?: (m: ChatMessage, k: "up" | "down") => void; onCard?: (m: ChatMessage, verb: string) => void; dark?: boolean; pane?: boolean }) {
  const s = useStyles();
  const mine = m.author === me;
  const isMax = m.author === "max";
  const p = PEOPLE.find((x) => x.id === m.author);
  return (
    <div className={mergeClasses(s.row, first && s.rowFirst, mine && s.rowMine)} data-testid="msg" data-author={m.author} data-msg-id={m.id}>
      {!mine && (
        <div className={s.avatarSlot}>
          {first && (isMax ? <MaxAvatar size={32} /> : <Avatar name={personName(m.author)} color={p?.color} size={32} />)}
        </div>
      )}
      <div className={mergeClasses(s.col, mine && s.colMine, pane && s.colPane)}>
        {first && (
          <div className={s.meta}>
            {!mine && <span className={isMax ? s.maxName : undefined} style={isMax ? undefined : { fontWeight: 600 }}>{personName(m.author)}</span>}
            <span className={s.time}>{m.time}</span>
            {isMax && !m.system && <Badge appearance="tint" color="informative" size="small">AI generated</Badge>}
          </div>
        )}
        <div className={mergeClasses(s.bubble, mine && s.bubbleMine)} data-flash>
          <div className={mergeClasses(s.actions, "msg-actions")}>
            {["👍", "❤️", "😆", "😮"].map((e) => <button key={e} className={s.react} aria-label={`React ${e}`}>{e}</button>)}
            <Tooltip content="Reply" relationship="label">
              <Button size="small" appearance="subtle" icon={<ArrowReply16Regular />} onClick={() => onReply(m)} />
            </Tooltip>
          </div>
          {m.quote && (
            <div className={s.quote}>
              <Text weight="semibold" size={200}>{m.quote.author}</Text>
              <div style={{ color: tokens.colorNeutralForeground2 }}>{m.quote.text}</div>
            </div>
          )}
          {(m.card?.done && m.card.afterText ? m.card.afterText : m.text) && (
            <RichText text={m.card?.done && m.card.afterText ? m.card.afterText : m.text} sources={m.sources} />
          )}
          {m.card && (
            <div style={{ marginTop: m.text ? 10 : 4 }}>
              {m.real
                ? <LiveCard me={me} messageId={m.id} card={m.card.before} version={m.version ?? m.id} dark={!!dark} onOther={(v) => onCard?.(m, v)} />
                : <CardFrame json={m.card.done && m.card.after ? m.card.after : m.card.before} dark={!!dark} onAction={(v) => onCard?.(m, v)} />}
            </div>
          )}
          <MessageFooter sources={m.sources} actions={isMax && (m.feedback ?? !m.system) ? (m.real
            ? <FeedbackButtons me={me} messageId={m.id} reaction={m.myReaction} custom={m.feedbackForm} dark={!!dark} />
            : ( // showcase: Max's own form design (custom feedback form), on mock data
              <div className={s.feedback}>
                {fb?.startsWith("down:") && <Text size={200} style={{ color: tokens.colorNeutralForeground3, alignSelf: "center", marginRight: 4 }}>{fb.slice(5)}</Text>}
                {fb === "up" && <Text size={200} style={{ color: tokens.colorNeutralForeground3, alignSelf: "center", marginRight: 4 }}>Thanks!</Text>}
                <Button size="small" appearance="subtle" aria-label="Like" onClick={() => onThumb?.(m, "up")}
                  icon={fb === "up" ? <ThumbLike16Filled primaryFill={tokens.colorBrandForeground1} /> : <ThumbLike16Regular />} />
                <Button size="small" appearance="subtle" aria-label="Dislike" onClick={() => onThumb?.(m, "down")}
                  icon={fb?.startsWith("down") ? <ThumbDislike16Filled primaryFill={tokens.colorBrandForeground1} /> : <ThumbDislike16Regular />} />
              </div>
            )) : undefined} />
        </div>
        {latest && m.followUps && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 8 }}>
            {m.followUps.map((f) => (
              <Button key={f} size="small" shape="circular" appearance="outline" onClick={() => onPick?.(f)}
                style={{ fontWeight: 400, borderColor: tokens.colorBrandStroke2, color: tokens.colorBrandForeground1 }}>{f}</Button>
            ))}
          </div>
        )}
        {(m.reactions || m.botReaction) && (
          <div className={s.reactions}>
            {m.botReaction && (
              <Tooltip key={m.botReaction} content={m.botReaction === "⏳" ? "Max reacted ⏳ (working on it)" : `Max reacted ${m.botReaction} (done)`} relationship="description">
                <span className={mergeClasses(s.reactionChip, s.botChip)} role="img"
                  aria-label={m.botReaction === "⏳" ? "Max is working on this" : "Max finished this"}>{m.botReaction} 1</span>
              </Tooltip>
            )}
            {m.reactions?.map((r) => <span key={r.emoji} className={s.reactionChip}>{r.emoji} {r.count}</span>)}
          </div>
        )}
      </div>
    </div>
  );
}

const useStream = makeStyles({
  status: { display: "flex", alignItems: "center", gap: "8px", color: tokens.colorNeutralForeground2, fontSize: tokens.fontSizeBase200 },
  bar: {
    height: "2px", width: "100%", borderRadius: "1px", marginTop: "8px", overflow: "hidden", backgroundColor: tokens.colorNeutralBackground4, position: "relative",
    "::after": {
      content: '""', position: "absolute", top: 0, bottom: 0, width: "40%", backgroundColor: tokens.colorBrandBackground,
      animationName: { from: { left: "-40%" }, to: { left: "100%" } }, animationDuration: "1.1s", animationIterationCount: "infinite",
    },
  },
  cursor: {
    display: "inline-block", width: "7px", height: "15px", marginLeft: "2px", verticalAlign: "-2px", backgroundColor: tokens.colorNeutralForeground2,
    animationName: { "0%, 100%": { opacity: 1 }, "50%": { opacity: 0 } }, animationDuration: "0.9s", animationIterationCount: "infinite",
  },
  stopBtn: {
    width: "24px", height: "24px", borderRadius: "50%", border: "none", cursor: "pointer", padding: 0,
    display: "flex", alignItems: "center", justifyContent: "center", backgroundColor: tokens.colorBrandBackground,
    boxShadow: tokens.shadow4, transitionProperty: "transform, background-color", transitionDuration: tokens.durationFaster,
    ":hover": { backgroundColor: tokens.colorBrandBackgroundHover, transform: "scale(1.06)" },
    ":active": { transform: "scale(0.94)" },
  },
  stopSquare: { width: "8px", height: "8px", borderRadius: "2px", backgroundColor: tokens.colorNeutralForegroundOnBrand },
});

/** Teams streaming: short status updates ("informative updates") first, then the text appears as it is written. */
function StreamingBubble({ status, text, onStop }: { status: string | null; text: string; onStop?: () => void }) {
  const s = useStyles();
  const st = useStream();
  return (
    <div className={mergeClasses(s.row, s.rowFirst)} data-testid="stream">
      <MaxAvatar size={32} />
      <div className={s.col} style={{ minWidth: 320 }}>
        <div className={s.meta}><span className={s.maxName}>Max</span><span className={s.time}>now</span></div>
        <div className={s.bubble} style={{ paddingRight: onStop ? 44 : undefined }}>
          {onStop && (
            <Tooltip content="Stop" relationship="label">
              <button className={st.stopBtn} style={{ position: "absolute", right: 8, bottom: 8 }} onClick={onStop} aria-label="Stop"><span className={st.stopSquare} /></button>
            </Tooltip>
          )}
          {status && !text && (
            <>
              <div className={st.status}>{status}</div>
              <div className={st.bar} />
            </>
          )}
          {text && <RichText text={text} after={<span className={st.cursor} />} />}
        </div>
      </div>
    </div>
  );
}

const REASONS = ["Wrong facts", "Wrong numbers", "Missed something", "Old information", "Wrong source", "Not what I asked", "Too long"];

/** Max's own feedback form, opened by Teams when someone presses 👎 (Teams feedback loop, custom form). */
function FeedbackDialog({ open, me, onClose, onSend }: { open: boolean; me: PersonId; onClose: () => void; onSend: (r: string[], text: string, lesson: boolean) => void }) {
  const [reasons, setReasons] = useState<string[]>(["Old information"]);
  const [text, setText] = useState("");
  const [lesson, setLesson] = useState(true);
  const lead = me === "prince";
  return (
    <Dialog open={open} onOpenChange={(_, d) => { if (!d.open) onClose(); }}>
      <DialogSurface style={{ maxWidth: 520 }}>
        <DialogBody>
          <DialogTitle>What went wrong?</DialogTitle>
          <DialogContent style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>Pick what fits. It helps Max learn the right way for your team.</Text>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {REASONS.map((r) => (
                <ToggleButton key={r} size="small" shape="circular" checked={reasons.includes(r)}
                  onClick={() => setReasons((rs) => (rs.includes(r) ? rs.filter((x) => x !== r) : [...rs, r]))}>{r}</ToggleButton>
              ))}
            </div>
            <div>
              <Text weight="semibold" size={300} block style={{ marginBottom: 4 }}>What's right? (optional)</Text>
              <Textarea style={{ width: "100%" }} resize="vertical" value={text} onChange={(_, d) => setText(d.value)}
                placeholder="e.g. Use the Parts prices sheet, not the slides. The slides are from October." />
            </div>
            <Checkbox checked={lesson} onChange={(_, d) => setLesson(!!d.checked)}
              label={lead ? "Save as a lesson for the team (you're the team lead, so it's active at once)" : "Suggest this as a lesson for the team (Prince, the team lead, accepts it first)"} />
          </DialogContent>
          <DialogActions>
            <Button appearance="secondary" onClick={onClose}>Cancel</Button>
            <Button appearance="primary" disabled={reasons.length === 0 && !text.trim()} onClick={() => onSend(reasons, text, lesson)}>Send feedback</Button>
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}

/** Where a card button or link takes you (Teams deep links in real Teams). */
export interface NavTarget { view: string; chat?: string; mtab?: string; channel?: string; tab?: string; meeting?: string }
interface ChatProps {
  me: PersonId; initialChat: string; fresh?: boolean; demo?: string; dark?: boolean; onOpen?: (to: NavTarget) => void;
  focusChat?: { chat: string; n: number }; // a link opened this chat (n changes each time)
  live?: ApiChat[]; // real mode: this person's chats from the server (no fake Max answers then)
  pane?: boolean; // only `initialChat`, in a narrow side pane (no list, no header)
}

const welcomeMessage = (me: PersonId): ChatMessage => ({
  id: "welcome", author: "max", day: "Today", time: new Date().toTimeString().slice(0, 5), text: "", system: true,
  card: { before: welcomeCard(NAMES[me]) },
});

/** The agreed animation moments, one after another (?view=chat&chat=max&demo=moments). */
const MOMENT_STEPS = ["Welcome", "Long task: ⏳ → ✅", "Big success", "Sorry (error)", "Done"];
const MOMENT_SCRIPT = [
  { wait: 5200, step: 1, text: "Summarise all supplier threads this month" },
  { wait: 2200, step: 2, text: "Mark the price list done" },
  { wait: 3600, step: 3, text: "What did Northwind say about the delivery date?" },
];

export function ChatScreen(props: ChatProps) {
  const [run, setRun] = useState(0);
  if (props.demo !== "moments") return <ChatInner {...props} />;
  return <ChatInner key={run} {...props} onRestart={() => setRun((r) => r + 1)} />;
}

function ChatInner({ me, initialChat, fresh, demo, dark, onOpen, onRestart, live, focusChat, pane }: ChatProps & { onRestart?: () => void }) {
  const s = useStyles();
  const real = !!live;
  const moments = demo === "moments";
  const [chats, setChats] = useState<Chat[]>(() => real ? [
    ...live.filter((c) => c.kind === "max").map(toChat), ...live.filter((c) => c.kind !== "max").map(toChat),
  ] : [
    demo === "card" || demo === "carddone" ? { ...maxChatFor(me), messages: [
      { id: "cq", author: me, day: "Today", time: "10:40", text: "Email Prince the Q1 pricing summary" },
      { id: "ca", author: "max", day: "Today", time: "10:41", text: cannedAnswer("email").text,
        card: { ...cannedAnswer("email").card!, done: demo === "carddone" } },
    ] }
    : ["done", "cite", "feedback", "fbdone"].includes(demo ?? "") ? { ...maxChatFor(me), messages: [
      { id: "dq", author: me, day: "Today", time: "11:20", text: "What's the total memory cost in November in Parts prices?" },
      { id: "da", author: "max", day: "Today", time: "11:20", ...(({ statuses: _s, ...rest }) => rest)(cannedAnswer("total memory cost")) },
    ] }
    : moments || fresh ? { ...maxChatFor(me), messages: [welcomeMessage(me)] }
    : demo ? { ...maxChatFor(me), messages: [{ id: "dq", author: me, day: "Today", time: "11:20", text: "What's the total memory cost in November in Parts prices?" }] }
      : maxChatFor(me),
    ...CHATS.filter((c) => c.members.includes(me))]);
  const [promptsOpen, setPromptsOpen] = useState(false);
  const [feedback, setFeedback] = useState<Record<string, string>>((): Record<string, string> => (demo === "fbdone" ? { da: `down:${me === "prince" ? "Thanks. Saved as a lesson for the team." : "Thanks. Sent to Prince (team lead) as a lesson to accept."}` } : {}));
  const [fbFor, setFbFor] = useState<string | null>(demo === "feedback" ? "da" : null);
  const firstChat = real && initialChat === "max" ? `max-${me}` : initialChat;
  const [activeId, setActiveId] = useState(chats.some((c) => c.id === firstChat) ? firstChat : chats[0]?.id ?? "max");
  const [draft, setDraft] = useState("");
  const [replyTo, setReplyTo] = useState<ChatMessage | null>(null);
  const [typing, setTyping] = useState(false);
  // streaming state (1:1 chat with Max). `demo` freezes a moment for design pictures.
  const demoQ = "What's the total memory cost in November in Parts prices?";
  const [stream, setStream] = useState<{ status: string | null; text: string } | null>(() =>
    ["done", "cite", "feedback", "fbdone", "card", "carddone"].includes(demo ?? "") ? null
      : demo === "status" ? { status: "Reading Parts prices.xlsx › Memory…", text: "" }
      : demo === "text" ? { status: null, text: cannedAnswer(demoQ).text.slice(0, 120) } : null);
  const timers = useRef<number[]>([]);
  const current = useRef<{ chatId: string; canned: Canned; shown: string; askId?: string } | null>(null);
  const [momentStep, setMomentStep] = useState(0);
  const [filter, setFilter] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  // real mode: what the server tells us live (Max typing / streaming), and "waiting for Max" after asking in the Max chat
  const [typingIn, setTypingIn] = useState<string | null>(null);
  const [liveStream, setLiveStream] = useState<{ chatId: string; streamId: string; text: string } | null>(null);
  const [waitingIn, setWaitingIn] = useState<string | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);
  const active = chats.find((c) => c.id === activeId) ?? chats[0];
  useEffect(() => { // a link (a citation) points into another chat: show it
    if (!focusChat) return;
    const want = real && focusChat.chat === "max" ? `max-${me}` : focusChat.chat;
    if (chats.some((c) => c.id === want)) setActiveId(want);
  }, [focusChat?.n]); // eslint-disable-line react-hooks/exhaustive-deps
  const shownStream = real
    ? (liveStream?.chatId === active.id && liveStream.text ? { status: null, text: liveStream.text } : null)
    : (stream && active.kind === "max" ? stream : null);
  const showTyping = real ? (typingIn === active.id || (liveStream?.chatId === active.id && !liveStream.text)) : typing;
  const busy = active.kind === "max" && (real ? waitingIn === active.id || liveStream?.chatId === active.id : !!stream);
  const newMaxChat = active.kind === "max" && !active.messages.some((m) => m.author !== "max");

  const atBottom = useRef(true); // reading the newest messages (cards that grow keep them in view)
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
    atBottom.current = true;
  }, [activeId, active.messages.length, showTyping, shownStream?.text, shownStream?.status]);
  useStayAtBottom(scrollRef, () => atBottom.current, [activeId]);

  // real mode: load every chat's messages (the list shows the last one), then keep them up to date live
  const arrivedWhileLoading = useRef(new Map<string, ApiMessage[]>());
  useEffect(() => {
    if (!real) return;
    let gone = false;
    setChats((cs) => { // a chat made since (e.g. a meeting Max booked) joins the list; a renamed one gets its new title
      const known = new Map(live.map((c) => [c.id, c]));
      const kept = cs.map((x) => (known.has(x.id) ? { ...x, title: known.get(x.id)!.title ?? x.title } : x));
      return [...kept, ...live.filter((c) => !cs.some((x) => x.id === c.id)).map(toChat)];
    });
    live.forEach((c) => {
      arrivedWhileLoading.current.set(c.id, []); // live messages that come in while loading are applied on top
      api.chatMessages(me, c.id).then((ms) => {
        if (gone) return;
        let messages = ms.map(toChatMessage);
        for (const m of arrivedWhileLoading.current.get(c.id) ?? []) messages = mergeChatMessage(messages, m);
        arrivedWhileLoading.current.delete(c.id);
        setChats((cs) => cs.map((x) => (x.id === c.id ? { ...x, messages } : x)));
      }).catch(() => {});
    });
    return () => { gone = true; };
  }, [real, live, me]);
  useLive((e) => {
    if (e.type === "typing" || e.type === "stream") {
      if (e.kind !== "chat") return;
      if (e.type === "typing") setTypingIn(e.where);
      else setLiveStream({ chatId: e.where, streamId: e.stream_id, text: e.text });
      return;
    }
    if (e.type !== "message" && e.type !== "update") return;
    const m = e.message;
    if (m.where_kind !== "chat") return;
    if (m.author === "max" && e.type === "message") {
      setTypingIn((t) => (t === m.where_id ? null : t));
      setLiveStream((st) => (st && (st.streamId === e.stream_id || st.chatId === m.where_id) ? null : st));
      setWaitingIn((w) => (w === m.where_id ? null : w));
    }
    arrivedWhileLoading.current.get(m.where_id)?.push(m);
    setChats((cs) => cs.map((c) => (c.id === m.where_id ? { ...c, messages: mergeChatMessage(c.messages, m) } : c)));
  }, real);
  useEffect(() => { // typing notes, a stalled stream and the compose lock end by themselves if no answer comes
    if (!typingIn && !waitingIn && !liveStream) return;
    const t = window.setTimeout(() => { setTypingIn(null); setWaitingIn(null); setLiveStream(null); }, MAX_WAIT_MS);
    return () => window.clearTimeout(t);
  }, [typingIn, waitingIn, liveStream]);

  const visible = useMemo(
    () => chats.filter((c) => chatTitle(c, me).toLowerCase().includes(filter.toLowerCase())),
    [chats, filter, me],
  );

  const pushMax = (chatId: string, m: Pick<ChatMessage, "text" | "sources" | "followUps" | "card" | "system">) =>
    setChats((cs) => cs.map((c) => (c.id === chatId ? {
      ...c, messages: [...c.messages, { id: crypto.randomUUID(), author: "max" as const, day: "Today", time: new Date().toTimeString().slice(0, 5), ...m }],
    } : c)));
  const patchMsg = (id: string, patch: Partial<ChatMessage>) =>
    setChats((cs) => cs.map((c) => ({ ...c, messages: c.messages.map((x) => (x.id === id ? { ...x, ...patch } : x)) })));

  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  const startStream = (chatId: string, canned: Canned, askId?: string, question?: string) => {
    current.current = { chatId, canned, shown: "", askId };
    const at = (ms: number, fn: () => void) => timers.current.push(window.setTimeout(fn, ms));
    const per = canned.statusMs ?? 800;
    // long task: Max acknowledges with ⏳ on the question (one reaction add), and swaps it to ✅ when done
    if (canned.long && askId) at(450, () => patchMsg(askId, { botReaction: "⏳" }));
    canned.statuses.forEach((st, i) => at(i * per, () => setStream({ status: st, text: "" })));
    const start = canned.statuses.length * per;
    if (canned.error) {
      at(start, () => {
        setStream(null);
        current.current = null;
        pushMax(chatId, { text: "", system: true, card: { before: SORRY_CARD, after: SORRY_RETRIED_CARD, retry: question } });
      });
      return;
    }
    const words = canned.text.split(/(\s+)/);
    words.forEach((_, i) => at(start + i * 30, () => {
      const shown = words.slice(0, i + 1).join("");
      if (current.current) current.current.shown = shown;
      setStream({ status: null, text: shown });
    }));
    at(start + words.length * 30 + 150, () => {
      setStream(null);
      current.current = null;
      pushMax(chatId, { text: canned.text, sources: canned.sources, followUps: canned.followUps, card: canned.card, system: canned.system });
      if (canned.long && askId) patchMsg(askId, { botReaction: "✅" });
    });
  };

  const stopStream = () => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
    const cur = current.current;
    setStream(null);
    current.current = null;
    if (cur?.askId && cur.canned.long) patchMsg(cur.askId, { botReaction: undefined });
    if (cur) pushMax(cur.chatId, { text: (cur.shown ? cur.shown + "\n\n" : "") + "(Stopped. Nothing was sent or changed.)" });
  };

  const send = () => sendText(draft);
  const sendText = (raw: string) => {
    setPromptsOpen(false);
    const text = raw.trim();
    if (!text) return;
    if (real) { // the server saves it and hands it to Max; Max's answer arrives live
      const chatId = active.id;
      const quoted = replyTo;
      api.post({ as: me, kind: "chat", where: chatId, text, quote_id: replyTo?.id })
        .then((m) => {
          setSendError(null);
          setChats((cs) => cs.map((c) => (c.id === chatId ? { ...c, messages: mergeChatMessage(c.messages, m) } : c)));
        })
        .catch((e) => { // nothing is lost: the text (and quote) go back in the box
          setWaitingIn(null);
          setDraft(text);
          setReplyTo(quoted);
          setSendError(`Couldn't send: ${e instanceof Error ? e.message : e}. Your text is kept.`);
        });
      if (active.kind === "max") setWaitingIn(chatId);
      setDraft("");
      setReplyTo(null);
      return;
    }
    const time = new Date().toTimeString().slice(0, 5);
    const msg: ChatMessage = {
      id: crypto.randomUUID(), author: me, day: "Today", time, text,
      quote: replyTo ? { author: personName(replyTo.author), text: plain(replyTo.text) } : undefined,
    };
    const last = active.messages[active.messages.length - 1];
    // Max answers: always in its 1:1 chat; in other chats on @Max or a follow-up right after Max answered this person
    const askedMax = active.kind === "max" || /@max\b/i.test(text) || replyTo?.author === "max" ||
      (last?.author === "max" && active.messages[active.messages.length - 2]?.author === me);
    setChats((cs) => cs.map((c) => (c.id === active.id ? { ...c, messages: [...c.messages, msg] } : c)));
    setDraft("");
    setReplyTo(null);
    if (askedMax && active.kind === "max") {
      startStream(active.id, cannedAnswer(text, me), msg.id, text);
    } else if (askedMax) {
      setTyping(true);
      setTimeout(() => {
        setTyping(false);
        pushMax(active.id, { text: "This is a design mock-up, so I'm not connected yet. In the real simulator I'd answer here, with sources." });
      }, 1400);
    }
  };

  // showcase: type and send the script's questions one after another, each when Max is free again
  const sendRef = useRef(sendText);
  sendRef.current = sendText;
  const busyRef = useRef(false);
  busyRef.current = !!stream;
  useEffect(() => {
    if (!moments) return;
    let cancelled = false;
    const sleep = (ms: number) => new Promise((r) => window.setTimeout(r, ms));
    (async () => {
      for (const st of MOMENT_SCRIPT) {
        await sleep(st.wait);
        while (!cancelled && busyRef.current) await sleep(100);
        if (cancelled) return;
        setMomentStep(st.step);
        for (let i = 1; i <= st.text.length && !cancelled; i++) { setDraft(st.text.slice(0, i)); await sleep(26); }
        await sleep(350);
        if (cancelled) return;
        sendRef.current(st.text);
      }
      await sleep(600);
      while (!cancelled && busyRef.current) await sleep(100);
      await sleep(1500);
      if (!cancelled) setMomentStep(MOMENT_STEPS.length - 1);
    })();
    return () => { cancelled = true; };
  }, [moments]);

  const onCard = (mm: ChatMessage, verb: string) => {
    if (real) { // card buttons that only open a page; real card actions go to Max in a later step
      if (verb === "Open Max") onOpen?.({ view: "max", mtab: "home" });
      if (verb === "Open plan") onOpen?.({ view: "teams", channel: "pp-models", tab: "plans" });
      if (verb === "What can you do?" && !busy) sendText("What can you do?");
      return;
    }
    if (verb === "approve" || verb === "approveEdited" || verb === "book" || verb === "accept") patchMsg(mm.id, { card: { ...mm.card!, done: true } });
    if (verb === "retry" && mm.card && !mm.card.done && !busy) {
      patchMsg(mm.id, { card: { ...mm.card, done: true } });
      startStream(active.id, { ...cannedAnswer(mm.card.retry ?? "", me), error: false, statuses: ["Trying again…", "Reading 3 threads…"] });
    }
    if (verb === "Open Max") onOpen?.({ view: "max", mtab: "home" });
    if (verb === "Open plan") onOpen?.({ view: "teams", channel: "pp-models", tab: "plans" });
    if (verb === "What can you do?" && !busy) sendText("What can you do?");
  };

  const pinned = visible.filter((c) => c.kind === "max");
  const lastAt = (c: Chat) => c.messages[c.messages.length - 1]?.at ?? ""; // UTC ISO times sort as text
  const recent = visible.filter((c) => c.kind !== "max").sort((a, b) => (real ? lastAt(b).localeCompare(lastAt(a)) : 0));

  const listItem = (c: Chat) => {
    const empty = c.messages.length === 0;
    const last = c.messages[c.messages.length - 1] ?? { author: me, day: "Today", time: "", text: c.kind === "meeting" ? "Meeting chat" : "New chat", id: "none" };
    const unread = !empty && c.id !== active.id && last.author !== me && c.kind !== "oneToOne";
    return (
      <div key={c.id} className={mergeClasses(s.item, c.id === active.id && s.itemActive)} onClick={() => setActiveId(c.id)}
        data-testid="chat-item" data-chat-id={c.id}>
        <ChatAvatar c={c} me={me} />
        <div className={s.itemBody}>
          <div className={s.itemTop}>
            <Text className={mergeClasses(s.itemName, unread && s.unread)}>{chatTitle(c, me)}</Text>
            <Text size={100} style={{ color: tokens.colorNeutralForeground3 }}>{last.day === "Today" ? last.time : last.day}</Text>
          </div>
          <span className={mergeClasses(s.itemPreview, unread && s.unread)}>
            {empty ? "" : last.author === me ? "You: " : c.kind === "group" || c.kind === "meeting" ? `${personName(last.author)}: ` : ""}{plain(last.text) || (last.card ? "Sent a card" : "")}
          </span>
        </div>
      </div>
    );
  };

  let prevDay = "";
  let prevAuthor = "";

  return (
    <div className={s.wrap}>
      {!pane && <aside className={s.list}>
        <div className={s.listTop}>
          <span className={s.listTitle}>Chat</span>
          <Tooltip content="Filter" relationship="label"><Button appearance="subtle" icon={<Filter20Regular />} /></Tooltip>
          <Tooltip content="New chat" relationship="label"><Button appearance="subtle" icon={<Compose20Regular />} /></Tooltip>
        </div>
        <Input className={s.listSearch} size="small" contentBefore={<Search16Regular />} placeholder="Search chats"
          value={filter} onChange={(_, d) => setFilter(d.value)} />
        {pinned.length > 0 && <div className={s.section}>Pinned</div>}
        {pinned.map(listItem)}
        <div className={s.section}>Recent</div>
        {recent.map(listItem)}
      </aside>}

      <section className={mergeClasses(s.conv, pane && s.convPane)}>
        {!pane && <div className={s.head}>
          <div style={{ paddingBottom: "8px" }}><ChatAvatar c={active} me={me} size={32} /></div>
          <div style={{ paddingBottom: "8px" }}>
            <div className={s.headName} style={active.kind === "max" ? { color: MAX_ORANGE } : undefined}>{chatTitle(active, me)}</div>
            {active.kind === "max" && <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>Your AI teammate · only you can see this chat</Text>}
            {(active.kind === "group" || active.kind === "meeting") && <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>{active.kind === "meeting" ? "Meeting chat · " : ""}{active.members.map(personName).join(", ")}{active.withMax !== false && " · Max"}</Text>}
          </div>
          <TabList defaultSelectedValue="chat" size="small" style={{ marginLeft: "8px", alignSelf: "flex-end" }}>
            <Tab value="chat">Chat</Tab>
            <Tab value="files">Files</Tab>
          </TabList>
          {moments && active.kind === "max" && (
            <div className={s.headRight} style={{ alignItems: "center" }}>
              <div className={s.showcase} role="status" aria-live="polite">
                <span className={s.showcaseTag}>SIM SHOWCASE</span>
                <span>{Math.min(momentStep + 1, 4)}/4 · {MOMENT_STEPS[momentStep]}</span>
                <Tooltip content="Play the moments again from the start" relationship="label">
                  <Button size="small" appearance="transparent" className={s.showcaseBtn} icon={<ArrowCounterclockwise16Regular />} onClick={onRestart}>Restart</Button>
                </Tooltip>
              </div>
            </div>
          )}
          {active.kind !== "max" && (
            <div className={s.headRight}>
              <Tooltip content="Video call" relationship="label"><Button appearance="subtle" icon={<Video20Regular />} /></Tooltip>
              <Tooltip content="Audio call" relationship="label"><Button appearance="subtle" icon={<Call20Regular />} /></Tooltip>
            </div>
          )}
        </div>}

        <div className={mergeClasses(s.scroll, pane && s.scrollPane)} ref={scrollRef}
          onScroll={(e) => { const el = e.currentTarget; atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80; }}>
          <div className={s.inner}>
            {newMaxChat && <MaxIntro />}
            {active.messages.map((m) => {
              const newDay = m.day !== prevDay;
              const first = newDay || m.author !== prevAuthor || !!m.quote;
              prevDay = m.day;
              prevAuthor = m.author;
              return (
                <div key={m.id}>
                  {newDay && <div className={s.day}>{m.day}</div>}
                  <MessageRow m={m} me={me} first={first} onReply={setReplyTo} onPick={busy ? undefined : sendText}
                    dark={dark} pane={pane}
                    onCard={onCard}
                    fb={feedback[m.id]} onThumb={(mm, k) => (k === "up" ? setFeedback((f) => ({ ...f, [mm.id]: "up" })) : setFbFor(mm.id))}
                    latest={m.id === active.messages[active.messages.length - 1]?.id && !shownStream} />
                </div>
              );
            })}
            {showTyping && !shownStream && <TypingBubble />}
            <FeedbackDialog open={!!fbFor} me={me} onClose={() => setFbFor(null)}
              onSend={(_r, _t, lesson) => {
                const msg = lesson ? (me === "prince" ? "Thanks. Saved as a lesson for the team." : "Thanks. Sent to Prince (team lead) as a lesson to accept.") : "Thanks for the feedback.";
                setFeedback((f) => ({ ...f, [fbFor!]: `down:${msg}` }));
                setFbFor(null);
              }} />
            {shownStream && <StreamingBubble status={shownStream.status} text={shownStream.text} onStop={real ? undefined : stopStream} />}
            {newMaxChat && !busy && <Starters onPick={sendText} />}
          </div>
        </div>

        <div className={mergeClasses(s.compose, pane && s.composePane)}>
          {sendError && <Text size={200} block data-testid="send-error" style={{ color: tokens.colorPaletteRedForeground1, marginBottom: 6 }}>{sendError}</Text>}
          <div className={s.composeBox}>
            {replyTo && (
              <div className={s.replyingTo}>
                <ArrowReply16Regular />
                <span style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  <b>{personName(replyTo.author)}</b>: {plain(replyTo.text)}
                </span>
                <Button size="small" appearance="subtle" icon={<Dismiss12Regular />} onClick={() => setReplyTo(null)} />
              </div>
            )}
            <Textarea className={s.composeText} appearance="filled-lighter" resize="none" value={draft}
              disabled={busy} data-testid="chat-box"
              placeholder={busy ? (real ? "Max is answering…" : "Max is answering… (stop it to ask something else)") : active.kind === "max" ? "Message Max (no @ needed here)" : "Type a message (use @Max to ask Max)"}
              onChange={(_, d) => setDraft(d.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); if (!busy) send(); } }} />
            <div className={s.composeBar}>
              {active.kind === "max" && (
                <Popover open={promptsOpen} onOpenChange={(_, d) => setPromptsOpen(d.open)} positioning="above-start">
                  <PopoverTrigger disableButtonEnhancement>
                    <Button size="small" appearance="subtle" icon={<Sparkle20Regular />}>View prompts</Button>
                  </PopoverTrigger>
                  <PopoverSurface><PromptList onPick={sendText} /></PopoverSurface>
                </Popover>
              )}
              <Tooltip content="Format" relationship="label"><Button size="small" appearance="subtle" icon={<TextEditStyle20Regular />} /></Tooltip>
              <Tooltip content="Emoji" relationship="label"><Button size="small" appearance="subtle" icon={<Emoji20Regular />} /></Tooltip>
              <Tooltip content="Attach file" relationship="label"><Button size="small" appearance="subtle" icon={<Attach20Regular />} /></Tooltip>
              {!pane && <span className={s.hint}>Enter to send · Shift+Enter for a new line</span>}
              <div style={{ flex: 1 }} />
              <Tooltip content="Send" relationship="label">
                <Button appearance="transparent" icon={<Send20Filled primaryFill={busy ? tokens.colorNeutralForegroundDisabled : tokens.colorBrandForeground1} />} onClick={send} disabled={!draft.trim() || busy}
                  data-testid="chat-send" />
              </Tooltip>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
