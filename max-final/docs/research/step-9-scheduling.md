# Step 9 research: finding time, booking, moving and cancelling meetings

Date: 3 Dec 2026. Scope: U12 / E-3 ("Set up 30 min with Jacob next week"), plus the calendar reads that U7 and U27
need. Design limits from Karthi: invites go out **as the person who asked** (they are the organizer); Max may read
full calendars; only people inside the company; book / cancel need an L3 card (people, time + time zone, agenda);
limits are settings; working hours already live in `limits.toml` `[time]`. Read first: `02-use-cases.md` U7 U12 U27,
`03-requirements.md` §4.3 §4.5, `05-tools.md` Part 2-3, `09-cards.md` Part 2, `max/clock.py`.

## 1. Recommendation for Max R1

| Question | Recommendation |
|---|---|
| Who finds the slots? | **Code, not the AI and not Microsoft.** The AI only fills `people`, `duration`, `range` (from a fixed list), `part_of_day`, `title`, `agenda`. A plain Python function finds the slots. Same answer every time, testable, works with any model. |
| Which Graph read? | **`getSchedule`** (free/busy + each person's working hours) for other people. **`calendarView`** only for the asker's own calendar (find "my 3 pm with Jacob" to move/cancel, U7 brief, U27 my day). **Not `findMeetingTimes`**: delegated sign-in only (no app permission), Microsoft's own rules, "results may differ over time". |
| What others see | For other people, Max shows only **"busy"**, never their meeting titles, even though it may read them. |
| Permissions | **Application** `Calendars.ReadWrite`, **limited to the team's mailboxes** with Exchange "RBAC for Applications" (management scope or admin unit). Fits "IT installs Max once". Delegated sign-in stays the fallback (open question Q7). |
| Book | `POST /users/{asker}/events` with attendees, `isOnlineMeeting: true`, `onlineMeetingProvider: teamsForBusiness`, HTML body = agenda, **`transactionId` = the approval's "done once" key**. Microsoft sends the invites from the asker. |
| Move | **Change the meeting (PATCH start/end), not cancel + create.** Same meeting, same Teams link and meeting chat, one "updated" notice; people answer again. Cancel + create sends two emails, a new link, and loses the chat. One card: "Move this meeting?" old time → new time. (Changes an earlier decision: Q1.) |
| Cancel | `POST /events/{id}/cancel` with the reason as `comment`. Only meetings **the asker organizes** (Graph refuses others with 400). Not `DELETE` (no reason text). |
| Who approves | **Only the asker** (it is their name on the invite). Other approvers can't book in someone else's name (Q2). |
| Options shown | **3 slots** (already agreed), on different days when possible, plus "Other time" (type a time; code checks it). |
| Race | **Check again at the click.** Still free → book. Taken → do not book; the same card updates: "That time was just taken (Jacob is now busy)" + 3 fresh slots. |
| Recurring | **Out for R1.** Move/cancel **one occurrence** is in (same API calls). Create a series, move/cancel a whole series: "Please do this in Outlook" (Q5). |
| Rooms, outside people, optional attendees | Out for R1 (Teams meetings only; outside addresses blocked as agreed; everyone required: Q6). |

### Slot algorithm (deterministic, in code)

```
find_slots(people, duration, range, part_of_day, now, settings) -> list[Slot]   # people includes the asker
  window   = resolve_range(range, part_of_day, now)            # local days + hours, see §4
  cal      = get_schedule(people, window)                      # busy blocks + working hours per person
  slots    = []
  for day in window.work_days:                                 # team work days, local time zone
    for start in steps(day, step=settings.slot_step_min):      # :00 / :30 (aligned, built with clock.at_local)
      end = start + duration
      skip if start < now + settings.min_notice_min
      skip if not inside window hours or crosses settings.lunch (when lunch_protected)
      skip if not inside EVERY person's working hours (their own time zone; fallback [time])
      skip if anyone is busy / out of office in [start, end)   # tentative: see below
      slots.append(Slot(start, end, tentative=who_is_tentative, back_to_back=who_has_meeting_touching))
  if not slots: slots = tentative_ok_slots()                   # 2nd pass: tentative allowed, labelled
  rank by key = (len(tentative), day, len(back_to_back), start)  # soonest day first; within a day avoid back-to-back
  pick = best slot of each day, up to settings.options (3); fill from next-best if fewer days
  return pick                                                   # times in UTC; card shows team time zone

if empty after both passes:
  1. widen once: + settings.widen_days work days, say so ("Nothing next week; first free time is Tue 9 Dec")
  2. still nothing: "least bad" = slots with the fewest busy people, show WHO is busy (no titles), never auto-book
```

New settings (one `[meetings]` section, starting defaults): `default_minutes = 30`, `slot_step_min = 30`,
`min_notice_min = 120`, `lunch = "12:00-13:00"`, `lunch_protected = true`, `options = 3`, `default_days = 5`,
`widen_days = 5`, `max_people = 15` (fits one `getSchedule` call of 20), `tentative_is_busy = true`.

## 2. Microsoft Graph findings

### 2.1 Which read call

| | `findMeetingTimes` | `getSchedule` | `calendarView` |
|---|---|---|---|
| Gives | Ready slot suggestions + confidence | Busy blocks per person, `availabilityView` string, **working hours with time zone** | Full events (title, body, attendees, responses), recurring ones expanded |
| App permission (no sign-in) | **No** (delegated `Calendars.Read.Shared` only) | Yes (`Calendars.ReadBasic`+) | Yes (`Calendars.ReadBasic`+) |
| Rules | Work hours by default (Mon-Fri 8-17 if unset); free = 100 %, unknown = 49 %, busy = 0 %; sorted by confidence then time; **algorithm changes over time** | None: we apply our own | None |
| Limits | 30 min default duration | **20 people per call, window < 62 days**; interval 5-1440 min; error 5006 above 1,000 entries | Paging; start/end use the offset in the value (not the Prefer header) |
| Privacy | Free/busy only | Titles only if the person shares them | Everything, ignores the person's sharing choices |

Status codes in `availabilityView`: 0 free (also "working elsewhere"), 1 tentative, 2 busy, 3 out of office.
Why not `findMeetingTimes`: needs each person to sign in, gives no lunch / back-to-back / step rules, is not
deterministic, and only Microsoft has it (the simulated Teams and a future calendar would need a copy).

### 2.2 Permissions

| Need | Least permission | Note |
|---|---|---|
| Free/busy of team | `Calendars.ReadBasic` (app) | Via `getSchedule` |
| Read asker's events | `Calendars.Read` (app) | `calendarView`; for "my day", the brief, finding the meeting to move |
| Create / update / cancel as the asker | `Calendars.ReadWrite` (app or delegated) | Organizer = the mailbox the event is created in |
| Limit to some mailboxes | **Exchange RBAC for Applications** (management scope or admin unit) | Replaces the old "application access policies" (deprecation planned). Watch out: a tenant-wide Graph grant in Entra stays on top of RBAC, so IT grants via RBAC only. |

### 2.3 Time zones

- Graph answers in **UTC unless** `Prefer: outlook.timezone="..."` is sent. Max: ask for UTC, store UTC, work out days
  and clock times in the local zone with `clock.at_local` (handles daylight-saving gaps), as Step 8 already does.
- `mailboxSettings` / `getSchedule` give **Windows names** ("Pacific Standard Time") or even a **custom time zone
  object** (bias + rules, see the getSchedule example). Max needs a Windows → IANA map, and a fallback to `[time]`
  when a zone can't be read. `supportedTimeZones` can list IANA names but is delegated only.
- For `start` / `end` of a new event: send UTC or a zone the mailbox supports (check IANA vs Windows in the tenant).
- The card always shows the team time zone; it adds a person's own local time when it differs ("Thu 11:00 team time
  · 10:00 for Priya").

### 2.4 Create, move, cancel, responses

| Action | Facts | Source |
|---|---|---|
| Create | Attendees in the event → **Microsoft always sends the invites** (can't be turned off). `isOnlineMeeting` + `teamsForBusiness` → Graph fills `onlineMeeting.joinUrl`; after that it can't be turned off. Max 500 attendees. `allowNewTimeProposals` is on by default (people can propose a new time in Outlook). | create event, event resource |
| No duplicates | `transactionId`: "avoid redundant POST operations in case of client retries", can't be changed later. Use the approval key. | event resource |
| Move | PATCH `start`/`end`. A time change is a **"full update": attendees must answer again; earlier answers are ignored**. Don't rewrite the body (the Teams join block lives there; removing it turns the meeting offline). One occurrence can't be moved past the next/previous occurrence's day (`ErrorOccurrenceCrossingBoundary`). | update event; Outlook full vs info updates |
| Cancel | Organizer only (attendee → 400 "You need to be an organizer"); optional `comment` goes to all attendees; event goes to Deleted Items; works on one occurrence by its id. Returns 202. | cancel event |
| Responses | `attendees[].status.response`: none, organizer, tentativelyAccepted, accepted, declined, notResponded. Read on demand ("who accepted?"). No webhooks in R1. | event resource |
| Throttling | Outlook: about 4 parallel requests per app per mailbox; 429 + `Retry-After` when exceeded. | throttling limits |

## 3. How others pick slots

| Product | Rules | Options shown | How the user picks | Problems seen |
|---|---|---|---|---|
| **Outlook Copilot** (schedule / auto-reschedule) | Checks attendees' calendars; auto-reschedule only for Busy/OOF conflicts (tentative ignored), within "acceptable days and times", **nearest time to the original**, tries 5 times, 1:1 only, ≤ 5 h, no shared calendars | Reschedule: **1** time, done automatically; chat scheduling: a list | Review time + agenda, then Send | Users report Copilot suggesting **slots that are already booked** (AI reading calendars) |
| **Google Calendar** "Find a time" / Gemini "Suggested times" | No conflicts, time zones, the hours people usually meet; if none fit, looks for the conflict that is **easiest to move** | A few + "More suggestions" | Click one; grid to edit; filter required/optional, rooms | Not for > 8 h, "too many attendees", mobile |
| **Calendly** | Start-time steps (:00/:30), buffers before/after, minimum notice, daily/weekly caps | All open slots (the guest picks) | Guest picks | **Double booking**: "Free" events don't block; tentative blocks by default; wrong calendar checked; shared calendars missed |
| **Reclaim** | Start times :00/:15/:30/:45, decompression buffers, "as close to the ideal time as possible" inside everyone's hours, priorities defend focus time; moves flexible blocks | Link: all open slots | Guest picks; meetings move themselves | When no time fits, can leave the meeting for a person to fix |
| **Motion** | Work hours, buffers, daily cap, preferred times highlighted | Link: open slots | Guest picks | — |
| **Clockwise** | Moved "flexible" meetings to make long focus blocks | — | Automatic | **Shut down 27 Mar 2026** after the Salesforce deal, about one week's notice |
| **Clara** / **x.ai** (email assistants) | Clara: proposes **3 times**, then handles replies; early on humans checked the work | 3 | Reply by email | x.ai closed in 2021; Clara's threading got lost after many reschedules |
| **Calendar.help** (Microsoft Research 2017) | Fixed workflows split into small tasks; automatic when possible, people for odd cases | — | Email | Time zones and mixed calendar systems were the hard part |

**What this means for Max**
- **The maths belongs in code.** Copilot's "already booked" complaints are exactly what happens when an AI reads
  calendars. Calendly, Reclaim and Motion all use fixed rules: step, buffer, notice, cap.
- **3 options** (Clara, our agreed design) is right for a chat card; one auto-picked time only works for automatic
  rescheduling, which Max does not do.
- **Never move other people's meetings or focus blocks by itself** (Clockwise / Reclaim style). Focus time made
  in Outlook / Viva shows as busy and is respected like any meeting.
- **Double booking** comes from stale or wrongly read free/busy → check again at the click (§5), treat tentative as
  busy by default, read the default calendar of every person.
- **Time zone mistakes** come from name formats and daylight saving → UTC inside, IANA zones, `at_local`, tests
  across a daylight-saving change.
- **Rooms** auto-accept or decline by their own rules: a separate problem, out of R1.

## 4. Slot algorithm details

**AI output (structured, validated by code):** `people` (names → resolved to inside-company addresses by code),
`duration_min` (default setting), `range` ∈ {`today`, `tomorrow`, `this_week`, `next_week`, `date:YYYY-MM-DD`,
`from:… to:…`, `none`}, `part_of_day` ∈ {`morning`, `afternoon`, `any`}, `title`, `agenda`.

| Phrase → range | Window (team time zone, work days only) |
|---|---|
| none given | next `default_days` work days from now + notice |
| today / tomorrow | that day (if not a work day: say so, offer the next work day) |
| this week | now → last work day of this week; if empty (e.g. Friday afternoon): say "this week is full", widen to next week |
| next week | Monday → last work day of next week |
| morning / afternoon | work start → lunch start / lunch end → work end |

**Hard rules:** inside everyone's working hours (each in their own zone); nobody busy/OOF; after now + minimum
notice; aligned to the step; not across lunch (if protected); inside the window. **Soft (ranking only):** tentative
people, back-to-back meetings (a meeting ends at the slot start or starts at its end). **Tie-break:** earlier start.
**Variety:** best slot per day for up to 3 days, so people get real choice.

**"Other time" typed by the user** ("Thursday 4 pm"): code checks it with the same hard rules and says exactly what
breaks ("Jacob is busy then", "after Priya's working hours") before it may go on the card.

## 5. Race conditions (slot taken before approval)

| Step | What Max does |
|---|---|
| Card posted | Store the slots, the attendee list and the approval key; the card expires per `[approvals] expire_after_h`; a slot already in the past can't be picked. |
| Click "Book" | **Re-run `getSchedule` for the chosen slot only** (all people, organizer too). |
| Still free | Create with `transactionId` = approval key → a double click or retry can't make two meetings. Card becomes "Booked · Thu 4 Dec 11:00-11:30 (team time) · Join link". |
| Taken | Don't book. Update the **same card**: "That time was just taken: Jacob is now busy. New options:" + 3 fresh slots. No AI call needed. |
| Move / cancel | Before PATCH / cancel: re-read the event; if it changed (time, organizer, already cancelled), say so and stop. |

## 6. Recurring meetings

**Out for R1, except one occurrence.** Reasons: patterns and exceptions are the hardest part of calendars (Graph
sends one email per changed instance when a series changes; the crossing-boundary error); Copilot's own
auto-reschedule limits series too; U12 is about one-off meetings. Moving or cancelling **one** occurrence uses the
same calls (occurrence id) and is in. Creating a series or changing a whole series → "Please do this in Outlook".

## 7. Sources

- findMeetingTimes: https://learn.microsoft.com/en-us/graph/api/user-findmeetingtimes?view=graph-rest-1.0
- getSchedule: https://learn.microsoft.com/en-us/graph/api/calendar-getschedule?view=graph-rest-1.0
- getSchedule vs findMeetingTimes, limits (20 people, < 62 days): https://learn.microsoft.com/en-us/graph/outlook-get-free-busy-schedule
- calendarView: https://learn.microsoft.com/en-us/graph/api/user-list-calendarview?view=graph-rest-1.0
- Create event (invites always sent, transactionId, Teams meeting): https://learn.microsoft.com/en-us/graph/api/user-post-events?view=graph-rest-1.0
- Event resource (transactionId, onlineMeeting, 500 attendees): https://learn.microsoft.com/en-us/graph/api/resources/event?view=graph-rest-1.0
- Update event (body keeps the Teams block, occurrence boundary): https://learn.microsoft.com/en-us/graph/api/event-update?view=graph-rest-1.0
- Cancel event: https://learn.microsoft.com/en-us/graph/api/event-cancel?view=graph-rest-1.0
- Full vs informational updates (time change = answer again): https://learn.microsoft.com/en-us/previous-versions/office/developer/office-2007/bb820965(v=office.12)
- RBAC for Applications: https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac ·
  old policies: https://learn.microsoft.com/en-us/exchange/permissions-exo/application-access-policies
- Time zones: https://learn.microsoft.com/en-us/graph/api/outlookuser-supportedtimezones ·
  https://learn.microsoft.com/en-us/answers/questions/1106152/the-data-format-of-timezone-field-in-mailboxsettin
- Throttling: https://learn.microsoft.com/en-us/graph/throttling-limits
- Copilot reschedule: https://support.microsoft.com/en-us/topic/automatically-reschedule-events-b07da559-387e-4b95-92eb-8c8f0be065a7 ·
  schedule with Copilot: https://support.microsoft.com/en-US/Outlook/schedule-a-meeting-using-copilot ·
  user reports: https://techcommunity.microsoft.com/t5/microsoft-365-copilot/effortless-scheduling-with-copilot-transform-email-threads-into/ba-p/4358034
- Google: https://support.google.com/calendar/answer/16690875 · https://9to5google.com/2016/04/27/google-calendar-find-a-time/
- Calendly: https://help.calendly.com/hc/en-us/articles/1500004754122 · https://calendly.com/help/why-isnt-my-outlook-calendar-integrating-with-calendly
- Reclaim: https://help.reclaim.ai/en/collections/3523036-settings · https://reclaim.ai/features/smart-meetings
- Motion: https://www.usemotion.com/help/time-management/booking-links/reference-booking-links/availability-and-scheduling-rules
- Clockwise shutdown: https://doodle.com/en/clockwise-is-shutting-down-what-to-do-next-in-2026/
- Clara: https://www.claralabs.com/blog/the-scheduling-scenarios-that-trip-up-most-ai-tools-and-how-clara-handles-them ·
  x.ai: https://www.usecarly.com/blog/calendly-vs-xai/ (secondary source)
- Calendar.help: https://www.microsoft.com/en-us/research/publication/calendar-help-designing-workflow-based-scheduling-agent-humans-loop/

Not confirmed (check in a real tenant): Teams link creation with app permission in our tenant; whether new-event
`start`/`end` accept IANA names; current per-mailbox throttling numbers.

## 8. Open questions for Karthi

1. **Move = change the meeting (PATCH)** instead of cancel + create? Same link and chat, one notice. (Recommend yes.)
2. **Only the asker may approve** a booking / move / cancel in their name? (Recommend yes.)
3. **Tentative = busy** for the first choice, allowed only as a labelled fallback? (Recommend yes.)
4. **Lunch 12:00-13:00 protected** by default (a setting)? Avoid back-to-back as a ranking rule, not a hard rule? (Recommend yes to both.)
5. **Recurring out of R1**, but move/cancel one occurrence in? (Recommend yes.)
6. **Everyone required** in R1 (no optional attendees, no rooms)? (Recommend yes.)
7. **Permissions:** application permission limited by RBAC to the team's mailboxes (IT once), or each person signs in once (delegated)? (Recommend application + RBAC.)
8. **Book over a conflict** only when the asker picks a "least bad" slot that clearly shows who is busy? (Recommend yes; never automatic.)
