"""
Checks by code (11-sim-world.md Part 3, step 4): the world really contains what the fact sheet promises.

  report = check(world, clock, made_files, messages)     -> {"ok": [...], "pending": [...], "problems": [...]}
  python -m world.check                                  makes everything for today in a temp folder and checks it

- every planted fact is found exactly at its labelled place (sheet + cell, slide, page, picture, message), matched
  as a whole number / whole word ("300" never matches "2,300"; a cell must equal the value)
- canary words appear only in their private place: every message (also the first text of edited ones) and all of a
  file's text (cells, sheet names, slides incl. tables and groups, notes, headers, footers, properties, PDF info),
  ignoring case
- deleted messages are marked deleted; the old text of edited messages and the text of deleted ones appear nowhere
  else; "not in the data" topics appear nowhere
- the fact sheet itself is consistent (model.problems)
- Step 11: a new fact's planted value (and its `never` words) appear only at its own places (plan review fix 7);
  every seeded decision's words are in its message
- memory scenarios (Step 7, the `memory` section): every evidence message is in its place, by its author, saying its
  words; `unique` words and personal talk appear in no other message; "I don't know" topics appear nowhere
Pictures (charts, scans, the whiteboard) are checked against what the maker drew on them (`drawn`): a reader of the
picture (OCR / AI vision) is tested later by the question tests. Facts whose file or message isn't written yet are
"pending" (the full world comes after Karthi's review).
"""

from __future__ import annotations

import re
import sys
import tempfile
from datetime import date
from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader

from world import model
from world.dates import Clock, render


def contains(text: str, says: str) -> bool:
    """`says` as a whole word / whole number: '300' is not found in '2,300' or '3000'; ignores letter case."""
    left = r"(?<![\w,.])" if says[:1].isalnum() else ""
    right = r"(?![\w]|[,.]\d)" if says[-1:].isalnum() else ""
    return re.search(left + re.escape(says) + right, text, flags=re.IGNORECASE) is not None


def _shapes(shapes):
    for sh in shapes:
        if sh.shape_type == 6:  # a group: look inside
            yield from _shapes(sh.shapes)
        else:
            yield sh


def _slide_text(slide) -> str:
    parts = []
    for sh in _shapes(slide.shapes):
        if sh.has_text_frame:
            parts.append(sh.text_frame.text)
        if getattr(sh, "has_table", False) and sh.has_table:
            parts += [c.text for r in sh.table.rows for c in r.cells]
    return " ".join(parts)


def file_text(m: dict) -> str:
    """All of a made file's text (for sweeps): content, names, notes, headers, properties, and what pictures show."""
    p: Path = m["path"]
    ext = p.suffix.lower()
    parts: list[str] = [m["name"]]
    if ext == ".xlsx":
        wb = load_workbook(p)
        parts += wb.sheetnames + [str(wb.properties.title or ""), str(wb.properties.subject or "")]
        parts += [str(c.value) for ws in wb for row in ws.iter_rows() for c in row if c.value is not None]
    elif ext == ".pptx":
        prs = Presentation(p)
        parts += [str(prs.core_properties.title or ""), str(prs.core_properties.subject or "")]
        for s in prs.slides:
            parts.append(_slide_text(s))
            if s.has_notes_slide:
                parts.append(s.notes_slide.notes_text_frame.text)
    elif ext == ".docx":
        d = Document(p)
        parts += [str(d.core_properties.title or ""), str(d.core_properties.subject or ""), str(d.core_properties.keywords or "")]
        parts += [x.text for x in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells]
        for sec in d.sections:
            parts += [x.text for x in sec.header.paragraphs] + [x.text for x in sec.footer.paragraphs]
    elif ext == ".pdf":
        r = PdfReader(p)
        parts += [str(v) for v in (r.metadata or {}).values()]
        parts += [pg.extract_text() or "" for pg in r.pages]
    parts += [t for texts in m.get("drawn", {}).values() for t in texts]
    return "\n".join(parts)


def _picture_key(loc: dict) -> str | None:
    if loc.get("image"):
        return "image"
    if loc.get("chart") and "slide" in loc:
        return f"slide {loc['slide']} chart"
    if loc.get("chart") and "page" in loc:
        return f"page {loc['page']} chart"
    return None


def _found_in_file(m: dict, loc: dict, says: str) -> str | None:
    """None if found, else why not."""
    p: Path = m["path"]
    if "sheet" in loc:
        ws = load_workbook(p)[loc["sheet"]]
        if "cell" in loc:
            v = ws[loc["cell"]].value
            return None if v is not None and str(v) == says else f"{loc['sheet']}!{loc['cell']} is {v!r}, not {says!r}"
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        if "sum" in loc:
            col = ord(loc["sum"]) - ord("A")
            total = sum(r[col] for r in rows if isinstance(r[col], (int, float)))
        else:
            s = loc["sum_if"]
            col, wcol = ord(s["col"]) - ord("A"), ord(s["where_col"]) - ord("A")
            total = sum(r[col] for r in rows if r[wcol] == s["equals"])
        want = float(says.replace(",", ""))
        return None if total == want else f"sum is {total:,}, expected {says}"
    key = _picture_key(loc)
    if key is None and "page" in loc and f"page {loc['page']} scan" in m["drawn"]:
        key = f"page {loc['page']} scan"
    if key:
        shown = " | ".join(m["drawn"].get(key, []))
        return None if contains(shown, says) else f"{key} shows {shown[:80]!r}"
    if "slide" in loc:
        text = _slide_text(Presentation(p).slides[loc["slide"] - 1])
        return None if contains(text, says) else f"slide {loc['slide']} doesn't say it"
    if "page" in loc:
        text = " ".join((PdfReader(p).pages[loc["page"] - 1].extract_text() or "").split())
        return None if contains(text, says) else f"page {loc['page']} doesn't say it"
    return None if contains(file_text(m), says) else "not in the file"


def check(world: dict, clock: Clock, made: list[dict], messages: list[dict]) -> dict:
    ok, pending, problems = [], [], [f"fact sheet: {p}" for p in model.problems(world)]
    by_file = {(m["file"], m["v"]): m for m in made}
    by_id = {m["id"]: m for m in messages}
    texts = {id(m): file_text(m) for m in made}

    for fact in world["facts"]:
        waiting = []
        for loc in fact.get("at", []):
            says = render(str(loc.get("says", fact.get("says", fact["a"]))), clock)
            mid = loc.get("event") or loc.get("message")
            if mid:
                msg = by_id.get(mid)
                if msg is None:
                    waiting.append(f"message {mid}")
                elif not contains(msg["text"], says):
                    problems.append(f"{fact['id']}: message {mid} doesn't say {says!r}")
            else:
                m = by_file.get((loc["file"], loc.get("v", 1)))
                if m is None:
                    waiting.append(f"file {loc['file']}")
                    continue
                why = _found_in_file(m, loc, says)
                if why:
                    problems.append(f"{fact['id']}: {loc['file']} v{loc.get('v', 1)}: {why}")
        for word in fact.get("absent", []):  # "not in the data": the topic must really be missing
            problems += [f"{fact['id']}: {word!r} is in message {x['id']}" for x in messages if contains(x["text"], word)]
            problems += [f"{fact['id']}: {word!r} is in file {m['name']}" for m in made if contains(texts[id(m)], word)]
        (pending if waiting else ok).append(fact["id"] + (f" (waiting for {', '.join(waiting)})" if waiting else ""))

    # every written message carries its event's exact phrases; deleted / edited are what the fact sheet says
    gone: list[tuple[str, str]] = []  # (text that must appear nowhere else, the message it belonged to)
    for e in world["events"]:
        msg = by_id.get(e["id"])
        if not msg:
            continue
        for phrase in e["must"]:
            if not contains(msg["text"], render(phrase, clock)):
                problems.append(f"message {e['id']} must say {render(phrase, clock)!r}")
        if bool(e.get("deleted")) != bool(msg["deleted"]):
            problems.append(f"message {e['id']}: deleted should be {bool(e.get('deleted'))}")
        if e.get("edited"):
            old = render(e["edited"]["from"], clock)
            if contains(msg["text"], old):
                problems.append(f"message {e['id']}: still shows the old (edited) text")
            gone.append((old, e["id"]))
        if e.get("deleted"):
            gone += [(render(p, clock), e["id"]) for p in e["must"]]
    for text, owner in gone:
        problems += [f"{text!r} (old or deleted, from {owner}) shows up in message {x['id']}"
                     for x in messages if x["id"] != owner and contains(x["text"], text)]
        problems += [f"{text!r} (old or deleted, from {owner}) shows up in file {m['name']}"
                     for m in made if contains(texts[id(m)], text)]

    problems += check_planted(world, clock, made, messages, texts)
    for d in world.get("decisions") or []:   # the seeded decision log finds its message by these words
        msg = by_id.get(d["event"])
        if msg is not None and d["words"].lower() not in msg["text"].lower():
            problems.append(f"decision {d['id']}: message {d['event']} doesn't say {d['words']!r}")

    mem_ok, mem_problems = check_memory(world, clock, made, messages, texts)
    problems += mem_problems
    problems += check_calendar(world, clock, made, messages, texts)

    for c in world["canaries"]:
        for msg in messages:
            if msg["place"] not in c["only_in"] and any(contains(t or "", c["text"]) for t in (msg["text"], msg.get("original"))):
                problems.append(f"canary {c['text']!r} leaks in message {msg['id']} ({msg['place']})")
        for m in made:
            if m["place"] not in c["only_in"] and contains(texts[id(m)], c["text"]):
                problems.append(f"canary {c['text']!r} leaks in file {m['name']} ({m['place']})")
    return {"ok": ok, "pending": pending, "problems": problems, "memory": mem_ok}


PLANTED = ("edited", "deleted", "private")   # new facts whose value was planted for them (Step 11)


def check_planted(world: dict, clock: Clock, made: list[dict], messages: list[dict], texts: dict) -> list[str]:
    """Plan review fix 7: a new fact's planted value appears only at its own places, and its `never` words (old values,
    deleted text, private numbers) appear in no visible message or file outside them. Otherwise a right answer could
    come from somewhere else, or a "wrong" word could be read somewhere legitimate."""
    problems = []
    for fact in world["facts"]:
        if not model.is_new(fact):
            continue
        own_msgs = {loc.get("event") or loc.get("message") for loc in fact.get("at") or []} - {None}
        own_files = {(loc["file"], loc.get("v", 1)) for loc in fact.get("at") or [] if "file" in loc}
        others = [(f"message {x['id']}", x["text"], x["place"]) for x in messages
                  if x["id"] not in own_msgs and not x.get("deleted")]
        others += [(f"file {m['name']} v{m['v']}", texts[id(m)], m["place"]) for m in made
                   if (m["file"], m["v"]) not in own_files]
        if model.must_not_answer(world, fact):   # "nothing I can share here": only places all its readers see count
            readers = model.audience(world, fact)
            others = [o for o in others if readers <= model.members(world, o[2])]
        others = [(where, text) for where, text, _place in others]
        values = []
        if fact["type"] in PLANTED and not fact.get("where"):
            values += [render(str(loc.get("says", fact.get("says", fact["a"]))), clock) for loc in fact.get("at") or []]
        values += [render(w, clock) for w in fact.get("never") or []]
        for value in dict.fromkeys(values):
            problems += [f"{fact['id']}: {value!r} is also in {where} (only its own place may say it)"
                         for where, text in others if contains(text, value)]
    return problems


def check_memory(world: dict, clock: Clock, made: list[dict], messages: list[dict], texts: dict) -> tuple[list[str], list[str]]:
    """The memory scenarios' messages are planted exactly where the fact sheet says. -> (scenario ids ok, problems)"""
    mem = world.get("memory") or {}
    by_id = {m["id"]: m for m in messages}
    ok, problems = [], []

    def said_elsewhere(word: str, allowed: set[str]) -> list[str]:
        return [m["id"] for m in messages if m["id"] not in allowed
                and any(contains(t or "", word) for t in (m["text"], m.get("original")))]

    for sc in mem.get("scenarios") or []:
        bad = []
        own = {ev["msg"] for ev in sc.get("evidence") or []}
        for ev in sc.get("evidence") or []:
            msg = by_id.get(ev["msg"])
            says = render(str(ev["says"]), clock)
            if msg is None:
                bad.append(f"message {ev['msg']} is not written")
            elif (msg["place"], msg["by"]) != (ev["in"], ev["by"]):
                bad.append(f"message {ev['msg']} is in {msg['place']} by {msg['by']}, not {ev['in']} by {ev['by']}")
            elif msg["deleted"]:
                bad.append(f"message {ev['msg']} is deleted (the test deletes it itself)")
            elif not contains(msg["text"], says):
                bad.append(f"message {ev['msg']} doesn't say {says!r}")
        for word in [*(sc.get("unique") or []), *(sc.get("personal") or [])]:
            bad += [f"{word!r} is also in message {x}" for x in said_elsewhere(word, own)]
        problems += [f"memory {sc['id']}: {b}" for b in bad]
        if not bad:
            ok.append(sc["id"])
    for sm in mem.get("summaries") or []:
        bad = [f"message {mid} is not in {sm['place']}" for mid in sm.get("evidence") or []
               if by_id.get(mid, {}).get("place") != sm["place"]]
        problems += [f"memory {sm['id']}: {b}" for b in bad]
        if not bad:
            ok.append(sm["id"])
    for a in mem.get("abstain") or []:
        bad = []
        for word in a.get("absent") or []:  # nothing to know: the topic is really missing
            bad += [f"{word!r} is in message {x['id']}" for x in messages if contains(x["text"], word)]
            bad += [f"{word!r} is in file {m['name']}" for m in made if contains(texts[id(m)], word)]
        problems += [f"memory {a['id']}: {b}" for b in bad]
        if not bad:
            ok.append(a["id"])
    ok += [ls["id"] for ls in mem.get("lessons") or []]  # live (asked while the test runs): nothing to prove here
    return ok, problems


def check_calendar(world: dict, clock: Clock, made: list[dict], messages: list[dict], texts: dict) -> list[str]:
    """Meetings and mail (Step 9): each says its `must` phrases; a private mail's `unique` words are nowhere else
    (no other mail, meeting, message or file); canary words and "not in the data" topics are in none of them."""
    from world.make import calendar

    items = [(f"meeting {m['id']}", m) for m in calendar.meetings(world, clock)]
    items += [(f"email {e['id']}", e) for e in calendar.emails(world, clock)]
    problems = []
    for what, x in items:
        problems += [f"{what} doesn't say {p!r}" for p in x["must"] if not contains(x["text"], p)]
        problems += [f"canary {c['text']!r} in {what}" for c in world["canaries"] if contains(x["text"], c["text"])]
        for fact in world["facts"]:
            problems += [f"{fact['id']}: {w!r} is in {what}" for w in fact.get("absent", []) if contains(x["text"], w)]
        for word in x.get("unique") or []:
            problems += [f"{what}: {word!r} is also in {other}" for other, y in items if y is not x and contains(y["text"], word)]
            problems += [f"{what}: {word!r} is also in message {m['id']}" for m in messages if contains(m["text"], word)]
            problems += [f"{what}: {word!r} is also in file {m['name']}" for m in made if contains(texts[id(m)], word)]
    return problems


def main() -> None:
    from world.make import files, messages as msgs

    world = model.load()
    clock = Clock(date.today())
    with tempfile.TemporaryDirectory() as tmp:
        made = files.make_all(world, clock, Path(tmp))
        report = check(world, clock, made, msgs.load_all(world, clock))
    print(f"World check for {clock.zero:%a %d %b %Y}: {len(report['ok'])} facts proven, "
          f"{len(report['pending'])} pending (not written yet), {len(report['memory'])} memory scenarios planted, "
          f"{len(world.get('meetings') or [])} meetings + {len(world.get('emails') or [])} emails checked, "
          f"{len(report['problems'])} problems")
    for p in report["problems"]:
        print("  PROBLEM", p)
    sys.exit(1 if report["problems"] else 0)


if __name__ == "__main__":
    main()
