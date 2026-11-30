# Step 4 plan: Max reads everything and keeps up to date

**Status: DONE (30 Nov 2026).** Plan approved by Karthi 30 Nov (4a then 4b, Docling). Branch: `step-4`. Build plan: `12-build-plan.md`.
Design (agreed): `07-rag.md` Parts 1-6 + Decisions 1-2 (how much history, staying up to date, proving it's correct,
reading files, pieces, search). Order agreed 30 Nov: reading first (Step 4), the agent loop next (Step 5).

## Goal
Max builds his own copy of the team's knowledge, **only through the Microsoft contracts** (Graph for messages and
files, change notifications for news), exactly as he will in real Teams. He reads every message and all 40 files
(text, tables, slides, scans, charts), cuts them into labelled pieces, and makes them searchable. A new post or edit
is searchable within 30 s. A **search page** shows what Max finds and where. Max doesn't answer questions yet (Step 5).

## Two parts, each finished and tested before the next
| Part | What | Where |
|---|---|---|
| **4a Reading + search** | Fake **Microsoft Graph** in the simulator (teams, channels, messages + replies, chats, channel files + versions, members); Max's Graph client (one switch: simulator or real Microsoft); first read of the 30-day window; **file reading** (Docling + fast readers, **OCR** for scans, **AI vision** for charts, switch ON); **pieces** with labels (where, who, when, **who may see it**); **keyword search** + **meaning search** (embeddings behind one `embed()`), merged; **search page** | `teams_sim/cloud/graph.py`, `max/graph/`, `max/knowledge/` (read, extract, pieces, search), `max/store/` |
| **4b Staying up to date + proof** | Change notifications from the simulator → inbox → one worker (dedupe, order, deletes first) → fetch latest → update only that item; catch-up on start; **nightly compare** (time is a setting); self-check; echo test; **health view** (one line per chat) | `teams_sim/cloud/notify.py`, `max/knowledge/sync.py` |

## How we check it (tests first)
- **Search test on every `run.py test` (free):** for each of the 116 planted facts, is the right piece (labelled place)
  in the **top 8**? Target ≥ 90% (07-rag). Privacy: Rachitaa's searches never return Budget-channel pieces
  (canary sweep over all facts × all people). Deleted text never found; edited text only in its new form.
- **Reading tests:** every file kind gives text with its exact place (sheet + cell rows, slide, page); the scanned NDA
  and delivery note read correctly by OCR; chart values read by AI vision (checked against the drawn values).
- **Staying up to date (4b):** a new post, an edit, a delete and a new file version in the simulator are searchable
  (or gone) within 30 s; the nightly compare finds a planted difference and fixes it.
- **End to end + browser:** start → Max reads the world → search page as each person → results with sources.
- **Review** by a separate reviewer, fixes + tests, docs.

## Cost and setup (all are settings)
- AI vision for charts: ~12 pictures, ~$0.001 each. Embeddings for ~3,000 pieces: about $0.01 once.
- New libraries: Docling (large: brings its own models), RapidOCR (OCR model files ship with Max).

## Questions for Karthi
1. OK with this plan and the two parts (4a, then 4b)?
2. OK to install Docling (big download, the agreed "best tool")?

## Results (30 Nov 2026)
Pictures: `pictures/ui-19-step4-search-praga.png`, `ui-19-step4-search-chart.png` (a chart answered by AI vision),
`ui-19-step4-search-private.png` (Rachitaa: nothing from the Budget channel).

| Measure | Result |
|---|---|
| Right piece in the top 8, planted facts (live, meaning search on, strict scorer: right place AND says the fact) | **93%** (95/102; target 90%). Misses: 3 "same meaning, other words", 3 chart values, 1 exact (the AI re-rank in Step 5 is for those) |
| Same, keyword search only (free, on every `run.py test`; no AI vision, quick readers) | 72% (guard: >= 70%) |
| Deleted / older than the window | correctly never found (6/6); no private piece ever reaches a non-member |
| First full read of the world (this laptop, AI on) | ~2.5 min the first time (Docling, OCR, vision, summaries, vectors); a catch-up later ~10 s (cached) |
| A new post searchable after | **1.2 s** (target 30 s); a catch-up after "missed" ~10 s |
| Cost of the first read | about $0.05-0.10 once (vision ~12 pictures, 37 summaries, ~580 vectors); then only new pieces |

| Part | Where |
|---|---|
| Fake Microsoft Graph + change notes (subscriptions, validation handshake, id-only notes, "missed") | `teams_sim/cloud/graph.py`, `notify.py` |
| Max's Graph client (paging, Retry-After) + sign-in (MSAL in real Teams) | `max/graph/` |
| Reading: catch-up read within the window, files with all versions, what vanished from Teams leaves Max | `max/knowledge/read.py` |
| Files: Docling (Word, PDF, tables, OCR), exact Excel/PowerPoint readers, AI vision for pictures; models stored once in `data/models` (`run.py models`), never fetched while running | `max/knowledge/extract.py` |
| Pieces (threads, chat conversations, file sections), incremental refresh, one AI summary per file, vectors | `pieces.py`, `index.py` |
| Search: privacy filter first, keyword (numbers written one way) + meaning, merged; weak meaning-only matches dropped (`min_meaning_similarity`, a setting) | `search.py` |
| Staying up to date: inbox, one worker (duplicates, deletes first, only touched items), subscriptions + renewal, echo test, nightly compare; no polling | `sync.py`, `service.py` |
| Search page: Max app → Knowledge (search as the person you play; what Max has read) | `teams_sim/web/src/KnowledgeTab.tsx` |

**Settings added** (`limits.toml` [knowledge]): `chat_gap_min`, `ai_vision`, `meaning_search`, `min_meaning_similarity`,
`nightly_check_at`, `echo_wait_s`. Teams settings: `GRAPH_URL`, `NOTIFY_URL`, `TEAM_TIMEZONE`; AI: `LLM_EMBED_MODEL`.

**Bugs found while building (each has a test, except the loader version: checked by a restart):** Docling hung asking huggingface.co about models it already had
(now offline models in Max's folder); gemini-embedding-2 returns ONE vector for a plain list of texts (each text is
now its own content); a rebuilt Teams world left 612 stale messages in Max's copy (catch-up now removes what Teams no
longer lists); the simulator kept an old world after its loader changed (the world version now covers the loader);
meaning search returned 8 weak pieces for nonsense (minimum similarity, measured: right >= 0.64, nonsense <= 0.55);
Max's status showed private place names to everyone (now filtered per person).

**Review (fresh reviewer, 30 Nov):** privacy held (all 116 questions x 4 people, top 40, plus search-syntax tricks:
nothing from a place the person isn't in). Fixed, each with a test: Max's own message caused a false "notes broken"
alarm and a full catch-up every time (its note arrived before Max knew the id); one failing note blocked all later
notes (now each note on its own, 3 tries, then left to the catch-up); a note for a message Max never had could crash
the index; a note worked off during a catch-up could be marked "vanished" (the worker now waits for the catch-up); a
live reply to a thread older than the window was never indexed (Max now reads that thread); an AI vision error marked
a file "failed" forever (now OCR for now + "will try again"); search failed when meaning search failed (now keywords
only); a new chat got no change notes until restart (now after every catch-up); one new chat line re-embedded the whole
chat (vectors of unchanged pieces are kept); files in channel sub-folders were skipped; big files: new settings
`max_file_mb`, `max_pictures_per_file`; slow file reading no longer blocks Max's replies; the privacy sweep is now a
test. The search-quality scorer was too kind (a file hit counted on location alone): it now also checks the piece
says the fact.

**Known gaps (real tenant, before going live):**
| Gap | Plan |
|---|---|
| Who may see a private place is refreshed by catch-ups only (start, "missed", nightly). A removed member keeps search access until then | Step 5: a live member check before any private answer (07-rag); member change notes with the real tenant |
| App-only `GET /teams` lists every team in the company, not only those Max was added to | Real tenant: list teams where Max is installed (`installedApps`) |
| `getAllMessages` / chat subscriptions need Microsoft's protected-API approval and the metered-API setup | Ask the IT admin with the one-time install |
| Chats: app-only reading uses `/users/{id}/chats` + per-chat permission (the simulator offers `/chats`) | Real tenant |
| `reauthorizationRequired` only triggers a catch-up (no `/reauthorize` call yet) | Real tenant |
| A catch-up re-reads the whole window (no delta yet); fine at night, heavy if it happens often | Channel-message delta with the real tenant |
| File change notes (drive subscriptions + delta) | With file uploads |
| Alerts to the team lead / developer when something needs attention | Max's proactive messages (Step 5+); the health view moves to Setup (Step 10) |
