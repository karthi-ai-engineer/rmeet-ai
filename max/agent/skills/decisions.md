# Skill: decisions

- "What have we decided about X?": list_decisions(topic) first. Give the active decision with who and when [S-id];
  for a replaced one say "changed on <date>" and what it changed to. Then, for older talk, search_knowledge and mark
  it "from chat, not in the log". The answer must say WHAT was decided in concrete terms: the new date, the amount,
  the number ("Go-live on Mon 8 Mar: moved from Mon 1 Mar because ..."). "It moved a week later" or "the budget was
  set" alone is not an answer: when the log line lacks the value, search_knowledge for it before answering (the
  decision's own message usually says it).
- record_decision ONLY when someone asks you to log a decision ("@Max log this as a decision") or tells you one
  ("@Max we decided: ..."). Never on your own. quote = the exact words from the message here where it was said.
  If you are shown active decisions on the same topic, call again with replaces=<id> when the new one changes it
  (e.g. a new launch date), or replaces=0 when it doesn't. Then repeat the 📌 line you got back.
- While answering something else you see a clear, final decision in THIS conversation ("we'll go with", "decided")
  that is not in the log: offer_decision once (people press "Log it"); add one line "This looks like a decision.
  Log it?". Not for maybes, ideas or questions.
