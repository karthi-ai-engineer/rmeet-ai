# Step 10 API and test ids (fixed before any code; builder A serves it, builder B uses it)

The simulator turns `?as=<person>` (GET) or `"as"` (POST body) into the header `X-Max-User: <AAD id>` and relays
Max's status code and JSON body **unchanged** (`relay(method, path, as, body)` in `teams_sim/server.py`).
Max's routes live in `max/setup/routes.py`, registered in sim mode only (Step 10). Identity comes only from
`viewer(request)`; request bodies never carry identity to Max.

## 1. `GET /api/max/setup?as=P` → Max `GET /setup` (200 for everyone)
```json
{"viewer": {"id": "<aad>", "name": "Prince", "role": "admin|owner|member"},
 "can_open": true,
 "home_team": {"name": "Product Planning", "ok": true, "problem": null},
 "may_edit": {"places": true, "approvals": true, "time": true, "limits": true, "style": true},
 "version": 17,
 "problem": null,
 "places": [{"key": "channel:<team>/<channel>", "name": "Product Planning > Pricing",
             "kind": "channel|private_channel|group_chat", "team": "Product Planning",
             "reading": true, "history_days": 30, "default_history_days": 30,
             "state": "ready|reading|forgetting|off", "can_change": true,
             "changed_by": "Prince", "changed_at": "<iso>"}],
 "history_choices": [15, 30, 60, 90],
 "approvals": {"post_elsewhere": "asker", "tasks": "asker",
               "choices": {"post_elsewhere": ["asker", "lead", "either"], "tasks": ["asker", "lead", "either"]},
               "fixed": [{"action": "email", "who": "asker", "why": "Emails go out in the asker's name"},
                         {"action": "meetings", "who": "asker", "why": "Meetings are booked in the asker's name"}]},
 "time": {"team_timezone": "Asia/Tokyo", "work_days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
          "work_start": "09:00", "work_end": "18:00", "nightly_check_at": "02:00",
          "digest": {"on": true, "day": "Mon", "time": "09:00"}},
 "limits": {"main": [{"field": "ai.daily_budget_usd", "label": "Daily AI budget", "value": 1.0, "unit": "$ / day",
                      "kind": "number|int|bool|text|list", "min": 0, "max": 100, "step": 0.5, "why": "...",
                      "min_exclusive": false, "max_exclusive": false}],
            "all": [{"...": "same shape, every other limit, grouped by its section", "section": "chases"}]},
 "style": {"emoji": true, "follow_up_window_min": 10}}
```
- `min_exclusive` / `max_exclusive` (added after the code review): `true` = "more than min" / "less than max"
  (e.g. a timeout must be more than 0); the page shows the range that way.
- `places`: only those the viewer may see. `approvals`, `time`, `limits`, `style` are `null` for non-admins.
- `can_open = false` → the page shows no Setup tab. Health / Costs tabs show when `viewer.role == "admin"`.

## 2. `POST /api/max/setup/{places|approvals|time|limits|style}`
Body to the simulator: `{"as": "prince", "version": 17, "changes": {...}}`; Max receives `{"version", "changes"}`.
Only changed fields:
- places: `{"places": [{"key": "...", "reading": false, "history_days": 60}]}`
- approvals: `{"post_elsewhere": "lead", "tasks": "either"}`
- time: `{"team_timezone", "work_days", "work_start", "work_end", "nightly_check_at", "digest_on", "digest_day", "digest_time"}`
- limits: `{"ai.daily_budget_usd": 2.0}` (dotted `section.field`)
- style: `{"emoji": false, "follow_up_window_min": 5}`

Answers (all or nothing):
| Code | Body |
|---|---|
| 200 | `{"ok": true, "changed": [{"field", "old", "new"}], "note": "Reading Pricing back to 60 days", "setup": <GET body>}` |
| 400 | `{"error": "Some values are not right", "fields": {"ai.daily_budget_usd": "must be 0 or more"}}` |
| 403 | `{"error": "Only the team lead can change this"}` |
| 409 | `{"error": "Changed meanwhile by Praga: reload", "setup": <GET body>}` (also: own settings file broken) |
| 503 | `{"error": "Teams can't say who you are right now: try again"}` / `"The settings file is in use: try again"` |

## 3. `GET /api/max/setup/changes?as=P`
`{"changes": [{"at": "<iso>", "by_name": "Prince", "screen": "time", "what": "Nightly check", "old": "02:00", "new": "03:00"}]}`
newest first, only what the viewer may see.

## 4. `GET /api/max/plans` (existing) gains
`"decisions": [{"id": 12, "what": "...", "topic": "...", "decided_by_name": "...", "logged_by_name": "...",
"decided_at": "<iso>", "day_text": "Tue 1 Dec", "state": "active|replaced", "replaced_by": 13, "can_remove": true}]`
(removed ones never included).

## 5. `POST /api/max/plans/decisions/{id}/remove`
Body `{"as": "prince", "channel": "<sim channel id>"}`; Max receives `{"why": "asked", "channel": ...}`.
200 `{"ok": true, "removed": 12, "restored": 9}` (`restored` may be null) · 403 not allowed / not in the channel ·
404 unknown · 409 `{"error": "already removed"}`.

## 6. Sim only: `POST /setup/reset` (tests and the simulator's Reset world)
200 `{"ok": true, "places": 2, "limits": [...]}` · 503 `{"error": "The settings file could not be restored (...)"}`
(nothing was reset; the change log stays, so it can be tried again).

## Test ids (`data-testid`)
Setup: `setup-tab`, `setup-step` (+ `data-step` 1-6), `place-row` (+ `data-key`), `place-switch`, `place-history`,
`approval-choice` (+ `data-action`), `time-field` / `limit-field` / `style-field` (+ `data-field`), `save-continue`,
`back`, `field-error` (+ `data-field`), `setup-message`, `review-row` (+ `data-screen`), `review-change`
(+ `data-screen`), `setup-change`. Plans tab: `decision` (+ `data-id`), `decision-remove`, `confirm-remove`,
`cancel-remove`.
