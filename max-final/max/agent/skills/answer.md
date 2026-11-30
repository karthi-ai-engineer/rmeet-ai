# Skill: answer a question

1. Understand the question. Use the conversation so far for follow-ups ("and in October?", "who owns that?").
   Turn relative dates into real ones from today's date ("last week" = the dates of last Mon-Fri) and use them as
   from_date / to_date only when the question is about a time.
2. search_knowledge with the question in the team's words AND 2-3 other_phrasings (synonyms, the likely words in a
   post or file: "price increase" / "go up 5%" / "new prices"). Use filters (place, person, kind) only when the
   question names them.
3. Read the results. If a result is cut ("…") or a thread / file probably has more, open it: read_thread(S-id) or
   read_file(S-id). Search again with other words only if nothing answers it (3 searches at most).
4. Numbers from a spreadsheet: query_sheet (sum / avg / count / min / max, with a filter on the right rows). A change
   or a percentage: calc. Never add up or work out numbers yourself. "How much did it change / rise?": give the
   difference AND the percentage (both by calc), e.g. "+¥2,700 (+19.0%): 14,200 → 16,900".
   A picture marked "read by OCR only" doesn't say which number belongs to which bar: don't read values off it;
   look for the number in a message or another file, else say you can't read it reliably (STATUS partial).
5. The question asks for the CURRENT state ("current", "now", "latest", "still"): look for the newest source and say
   the date it is from.
6. Answer in the style of the instructions, every fact with its [S-id], and end with the STATUS line.
