"""
The first read (07-rag.md Part 1): everything Max is allowed to see, through Microsoft Graph only, within the
reading window ([knowledge] history_window_days, default 30). Exactly as received into the raw layer; who may see
each place into `places`; channel files downloaded with all their versions (originals are kept).

  report = await read_all(graph, conn, files_dir, window_days=30)

A thread counts as inside the window when it had any activity in it; a file when it changed in it. Older things
are not read at all (Max then says plainly that something is older than what he has read).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from max.graph.client import Graph, path
from max.store import knowledge as kn
from max.store import latest_all, put_raw

log = logging.getLogger("max.knowledge")


def _when(iso: str | None) -> datetime:
    return datetime.fromisoformat((iso or "1970-01-01T00:00:00Z").replace("Z", "+00:00"))


def _latest(*msgs: dict) -> datetime:
    return max(_when(m.get("lastModifiedDateTime") or m.get("createdDateTime")) for m in msgs)




async def _keep(conn, key: str, msg: dict) -> bool:
    deleted = bool(msg.get("deletedDateTime"))
    if deleted:                     # really deleted in Teams: a decision said in it leaves the log (Step 10)
        from max.plans.decisions import remove_with_message
        remove_with_message(conn, key, msg["id"])
    return put_raw(conn, "message", f"{key}#{msg['id']}", msg, deleted=deleted)


async def read_all(graph: Graph, conn, files_dir: Path, *, window_days: int, now: datetime | None = None,
                   window_for=None) -> dict:
    """window_for: place key -> its own reading window in days (the setup page), None = turned off (not read; Max
    already forgot it). Without it: window_days for every place."""
    now = now or datetime.now(timezone.utc)
    report = {"places": 0, "messages": 0, "files": 0, "file_versions": 0, "skipped_old": 0, "vanished": 0}
    seen: set[str] = set()          # every message Teams lists now (to find what vanished)
    files_seen: set[str] = set()
    skipped: set[str] = set()       # places turned off: their copy isn't compared (it is already forgotten)

    def horizon_of(key: str):
        days = window_for(key) if window_for is not None else window_days
        if days is None:
            skipped.add(key)
            return None
        return now - timedelta(days=days)

    # ---- teams and their channels
    async for team in graph.all("/teams"):
        tid = team["id"]
        async for ch in graph.all(path("teams", tid, "channels")):
            key = await _channel_place(graph, conn, tid, team["displayName"], ch)
            report["places"] += 1
            horizon = horizon_of(key)
            if horizon is not None:
                await _channel_content(graph, conn, files_dir, tid, ch["id"], key, horizon, report, seen, files_seen)

    # ---- chats Max is in
    async for chat in graph.all("/chats"):
        key = await _chat_place(graph, conn, chat)
        report["places"] += 1
        horizon = horizon_of(key)
        if horizon is not None:
            await _chat_content(graph, conn, chat["id"], key, horizon, report, seen)
    report["vanished"] = _forget_vanished(conn, seen, files_seen, skipped)
    log.info("read: %s", report)
    return report


async def read_place(graph: Graph, conn, files_dir: Path, place_key: str, *, window_days: int,
                     now: datetime | None = None) -> dict:
    """Step 10: only one place, back to `window_days` (a place turned on again, or a longer history). Nothing else is
    compared (that is the nightly check's job)."""
    now = now or datetime.now(timezone.utc)
    horizon = now - timedelta(days=window_days)
    report = {"places": 1, "messages": 0, "files": 0, "file_versions": 0, "skipped_old": 0, "vanished": 0}
    p = kn.place(conn, place_key)
    if p is None:
        return {**report, "places": 0}
    if p["kind"] == "channel":
        await _channel_content(graph, conn, files_dir, p["team_id"], p["graph_id"], place_key, horizon, report, set(),
                               set())
    else:
        await _chat_content(graph, conn, p["graph_id"], place_key, horizon, report, set())
    log.info("read %s back to %d days: %s", p["name"], window_days, report)
    return report


async def _channel_place(graph: Graph, conn, tid: str, team_name: str, ch: dict) -> str:
    cid, key = ch["id"], f"channel:{tid}/{ch['id']}"
    members = [m async for m in graph.all(path("teams", tid, "channels", cid, "members")) if m.get("userId")]
    kn.upsert_place(conn, key=key, kind="channel", team_id=tid, graph_id=cid,
                    # a shared channel has its own members like a private one: never the whole team's
                    name=f"{team_name} > {ch['displayName']}",
                    private=ch.get("membershipType") in ("private", "shared"),
                    members=[m["userId"] for m in members])
    kn.set_member_since(conn, key, kn.history_starts(members))
    return key


async def _channel_content(graph: Graph, conn, files_dir: Path, tid: str, cid: str, key: str, horizon: datetime,
                           report: dict, seen: set[str], files_seen: set[str]) -> None:
    async for root in graph.all(path("teams", tid, "channels", cid, "messages") + "?$top=50"):
        replies = [r async for r in graph.all(path("teams", tid, "channels", cid, "messages", root["id"], "replies") + "?$top=50")]
        if _latest(root, *replies) < horizon:
            report["skipped_old"] += 1 + len(replies)
            continue
        for m in [root, *replies]:
            seen.add(f"{key}#{m['id']}")
            report["messages"] += await _keep(conn, key, m)
    await _read_files(graph, conn, files_dir, tid, cid, key, horizon, report, files_seen)


async def _chat_place(graph: Graph, conn, chat: dict) -> str:
    key = f"chat:{chat['id']}"
    members = [m async for m in graph.all(path("chats", chat["id"], "members"))]
    name = chat.get("topic") or "Chat: " + ", ".join(sorted(m["displayName"] for m in members))
    kn.upsert_place(conn, key=key, kind="chat", graph_id=chat["id"], name=name,
                    members=[m["userId"] for m in members if m.get("userId")], chat_type=chat.get("chatType") or "")
    kn.set_member_since(conn, key, kn.history_starts(members))   # added later without the history (Step 11)
    return key


async def _chat_content(graph: Graph, conn, chat_id: str, key: str, horizon: datetime, report: dict,
                        seen: set[str]) -> None:
    async for m in graph.all(path("chats", chat_id, "messages") + "?$top=50"):
        if _latest(m) < horizon:
            report["skipped_old"] += 1
            continue
        seen.add(f"{key}#{m['id']}")
        report["messages"] += await _keep(conn, key, m)


def _forget_vanished(conn, seen: set[str], files_seen: set[str], skipped: set[str] = frozenset()) -> int:
    """What Max has but Teams no longer lists (removed, or now older than the window) leaves Max's copy too:
    messages get a 'deleted' version in raw, files stop being current. Places turned off are left alone (already
    forgotten). Returns how many."""
    gone = 0
    stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    for row in latest_all(conn, "message"):
        if row["item_id"].rsplit("#", 1)[0] in skipped:
            continue
        if row["item_id"] not in seen and not row["deleted"]:
            put_raw(conn, "message", row["item_id"], {**row["payload"], "deletedDateTime": stamp,
                                                       "body": {"contentType": "html", "content": ""}},
                    source="vanished", deleted=True)
            gone += 1
    for f in kn.current_files(conn):
        if f["item_id"] not in files_seen and f["place_key"] not in skipped:
            kn.forget_file(conn, f["item_id"])
            gone += 1
    return gone


async def _read_files(graph: Graph, conn, files_dir: Path, tid: str, cid: str, key: str, horizon: datetime,
                      report: dict, files_seen: set[str]) -> None:
    folder = await graph.get(path("teams", tid, "channels", cid, "filesFolder"))
    drive = folder["parentReference"]["driveId"]
    folders = [folder["id"]]
    while folders:                       # the channel's folder and every folder inside it
        async for item in graph.all(path("drives", drive, "items", folders.pop(), "children")):
            if "folder" in item:
                folders.append(item["id"])
            elif "file" in item:
                await _read_file(graph, conn, files_dir, drive, item, key, horizon, report, files_seen)


async def _read_file(graph: Graph, conn, files_dir: Path, drive: str, item: dict, key: str, horizon: datetime,
                     report: dict, files_seen: set[str]) -> None:
    if _when(item.get("lastModifiedDateTime")) < horizon:
        report["skipped_old"] += 1
        return
    files_seen.add(item["id"])
    put_raw(conn, "file", item["id"], item)
    versions = [v async for v in graph.all(path("drives", drive, "items", item["id"], "versions"))]
    newest = versions[0]["id"] if versions else "1.0"
    known_versions = {r["version"]: r for r in kn.file_versions(conn, item["id"])}
    for v in versions or [{"id": "1.0", "lastModifiedDateTime": item["lastModifiedDateTime"], "size": item["size"],
                           "lastModifiedBy": item.get("lastModifiedBy", {})}]:
        target = files_dir / item["id"] / v["id"] / item["name"]
        known = known_versions.get(v["id"])
        changed = known is not None and known["modified"] != v["lastModifiedDateTime"]
        if changed:  # the same version id with other content (a rebuilt Teams world): read it again from scratch
            kn.drop_extraction(conn, item["id"], v["id"])
        if changed or not (target.exists() and target.stat().st_size == v.get("size")):
            url = (path("drives", drive, "items", item["id"], "content") if v["id"] == newest
                   else path("drives", drive, "items", item["id"], "versions", v["id"], "content"))
            data = await graph.content(url)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        by = (v.get("lastModifiedBy") or {}).get("user", {}).get("displayName", "")
        kn.save_file_version(conn, item_id=item["id"], version=v["id"], place_key=key, name=item["name"],
                             modified=v["lastModifiedDateTime"], by_name=by, size=target.stat().st_size,
                             path=str(target), current=v["id"] == newest)
        report["file_versions"] += 1
    report["files"] += 1
