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
