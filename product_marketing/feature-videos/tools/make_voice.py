r"""Make a clip's sound files: the spoken lines, each in its speaker's voice (the local voice: Kokoro ONNX, en-us, the
same call as voice/server.py; Max = af_heart as in the product, people get their own clearly different voice, see
VOICES) and, for meeting clips, the "Max heard you" chime (the simulator's two-note chime, rebuilt sample by sample
from teams_sim/web/src/call/audio.ts). Light, local, no network.

Two kinds of clip (rules: ../website/research/19-voiceover-guide.md):
- meeting clips (M1): the voices are inside the scene (Rachitaa asks, Max answers in the call), speed 1.0 as in the
  product, + the chime;
- narrated clips (C1, W3, E2, C2, ...): Max tells the viewer what happens, first person, at NARRATION_SPEED, and ends
  with a silent end card (Karthi, 10 Dec 2026); only the clips in SPOKEN_END (made before that rule) say END_LINE on
  it. No chime, no music.
A line can be cut off mid-word (M2's barge-in): see CUT.

  ..\..\.venv\Scripts\python.exe tools/make_voice.py M1
  ..\..\.venv\Scripts\python.exe tools/make_voice.py C1 W3 E2 C2      # several at once

Writes public/audio/<clip>/<id>.wav (mono PCM16, 48 kHz) and src/clips/<clip>.audio.json: per file its length (ms),
the speaker and voice, the sentence spans (ms, from the pauses in the voice) and a level envelope (RMS per 10 ms, the
simulator's measure). The clip reads the JSON, so lips, speaking rings, mic bars and subtitles follow the real audio
(still a pure function of t). Every voice in a clip is computer-generated: the clip says so in its corner label.
"""
from __future__ import annotations

import json
import sys
import wave
from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent.parent
MODELS = HERE.parent.parent / "voice" / "models"
RATE = 48_000

# Who speaks with which Kokoro voice. Max = af_heart (the product's voice, voice/server.py). Rachitaa = bf_emma: a
# natural female English voice that is clearly not Max's (British, lower: median pitch ~185 Hz vs af_heart ~202 Hz;
# af_bella sounded the most natural after af_heart but has the same accent and pitch, so viewers could mix them up).
# Prince = am_michael: the most natural male Kokoro voice (am_fenrir / am_puck are rougher; bm_george is British like
# Rachitaa), clearly not Max (male, much lower).
VOICES: dict[str, str] = {"max": "af_heart", "rachitaa": "bf_emma", "prince": "am_michael"}

# Narration speed. Kokoro's speed only scales its own predicted durations (no time-stretch), so the voice stays natural.
# Measured on the narration lines (af_heart): 1.0 = ~3.8 words / ~4.8 syllables per second of speech, quick for a
# voice-over; 0.9 = ~3.5 words / ~4.4 syllables per second, a calm explainer pace, still clearly the same voice.
# Lower than ~0.85 the gain is small (Kokoro barely slows further) and pauses stretch first.
NARRATION_SPEED = 0.9
# How Max says "Rachitaa" (Karthi: RA-chi-thaa, stress on "Ra" as in "rah", then "chi", then a soft "thaa").
# None = Kokoro's own reading, ɹˈætʃɪtˌɑː ("RATCH-i-taa", wrong). Otherwise the IPA Kokoro speaks for the name; the
# text, captions and subtitles keep "Rachitaa". Candidates to listen to: public/audio/samples/rachitaa-A/B/C.wav
# (make_voice.py --samples). To apply the pick: set it here, then run make_voice.py on the clips whose lines say the
# name (C2, E2; M1's lines don't say it).
RACHITAA_PHONEMES: str | None = "ɹˈɑːtʃɪθˌɑː"   # Karthi, 10 Dec 2026: sample C, the respelling "Rahchithaa"
SAMPLES = {  # candidate: (IPA for the name, how it was made)
    "A": ("ɹˈɑʧitɑ", "IPA /ɹˈɑʧitɑ/ (rah-chi-taa)"),
    "B": ("ɹˈɑʧiθɑ", "IPA /ɹˈɑʧiθɑ/ (rah-chi-thaa, English th)"),
    "C": ("ɹˈɑːtʃɪθˌɑː", 'respelling "Rahchithaa" (Kokoro reads it ɹˈɑːtʃɪθˌɑː)'),
}
SAMPLE_LINE = "Rachitaa asks me to set up a meeting."
# Max's end-card line (the card shows "Max" and "Your AI teammate in Teams" at the same moment). The end card is silent
# (Karthi, 10 Dec 2026: the same line after every short clip gets irritating); only the 13 clips finished before that
# rule keep it. make() drops END_LINE for every other clip, so a new clip never gets it.
END_LINE = ("end", "max", "Max. Your AI teammate in Teams.")
SPOKEN_END = {"C1", "M1", "W3", "E2", "C2", "C8", "L2", "W1", "C4", "C14", "C3", "C6", "C13"}
# Clips with the call's "heard" chime (meeting clips only; narrated clips have no sound effects).
CHIME = {"M1"}
# Lines cut off mid-word (a barge-in, M2: someone starts talking and the call drops the rest of Max's voice at once,
# max/calls/service.py _barge): clip -> {file id: ms into the file where the voice stops}. make() renders the WHOLE line
# (so the words keep their natural timing), keeps the first <ms>, fades the last CUT_FADE_MS to silence (no click) and
# writes that as the file; its JSON entry gets "cut": {"at", "fadeMs", "fullMs"} and its envelope ends at the cut. The
# clip reads "cut.at" for the moment he stops (M2: T.CUT = T.M_AT + cut.at), so the sound and the picture share one number.
CUT: dict[str, dict[str, int]] = {"M2": {"answer": 1400}}   # M2: inside "Jan…" (Jan ≈ 1200-1450 ms in the file)
CUT_FADE_MS = 15

# What each clip says: (file id, speaker, words). Meeting clips: the script's words (10-video-scripts.md v4); Max's
# answer is "expected, AI words" and says what the chat answer says (viewer review 16: chat and voice must match).
# Narrated clips: Max's voice-over (research 19); the clip's captions are the short form of these lines.
LINES: dict[str, list[tuple[str, str, str]]] = {
    "M1": [
        ("question", "rachitaa", "Max, when do the new prices start?"),
        ("one-moment", "max", "One moment."),
        ("answer", "max", "From Wednesday the 6th of January, all desktop models go up five percent. "
                          "Quotes sent before Friday the 11th of December keep the old price."),   # month said: review 16, 3rd
        # after the meeting moment, Max narrates the privacy part (review 16, third review), then the end line
        ("notice", "max", "Everyone in the call sees that I'm listening."),
        ("keep", "max", "I keep the text, never the audio."),
        END_LINE,
    ],
    "M2": [   # meeting moment (in-scene voices, speed 1.0; Max's answer is CUT, see CUT), then Max's narration
        ("answer", "max", "From Wednesday the 6th of January, all desktop models go up five percent."),   # M1's answer
        ("interrupt", "rachitaa", "Sorry, quick one. Northwind asked me the same thing this morning."),
        ("kept", "max", "My full answer stays in the chat."),
    ],
    "M4": [   # meeting moment (in-scene voices, speed 1.0; Max says nothing in the call), then Max's narration
        ("pause", "rachitaa", "Max, pause."),
        ("budget", "prince", "Thanks. Now, the budget, just between us."),
        ("back", "max", "One click on Resume, and I'm back."),   # "Resume": the button's own word (tenth review)
        ("sees", "max", "Everyone in the meeting sees it."),
    ],
    "L1": [   # Prince sets Max up; budgets are the team's own setting, no amounts; never the raw log words
        ("open", "max", "Set me up for your team, in six screens."),
        ("read", "max", "Pick where I may read."),
        ("approve", "max", "Choose who approves what."),
        ("hours", "max", "Set my working hours."),
        ("budget", "max", "Set a daily AI budget."),
        ("logged", "max", "Every change works straight away, and it's logged."),
    ],
    "E3": [   # HOLD clip (rendered after Step 14). She presses send, never Max; footer "— Written with Max"
        ("open", "max", "Meeting's done. Rachitaa asks me for the follow-up."),
        ("draft", "max", "I draft it from what you decided."),
        ("edit", "max", "Change anything before it goes."),
        ("send", "max", "You press send, not me."),
        ("mailbox", "max", "It comes from your mailbox,"),   # over "Sent from Rachitaa's mailbox" (eleventh review)
        ("name", "max", "in your name,"),                    # over the inbox's sender "Rachitaa"
        ("written", "max", "and it says it was written with me."),
    ],
    "M6": [   # HOLD clip (rendered after Step 14); after the meeting: Max narrates only
        ("l1", "max", "The meeting's over. Here's who does what, and by when."),
        ("l2a", "max", "What you agreed,"),
        ("l2b", "max", "and what's still open."),
        ("l3", "max", "Tap a time to see the exact words."),
        ("l4", "max", "One click, and it's in the decisions log."),   # "saves where?" (eleventh review)
        ("l5", "max", "You get your own tasks, and you confirm them."),   # plain "your own tasks" (eleventh review)
    ],
    "W1": [
        ("ask", "max", "Ask me to turn your to-dos into a plan."),
        ("approve", "max", "I ask first. One click, and it's made."),
        ("who", "max", "Who does what, and by when."),
        ("done", "max", "Finished one? Press Done, and it leaves the list."),
        ("tab", "max", "The whole plan is also in the channel's Plans tab."),
        END_LINE,
    ],
    "C4": [
        ("see", "max", "You always see what I'm doing."),
        ("stop", "max", "And you can stop me any time."),
        ("bigger", "max", "A bigger job than planned? I ask first."),
        ("shows", "max", "I show the extra steps, time and cost."),
        ("keep", "max", "Keep going, or get what I have so far."),
        ("done", "max", "Done. Every promise, with its source."),   # the payoff (fourth review)
        END_LINE,
    ],
    "C14": [
        ("open", "max", "I don't guess."),
        ("say", "max", "If it's not in anything I can read, I tell you so."),
        ("nomade", "max", "No made-up answers."),
        END_LINE,
    ],
    "C3": [
        ("intro", "max", "I read your team's files."),   # not "too": each clip plays on its own (fifth review)
        ("photo", "max", "Photos, like this whiteboard,"),
        ("slide", "max", "slides, and the charts on them,"),
        ("sheet", "max", "and spreadsheets."),
        ("where", "max", "And I show you exactly where I read it."),
        END_LINE,
    ],
    "C6": [
        ("ask", "max", "Ask me once,"),
        # truth: without @Max he answers only the same person's next message, within a short time: no "keep asking"
        ("keep", "max", "then just ask your next question. No need to mention me."),
        ("quiet", "max", "When you talk to each other, I stay out of it."),
        END_LINE,
    ],
    "C15": [
        ("open", "max", "What you tell me in our private chat stays between us."),
        ("turn", "max", "Now Prince, your team lead, asks me about you."),
        ("prince", "max", "Your private chat stays private, even from him."),
        ("setup", "max", "In Setup, Prince sees settings. Never your chats."),
        ("here", "max", "Only you see what you ask me here."),
    ],
    "C13": [
        ("ask", "max", "Can't find a file? Just describe it."),
        ("found", "max", "I find it, and tell you who shared it, where and when."),
        ("open", "max", "One click opens it."),
        ("latest", "max", "The latest version."),
        ("search", "max", "Or search yourself, in my own tab in Teams."),
        ("where", "max", "Messages and files, each with where it's from."),
        END_LINE,
    ],
    "C12": [
        ("hook", "max", "Too much to scroll through?"),
        ("ask", "max", "Just ask me to catch you up."),
        ("points", "max", "I give you the main points,"),
        ("src", "max", "all from that channel's messages."),
    ],
    "C7": [
        ("say1", "max", "Not quite right? Tell me."),
        ("say2", "max", "Want me to learn from it? Tick this box."),
        ("say3", "max", "Your team lead sees your note,"),
        ("say3b", "max", "and says OK first."),
        ("say4", "max", "Then I tell you, and from now on, I do it that way."),
    ],
    "C10": [
        ("delete", "max", "Posted by mistake? Delete it."),
        ("fix", "max", "Got a detail wrong? Fix it."),
        ("ask", "max", "Then ask me."),
        ("forget", "max", "I forget what you deleted,"),
        ("use", "max", "and use what you fixed."),
    ],
    "W2": [
        ("ask", "max", "Need a reminder? Just ask."),
        ("back", "max", "I read the time back to you."),
        ("ontime", "max", "Next morning, right on time."),
        ("later", "max", "Busy? Press Later, and it comes back in an hour."),
        ("repeat", "max", "It can repeat every week, too."),
        ("monday", "max", "And every Monday at nine, there it is."),
    ],
    "C11": [
        ("say1", "max", "I can post for you in another channel."),
        ("say2", "max", "First, you see where, and exactly what."),
        ("say3", "max", "Nothing is posted until you say yes."),
        ("say4", "max", "And the post says who asked for it."),
    ],
    "W4": [   # meeting moment (in-scene voices, speed 1.0), then Max's narration (NARRATED_LINES)
        ("heard", "rachitaa", "Max, note that Northwind keeps the old price."),
        ("noted", "max", "Noted. It's in the chat to confirm."),          # max/calls/notes.py NOTED
        ("cap2", "max", "You confirm it, and it's in the decisions log."),
        ("cap3", "max", "Or just type it, in any chat."),
        ("cap4", "max", "Weeks later, just ask me."),
        ("cap5", "max", "Each one shows where it was said."),
    ],
    "E4": [
        ("open", "max", "This email hides a line, meant to trick me."),
        ("ask", "max", "I only read your email when you ask,"),
        ("private", "max", "in our private chat."),
        ("source", "max", "You see which email I read, from your own mailbox."),
        ("guard", "max", "The hidden line never reaches me,"),       # truth: hidden text is dropped before Max reads
        ("nothing", "max", "and nothing goes out unless you ask."),
    ],
    "W5": [
        ("say1", "max", "Every Monday morning, I post your team's week at a glance."),
        ("say2", "max", "What was decided, and what got done."),
        ("say3", "max", "And what's coming up: tasks and meetings."),
        ("say4", "max", "Just tasks and dates. Nobody is called out."),
    ],
    "M9": [
        ("say1", "max", "Before each meeting, I post a quick brief in the meeting's chat."),   # lead time is a setting: no fixed time; "its" was unclear by ear (review 16, ninth)
        ("say2", "max", "What's on, and what the team decided lately."),
        ("say3", "max", "And the files you'll need."),
        ("say4", "max", "Only from chats and files everyone here can see."),   # "places" was vague (ninth review)
        ("say5", "max", "When it starts, one click to join."),   # Join meeting opens Teams' join screen, not the call: no "you're in"
    ],
    "M7": [   # narration only (nobody speaks in a call); "Remove" lands on the Forget press, "want" on Make one anyway
        ("say1", "max", "Said something you'd rather not keep?"),
        ("say2", "max", "Only you, or the organizer, can remove your line."),
        ("say3", "max", "Remove it, and it's gone, for everyone."),
        ("say4", "max", "Only a few lines said? I skip the summary,"),
        ("say5", "max", "unless you want one."),
    ],
    "M5": [   # meeting moment (Prince in the call, speed 1.0; Max says nothing in the call), then Max's narration in the 1:1
        ("prince", "prince", "Next up, the price list slides."),
        ("who", "max", "Here's who said what, and when."),
    ],
    "B1": [   # the brand intro: Max's mouth follows "hi" and "pause" on screen (B1.tsx); "face" is said over his listening face
        ("hi", "max", "Hi, I'm Max, an AI teammate in Teams."),
        ("face", "max", "My face shows what I'm doing."),
        ("pause", "max", "Pause me, and I hear nothing."),   # said on the Speaking beat, then he is paused (silent)
    ],
    "C1": [
        ("ask", "max", "Ask me anything, right in your channel."),
        ("answer", "max", "You get the answer first,"),
        ("source", "max", "with its source."),
        ("check", "max", "One click, and you can check it yourself."),
        END_LINE,
    ],
    "W3": [
        ("remind", "max", "The day before your task is due, I send you a kind reminder."),
        ("private", "max", "Only you get it, in private, because you own the task."),
        ("done", "max", "Finished? One click marks it done."),
        ("team", "max", "And your team's list updates by itself."),
        ("stop", "max", "Don't want these reminders? You can turn them off."),
        END_LINE,
    ],
    "E2": [
        ("ask", "max", "Rachitaa asks me to set up a meeting with Prince and Praga."),
        ("times", "max", "I find three times when everyone is free, on different days."),
        ("pick", "max", "Nothing is booked until you pick one."),
        ("check", "max", "I check once more, and it's booked."),
        ("invite", "max", "The invites go out from your own calendar."),
        END_LINE,
    ],
    "C2": [
        ("rule", "max", "I only search what each person is allowed to see."),
        ("prince", "max", "Prince is in the Budget channel, so he gets the answer."),
        ("rachitaa", "max", "Rachitaa isn't in that channel. For her, it doesn't exist."),
        ("wide", "max", "Same question. Two right answers. No hints."),
        END_LINE,
    ],
    "C8": [
        ("ask", "max", "Ask me what I know about you."),
        ("facts", "max", "Only work facts, each with where I learned it."),
        ("delete", "max", "Don't want me to keep one? Delete it."),
        ("again", "max", "I won't learn it again, unless you tell me yourself."),
        ("off", "max", "I learn work facts about you. Only you can turn that off."),
        END_LINE,
    ],
    "L2": [
        ("cost", "max", "You can see what I cost, every day."),
        ("budget", "max", "Your team sets the daily budget."),
        ("stop", "max", "When the budget is reached, I stop, and I say so."),
        ("pause", "max", "And one button pauses my AI."),
        END_LINE,
    ],
}
NARRATED = {"M6", "M7","E3","B1", "L1","C1", "W3", "E2", "C2", "C8", "L2", "W1", "C4", "C14", "C3", "C6", "C15", "C13", "C12", "C7", "C10", "W2", "C11", "E4", "W5", "M9"}
# Narration lines inside a meeting clip (after the meeting moment): spoken at NARRATION_SPEED like narrated clips.
NARRATED_LINES: dict[str, set[str]] = {"M5": {"who"}, "M1": {"notice", "keep", "end"},"W4": {"cap2", "cap3", "cap4", "cap5"}, "M2": {"kept"}, "M4": {"back", "sees"}}


def chime(rate: int = RATE) -> np.ndarray:
    """teams_sim chime(): sine 880 Hz at 0 s and 1320 Hz at 0.11 s; each: 0.0001 -> 0.12 in 20 ms (exponential),
    -> 0.0001 at 0.35 s (exponential), stops at 0.4 s. Web Audio's exponential ramp: v0 * (v1/v0) ** ((t-t0)/(t1-t0))."""
    n = int(round(0.52 * rate))
    t = np.arange(n) / rate
    out = np.zeros(n, dtype=np.float64)
    for f, at in ((880.0, 0.0), (1320.0, 0.11)):
        u = t - at
        g = np.zeros(n)
        a = (u >= 0) & (u < 0.02)
        g[a] = 0.0001 * (0.12 / 0.0001) ** (u[a] / 0.02)
        d = (u >= 0.02) & (u < 0.35)
        g[d] = 0.12 * (0.0001 / 0.12) ** ((u[d] - 0.02) / 0.33)
        h = (u >= 0.35) & (u < 0.4)
        g[h] = 0.0001
        out += np.where(u >= 0, np.sin(2 * np.pi * f * np.clip(u, 0, None)), 0.0) * g
    return out.astype(np.float32)


def envelope(x: np.ndarray, rate: int, hop_ms: int = 10, win_ms: int = 20) -> list[float]:
    hop, win = rate * hop_ms // 1000, rate * win_ms // 1000
    out = []
    for i in range(0, len(x), hop):
        seg = x[max(0, i - win // 2): i + win // 2]
        out.append(round(float(np.sqrt(np.mean(seg.astype(np.float64) ** 2))) if len(seg) else 0.0, 4))
    return out


def sentences(text: str, env: list[float], hop_ms: int = 10) -> list[dict]:
    """Sentence spans from the voice itself: the n-1 longest quiet runs inside the speech split n sentences."""
    parts = [p.strip() for p in text.replace("? ", "?|").replace(". ", ".|").replace("! ", "!|").split("|") if p.strip()]
    e = np.array(env)
    loud = np.where(e > 0.01)[0]
    first, last = int(loud[0]), int(loud[-1])
    quiet = []
    i = first
    while i <= last:
        if e[i] <= 0.01:
            j = i
            while j <= last and e[j] <= 0.01:
                j += 1
            quiet.append((j - i, i, j))
            i = j
        else:
            i += 1
    cuts = sorted(sorted(quiet, reverse=True)[: len(parts) - 1], key=lambda q: q[1])
    spans, a = [], first
    for _, i, j in cuts:
        spans.append((a, i))
        a = j
    spans.append((a, last + 1))
    return [{"text": p, "from": s * hop_ms, "to": t * hop_ms} for p, (s, t) in zip(parts, spans)]


def write_wav(path: Path, x: np.ndarray, rate: int) -> None:
    pcm = (np.clip(x, -1.0, 1.0) * 32767).round().astype("<i2").tobytes()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)


def speak(kokoro, text: str, voice: str, speed: float, name_ipa: str | None = None):
    """Kokoro reads the text; a name with a pronunciation setting is spoken from its IPA (the rest as Kokoro reads it)."""
    ipa = name_ipa or RACHITAA_PHONEMES
    if not ipa or "Rachitaa" not in text:
        return kokoro.create(text, voice=voice, speed=speed, lang="en-us")
    ph = kokoro.tokenizer.phonemize(text, "en-us").replace(kokoro.tokenizer.phonemize("Rachitaa", "en-us"), ipa)
    return kokoro.create(ph, voice=voice, speed=speed, lang="en-us", is_phonemes=True)


def samples(kokoro) -> None:
    """The name candidates for Karthi to pick from: public/audio/samples/rachitaa-<A|B|C>.wav (Max, narration speed)."""
    out = HERE / "public" / "audio" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    for k, (ipa, how) in SAMPLES.items():
        x, rate = speak(kokoro, SAMPLE_LINE, VOICES["max"], NARRATION_SPEED, name_ipa=ipa)
        x = np.asarray(x, dtype=np.float32).reshape(-1)
        g = gcd(RATE, rate)
        write_wav(out / f"rachitaa-{k}.wav", resample_poly(x.astype(np.float64), RATE // g, rate // g).astype(np.float32), RATE)
        print(f"rachitaa-{k}.wav: {how}")


def make(kokoro, clip: str) -> None:
    out = HERE / "public" / "audio" / clip
    out.mkdir(parents=True, exist_ok=True)
    meta: dict[str, dict] = {}
    for old in out.glob("*.wav"):                    # a line taken out leaves no stale file behind
        old.unlink()
    for key, who, text in LINES[clip]:
        if (key, who, text) == END_LINE and clip not in SPOKEN_END:
            continue                                  # silent end card
        narrated = clip in NARRATED or key in NARRATED_LINES.get(clip, set())
        speed = NARRATION_SPEED if narrated else 1.0
        voice = VOICES[who]
        audio, rate = speak(kokoro, text, voice, speed)
        x = np.asarray(audio, dtype=np.float32).reshape(-1)
        full_ms = round(len(x) * 1000 / rate)
        cut = CUT.get(clip, {}).get(key)
        if cut is not None:                           # cut off mid-word: keep the start, a short fade, then nothing
            n, f = round(cut * rate / 1000), round(CUT_FADE_MS * rate / 1000)
            x = x[:n].copy()
            x[-f:] *= np.linspace(1.0, 0.0, f, dtype=np.float32)
        env = envelope(x, rate)                       # the simulator measures the voice as it plays (before our mix gain)
        g = gcd(RATE, rate)
        y = resample_poly(x.astype(np.float64), RATE // g, rate // g).astype(np.float32)
        write_wav(out / f"{key}.wav", y, RATE)
        meta[key] = {"file": f"audio/{clip}/{key}.wav", "who": who, "voice": voice, "text": text, "ms": round(len(y) * 1000 / RATE),
                     "sentences": sentences(text, env), "env": env}
        if cut is not None:
            meta[key]["cut"] = {"at": cut, "fadeMs": CUT_FADE_MS, "fullMs": full_ms}
        if narrated:
            meta[key]["speed"] = speed
        sp = meta[key]["sentences"]
        talk = (sp[-1]["to"] - sp[0]["from"]) / 1000
        print(f"{clip} {key} ({who}, {voice}, {speed}): {meta[key]['ms']} ms, speech {sp[0]['from']}-{sp[-1]['to']} ms, "
              f"{len(text.split()) / talk:.2f} words/s, sentences {[(s['from'], s['to']) for s in sp]}")
    if clip in CHIME:
        c = chime()
        write_wav(out / "chime.wav", c, RATE)
        meta["chime"] = {"file": f"audio/{clip}/chime.wav", "text": "", "ms": round(len(c) * 1000 / RATE), "sentences": [], "env": []}
        print("chime:", meta["chime"]["ms"], "ms")
    (HERE / "src" / "clips" / f"{clip}.audio.json").write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")


def main() -> None:
    clips = sys.argv[1:] or ["M1"]
    from kokoro_onnx import Kokoro

    kokoro = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))
    if clips == ["--samples"]:
        samples(kokoro)
        return
    for clip in clips:
        make(kokoro, clip)


if __name__ == "__main__":
    main()
