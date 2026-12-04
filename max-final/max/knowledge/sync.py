"""
Staying up to date (07-rag.md Parts 2-3): change notes from Microsoft Graph, worked off by one worker.

  Teams change -> short note (ids only) -> INBOX (saved at once) -> one worker: drops duplicates, deletes first,
  fetches the newest version, updates the index (only what changed) -> searchable within seconds.

No polling (Microsoft allows reading a resource about once a day). Instead, a full catch-up read:
  - on start (the laptop was off),
  - when Teams says notes were missed (lifecycle note "missed") or a subscription was removed,
  - when Max's own message doesn't come back as a note in time (echo test: the place is "suspect"),
  - every night at [knowledge] nightly_check_at (the nightly compare: Max's copy vs Teams', differences fixed).
Subscriptions live about an hour in Graph: they are renewed every 30 minutes.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from max import clock
from max.graph.client import GraphError, path
from max.plans.decisions import remove_with_message
from max.store import knowledge as kn
from max.store import put_raw

log = logging.getLogger("max.knowledge")

SUB_MINUTES = 55        # how long a subscription is asked for (Graph allows up to ~60 min for messages)
RENEW_EVERY_S = 30 * 60
BATCH_PAUSE_S = 0.5     # notes arriving together are worked off together
NOTE_TRIES = 3          # a note that fails this often is left to the next catch-up
NOTED_KEEP_S = 600      # how long Max remembers which message ids came in as notes (for the echo test)
INBOX_KEEP_DAYS = 7     # finished notes are kept this long (to look into problems), then removed

CHANNEL = re.compile(r"teams\('([^']+)'\)/channels\('([^']+)'\)/messages\('([^']+)'\)(?:/replies\('([^']+)'\))?")
CHAT = re.compile(r"chats\('([^']+)'\)/messages\('([^']+)'\)")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds").replace("+00:00", "Z")


def seconds_until(at: str, now: datetime) -> float:
    """Seconds from `now` (team time) to the next `at` ("02:00"), right across a daylight-saving change (the old
    version subtracted local times and was 1 hour off then)."""
    return clock.seconds_until(at, now)


class Sync:
    def __init__(self, knowledge, notify_url: str | None):
        self.k = knowledge                    # the Knowledge service (conn, graph, update(), refresh_index())
        self.conn, self.graph = knowledge.conn, knowledge.graph
        self.notify_url = notify_url
        self.client_state = secrets.token_hex(16)   # every note must carry this (it's how we know Teams sent it)
        self.subs: dict[str, dict] = {}
        self.wake = asyncio.Event()
        self.waiting_echo: dict[str, datetime] = {}  # message id Max posted -> when
        self.noted: dict[str, datetime] = {}         # message ids that came in as notes lately (echo may come first)
        self.health = {"subscribed": 0, "notes": 0, "last_note_at": None, "catch_ups": 0, "suspect": False,
                       "last_nightly": None, "drift": None, "problem": None}
        self.next_nightly: datetime | None = None    # when the nightly compare runs next (team time)

    # ---------------------------------------------------------------- notes in
    def take(self, payload: dict) -> int:
        """Notes from Graph: checked and saved at once (the HTTP answer must be quick). Returns how many were kept."""
        kept = 0
        for note in payload.get("value", []):
            if note.get("clientState") != self.client_state:
                log.warning("note with a wrong clientState ignored")
                continue
            change = note.get("lifecycleEvent") or note.get("changeType") or "?"
            item = (note.get("resourceData") or {}).get("id")
            self.conn.execute("INSERT INTO inbox (received_at, change_type, resource, item_id) VALUES (?, ?, ?, ?)",
                              (_iso(_now()), change, note.get("resource", ""), item))
            if item:
                self.waiting_echo.pop(item, None)
                self.noted[item] = _now()
            kept += 1
        if kept:
            self.health["notes"] += kept
            self.health["last_note_at"] = _iso(_now())
            self.wake.set()
        return kept

    def expect_echo(self, message_id: str) -> None:
        """Max posted this message: its note must arrive within [knowledge] echo_wait_s."""
        cutoff = _now() - timedelta(seconds=NOTED_KEEP_S)
        self.noted = {k: t for k, t in self.noted.items() if t > cutoff}
        if message_id and message_id not in self.noted:  # its note can arrive before Max even hears the id
            self.waiting_echo[message_id] = _now()

    # ---------------------------------------------------------------- the one worker
    async def work(self) -> dict:
        """Work off everything in the inbox: newest version of each item, deletes first, then one index refresh."""
        rows = self.conn.execute("SELECT * FROM inbox WHERE done_at IS NULL ORDER BY seq").fetchall()
        if not rows:
            return {"notes": 0}
        if any(r["change_type"] in ("missed", "subscriptionRemoved", "reauthorizationRequired") for r in rows):
            await self.catch_up("Teams said notes were missed")
            self._done([r["seq"] for r in rows])
            return {"notes": len(rows)}
        latest: dict[str, list] = {}
        for r in rows:                           # duplicates: the last note per item counts (all marked done)
            latest.setdefault(r["resource"], []).append(r)
        touched: set[str] = set()
        failed = 0
        async with self.k.lock:                  # never at the same time as a catch-up (it could undo this)
            for resource, group in sorted(latest.items(), key=lambda kv: kv[1][-1]["change_type"] != "deleted"):
                seqs = [r["seq"] for r in group]
                try:                             # each item on its own: one bad note never blocks the others
                    item = await self._fetch(resource, group[-1]["change_type"])
                except Exception as e:
                    failed += 1
                    self._failed(group, f"{type(e).__name__}: {str(e)[:150]}")
                    continue
                if item:
                    touched.add(item)
                self._done(seqs)
            if touched:
                await self.k.refresh_index(only=touched, locked=True)  # only the threads / chats notes were about
        self.conn.execute("DELETE FROM inbox WHERE done_at < ?", (_iso(_now() - timedelta(days=INBOX_KEEP_DAYS)),))
        return {"notes": len(rows), "failed": failed}

    def _done(self, seqs: list[int]) -> None:
        self.conn.execute(f"UPDATE inbox SET done_at = ? WHERE seq IN ({','.join('?' * len(seqs))})",
                          (_iso(_now()), *seqs))

    def _failed(self, rows, error: str) -> None:
        """Tried again with the next batch; after NOTE_TRIES the next catch-up (or nightly compare) fixes it."""
        log.warning("note for %s failed: %s", rows[-1]["resource"], error)
        give_up = max(r["tries"] for r in rows) + 1 >= NOTE_TRIES
        self.conn.execute(f"UPDATE inbox SET tries = tries + 1, error = ?, done_at = ? WHERE seq IN "
                          f"({','.join('?' * len(rows))})", (error, _iso(_now()) if give_up else None,
                                                              *[r["seq"] for r in rows]))
        self.health["problem"] = f"a change note failed: {error}" + (" (left to the next catch-up)" if give_up else "")
        if give_up:
            self.health["suspect"] = True
        else:
            self.wake.set()                      # try again soon

    async def _fetch(self, resource: str, change: str) -> str | None:
        """The newest version of one message, into the raw layer (404 or 'deleted' = deleted).
        Returns the index item it belongs to (thread:... or chat:...)."""
        m = CHANNEL.fullmatch(resource)
        if m:
            team, channel, root, reply = m.groups()
            key = f"channel:{team}/{channel}"
            item = f"thread:{key}#{root}"
            url = path("teams", team, "channels", channel, "messages", root) + (
                path("replies", reply) if reply else "")
            mid = reply or root
        else:
            c = CHAT.fullmatch(resource)
            if not c:
                log.warning("note for an unknown resource: %s", resource)
                return None
            chat, mid = c.groups()
            key, url = f"chat:{chat}", path("chats", chat, "messages", mid)
            item = f"chat:{key}"
        if key in kn.off_places(self.conn):      # turned off on the setup page: its notes are ignored (Step 10;
            return None                          # checked here, under the knowledge lock the worker holds)
        try:
            msg = await self.graph.get(url)
        except GraphError as e:
            if e.status != 404:
                raise
            old = self._raw(f"{key}#{mid}")
            if old is None:                      # gone, and Max never had it: nothing to forget
                return None
            msg = {"id": mid, "deletedDateTime": _iso(_now()), "body": {"contentType": "html", "content": ""},
                   **{k: v for k, v in old.items() if k in ("replyToId", "createdDateTime", "from")}}
        if m and reply and self._raw(f"{key}#{root}") is None:
            await self._whole_thread(team, channel, root, key)   # a reply to an older thread: read that thread too
        if msg.get("deletedDateTime"):           # really deleted in Teams: its decisions leave the log (Step 10)
            remove_with_message(self.conn, key, mid)
        put_raw(self.conn, "message", f"{key}#{mid}", msg, deleted=bool(msg.get("deletedDateTime")))
        return item

    def _raw(self, item_id: str) -> dict | None:
        row = self.conn.execute("SELECT payload FROM raw_items WHERE kind = 'message' AND item_id = ? "
                                "ORDER BY seq DESC LIMIT 1", (item_id,)).fetchone()
        return None if row is None else json.loads(row[0])

    async def _whole_thread(self, team: str, channel: str, root: str, key: str) -> None:
        put_raw(self.conn, "message", f"{key}#{root}",
                await self.graph.get(path("teams", team, "channels", channel, "messages", root)))
        async for r in self.graph.all(path("teams", team, "channels", channel, "messages", root, "replies")):
            if r.get("deletedDateTime"):
                remove_with_message(self.conn, key, r["id"])
            put_raw(self.conn, "message", f"{key}#{r['id']}", r, deleted=bool(r.get("deletedDateTime")))

    async def worker(self) -> None:
        while True:
            await self.wake.wait()
            await asyncio.sleep(BATCH_PAUSE_S)
            self.wake.clear()
            try:
                await self.work()
            except Exception as e:  # keep the notes (not marked done): the next note or the nightly check retries
                log.exception("working off notes failed")
                self.health["problem"] = f"{type(e).__name__}: {str(e)[:150]}"

    # ---------------------------------------------------------------- catching up
    async def catch_up(self, why: str) -> None:
        log.info("catch-up: %s", why)
        self.health["catch_ups"] += 1
        before = self.conn.execute("SELECT COUNT(*) FROM raw_items").fetchone()[0]
        await self.k.update()
        self.health["suspect"] = False
        changes = self.conn.execute("SELECT COUNT(*) FROM raw_items").fetchone()[0] - before
        try:
            await self.subscribe_new()           # a chat or team Max joined meanwhile gets its notes from now on
        except Exception as e:
            log.warning("could not subscribe to new places: %s", e)
        return changes

    async def nightly(self, at: str | None = None, tz=None) -> None:
        """Every night at [knowledge] nightly_check_at (team time): the nightly compare. Fixes are counted (target 0:
        'drift'). The time and the zone are read again on every round, and a save on the setup page wakes the wait
        (Step 10: a changed time applies at once, not after the next run). `next_nightly`: when it runs next."""
        changed = self.k.settings_event()
        while True:
            now = datetime.now(self.k.tz)
            wait = seconds_until(self.k.limits.get().knowledge.nightly_check_at, now)
            self.next_nightly = now + timedelta(seconds=wait)
            changed.clear()
            try:
                await asyncio.wait_for(changed.wait(), wait)
                continue                         # a setting changed: work the time out again
            except asyncio.TimeoutError:
                pass
            self.health["drift"] = await self.catch_up("nightly compare")
            self.health["last_nightly"] = _iso(_now())

    async def echo_once(self) -> int:
        """A message Max posted that never came back as a note: the notes may be broken. Mark suspect, catch up."""
        limit = timedelta(seconds=self.k.limits.get().knowledge.echo_wait_s)
        late = [mid for mid, t in self.waiting_echo.items() if _now() - t > limit]
        if late:
            for mid in late:
                self.waiting_echo.pop(mid, None)
            self.health["suspect"] = True
            await self.catch_up(f"echo test: {len(late)} of Max's messages didn't come back as notes")
        return len(late)

    async def echo_check(self) -> None:
        while True:
            await asyncio.sleep(5)
            await self.echo_once()

    # ---------------------------------------------------------------- subscriptions
    def _resources(self) -> list[str]:
        out = []
        for team in {r[0] for r in self.conn.execute("SELECT DISTINCT team_id FROM places WHERE kind = 'channel'")}:
            out.append(f"/teams/{team}/channels/getAllMessages")
        out += [f"/chats/{r[0]}/messages" for r in self.conn.execute("SELECT graph_id FROM places WHERE kind = 'chat'")]
        return out

    async def subscribe(self) -> None:
        """One subscription per team (all its channels) and per chat. Old ones of ours are removed first."""
        if not self.notify_url:
            self.health["problem"] = "no notify URL set: Max only catches up on start and at night"
            return
        try:
            async for s in self.graph.all("/subscriptions"):
                if s.get("notificationUrl") == self.notify_url:
                    await self.graph.delete(path("subscriptions", s["id"]))
        except GraphError as e:
            log.warning("could not list old subscriptions: %s", e)
        self.subs = {}
        expires = _iso(_now() + timedelta(minutes=SUB_MINUTES))
        for resource in self._resources():
            await self._subscribe(resource, expires)
        self.health["subscribed"] = len(self.subs)

    async def _subscribe(self, resource: str, expires: str) -> None:
        sub = await self.graph.post("/subscriptions", {
            "changeType": "created,updated,deleted", "notificationUrl": self.notify_url, "resource": resource,
            "lifecycleNotificationUrl": self.notify_url,     # "missed", "subscriptionRemoved", ... come here too
            "expirationDateTime": expires, "clientState": self.client_state})
        self.subs[sub["id"]] = sub

    async def subscribe_new(self) -> int:
        """Subscriptions for places that have none yet (Max was added to a new chat or team)."""
        if not self.notify_url or not self.subs:
            return 0
        have = {s["resource"] for s in self.subs.values()}
        new = [r for r in self._resources() if r not in have]
        expires = _iso(_now() + timedelta(minutes=SUB_MINUTES))
        for resource in new:
            await self._subscribe(resource, expires)
        self.health["subscribed"] = len(self.subs)
        return len(new)

    async def renew_once(self) -> bool:
        """Extend every subscription. One that is gone (e.g. Teams restarted): subscribe again and catch up."""
        expires = _iso(_now() + timedelta(minutes=SUB_MINUTES))
        for sid in list(self.subs):
            try:
                await self.graph.patch(path("subscriptions", sid), {"expirationDateTime": expires})
            except GraphError:
                await self.subscribe()
                await self.catch_up("a subscription was lost")
                return False
        return True

    async def renew(self) -> None:
        while True:
            await asyncio.sleep(RENEW_EVERY_S)
            try:
                await self.renew_once()
            except Exception as e:  # e.g. Teams unreachable right now: try again next round
                log.exception("renewing subscriptions failed")
                self.health["problem"] = f"renewing: {type(e).__name__}"
