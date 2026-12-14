"""
A tiny scripted AI server for the end-to-end runs: it speaks the OpenAI chat-completions contract (Max's
openai_compatible provider), so Max runs exactly as with a real model, for free and the same every time.

The script, like a careful model would do it:
  a greeting ("hi", "hello")       -> "Hi <name>, I'm Max 👋"
  "make a plan due 2026-12-08"     -> search, then one task (Banner draft, Rachitaa, due that day): the working day
  a question, nothing searched yet -> call search_knowledge with the question
  after a search                   -> answer with the first source found, or "not found"
  helper steps (no tools)          -> re-rank: the first pieces in order; fact-check: ok
  hearing (/audio/transcriptions)  -> the next line of the test's hearing script (default: "Max, when is the launch?")
  "was Max called?" (Step 12)      -> CALLED when the last line has the word "Max", else NOT_FOR_MAX
  "what did I miss?" (Step 13b)    -> one point per call line (the first 6), its text as said, citing that line's id
  the after-meeting summary (14)   -> from the lines not said to Max: "we keep" / "decided" -> decided; " will " /
                                      "can you" -> a next step (owner: a person named in it, or the speaker of
                                      "I will ..."; due: a day word in it); a line ending "?" -> still open
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import uvicorn
from fastapi import FastAPI, Request

SLOW_S = 7                     # "slowly" in a question: each model turn takes this long (longer than the 5 s card delay)
GREETING = re.compile(r"^\s*(@max\s*)?(hi|hello|hey)\b", re.I)


def _question(messages: list[dict]) -> tuple[str, str]:
    """(asker's first name, the new message) from Max's situation text."""
    user = next((m["content"] for m in messages if m["role"] == "user" and isinstance(m.get("content"), str)), "")
    m = re.search(r"The new message from ([^:\n]+):\n(.*)\Z", user, re.S)
    if not m:
        return "", user
    return m.group(1).split()[0], m.group(2).strip()


def _call(name: str, args: dict) -> dict:
    return {"content": None, "tool_calls": [{"id": f"call_{int(time.time() * 1000)}", "type": "function",
                                             "function": {"name": name, "arguments": json.dumps(args)}}]}


def _plans(text: str, results: list[dict], body: dict) -> dict | None:
    """Step 8 triggers: "make a plan from this" (search, then propose_tasks), "we decided: …" (record_decision),
    "what have we decided about …?" (list_decisions). None: not one of them."""
    last = results[-1]["content"] if results else ""
    if body.get("tool_choice") == "none":
        return None
    due = re.search(r"\bmake a plan due (\d{4}-\d{2}-\d{2})\b", text, re.I)
    if due:                                                   # Step 11 working day: one task, due that day (the
        if not results:                                       # test computes it from the simulator's clock)
            return _call("search_knowledge", {"query": "launch post"})
        if last.startswith(("Approved", "Denied", "Problem")):
            return {"content": f"{last.split(' Tell')[0].split(' Say')[0]}\nSTATUS: answered"}
        sid = re.search(r"\[(S\d+)\]", last)
        return _call("propose_tasks", {"plan_title": "Banner plan", "items": [
            {"title": "Banner draft", "owner": "Rachitaa", "due": due.group(1), "source": sid.group(1) if sid else "S1"}]})
    if re.search(r"\bmake a dated plan\b", text, re.I):      # Step 8 round 2: one task, due the Tuesday after
        if not results:                                       # next Monday (team time), for the chase + digest test
            return _call("search_knowledge", {"query": "launch post"})
        if last.startswith(("Approved", "Denied", "Problem")):
            return {"content": f"{last.split(' Tell')[0].split(' Say')[0]}\nSTATUS: answered"}
        sid = re.search(r"\[(S\d+)\]", last)
        today = datetime.now(ZoneInfo("Asia/Tokyo")).date()
        monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
        return _call("propose_tasks", {"plan_title": "Dated plan", "items": [
            {"title": "Banner draft", "owner": "Rachitaa", "due": (monday + timedelta(days=1)).isoformat(),
             "source": sid.group(1) if sid else "S1"}]})
    if re.search(r"\bmake a plan from this\b", text, re.I):
        if not results:
            return _call("search_knowledge", {"query": "launch post"})
        if last.startswith(("Approved", "Denied", "Problem")):
            return {"content": f"{last.split(' Tell')[0].split(' Say')[0]}\nSTATUS: answered"}
        sid = re.search(r"\[(S\d+)\]", last)
        return _call("propose_tasks", {"plan_title": "Launch plan", "items": [
            {"title": "Launch post", "owner": "Rachitaa", "source": sid.group(1) if sid else "S1"},
            {"title": "Price list", "owner": "Praga", "source": sid.group(1) if sid else "S1"}]})
    decided = re.search(r"\bwe decided:\s*(.+?)\s*$", text, re.I)
    if decided:
        if not results:
            topic = re.search(r"\bthe (\w+ \w+)", decided.group(1))      # "the launch post goes out…" → launch post
            return _call("record_decision", {"what": decided.group(1),
                                             "topic": topic.group(1) if topic else "launch post",
                                             "quote": decided.group(1)})
        return {"content": f"{last.split(' Tell')[0]}\nSTATUS: answered"}
    about = re.search(r"what have we decided about (.+?)\?", text, re.I)
    if about:
        if not results:
            return _call("list_decisions", {"topic": about.group(1)})
        found = re.search(r"\[(S\d+)\] D\d+ · ([^·\n]+)", last)
        return {"content": (f"Decided: {found.group(2).strip()} [{found.group(1)}]." if found else
                            "Nothing in the decisions log about that.") + "\nSTATUS: answered"}
    return None


def _mail(name: str, text: str, results: list[dict], body: dict) -> dict | None:
    """Step 9c: "email <Name> <what>" -> send_email (the approval card); after the click: say what happened."""
    m = re.search(r"^(?:@max\s*)?email (\w+) (.+?)[.?!]?$", text, re.I)
    if not m or body.get("tool_choice") == "none":
        return None
    if results:
        last = results[-1]["content"]
        return {"content": f"{last.split(' Tell')[0].split(' Say')[0].split(' Acknowledge')[0]}\nSTATUS: answered"}
    who, what = m.group(1).capitalize(), m.group(2)
    return _call("send_email", {"to": [who], "subject": what[:60].capitalize(),
                                "body": f"Hi {who},\n\nJust so you know: {what}.\n\nBest,\n{name}"})


def _meetings(text: str, results: list[dict], body: dict) -> dict | None:
    """Step 9d triggers: "set up N min with A and B next week about X" (propose_meeting), "cancel the meeting about X
    because Y" (get_calendar, then cancel_meeting). After the card's result: repeat it. None: not one of them."""
    book = re.search(r"\bset up (\d+) min(?:utes)? with (.+?) next week about (?:the )?(.+?)[.?!]?$", text, re.I)
    cancel = re.search(r"\bcancel the meeting about (?:the )?(.+?) because (.+?)[.?!]?$", text, re.I)
    if body.get("tool_choice") == "none" or not (book or cancel):
        return None
    last = results[-1]["content"] if results else ""
    if len(results) >= (1 if book else 2):                  # the card's result (after the click): repeat it
        return {"content": f"{last.split(' Tell ')[0].split(' Say so')[0]}\nSTATUS: answered"}
    if book:
        people = [p.strip() for p in re.split(r",| and ", book.group(2)) if p.strip()]
        topic = book.group(3).strip()
        return _call("propose_meeting", {"people": people, "duration_min": int(book.group(1)), "range": "next_week",
                                         "title": topic[:1].upper() + topic[1:], "agenda": [topic]})
    if not results:
        return _call("get_calendar", {"range": "next_week"})
    line = next((x for x in last.splitlines() if cancel.group(1).lower() in x.lower() and x.startswith("[S")), None)
    if line is None:
        return {"content": "I couldn't find that meeting in your calendar.\nSTATUS: not_found"}
    return _call("cancel_meeting", {"meeting": line[1:line.index("]")], "reason": cancel.group(2)})


DUE_WORDS = re.compile(r"\b(today|tomorrow|(?:next )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b",
                       re.I)


def _summary(prompt: str) -> dict:
    """Step 14: a grounded after-meeting summary from the prompt's call lines (names kept out of the texts)."""
    said = re.findall(r"^\[(\d+\.\d+)\] \d\d:\d\d ([^:\n]*): (.*)$", prompt, re.M)
    people = re.search(r"^The call: .*People in the meeting: (.*)\.$", prompt, re.M)
    names = {n.strip() for n in (people.group(1).split(",") if people else []) if n.strip()}
    names |= {who.replace(" (guest)", "") for _id, who, _t in said if not who.endswith("(to Max)")}
    words = sorted({w for n in names for w in (n, n.split(" ")[0]) if len(w) >= 3}, key=len, reverse=True)

    def no_names(text: str) -> str:
        for w in words:
            text = re.sub(rf"(?<!\w){re.escape(w)}(?!\w),?\s*", "", text, flags=re.I)
        text = text.strip(" ,")
        return text[:1].upper() + text[1:120]

    out = {"recap": "", "decided": [], "steps": [], "open": []}
    for lid, who, text in said:
        if who.endswith("(to Max)"):
            continue
        low = f" {text.lower()} "
        if "we keep" in low or "decided" in low:
            out["decided"].append({"text": no_names(text), "lines": [lid]})
        elif " will " in low or "can you" in low:
            named = next((n for n in sorted(names, key=len, reverse=True)
                          if re.search(rf"(?<!\w){re.escape(n.split(' ')[0])}(?!\w)", text, re.I)), "")
            owner = named or (who.replace(" (guest)", "") if re.match(r"\s*i will\b", text, re.I) else "")
            due = DUE_WORDS.search(text)
            out["steps"].append({"text": no_names(text), "owner_said": owner, "due_said": due.group(1) if due else "",
                                 "lines": [lid]})
        elif text.rstrip().endswith("?"):
            out["open"].append({"text": no_names(text), "lines": [lid]})
    out["recap"] = f"The call had {len(said)} lines: {len(out['decided'])} decided, {len(out['steps'])} next steps."
    return out


def reply(body: dict) -> dict:
    messages, tools = body.get("messages", []), body.get("tools") or []
    if not tools:                                            # a helper step
        prompt = messages[-1].get("content", "") if messages else ""
        if "JSON list of piece numbers" in prompt:
            n = len(re.findall(r"^#\d+ ", prompt, re.M))
            return {"content": json.dumps(list(range(1, min(n, 8) + 1)))}
        if "Check an answer against its sources" in prompt:
            return {"content": '{"ok": true}'}
        if "Answer with one word: yes, no or unsure" in prompt:   # the follow-up check: a question = for Max
            new = prompt.split("The new message from", 1)[-1]
            return {"content": "yes" if "?" in new else "no"}
        if prompt.startswith("Decide whether the LAST line was spoken to Max"):   # Step 12: was Max called?
            last = prompt.rstrip().splitlines()[-1] if prompt.strip() else ""
            return {"content": "CALLED" if re.search(r"\bmax\b", last, re.I) else "NOT_FOR_MAX"}
        if prompt.startswith("Summarize the meeting call lines below"):   # Step 13b: "what did I miss?"
            said = re.findall(r"^\[(\d+\.\d+)\] \d\d:\d\d [^:\n]*: (.*)$", prompt, re.M)
            return {"content": json.dumps({"points": [{"text": text[:120], "lines": [lid]}
                                                      for lid, text in said[:6]]})}
        if prompt.startswith("Write the after-meeting summary of the call lines below."):   # Step 14
            return {"content": json.dumps(_summary(prompt))}
        if "A check found problems" in prompt:                # the fixer: keeps the answer as it was
            m = re.search(r"Your answer:\n(.*?)\n\nTool results", prompt, re.S)
            return {"content": (m.group(1) if m else "ok") + "\nSTATUS: answered"}
        return {"content": "ok"}
    name, text = _question(messages)
    results = [m for m in messages if m["role"] == "tool"]
    last_user = next((m.get("content") or "" for m in reversed(messages) if m["role"] == "user"), "")
    if GREETING.match(text) and len(text.split()) <= 3:
        return {"content": f"Hi {name}, I'm Max 👋 Ask me anything about your team's chats and files.\nSTATUS: answered"}
    meetings = _meetings(text, results, body)                 # Step 9d: meetings (a click resumes the run too)
    if meetings is not None:
        return meetings
    if "budget was refilled" in last_user:                   # after Continue (Step 6)
        return {"content": "Done: I went through everything you asked for.\nSTATUS: answered"}
    if "budget for this question is used up" in last_user:   # "Stop here, post what you have"
        return {"content": "Here is what I have so far: a first look only.\nSTATUS: partial"}
    if re.search(r"\beverything\b", text, re.I) and not results:   # a big task: ask the person (Continue card)
        return {"content": None, "tool_calls": [{"id": f"call_{int(time.time() * 1000)}", "type": "function",
                                                 "function": {"name": "ask_for_more_steps", "arguments": json.dumps(
                                                     {"reason": "there are many threads to read",
                                                      "done_so_far": "read the first 10 threads"})}}]}
    remind = re.search(r"\bremind me in (\d+) (hour|minute)s? to (.+?)[.?!]?$", text, re.I)
    if remind and body.get("tool_choice") != "none":         # Step 8: a reminder (the time as fields, code does maths)
        if results:
            done = results[-1]["content"]
            return {"content": (done.split(". Tell them")[0] if done.startswith("Reminder") else done)
                    + "\nSTATUS: answered"}
        minutes = int(remind.group(1)) * (60 if remind.group(2).lower() == "hour" else 1)
        return {"content": None, "tool_calls": [{"id": f"call_{int(time.time() * 1000)}", "type": "function",
                                                 "function": {"name": "schedule_job", "arguments": json.dumps(
                                                     {"text": remind.group(3), "in_minutes": minutes})}}]}
    post_to = re.search(r"\bpost (?:it|this|that|the .+?) in ([\w ]+?)(?:\s*$|[.?!])", text, re.I)
    if post_to and results and body.get("tool_choice") != "none":   # Step 6b: search first, then post (approval)
        last = results[-1]["content"]
        if last.startswith(("Posted", "Denied", "Approved", "Problem")):
            return {"content": f"✅ {last.split('.')[0]}.\nSTATUS: answered"}
        team = post_to.group(1).split()[0]                       # cite a source from the same team, as a model would
        found = re.search(rf"\[(S\d+)\] ([^\n·]+) · {team}", last) or re.search(r"\[(S\d+)\] ([^\n·]+)", last)
        place = post_to.group(1).strip().replace(" General", " > General")
        note = f"For the team: {found.group(2).strip()} [{found.group(1)}]." if found else "For the team."
        return {"content": None, "tool_calls": [{"id": f"call_{int(time.time() * 1000)}", "type": "function",
                                                 "function": {"name": "post_message", "arguments": json.dumps(
                                                     {"text": note, "place": place})}}]}
    mail = _mail(name, text, results, body)                   # Step 9c: an email in the asker's name
    if mail is not None:
        return mail
    plans = _plans(text, results, body)                       # Step 8: decisions and plans
    if plans is not None:
        return plans
    if not results and body.get("tool_choice") != "none":
        query = re.sub(r"^@max\s*", "", text, flags=re.I)[:200]
        return {"content": None, "tool_calls": [{"id": f"call_{int(time.time() * 1000)}", "type": "function",
                                                 "function": {"name": "search_knowledge",
                                                              "arguments": json.dumps({"query": query})}}]}
    found = re.search(r"\[(S\d+)\] ([^\n·]+)", results[-1]["content"]) if results else None
    if not found:
        return {"content": "🔍 I couldn't find that in what I can see here.\nSTATUS: not_found"}
    return {"content": f"Here is what I found: {found.group(2).strip()} [{found.group(1)}].\nSTATUS: answered"}


def _voice_run(body: dict) -> bool:
    """Step 12b: the meeting skill (loaded only for a voice run) asks for a SPOKEN: line."""
    system = " ".join(str(m.get("content", "")) for m in body.get("messages", []) if m.get("role") == "system")
    return "SPOKEN:" in system


def make_app() -> FastAPI:
    app = FastAPI()
    app.state.calls = []

    @app.post("/v1/chat/completions")
    async def chat(request: Request):
        body = await request.json()
        app.state.calls.append(body)
        if body.get("tools") and "slowly" in json.dumps(body.get("messages", [])[:2]):   # a long task: Working card
            await asyncio.sleep(SLOW_S)
        message = {"role": "assistant", **reply(body)}
        if body.get("tools") and _voice_run(body) and "STATUS:" in (message.get("content") or ""):
            answer, status = message["content"].rsplit("\nSTATUS:", 1)    # Step 12b: a voice run also says one line
            message["content"] = f"{answer}\nSPOKEN: I found it. The details are in the chat.\nSTATUS:{status}"
        return {"choices": [{"message": message, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 10}}

    app.state.hear_script = []          # Step 12: what the next heard sentences "say" (POST /v1/test/hear-script)
    app.state.heard = []

    @app.post("/v1/audio/transcriptions")
    async def transcriptions(request: Request):
        form = await request.form()
        audio = await form["file"].read()
        app.state.heard.append({"model": form.get("model"), "bytes": len(audio), "prompt": form.get("prompt")})
        text = app.state.hear_script.pop(0) if app.state.hear_script else "Max, when is the launch?"
        return {"text": text}

    @app.post("/v1/test/hear-script")
    async def hear_script(request: Request):
        app.state.hear_script = list((await request.json()).get("lines", []))
        return {"ok": True}

    @app.get("/v1/models")
    async def models():
        return {"data": [{"id": "fake"}]}

    return app


def start(port: int) -> uvicorn.Server:
    server = uvicorn.Server(uvicorn.Config(make_app(), host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            return server
        time.sleep(0.05)
    raise RuntimeError("fake AI server did not start")
