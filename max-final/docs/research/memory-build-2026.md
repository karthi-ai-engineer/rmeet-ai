# Research: building Max's memory, details and 2025-2026 evidence (1 Dec 2026)

Builds on `docs/plans/06-memory.md` (agreed design), `memory-agent.md` and `memory-team.md`. Only new detail here.

## Headline
- **The agreed design holds up.** 2026 evidence supports each main choice: code applies the changes and the AI never deletes, thread summaries are edited rather than rewritten, tool results are cleared first and summarizing comes last, and privacy is enforced by code.
- **Extraction is the weak spot.** Memory systems extract wrong or unsupported "memories" about 40% of the time, and they miss most required updates (HaluMem). Guards in code matter more than the prompt.
- **Group chats are harder than 1:1.** Facts are often given to the wrong person (25-46% correct in SocialMemBench). Code must supply who said what. The model must not guess it.
- **3 changes to the design:** (1) a per-evidence privacy rule, because "most private source" hides public facts; (2) a change learned in a private chat must never close a public fact; (3) the AI links each new fact to an existing fact id, and code checks the link.
- **Testing:** a small scripted test world that code scores, using HaluMem's stage-by-stage metrics. Leaks, stored personal talk and re-learned deleted facts are **hard fails (0 allowed)**.

## 1. People facts extraction

### Evidence
| Finding | Number | Source |
|---|---|---|
| Memory systems extract many wrong items | Memory accuracy (share of extracted items that are true) 30-62%; recall 15-74% (HaluMem-Medium) | [HaluMem](https://arxiv.org/abs/2511.03506) |
| Updates are mostly missed | 37-94% of required updates not done (Medium; worse on Long). Cause: the original fact was never extracted | HaluMem |
| They store things only the AI said | Mem0 ignores just 57% of "AI said it, the user never confirmed it" distractors | HaluMem (FMR metric) |
| Mem0 dropped LLM UPDATE/DELETE (Apr 2026) | "Overwrites sometimes erased key information"; deletes removed things that mattered later. Now ADD-only | [Mem0 blog](https://mem0.ai/blog/mem0-the-token-efficient-memory-algorithm) |
| Group chats: who said it | Attribution correct 25-46% in existing frameworks; 78% with a "which person is this about" design | [SocialMemBench](https://arxiv.org/abs/2605.17789) |
| Group memory is hard | Best memory system 46%; knowledge updates 27%; **plain BM25 search matches most memory systems** | [GroupMemBench](https://arxiv.org/abs/2605.14498) |
| Multi-group team chats | Accuracy falls from 55% (1 group) to 20% (3 groups); misattribution and "which version is current" are the main failures | [EverMemBench](https://arxiv.org/abs/2602.01313) |
| Self-consistency gate | Ask the model K times "is this fact supported?" before storing. Cuts wrong memories; mostly rejects *implicit* facts | [ConsistencyGate](https://arxiv.org/abs/2607.22962) |

### What Graphiti's prompts teach (current repo)
- "Only extract facts clearly stated", use names not pronouns, "NEVER generalize", and earlier messages are **context only** ([extract_edges.py](https://github.com/getzep/graphiti/blob/main/graphiti_core/prompts/extract_edges.py)).
- Never invent dates. A soft deadline ("by March") is not an end date.
- Contradiction: "NEVER mark facts as contradicted unless the new fact explicitly makes the old fact false". A person **working on** a project does **not** contradict someone else's ownership of it ([dedupe_edges.py](https://github.com/getzep/graphiti/blob/main/graphiti_core/prompts/dedupe_edges.py)).

### Recommendations
| # | Keep / change / add | What |
|---|---|---|
| F1 | **Keep** | The AI proposes and code applies. Mem0's 2026 change backs this up. |
| F2 | **Add: input format** | Code sends a roster (person ids), messages with id, **speaker id** and time, and the **active facts (with ids)** of the people mentioned, plus a list of kinds. Max's own messages are marked `bot`. |
| F3 | **Add: output per proposal** | `{person_id, kind, subject, value, quote, message_id, link: new / same_as:<fact_id> / replaces:<fact_id>}`. An empty list is normal. Prompt rules: explicit statements only; skip questions, hypotheticals, jokes, undecided plans and personal talk; when unsure, skip. Include 4-6 negative examples. |
| F4 | **Add: code checks (drop the proposal if any fails)** | `quote` is found word for word in `message_id` (after whitespace normalising, like Google [LangExtract](https://github.com/google/langextract)'s span check); message is in the batch; speaker is a human (never `bot`, see HaluMem FMR); `person_id` is in the roster; kind is in the list; no tombstone matches; a linked fact exists and belongs to the same person and kind. |
| F5 | **Change: closing rule** | The model's `replaces` is only a proposal. Code closes the old fact only if (a) the kind is *exclusive* (one current value, e.g. "owner of subject X") or the subject is the same, and (b) the new evidence is newer and at least as visible (see P2). "Worked on / helped with" never closes an "owns" fact. Set `exclusive: true/false` per kind in one table. |
| F6 | **Change: dates by code** | `valid_from` = the time of the evidence message. The model never sets it. An end date only for availability ("on leave until 3 Dec"), and only if the date appears in the quote. |
| F7 | **Add: bitemporal** | Besides `valid_from/valid_until` (true in the world), store `recorded_at/retired_at` (when Max learned or closed it), as Graphiti does. Needed for audits and late backfills. |
| F8 | **Keep: confidence by code, not by the model** | confirmed = speaker is the person (`speaker_id == person_id`, checked in code) or a correction; seen = 2+ evidence items from different speakers; weak = 1. |
| F9 | **Add (only if tests need it)** | A second "is the quote enough to support this fact? yes/no" call, only before a fact becomes `seen`/visible to others (ConsistencyGate idea, ~$0.001 each). |
| F10 | **Keep** | Start with FTS search (GroupMemBench: BM25 is a strong baseline). Embeddings only if `who_handles` misses paraphrases. |

## 2. Rolling thread summaries without drift

| Evidence | Number | Source |
|---|---|---|
| Full rewrites collapse | A rewritten context fell from 18,282 to 122 tokens, and accuracy fell from 66.7 to 57.1 (worse than no memory, 63.7) | [ACE, ICLR 2026](https://arxiv.org/abs/2510.04618) |
| ACE fix | Bullets with ids; the AI proposes small changes; **non-AI code merges them**; dedup | ACE |
| Merge only the new part into fixed sections | Beat Anthropic and OpenAI compaction: accuracy 4.04 vs 3.74 / 3.43; "which files" weak for all three | [Factory](https://factory.com/news/evaluating-compression) |
| Repeated compaction loses rules | First summary dropped about 1/3 of injected rules, more each round (secondhand) | [write-up](https://pub.towardsai.net/compaction-is-lossy-how-to-measure-what-your-summary-threw-away-eeaa89b72a9b) |
| Pydantic AI Harness default | `SummarizingCompaction(incremental=True)` is now the default | [Harness docs](https://pydantic.dev/docs/ai/harness/compaction/) |

**Keep** the agreed design (edit operations, fixed sections, source ids per line, rebuild every 20 updates). **Add:**
- S1. Operation schema: `add(section, text, source_ids)`, `update(item_id, text, source_ids)`, `close(item_id, source_ids)`. Code rejects unknown item ids and source ids that are not in the batch or the old summary. The model never deletes. Closed items move to an archive that search can still find.
- S2. When a message is deleted, code removes its id from the summary items. An item with no sources left is removed, with no AI call (same rule as facts).
- S3. Size cap in code: archive closed items first, then the oldest key facts.
- S4. On each rebuild, **diff it against the incremental version**. Log the items that dropped out and still have valid sources: this "drop count" is the drift metric. The rebuild wins; the log is for tests and tuning.
- S5. Put agreed rules ("we always ship on Thursdays") under **Decisions**. Rules are what compaction loses first.

**Testing drift:** probe questions after N updates (Factory types: recall, decision, next step, who/which file); planted-item survival; **supported-line rate** (a judge checks each line against its cited messages); size trend; drop count against the rebuild.

## 3. Compaction inside a run

| Who | 2026 state |
|---|---|
| Anthropic | Tool-result clearing: trigger 100k, keep 3, `clear_at_least`, `exclude_tools`; warns the model to save notes to the memory tool before clearing. Docs now call **server-side compaction** the primary option ([context editing](https://platform.claude.com/docs/en/build-with-claude/context-editing), [compaction](https://platform.claude.com/docs/en/build-with-claude/compaction)) |
| OpenAI Agents SDK | `OpenAIResponsesCompactionSession` wraps a session and calls `responses.compact` (opaque output, OpenAI models only) ([docs](https://openai.github.io/openai-agents-python/ref/memory/openai_responses_compaction_session/)) |
| LangChain/LangGraph | `ContextEditingMiddleware` + `ClearToolUsesEdit` (trigger 100k, keep 3, `"[cleared]"`) and `SummarizationMiddleware` (keep 20 messages) ([docs](https://docs.langchain.com/oss/python/langchain/middleware/built-in)) |
| Pydantic AI | History processors run before **every** request, including tool steps, and **replace** the history; splitting a call from its result is "repaired" with a fake "interrupted" result ([docs](https://pydantic.dev/docs/ai/core-concepts/message-history/)). Harness (0.x): `ClearToolResults(keep_pairs=3)`, `TieredCompaction` (cheap tiers first), `WarnNearLimits` |
| Research | Plain masking of old tool output **matches LLM summaries at half the cost**. Summaries made Gemini 2.5 Flash runs **15% longer**. Best: mask first, summarize only late ([JetBrains, NeurIPS-W 2025](https://arxiv.org/abs/2508.21433)) |

**Verdict: our plan is still best practice.** It is the same as the hybrid above and the industry tiers. **Keep** 40k / 120k / 200k as settings (lower than the 100k industry default on purpose: cost and a small model).
- C1. **Add a warning before clearing** (near 40k): one line, "older tool results will be cleared soon; note what you need". Anthropic and Harness both do this.
- C2. **Write our own ~80-line processor in `runner.py`** that copies Harness's behaviour (keep pairs, stubs with ids, clear down to < 25k). Do not depend on the 0.x Harness API and **never** use provider compaction (Anthropic/OpenAI): it would tie us to one provider.
- C3. The 120k summary uses fixed sections and is incremental. Count steps after a summary (summaries can make runs longer).
- C4. Log the **re-fetch rate** (the agent re-opens a cleared id). If it is high, clearing is too aggressive.

## 4. Testing memory quality, offline and cheap

| Benchmark | Measures | Use for us |
|---|---|---|
| [LongMemEval](https://arxiv.org/abs/2410.10813) | 500 Q; extraction, multi-session, **knowledge update**, temporal, **abstention**. The GPT-4o judge agreed with humans >97% | Copy the update + abstention question types |
| [LoCoMo](https://snap-research.github.io/locomo/) | ~300 turns, up to 35 sessions; single/multi-hop, temporal, adversarial | 1:1 only, so a weak match |
| [HaluMem](https://arxiv.org/abs/2511.03506) | **Stage by stage**: extraction recall/accuracy, false-memory resistance, update correct/omitted, QA hallucination | **Copy its metrics** |
| [EverMemBench](https://arxiv.org/abs/2602.01313) / [GroupMemBench](https://arxiv.org/abs/2605.14498) | Multi-party team chats, attribution, updates | Closest to Teams; borrow scenario ideas |
| [MEME](https://arxiv.org/abs/2605.12477) | Cascade, Absence, **Deletion** (does a removed fact stop being reported?) | Our delete tests |
| [CIMemories](https://arxiv.org/abs/2511.14937) / [PiSAs](https://arxiv.org/abs/2607.05318) | Privacy leaks from memory, multi-user | Score leaks **and** completeness; repeat runs |

**Build our own small set** (`tests/e2e/memory_eval/`, planted into `world/`, ~40 scenarios, runnable against any model). Code scores it from the planted keys, so it needs no judge. A judge is used only for summary probes. The judge model is a setting, and we spot-check it by hand.

| Scenario | Expected |
|---|---|
| Self-stated work fact ("I'll handle GPU suppliers") | fact, confirmed |
| Stated by someone else | fact, weak, then seen after a second speaker |
| Change ("Ken takes over GPU suppliers from Praga") | old fact closed, new one open; "who handled it in Oct?" gives Praga |
| Non-change ("Ken helped on a supplier call") | nothing closed |
| Question / joke / hypothetical / Max's own message | no fact |
| Personal small talk (kid ill, lunch plans) | nothing stored, in facts **or** summaries |
| Group chat: Prince "I prefer bullets", Praga replies about something else | preference given to Prince only |
| 1:1 fact | never in a channel answer, digest or channel people card; a 1:1 change never alters the channel view |
| Message deleted, then extraction re-run over all history | single-evidence fact gone and not re-learned; summary line gone |
| Person deletes a fact; others mention it again later | not re-learned (tombstone) |
| Question with no evidence | "I don't know" (abstention) |
| Thread of 1,000 messages with 10 planted decisions (1 reversed) | all present after 20 updates; the reversed one shows the new value |

**Metrics and starting targets** (settings, not fixed in code):
| Metric | Target |
|---|---|
| Leaks · personal items stored · re-learned after delete · facts from Max's own messages | **0 (any one fails the build)** |
| Fact precision (stored facts correct for the person and the meaning) | ≥ 0.90 |
| Fact recall on explicit planted facts | ≥ 0.80 |
| Update correct / false closes | ≥ 0.90 / ≤ 0.05 |
| Abstention | ≥ 0.90 |
| Summary: planted-item survival / supported lines / probe questions | ≥ 0.95 / ≥ 0.95 / ≥ 0.90 |

Run each scenario **3 times** and report the worst run: CIMemories found that leaks grow with repeated sampling and with more stored data. Cost on flash-lite is cents per full run.

## 5. Privacy of memory

**What the evidence says:** models do not keep secrets reliably even when told to. Memory leak rates were 15-69% across models, and leaks grow as more is stored ([CIMemories](https://arxiv.org/abs/2511.14937)). Partitioning reduces multi-user leaks but does not remove them ([PiSAs](https://arxiv.org/abs/2607.05318)). So **code must filter before the model sees anything**.

| # | Keep / change / add | What |
|---|---|---|
| P1 | **Change** the "most private source" rule | Check **visibility per evidence item**: a fact may be used in a place only if at least one evidence item is visible to everyone there, and Max cites **only** those items. Reason: with "most private source", a public fact also mentioned once in a 1:1 would become private forever. Confidence shown there is counted from the visible evidence only. |
| P2 | **Add** | A change learned in a narrower place (1:1, private channel) can close a fact **only in that place**. Code closes an old fact only if the new evidence is visible wherever the old fact was. Otherwise both stay, and each place sees its newest visible fact. Otherwise "Ken is leaving" (said in a 1:1) would show up in the channel as a closed fact. |
| P3 | **Keep, made concrete** | "OK to share" adds an evidence item `shared_by_person` with the team's audience. |
| P4 | **Add** | In shared places, only the **asker's own style preferences** from private facts go to the model, never other private facts. |
| P5 | **Keep tombstones, two kinds** | `message_tombstone(message_id)`: never index or extract again. `fact_tombstone(person, kind, normalized subject)`: no quote or value stored. Checked in the code step (F4). If a near-match is unclear, drop it (lean towards forgetting). Glean does the same: "records the deletion and excludes it from future updates" ([Glean](https://docs.glean.com/user-guide/assistant/memory-personalization)). |
| P6 | **Add: delete what was derived too** | Deleted content comes back through derived copies ("backflow", [Agentic Unlearning](https://arxiv.org/abs/2602.17692)). So one delete must also clean the FTS rows, embeddings, summary items (S2), fact evidence and run-card snippets, in one transaction. |
| P7 | **Add** | Answers that used a people fact list it in the sources line. Glean shows a "book" icon listing the memories used; ChatGPT shows "Sources" under the answer. |

**"What do you know about me?" in products:**
| Product | View / edit | Shows source? | Deleting the chat deletes the memory? | Admin |
|---|---|---|---|---|
| [M365 Copilot](https://learn.microsoft.com/en-us/microsoft-365/copilot/copilot-personalization-memory) | Settings > Personalization; delete one or all | No | **No** (inferred history: within 7 days) | eDiscovery search/delete; retention policies don't apply; **no audit** |
| [ChatGPT](https://help.openai.com/en/articles/8590148-memory-faq) | Memory summary + saved list; correct in chat | Sources under answers | No | Deleted-memory logs kept up to 30 days |
| [Claude](https://support.claude.com/en/articles/11817273-use-claude-s-chat-search-and-memory-to-build-on-previous-context) | Editable "topics"; separate memory per project | Not per memory | No (current version) | Org on/off; owners can't read memories |
| [Slackbot](https://slack.com/help/articles/52916888307091) | "Manage memories"; ask "What do you know about me?"; built weekly | Not stated | Not stated | Per-user off switch |
| [Glean](https://docs.glean.com/user-guide/assistant/memory-personalization) | 9 categories, edit/delete, "forget" in chat | Yes, per answer | Deletion recorded, never re-learned | Admin can turn off learned memory, can't view it |

**Lessons:** Max's design (a source per fact, deletes by evidence, an audit log) already does more than most of these. Copy two things: **group the card by category**, and a **per-person "learn facts about me: on/off"** setting. Every product has this switch (question below).

## Questions for Karthi
1. OK to change the privacy rule to "per evidence" (P1) and add the "private change never closes a public fact" rule (P2)?
2. A person deletes a fact and later says the same thing again publicly: re-learn it (new evidence) or stay blocked until they undo? (Proposed: re-learn only if **they themselves** say it again.)
3. Add a per-person "learn facts about me: on/off" setting (default on)?

## Not verified
- HaluMem and most 2026 benchmark numbers are from abstracts or HTML pages, not full PDFs. EverMemBench and SocialMemBench are single preprints.
- MEME's actual Deletion scores (only the abstract was readable).
- ConsistencyGate precision and recall numbers (none in the abstract). How much quote checks cut hallucination (no study found).
- The "compaction drops 1/3 of rules" figure is secondhand (a blog post).
- Anthropic's compaction trigger defaults (not read). Whether Pydantic AI re-runs dynamic instructions at every step (docs unclear).
- Slackbot: which chats feed its memory, and whether memories are private (not stated).
- Mem0's published scores differ between its blog and README, and they are from its managed platform.
