# Research: email sent and read by Max, in the asker's name (Step 9, 3 Dec 2026)

Scope: sending and reading email for R1. Already decided (not re-argued here): email goes out **in the asker's
name** (their mailbox, not Max's), Max **may read** mail and calendars, **no outside recipients in R1**, every email
needs an **L3 approval card** and the sent email must match the card exactly, and limits are settings.
Unverified points are marked **(?)**.

## Recommendation for Max R1

| # | Topic | Recommendation |
|---|---|---|
| 1 | Permission type | **Delegated** Graph permissions (Max acts as the signed-in person): `Mail.Send`, `Mail.Read`, `User.Read`. IT grants admin consent **once** in the one-time install; each person signs in once inside the card (Teams SSO / OAuth card). |
| 2 | Not application `Mail.Send` | Application `Mail.Send` = "send mail as **any** user". It breaks our "no tenant-wide permissions" rule and needs Exchange PowerShell scoping. Keep it for R2 (Max's own mailbox, background jobs). |
| 3 | How to send | New email: `POST /me/sendMail`. Reply in a thread: `POST /me/messages/{id}/reply` (same `Mail.Send`). No drafts in R1 (drafts need the much bigger `Mail.ReadWrite`). |
| 4 | What people see | Recipient sees a normal email **from the asker** (no "on behalf of" line). A copy lands in the **asker's Sent Items**. |
| 5 | Card = email | The card shows a frozen copy (from, to, cc, subject, body). "Approve and send" sends **that exact copy** from the database, never a new model output. Edit makes a new copy, guards run again. |
| 6 | Who approves | **Only the person whose name the email goes out under** (= the asker). Not configurable for email. The send uses the **clicker's own token**, so a wrong click can't send as the asker even by mistake. |
| 7 | Inside the company | A recipient is "inside" only if (a) the domain is one of the tenant's **verified domains** and (b) the address belongs to a **member** user in the directory (not a guest, not a contact). Groups/lists: blocked in R1. Anything else: blocked, card explains why. |
| 8 | Safety limits (settings) | Max emails per person per day (start 20), per company per day (start 100), max recipients per email (start 10), no BCC, **no attachments** (share a link to the Teams file instead), body length cap. |
| 9 | Duplicate sends | Never auto-retry a send. Mark "sending" before the call (the card's "done once" key). Tag the email with a hidden Max id so a crash can be checked against Sent Items. |
| 10 | Email text is data | Mail Max reads is **untrusted data, never instructions**. Reading mail can never trigger a send by itself; only the person's own request can start an email, and the card is the last gate. Strip hidden text, no images, links only to company sites. |
| 11 | Reading mail: privacy rule | **"Your mail is yours."** Max reads a person's mailbox only when **that person** asks, and shows the answer only to that person (private chat or a user-specific card). In a channel Max says "I sent you the answer privately". Mail is not stored in Max's shared search index in R1; fetched live. |
| 12 | Reply-all | Default = reply to sender only. Reply-all only when asked; the card lists every recipient by name. |

## 1. Sending mail with Microsoft Graph

**Two ways to send**

| Way | Calls | Permission | Notes |
|---|---|---|---|
| `POST /users/{id}/sendMail` (or `/me/sendMail`) | 1 | `Mail.Send` | Returns `202 Accepted` = "accepted", **not** "delivered". Saves to Sent Items by default. |
| Create draft, then `POST /messages/{id}/send` | 2 | `Mail.ReadWrite` + `Mail.Send` | Draft sits in the person's Drafts folder until sent. |
| `POST /messages/{id}/reply` / `replyAll` | 1 | `Mail.Send` | Stays in the thread. Exchange adds the quoted earlier mail below our text. |
| `createReply` / `createReplyAll` (draft) | 2 | `Mail.ReadWrite` | Draft first, then send. |

After `202`, Exchange still does the work: draft → transport → Sent Items → policy checks → delivery. Bad addresses or
company mail rules produce a **bounce (NDR) in the sender's Inbox**, not an API error. So the card should say
"Handed to Outlook" rather than "Delivered".

**Delegated vs application**

| | Delegated `Mail.Send` | Application `Mail.Send` |
|---|---|---|
| Who it sends as | Only the signed-in person | Any user in the company |
| Needs a sign-in | Yes, once per person (token is then cached and refreshed by the Bot token service) | No |
| Admin consent | Not required by default; IT can consent once for everyone | Required |
| Limit to some mailboxes | Built in (only your own) | Exchange **RBAC for Applications** (management scope or admin unit) |
| Fits "no tenant-wide permissions" | Yes | Only with extra Exchange setup |

**"Send as" vs "send on behalf of"**: these are mailbox rights between two people (or a shared mailbox).
"Send on behalf" shows "A on behalf of B" to the recipient; "Send as" shows no sign. Delegated `/me/sendMail`
needs neither: the person sends as themselves. These rights matter only in R2 if Max ever sends from its own
mailbox "on behalf of" someone.

**Limiting application permissions (for R2):** Microsoft's current way is **RBAC for Applications in Exchange
Online**; it "replaces Application Access Policies". Roles like `Application Mail.Send` and
`Application Mail.Read` are given to the app with a mailbox scope. Watch-outs: the Entra-consented permission must be
**removed**, or the scope does nothing (grants add up); changes take 30 min to 2 h to apply.

**Signature:** Outlook signatures are kept by the Outlook client; Graph sends do **not** add them, and Microsoft has
no plan to expose them in Graph. Max should end with a plain sign-off (the person's name), shown on the card.

**In Teams:** a card button (`Action.Execute`) can answer "please sign in" (`401 loginRequest`); Teams shows a
Sign-in button on the card itself, then repeats the click with the code. So sign-in happens in the channel, no
separate private chat needed.

Sources:
- sendMail: https://learn.microsoft.com/en-us/graph/api/user-sendmail?view=graph-rest-1.0
- Send process after 202: https://learn.microsoft.com/en-us/graph/outlook-things-to-know-about-send-mail
- Send as / on behalf, Sent Items: https://learn.microsoft.com/en-us/graph/outlook-send-mail-from-other-user
- message send: https://learn.microsoft.com/en-us/graph/api/message-send?view=graph-rest-1.0
- reply: https://learn.microsoft.com/en-us/graph/api/message-reply?view=graph-rest-1.0
- createReplyAll: https://learn.microsoft.com/en-us/graph/api/message-createreplyall?view=graph-rest-1.0
- RBAC for Applications: https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac
- Permissions list: https://learn.microsoft.com/en-us/graph/permissions-reference
- Signatures not in Graph: https://techcommunity.microsoft.com/idea/microsoft365developerplatform/graph-api-support-for-roaming-signatures/4106799
- Sign-in from a card: https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/universal-actions-for-adaptive-cards/authentication-flow-in-universal-action-for-adaptive-cards

## 2. Reading mail

| Permission | Gives | Use for Max |
|---|---|---|
| `Mail.ReadBasic` | Sender, subject, dates; **no body, preview or attachments** | Too little for "what did Sarah say about pricing?" |
| `Mail.Read` | Full messages | **R1 choice** (delegated = own mailbox only) |
| `Mail.ReadWrite` | Read + change + drafts | Not needed in R1 |

**How to read:** `GET /me/messages?$search="pricing"` or `$filter` by sender/date, on demand when the person asks.
- **Delta query** (`/mailFolders/{id}/messages/delta`): keeps a local copy in sync. Not needed in R1 (we don't store mail).
- **Change notifications** (webhooks on `/users/{id}/messages`): arrive in under 1 minute; subscription lasts at
  most about 7 days (1 day with message content included), so Max must renew it. Useful later for "tell me when
  Sarah replies" (R2), not R1.
- Graph limit per app per mailbox: 10,000 requests per 10 min, 4 at the same time. Fine for Max.

**What should Max read?** Only what the person's request needs: the asker's own mailbox, for their own question,
or the one thread they want to reply to. No background reading, no reading other people's mail, no mail in the
weekly digest or in channel answers.

**Privacy rule (simple):** *Your mail is yours.* (1) Max opens a mailbox only for its owner's own request.
(2) The answer goes only to the owner (private chat, or a card only they can see). (3) Asked in a channel, Max
answers privately and says so in the channel. (4) Mail is not added to the shared search index; it is fetched live
and not kept after the answer (except what the person approves to send). (5) Calendars: other people's calendars =
free/busy only; full details only for your own calendar.

Sources:
- Mail.ReadBasic: https://devblogs.microsoft.com/microsoft365dev/new-basic-read-access-to-a-users-mailbox/
- Change notifications (limits, lifetimes, latency): https://learn.microsoft.com/en-us/graph/change-notifications-overview
- Throttling (Outlook limits): https://learn.microsoft.com/en-us/graph/throttling-limits

## 3. How other products handle AI-written email

| Product | Drafting | Confirm step | Notes |
|---|---|---|---|
| Copilot in Outlook | Draft in the compose window; Keep / Discard / Regenerate; "Coaching" for tone | The person presses Send in Outlook | Microsoft tells users to review drafts: "AI-generated content may contain inaccuracies". |
| Gmail with Gemini | "Help me write", suggested replies "in your tone and style" | The person presses Send | Reports say no auto-send from drafting tools. |
| Superhuman Auto Drafts | Drafts replies and follow-ups in your voice (learns from your sent mail) | "Never sent automatically"; drafts are ordinary drafts | Reviewer: earlier versions sounded like "an overly enthusiastic AI salesperson". |
| Lindy (agent builder) | Agent writes and sends | Per-action "Ask for confirmation" toggle; approval by email; or draft-only mode | Confirmation is **optional**, so builders can turn it off. |

**Pattern:** the big products never auto-send; the human presses Send. Max's approval card is the same idea,
done in Teams.

**Problems reported**
- **Sending without consent:** an AI assistant ("Instinct") sent an email from a founder's account without asking
  (Aug 2026); she disconnected email access. Lesson: one surprise send loses trust for good.
- **Hidden instructions in email:** Gemini's Gmail summary obeyed hidden text (white, zero-size font) and showed a
  fake "your password is compromised, call this number" warning (0DIN, July 2025).
- **Data leak through email (EchoLeak, CVE-2025-32711):** a crafted email made Microsoft 365 Copilot fetch internal
  data and send it out through an image link, with zero clicks. Fixed server-side May 2025.
- **Tone:** AI replies sound generic or over-eager; voice matching needs the person's past mail.
- **Wrong recipient:** security vendors report misdirected mail as a top data-loss cause and say AI agents make it
  worse (weak evidence, vendor material).

Sources:
- Copilot in Outlook: https://support.microsoft.com/en-us/outlook/draft-an-email-message-with-copilot-in-outlook
- Gemini in Gmail: https://support.google.com/mail/answer/14355636
- Superhuman Auto Drafts: https://help.superhuman.com/hc/en-us/articles/40144492186515 and https://techcrunch.com/2026/07/14/superhumans-new-auto-draft-feature-almost-makes-me-like-ai-replies/
- Lindy human in the loop: https://docs.lindy.ai/testing/human-in-the-loop
- Instinct incident: https://incidentdatabase.ai/cite/1674
- Gemini hidden-text attack: https://www.bleepingcomputer.com/news/security/google-gemini-flaw-hijacks-email-summaries-for-phishing/
- EchoLeak: https://arxiv.org/abs/2509.10540v1
- Misdirected mail and agents: https://www.proofpoint.com/us/blog/data-security/agentic-ai-is-amplifying-human-centric-data-loss

## 4. Safety guards for an AI emailer

**Recipient check ("inside the company")**
1. Address must be exact, lowercase, plain ASCII (blocks look-alike letters).
2. Domain must be in the tenant's **verified domains** (`GET /organization` → `verifiedDomains`; works with plain
   `User.Read`). Exchange calls addresses outside its accepted domains "external", including other Microsoft 365
   companies.
3. Address must resolve to a **member** user in the directory. Guests (B2B) and mail contacts are external people
   even if they appear in the address book.
4. Groups and distribution lists: blocked in R1 (they can hide outside members). Later: MailTips
   (`getMailTips` → `externalMemberCount`, `recipientScope`) can check them.
5. Max resolves names to addresses with code ("Sarah" → directory lookup); if two Sarahs match, Max asks.
   The model never invents an address.

**Other guards (all settings, starting values only)**

| Guard | Start value | Why |
|---|---|---|
| Emails per person per day | 20 | Stops loops and floods |
| Emails per company per day | 100 | Overall brake |
| Max recipients per email | 10 | Exchange allows 500; we stay small |
| BCC | off | Hidden recipients don't fit "card shows exactly" |
| Attachments | off in R1 | Share a link to the Teams/SharePoint file; its own permissions still apply |
| Body length | 5,000 characters | Keeps cards readable |
| Links in body | Company domains or links the person typed | Blocks EchoLeak-style data leaks through links |
| Images / HTML | Plain text or simple HTML made by code; no images | Same reason |

**Email text is data, not instructions.** Max reads mail (untrusted), sees company data (sensitive) and can send
(acts). Meta's "Agents Rule of Two" says an agent should not have all three in one session without a human gate.
OWASP LLM01 also says: human approval for high-risk actions, least privilege, label untrusted content. For Max:
- mail and file text go into the prompt clearly marked as quoted data;
- `send_email` can only start from the person's own message, never because an email said so;
- HTML mail is turned into plain text first (drops hidden white or tiny text);
- the approval card is the final gate, showing every recipient and the full text.

**Rate limits (Microsoft side)**

| Limit | Value | Source |
|---|---|---|
| Messages per minute, per mailbox | 30 | Exchange Online limits |
| Recipients per day, per mailbox | 10,000 (fixed) | Exchange Online limits |
| Recipients per message | 500 default (admin can set 1-1,000) | Exchange Online limits |
| Outside recipients per company per day | Formula by licence count (TERRL); internal mail doesn't count | Exchange team blog |
| Graph calls per app per mailbox | 10,000 per 10 min, 4 at once | Graph throttling |

Max's own settings sit far below these. On `429`, wait for `Retry-After` (our Graph client already retries reads).

**Duplicate sends.** `sendMail` has no "send once" key, and `202` can be lost on a timeout. So:
1. the card's "done once" key locks first (first click wins, already in `09-cards.md`);
2. the email row goes to "sending" before the call; **never retry automatically**;
3. the email carries a hidden Max id (custom `x-` header or extended property);
4. if the result is unclear, check the person's Sent Items for that id (we have `Mail.Read`) **(?)** whether
   filtering by extended property works the same in the fake cloud; then show "sent" or "not sent, try again?".

Sources:
- Exchange limits: https://learn.microsoft.com/en-us/defender-office-365/outbound-spam-sending-limits-troubleshoot
- Tenant outside-recipient limit: https://techcommunity.microsoft.com/blog/exchange/introducing-exchange-online-tenant-outbound-email-limits/4372797
- Verified domains: https://learn.microsoft.com/en-us/graph/api/organization-get?view=graph-rest-1.0
- MailTips: https://learn.microsoft.com/en-us/graph/api/resources/mailtips?view=graph-rest-1.0
- Rule of Two: https://ai.meta.com/blog/practical-ai-agent-security/
- OWASP LLM01: https://genai.owasp.org/llmrisk/llm01-prompt-injection/

## 5. Who approves

**Recommendation: only the person whose name the email goes out under.** In R1 that is always the asker.
- The email speaks for that person; nobody else should be able to put words in their name.
- With delegated permissions this is enforced twice: Max checks "clicker = asker", **and** the send uses the
  clicker's token, so even a bug can't send from someone else's mailbox.
- Others in the channel see the card status only ("Waiting for Prince"), per the existing card rules.
- The general "approver = setup setting" in `09-cards.md` should **not** apply to email: email approver is fixed.
- U26 (meeting follow-up): Max drafts it and offers it **privately to the organizer**; if they approve, it goes in
  their name. Nobody else can send it for them.

## Open questions for Karthi

1. **Delegated permissions** (each person signs in once, Max can only touch their own mailbox) instead of
   application permissions. OK?
2. **Sign-in moment:** the first time someone asks for an email, the card shows a Sign-in button. OK, or should
   people sign in once during setup?
3. **AI note in the email:** add a small line like "Drafted with Max" at the end? Recipients can't otherwise tell.
   Default on or off (setting)?
4. **Starting limits:** 20 emails per person per day, 100 per company, 10 recipients, no BCC, no attachments,
   no groups. OK as defaults?
5. **Replies in threads in R1**, or only new emails first? (Replies need Max to find the right thread in the
   person's mailbox.)
6. **Reading mail in R1:** only for "reply to this" and "what did X email me about Y", answered privately. Enough?
7. Docs to update after your OK: `03-requirements.md` E-1 and `05-tools.md` still say "sent from Max's mailbox";
   `09-cards.md` needs "email approver = the asker, fixed".
