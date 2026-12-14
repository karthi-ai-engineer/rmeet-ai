# Product

<!-- impeccable:product-schema 1 -->

Scope: the **Max marketing website** (`product_marketing/website/`). Max itself lives in `max/` at the repo root.

## Platform

web

## Stack
Astro (static pages) + React islands only for the animated parts + Motion (motion.dev). Plain CSS with design tokens
(Tailwind allowed for borrowed blocks). Free MIT blocks may be borrowed and fully restyled: Magic UI,
motion-primitives, Tailark (see `research/04-templates-and-components.md`). Hosting: decided later; the site must
build to plain static files that run anywhere. (Karthi, 7 Dec 2026)

## Users
- **People inside the company**: management deciding whether to roll Max out, and the teams who will work with Max.
- **External buyers**: team leads and IT people who must trust an AI that acts inside Microsoft Teams.
Their job on the site: understand in seconds what Max is, see it work, and trust that it is safe and under control.

## Product Purpose
Max is a semi-autonomous AI teammate inside Microsoft Teams. It knows what the team posted and shared, answers with
sources, keeps plans moving, chases owners kindly, writes emails and books meetings in your name after you approve,
and (coming) joins meetings and answers by voice when called. The website makes Max understood, wanted and trusted.

## Positioning
One teammate for the whole channel (no per-user AI licence) that closes the loop: answers with clickable sources,
remembers decisions with their source, follows up privately, and asks before anything leaves the conversation.
Wins on privacy and forgetting, low and visible cost, and a swappable AI model.

## Operating Context
Max lives in Microsoft Teams channels, group chats, 1:1 chats and meetings. The IT admin installs it once. Today it
runs against a simulated Teams (real Microsoft contracts); a real tenant comes later.

## Capabilities and Constraints
- Full inventory with status: `research/01-what-max-can-do.md`. Families: In the meeting (Coming), Answers with
  sources, Memory you control, Keeps work moving, Email & calendar, You stay in control, For team leads & IT.
- **Max in meetings (voice) is not built yet**: always labelled "Coming", shown only with real recordings, never faked.
- Never show other unbuilt features as done (own mailbox, outside email, web research, connectors, documents, charts).
- Every limit and price is a setting; the AI model is swappable, so the site never brands a specific AI provider.

## Brand Commitments
- Name: **Max**. Character: an orange cloud (`#F7630C`), white pill eyes, "D" mouth, blush, 16 moods
  (`docs/plans/14-avatar.md`, React parts in `teams_sim/web/src/avatar/`).
- Voice: the site talks **about** Max; Max's own voice appears only inside chat and meeting demos (Karthi, 7 Dec).
  Answer first, plain words, honest, friendly; light humour only in casual moments.
- Karthi's wish (7 Dec): **colourful, very attractive, and very professional**.
- Keep screens neutral: crop time zones and currencies from screens ("your team's time zone").
- No "demo" or "prototype" framing: Max is a real product; R1 is the first release.

## Evidence on Hand
- Step 11 real-AI results (`docs/plans/step-11.md`): 255-question test set; answers right 97.2%; numbers exact 100%;
  honest "not sure" 97.5%; 0 private-data leaks; stays quiet when not asked 100%; ~$0.0037 per question; answer p50
  6.1 s. Always with the caveat "tested in a simulated Teams".
- Screens and animations: `docs/plans/pictures/` (some outdated: `ui-15-maxchat-5b-card-done`, `ui-6-mail`), live
  simulator views (`?view=meeting`, `?view=avatar`, `?view=cards`).
- **No customers, testimonials, logos, certifications or pricing exist.** Never invent them.
- Demo data on the website uses an **invented neutral sample company**, not the simulator's company name (Karthi, 7 Dec).

## Product Principles
1. Show, don't claim: every capability is shown working in a real Teams-like frame.
2. Honest by default: labels for Coming, real numbers with their caveat, nothing invented.
3. Control is part of the pitch: approvals, Stop, privacy and forgetting are features, not footnotes.
4. A teammate, clearly an AI: warm character, professional substance.

## Accessibility & Inclusion
WCAG 2.2 AA. Respect reduced motion (still poses, no autoplay movement); anything moving longer than 5 s gets a
pause control; text contrast AA on every colour.
