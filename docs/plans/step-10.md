# Step 10: Setup page for the team lead

**Status: DONE (4 Dec 2026).** Built by 2 builders (A: Max + simulator relay, B: the page), one code review (15 findings, all fixed), full test round passing. Results and known gaps: the end of this file. Branch: `step-10` (after `test-speed`).
Mock-ups: `pictures/ui-8-setup-places.png`, `ui-8-setup-limits.png` (shown 26 Nov).
The built screens: `pictures/step10-1-places.png` … `step10-6-review.png`, and the team owner's view
`step10-owner-view.png`.
Requirement S-1 (`03-requirements.md:108`): "changing a setting changes behaviour without restart".

## Part 1: scope

### What exists today (research, 4 Dec)
- The Setup tab in Max's app is a **static mock-up** (`teams_sim/web/src/MaxApp.tsx:148-291`); roles are hard-coded in
  the page (`ADMINS`), no server check. The simulator only forwards GET calls to Max.
- Most items are already settings in `limits.toml` and apply without restart (working hours, time zone, nightly
  check, digest, chases, follow-up window, approval expiry, all limits). Only the AI usage dashboard writes them today.
- Missing: places on/off and history per place, who approves each action, emoji on/off, removing a decision,
  "message deleted → decision removed". Nightly check and digest time changes only apply after their next run.

### In Step 10 (R1)
| # | Screen / feature | What the team lead can do | New or existing |
|---|---|---|---|
| 1 | Places | Each channel and group chat: on/off, history 15/30/60/90 days | New (one window for all today) |
| 2 | Approvals | Per action (post elsewhere, email, meetings, tasks): who approves: the asker, the team lead, or either | New |
| 3 | Working hours + nightly check + digest | Days, hours, time zone, nightly time, digest on/off, day, time | Existing settings; changes now apply at once |
| 4 | Limits | The 8 main limits on the screen, "All limits" below for the rest; min/max checked | Existing settings |
| 5 | Style | Emoji on/off, follow-up window | Emoji new, window existing |
| 6 | Review | Everything on one page with "Change" links; every save is logged (who, when, what) | New |
| + | Remove a decision | In the Plans tab: the team lead, the person who logged it or the person who made it removes a wrong decision (asks "sure?") | New |
| + | Message deleted | A decision whose message is deleted in Teams is removed too; the one it replaced comes back | New |
| + | Who may open Setup | Team owners only, checked by Max (not just hidden in the page) | New |

Each screen saves on "Save and continue"; Max uses the new values at once. Before setup, Max runs on the defaults
(today's behaviour), so setup is never blocking.

### Not in Step 10 (lean scope; later if people ask)
Language choice, a separate digest channel, "who may correct facts" / "OK to share" rules, per-person settings
("My settings" tab), the Health and Costs tabs (stay as they are), the first-run welcome message.

## Part 2: design

### Who is "the team lead" (decided by the lead, simple and safe)
- **Setup admins** = the owners of Max's **home team** (`.env` `MAX_HOME_TEAM`, the team the IT admin installed Max
  for; in the sim: Product Planning, owner Prince). They edit everything.
- Owners of another team may only change **their own team's places** (screen 1). Group chats have no owners: any
  member of the chat may turn Max's reading of that chat off or on and set its history.
- Max checks every save itself (owners from Graph, as today: `Knowledge.team_owners`); the page only hides what the
  viewer can't change. Everyone else gets "Only the team lead can change this".

### Where each value lives
| Values | Stored in | Why |
|---|---|---|
| Hours, time zone, nightly time, digest, all limits, follow-up window, approval expiry | `data/limits.toml` through `LimitsStore.update()` (already validated, applied without restart) | one settings file, as agreed |
| **Approvals per action** | new `[approvals]` fields: `post_elsewhere`, `email`, `meetings`, `tasks` = `"asker"` / `"lead"` / `"either"` (defaults = today's behaviour: `asker`; `tasks` = `lead`, the plan owner today) | same file, same checks |
| **Emoji** | new `[style] emoji = true` | same file |
| **Places on/off + history** | new Max table `place_settings(place_key, reading_on, history_days, changed_by, changed_at)` (not in `places`: that table is rebuilt from raw) | per place, dynamic |
| **Change log** | new Max table `setup_changes(at, by, screen, what, old, new)` | Review screen + audit |
| **Removed decisions** | `decisions.state = 'removed'` + `removed_by`, `removed_at`, `removed_why` (`asked` / `message deleted`) | kept for audit, never shown |

### How each change applies at once
- **Place off:** Max stops reading it (read and sync skip it, change notes from it are ignored) and forgets what was
  read from it (the same path as a vanished message: raw marked deleted → index, facts, summaries, search drop it).
  Max still answers when @mentioned there, but never uses its content anywhere. **On again:** read back for its
  history window at once (a background read).
- **History shorter:** older messages of that place are forgotten (today's rule). **Longer:** read back at once.
- **Nightly time, digest day/time:** the jobs are rescheduled right after the save (today: only after their next run).
- **Approvals:** the card's allowed people are worked out from the setting when the card is made. Cards already
  waiting keep their old approvers (stated on the Review screen).
- **Emoji off:** the prompt says "no emoji" and the card code leaves out its emoji (one helper for both).

### Pages and routes
- Max (sim and later real Teams): `GET /setup` (all values + what this viewer may change), `POST /setup/<screen>`
  (`places`, `approvals`, `time`, `limits`, `style`), `GET /setup/changes`, `POST /plans/decisions/<id>/remove`.
  Each POST: who is asking → allowed? → validate all → save all or nothing → log → apply.
- Simulator: forwards POSTs to Max with the viewer (`?as=`), like it forwards GETs today.
- Screens: the real Setup tab in `teams_sim/web/src/` (the mock-up made real, 6 steps with the step list), and a
  "Remove" button on decisions in the Plans tab. Same Teams look as today.

### Removing a decision
- Allowed: setup admins, the team's owners, the person who logged it, the person who made it.
- Confirm ("Remove this decision? People will no longer see it."), then `state = removed`; if it replaced an older
  one, that one is active again. Gone from the Plans tab, digest, briefs, answers (search), the decision list tool.
- **Message deleted in Teams** (sync or the nightly check sees it): every decision whose `message_id` is that message
  is removed the same way (`removed_why = message deleted`). An **edited** message keeps its decision (later step).

## Part 3: edge cases (each a named test, written first)
| # | Checklist item | Case | Test |
|---|---|---|---|
| 1 | Who may | A non-owner opens Setup: no Setup tab; a direct POST is refused by Max | `test_setup_refuses_non_admins` |
| 2 | Who may | Praga (owner of Procurement) may change Procurement's places only, nothing else | `test_other_team_owner_changes_only_own_places` |
| 3 | Who may | A chat member turns the chat off; a non-member can't | `test_chat_member_may_turn_chat_off` |
| 4 | Who may | Remove a decision: admin, owner, logger, decider yes; anyone else no | `test_who_may_remove_a_decision` |
| 5 | Double click | Two saves at once: both are applied in order, the log has two lines, no half save | `test_two_saves_at_once` |
| 6 | Double click | Remove clicked twice: removed once, second says "already removed" | `test_remove_twice` |
| 7 | Restart | A saved setting is still there after Max restarts; a place off stays off | `test_setup_survives_restart` |
| 8 | Restart | Max stopped between save and re-read of a place turned on: the read runs at the next start | `test_place_on_read_resumes_after_restart` |
| 9 | Unclear result | The settings file is locked (Windows): clear error, nothing half saved, page says "try again" | `test_locked_settings_file` |
| 10 | Unclear result | Graph (owners) unavailable: save refused ("can't check who you are"), never allowed by default | `test_owner_check_down_refuses` |
| 11 | Privacy | A place off: its messages are not in search, answers, digest, briefs, decisions list, facts | `test_place_off_is_forgotten_everywhere` |
| 12 | Privacy | The Setup page and `/setup` show place names only to people who may see them (private channels) | `test_private_places_hidden_from_non_members` |
| 13 | Privacy | A removed decision appears nowhere (plans, digest, brief, answers, list tool) | `test_removed_decision_is_gone_everywhere` |
| 14 | Outside people | Guests / outside people are never admins, even if made owner | `test_guests_are_never_admins` |
| 15 | Bad input | Every number below min / above max / not a number: refused with the field's message, nothing saved | `test_limits_out_of_range_refused` |
| 16 | Bad input | Work end before start, unknown time zone, history not in 15/30/60/90, unknown approver choice, unknown place | `test_bad_setup_values_refused` |
| 17 | Far / past input | Nightly time "24:00", digest day "Funday", hours 00:00-23:59 | `test_time_edges` |
| 18 | Time zones | Time zone changed: working hours, nightly check, digest, reminders follow the new zone at once | `test_time_zone_change_applies_at_once` |
| 19 | Existing parts | Nightly / digest time changed: rescheduled at once (not after the next run) | `test_schedule_changes_apply_at_once` |
| 20 | Existing parts | Approvals "lead": a card asks the team lead; "asker": only the asker; "either": both; waiting cards unchanged | `test_approvals_follow_setup` |
| 21 | Existing parts | Emoji off: answers and cards have none; on: as today | `test_emoji_off` |
| 22 | Existing parts | History 90 days on one place: read back at once, search finds an old message there; 15: older ones forgotten | `test_history_per_place` |
| 23 | Existing parts | Message with a decision deleted in Teams: decision removed, the one it replaced active again | `test_deleted_message_removes_its_decision` |
| 24 | Existing parts | Answer checks still pass with a place off (no "source not found" problem) | `test_answer_checks_with_place_off` |
| 25 | AI may get wrong | Max asked "what did we decide about X" after removal: never mentions the removed one | `test_answer_never_uses_removed_decision` (fake AI, evidence check) |
| 26 | AI may get wrong | Someone asks Max in chat to change a setting: Max points to the Setup page, never changes it himself | `test_max_points_to_setup` |
| 27 | Defaults | Nothing set up: Max behaves exactly as today (all earlier tests unchanged) | the full unit run |
| 28 | Browser | Prince walks all 6 screens, changes one value each, sees them on Review; Ravi sees no Setup tab; Remove in Plans tab | `test_setup_e2e.py` (2 tests), `test_plans_e2e.py` (+1) |

## Part 4: test cost
- While building: only the new test files and the changed ones (`run.py test tests/unit/test_setup.py`, a few
  minutes each, light). New unit tests use the world copy (seconds).
- At the end: one full round, `run.py test` + `run.py e2e` (light: 4 CPUs, low priority; time measured by the
  test speed work), then one short real-AI check: the answer quality test only for removed decisions / places off
  (~5 min, < $0.10). Still OK.

## Order of work
1. Plan review (separate reviewer) → fixes.
2. Tests first, then build: **builder A** = Max side (`max/`, `limits.*`, store, sim forwarding in
   `teams_sim/server.py`); **builder B** = screens (`teams_sim/web/src/`), against the routes in Part 2. Never the
   same files.
3. Code review once → fixes → final round → docs (README, handover notes, step-10 results) → Karthi commits.

## Part 5: plan review fixes (4 Dec 2026; these win over Parts 2-3)
The lead's decisions on the reviewer's 3 questions (Karthi may change them): **(a)** in the sim, Karthi stays a Setup
admin as today: `MAX_SETUP_ADMINS` (`.env`, AAD ids, optional) adds admins on top of the home team's owners (the IT
admin's list for real use; the sim sets Karthi); **(b)** email and meetings stay **asker only** (they go out in the
asker's name; nobody else may send them); the approvals screen shows them as fixed, with the reason;
**(c)** a time zone change moves system jobs (nightly, digest, chases); personal reminders keep the time people picked.

1. **Decision removed only on a real deletion:** Graph's `deletedDateTime` (read or sync) or a 404 in `Sync._fetch`.
   Never on "vanished", too old, place off or shorter history. "Forget this" on its message also removes it
   (`removed_why = forgotten`). Tests `test_aged_out_message_keeps_decision`, `test_place_off_keeps_decisions`,
   `test_forget_removes_decision`.
2. **Every decision query skips `removed`:** `store.plans.decisions()` (default), `logged()`, `sweeps._home`,
   `list_decisions`, `check_decision`, `_log_offer`. Removal: closes its summary line, reopens the restored one's;
   restores the older one only if `replaced_by` = the removed one; in a chain A→B→C removing B links C to A; a
   decision whose own message was deleted is never restored. Tests `test_remove_in_a_chain`, `test_relog_after_remove`.
3. **"Removed" means** gone from the log, Plans tab, digest, briefs, `list_decisions`, the thread summary line. The
   Teams message itself stays searchable. Test 13/25 check exactly these (fake AI: no `decision:<id>` in evidence).
4. **Setup tab** shows for anyone who may change at least one thing (admins: everything; team owners: their
   team's places; chat members: their chats). Health and Costs follow the server's answer, not `ADMINS` in the page.
5. **Home team** = `MAX_HOME_TEAM` (Graph team id, not the name). Unset / unknown / Max removed: no admins except
   `MAX_SETUP_ADMINS`; the page says "Setup isn't configured: ask IT to set MAX_HOME_TEAM"; Max runs on defaults.
   Owners looked up by team id (new `Knowledge.owners_of_team`). Places shown: only those the viewer may see
   (admins never see other teams' private channel names). `run.py start` and the e2e conftest set both (lead).
6. **Guests** (`roles` has `guest`, or another tenant) are never admins or owners. Builder A adds guest members to
   the simulator's Graph for the test.
7. **Approvals** live in `service._ask_approval`: `approval` → `post_elsewhere`, `task_approval` → `tasks`
   (asker/lead/either; default `asker` = today: asker for a new plan, plan owner for an existing one; the plan's
   owner stays the asker whoever clicks). "Lead" = the team owners of the place (as lesson cards); a lead not in the
   conversation gets the card in their 1:1 chat with Max. Owners unknown (Graph down) → "can't check who the team
   lead is, try again", never asker-only. Test `test_lead_approval_when_owners_unknown`.
   7a. **In an off place** `record_decision`, `offer_decision`, `propose_tasks` are refused ("I'm not reading this
   place"); its decisions and plans are hidden (not removed) and come back when it is on again.
8. **Place off** forgets: raw marked deleted, `forget_place` (thread summaries), thread memory stops for it,
   extractions and saved files deleted; hidden at once through `visible_places` / `places_for_audience`, then
   forgotten in the background under `knowledge.lock`; the off check sits inside sync's `_fetch` / `_whole_thread`
   under the lock. Listed: channels and group chats only (not 1:1 chats with Max, not meeting chats). Facts whose
   sources go are dropped at night and are not restored when the place is on again (shown on the screen).
9. **Per-place history:** `read_all(window_for=key → days)`; longer = `read_place(key, days)` reads only that place;
   shorter = forget locally. Choices are a setting `[knowledge] history_choices = [15, 30, 60, 90]`.
10. **Apply at once:** a shared `settings_changed` event wakes the nightly check (`Sync.nightly`) and facts'
   `keep_up`; both re-read time and zone every loop; `sync.next_nightly` is exposed for the test. Digest and chases:
   `sweeps.ensure()` right after the save.
11. **Settings saves are safe together:** `LimitsStore.update` holds one lock across read-merge-write (thread lock +
   a lock file between processes), a unique temp name, per-field errors (`LimitsInvalid.fields`). The page sends
   only changed fields plus `version`; changed meanwhile → 409. Limits without a maximum get one where the screen
   needs it (the 8 main ones); test 15 checks only the bounds that exist. Test 5 uses two different values.
12. **No leftovers:** sim-only `POST /setup/reset` (place settings, change log, the setup keys in the own limits
   file, re-read of places that were off); the simulator's Reset world calls it; an e2e fixture calls it after each
   setup test.
13. **Who is asking:** `max/setup/routes.py` with one `viewer(request)`: in the sim the header `X-Max-User` (trusted
   only with the this-PC guard); real Teams later: the tab's SSO token (only `viewer()` changes). Routes registered in
   sim mode only in Step 10. The simulator gets `relay(method, path, as, body)` that passes status and JSON through;
   `api.ts` keeps `{error, fields}`.
14. **Plans tab** gets a Decisions section: `GET /plans` adds `decisions[]` with `can_remove`; removing needs the
   person to be in the place now. Decisions from group chats have no Plans tab in R1 (accepted). The change log
   filters place names by who may see them.
15. **Emoji off** is applied at the sending edge (`ContextOut.post/update`, `ProactiveOut.post`, the jobs sender, the
   card refresh answer), card text included (Teams' own 👍/👎 kept); the prompt gets "no emoji" at run time and the
   "with the 📌" hint goes. Test 26 with fake AI: no tool can change settings + the prompt line; one real-AI case.

**Builder split:** A = `max/`, `limits.*`, `teams_sim/server.py`, `teams_sim/cloud/graph.py`, prompts. B =
`teams_sim/web/src/` (`api.ts`, `MaxApp.tsx`, `ChannelTabs.tsx`). Lead = `tests/e2e/*`, `run.py`, `.env.example`.
API and test ids: `step-10-api.md` (fixed before any code).

## Results (4 Dec 2026)
| Check | Result |
|---|---|
| Unit tests (`run.py test`) | **1,302 passed**, 2.2 min |
| Browser tests (`run.py e2e`) | **41 passed**, 17.5 min (new: the setup wizard as lead and as team owner, remove a wrong decision) |
| Code review | 15 findings, all fixed (e.g. emoji strip kept ® ™ and code, one team's 404 no longer breaks Setup, cards nobody could approve, a 409 no longer a 500) |

Bugs found by the final rounds (each has a test now):
- The limit box (Fluent SpinButton) takes its value only when left: the browser test presses Tab before saving.
- **Simulator time travel undone kept the travelled future** (found by a chase test failing only on some days): one
  test travelled to Monday 09:44, the chase sweep ran there with nothing to do and moved on to Tuesday; Reset world put
  the clock back, but Max kept "Monday done". Now Back / Reset world forget what Max did in that future
  (`Jobs.rewind`; simulator only, real time never goes back).

## Known gaps (later, not R1)
- Sim mode only: on the real tenant, who is admin comes from Teams roles (the setup routes check `viewer()` only).
- "My settings" tab per person, language choice, a separate digest channel, welcome message: noted for later.
- An editable limits dashboard beyond this page: later (`12-build-plan.md`).
