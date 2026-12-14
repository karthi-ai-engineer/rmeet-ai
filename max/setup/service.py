"""
The setup page for the team lead (Step 10; docs/plans/step-10.md, API: docs/plans/step-10-api.md).

Who may change what (Max checks every save himself; the page only hides what the viewer can't change):
| Who | May change |
|---|---|
| Setup admins: the owners of Max's home team (MAX_HOME_TEAM, a Graph team id) + MAX_SETUP_ADMINS | everything |
| The owners of another team | only their team's places (reading on/off, history) |
| A group chat's members | only that chat's reading and history |
Guests (role "guest", or another tenant) are never admins or owners. Teams can't say who owns what: nothing is saved.

Where values live: places in Max's database (max/store/setup.py); everything else in the limits file
(LimitsStore.update: checked, all or nothing). Every change goes to the change log. Applied at once: a place off is
hidden at once and forgotten in the background (Setup.work, also after a restart; a place that fails is tried again
with growing waits, [setup] place_retry_s up to place_retry_max_s); on again or a longer history: read back at once;
times: the nightly loops wake up and the system jobs are set again.

  setup = Setup(knowledge, answers, settings)
  status, body = await setup.get(user)            # GET /setup
  status, body = await setup.save(user, "time", {"version": 17, "changes": {...}})
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import typing
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from limits import DAY_NAMES, DEFAULTS_FILE, Limits, LimitsBroken, LimitsConflict, LimitsInvalid, LimitsSaveError
from max.graph.client import GraphError
from max.store import knowledge as kn
from max.store import memory as mem
from max.store import setup as ss

log = logging.getLogger("max.setup")

NOT_CONFIGURED = "Setup isn't configured: ask IT to set MAX_HOME_TEAM"
WHO_DOWN = "Teams can't say who you are right now: try again"
NOT_ALLOWED = "Only the team lead can change this"

# the setup page's keys -> (section, name in the limits file, how the page and the change log name it)
TIME = {"team_timezone": ("time", "team_timezone", "Time zone"), "work_days": ("time", "work_days", "Work days"),
        "work_start": ("time", "work_start", "Working hours start"), "work_end": ("time", "work_end", "Working hours end"),
        "nightly_check_at": ("knowledge", "nightly_check_at", "Nightly check"),
        "digest_on": ("digest", "on", "Weekly digest"), "digest_day": ("digest", "day", "Digest day"),
        "digest_time": ("digest", "time", "Digest time")}
APPROVALS = {"post_elsewhere": ("approvals", "post_elsewhere", "Posts in another place"),
             "tasks": ("approvals", "tasks", "Plans and tasks")}
STYLE = {"emoji": ("style", "emoji", "Emoji"),
         "follow_up_window_min": ("messages", "follow_up_window_min", "Follow-up window")}
SCREENS = {"time": TIME, "approvals": APPROVALS, "style": STYLE}
CHOICES = ["asker", "lead", "either"]
FIXED = [{"action": "email", "who": "asker", "why": "Emails go out in the asker's name"},
         {"action": "meetings", "who": "asker", "why": "Meetings are booked in the asker's name"}]
# the 8 main limits (field, label, unit, step)
MAIN = [("ai.daily_budget_usd", "Daily AI budget", "$ / day", 0.5),
        ("ai.test_budget_usd_per_week", "Weekly test budget", "$ / week", 0.5),
        ("messages.private_per_person_per_day", "Private messages per person", "per day", 1),
        ("messages.chases_per_task_per_day", "Chases per task", "per day", 1),
        ("jobs.active_per_person", "Reminders per person", "active", 1),
        ("approvals.expire_after_h", "Approvals expire after", "hours", 1),
        ("messages.follow_up_window_min", "Follow-up window", "minutes", 1),
        ("search.max_searches_per_question", "Searches per question", "searches", 1)]
# on other screens (not repeated under "every other limit")
ELSEWHERE = {f"{s}.{n}" for screen in SCREENS.values() for s, n, _ in screen.values()} | \
    {"knowledge.history_window_days", "knowledge.history_choices"}


class Refused(Exception):
    def __init__(self, status: int, body: dict):
        super().__init__(body.get("error", ""))
        self.status, self.body = status, body


@dataclass
class Who:
    id: str
    name: str = ""
    admin: bool = False
    owner_of: set[str] = field(default_factory=set)      # Graph team ids
    home: dict = field(default_factory=dict)              # {"name", "ok", "problem"}
    guest_in: set[str] = field(default_factory=set)       # group chats where this person is a guest (or Teams can't say)

    @property
    def role(self) -> str:
        return "admin" if self.admin else "owner" if self.owner_of else "member"


def _why_lines() -> dict[str, str]:
    """The comments in limits.toml (`name = value  # why`): what each limit is for."""
    out, section = {}, ""
    for line in DEFAULTS_FILE.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\[(\w+)\]", line)
        if m:
            section = m.group(1)
            continue
        m = re.match(r"^(\w+)\s*=\s*.*?#\s*(.+)$", line)
        if m and section:
            out[f"{section}.{m.group(1)}"] = m.group(2).strip()
    return out


def _field_info(section: str, name: str):
    sec = Limits.model_fields.get(section)
    model = sec.annotation if sec is not None else None
    return model.model_fields.get(name) if model is not None and hasattr(model, "model_fields") else None


def _kind(info) -> str:
    t = info.annotation
    if t is bool:
        return "bool"
    if t is int:
        return "int"
    if t is float:
        return "number"
    if typing.get_origin(t) is list:
        return "list"
    return "text"


def _bounds(info) -> tuple:
    """(min, max, min_exclusive, max_exclusive): "more than 0" (gt) is not "0 or more" (ge)."""
    lo = hi = None
    lo_ex = hi_ex = False
    for m in info.metadata:
        for name, exclusive, is_lo in (("ge", False, True), ("gt", True, True), ("le", False, False),
                                       ("lt", True, False)):
            v = getattr(m, name, None)
            if v is None:
                continue
            if is_lo:
                lo, lo_ex = v, exclusive
            else:
                hi, hi_ex = v, exclusive
    return lo, hi, lo_ex, hi_ex


def _shown(v):
    """A value as the change log shows it."""
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    return "" if v is None else str(v)


class Setup:
    def __init__(self, knowledge, answers, settings):
        self.knowledge, self.answers = knowledge, answers
        self.conn = knowledge.conn
        self.home_team = (getattr(settings, "max_home_team", "") or "").strip()
        self.admins = set(getattr(settings, "setup_admins", set()) or set())
        self._save = asyncio.Lock()                   # one save at a time (all or nothing, the log in order)
        self._wake = asyncio.Event()
        self.working: asyncio.Task | None = None

    @property
    def limits(self):
        """The limits file Max uses (the knowledge's, read when needed)."""
        return self.knowledge.limits

    # ---------------------------------------------------------------- who is asking
    async def who(self, user: str) -> Who:
        """Raises Refused(503) when Teams can't say who owns what (never "allowed" by default). A team Teams doesn't
        know (404: deleted, or Max removed from it) has no owners: it never blocks Setup for everyone else."""
        w = Who(id=user, name=self.knowledge.names.get(user, ""), admin=user in self.admins)
        teams = {p["team_id"] for p in kn.places(self.conn) if p["kind"] == "channel" and p.get("team_id")}
        home_name = next((p["name"].split(" > ")[0] for p in kn.places(self.conn)
                          if p.get("team_id") == self.home_team), "") if self.home_team else ""
        w.home = {"name": home_name, "ok": bool(self.home_team and home_name), "problem": None}
        try:
            for team in sorted(teams | ({self.home_team} if self.home_team else set())):
                try:
                    owners = await self.knowledge.owners_of_team(team)
                except GraphError as e:
                    if e.status != 404:
                        raise
                    if team == self.home_team:                        # unknown home team, or Max was removed
                        w.home["ok"] = False
                    else:
                        log.info("setup: team %s not found in Teams: no owners", team)
                    continue
                if user in owners:
                    w.owner_of.add(team)
        except Exception as e:
            log.warning("setup: owners unknown: %s", e)
            raise Refused(503, {"error": WHO_DOWN})
        for p in self._listed():                          # group chats: guests never change a chat's setting
            if p["kind"] == "chat" and user in p["members"]:
                try:
                    if user in await self.knowledge.guests_in(p["key"]):
                        w.guest_in.add(p["key"])
                except Exception as e:                    # Teams can't say: no changes there (never allowed by default)
                    log.warning("setup: members of %s unknown: %s", p["name"], e)
                    w.guest_in.add(p["key"])
        if not w.home["ok"]:
            w.home["problem"] = NOT_CONFIGURED
        if self.home_team and self.home_team in w.owner_of and w.home["ok"]:
            w.admin = True
        if not w.name:
            try:
                w.name = next((u.get("displayName", "") for u in await self.knowledge.directory() if u.get("id") == user),
                              "")
            except Exception:
                w.name = ""
        return w

    # ---------------------------------------------------------------- places
    def _listed(self) -> list[dict]:
        """The places the setup page lists: channels and group chats (not 1:1 chats with Max, not meeting chats)."""
        return [p for p in kn.places(self.conn)
                if p["kind"] == "channel" or (p["kind"] == "chat" and p.get("chat_type") == "group")]

    @staticmethod
    def _sees(w: Who, p: dict) -> bool:
        if p["kind"] == "chat" or p["private"]:
            return w.id in p["members"]                   # private channel names: members only, admins too
        return w.admin or p.get("team_id") in w.owner_of or w.id in p["members"]

    @staticmethod
    def _may_change(w: Who, p: dict) -> bool:
        if p["kind"] == "chat":
            return w.id in p["members"] and p["key"] not in w.guest_in
        if p["private"] and w.id not in p["members"]:
            return False
        return w.admin or p.get("team_id") in w.owner_of

    def _state(self, s: dict | None) -> str:
        if s is None:
            return "ready"
        if s["pending"] == "forget" or (s["pending"] == "trim" and s["reading_on"]):
            return "forgetting"
        if not s["reading_on"]:
            return "off"
        return "reading" if s["pending"] == "read" else "ready"

    def _places(self, w: Who) -> list[dict]:
        default = self.limits.get().knowledge.history_window_days
        settings = ss.place_settings(self.conn)
        out = []
        for p in self._listed():
            if not self._sees(w, p):
                continue
            s = settings.get(p["key"])
            kind = "group_chat" if p["kind"] == "chat" else ("private_channel" if p["private"] else "channel")
            out.append({"key": p["key"], "name": p["name"], "kind": kind,
                        "team": p["name"].split(" > ")[0] if p["kind"] == "channel" else "",
                        "reading": bool(s["reading_on"]) if s else True,
                        "history_days": (s or {}).get("history_days") or default, "default_history_days": default,
                        "state": self._state(s), "can_change": self._may_change(w, p),
                        "changed_by": (s or {}).get("changed_by_name") or None, "changed_at": (s or {}).get("changed_at")})
        return out

    # ---------------------------------------------------------------- GET /setup
    async def get(self, user: str) -> tuple[int, dict]:
        try:
            w = await self.who(user)
        except Refused as e:
            return 200, self._view(Who(id=user, name=self.knowledge.names.get(user, "")), problem=e.body["error"],
                                   places=[])
        return 200, self._view(w)

    def _view(self, w: Who, problem: str | None = None, places: list[dict] | None = None) -> dict:
        lim = self.limits.get()
        places = self._places(w) if places is None else places
        admin = w.admin
        may_places = any(p["can_change"] for p in places)
        return {
            "viewer": {"id": w.id, "name": w.name, "role": w.role},
            "can_open": admin or may_places,
            "home_team": w.home or {"name": "", "ok": False, "problem": None},
            "may_edit": {"places": may_places, "approvals": admin, "time": admin, "limits": admin, "style": admin},
            "version": ss.version(self.conn),
            "problem": problem or (self.limits.problem if admin else None),
            "places": places,
            "history_choices": list(lim.knowledge.history_choices),
            "approvals": {"post_elsewhere": lim.approvals.post_elsewhere, "tasks": lim.approvals.tasks,
                          "choices": {"post_elsewhere": CHOICES, "tasks": CHOICES}, "fixed": FIXED} if admin else None,
            "time": {"team_timezone": lim.time.team_timezone, "work_days": lim.time.work_days.split(","),
                     "work_start": lim.time.work_start, "work_end": lim.time.work_end,
                     "nightly_check_at": lim.knowledge.nightly_check_at,
                     "digest": {"on": lim.digest.on, "day": lim.digest.day, "time": lim.digest.time}} if admin else None,
            "limits": self._limits_view(lim) if admin else None,
            "style": {"emoji": lim.style.emoji, "follow_up_window_min": lim.messages.follow_up_window_min}
            if admin else None,
        }

    def _limits_view(self, lim) -> dict:
        why = _why_lines()

        def row(dotted: str, label: str, unit: str = "", step=None) -> dict:
            section, name = dotted.split(".", 1)
            info = _field_info(section, name)
            lo, hi, lo_ex, hi_ex = _bounds(info)
            kind = _kind(info)
            return {"field": dotted, "label": label, "value": getattr(getattr(lim, section), name), "unit": unit,
                    "kind": kind, "min": lo, "max": hi, "min_exclusive": lo_ex, "max_exclusive": hi_ex,
                    "step": step if step is not None else (1 if kind == "int" else 0.1 if kind == "number" else None),
                    "why": why.get(dotted, ""), "section": section}

        main = [row(f, label, unit, step) for f, label, unit, step in MAIN]
        shown = {r["field"] for r in main} | ELSEWHERE
        rest = []
        for section, sec in Limits.model_fields.items():
            if not hasattr(sec.annotation, "model_fields"):     # [prices]: a table per model, not a limit field
                continue
            for name in sec.annotation.model_fields:
                dotted = f"{section}.{name}"
                if dotted not in shown:
                    rest.append(row(dotted, name.replace("_", " ").capitalize()))
        return {"main": main, "all": rest}

    # ---------------------------------------------------------------- GET /setup/changes
    async def changes(self, user: str) -> tuple[int, dict]:
        try:
            w = await self.who(user)
        except Refused as e:
            return e.status, e.body
        seen = {p["key"] for p in self._listed() if self._sees(w, p)}
        rows = []
        for c in ss.changes(self.conn, limit=self.limits.get().setup.changes_shown):
            if c["place_key"] and c["place_key"] not in seen:
                continue
            if not c["place_key"] and not w.admin:
                continue
            rows.append({"at": c["at"], "by_name": c["by_name"], "screen": c["screen"], "what": c["what"],
                         "old": _shown(json.loads(c["old"])) if c["old"] else "",
                         "new": _shown(json.loads(c["new"])) if c["new"] else ""})
        return 200, {"changes": rows}

    # ---------------------------------------------------------------- POST /setup/<screen>
    async def save(self, user: str, screen: str, body: dict) -> tuple[int, dict]:
        if screen not in ("places", "approvals", "time", "limits", "style"):
            return 404, {"error": "unknown screen"}
        changes = body.get("changes")
        version = body.get("version")
        if not isinstance(changes, dict) or not changes:
            return 400, {"error": "Some values are not right", "fields": {"": "nothing to save"}}
        async with self._save:
            w = None
            try:
                w = await self.who(user)
                if screen == "places":
                    done, note = await self._save_places(w, changes, version)
                else:
                    if not w.admin:
                        raise Refused(403, {"error": NOT_ALLOWED})
                    done, note = await self._save_settings(w, screen, changes, version)
            except Refused as e:
                body_ = dict(e.body)
                if e.status == 409 and "setup" not in body_ and w is not None:
                    body_["setup"] = self._view(w)          # who is asking: as checked for this save (no 2nd call)
                return e.status, body_
            if done:
                self._applied(screen, done)
            return 200, {"ok": True, "changed": [{"field": f, "old": o, "new": n} for f, o, n in done],
                         "note": note, "setup": self._view(w)}

    def _conflict(self, w: Who, version, screen: str, fields: set[str], places: set[str] = frozenset()):
        if version is None:
            return
        try:
            version = int(version)
        except (TypeError, ValueError):
            raise Refused(400, {"error": "Some values are not right", "fields": {"version": "must be a number"}})
        for c in ss.changes_since(self.conn, version):
            if (c["place_key"] and c["place_key"] in places) or (not c["place_key"] and c["field"] in fields):
                raise Refused(409, {"error": f"Changed meanwhile by {c['by_name'] or 'someone'}: reload"})

    async def _save_settings(self, w: Who, screen: str, changes: dict, version) -> tuple[list, str]:
        lim = self.limits.get()
        errors: dict[str, str] = {}
        update: dict[str, dict] = {}
        keys: dict[str, str] = {}                       # "section.name" -> the page's key
        labels: dict[str, str] = {}
        if screen == "limits":
            for dotted, value in changes.items():
                section, _, name = str(dotted).partition(".")
                if _field_info(section, name) is None:
                    errors[dotted] = "is not a known limit"
                    continue
                update.setdefault(section, {})[name] = value
                keys[f"{section}.{name}"] = dotted
                labels[dotted] = next((label for f, label, _, _ in MAIN if f == dotted),
                                      name.replace("_", " ").capitalize())
        else:
            table = SCREENS[screen]
            for key, value in changes.items():
                if key not in table:
                    errors[key] = "is not a setting here"
                    continue
                section, name, label = table[key]
                if key == "work_days":
                    if not isinstance(value, list) or not value or any(d not in DAY_NAMES for d in value):
                        errors[key] = "pick one or more days (Mon to Sun)"
                        continue
                    value = ",".join(d for d in DAY_NAMES if d in value)
                update.setdefault(section, {})[name] = value
                keys[f"{section}.{name}"] = key
                labels[key] = label
        if errors:
            raise Refused(400, {"error": "Some values are not right", "fields": errors})
        self._conflict(w, version, screen, set(keys))
        old = {d: getattr(getattr(lim, d.split(".")[0]), d.split(".")[1]) for d in keys}
        try:
            new = await asyncio.to_thread(self.limits.update, update)   # file locks may wait: never block the loop
        except LimitsInvalid as e:
            fields = {keys.get(f, f): m for f, m in e.fields.items()} or {"": str(e)}
            raise Refused(400, {"error": "Some values are not right", "fields": fields})
        except LimitsBroken as e:
            raise Refused(409, {"error": f"The settings file has an error: {e}"})
        except LimitsConflict:
            raise Refused(409, {"error": "Changed meanwhile: reload"})
        except LimitsSaveError:
            raise Refused(503, {"error": "The settings file is in use: try again"})
        done = []
        for dotted, key in keys.items():
            section, name = dotted.split(".")
            before, after = old[dotted], getattr(getattr(new, section), name)
            if before == after:
                continue
            ss.log_change(self.conn, by=w.id, by_name=w.name, screen=screen, field=dotted, what=labels[key],
                          old=json.dumps(before), new=json.dumps(after))
            done.append((key, before.split(",") if key == "work_days" else before,
                         after.split(",") if key == "work_days" else after))
        return done, ""

    async def _save_places(self, w: Who, changes: dict, version) -> tuple[list, str]:
        rows = changes.get("places")
        if not isinstance(rows, list) or not rows:
            raise Refused(400, {"error": "Some values are not right", "fields": {"places": "nothing to save"}})
        lim = self.limits.get().knowledge
        listed = {p["key"]: p for p in self._listed()}
        errors, plan = {}, []
        for r in rows:
            key = (r or {}).get("key") if isinstance(r, dict) else None
            p = listed.get(key)
            if p is None or not self._sees(w, p):
                errors[str(key)] = "unknown place"
                continue
            if not self._may_change(w, p):
                raise Refused(403, {"error": NOT_ALLOWED})
            s = ss.place_setting(self.conn, key)
            reading_was = bool(s["reading_on"]) if s else True
            days_was = (s or {}).get("history_days") or lim.history_window_days
            reading = r.get("reading", reading_was)
            days = r.get("history_days", days_was)
            if not isinstance(reading, bool):
                errors[key] = "reading must be on or off"
                continue
            if isinstance(days, bool) or not isinstance(days, int) or \
                    (days != days_was and days not in lim.history_choices):   # untouched: fine even if no longer a choice
                errors[key] = "history must be one of " + " / ".join(str(d) for d in lim.history_choices) + " days"
                continue
            plan.append((p, s, reading_was, days_was, reading, days))
        if errors:
            raise Refused(400, {"error": "Some values are not right", "fields": errors})
        self._conflict(w, version, "places", set(), {p["key"] for p, *_ in plan})
        done, notes = [], []
        for p, s, reading_was, days_was, reading, days in plan:
            if (reading, days) == (reading_was, days_was):
                continue
            pending = (s or {}).get("pending", "")
            if not reading:
                pending = "forget" if reading_was or pending == "read" else pending
                notes.append(f"Max stops reading {p['name']} and forgets what he read there")
            elif not reading_was or days > days_was:
                pending = "read"
                notes.append(f"Reading {p['name']} back to {days} days")
            elif days < days_was:
                pending = "trim"
                notes.append(f"Forgetting what is older than {days} days in {p['name']}")
            ss.set_place(self.conn, p["key"], reading_on=reading, history_days=days, pending=pending, by=w.id,
                         by_name=w.name)
            if reading != reading_was:
                ss.log_change(self.conn, by=w.id, by_name=w.name, screen="places", field="reading",
                              what=f"Reading: {p['name']}", old=json.dumps(reading_was), new=json.dumps(reading),
                              place_key=p["key"])
                done.append((f"{p['key']}.reading", reading_was, reading))
            if days != days_was:
                ss.log_change(self.conn, by=w.id, by_name=w.name, screen="places", field="history",
                              what=f"History: {p['name']}", old=json.dumps(days_was), new=json.dumps(days),
                              place_key=p["key"])
                done.append((f"{p['key']}.history_days", days_was, days))
        return done, "; ".join(notes)

    # ---------------------------------------------------------------- applying
    def _applied(self, screen: str, done: list) -> None:
        if screen == "places":
            self.start()
            return
        self.knowledge.settings_changed()          # the nightly check and the nightly learning: new time / zone
        jobs = getattr(self.answers, "jobs", None)
        if jobs is not None and screen in ("time", "limits"):
            from max.agent import sweeps
            sweeps.ensure(jobs)                     # the chase sweep and the digest follow the new time / day / zone
            wake = getattr(jobs, "wake", None)
            if wake is not None:
                wake.set()

    def start(self) -> None:
        """The background work for places (forget / read back), started at Max's start and after each save."""
        self._wake.set()
        if self.working is None or self.working.done():
            self.working = asyncio.get_running_loop().create_task(self.work())

    async def work(self) -> None:
        """Never stops for good. Nothing left: waits for a save (or [setup] place_check_every_s). Work left after
        some progress: again after place_retry_s; no progress (Teams down?): growing waits up to place_retry_max_s.
        Waiting never holds knowledge.lock (work_once takes it per place only)."""
        wait = 0.0
        while True:
            self._wake.clear()
            lim = self.limits.get().setup
            try:
                done = await self.work_once()
                left = bool(ss.pending_places(self.conn))
            except Exception:
                log.exception("setup: the work for places failed")
                done, left = 0, True
            if not left:
                wait = 0.0
                await self._pause(lim.place_check_every_s)
            elif done:
                wait = 0.0
                await self._pause(lim.place_retry_s)
            else:
                wait = min(max(wait * 2, lim.place_retry_s), lim.place_retry_max_s)
                await self._pause(wait)

    async def _pause(self, seconds: float) -> None:
        """Until the next save wakes the work, or `seconds` at most."""
        try:
            await asyncio.wait_for(self._wake.wait(), seconds)
        except asyncio.TimeoutError:
            pass

    async def work_once(self) -> int:
        """Every place with work still to do (also after a restart). One at a time with Max's other reading."""
        n = 0
        for row in ss.pending_places(self.conn):
            try:
                async with self.knowledge.lock:
                    s = ss.place_setting(self.conn, row["place_key"]) or row
                    if s["pending"] != row["pending"]:
                        continue                         # a newer save changed it meanwhile: the next round does it
                    await self._do(s)
                ss.done(self.conn, s["place_key"], s["pending"])
                n += 1
            except Exception:
                log.exception("setup: work for %s failed (tried again later)", row["place_key"])
        return n

    async def _do(self, s: dict) -> None:
        key, what = s["place_key"], s["pending"]
        if what == "forget" or not s["reading_on"]:
            forget_place(self.knowledge, key)
            # Step 13a/13b: a meeting chat's kept call transcripts and its "note that" cards go too; its confirmed call
            # decisions stay, like its typed ones
            if key.startswith("chat:"):
                from max.memory.forget import forget_meeting_chat
                forget_meeting_chat(self.knowledge.conn, key.removeprefix("chat:"))
            await self.knowledge.refresh_index(locked=True)
            log.info("setup: %s turned off, forgotten", key)
        elif what == "trim":
            horizon = self.knowledge.reading_now() - timedelta(days=s["history_days"])
            forget_place(self.knowledge, key, before=horizon)
            await self.knowledge.refresh_index(locked=True)
            log.info("setup: %s trimmed to %s days", key, s["history_days"])
        elif what == "read":
            days = s["history_days"] or self.limits.get().knowledge.history_window_days
            await self.knowledge.read_place(key, days, locked=True)

    # ---------------------------------------------------------------- simulator only
    async def reset(self) -> dict:
        """Tests and the simulator's Reset world: every setup change undone (place settings, the change log, the
        values the setup page wrote into the own limits file); places that were off or had their own history are read
        again with the default."""
        async with self._save:
            fields: dict[str, str] = {}
            for c in reversed(ss.changes(self.conn, limit=None)):     # oldest first: the value before setup
                if not c["place_key"] and c["field"] not in fields:
                    fields[c["field"]] = c["old"]
            put, remove = {}, {}
            defaults = self.limits._defaults
            for dotted, old in fields.items():
                section, name = dotted.split(".")
                value = json.loads(old) if old else None
                if value == getattr(getattr(defaults, section), name):
                    remove.setdefault(section, []).append(name)
                else:
                    put.setdefault(section, {})[name] = value
            try:                                     # the limits file first: on failure the change log stays
                if remove:
                    await asyncio.to_thread(self.limits.remove, remove)
                if put:
                    await asyncio.to_thread(self.limits.update, put)
            except (LimitsBroken, LimitsInvalid, LimitsSaveError, OSError) as e:
                log.warning("setup reset: the limits file was not restored: %s", e)
                raise Refused(503, {"error": f"The settings file could not be restored ({e}): nothing was reset; "
                                             "try again"}) from None
            before = ss.place_settings(self.conn)
            keys = ss.reset(self.conn)
            default = self.limits.get().knowledge.history_window_days
            for key in keys:
                s = before.get(key) or {}
                if s.get("reading_on", 1) and (s.get("history_days") or default) > default:   # a longer history:
                    pending = "trim"                                                        # forget the older part
                else:
                    pending = "read"                                 # off, or a shorter history: read back
                ss.set_place(self.conn, key, reading_on=True, history_days=default if pending == "trim" else None,
                             pending=pending, by="", by_name="")
        if keys:
            await self.work_once()
            self.conn.execute("DELETE FROM place_settings WHERE pending = ''")
        self.knowledge.settings_changed()
        jobs = getattr(self.answers, "jobs", None)
        if jobs is not None:
            from max.agent import sweeps
            sweeps.ensure(jobs)
            jobs.rewind()                          # Reset world puts the clock back: forget the travelled future
        return {"ok": True, "places": len(keys), "limits": sorted(fields)}


def forget_place(knowledge, place_key: str, *, before: datetime | None = None) -> dict:
    """Max forgets what he read in a place (turned off), or only what is older than `before` (a shorter history):
    messages marked deleted (never a real deletion: its decisions stay), thread summaries, files with their readings
    and saved copies, search pieces. Facts whose sources went are dropped by the nightly housekeeping."""
    conn = knowledge.conn
    msgs = kn.forget_messages(conn, place_key, before=before.isoformat() if before else None)
    newest: dict[str, str] = {}
    for f in kn.files_of_place(conn, place_key):
        newest[f["item_id"]] = max(newest.get(f["item_id"], ""), f["modified"] or "")
    files = 0
    for item, modified in newest.items():
        if before is not None and modified and datetime.fromisoformat(modified.replace("Z", "+00:00")) >= before:
            continue
        for p in kn.forget_file_versions(conn, item):
            _delete(p, knowledge.files_dir)
        files += 1
    if before is None:
        mem.forget_place(conn, place_key)
        kn.drop_pieces_of_place(conn, place_key)
    return {"messages": msgs, "files": files}


def _delete(path: str, files_dir: Path) -> None:
    """A saved copy of a file (only inside Max's own files folder)."""
    try:
        p = Path(path).resolve()
        root = Path(files_dir).resolve()
        if root in p.parents:
            p.unlink(missing_ok=True)
            folder = p.parent
            while folder != root and folder.exists() and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent
    except OSError as e:
        log.warning("setup: saved file %s not deleted: %s", path, e)