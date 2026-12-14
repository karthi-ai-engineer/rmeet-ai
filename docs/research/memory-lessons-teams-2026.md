# Research: lessons from feedback, Teams contracts, "what Max knows", Max Personal (1 Dec 2026)

Builds on `06-memory.md` (agreed), `memory-agent.md`, `memory-team.md` and `09-cards.md` Part 5. It does not reopen
what those settle. Each item ends with **Keep / Change / Add** for our design.

## Headline
- **Our lesson rule is right, but the input is too loose.** Self-correction without an outside signal does not work
  (it can make answers worse). Human feedback works, but only when it is specific. A bare 👎 or "wrong" is not a lesson.
- **Ask one extra question on 👎:** "Should Max do this differently next time?" Only a "yes" makes a lesson proposal.
  This splits one-off mistakes from real habits and cuts noise for the team lead.
- **Stop conflicts when a lesson is written, not when it is used:** the New-lesson card shows similar lessons and
  offers Replace / Keep both. Count how often each lesson helps or hurts afterwards.
- **"Person left the team" needs no Graph subscription.** The bot already gets a `teamMemberRemoved` event in every
  team where Max is installed. Add a nightly roster check for missed events.
- **Big assistants keep memory per person only.** Max also has team memory, which people won't expect. Make "What do
  you know about me?" easy to find, and show memory items as sources in answers.
- **Glean removed its in-chat source picker (Dec 2025):** "just ask" replaced it. Our typed focus word plus automatic
  choice may be enough, so the "Working in ▾" menu can wait.

## 1. Lessons from human feedback

### 1a. What the evidence says
| Finding | Source | Meaning for Max |
|---|---|---|
| Without outside feedback, models can't fix their own reasoning. Sometimes they get worse | [Huang et al., ICLR 2024](https://arxiv.org/abs/2310.01798) | Never self-written lessons (already agreed) |
| Self-correction works only with **reliable outside feedback** | [Kamoi et al., TACL 2024](https://aclanthology.org/2024.tacl-1.78) | A person's specific reason is that signal. A vague 👎 is not |
| Agents copy retrieved past experiences closely. Bad entries spread errors. Some "correct-looking" entries mislead | [Xiong et al. 2025](https://arxiv.org/abs/2505.16067) | Quality gate before storing (team lead) + remove lessons that hurt |
| Learning from feedback after acting, plus asking before acting, beats either alone. Per-user memory adapts when preferences change | [PAHF, Feb 2026](https://arxiv.org/abs/2602.16173) | Lessons must be easy to replace when the team changes its mind |
| Small itemised updates beat full rewrites. Context is a "playbook" that grows by small edits | [ACE, ICLR 2026](https://arxiv.org/abs/2510.04618) | One lesson = one short item, never a rewritten block |
| Memory can be poisoned through normal chat messages alone | [MINJA 2025/26](https://arxiv.org/abs/2503.03704) | Human accept step stays. Lessons are advice, never permissions |
| Self-written lessons: plain agents match them; chance failures push agents to worse tools | already in `memory-agent.md` | No change |

### 1b. How products do it
| Product | What happens to feedback | Learns automatically? |
|---|---|---|
| Copilot Studio | 👍/👎 + optional comment, on by default. Shown in analytics. Comments kept **28 days** ([Learn](https://learn.microsoft.com/en-us/power-platform/release-plan/2025wave1/microsoft-copilot-studio/collect-thumbs-up-or-down-feedback-comments-agents), [analytics](https://learn.microsoft.com/microsoft-copilot-studio/analytics-improve-agent-effectiveness)) | No. A maker reads it and edits the agent |
| Intercom Fin | AI compares failed answers with human replies, then **suggests** content or guidance fixes. A person approves each one. About 1 hour per week ([help](https://www.intercom.com/help/en/articles/11394959-use-ai-powered-suggestions-to-improve-fin-s-content), [guidance](https://intercom.com/help/en/articles/10560969-fin-guidance-best-practices)) | No. Proposal, then human approval (same as ours) |
| Decagon | QA on every conversation. Low scores are grouped by cause (procedure, knowledge gap, missing tool). Then fixes are proposed ([Watchtower](https://decagon.ai/product/watchtower), [auto-optimisation](https://webflow2.decagon.ai/blog/automatic-optimization)) | Proposals, team edits |
| Glean | Lessons from many runs, checked against search first. "If the inconsistency cannot be resolved, we generate no learning at all." Company-level vs. private user-level ([trace learning](https://www.glean.com/blog/trace-learning-tech-story), [memory](https://www.glean.com/blog/memory-enterprise-context)) | Yes, but with strict checks |
| GitHub Copilot memory | Each memory has citations and is **re-checked before use**. Unused memories deleted after **28 days** ([docs](https://docs.github.com/en/copilot/concepts/agents/copilot-memory), [blog](https://github.blog/ai-and-ml/github-copilot/building-an-agentic-memory-system-for-github-copilot/)) | Yes, self-checking |
| Claude Code | Written rules: "Use 2-space indentation", not "Format code properly". Under 200 lines. Contradicting rules: one is picked at random ([docs](https://code.claude.com/docs/en/memory)) | Human-written + scoped rules |

Sierra: no public primary source found (see Not verified).

### 1c. How to phrase a lesson
- **One rule:** "When <situation>, <do X> (because <reason>)." At most ~40 words. Say what to do, not only what to avoid.
  Use concrete names ("the latest file in /Pitch"), never vague advice ("be more careful").
- **Scope fields are set by code, not left in the text:** team (always), channel (optional), task type (from our fixed
  list). Also keep the original request as `example` (used for matching, not sent to the model).
- **The AI only drafts the wording** from the person's reason. The team lead can edit it on the card (already agreed).

### 1d. Picking up to 3 per run
1. **Filter in code:** same team, and the task type matches or is empty; the channel matches or is empty.
2. **Rank:** FTS (BM25) of the request against lesson text + `example`. Ties go to the most used, then the newest.
   Add `embed()` only if the test set shows missed matches (same rule as people facts).
3. **Place:** a "Team preferences (from people)" block **after** the hard rules. Approvals and permissions are code,
   so a lesson can never change them.
4. **Max Personal:** only lessons from the team(s) used for that answer. Still 3 in total.

### 1e. Stopping bloat and conflicts
| Problem | Fix (all numbers are settings) |
|---|---|
| Duplicates | When proposing, code finds the 3 most similar active lessons. If many people 👎 the same thing, **one** proposal with a count |
| Conflicts | The New-lesson card shows "Similar lesson: …" with **Replace / Keep both / Reject**. The human solves it at write time, never the model at run time |
| A lesson that hurts | Track `uses`, `good_after`, `bad_after` (👍/👎 on runs that used it, like ACE's counters). 2 👎 after use → card to the team lead: "Still right?" |
| Growth | Cap of 30 active lessons per team (setting). Retire after 90 days unused (already proposed in `memory-agent.md`) |
| Regression | Each accepted lesson keeps its source run as a test case: replay the request and check the lesson changes the answer. Works with any model |

### 1f. Recommendations
| | Item |
|---|---|
| **Keep** | Lessons only from people. Team lead accepts (their own lessons auto-accepted). Max 3 per run. Lessons separate from people facts |
| **Change** | A 👎 with no reason, or only "wrong", gives **no** lesson; it stays as an outcome on the run card. One cheap AI call sorts each reason into: *how Max works* → lesson proposal · *a fact about a person* → people facts · *the source itself is wrong* → reply "the source says X" (no lesson) · *one-off* → run card only. Code makes the final call |
| **Add** | "Do this differently next time?" yes/no in the 👎 form (§2a); the similar-lesson check on the card; good/bad counters; a regression test per lesson |

## 2. Microsoft Teams contract details

### 2a. Feedback buttons (👍/👎)
- Turned on per message: `channelData.feedbackLoop = {"type": "default" | "custom"}` (older: `feedbackLoopEnabled: true`).
  Python SDK: `add_feedback(mode="custom")`. Works in personal chats, group chats and channels
  ([Learn source](https://github.com/MicrosoftDocs/msteams-docs/blob/main/msteams-platform/agents-in-teams/integrate-ai/user-feedback-controls.md)).
- **Default form:** Teams shows its own form with a text box. The bot gets `message/submitAction`, `actionName: "feedback"`,
  `actionValue.reaction` = `like`/`dislike`, and `actionValue.feedback` = a JSON string `{"feedbackText": "..."}`.
  **Max already handles this** (`max/app.py`, `on_message_submit_feedback`).
- **Custom form:** the click sends `message/fetchTask` with `{"actionName":"feedback","actionValue":{"reaction":"dislike"}}`.
  The bot must reply like a `task/fetch`, with a dialog (an Adaptive Card or a URL). The Python SDK models it as
  `value.data.actionValue.reaction` (`on_message_fetch_task`), so check both shapes
  ([SDK](https://github.com/microsoft/teams.py/blob/main/packages/api/src/microsoft_teams/api/activities/invoke/message/fetch_task.py)).
- Teams **stores nothing**: Max must save every reaction. If a user uninstalls Max, Teams removes the buttons.
- In channels **anyone** can click. Rule: any team member's 👎 counts; lesson proposals still go to the team lead.
- **Recommendation:** use a **custom** dialog for 👎 only (👍 stays one click, no form). It has 3 fields: what went
  wrong (Facts wrong · Missed something · Wrong source · Format/tone · Other), a text box, and the toggle
  "Max should do this differently next time". The simulator needs the same `message/fetchTask` flow.

### 2b. Knowing when someone leaves a team or chat
| Option | What you get | Permission | Notes |
|---|---|---|---|
| **Bot events (recommended)** | `conversationUpdate` with `membersRemoved`. In teams, `channelData.eventType = teamMemberRemoved`. `channelMemberRemoved` for private/shared channels. Also fires when a user is permanently deleted ([handler reference](https://github.com/MicrosoftDocs/msteams-docs/blob/main/msteams-platform/bots/agent-activity-handler-reference.md)) | None extra | Only where Max is installed (which is all we need). Missed if Max is down → nightly roster check |
| Graph `/teams/{id}/members` | created/updated/deleted | App `TeamMember.Read.Group` via **RSC** (granted on install) or `TeamMember.Read.All` | One subscription per team; renew |
| Graph `/chats/{id}/members` | created/deleted | RSC `ChatMember.Read.Chat` or `ChatMember.Read.All` | One per chat |
| Graph `/teams/getAllMembers`, `/chats/getAllMembers` | Whole tenant | App `TeamMember.Read.All` / `ChatMember.Read.All` (admin consent). No delegated | Much more than Max needs |
| Graph `/appCatalogs/teamsApps/{id}/installedToChats/getAllMembers` | Chats where Max is installed | `ChatMember.Read.WhereInstalled` | Tenant-wide consent |

Graph limits ([team](https://learn.microsoft.com/en-us/graph/teams-changenotifications-teammembership),
[chat](https://learn.microsoft.com/en-us/graph/teams-changenotifications-chatmembership),
[subscription](https://learn.microsoft.com/en-us/graph/api/resources/subscription)): a subscription lasts at most **3 days**
(4,320 min) and must be renewed. Over 1 hour needs a `lifecycleNotificationUrl`. Resource data needs an encryption
certificate. Delivery is usually under 10 s, at most 60 min. 10,000 Teams subscriptions per tenant
([overview](https://learn.microsoft.com/graph/teams-change-notification-in-microsoft-teams-overview)).
- **Keep:** the "30 days after leaving" rule. **Add:** start the 30-day timer on `teamMemberRemoved` and cancel it if
  the person rejoins. A nightly roster check fixes missed events. Max Personal reads team membership from **our own
  table** (kept up to date by these events), not from Graph on every message. No Graph subscriptions in R1.

### 2c. Department, job title, manager
- `jobTitle` is a default user field. `department` needs `$select`. Reading other users with app-only access needs
  **`User.Read.All`** (admin consent, every user in the tenant) ([user-get](https://learn.microsoft.com/en-us/graph/api/user-get)).
- `/users/{id}/manager`: the current docs page lists **app-only as "Not supported"**
  ([list manager](https://learn.microsoft.com/en-us/graph/api/user-list-manager)). Test before relying on it.
- Directory data is often empty or out of date (an admin types it).
- **Recommendation (lean):** not in R1. People facts come from work evidence, with sources. If wanted later: show
  `jobTitle`/`department` only as a label "(from company directory)", never store it as a learned fact, and never use
  the manager for anything automatic. Decide before the IT admin install, so they consent only once.

## 3. "What do you know about me?" in real products
| Product | See / edit / delete | Scope | Notable |
|---|---|---|---|
| M365 Copilot | Settings › Personalization › Manage saved memories. Delete one or all. "Memory updated" notice. Ask in chat to remember or forget ([support](https://support.microsoft.com/topic/b3231eae-9e60-4b3c-ac58-81fddbe56279)) | Per user, hidden mailbox folder | Retention policies don't apply. **No audit.** Admins can't limit what is stored. Turning it off does not delete ([Learn](https://learn.microsoft.com/en-us/copilot/microsoft-365/copilot-personalization-memory)) |
| ChatGPT | Settings › Personalization › Memory. Delete, or ask to forget. Project-only memory ([FAQ](https://help.openai.com/en/articles/8590148-memory-faq)) | Per user; projects | Deleting a chat does not delete memories from it |
| Claude | List of **Topics**: read, edit, delete. Pause vs Reset. Incognito chats ([support](https://support.claude.com/en/articles/11817273-understanding-claude-s-memory)) | Per user, **separate per project** | Org owners **can't** see members' memory. Sensitive topics only if the user opts in. Deleted lines kept 30 days |
| Gemini | "Personal context", on by default, toggle off. Temporary chats ([Google](https://blog.google/products/gemini/temporary-chats-privacy-controls/)) | Per user | Called a "black box" by reviewers |

**What confused or bothered people**
- **Memory used where it wasn't wanted:** ChatGPT added a user's home town to an unrelated image. Complaint: "removes
  that control completely" ([Willison](https://simonwillison.net/2025/may/21/chatgpt-new-memory/)).
- **Using the user's name unprompted** felt "creepy" ([TechCrunch](https://techcrunch.com/2025/04/18/chatgpt-is-referring-to-users-by-their-names-unprompted-and-some-find-it-creepy)).
- **Delete ≠ forget:** deleting a chat, or switching memory off, leaves memories behind (ChatGPT, Copilot, Claude).
- **Sensitive content:** in one study of 2,050 ChatGPT memories, 52% held psychological information ([arXiv 2602.01450](https://arxiv.org/html/2602.01450v1)).
- **No shared team memory** in any of the big assistants. Microsoft uses a separate per-channel agent. Glean splits
  company-level from private user-level.

| | Item |
|---|---|
| **Keep** | Work facts only. Per-fact Correct / Delete with date + source. Deleting a Teams message removes facts that rest on it (better than all four products). Audit log |
| **Add** | (1) When a personal preference or fact changed an answer, list it in the footer like any source ("your note, 3 Nov"). (2) "remember that…" gets an inline "Saved. Say *what do you know about me* to see or change it." (3) Mention the card once in the welcome message, since team memory is unexpected. (4) A "Delete everything about me" button at the bottom of the card. Deletes the person's **own** facts; team decisions they made stay |
| **Avoid** | Silent use of personal facts in unrelated places. Using names or personal details for "warmth". Implying memory is off when it is only paused |

## 4. Max Personal: one person, several teams
| Product | How it scopes | Labels |
|---|---|---|
| Slack enterprise search | Org-wide, filtered by what the user can see **now**. Sidebar filter by source ([help](https://slack.com/help/articles/38693462131219), [news](https://slack.com/blog/news/slack-enterprise-search-uncover-knowledge-work-smarter)) | Per source/app |
| Glean | Search keeps `app:` filters. **Chat source picker removed 2 Dec 2025**: "users can just ask Assistant to focus on specific sources" ([sunset](https://docs.glean.com/release-notes/sunset/assistant)) | Citations |
| Copilot in group chats | Uses the **asker's** access. If a source isn't visible to everyone, the asker sees a private preview first, then Allow or Reject ([support](https://support.microsoft.com/topic/2c613de4-cd26-4ae3-9e4b-6905d745d991)) | Citations |
| ChatGPT / Claude | Project walls. Claude: a project uses its own memory + account memory, never another project's | Project name |

**Pitfalls and fixes**
- **Stale membership leaks old team data.** Check membership from our live table on every request (§2b), not a cache from login.
- **Old run cards and summaries:** run cards, thread summaries and lessons all carry `team_id` and go through the same
  filter. After leaving, "what did you tell me last week?" must not return the old team's content. (Teams keeps the
  old messages in the chat; Max can't and shouldn't delete those.)
- **The same word in two teams** ("the budget"): automatic choice + per-team labels (already agreed). Unsure → ask or show both.
- **Keep:** one Max; focus by typed word + automatic choice; labels; rule R-8 for mixed chats.
- **Change (to discuss):** build the "Working in ▾" menu **only if testers ask for it**. Glean dropped a picker for "just ask".
- **Later option, not R1:** Copilot's "private preview, then Allow" for mixed chats. Our R-8 + "answer in 1:1" is
  simpler and safer.

## Not verified
- What arrives when a **custom** feedback dialog is submitted (`message/submitAction` with the card data, or
  `task/submit`?). Docs show `value.actionName`; the Python SDK uses `value.data.actionValue`. Test on a real tenant.
- Whether feedback buttons show on **Adaptive Card** messages, or on a message updated in place (our "Working…" card
  that turns into the answer). One forum thread reports the buttons missing on some desktop clients.
- Whether a user can change or repeat a 👍/👎 on the same message.
- `teamMemberRemoved` when an admin has blocked the app for a team owner (one Learn snippet says no event).
- Whether the bot roster API returns `jobTitle`/`department`. The manager endpoint with app-only permission.
- The 10,000 Teams subscriptions limit (search summary of the overview page; not reread).
- Sierra's feedback/learning features (no primary source found). Decagon details are from its own marketing.
- The ACE paper's item format and helpful/harmful counters: I read only the abstract here.
- Slack scoping across several workspaces in one Enterprise org (not documented in what I read).
