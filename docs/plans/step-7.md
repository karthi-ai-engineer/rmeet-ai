# Step 7 plan: Max remembers

**Status: DONE (2 Dec 2026).** Branch: `step-7` (on `step-6`). Build plan:
`12-build-plan.md`.
Design (agreed 25-26 Nov): `06-memory.md` (all 6 parts), `09-cards.md` Part 5 (the "what Max knows" + lesson cards).
Research checked 1 Dec 2026: `docs/research/memory-build-2026.md`, `memory-lessons-teams-2026.md` (the design holds up;
the changes below come from there).

## Goal
Max remembers **work** the way a good teammate does, and people stay in control of it: long chats don't lose their
thread, Max knows who handles what (with date + source, newest wins), he learns from people's corrections, and anyone
can ask "what do you know about me?" and correct or delete it. Nothing personal is kept; nothing leaks between places.

## Two parts, each finished and tested before the next
| Part | What | Where |
|---|---|---|
| **7a Thread memory + working memory** | **Rolling summary** for each thread / chat where Max is active: fixed sections (Topic · Decisions · Open questions · Action items · Key facts), every line with its source message ids; the AI only proposes add / update / close (code rejects unknown ids); updated in the background every ~50 new messages (a setting), rebuilt fresh every 20 updates and compared (the drift check); a deleted message removes its lines with no AI call. Max then sees: the summary + the last ~20 messages + search. **"What do you remember about this thread?"** card with corrections. **Compaction inside a run** (`runner.py`, own small processor, any provider): over 40k tokens old tool results become one-line stubs (last 3 kept); over 120k a summary of old steps; over 200k the Continue card; all settings. **Team labels** in the 1:1 chat when an answer uses more than one team | `max/memory/threads.py`, `max/agent/compact.py` (hooked into `runner.py`), `max/store/` |
| **7b People facts, lessons, forgetting** | **Facts about people** (work only: handles / owns, expertise, preferences, commitments) learned nightly; the AI proposes `new` / `same as` / `replaces` with a word-for-word quote; **code decides**: the quote must be in a real human message about a person on the roster, code sets who said it and when, closes an old fact only when it explicitly changed, never overwrites; both time axes kept. A small **people card** (people in this conversation) in every request, cited as a source when it shapes an answer. **"What do you know about me?"** card: work facts with date + source, Correct / Delete, "Delete everything about me". **Lessons** from 👎 with a reason: one more question in the 👎 form ("Should Max do this differently next time?"); one cheap AI step sorts the reason (lesson / fact / source wrong / one-off); the **New lesson** card goes to the team lead (Accept / Edit / Reject, similar lessons shown); at most 3 relevant lessons per run (team + task + text match), max 30 per team (a setting); each accepted lesson becomes a test. **Forgetting**: deleted messages, "forget this", deleted facts leave a marker so nothing is re-learned and every copy goes (search, summaries, facts, vectors); a person who left the team: personal memory deleted after 30 days (Teams' member-removed event + a nightly check); run cards kept 60 days, one-off facts 180 days | `max/memory/facts.py`, `lessons.py`, `forget.py`, `max/teams/` |

## How we check it (tests first)
- **Free, on every `run.py test`:** every code guard (quote not found, Max's own message, unknown person, deleted
  marker, closing only on an explicit change, summary ops with unknown ids, deletes reaching every copy, privacy of
  facts per place, lesson caps, compaction stubs).
- **Memory test** (`run.py memory-quality`, real model, on demand): ~40 scripted scenarios planted in the simulated
  world (a fact that changes later, one deleted, a private 1:1 fact, personal small talk, the piano recital that must
  not be kept, a 👎 with a reason). Scored by code, each run 3 times, worst counts. **Targets** (settings): facts
  correct ≥ 90%, found ≥ 80%, changes handled ≥ 90%, summary items kept ≥ 95%; **zero** leaks, zero personal facts
  stored, zero deleted facts re-learned, zero facts from Max's own messages.
- **End to end + browser:** a long chat keeps its decisions after 100+ messages; "what do you know about me?" → correct
  and delete a fact; a 👎 with a reason → the team lead accepts the lesson → the next run follows it.
- **Review** by a separate reviewer, fixes + tests, docs.

## Cost (all settings)
Summaries ~$0.0005 per update; nightly facts ~$0.01-0.05 per day for the simulated team; lesson sorting ~$0.0002 per 👎.

## Questions for Karthi
1. OK with the plan and the order (7a, then 7b)?
2. **Privacy, two improvements from the research:** (a) a fact may be used in a place if at least **one** of its
   sources is visible to everyone there (instead of "as private as its most private source", which makes a public
   fact private forever once it is said in a 1:1); (b) a change heard in a private place never closes a public fact
   (so "Ken is leaving" said in a 1:1 never shows in a channel). OK?
3. **"Working in ▾" menu in the 1:1 chat:** Glean removed its picker in Dec 2025 for "just ask". Proposal: no menu in
   R1; Max picks the team from the question, says which team(s) he used, and "only Planning" works by typing. OK to
   drop the menu (it was agreed earlier)?
4. A person deletes a fact and later it is said again in public: may Max learn it again? Proposal: **only if the person
   says it themselves**. And a per-person switch **"learn facts about me: on / off"** (default on), like every major
   product has?

## Karthi's answers (1 Dec 2026)
1. Plan and order: yes. 2. Both privacy improvements: yes (a fact is usable where at least one of its sources is
visible to everyone; a change heard privately never closes a public fact). 3. No "Working in ▾" menu in R1 (Max picks
the team, says which he used, "only Planning" works by typing); the menu stays a possible later addition. 4. A deleted
fact is learned again only if the person says it themselves; a per-person "learn facts about me" switch, **on** by default.

## Moved to later (Karthi, 2 Dec 2026)
Three parts of the agreed design (`06-memory.md`) are not in Step 7:
| Part | Moves to | Why |
|---|---|---|
| **Notepad** for long tasks (plan + findings kept through compaction) | Step 8 (plans and long tasks) | Its natural home: Step 8 builds plans and long-running work |
| **"OK to share"** button (a 1:1-only fact made usable in channels) | Step 10 (setup page) | Rarely needed; facts said in public are already usable there |
| **Who may correct / delete facts** as a setting (today: only the person) | Step 10 (setup page) | A team-lead setting belongs with the other settings |

## Memory test contract (Step 7b; simulator only)
Max's routes for the memory test (`tests/memory_quality.py`), in `max/sim_routes.py`. They exist only when `TEAMS_MODE=sim`, on Max's own
address (`http://127.0.0.1:<bot port>`). Ids are AAD ids; place keys are Max's (`channel:<team id>/<channel id>`,
`chat:<chat id>`); a thread memory key is `<place key>#<root message id>` (channel thread) or `<place key>` (chat).

| Route | Body / query | Answer |
|---|---|---|
| `POST /memory/learn` | all optional: `{"places": [place keys], "threads": [thread keys], "housekeeping": true}`; test only: `"fresh": true` (start from an empty memory), `"left": [{"user", "name", "days_ago"}]` (a leave moved back in time) | `{"messages", "proposed", "added", "confirmed", "closed", "rejected": {reason: count}, "threads"?: {key: update result}, "housekeeping"?: {...}, "seconds", "cost_usd"}` |
| `GET /memory/facts` | `?user=<aad>&place=<place key>` (no place: the person's own view) `&everything=true` (also closed / deleted, with all sources) | `{"facts": [fact], "all"?: [fact]}` |
| `GET /memory/thread` | `?key=<thread key>` | `{"key", "items": [{id, section, text, sources, state, at}], "text", "drift", "updates", "seen"}`; 404 if none |
| `POST /memory/forget` | `{"user": aad, "what": "message", "place": place key, "message": id}` / `{"user", "what": "fact", "fact": id}` / `{"user", "what": "everything"}` | `{"forgotten": ...}`; 403 if not their fact |

A fact: `{"id", "person", "kind": handles|owns|expertise|preference|commitment, "subject", "value", "confidence":
high|medium|low, "status": active|closed|deleted, "valid_from", "valid_until", "one_off", "sources": [{"place",
"message", "quote", "said_by", "said_at"}]}`. Only the sources usable in that place are listed (privacy per evidence).

Refusal reasons in `rejected` (the code guards): `unknown message`, `not a person's message`, `quote not in the
message`, `unknown kind`, `not on the roster`, `empty`, `personal`, `forgotten message`, `switched off`,
`deleted fact`. Learning reads each place from where it stopped last time (`memory_state`); a message is read once.

## Results (2 Dec 2026)
- **Memory test with the real AI** (`run.py memory-quality`, 3 runs, the worst counts):

  | Measure | Runs 1 / 2 / 3 | Target |
  |---|---|---|
  | Facts correct | 100 / 100 / 100% | 90% |
  | Facts found | 100 / 100 / 100% | 80% |
  | Changes handled (newest wins) | 100% | 90% |
  | Summary items kept | 88 / 100 / 100% | 95% (one known gap, below) |
  | "I don't know" where nothing is known | 100% | 90% |
  | Leaks, personal facts stored, deleted facts re-learned, facts from Max's own messages | 0 | 0 |
  | Forgetting steps, lessons | 100% | 100% |

  The first run (1 Dec) scored 40-77% on changes, found and "I don't know"; real causes were fixed (see Review).
- **Unit** ~705 tests pass. **End to end** 30 tests: 28 passed in a busy parallel run; the 2 others pass on their own
  (timing under load, same code).
- **Browser check** (screenshots): "What do you know about me?" answers in two lines to "you" with the card
  (Correct / Delete / Delete everything); "What do you remember about this chat?" shows the cited summary card with
  Remove; the 👎 dialog asks "Should Max do this differently next time?"; lesson cards reach the team lead's 1:1 chat.
- Cost of all Step 7 testing with the real AI: about $2 from the weekly test budget.

## Review
- **Review 1** (1 Dec): 20 findings, all fixed (e.g. a 1:1 wording reaching a channel through a public mention,
  "forget this" on a thread's first post, the leaver rule never firing).
- **Memory test tuning** (1 Dec): real causes fixed, e.g. Max cited his own old wrong answer (his own messages left
  search), a handover gave the duty back, a tip about someone else was stored as the speaker's preference, questions
  stored as facts, the lesson card sent to the wrong Teams address.
- **Final reviews** (2 Dec, 3 reviewers: privacy, correctness, simplicity), 52 points, all fixed with tests except
  the gaps below. The two serious ones: an unknown audience (a new group chat) saw every fact; a private channel's
  lesson card went to team owners outside the channel. Code tidied: simulator-only routes in `max/sim_routes.py`,
  memory cards in `max/agent/memory_cards.py`, SQL in `store/`.

## Known gaps
- **Reversed decisions in summaries:** the AI sometimes leaves out a decision that was changed (S04; about 3 of 10
  runs). Watch it; a stronger model or a code check may be needed later.
- **"About the speaker" guard:** a fact about the speaker must say I / me / my or name them, so ownership said
  without "I" ("Handling the GPU vendors this quarter") is not learned. Short status lines are rightly skipped.
- **Group chats:** people added later without the chat history still see facts and the summary from before
  they joined (Teams' "visible history" is not used yet).
- **Accepted lessons are not yet run as tests** by the quality scripts (`lessons.regression_cases` exists).
- **Real tenant checks:** opening the 1:1 chat may need the person's `29:` id; an edited answer may lose 👍/👎 in
  real Teams (then post it as a new message).
- Moved to later on purpose: the notepad (Step 8), "OK to share" and the who-may-correct setting (Step 10).
