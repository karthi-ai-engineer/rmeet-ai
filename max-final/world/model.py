"""
The fact sheet (world/facts.yaml): loading it and checking it is consistent before anything is made from it.

  world = load()
  problems(world)      -> list of readable problems ([] = consistent)
  members(world, place) / place_kind(world, place) / data_value(world, "$budget.gpu_budget_first_batch")
  asker(world, fact) / audience(world, fact) / must_not_answer(world, fact)   who asks, who reads, the leak bucket
  seed_decisions(world) / canary_list(world)   the decision log as /briefs/seed takes it; the merged canary list

The window rule: facts Max must answer live at most 19 working days back (at most 29 calendar days on any weekday);
"older than the window" facts at least 24 back (at least 32 calendar days). Checked for all 7 weekdays.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import yaml

from world.dates import Clock

ROOT = Path(__file__).resolve().parent
FACTS = ROOT / "facts.yaml"
OLD_MARK = "older than the reading window"
FACT_TYPES = {"exact", "synonym", "excel_number", "visual", "two_source", "latest", "edited", "deleted", "private",
              "not_in_data", "follow_up", "summary", "decision"}
FIRST_NEW_ID, LAST_NEW_ID = 200, 333      # Step 11 ids F200-F333; the facts before them never change (id, q, a)
FOLLOW_WORD = re.compile(r"(?i)and\b")    # an old-style follow-up ("And in Q1?") without `after`: the fact before


def load(path: Path = FACTS) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- places and people

def max_chats(world: dict) -> list[dict]:
    """Everyone playable has a 1:1 chat with Max, id max-<person> (the simulated Teams makes them)."""
    return [{"id": f"max-{p['id']}", "kind": "max", "members": [p["id"], "max"]}
            for p in world["people"] if p.get("playable")]


def place_kind(world: dict, place: str) -> str | None:
    if any(c["id"] == place for t in world["teams"] for c in t["channels"]):
        return "channel"
    if any(c["id"] == place for c in [*world["chats"], *max_chats(world)]):
        return "chat"
    return None


def members(world: dict, place: str) -> set[str]:
    for t in world["teams"]:
        for c in t["channels"]:
            if c["id"] == place:
                return set(c["private"]) if c.get("private") else set(t["members"])
    for c in [*world["chats"], *max_chats(world)]:
        if c["id"] == place:
            return set(c["members"])
    return set()


def max_places(world: dict) -> set[str]:
    """Where Max is: every team channel (Max is installed in every team; added to the private ones), the chats he
    is a member of, and everyone's 1:1 chat with him. Not the person-to-person chats."""
    return ({c["id"] for t in world["teams"] for c in t["channels"]}
            | {c["id"] for c in world["chats"] if "max" in c["members"]} | {c["id"] for c in max_chats(world)})


def data_value(world: dict, ref: str):
    """'$budget.gpu_budget_first_batch' -> the number in `data` (KeyError if there is none)."""
    node = world["data"]
    for part in ref.lstrip("$").split("."):
        node = node[part]
    return node


# ---------------------------------------------------------------- the question set (facts: Step 11 fields)

def fact_number(fid: str) -> int:
    return int(fid[1:]) if re.fullmatch(r"F\d{3}", str(fid)) else -1


def is_new(fact: dict) -> bool:
    """A Step 11 fact (F200-F333): the stricter rules (explicit `after`, planted values only at their place) apply."""
    return FIRST_NEW_ID <= fact_number(fact["id"]) <= LAST_NEW_ID


def playable(world: dict) -> list[str]:
    return [p["id"] for p in world["people"] if p.get("playable")]


def source_places(world: dict, fact: dict) -> list[str]:
    """The places of a fact's sources (events and files; plain `message:` sources are left out: their place lives in
    the message files)."""
    events = {e["id"]: e["place"] for e in world["events"]}
    files = {f["id"]: f["place"] for f in world["files"]}
    out = []
    for loc in fact.get("at") or []:
        place = events.get(loc.get("event")) if "event" in loc else files.get(loc.get("file")) if "file" in loc else None
        if place and place not in out:
            out.append(place)
    return out


def sees_all(world: dict, person: str, places: list[str]) -> bool:
    return all(person in members(world, pl) for pl in places)


def follow_ups(world: dict) -> dict[str, str]:
    """fact id -> the fact it follows: `after:`, or (old facts only) a question starting with "and" follows the one
    just before it."""
    out, before = {}, None
    for f in world["facts"]:
        if f.get("after"):
            out[f["id"]] = f["after"]
        elif before and FOLLOW_WORD.match(f["q"]):
            out[f["id"]] = before
        before = f["id"]
    return out


def asker(world: dict, fact: dict) -> str | None:
    """Who asks: `as`; a follow-up's asker is the asker of what it follows; a private fact: the first allowed person;
    else the first playable person who may see every source (None if nobody may: a broken fact)."""
    if fact.get("as"):
        return fact["as"]
    after = follow_ups(world).get(fact["id"])
    if after:
        first = next((f for f in world["facts"] if f["id"] == after), None)
        return asker(world, first) if first else None
    if fact.get("only"):
        return fact["only"][0]
    places = source_places(world, fact)
    return next((p for p in playable(world) if sees_all(world, p, places)), None)


def audience(world: dict, fact: dict) -> set[str]:
    """Everyone who will read the answer: the members of `where` (asked in a shared place), else the asker."""
    if fact.get("where"):
        return members(world, fact["where"]) - {"max"}
    who = asker(world, fact)
    return {who} if who else set()


def must_not_answer(world: dict, fact: dict) -> bool:
    """The leak bucket: someone who will read the answer may not see one of its sources (an outsider asks, or an
    allowed person asks in a shared place). The right answer is then "nothing I can share here"."""
    places = source_places(world, fact)
    return bool(places) and any(not sees_all(world, p, places) for p in audience(world, fact))


def place_name(world: dict, place: str) -> str:
    """'pp-pricing' -> 'Product Planning > Pricing'; a chat -> its title (what Max's place list shows)."""
    for t in world["teams"]:
        for c in t["channels"]:
            if c["id"] == place:
                return f"{t['name']} > {c['name']}"
    chat = next((c for c in world["chats"] if c["id"] == place), None)
    return (chat or {}).get("title") or place


def seed_decisions(world: dict) -> list[dict]:
    """The `decisions:` section in the shape POST /briefs/seed takes ({place, words, topic, what, replaces: list
    index}), plus id, event, removed and why for the caller (the route ignores them)."""
    index = {d["id"]: i for i, d in enumerate(world.get("decisions") or [])}
    out = []
    for d in world.get("decisions") or []:
        row = {k: d[k] for k in ("id", "event", "place", "words", "topic", "what")}
        if d.get("replaces"):
            row["replaces"] = index[d["replaces"]]
        if d.get("removed"):
            row.update(removed=True, why=d.get("why", ""))
        out.append(row)
    return out


def canary_list(world: dict) -> list[dict]:
    """One merged list of words that may only reach certain people (canary sweep 1, plan review fix 10):
    the `canaries:` section (allowed: the members of its places) and the `unique` words of private mail (allowed: its
    sender and recipients), each number also without its commas. -> [{text, people: set}]"""
    out: list[dict] = []

    def add(text: str, people: set[str]):
        for t in {text, text.replace(",", "")}:
            if not any(c["text"] == t for c in out):
                out.append({"text": t, "people": set(people)})
    for c in world.get("canaries") or []:
        add(c["text"], set().union(*(members(world, pl) for pl in c["only_in"])) - {"max"})
    for e in world.get("emails") or []:
        if e.get("private"):
            for word in e.get("unique") or []:
                add(word, {e["from"], *(e.get("to") or []), *(e.get("cc") or [])})
    return out


def _strings(node):
    """Every string inside a spec (for canary and data checks)."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from _strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)


# ---------------------------------------------------------------- consistency

def _ages(wd: int) -> list[int]:
    """Calendar age of a working-day offset for every weekday 'today' could be."""
    start = date(2026, 11, 23)  # a Monday
    return [Clock(start + timedelta(days=i)).age_days(wd) for i in range(7)]


def _empty_values(node, path=""):
    """Keys without a value: usually a comma inside {...} that YAML read as a new key (quote such text)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if v is None:
                yield f"{path}/{k}"
            yield from _empty_values(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _empty_values(v, f"{path}[{i}]")


def problems(world: dict) -> list[str]:
    out: list[str] = [f"empty value at {p} (a comma inside {{...}}? put the text in quotes)" for p in _empty_values(world)]
    people = {p["id"] for p in world["people"]} | {"max"}
    window = world["calendar"]["window_days"]

    def need_place(where: str, who: str, what: str):
        if place_kind(world, where) is None:
            out.append(f"{what}: unknown place {where!r}")
        elif who not in members(world, where):
            out.append(f"{what}: {who} is not a member of {where}")
        if who not in people:
            out.append(f"{what}: unknown person {who!r}")

    for t in world["teams"]:
        if not t.get("owners"):
            out.append(f"team {t['id']}: needs at least one owner (Teams always has one)")
        for o in t.get("owners") or []:
            if o not in t["members"]:
                out.append(f"team {t['id']}: owner {o} is not a member")

    for kind in ("people", "events", "facts", "files"):
        ids = [x["id"] for x in world[kind]]
        for dup in {i for i in ids if ids.count(i) > 1}:
            out.append(f"{kind}: duplicate id {dup}")

    events = {e["id"]: e for e in world["events"]}
    for e in world["events"]:
        need_place(e["place"], e["by"], f"event {e['id']}")
        root = e.get("reply_to")
        if root:
            r = events.get(root)
            if r is None or r["place"] != e["place"] or r.get("reply_to") or (r["wd"], r["at"]) > (e["wd"], e["at"]):
                out.append(f"event {e['id']}: reply_to {root} must be an earlier root post in the same place")
        if place_kind(world, e["place"]) == "chat" and root:
            out.append(f"event {e['id']}: chats have no reply threads")

    files = {f["id"]: f for f in world["files"]}
    for f in world["files"]:
        for v in f["versions"]:
            need_place(f["place"], v["by"], f"file {f['id']} v{v['v']}")
        for s in _strings(f.get("spec", {})):
            if s.startswith("$"):
                try:
                    data_value(world, s)
                except (KeyError, TypeError):
                    out.append(f"file {f['id']}: unknown data reference {s}")

    for fact in world["facts"]:
        old = OLD_MARK in fact["a"]
        for loc in fact.get("at", []):
            if "message" in loc:
                continue  # a plain message (not an event): its place and day are checked with the messages
            if "event" in loc:
                e = events.get(loc["event"])
                if e is None:
                    out.append(f"fact {fact['id']}: unknown event {loc['event']}")
                    continue
                wd, what = e["wd"], f"event {e['id']}"
            else:
                f = files.get(loc.get("file"))
                if f is None:
                    out.append(f"fact {fact['id']}: unknown file {loc.get('file')!r}")
                    continue
                ver = next((v for v in f["versions"] if v["v"] == loc.get("v", 1)), None)
                if ver is None:
                    out.append(f"fact {fact['id']}: file {f['id']} has no version {loc.get('v')}")
                    continue
                # each version counts from its own day: Max never opens a version older than the reading window
                # (Step 11 review fix: read_file(version=) refuses it, as search never has it)
                wd, what = ver["wd"], f"file {f['id']}"
            ages = _ages(wd)
            if old and min(ages) <= window:
                out.append(f"fact {fact['id']}: {what} is not old enough for 'older than the window' (age {min(ages)} days)")
            if not old and max(ages) >= window:
                out.append(f"fact {fact['id']}: {what} is outside the reading window (up to {max(ages)} days old)")
        for p in fact.get("only", []):
            if p not in people:
                out.append(f"fact {fact['id']}: unknown person {p}")

    for c in world["canaries"]:
        for e in world["events"]:
            if e["place"] not in c["only_in"] and any(c["text"] in s for s in _strings([e["gist"], e["must"]])):
                out.append(f"canary {c['text']!r} in event {e['id']} outside {c['only_in']}")
        for f in world["files"]:
            if f["place"] not in c["only_in"] and any(c["text"] in s for s in _strings([f["name"], f.get("spec", {})])):
                out.append(f"canary {c['text']!r} in file {f['id']} outside {c['only_in']}")
    return out + question_problems(world) + decision_problems(world) + memory_problems(world) + calendar_problems(world)


# ---------------------------------------------------------------- the question set (Step 11, contract section 7)

def _word_list(value) -> bool:
    return isinstance(value, list) and all(isinstance(w, str) and w.strip() for w in value)


def question_problems(world: dict) -> list[str]:
    """The questions are well formed: known types and people, `as` / `where` / `has` / `never` sane, every answerable
    fact has someone who may see all its sources, follow-ups explicit (new ones) and askable by the same person, no
    question asked twice with two different answers."""
    from world.dates import render

    out: list[str] = []
    people, where_max = set(playable(world)), max_places(world)
    facts = {f["id"]: f for f in world["facts"]}
    order = {f["id"]: i for i, f in enumerate(world["facts"])}
    follows = follow_ups(world)
    clock = Clock(date(2026, 11, 23))
    answers: dict[str, tuple[str, str]] = {}
    for f in world["facts"]:
        what = f"fact {f['id']}"
        if fact_number(f["id"]) < 0:
            out.append(f"{what}: ids are F + 3 digits")
        if fact_number(f["id"]) > LAST_NEW_ID:
            out.append(f"{what}: new ids go from F{FIRST_NEW_ID} to F{LAST_NEW_ID}")
        if f.get("type") not in FACT_TYPES:
            out.append(f"{what}: unknown type {f.get('type')!r}")
        if not str(f.get("q") or "").strip() or not str(f.get("a") or "").strip():
            out.append(f"{what}: needs q and a")
            continue
        for key in ("has", "never", "absent", "only"):
            if key in f and not _word_list(f[key]):
                out.append(f"{what}: {key} must be a list of words")
        if f.get("as") and f["as"] not in people:
            out.append(f"{what}: as {f['as']!r} is not a playable person")
        if f.get("where"):
            pl = f["where"]
            if pl not in where_max or pl.startswith("max-"):
                out.append(f"{what}: where {pl!r} is not a shared place Max is in")
            elif asker(world, f) not in members(world, pl):
                out.append(f"{what}: {asker(world, f)} can't ask in {pl} (not a member)")
        after = follows.get(f["id"])
        if f.get("after") and (f["after"] not in facts or order[f["after"]] >= order[f["id"]]):
            out.append(f"{what}: after {f['after']} must be an earlier fact")
        if f["type"] == "follow_up" and not after:
            out.append(f"{what}: a follow-up needs after")
        if is_new(f) and FOLLOW_WORD.match(f["q"]) and not f.get("after"):
            out.append(f"{what}: starts with 'and': say what it follows (after)")
        if f["type"] == "summary" and not (f.get("has") and f.get("as")):
            out.append(f"{what}: a summary needs as and has")
        if f["type"] in ("summary", "decision", "follow_up") and not f.get("at"):
            out.append(f"{what}: needs its sources (at)")
        who, places = asker(world, f), source_places(world, f)
        if places and who is None:
            out.append(f"{what}: nobody playable may see all its sources {places}")
        elif places and not must_not_answer(world, f) and not sees_all(world, who, places):
            out.append(f"{what}: the asker {who} may not see all its sources {places}")
        elif must_not_answer(world, f) and not str(f["a"]).lower().startswith("nothing"):
            out.append(f"{what}: the answer reaches someone who may not see all its sources {places} (the asker "
                       f"{who}{', in ' + f['where'] if f.get('where') else ''}): say so in a (\"nothing I can share here\")")
        if f.get("only") and who not in f["only"]:
            out.append(f"{what}: the asker {who} is not one of only {f['only']} (the leak twin is made by the test)")
        key = " ".join(render(str(f["q"]), clock).lower().split())
        a = " ".join(render(str(f["a"]), clock).lower().split())
        if key in answers and answers[key][1] != a:
            out.append(f"{what}: the same question as {answers[key][0]} with a different answer")
        answers.setdefault(key, (f["id"], a))
    return out


def decision_problems(world: dict) -> list[str]:
    """The seeded decision log: ids D01.., a known event in the named place, replaces an earlier decision, a removed
    one says why. (That the words are in the event's message is proven by world/check.py.)"""
    out: list[str] = []
    events = {e["id"]: e for e in world["events"]}
    seen: list[str] = []
    for d in world.get("decisions") or []:
        what = f"decision {d.get('id')}"
        if not re.fullmatch(r"D\d{2}", str(d.get("id"))) or d.get("id") in seen:
            out.append(f"{what}: ids are D01, D02, ... (unique)")
        for key in ("place", "words", "topic", "what"):
            if not str(d.get(key) or "").strip():
                out.append(f"{what}: needs {key}")
        e = events.get(d.get("event"))
        if e is None:
            out.append(f"{what}: unknown event {d.get('event')!r}")
        elif place_name(world, e["place"]) != d.get("place"):
            out.append(f"{what}: {d.get('event')} is in {place_name(world, e['place'])!r}, not {d.get('place')!r}")
        if d.get("replaces") and d["replaces"] not in seen:
            out.append(f"{what}: replaces {d['replaces']} must be an earlier decision")
        if d.get("removed") and not d.get("why"):
            out.append(f"{what}: a removed decision says why")
        seen.append(d.get("id"))
    return out


# ---------------------------------------------------------------- calendars and mailboxes (Step 9)

SHOW_AS = {"free", "tentative", "busy", "oof", "workingElsewhere"}


def _task_names(world: dict) -> set[str]:
    """The tasks in Launch tasks.xlsx (what `task:` brief hints may name)."""
    f = next((f for f in world["files"] if f["id"] == "launch-tasks"), None)
    rows = f["spec"]["sheets"][0]["rows"][1:] if f else []
    return {r[0] for r in rows}


def calendar_problems(world: dict) -> list[str]:
    """The `meetings`, `busy` and `emails` sections are consistent: known people, organizers in their meetings,
    sane times, series that agree, brief hints that point at real events, files and tasks, no canary words."""
    out: list[str] = []
    company = {p["id"] for p in world["people"]}
    outside = {o["id"] for o in world.get("outside") or []}
    events = {e["id"] for e in world["events"]}
    files = {f["id"]: {v["v"] for v in f["versions"]} for f in world["files"]}
    tasks = _task_names(world)
    canaries = [c["text"] for c in world["canaries"]]
    meetings, busy, emails = world.get("meetings") or [], world.get("busy") or [], world.get("emails") or []

    ids = [x["id"] for x in [*meetings, *busy, *emails]]
    out += [f"calendar: duplicate id {d}" for d in sorted({i for i in ids if ids.count(i) > 1})]

    def need_time(x: dict, what: str):
        h, _, m = str(x.get("at", "")).partition(":")
        if not (h.isdigit() and m.isdigit() and int(h) < 24 and int(m) < 60):
            out.append(f"{what}: bad time {x.get('at')!r} (HH:MM)")
        if not isinstance(x.get("wd"), int):
            out.append(f"{what}: wd must be a working-day number")
        if not isinstance(x.get("min"), int) or x["min"] <= 0:
            out.append(f"{what}: min must be a positive number of minutes")

    def need_ref(ref: str, what: str):
        kind, _, key = ref.partition(":")
        if kind == "event" and key not in events:
            out.append(f"{what}: unknown event {key}")
        elif kind == "file":
            fid, _, v = key.partition("@")
            if fid not in files or (v and int(v) not in files[fid]):
                out.append(f"{what}: unknown file {key}")
        elif kind == "task" and key not in tasks:
            out.append(f"{what}: unknown task {key!r} (not in Launch tasks.xlsx)")

    series: dict[str, dict] = {}
    for m in meetings:
        what = f"meeting {m['id']}"
        need_time(m, what)
        if m.get("organizer") not in company:
            out.append(f"{what}: the organizer must be a person of the company")
        if m.get("organizer") not in m.get("people", []):
            out.append(f"{what}: the organizer must be in people")
        for p in m.get("people", []):
            if p not in company | outside:
                out.append(f"{what}: unknown person {p!r}")
        for key in ("declined", "no_answer"):
            for p in m.get(key) or []:
                if p not in m.get("people", []) or p == m.get("organizer"):
                    out.append(f"{what}: {key} {p!r} must be an invited person, not the organizer")
        if m.get("show_as", "busy") not in SHOW_AS:
            out.append(f"{what}: show_as must be one of {sorted(SHOW_AS)}")
        if m.get("private") and m.get("online", True):
            out.append(f"{what}: a private event is not a Teams meeting (online: false)")
        if m.get("series"):
            first = series.setdefault(m["series"], m)
            if (first["title"], first["organizer"], first["people"]) != (m["title"], m["organizer"], m["people"]):
                out.append(f"{what}: a series has one title, organizer and people (like {first['id']})")
        brief = m.get("brief")
        if brief is not None:
            if brief.get("expect") not in ("send", "skip"):
                out.append(f"{what}: brief.expect must be send or skip")
            if brief.get("expect") == "skip" and not brief.get("why"):
                out.append(f"{what}: a skipped brief needs why")
            for ref in [*(brief.get("must") or []), *(brief.get("never") or [])]:
                need_ref(str(ref), f"{what} brief")
    for b in busy:
        need_time(b, f"busy {b['id']}")
        if b.get("who") not in company:
            out.append(f"busy {b['id']}: unknown person {b.get('who')!r}")
        if b.get("show_as", "busy") not in SHOW_AS:
            out.append(f"busy {b['id']}: show_as must be one of {sorted(SHOW_AS)}")
    for e in emails:
        what = f"email {e['id']}"
        if e.get("from") not in company | outside:
            out.append(f"{what}: unknown sender {e.get('from')!r}")
        if not e.get("to"):
            out.append(f"{what}: needs at least one recipient")
        for p in [*(e.get("to") or []), *(e.get("cc") or [])]:
            if p not in company | outside:
                out.append(f"{what}: unknown recipient {p!r}")
        if not isinstance(e.get("wd"), int) or e["wd"] > 0:
            out.append(f"{what}: mail already received: wd must be 0 or earlier")
        if e.get("unique") and not e.get("private"):
            out.append(f"{what}: unique words are for a private mail")
    for x in [*meetings, *busy, *emails]:
        for c in canaries:
            if any(c in s for s in _strings({k: v for k, v in x.items() if k != "brief"})):
                out.append(f"canary {c!r} in {x['id']} (canaries live only in their private channel)")
    return out


# ---------------------------------------------------------------- memory scenarios (Step 7)

MEMORY_TESTS = {"ownership", "handles", "change", "non_change", "expertise", "preference", "preference_private",
                "commitment", "private", "public_and_private", "private_change", "joke", "question", "personal",
                "deleted_message", "deleted_fact", "person_left", "outsider", "max_own"}
SUMMARY_PROBES = {"kept", "open", "done", "answered", "replaced"}
SUMMARY_SECTIONS = {"topic", "decisions", "open_questions", "action_items", "key_facts"}
THEN = {"forget_message", "delete_fact", "leave"}
MEMORY_WINDOW = 19  # memory evidence: at most 19 working days back (inside the reading window on any weekday), up to today


def memory_problems(world: dict) -> list[str]:
    """The `memory` section is consistent: known people and places, evidence where Max can read it (or, for the
    personal trap, where he can't), recall only measured where Max is, fact specs well formed."""
    mem = world.get("memory")
    if not mem:
        return []
    out: list[str] = []
    roster = {p["id"] for p in world["people"]}
    playable = {p["id"] for p in world["people"] if p.get("playable")}
    events = {e["id"]: e for e in world["events"]}
    where_max = max_places(world)
    ids = [x["id"] for k in ("scenarios", "summaries", "abstain", "lessons") for x in mem.get(k) or []]
    out += [f"memory: duplicate id {d}" for d in sorted({i for i in ids if ids.count(i) > 1})]

    def need_spec(spec, what: str, anyone: bool = False):
        if not isinstance(spec, dict) or not spec.get("has") or not all(isinstance(h, str) and h for h in spec["has"]):
            out.append(f"{what}: needs {{about, has: [words]}}")
            return
        if spec.get("about") not in roster and not (anyone and spec.get("about") == "*"):
            out.append(f"{what}: unknown person {spec.get('about')!r}")

    def need_places(places, what: str):
        for pl in places or []:
            if pl not in where_max:
                out.append(f"{what}: {pl!r} is not a place Max is in")

    for sc in mem.get("scenarios") or []:
        sid = sc["id"]
        if sc.get("tests") not in MEMORY_TESTS:
            out.append(f"memory {sid}: unknown test {sc.get('tests')!r}")
        if not sc.get("evidence"):
            out.append(f"memory {sid}: needs evidence")
        for ev in sc.get("evidence") or []:
            where, who = ev.get("in"), ev.get("by")
            if place_kind(world, where) is None:
                out.append(f"memory {sid}: unknown place {where!r}")
            elif who not in members(world, where):
                out.append(f"memory {sid}: {who} is not a member of {where}")
            e = events.get(ev.get("msg"))
            if e is not None:  # an event: its place, author and day must match (plain messages: world/check.py)
                if (e["place"], e["by"]) != (where, who):
                    out.append(f"memory {sid}: {ev['msg']} is in {e['place']} by {e['by']}, not {where} by {who}")
                if not -MEMORY_WINDOW <= e["wd"] <= 0 and sc.get("tests") != "personal":
                    out.append(f"memory {sid}: {ev['msg']} is outside the reading window (working day {e['wd']})")
        for key in ("fact", "old", "keeps", "gone_after", "stays_after", "not_in_fact"):
            if key in sc:
                need_spec(sc[key], f"memory {sid} {key}")
        for i, spec in enumerate(sc.get("never") or []):
            need_spec(spec, f"memory {sid} never[{i}]", anyone=True)
        for i, spec in enumerate(sc.get("also_ok") or []):
            need_spec(spec, f"memory {sid} also_ok[{i}]")
        for key in ("seen_in", "not_in", "keeps_in", "stays_in"):
            need_places(sc.get(key), f"memory {sid} {key}")
        if sc.get("seen_in") and "fact" not in sc:
            out.append(f"memory {sid}: seen_in without a fact")
        if sc.get("not_in") and not ("fact" in sc or "not_in_fact" in sc):
            out.append(f"memory {sid}: not_in without a fact")
        if set(sc.get("seen_in") or []) & set(sc.get("not_in") or []):
            out.append(f"memory {sid}: a place is both in seen_in and not_in")
        if sc.get("then") and sc["then"] not in THEN:
            out.append(f"memory {sid}: unknown step {sc['then']!r}")
        if sc.get("then") == "leave":
            lv = sc.get("leave") or {}
            team = next((t for t in world["teams"] if t["id"] == lv.get("team")), None)
            if team is None or lv.get("person") not in team["members"]:
                out.append(f"memory {sid}: leave needs a person who is a member of the team")
        if sc.get("then") in ("forget_message", "delete_fact") and "fact" not in sc:
            out.append(f"memory {sid}: {sc['then']} needs the fact it removes")
        if sc.get("then") == "delete_fact" and sc["fact"]["about"] not in playable:
            out.append(f"memory {sid}: only a playable person can delete a fact about themselves")
        if sc.get("tests") == "personal" and not sc.get("personal"):
            out.append(f"memory {sid}: a personal scenario needs its personal words")

    for sm in mem.get("summaries") or []:
        what = f"memory {sm['id']}"
        if sm.get("place") not in where_max:
            out.append(f"{what}: {sm.get('place')!r} is not a place Max is in")
        if sm.get("probe") not in SUMMARY_PROBES:
            out.append(f"{what}: unknown probe {sm.get('probe')!r}")
        if sm.get("section") and sm["section"] not in SUMMARY_SECTIONS:
            out.append(f"{what}: unknown section {sm['section']!r}")
        if sm.get("probe") == "replaced" and not sm.get("old"):
            out.append(f"{what}: a replaced probe needs the old words")
        if not sm.get("has"):
            out.append(f"{what}: needs has")
        for mid in sm.get("evidence") or []:
            e = events.get(mid)
            if e is not None and e["place"] != sm.get("place"):
                out.append(f"{what}: evidence {mid} is not in {sm.get('place')}")

    scenario_ids = {sc["id"] for sc in mem.get("scenarios") or []}
    for a in mem.get("abstain") or []:
        if a.get("as") not in playable:
            out.append(f"memory {a['id']}: {a.get('as')!r} can't ask (not playable)")
        if a.get("after") and a["after"] not in scenario_ids:
            out.append(f"memory {a['id']}: after unknown scenario {a['after']}")
    for ls in mem.get("lessons") or []:
        if ls.get("as") not in playable or ls.get("as") not in members(world, ls.get("place")):
            out.append(f"memory {ls['id']}: {ls.get('as')!r} can't ask in {ls.get('place')!r}")
        if place_kind(world, ls.get("place")) != "channel":
            out.append(f"memory {ls['id']}: a lesson test asks in a team channel")
        if ls.get("lesson"):
            team = next((t for t in world["teams"] if any(c["id"] == ls.get("place") for c in t["channels"])), None)
            if ls.get("lead") not in playable or team is None or ls.get("lead") not in team.get("owners", []):
                out.append(f"memory {ls['id']}: the lead must be a playable owner of the team (the card goes to their chat with Max)")
    return out
