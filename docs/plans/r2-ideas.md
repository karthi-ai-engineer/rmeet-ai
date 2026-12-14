# Ideas for R2 (notes only; not in R1)

Karthi, 4 Dec 2026: "note it down for R2; don't disturb R1". When we propose R2 (after R1 is shown), these can be
presented as the extensions and the new ideas. Nothing here is planned or built yet.

| # | Idea | What it means | Why (research / reason) |
|---|---|---|---|
| 1 | **Next-step suggestions** (like Claude Code's "do you want me to…?") | At the end of an answer Max offers the next step, ready to run with one click: "The launch date moved. Email Northwind the new date?" (email already drafted), "3 tasks have no owner. Assign them?", after a meeting "Make a plan from what you decided?" | "Offer it at the moment of need" is what built habits for Copilot (Microsoft Inside Track, 2024). Same mechanism as today's "Log it?" button + approval cards: a small addition, not a new system |
| 2 | **"Run this agent?"** | Later workflow agents plug into the same next-step button | Builds on idea 1 |
| 3 | **Ready-made starter buttons** in the chat with Max | The 5 signature workflows as buttons (Teams prompt starters): Catch me up, What did we decide?, Show me the numbers, Just send it, Did we tell them? | New users freeze at an empty box and copy a few general examples (Nielsen Norman Group, 2024). See `../research/showcase-workflows.md` |
| 4 | **Max Meeting on the same loop** | A spoken question becomes one more incoming message for the same agent loop (the meeting is its "place"); new parts: hearing (live speech to text, who speaks), "was Max called?", speaking (Kokoro), the transcript as a searchable source. A **meeting mode** of the loop: an instant short acknowledgement, fewer steps and tools for spoken answers, the first words spoken while the rest comes, the full answer with sources in the meeting chat; speed limits are settings | The frame was built for this: only `max/agent/runner.py` knows the agent library; tools, knowledge, memory, checks, cards are plain Python. Goes into Part 7 of `meeting/01-overview.md` when Max Meeting restarts |
| 5 | **Max standalone** (outside Teams) | Max as its own app, not only inside Teams | Karthi's long-term idea; not planned |

## Extension catalogue (research, 4 Dec 2026: the market 2025-26 + Max's own plans)
Name, one line, **cheap** (reuses Max's parts) or **big** (a new system). Sources: market research (vendor pages,
many in preview) and our own docs (`02-use-cases.md`, step docs, research files).

**Max takes the first step (proactive)**
- Next-step suggestions: "Email Northwind the new date?", one click (cheap)
- My day: a morning note of what needs you, mentions while away (cheap)
- Plan risk radar: warns the owner early about slipping or blocked tasks (cheap)
- Contradiction alert: a new post clashes with a logged decision, "Update it?" (cheap)
- Promise watch ("Did we tell them?" on its own): flags promises to customers with no follow-up (cheap)
- Number watch: "tell me if the 32 GB price moves more than 5%" (cheap)
- Knowledge gardener: finds stale files and repeated unanswered questions, asks an owner (cheap)
- Team rules: "when X happens, do Y", with approvals (big)

**Meetings**
- Max Meeting: joins calls, hears, answers by voice, same loop (big)
- Facilitator: agenda, timekeeping, live decisions (big, after Max Meeting)
- Follow-up email after a meeting, notes templates per meeting type (cheap)
- Manager 1:1 prep and customer brief before outside meetings (cheap)
- Live interpreter in calls (big)

**People and roles**
- Expert finder: "who knows X?" from real work (cheap)
- New-joiner catch-up / onboarding buddy: who's who, current decisions, open plans (cheap)
- Handover pack: everything someone owns when they leave or go on leave (cheap)
- Away cover: approvals go to a deputy while the approver is away (cheap)
- Department packs: Procurement (quotes), Sales (accounts), Finance (variances), Quality (claims) (cheap)
- HR / IT helpdesk answers with sources (cheap with connectors)
- Max Personal: one Max per person, acts for you while you're away (big)

**Work across tools**
- Connectors (MCP): Jira, CRM, Confluence, Snowflake into answers (big)
- Ticket intake: chat requests become Jira / ServiceNow tickets (cheap with connectors)
- Max as an MCP server: team memory usable from other AI tools (big)
- Front door to other agents: "run this agent?", agent-to-agent hand-off (big)
- Email twin: copy Max on an email thread, he drafts and schedules (cheap)
- Cross-team asks: "ask Procurement for the GPU quote", Max tracks the reply and chases (cheap)

**Making things**
- Charts in answers, worked out by code (cheap)
- Document agent: decks, sheets, Word, PDF in house style (big)
- Deep research reports, web search (big)
- Supplier quote comparison table with a recommendation (cheap once charts exist)

**Trust, admin and platform**
- Full action log + undo last action (cheap)
- Editable limits dashboard, AI spend per team with caps (cheap)
- Model routing: easy asks to the cheapest model, hard ones to a stronger one (cheap)
- Own agent identity + IT registry listing (Agent 365) (big, needs the real tenant)
- Other languages (cheap)
- Slack, mobile, standalone versions (big)
- Store listing and credit-based pricing (big, business)

**Top 8 recommended** (value for a Teams AI teammate, cost):
1. Next-step suggestions (cheap) - turns a helper into a teammate; habit research says "offer at the moment of need"
2. Expert finder (cheap) - asked every day; Max already reads who said what
3. Plan risk radar (cheap) - reuses plans and chases; warns before work slips
4. Promise watch / contradiction alert (cheap) - Max's own idea, no competitor does it
5. New-joiner catch-up + handover pack (cheap) - clear, measurable value
6. Connectors (big) - most work lives outside Teams; answers stay limited without it
7. Max Meeting (big) - meetings are the heart of Teams; the voice server exists
8. Action log + IT registry listing (mixed) - IT will ask for it before approving any agent

**Watch-out:** Microsoft now bundles Facilitator, Project Manager and channel agents with Copilot. Max should win on
privacy and forgetting, low and visible cost, and a swappable model, not by copying their features.

## Add-ons that competitors have and Max doesn't (Karthi, 7 Dec 2026: "make a note of the add-ons alone")
Notes only, not planned. From the competitor check (`../research/competitors-meetings.md`, `competitors-workspace.md`).

| # | Add-on | Who has it | Note |
|---|---|---|---|
| A1 | **Write Word / PowerPoint / Excel files** (a report, a deck, a sheet from the chat) | Microsoft Cowork, ChatGPT, Claude | Maybe later |
| A2 | **Many app connections** (Jira, CRM, Slack, ...) | Glean, Viktor, Zapier | Same as "Connectors" above |
| A3 | **Live agenda in the meeting**: timers, over-time warning, book a follow-up | Microsoft Facilitator | Later |
| A4 | **Remembers personal preferences** (how each person likes answers) | Zoom, ChatGPT | Later |
| A5 | Live translation in calls, video recaps | Microsoft (Interpreter, Recap) | Skip: Teams already does it |
