# Test speed plan: lighter, faster tests (before Step 10)

**Status: DONE (4 Dec 2026).** Branch: `test-speed` (on
`max-final`). The 4 parts were agreed with Karthi one by one on 4 Dec 2026. The plan review (read-only, against the
code) found 15 gaps; all are built in below (marked "review").

## Why
A full test round took about 1 hour and froze Karthi's laptop (12 cores at 100%). Causes (estimates from the code):
12 test processes at once (~45%), the fake company rebuilt and fully read by Max many times in the unit tests (~30%),
OCR models loaded in many test processes (~15%), and in the browser tests a full reset before each of ~40 tests, plus
the antivirus scanning every temp file (~10% of the freeze, most of the e2e time).

## Goal (checked once at the end, with Karthi's OK)
| | Now | Target |
|---|---|---|
| `run.py test` (unit) | ~12 min | ≤ 4 min |
| `run.py e2e` (browser, all) | ~45 min | ≤ 25 min (estimate: some tests wait on fixed timers, e.g. the brief test's 75 s tick; the real number comes from the final run) |
| Laptop while tests run | freezes | tests limited to 4 CPUs, low priority, few threads: Karthi's apps stay smooth |
| Results | | the same tests are collected and pass (proved by the saved test list + results, see "Proof") |

Max's own code changes in one small place only: Max's logs follow `MAX_DATA_DIR` (review: the e2e Max wrote into the
real `data/logs`, next to Karthi's running Max). Everything else is test tooling (`run.py`, `tests/`, the simulator's
reset).

## Part 1: limited CPUs, low priority, the right split
- `run.py test` = `pytest -n 4 --dist loadfile` (review: one test file stays on one worker, so its shared world is built
  once and its tests keep their order). `--workers N` changes the 4; `--workers 1` = **no** `-n` at all (one process,
  as before). A single file or test given on the command line runs without `-n`.
- `run.py` forwards extra arguments (review: today it ignores them): `run.py test tests/unit/test_x.py`,
  `run.py e2e tests/e2e/test_x.py`.
- At start, for `test`, `e2e` and every `*-quality` command, `run.py` sets for itself (children inherit both on
  Windows): **below-normal priority** and **CPU affinity = 4 CPUs** (`SetPriorityClass`, `SetProcessAffinityMask` via
  `ctypes`; `os.nice(10)` + `os.sched_setaffinity` elsewhere). It also sets `OMP_NUM_THREADS=1`,
  `ONNXRUNTIME`/`MKL`/`OPENBLAS`/`TORCH` thread limits = 1 for the children (review: OCR and Docling otherwise start a
  thread per core in every process). `start` (Max for real use) is unchanged.
- Known risk: at low priority, timer-based browser tests (live update 30 s, brief tick) may be slower while Karthi
  works; their timeouts stay as they are, and a flaky one is reported, never retried silently.

## Part 2: the fake company built once, then copied (unit tests)
**Which files build what (review: the first list was wrong):**
| Test file(s) | Builds today | After |
|---|---|---|
| `test_agent` + the 9 files that import its `world` (briefs, calendar_brief_review, chases, checklist, mail_cards, meeting_cards, meeting_review, meeting_tools, plans) | sim + full read, once per file | copy of master **A** (day 2026-11-27, the quick PDF/Word readers) |
| `test_knowledge` | sim + full read for **12 of 15 tests** (function scope, own `NOW`, `gap_min=45`, keeps the read report) | copy of master **B** (its own settings, the report saved with it) |
| `test_sync` (+ `test_calendar_sync`, `test_calendar_brief_review` use its `synced`) | its own copy-per-test template, once per worker | built from master **A**'s simulator part (one mechanism, not three) |
| `test_mail_tools` (`mailworld`) | simulator only | copy of the simulator template |
| `test_world_*` | no simulator world | unchanged |

**How a master is made and used (review items 1, 2, 11, 12):**
- Built by `tests/world_copy.py` (one place; the PDF/Word reader patch lives there, not in each file) into
  `data/test-cache/<name>-<fingerprint>.tmp/`, then **both databases are closed and checkpointed** (no `-wal`/`-shm`
  left) and the folder is renamed to `data/test-cache/<name>-<fingerprint>/` (retried a few times if Windows or the
  antivirus holds a file).
- The simulator's world files are made in a **persistent** `data/test-cache/world_cache/` (never a per-run temp
  folder), because both databases store absolute file paths.
- **Copy:** `copy2` (keeps file times, so Max does not re-read and re-OCR every file), then the stored paths in both
  databases are rewritten from the master's folder to the copy's folder in one `UPDATE … replace(path, old, new)`.
- **Fingerprint** = hash of every non-test `.py`, `.yaml`, `.toml` file in the project, `requirements.txt`,
  `tests/world_copy.py`, the pinned day **and today's real date** (Max's read window counts from the real now).
  So a master lives at most one day and any code change rebuilds it. Old masters are deleted when a new one is made.
- **Lock:** `<name>.lock` holds the builder's PID and start time; others wait; a lock whose PID is gone, or older
  than 10 minutes, is taken over (review: a killed worker must not make everyone wait forever).
- **Never touch real data:** a session-level `pytest_configure` sets `WORLD_CACHE_DIR`, `SIM_CLOCK_FILE`,
  `LIMITS_FILE`, `AI_USAGE_DIR`, `MAX_DATA_DIR` to test folders **before any fixture runs** (review: module-scoped
  worlds were set up before the function-scoped fixture, so today tests write into `data/world_cache`).

## Part 3: remembered OCR in tests (no product change)
- Review: Docling's PDF pipeline does its own OCR, the unit tests already swap in quick PDF/Word readers, and the
  e2e Max is a separate process. So: **no product setting**. A `conftest.py` patch of `extract.ocr_picture` remembers
  results by the picture's content hash in `data/test-cache/ocr/`; a new or changed picture is read once by the real
  engine. `test_extract.py`'s own OCR tests keep the real engine (they patch `ocr_picture` themselves).
- With the masters, OCR in unit tests then runs only while a master is built (at most once a day).
- The "OCR engine as a setting" idea moves to the later server work (with PaddleOCR-VL), not now.

## Part 4: browser tests: restore the simulator in place, one temp folder per kind
- Review: replacing open database files and reloading Max is not realistic on Windows (open SQLite files can't be
  replaced; Max and the simulator keep a lot in memory). Chosen instead (review option a):
  - After the first `/api/reset`, the simulator saves a **snapshot of its own database** using SQLite's online
    backup. `/api/reset` then restores that snapshot **in place** (`snapshot.backup(conn)`: same connection, no file
    swap), resets the clock file, and tells Max "missed", exactly as today. Max is not changed and catches up as
    today, so the tests see the same behaviour.
  - What is saved: the simulator's rows only (the world files are already cached per day). The snapshot is taken once
    per run, right after the first full reset, so its dates match the run.
  - The 3 tests that need a real fresh build keep it: `test_world_e2e`, `test_browser_e2e` (Reset world button),
    `test_live_updates_e2e` (reset + catch-up); they call `/api/reset?fresh=1`.
- Temp folders: `data/test-tmp/unit/` and `data/test-tmp/e2e/` (separate, so a unit run never wipes a running e2e
  run), cleaned at the start with errors ignored (locked leftovers are skipped). `TEMP`/`TMP` of every child process
  point there too (Edge's profile, anything using `tempfile`), so **one** folder, `data/test-tmp/`, can be excluded
  from ESET by Karthi or IT (Karthi's choice; Claude never changes security settings).
- While building a step, only that step's tests run (`run.py test tests/unit/test_x.py`, `run.py e2e
  tests/e2e/test_x.py`); everything once at the end, with Karthi's OK (already in `CLAUDE.md`).

## Edge cases (each a named test, written first; fast: they use a tiny fake builder, not the real world)
| # | Case | Test |
|---|---|---|
| 1 | A changed input (code, world, requirements, day, date) gives a new fingerprint → new master | `test_fingerprint_changes_with_its_inputs` |
| 2 | Two workers need a master at once: one builds, the other waits, both copy the same one | `test_two_workers_build_the_master_once` |
| 3 | A crash while building leaves a `.tmp` folder that is never used; the next run builds again | `test_a_half_built_master_is_never_used` |
| 4 | A stale lock (builder gone, or > 10 min) is taken over | `test_a_stale_lock_is_taken_over` |
| 5 | Every file path stored in a copy's two databases exists and points into the copy | `test_every_path_in_a_copy_exists` |
| 6 | A copy keeps file times (no re-read, no re-OCR on first use) | `test_a_copy_needs_no_reread` |
| 7 | Copies are independent: changing one never changes another or the master | `test_copies_are_independent` |
| 8 | A copy of the real master A equals a fresh build (places, messages, pieces, files) | `test_master_a_equals_a_fresh_build` (the one slow test) |
| 9 | Remembered OCR: same picture → saved text, engine not loaded; changed picture → read again | `test_ocr_is_remembered_by_content` |
| 10 | Snapshot restore: after a test that sent mail, booked, logged, moved the clock, the next test sees none of it | `test_reset_restores_the_snapshot` |
| 11 | `?fresh=1` still rebuilds from the world | `test_fresh_reset_rebuilds` |
| 12 | Low priority, 4-CPU affinity and thread limits reach the children | `test_children_are_limited` |
| 13 | Tests never write into the real `data/` (world cache, logs, clock, limits, usage) | `test_tests_never_touch_real_data` (lists `data/` before/after a small run) |
| 14 | `--workers 1` runs without `-n`; a single file runs without `-n` | `test_run_py_builds_the_right_pytest_command` |
| 15 | A unit run started during an e2e run does not delete the e2e temp folder | covered by the separate folders; checked in #13 |

## Proof that nothing got weaker (review item 8)
- Before building: save `pytest --collect-only -q` for unit and e2e (seconds, with Karthi's OK).
- Final run: `--junitxml` + `--durations=30` for both; the collected list must be identical and every test that
  passed before passes. `--durations` shows the setup time per test, so we see exactly what got faster.

## Test cost
While building: only the new fast edge tests (#1-7, 9-15: seconds each) and the single files being changed (a few
minutes each), each with Karthi's OK. Once at the end, with Karthi's OK: one `run.py test` + one `run.py e2e` (~30 min
in total, at low priority). No 1-hour "before" run: the old times are known (unit ~12 min, e2e ~45 min).

## Order of work
1. Karthi's OK on this plan.
2. Save the test lists (seconds). Tests for the edge cases first.
3. Build: Part 1 → the session-level settings (real data never touched) → Part 2 → Part 3 → Part 4. One builder.
4. Code review (separate reviewer, once).
5. Final run with Karthi's OK; times and results noted here.
6. Docs: README (`--workers`, running one file, the ESET folder), `CLAUDE.md` (how to run only the changed tests).

## Results (final run, 4 Dec 2026, light: 4 CPUs, low priority, while Karthi worked)
| | Before | After | Tests |
|---|---|---|---|
| `run.py test` (unit) | ~12 min, 12 cores | **3.2 min** | 1,250 passed (1,235 as before + 15 new edge tests), 0 failed, 0 skipped |
| `run.py e2e` (browser) | ~45 min | **18.2 min** | 38 passed (same list as before), 0 failed, 0 skipped |
| Whole round | ~1 hour, laptop frozen | **~21 min**, laptop usable | same tests as `data/test-speed/before-*.txt` |

Also fixed on the way: 7 `test_agent` tests had started failing on 4 Dec only because the real date moved (Max's
30-day window counted from the real date while the test world is pinned to 27 Nov); now counted from the pinned day.
Code review findings fixed (one fingerprint per run, no lock takeover from a live builder, the shared world cache
never edited by a test, `run.py` target detection, CPU mask, OCR cache per engine version, no limit left behind).
Left for later: Max's Excel reader keeps files open until garbage collection (harmless in real use).
