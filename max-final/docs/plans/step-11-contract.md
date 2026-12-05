# Step 11 contract: file names, formats, owners (fixed before any code, 4 Dec 2026)

Plan: `step-11.md` (its "Karthi's answers" and "Plan review fixes" win over its draft parts). This file wins over
both where they differ on names and formats. Builders never edit a file they don't own; a needed change in someone
else's file is asked of Claude.

## 1. Who owns which file
| Owner | Files |
|---|---|
| **Claude** (shared, groundwork first) | `run.py`, `limits.toml`, `limits.py`, `ai_usage/prices.py`, `ai_usage/meter.py`, `max/app.py`, `max/sim_routes.py`, `teams_sim/server.py`, `teams_sim/store.py` (delete a message), `tests/quality_env.py` (new), `max/plans/*` (`done_at`), `tests/unit/*` fallout from world changes, docs |
| **Privacy helper** (groundwork, one agent, before the builders) | late joiners: `max/store/knowledge.py`, `max/agent/intake.py`, `max/memory/*`, `teams_sim` chat-member code (`/api/chats/{id}/members`), `tests/unit/test_late_joiner.py` |
| **Builder A** (questions) | `world/facts.yaml`, `world/messages/*.yaml`, `world/check.py`, `world/model.py`, `world/make/*`, `tests/answer_quality.py`, `tests/search_quality.py`, `tests/judge_marks.yaml` (new), unit tests `tests/unit/test_question_set.py` (new) |
| **Builder B** (behaviour + round) | `tests/behaviour_quality.py` (new), `tests/quality_round.py` (new), `tests/followup_quality.py`, `tests/memory_quality.py`, `tests/plan_quality.py`, `tests/mail_quality.py`, `tests/meeting_quality.py`, `tests/brief_quality.py`, `tests/long_task_quality.py`, `tests/e2e/test_working_day_e2e.py` (new), unit tests `tests/unit/test_quality_round.py` (new) |
| **Fix phase** | A = answers / knowledge (`max/agent/` reading tools, prompts, `checks.py`, `max/knowledge/`); B = work features (`max/plans/`, `max/meetings/`, `max/mail/`, `max/memory/`, `max/teams/`). Shared: `service.py`, `runner.py`, `db.py`, `limits.toml` = Claude |

## 2. Where a quality set finds Max: `tests/quality_env.py` (Claude)
```python
@dataclass
class Env:
    max_url: str            # MAX_URL, default http://127.0.0.1:3978
    sim_url: str            # TEAMS_SIM_URL, default http://127.0.0.1:5100
    day: date               # QUALITY_DAY (YYYY-MM-DD), default today
    out_dir: Path           # QUALITY_OUT, default data/ (the round sets its own folder)
    budget: Callable[[], None]   # raises RoundBudget when the round's budget is used up (no-op when run alone)
def env() -> Env            # from the environment
class RoundBudget(Exception)
def gate(value: float, mark: float, *, higher_is_better=True, hard=False) -> dict
    # -> {"value", "mark", "ok", "hard"}
```
Every `tests/*_quality.py` takes its URLs from `env()` (no hard-coded ports) and keeps its own `main()` (alone:
against `run.py start`, as today). Pass marks come from `limits.LimitsStore().get().quality` (section 4).

## 3. One set = one `run()` (Builder A for answer / search, Builder B for the rest)
```python
def run(e: Env, only: list[str] | None = None) -> dict    # sync; async sets wrap asyncio.run inside
# returns
{"set": "answers", "gates": {"correct": gate(...), "numbers_exact": gate(...), ...},
 "passed": bool,                       # every gate ok (hard gates always must pass)
 "cost_usd": float, "seconds": float, "items": int,
 "failures": [{"id", "kind": "wrong|leak|error|hard", "what", "detail"}]}   # every failed item / check
```
- An item whose call fails (Max `status == "error"`, HTTP error, time-out) is a failure with `kind: "error"`;
  never retried, never passed.
- `e.budget()` is called before every item; `RoundBudget` ends the set (its result says `"stopped": "budget"`).
- Helpers for all of this live in `tests/quality_env.py`: `env()`, `gate()`, `result()`, `failure()`, `marks()`.
- `tests/answer_quality.py` (A) also exposes `judge_check(e) -> result` (set `"judge"`: re-judges the marked answers
  in `tests/judge_marks.yaml` with the model in use; gate `judge_agree`; "pending" = not counted when Karthi hasn't
  marked them yet) and its `run()` result carries `"speed": {"p50_s", "p95_s"}` (from a sequential slice of 40
  questions) and the gates `correct, numbers_exact, dont_know, wrong_refusals, leaks (hard), cost_per_question`.
- `tests/search_quality.py` (A): `run()` gates `top8`, `old_not_found (hard)`, `sweep_leaks (hard)`.
- Behaviour scenarios (B) report `"first_sign": [seconds, ...]` in their result; the round computes p95.
- `tests/e2e/fake_ai.py` is Builder B's (the working-day flow may need new scripted replies).

## 4. Settings (`limits.toml`, Claude)
```toml
[quality]                      # (existing memory_* and long_* keys stay)
answer_correct = 0.85          # knowledge answers right
numbers_exact = 1.0            # numbers by code
dont_know = 0.90               # honest "I don't know" (not_in_data + leak)
wrong_refusals_max = 0.05      # "not found" on a known fact
search_top8 = 0.90             # right piece in the top 8
followup_quiet = 0.98          # quiet on messages not for Max
mail = 0.90
meeting = 0.90
plan = 0.80
brief = 0.90
behaviour = 0.90               # share of non-hard checks in the 25 new scenarios
judge_agree = 0.85             # the judge vs Karthi's marks
answer_p50_s = 8.0
answer_p95_s = 20.0
first_sign_s = 2.0
cost_per_question_usd = 0.01
round_budget_usd = 3.0         # one `run.py quality` stops when it has spent this much
parallel = 4                   # questions asked at the same time

[prices]                       # USD per 1M tokens; a model not listed costs the highest known price
"gemini-3.1-flash-lite" = {in = 0.25, audio_in = 0.50, cached = 0.025, out = 1.50}
# ... (every row of today's ai_usage/prices.py)
```
`ai_usage/prices.py` keeps `price_for()` / `cost_usd()` but reads the table from the settings.

## 5. The round: `python run.py quality [set ...] [ids ...]` (`tests/quality_round.py`, Builder B)
1. **One at a time:** `data/quality/round.lock` (pid + start); a live holder → "a round is running", exit 2.
2. **Own folder** `data/quality/run-<YYYYMMDD-HHMM>/`: simulator + Max on free ports with `TEAMS_SIM_DB`,
   `MAX_DATA_DIR`, `WORLD_CACHE_DIR`, `SIM_CLOCK_FILE`, `LIMITS_FILE` (a copy of `data/limits.toml` or empty),
   `MAX_HOME_TEAM` / `MAX_SETUP_ADMINS` (as `run.py start`), the real AI from `.env`, `AI_USAGE_DIR` unset (live
   meter: the dashboard counts the round), **`MAX_AI_SOURCE=test`** (sim only: every AI call of this Max is a test
   call). Today's real date (no pinned day). Ports from `run.free_port()`.
3. **Read:** waits for `GET /knowledge/status` = ready; refuses to go on if any file part is "will try again"
   (vision). Then stops both, copies the folder to `read/` (the snapshot). ~2.5 min.
4. **Sets in this order:** search → answers → behaviour (mail, meeting, plan, then B01-B25) → follow-ups → memory
   (3 runs, worst counts) → brief → judge check. Each set (and each behaviour scenario that changes state) starts
   from a fresh copy of `read/` (both programs restarted, ~10 s). Decision questions: the round seeds `decisions:`
   from `facts.yaml` through `/briefs/seed` before the answer set.
5. **Budget:** spent = test-source events in the live meter since the round started; over
   `quality.round_budget_usd` → `RoundBudget` → the round stops, report `"state": "stopped_budget"`, not passed.
6. **Report** `data/quality/<YYYY-MM-DD-HHMM>.json`, written at the start as `"state": "incomplete"` and
   rewritten at the end:
```json
{"state": "complete|incomplete|stopped_budget", "started": "<iso>", "finished": "<iso>", "commit": "<git sha>",
 "model": "<LLM_MODEL>", "fallback": "<...>", "cost_usd": 1.71, "minutes": 58.0, "passed": false,
 "sets": {"answers": {<run() result>}, "...": {}},
 "speed": {"p50_s": 5.1, "p95_s": 14.2, "first_sign_p95_s": 1.1}}
```
   Only `"state": "complete"` counts. A killed round leaves `incomplete` (never counted); the next one starts
   clean (stale lock: holder pid gone).
7. Each set alone: `run.py quality answers F230 F231`, always on a fresh copy; the old `run.py answer-quality ...`
   commands stay (live Max, as today).

## 6. Max changes the sets may rely on (Claude, groundwork)
- `POST /agent/ask` takes an optional `"place"`: a Max place key (as `/mail/try`: `channel:...`, `chat:...`);
  the answer is then given in that place (audience = its members now). Optional `"thread_with"` as `/mail/try`.
- `MAX_AI_SOURCE=test` in sim mode: all of Max's AI calls are logged with source `test` (never in real Teams).
- Simulator: `POST /api/messages/{message_id}/delete {"as": person}`: only its author; Graph gets
  `deletedDateTime`, Max gets the change note (as Teams). 403 for someone else.
- Simulator (privacy helper): `POST /api/chats/{chat_id}/members {"as", "person", "action": "add|remove",
  "history": "all|none"}`; Graph's member gets `visibleHistoryStartDateTime` (none = the moment added).
- Plans: tasks get `done_at` (set when a task turns done, cleared when reopened); the digest's "done this week"
  uses it.

## 7. Question format additions (`world/facts.yaml` `facts:`, Builder A)
Existing fields stay: `{id, type, q, a, at, says?, note?, only?, after?, absent?}`. New, optional:
| Field | Meaning |
|---|---|
| `as: <person>` | who asks (else: the first playable person who may see every source) |
| `where: <place id>` | asked in this shared place (world id, e.g. `sync`, `pp-pricing`); the round turns it into the Max place key |
| `has: [words]` | every word must be in the answer (case-insensitive; `a|b` = either) |
| `never: [words]` | none may be in the answer (old values, removed decisions, canaries) |
New types: `summary`, `decision`. A trap is any type with `note: "TRAP: ..."`. New ids F200-F333; the 116 old facts
never change (id, q, a). Same `q` with different `a` (after placeholders) is a check failure.

New top-level section `decisions:` (moved from `tests/brief_quality.py`): the seeded decision log, same fields the
seed route takes today; each with an `id` (D01...). Brief and answer sets both read it.

## 8. Unit test names (written first, free)
Builder A (`tests/unit/test_question_set.py`): `test_old_fact_ids_never_change`, `test_no_conflicting_facts`,
`test_judge_bad_reply_is_wrong`, `test_refusal_on_a_known_fact_is_wrong`, `test_canary_sweep_flags_a_leak`,
`test_search_sweep_every_person`, `test_judge_agrees_with_karthi`, `test_new_fields_are_checked`.
Builder B (`tests/unit/test_quality_round.py`): `test_quality_round_uses_a_fresh_copy`,
`test_one_quality_round_at_a_time`, `test_killed_round_is_never_counted`, `test_ai_errors_count_as_failures`,
`test_round_stops_at_its_budget`, `test_quality_marks_are_settings`.
Claude: `test_prices_are_settings`, `test_message_delete_route`, `test_ai_source_switch_sim_only`,
`test_done_at`. Privacy helper: `test_late_joiner_sees_no_earlier_memory`.
