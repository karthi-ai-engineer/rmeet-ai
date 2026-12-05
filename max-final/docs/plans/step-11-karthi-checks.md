# Step 11: what only Karthi can do (about 1 hour in total)

> **5 Dec 2026: done by Claude on Karthi's instruction** ("you do all"): results in `step-11.md` → "The last
> checks", details in `step-11-review-for-karthi.md`. Karthi may still redo any of them himself. For the played
> day, make the plan in a channel (e.g. Product Planning > New models), not a group chat: the weekly digest only
> covers channel plans.

R1 is signed off only after these three. Everything else in Step 11 runs without you.

## 1. Spot-check 25 new questions (~20 min)
Open `world/facts.yaml`, find each id under `facts:` and check: is the question something a person would really
ask, and is `a` (the expected answer) right? Write any change you want next to it (or tell Claude).
Picked by the second AI reviewer as the trickiest (5 Dec 2026):

F205, F219, F223, F229, F232, F238, F239, F244, F250, F252, F254, F268, F273, F276, F278, F288, F298, F304, F309,
F313, F316, F318, F319, F320, F324

If time allows (traps and computed answers): F321, F325, F326, F327.

The reviewer's findings (all fixed on 5 Dec before the first real round): F288 (spec v1 is visible: now a version
question), F250 (107 x 13 = 1,391), D02 ("a week later", not 5 days), F320 / F324 / F205 / F298 reworded so a right
answer can't be marked wrong, plus 18 small wording fixes. Questions for you: F309 / F312 treat an account number
and a cost centre as "not shareable here" in a shared chat: keep, or pick more sensitive items?

## 2. Mark 40 answers the AI judge scored (~20 min)
After the first real round, `tests/judge_marks.yaml` holds 40 answers with `karthi: null`. For each one write
`karthi: true` (right) or `karthi: false` (wrong). The judge must agree with you on at least 85%, else its numbers
don't count for R1 (`[quality] judge_agree`).

## 3. Your scripted working day (~20 min, ≤ $0.20)
`python run.py start`, open http://localhost:5100 and play the R1 day: morning brief → a question → an email →
a plan → a chase → the weekly digest (details in `HANDOVER.md`, "Try it"). Then `python run.py stop`.
