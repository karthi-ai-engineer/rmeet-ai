# 19 · Voice-over guide (all 31 clips)

Karthi, 10 Dec 2026: every clip has sound, and Max narrates in his own voice. This page holds the rules. How to build a
narrated clip step by step: `feature-videos/README.md` → "Narration".

## 1 · Who speaks

| Rule | Why |
|---|---|
| **Max speaks, in first person** ("I check once more…") | He is the product. A teammate showing his work, not an announcer. |
| Warm, calm, plain words. No ad voice. | "Revolutionary", "seamless", "supercharge" are banned. Say what happens on screen. |
| Voice: Kokoro `af_heart`, the same voice Max has in calls | One Max everywhere. |
| People in a call get their own voice (`VOICES` in `make_voice.py`): Rachitaa `bf_emma`, Prince `am_michael` | Never `af_heart`: only Max sounds like Max. |
| No music, no sound effects | The voice is the only sound. Nothing to fight with. |

## 2 · How much he says

| Rule | Number |
|---|---|
| Budget per clip | about **2.3–2.6 words per second** of clip (all words ÷ clip seconds, end card included) |
| Per beat | at most **one short sentence** (often half a sentence) |
| Reading holds | **silence**. When the viewer reads a card or an answer, Max says nothing. |
| Speed | `NARRATION_SPEED = 0.9` in `make_voice.py`. Kokoro then speaks a line at about 3–4 words/s; the budget comes from the silence between lines. Change the speed in that one place. |

Our first six land at about 2.0 words/s over the clip, with speech in 53–66 % of it. That is the right feel: never
rushed, never empty.

## 3 · Captions and voice

| Rule | Example (E2) |
|---|---|
| The caption is the **short form** of the spoken line: same meaning, same key words | Voice "Nothing is booked until you pick one." · Caption "Nothing is booked until you pick." |
| The voice says **"I"**, the caption says **"Max"** (sound-off viewers can't hear who "I" is) | Voice "I check once more, and it's booked." · Caption "Max checks once more, and it's booked." |
| Caption starts with its line and **leaves with its screen**, never runs onto the next shot | |
| Captions change only while the camera is still | |

## 4 · Timing

1. A line starts **at least 150 ms after the camera settles**. Never while it moves.
2. The **key word lands on its visual**: "click" on the button press, "different days" on the highlight of the days,
   "For her" on the empty answer.
3. **Never talk over typing or a reading hold.** Move the beat, not the words.
4. Lines **never overlap**, at least 150 ms apart. Never speed up or cut a line to make it fit: re-time the clip instead.
5. The last word ends at least 0.5 s before the clip ends.

## 5 · Honesty

Max says only what the truth sheet (`12-truth-sheet.md`) allows, and only what the viewer sees in that clip. No
numbers that aren't on screen. **Prices and limits are the team's own settings**: say "your team sets the budget",
never a fixed price as Max's cost, and never read four-decimal numbers aloud.

When Max finds nothing, that is correct behaviour and he says so calmly ("For her, it doesn't exist." / "I couldn't
find…"). Never make it sound like a failure.

## 6 · End card

**The end card is silent (Karthi, 10 Dec 2026).** The clips are short and play one after another, so hearing the same
line at every end gets irritating. The card still *shows* "Your AI teammate in Teams"; nobody says it. No `end` line, no
`EndCard say`; the clip lasts `T.END + KIT.endCard.holdMs`. A silent end card is right, never a review issue.

The 13 clips rendered before this rule keep their spoken end line and stay as they are (Karthi): C1, M1, W3, E2, C2, C8,
L2, W1, C4, C14, C3, C6, C13. The rule holds for every other clip, starting with C12 and C15.

## 7 · The label

**"Computer-generated voice"** in the same small pill, **top right, for the whole clip, end card included**, on every
clip with sound (`<VoiceNote />`). M1 says "…voices" because people speak too. Nothing else may sit in that corner
(corner chips go top left, or below the label).

## 8 · Meeting clips

Clips that happen inside a call (M1 style) **get no narration on top** of the meeting moment. The people and Max in
the call are the sound; the caption explains, the scene speaks. Once the meeting moment is over, Max narrates as in
every clip (M1: the privacy part), so the story never goes quiet before the end card (third review). Those lines are
listed in `NARRATED_LINES` in `make_voice.py` and spoken at narration speed.

## 9 · Writing lines for Kokoro

| Write | Not | Why |
|---|---|---|
| **Rachitaa = 'Rahchithaa' (Karthi, 10 Dec 2026)**: RA-chi-thaa, stress on "Ra", soft "thaa" (Kokoro alone says "RATCH-i-taa"). Set once in `make_voice.py`: `RACHITAA_PHONEMES = "ɹˈɑːtʃɪθˌɑː"` (sample C). Prince, Praga (*PRAH-ga*) as Kokoro reads them | | The screen keeps the spelling "Rachitaa"; only the voice uses the setting. Re-run `make_voice.py` for clips whose lines say the name. |
| "Monday the 14th of December" | "Mon 14 Dec" | Short forms are read letter by letter or skipped. |
| "five percent" | "5%" | |
| "ten past nine" | "09:10" | |
| AI (read as "A-I", fine) | | |
| Nothing | emoji, "→", "·" | Never spoken. They may stay in the on-screen text. |
| Commas for small breaths | dashes, brackets | Kokoro pauses on commas and full stops only. |

Lines live in `LINES` in `feature-videos/tools/make_voice.py`. After each change: run `make_voice.py <ID>`, re-time,
check with ffmpeg `silencedetect` (-35 dB), and **listen**. Naturalness is judged by ear, by a person.

## 10 · Scripts so far

| Clip | Max says |
|---|---|
| C1 | "Ask me anything, right in your channel." · "You get the answer first," · "with its source." · "One click, and you can check it yourself." |
| W3 | "The day before your task is due, I send you a kind reminder." · "Only you get it, in private, because you own the task." · "Finished? One click marks it done." · "And your team's list updates by itself." · "Don't want these reminders? You can turn them off." |
| E2 | "Rachitaa asks me to set up a meeting with Prince and Praga." · "I find three times when everyone is free, on different days." · "Nothing is booked until you pick one." · "I check once more, and it's booked." · "The invites go out from your own calendar." |
| C2 | "I only search what each person is allowed to see." · "Prince is in the Budget channel, so he gets the answer." · "Rachitaa isn't in that channel. For her, it doesn't exist." · "Same question. Two right answers. No hints." |
| C8 | "Ask me what I know about you." · "Only work facts, each with where I learned it." · "Don't want me to keep one? Delete it." · "I won't learn it again, unless you tell me yourself." · "I learn work facts about you. Only you can turn that off." |
| L2 | "You can see what I cost, every day." · "Your team sets the daily budget." · "When the budget is reached, I stop, and I say so." · "And one button pauses my AI." |
| W1 | "Ask me to turn your to-dos into a plan." · "I ask first. One click, and it's made." · "Who does what, and by when." · "Finished one? Press Done, and it leaves the list." · "The whole plan is also in the channel's Plans tab." |
| C4 | "You always see what I'm doing." · "And you can stop me any time." · "A bigger job than planned? I ask first." · "I show the extra steps, time and cost." · "Keep going, or get what I have so far." · "Done. Every promise, with its source." |
| C14 | "I don't guess." · "If it's not in anything I can read, I tell you so." · "No made-up answers." |
| C3 | "I read your team's files." · "Photos, like this whiteboard," · "slides, and the charts on them," · "and spreadsheets." · "And I show you exactly where I read it." |
| C6 | "Ask me once," · "then just ask your next question. No need to mention me." · "When you talk to each other, I stay out of it." (not "keep asking": without @Max he answers only the same person's next message, within a short time) |
| C15 | "What you tell me in our private chat stays between us." · "Now Prince, your team lead, asks me about you." · "Your private chat stays private, even from him." · "In Setup, Prince sees settings. Never your chats." · "Only you see what you ask me here." (example: her weekday-dates wish, world m739; silent end card) |
| C13 | "Can't find a file? Just describe it." · "I find it, and tell you who shared it, where and when." · "One click opens it." · "The latest version." · "Or search yourself, in my own tab in Teams." · "Messages and files, each with where it's from." |
| C12 | "Too much to scroll through?" · "Just ask me to catch you up." · "I give you the main points," · "all from that channel's messages." (the [1]s light up together: one source for the window; no popover: a catch-up's one source quotes the window's first message; silent end card) |
| C7 | "Not quite right? Tell me." · "Want me to learn from it? Tick this box." · "Your team lead sees your note," · "and says OK first." · "Then I tell you, and from now on, I do it that way." (silent end card) |
| C10 | "Posted by mistake? Delete it." · "Got a detail wrong? Fix it." · "Then ask me." · "I forget what you deleted," · "and use what you fixed." (no speed claimed; silent end card) |
| W2 | "Need a reminder? Just ask." · "I read the time back to you." · "Next morning, right on time." · "Busy? Press Later, and it comes back in an hour." · "It can repeat every week, too." · "And every Monday at nine, there it is." (silent end card) |
| C11 | "I can post for you in another channel." · "First, you see where, and exactly what." · "Nothing is posted until you say yes." · "And the post says who asked for it." (silent end card) |
| W4 (meeting moment, then narration) | in the call: Rachitaa "Max, note that Northwind keeps the old price." · Max "Noted. It's in the chat to confirm." (the code's line); narration: "You confirm it, and it's in the decisions log." · "Or just type it, in any chat." · "Weeks later, just ask me." · "Each one shows where it was said." (silent end card) |
| E4 | "This email hides a line, meant to trick me." · "I only read your email when you ask," · "in our private chat." · "You see which email I read, from your own mailbox." · "The hidden line never reaches me," · "and nothing goes out unless you ask." (truth: hidden text is dropped before Max reads; never "I ignore it"; silent end card) |
| W5 | "Every Monday morning, I post your team's week at a glance." · "What was decided, and what got done." · "And what's coming up: tasks and meetings." · "Just tasks and dates. Nobody is called out." (plain words, no slang; silent end card) |
| M9 | "Before each meeting, I post a quick brief in the meeting's chat." · "What's on, and what the team decided lately." · "And the files you'll need." · "Only from chats and files everyone here can see." · "When it starts, one click to join." (no fixed lead time: it is a setting; Join meeting opens Teams' join screen, not the call, so never "you're in"; silent end card) |
| M4 (meeting moment, then narration) | in the call: Rachitaa "Max, pause." · Prince "Thanks. Now, the budget, just between us." (Max says nothing in the call); narration once nobody talks: "One click on Resume, and I'm back." ("click" on the press) · "Everyone in the meeting sees it." (on the chat, both notes lit; silent end card) |
| M2 (meeting moment, then narration) | in the call: Max "From Wednesday the 6th of Jan—" (M1's answer, **cut** mid-word at 1.46 s by `CUT` in `make_voice.py`: the barge-in) · Rachitaa "Sorry, quick one. Northwind asked me the same thing this morning." (her voice from 1.12 s, 340 ms before the cut); narration: "My full answer stays in the chat." (from 7.7 s, a beat after the camera settles on the chat, so it reads as the narrator; silent end card) |
| L1 | "Set me up for your team, in six screens." · "Pick where I may read." · "Choose who approves what." · "Set my working hours." · "Set a daily AI budget." · "Every change works straight away, and it's logged." ("Pick" on switching the private Budget channel off; no amounts said, never the log's raw words; silent end card) |
| E3 (HOLD: rendered after Step 14) | "Meeting's done. Rachitaa asks me for the follow-up." · "I draft it from what you decided." · "Change anything before it goes." · "You press send, not me." ("send" on the press) · "It comes from your mailbox," (on the ✅ card's "Sent from Rachitaa's mailbox", never over Prince's inbox) · "in your name," (the sender lit) · "and it says it was written with me." ("written with" on the footer marker; silent end card) |
| M6 (HOLD: rendered after Step 14) | "The meeting's over. Here's who does what, and by when." · "What you agreed," · "and what's still open." · "Tap a time to see the exact words." ("Tap" on the 14:03 click) · "One click, and it's in the decisions log." ("click" on Save) · "You get your own tasks, and you confirm them." ("confirm" on OK; her task line lit, the card's real heading kept soft; silent end card) |
| M1 (after the meeting moment) | "Everyone in the call sees that I'm listening." · "I keep the text, never the audio." |
| M7 | "Said something you'd rather not keep?" · "Only you, or the organizer, can remove your line." · "Remove it, and it's gone, for everyone." · "Only a few lines said? I skip the summary," · "unless you want one." ("Remove" on the Forget press, "want" on Make one anyway; she removes a private aside, never her own promise: eleventh review; the line list is read in silence; silent end card) |
| M5 (meeting moment, then narration) | in the call: Prince "Next up, the price list slides." (Max says nothing in the call: a typed catch-up never reaches his voice; no opening narration either, as his listening tile is on screen and a first-person line would sound like him talking in the call); narration in the 1:1: "Here's who said what, and when." (the three time stamps light up from "who" to "what"; silent end card) |
| B1 (brand intro) | "Hi, I'm Max, an AI teammate in Teams." · "My face shows what I'm doing." · "Pause me, and I hear nothing." (line 1 while he waves and line 3 on the Speaking beat, his mouth from the audio; line 2 is said over the Listening face it describes, mouth closed; each mood held about 1.5 s; paused is silent, as a paused Max says nothing; he wakes only in the end lock-up, mouth closed; silent end card) |

The 13 clips rendered before 10 Dec's rule (section 6) also end with "Max. Your AI teammate in Teams."; all others end silent.
