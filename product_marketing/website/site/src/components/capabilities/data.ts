// Every capability of Max, shared by the list + demo window at the top of /capabilities (CapabilityIndex.tsx) and
// the deep blocks below it. Source: research/01-what-max-can-do.md and 12-truth-sheet.md (only what is built and
// tested; the summary after a call is Step 14 work, so it shows as a muted "Soon" note, not as a capability).
// FAMILIES ids and aliases are used by /watch and by hash links from the home page (/capabilities#memory, #work ...).

/** The 7 tiny demos (demos.tsx), one per family; the same word as the family's css tone. */
export type DemoId = "meetings" | "answers" | "memory" | "follow" | "mail" | "control" | "leads";

export type IconName =
  | "mic" | "chat" | "pin" | "pause" | "at" | "pulse" | "calc" | "file" | "refresh" | "question" | "reply" | "fast"
  | "thumb" | "note" | "people" | "eye" | "bulb" | "eraser" | "bell" | "flag" | "list" | "table" | "nudge" | "calendar"
  | "mail" | "clock" | "brief" | "layers" | "shield" | "stop" | "lock" | "log" | "sliders" | "gauge" | "swap";

export type FamilyId = "meetings" | "answers" | "memory" | "follow-through" | "email-calendar" | "control" | "leads";

export type Family = {
  id: FamilyId;
  chip: string;         // short name on the filter chip
  name: string;         // full family name
  tone: DemoId;         // css tone suffix (cxt-<tone>, cx-fam-<tone>) and the demo it shows
  aliases: string[];    // other hashes that open this family (#work, #email ...)
  heading: string;      // deep block heading
  plain: string;        // what it does, in plain words
  picks: string[];      // capability titles shown in the deep block (3-5)
  promise: string;      // 3 words, in the demo window when no item is picked
  shows: string;        // what the demo shows, one sentence (caption + screen-reader text of the demo)
  soon?: string;        // Step 14 work: shown muted as "Soon", not counted
};

export type Cap = {
  family: FamilyId;
  title: string;        // deep block title
  short: string;        // 2 to 5 words, key word first (the list at the top)
  icon: IconName;
  line: string;         // one plain sentence
};

export const FAMILIES: Family[] = [
  {
    id: "meetings", chip: "In the meeting", name: "In the meeting", tone: "meetings",
    aliases: ["meeting", "in-the-meeting", "calls"],
    heading: "Max joins your meetings.",
    plain: "Add Max to a Teams meeting and call him by name. He answers out loud in two short sentences and puts the full answer, with sources, in the meeting chat. Anyone can pause him.",
    picks: [
      "Joins the call, answers out loud",
      "The full answer in the meeting chat",
      "“Note that” and “What did I miss?”",
      "Pause any time",
    ],
    promise: "Joins your calls",
    shows: "Someone says “Max, …” in a call. Max listens, answers out loud, and the full answer goes to the meeting chat.",
    soon: "Summary after the call",
  },
  {
    id: "answers", chip: "Answers", name: "Answers with sources", tone: "answers",
    aliases: ["answer", "sources"],
    heading: "Ask once. See where the answer came from.",
    plain: "Ask Max in a channel, a group chat or a 1:1. The answer comes first, then numbered sources that open the exact message, rows or slide. While he works, you see what he is reading, and you can stop him.",
    picks: [
      "Ask anywhere in Teams",
      "See what Max is doing",
      "Numbers worked out, never guessed",
      "Reads your team’s files",
      "Honest when not sure",
    ],
    promise: "Every answer sourced",
    shows: "A question in Teams gets an answer with a numbered source; the [1] opens the exact file.",
  },
  {
    id: "memory", chip: "Memory", name: "Memory you control", tone: "memory",
    aliases: ["remember", "forget"],
    heading: "Max remembers the work, and forgets on purpose.",
    plain: "Max keeps short thread summaries and work facts like who handles what, each with a date and a source. Anyone can ask what Max knows about them, then correct or delete it.",
    picks: [
      "Who handles what",
      "“What do you know about me?”",
      "Lessons from feedback",
      "Forgetting, built in",
    ],
    promise: "See, correct, delete",
    shows: "Max shows what he knows about you; you delete a fact and it is gone for good.",
  },
  {
    id: "follow-through", chip: "Keeps work moving", name: "Keeps work moving", tone: "follow",
    aliases: ["work", "follow", "followthrough", "follow-up", "plans"],
    heading: "Promises don’t get lost in the chat.",
    plain: "Turn a chat into a plan with one approval. Max keeps the plan card up to date, sends owners a kind private reminder, and posts a short digest every Monday.",
    picks: [
      "A plan from a chat",
      "Kind private reminders",
      "A decisions log with sources",
      "Reminders",
      "Weekly digest",
    ],
    promise: "Promises don’t slip",
    shows: "A chat turns into a plan card; an owner presses Done and the plan counts it.",
  },
  {
    id: "email-calendar", chip: "Email & calendar", name: "Email & calendar", tone: "mail",
    aliases: ["email", "mail", "calendar", "email-and-calendar"],
    heading: "Email and meetings, one click from you.",
    plain: "Max writes the email in your name and shows it as a card. Only you can approve it, and only to people inside the company. He finds free times, books the meeting, and sends a short brief before it starts.",
    picks: [
      "Email in your name",
      "Find a time and book it",
      "Meeting brief",
    ],
    promise: "Drafted, you approve",
    shows: "Max drafts an email in your name; it leaves only when you press Approve and send.",
  },
  {
    id: "control", chip: "Control", name: "You stay in control", tone: "control",
    aliases: ["trust", "you-stay-in-control", "safety"],
    heading: "Max asks before anything leaves the room.",
    plain: "Max reads and answers on his own. Anything that leaves the conversation needs an approval first, and some things are never allowed. You can stop any task at any moment.",
    picks: [
      "Clear levels",
      "Approval cards",
      "Stop any task",
      "Only what everyone may see",
      "Guarded and logged",
    ],
    promise: "Asks before acting",
    shows: "A post for another channel waits on an approval card; one click and it goes.",
  },
  {
    id: "leads", chip: "Team leads & IT", name: "For team leads & IT", tone: "leads",
    aliases: ["team-leads", "it", "leads-it", "admin", "setup"],
    heading: "Set up once. Costs in plain sight.",
    plain: "IT installs Max once. The team lead picks places, approvers, hours and limits in six screens. A daily AI budget and a usage page keep spending visible, and Max is built so the AI model can be changed.",
    picks: [
      "Set up in six screens",
      "Cost you can see",
      "Not tied to one AI model",
    ],
    promise: "Set up once",
    shows: "A team lead switches on a channel for Max to read; the change is logged with name and time.",
  },
];

export const CAPS: Cap[] = [
  // In the meeting
  { family: "meetings", title: "Joins the call, answers out loud", short: "Answers out loud", icon: "mic", line: "Add Max to a Teams meeting. Say his name and he answers in two short sentences." },
  { family: "meetings", title: "The full answer in the meeting chat", short: "Full answer in the chat", icon: "chat", line: "With sources to click, so anyone who missed a word can read it back." },
  { family: "meetings", title: "“Note that” and “What did I miss?”", short: "“Note that” · “What did I miss?”", icon: "pin", line: "Say “Max, note that…” to log a point, or type “What did I miss?” for a private catch-up after joining late." },
  { family: "meetings", title: "Pause any time", short: "Pause any time", icon: "pause", line: "Anyone can pause Max. He keeps the call text for 30 days, never the audio." },
  // Answers with sources
  { family: "answers", title: "Ask anywhere in Teams", short: "Ask anywhere in Teams", icon: "at", line: "In a channel, a group chat or a 1:1. The answer comes first, then sources that open the exact message, rows or slide." },
  { family: "answers", title: "See what Max is doing", short: "See what Max is doing", icon: "pulse", line: "A live line like “Working on it: reading a file…”, with a Stop button." },
  { family: "answers", title: "Numbers worked out, never guessed", short: "Numbers worked out", icon: "calc", line: "Totals and dates are calculated from your files, not made up." },
  { family: "answers", title: "Reads your team’s files", short: "Reads your team’s files", icon: "file", line: "Word, PDF, scans, Excel, PowerPoint and charts." },
  { family: "answers", title: "Always up to date", short: "Always up to date", icon: "refresh", line: "A new post can be found about a second after it lands." },
  { family: "answers", title: "Honest when not sure", short: "Honest when not sure", icon: "question", line: "Max says so plainly, and never hints that private information exists." },
  { family: "answers", title: "Follow-ups without @Max", short: "Follow-ups without @Max", icon: "reply", line: "Keep asking in the same thread. When people talk to each other, he stays quiet." },
  { family: "answers", title: "“Catch me up”", short: "“Catch me up”", icon: "fast", line: "A short catch-up on a thread, or a quick check like “did we tell them?”" },
  { family: "answers", title: "Thumbs up or down, with a reason", short: "Thumbs up or down", icon: "thumb", line: "Feedback on any answer in one click, so the team can see what to improve." },
  // Memory you control
  { family: "memory", title: "Thread summaries", short: "Thread summaries", icon: "note", line: "Max keeps a short summary of each conversation." },
  { family: "memory", title: "Who handles what", short: "Who handles what", icon: "people", line: "Work facts like “Praga handles the deck”, each with a date and a source. The newest wins." },
  { family: "memory", title: "“What do you know about me?”", short: "“What do you know about me?”", icon: "eye", line: "See every work fact Max keeps about you, and correct or delete any of them." },
  { family: "memory", title: "Lessons from feedback", short: "Lessons from feedback", icon: "bulb", line: "A thumbs down can become a lesson. The team lead accepts it first." },
  { family: "memory", title: "Forgetting, built in", short: "Forgetting, built in", icon: "eraser", line: "Deleted messages are gone everywhere, people who leave are forgotten after 30 days, and memory stays on work." },
  // Keeps work moving
  { family: "follow-through", title: "Reminders", short: "Reminders", icon: "bell", line: "Once or repeating, with a Later button." },
  { family: "follow-through", title: "A decisions log with sources", short: "Decisions log", icon: "flag", line: "Max asks “Log it?” and keeps each decision with the message it came from." },
  { family: "follow-through", title: "A plan from a chat", short: "A plan from a chat", icon: "list", line: "“Make a plan from this chat”: one approval, then a living plan card that keeps itself up to date." },
  { family: "follow-through", title: "Plans tab", short: "Plans tab", icon: "table", line: "All of the team’s plans in one list inside Teams." },
  { family: "follow-through", title: "Kind private reminders", short: "Kind private reminders", icon: "nudge", line: "Task owners get a friendly private note with Done, New date or Blocked. “Stop these” turns them off." },
  { family: "follow-through", title: "Weekly digest", short: "Weekly digest", icon: "calendar", line: "Monday at 9:00 in the channel: decided, done, late and coming up." },
  // Email & calendar
  { family: "email-calendar", title: "Email in your name", short: "Email in your name", icon: "mail", line: "The card is the email. Only you can approve it, and only to people inside the company." },
  { family: "email-calendar", title: "Find a time and book it", short: "Find a time, book it", icon: "clock", line: "Three free times on different days. Book, move or cancel after one click." },
  { family: "email-calendar", title: "Meeting brief", short: "Meeting brief", icon: "brief", line: "15 minutes before a meeting: open items, logged decisions and files, with a countdown." },
  // You stay in control
  { family: "control", title: "Clear levels", short: "Clear levels", icon: "layers", line: "Reads and answers alone, asks before anything leaves the conversation, and keeps a never list." },
  { family: "control", title: "Approval cards", short: "Approval cards", icon: "shield", line: "Approve, Edit or Deny. The first click wins, and unanswered cards expire." },
  { family: "control", title: "Stop any task", short: "Stop any task", icon: "stop", line: "Stop at any moment. A long task asks “Continue?” instead of stopping silently." },
  { family: "control", title: "Only what everyone may see", short: "Only what everyone may see", icon: "lock", line: "Answers use only what everyone in the conversation may see, late joiners included." },
  { family: "control", title: "Guarded and logged", short: "Guarded and logged", icon: "log", line: "Instructions hidden in files are ignored, and every run is logged." },
  // For team leads & IT
  { family: "leads", title: "Set up in six screens", short: "Set up in six screens", icon: "sliders", line: "IT installs Max once. The team lead picks places, approvers, hours and limits, with a change log." },
  { family: "leads", title: "Cost you can see", short: "Daily AI budget, usage page", icon: "gauge", line: "A daily AI budget and a usage page. Every limit is a setting." },
  { family: "leads", title: "Not tied to one AI model", short: "Not tied to one AI model", icon: "swap", line: "Built so we or your IT can change the AI model, for example to one on your own servers." },
];

export const famOf = (id: FamilyId) => FAMILIES.find((f) => f.id === id)!;
export const capsOf = (id: FamilyId) => CAPS.filter((c) => c.family === id);

/** Turns a URL hash (without "#") into a family id: the id itself or one of its aliases. */
export function familyFromHash(hash: string): FamilyId | null {
  const h = hash.trim().toLowerCase();
  if (!h) return null;
  const f = FAMILIES.find((x) => x.id === h || x.aliases.includes(h));
  return f ? f.id : null;
}

/** The capabilities a deep block lists, in the order of its picks. */
export function picksOf(f: Family): Cap[] {
  return f.picks.map((t) => {
    const c = CAPS.find((x) => x.title === t && x.family === f.id);
    if (!c) throw new Error(`capabilities data: no "${t}" in ${f.id}`);
    return c;
  });
}
