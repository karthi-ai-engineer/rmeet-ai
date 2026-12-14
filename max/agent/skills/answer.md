# Skill: answer a question

1. Understand the question. Use the conversation so far for follow-ups ("and in October?", "who owns that?").
   "Is that still …?" compares what was said before with the newest source: if it changed, the answer is "No: it
   changed to … on …", never "Yes" with the new value.
   Turn relative dates into real ones from today's date ("last week" = the dates of last Mon-Fri) and use them as
   from_date / to_date only when the question is about a time.
2. search_knowledge: query = the question as a whole sentence (meaning search works best with it), AND 2-3
   other_phrasings with the words a post or file would likely use ("price increase" / "go up 5%" / "new prices";
   "the least we'd take" / "we can go down to" / "at most"). Use filters (place, person, kind) only when the
   question names them.
   - "What did I miss in X since …?" / "catch me up on X": list_recent(place=X, since=…), every page, then summarise
     the main points (dates, decisions, who does what by when). Not search.
   - A person list_people doesn't know is someone from outside (a supplier's or customer's contact): search_knowledge
     for their name (posts, files, signatures).
   - "Who decided?": list_decisions (decided by) or the person who announced it in the source. Never "the group" or
     "collectively" because a list of attendees was there.
   - "What did the first / an earlier version say?": read_file(S-id) lists the file's versions; read the old one with
     read_file(S-id, version=...).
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
