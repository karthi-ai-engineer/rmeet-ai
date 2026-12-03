"""
The fact sheet (world/facts.yaml): loading it and checking it is consistent before anything is made from it.

  world = load()
  problems(world)      -> list of readable problems ([] = consistent)
  members(world, place) / place_kind(world, place) / data_value(world, "$budget.gpu_budget_first_batch")

The window rule: facts Max must answer live at most 19 working days back (at most 29 calendar days on any weekday);
"older than the window" facts at least 24 back (at least 32 calendar days). Checked for all 7 weekdays.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import yaml

from world.dates import Clock

ROOT = Path(__file__).resolve().parent
FACTS = ROOT / "facts.yaml"
OLD_MARK = "older than the reading window"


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
    return out + memory_problems(world) + calendar_problems(world)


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
