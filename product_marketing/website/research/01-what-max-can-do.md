# Research 1: what Max is and everything it can do (our own files)

**7 Dec 2026.** Read-only research of the Max repo (handover notes, plans 01-15, step results, research). Used to decide the
website content. **Status words:** Available = built and tested (step) · Coming = designed, not built · Later = R2.

## Pitch (the project's own words)
Max is a semi-autonomous AI teammate for Microsoft Teams. It knows what the team posted and shared, answers with
sources, keeps plans moving, chases owners politely and does office work in your name. It acts alone only inside
clear limits and asks before anything leaves the conversation (`docs/plans/03-requirements.md` §1). "A teammate,
clearly an AI: friendly and flexible in chat, precise when working" (`08-personality.md`). Works for everyone in the
channel, no per-user AI licence; only shares what everyone in the conversation may see; low, visible cost;
swappable AI model (`r2-ideas.md`).

## Capability families
| Family | Capability | Status | Existing pictures (`docs/plans/pictures/`) |
|---|---|---|---|
| **Answers with sources** | Ask in a channel, group chat or 1:1; answer first, then [1][2] sources that open the exact message, rows or slide | Available (S5) | ui-20-step5-*, ui-15-maxchat-3a/3b |
| | Live status lines ("Reading Parts prices.xlsx…") + Stop | Available (S2/S5) | ui-15-maxchat-2a/2b/2c |
| | Numbers worked out by code, never guessed | Available (S5) | ui-15-maxchat-3b |
| | Reads Word, PDF, scans (OCR), Excel, PowerPoint, charts | Available (S4) | ui-18-step3-files-*, ui-19-step4-search-chart |
| | Up to date: a new post is searchable in ~1 s | Available (S4) | — |
| | Honest "not sure"; never hints that private data exists | Available (S5) | — |
| | 👍/👎 with a reason | Available (S5) | ui-20-step5-feedback-*, ui-15-maxchat-4a/4b |
| | Follow-ups without @Max; stays quiet when people talk to each other | Available (S6) | — |
| | "Catch me up", "did we tell them?" | Available (S5/S7) | — |
| **Memory you control** | Thread summaries | Available (S7) | — |
| | People facts with date + source ("Praga handles GPU quotes"), newest wins | Available (S7) | ui-13-cards-memory |
| | "What do you know about me?" → Correct / Delete | Available (S7) | cards-5-memory |
| | Lessons from 👎, the team lead accepts | Available (S7) | ui-13-cards-memory |
| | Forgetting: deleted messages gone everywhere, leavers after 30 days, work-only memory | Available (S7) | memory-stories-preview |
| **Keeps work moving** | Reminders (once / repeating) with Later | Available (S8) | — |
| | Decisions log with sources ("Log it?") | Available (S8) | — |
| | "Make a plan from this chat" → one approval → living plan card | Available (S8) | ui-13-cards-plan, ui-16-moments-celebrate |
| | Plans tab (List; Board/Timeline are mock-ups only) | Available (S8, List) | ui-4-plans* |
| | Kind private chases; "Stop these" | Available (S8) | ui-13-cards-plan |
| | Weekly digest, Monday 9:00 | Available (S8) | — |
| **Email & calendar** | Email in your name: the card is the email, only you approve, inside the company | Available (S9) | ui-15-maxchat-5a/5c (check wording), ui-13-cards-run |
| | 3 free times → book / move / cancel | Available (S9) | ui-5-calendar |
| | Meeting brief 15 min before, with countdown | Available (S9) | cards-3-meeting |
| **In the meeting** | Joins the call, answers by voice when called, full answer in the meeting chat | Coming (Step 12 plan) | meetings-*, max-talking-ring, avatar-4-meeting-dark |
| | "Note that…", "What did I miss?", Pause, summary + Save decisions; audio never kept | Coming | — |
| **You stay in control** | Levels: read alone · write in its own thread · approval first · never list | Available (S5/S6) | — |
| | Approval cards Approve / Edit / Deny; first click wins; 24 h expiry | Available (S6) | ui-22-step6-* |
| | Stop any task; "Continue?" card instead of a silent stop | Available (S6) | ui-22-step6-*, cards-2-run |
| | Privacy filter: only what everyone in the conversation may see (late joiners too) | Available (S5/S11) | — |
| | Hidden-instruction guard; every run logged | Available | — |
| **For team leads & IT** | Install once by IT | Design rule | — |
| | 6-screen setup: places, approvers, hours, limits, emoji, review + change log | Available (S10) | step10-1…6, step10-owner-view |
| | Daily cost cap, usage dashboard, every limit a setting | Available (S0/S1) | — (Max-app Costs/Health tabs are mock-ups) |
| | Swappable AI model | Available (design rule) | — |

## Numbers we can honestly claim (Step 11 final round, `docs/plans/step-11.md`)
| Claim | Number |
|---|---|
| Answer test set | 255 questions from a 45-day team history (~1,280 messages, 40 files) |
| Answers right / numbers exact / honest "not sure" | 97.2% / 100% / 97.5% |
| Private-data leaks | 0 in every set |
| Stays quiet when not asked | 100% (60-message set) |
| Speed | first sign p95 1.7 s; answer p50 6.1 s, p95 10.9 s |
| Cost per question | $0.0037 |
| Tests | 1,401 unit + 42 browser, 3 full runs in a row |
Caveats: tested in a **simulated** Teams; judge marks were checked by an AI reviewer, not a human.

## Character
Orange cloud, `#F7630C`, white pill eyes, "D" mouth, blush; 16 moods (idle, listening, thinking, speaking, happy,
celebrate, sorry…); reduced-motion mode. Reusable React parts: `teams_sim/web/src/avatar/MaxCharacter.tsx`,
`MaxMoment.tsx`, `cards.ts` + `RenderedCard.tsx`. Tone: answer first, plain words, honest, light humour only in casual chat.

## Do not say
- Keep screens neutral: crop time zones and currencies from screens ("your team's time zone").
- No "demo" / "prototype" framing.
- Never show Coming features as done (meeting voice, own mailbox, outside email, web research, connectors,
  documents, charts, Health/Costs tabs).
- Old pictures `ui-15-maxchat-5b-card-done`, `ui-6-mail` say "from Max's mailbox": outdated, don't use.
- "Tested in a simulated Teams" until a real tenant; no certification claims; no human-verified claims.
- Sample company name "Thirdwave": ask Karthi before showing it publicly.
- Gemini is not the brand (model is swappable).

## Competitors (from `docs/research/competitors-*.md`)
Microsoft Copilot / Teams agents (Channel Agent, Facilitator), Glean, Rovo, Notion AI, Dust, Lindy, Otter, Fireflies,
Read.ai, Granola and others. Max's edge: closes the loop (private chases, owners confirm), decisions log with
sources, a clear never-list, audience-safe answers, one teammate across posts/files/plans/reminders, no per-user
licence, predictable cost.
