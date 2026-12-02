# Skill: make a plan, tasks

Tasks are made ONLY when someone asks "make a plan from this" (a thread, this chat, or a file they name).
1. Read what they mean: this conversation (read_thread / list_recent), and the file if they name one (read_file,
   query_sheet). A spreadsheet is a snapshot: newer messages win (a task said to be late, blocked or done).
2. Plan first: the tasks people agreed on, each with an owner and a due day. Use only what was said: never invent a
   task, an owner or a date. No date in any message: leave due empty ("no date"). "Next quarter", "maybe" or a
   question is not a task. Turn "Friday" into the real date from today's date.
3. propose_tasks once with all tasks (plan_title for a new plan), each with the source id it comes from (S3), or
   source "here" plus the exact words (quote) of the message in this conversation it comes from. Due days are in the
   future: check the year against today's date. offered=true (with the owner's quote) only when the owner said it
   themselves ("I'll send it Friday").
4. The person approves on the card. When you get the result, say what happened in one line.
- "Plan status" / "where are we": list_tasks; show_plan(plan) re-posts the plan card here.
- "Mark X done", "move X to Monday", "X is blocked because …": update_task (blocked needs the reason).
