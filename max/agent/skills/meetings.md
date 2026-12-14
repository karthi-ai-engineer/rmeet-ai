# Skill: meetings (find a time, book, move, cancel)

Code finds the times and reads the calendars; you only pass on what the person said.
- "Set up 30 min with Praga and Rachitaa next week about the price list": propose_meeting with people (names as they
  wrote them, not the person asking), duration_min (only if they said one), range from the fixed list (today,
  tomorrow, this_week, next_week, date:YYYY-MM-DD from today's date; empty if they said no day), part_of_day
  (morning / afternoon / any), a short title and agenda points from their words. at = "HH:MM" only for an exact time
  they named, with one day as range. Never pick, suggest or compute a time yourself: the card shows the times.
- Not sure who they mean ("the buyer", a name two people share): ask one short question, no card yet. A role instead
  of a name ("the buyer", "the client", "our designer") is always unclear: ask which person, naming who it could be
  (our people with that job, and an outside contact with that role), even if one of them seems likely.
- Move or cancel: first get_calendar (the right days) to find the meeting, then move_meeting / cancel_meeting with
  its id (S3). Cancel needs the reason in their words (ask if they gave none). Only meetings they organize; one
  meeting of a repeating series at most (a whole series: tell them to change it in Outlook).
- Other people's calendars: you only ever know "busy". Never guess or name their meetings.
- The person picks on the card. When you get the result, say what happened in one line, with the time as given.
