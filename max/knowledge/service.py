"""
Max's knowledge, as one service the bot program runs: read everything through Graph, keep the index fresh, search.

  k = Knowledge(teams_settings, data_dir, limits_store, llm=llm_or_None)
  await k.update()                       read what changed + refresh pieces/vectors (one at a time)
  hits = await k.search("memory price", user_id)
  k.summary()                            state, counts, last read, files that couldn't be read

Without an AI model (no key) Max still reads and searches by keywords; pictures are then read by OCR.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from datetime import time as dtime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from max.graph.auth import graph_token
from max.graph.client import Graph, path
from max.knowledge import index, read
from max.knowledge.extract import picture_reader
from max.knowledge.search import search
from max.knowledge.sync import Sync
from max.store import connect
from max.store import knowledge as kn
from max.store import setup as ss

log = logging.getLogger("max.knowledge")

DIRECTORY_FRESH_S = 600     # the company directory (names, jobs, departments) is asked again after this long


class Knowledge:
    def __init__(self, settings, data_dir: Path, limits_store, *, llm=None,
                 transport: httpx.AsyncBaseTransport | None = None, notify_url: str | None = None):
        self.conn = connect(Path(data_dir) / "max.db")
        self.files_dir = Path(data_dir) / "files"
        self.graph = Graph(settings.graph, token=graph_token(settings), transport=transport)
        self.limits, self.llm = limits_store, llm
        self.lock = asyncio.Lock()
        self.state = {"state": "starting", "last_update": None, "seconds": None, "error": None, "read": {}, "built": {}}
        self.sync = Sync(self, notify_url)
        self.names: dict[str, str] = {}      # AAD id -> display name, as Teams gave them with the members
        self._directory: tuple[float, list[dict]] | None = None
        self.tenant_id = getattr(settings, "tenant_id", "") or ""   # people of another tenant are guests (Step 10)
        self.sim = getattr(settings, "teams_mode", "") == "sim"
        self._settings_events: list[asyncio.Event] = []
        own = getattr(settings, "own_app_id", "") or getattr(settings, "client_id", "")
        if own:   # Max's app id (real Teams: his registration's client id), known before he reads anything
            kn.add_own_app(self.conn, own)

    @property
    def tz(self) -> ZoneInfo:
        """The team's time zone, read live from [time] team_timezone (a change applies without a restart)."""
        return ZoneInfo(self.limits.get().time.team_timezone)

    def own_app_seen(self, bot_id: str) -> bool:
        """Teams addresses Max as 28:<app id>: remember it, so his own posts are never a source for himself. True the
        first time (the index is then rebuilt once, without them)."""
        return kn.add_own_app(self.conn, bot_id.split(":", 1)[1] if bot_id.startswith("28:") else bot_id)

    def _reader(self):
        """The AI model for pictures and file summaries, if switched on ([knowledge] ai_vision)."""
        return self.llm if self.llm is not None and self.limits.get().knowledge.ai_vision else None

    def _see(self):
        return picture_reader(self._reader()) if self._reader() is not None else None

    def _embed(self):
        """The AI model for meaning search, if switched on ([knowledge] meaning_search) and one is set."""
        ok = self.llm is not None and self.llm.embed_model and self.limits.get().knowledge.meaning_search
        return self.llm if ok else None

    async def update(self) -> dict:
        """Read what is new or changed and refresh the index. Never two at once; errors are kept, not raised."""
        async with self.lock:
            t0 = time.monotonic()
            self.state["state"] = "reading" if self.state["last_update"] is None else self.state["state"]
            try:
                lim = self.limits.get().knowledge
                self.state["read"] = await read.read_all(self.graph, self.conn, self.files_dir,
                                                         window_days=lim.history_window_days,
                                                         window_for=self.window_for, now=self.reading_now())
                await self._refresh(lim)
                self.state.update(state="ready", error=None, last_update=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                  seconds=round(time.monotonic() - t0, 1))
            except Exception as e:  # Max keeps answering from what he already has; the problem is shown in the status
                log.exception("knowledge update failed")
                self.state.update(state="error" if self.state["last_update"] is None else "ready",
                                  error=f"{type(e).__name__}: {str(e)[:200]}")
            return dict(self.state)

    async def _refresh(self, lim, only: set[str] | None = None) -> None:
        self.state["built"] = await index.refresh(self.conn, llm=self._reader(), see=self._see(), embed=self._embed(),
                                                  tz=self.tz, gap_min=lim.chat_gap_min, only=only,
                                                  file_limits={"max_mb": lim.max_file_mb,
                                                               "max_pictures": lim.max_pictures_per_file})

    async def file_version(self, item_id: str, version: str) -> tuple[dict, list[dict]] | None:
        """An EARLIER version of a file, read when someone asks about it ("what did the first version say?"). Only the
        version people see now is in the search index (an old value must never compete with the current one); the
        older ones Max downloaded (files changed inside the reading window) are read here once and kept. No AI is used
        (no summary; pictures by OCR). None = Max has no such version, or it is older than its place's reading window
        (Max downloads every version of a file changed inside the window; the older ones are never shown).
        -> (the version's row, its sections)"""
        row = next((v for v in kn.file_versions(self.conn, item_id) if v["version"] == version), None)
        place = (kn.current_file(self.conn, item_id) or row or {}).get("place_key", "")   # the file's place now
        if row is None or not self.in_window(place, row["modified"]):
            return None
        if not Path(row["path"]).exists():   # the data folder was copied or moved: the same file under this one
            row = {**row, "path": str(self.files_dir / item_id / version / row["name"])}
        lim = self.limits.get().knowledge
        sections = await index.version_sections(self.conn, row, {"max_mb": lim.max_file_mb})
        return row, sections

    async def refresh_index(self, only: set[str] | None = None, locked: bool = False) -> None:
        """After notes were worked off: only the index, only the touched items (raw already has the news).
        locked=True: the caller already holds self.lock."""
        if not locked:
            async with self.lock:
                return await self.refresh_index(only, locked=True)
        await self._refresh(self.limits.get().knowledge, only)
        self.state["last_update"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    async def run(self) -> None:
        """Max's knowledge for as long as he runs: catch up, subscribe to change notes, work them off; renew;
        the echo test; the nightly compare. (No polling: Microsoft allows a full read about once a day.)"""
        await self.update()
        try:
            await self.sync.subscribe()
        except Exception as e:  # no notes: Max still has what he read, and catches up at night
            log.exception("could not subscribe to change notes")
            self.sync.health["problem"] = f"no change notes: {type(e).__name__}: {str(e)[:150]}"
        tasks = [self.sync.worker(), self.sync.renew(), self.sync.echo_check(),
                 self.sync.nightly(self.limits.get().knowledge.nightly_check_at, self.tz)]
        await asyncio.gather(*tasks)

    async def search(self, question: str, user_id: str | None = None, top: int = 8,
                     places: set[str] | None = None, embed_with=None, audience=None) -> list[dict]:
        """As `user_id` (the places that person may see), or only in `places` (an answer's audience; `audience`: who
        sees the result, for people added to a chat without its history).
        embed_with: the model client for the question's meaning vector (a run's own: its usage is counted for it,
        e.g. quality tests on the test budget); meaning search still only when it is switched on.
        `places` always comes with `audience` (Step 11 review: a caller without it would show a late joiner pieces from
        before they joined), else ValueError."""
        if places is not None and audience is None:
            raise ValueError("Knowledge.search(places=...) needs audience= (who sees the result)")
        embed = self._embed()
        if embed is not None and embed_with is not None:
            embed = embed_with
        return await search(self.conn, question, user_id, places=places, audience=audience, llm=embed, top=top,
                            min_similarity=self.limits.get().knowledge.min_meaning_similarity)

    async def directory(self) -> list[dict]:
        """The company's people from Graph (/users: name, job title, department), reused for DIRECTORY_FRESH_S."""
        if self._directory is None or time.monotonic() - self._directory[0] > DIRECTORY_FRESH_S:
            people = [u async for u in self.graph.all("/users?$select=id,displayName,jobTitle,department,mail")]
            self._directory = (time.monotonic(), people)
            self.names.update({u["id"]: u.get("displayName", "") for u in people if u.get("id")})
        return self._directory[1]

    async def team_owners(self, place_key: str | None) -> list[str]:
        """The owners of the team a channel belongs to (Graph: members with the "owner" role). Chats: none."""
        p = kn.place(self.conn, place_key) if place_key else None
        if p is None or p["kind"] != "channel":
            return []
        return await self.owners_of_team(p["team_id"])

    async def owners_of_team(self, team_id: str) -> list[str]:
        """A team's owners by its Graph id. Guests (role "guest", or another tenant) are never counted, even if made
        owner (Step 10). Raises if Teams can't say (never "nobody" by mistake)."""
        out = []
        async for m in self.graph.all(path("teams", team_id, "members")):
            if m.get("userId") and "owner" in (m.get("roles") or []) and not self.is_guest(m):
                out.append(m["userId"])
                self.names.setdefault(m["userId"], m.get("displayName", ""))
        return out

    def is_guest(self, member: dict) -> bool:
        """A Graph conversation member who is a guest: role "guest", or someone of another tenant."""
        outside = self.tenant_id and member.get("tenantId") and member["tenantId"] != self.tenant_id
        return "guest" in (member.get("roles") or []) or bool(outside)

    async def guests_in(self, place_key: str) -> set[str]:
        """The guests among a chat's members NOW (Graph). Raises if Teams can't say."""
        p = kn.place(self.conn, place_key)
        if p is None or p["kind"] != "chat":
            return set()
        return {m["userId"] async for m in self.graph.all(path("chats", p["graph_id"], "members"))
                if m.get("userId") and self.is_guest(m)}

    # ---------------------------------------------------------------- Step 10: the setup page's place settings
    def settings_event(self) -> asyncio.Event:
        """An event set whenever the setup page saved something (each waiting loop has its own)."""
        e = asyncio.Event()
        self._settings_events.append(e)
        return e

    def settings_changed(self) -> None:
        """The setup page saved: the nightly check and the nightly learning work out their times again at once."""
        for e in self._settings_events:
            e.set()

    def window_for(self, place_key: str) -> int | None:
        """A place's reading window in days (its own from the setup page, else the default); None = turned off."""
        s = ss.place_setting(self.conn, place_key)
        if s is not None and not s["reading_on"]:
            return None
        return (s or {}).get("history_days") or self.limits.get().knowledge.history_window_days

    def in_window(self, place_key: str, when_iso: str | None) -> bool:
        """Made inside the place's reading window (counted back from reading_now). A place turned off or an unreadable
        time: no."""
        days = self.window_for(place_key)
        try:
            t = datetime.fromisoformat(str(when_iso).replace("Z", "+00:00"))
        except ValueError:
            return False
        if days is None or t.tzinfo is None:
            return False
        return t >= self.reading_now() - timedelta(days=days)

    def reading_now(self) -> datetime:
        """The time reading windows count back from. In the simulated Teams with a pinned day (TEAMS_SIM_TODAY: the
        e2e tests), the end of that day (Step 11: otherwise the pinned world slid out of the 30-day window a little
        more every real day, and an e2e test that passed on 4 Dec failed on 5 Dec). Real Teams: always now."""
        pinned = os.environ.get("TEAMS_SIM_TODAY", "").strip() if self.sim else ""
        if pinned:
            day = date.fromisoformat(pinned)
            return datetime.combine(day, dtime(23, 59), ZoneInfo("Asia/Tokyo")).astimezone(timezone.utc)
        return datetime.now(timezone.utc)

    async def read_place(self, place_key: str, days: int, locked: bool = False) -> dict:
        """One place read back to `days` (turned on again, or a longer history), then the index. One at a time with
        the other reads (locked=True: the caller holds self.lock)."""
        if not locked:
            async with self.lock:
                return await self.read_place(place_key, days, locked=True)
        report = await read.read_place(self.graph, self.conn, self.files_dir, place_key, window_days=days,
                                       now=self.reading_now())
        await self._refresh(self.limits.get().knowledge)
        return report

    async def live_members(self, place_key: str) -> list[str]:
        """Who is in a place NOW, asked from Teams (not Max's copy). Max's copy is updated when it changed."""
        p = kn.place(self.conn, place_key)
        if p is None:
            return []
        if p["kind"] == "channel":
            url = path("teams", p["team_id"], "channels", p["graph_id"], "members")
        else:
            url = path("chats", p["graph_id"], "members")
        found = [m async for m in self.graph.all(url) if m.get("userId")]
        self.names.update({m["userId"]: m.get("displayName", "") for m in found})
        members = [m["userId"] for m in found]
        if sorted(members) != sorted(p["members"]):
            kn.set_members(self.conn, place_key, members)
            log.info("members of %s changed: now %d", p["name"], len(members))
        since = kn.history_starts(found)        # people added without the chat's history (Step 11)
        if since != p["member_since"]:
            kn.set_member_since(self.conn, place_key, since)
        return members

    def summary(self, user_id: str | None = None) -> dict:
        """State and counts; the lists of places and files only show what `user_id` may see (none without one)."""
        visible = kn.visible_places(self.conn, user_id) if user_id else set()
        files = []
        for f in kn.current_files(self.conn):
            if f["place_key"] in visible:
                ex = kn.get_extraction(self.conn, f["item_id"], f["version"]) or {}
                files.append({"name": f["name"], "version": f["version"], "quality": ex.get("quality"), "note": ex.get("note", "")})
        return {**self.state, "stats": kn.stats(self.conn), "meaning_search": self._embed() is not None,
                "sync": dict(self.sync.health), "busy": self.lock.locked(),  # busy = reading or catching up now
                "ai_vision": self._see() is not None, "files": files,
                "places": [{"name": p["name"], "private": bool(p["private"]), "members": len(p["members"])}
                           for p in kn.places(self.conn) if p["key"] in visible]}
