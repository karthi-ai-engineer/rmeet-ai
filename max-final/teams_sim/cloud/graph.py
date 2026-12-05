"""
The fake Microsoft Graph (v1.0): how Max reads teams, channels, messages, chats, members and channel files, in the
same shapes real Graph returns, from Max's point of view (an app: it sees only where it is installed).

  GET /graph/v1.0/teams                                         teams Max is installed in
  GET /graph/v1.0/teams/{team}/channels                         channels Max can see (private ones it was added to)
  GET /graph/v1.0/teams/{team}/channels/{channel}/messages      root posts (paged: $top, @odata.nextLink)
  GET /graph/v1.0/teams/{team}/channels/{channel}/messages/{id}/replies
  GET /graph/v1.0/teams/{team}/members | .../channels/{channel}/members      roles ["owner"] for team owners
  GET /graph/v1.0/chats | /chats/{chat}/messages | /chats/{chat}/members   (members: visibleHistoryStartDateTime)
  GET /graph/v1.0/teams/{team}/channels/{channel}/filesFolder
  GET /graph/v1.0/drives/{drive}/items/{item}[/children|/content|/versions|/versions/{v}/content]

Ids like real ones: team = the team's group GUID, channel = "19:...@thread.tacv2" (the same id bot activities use),
group chat = "19:...@thread.v2", 1:1 chat = "19:...@unq.gbl.spaces", message = Teams' number id, user = AAD GUID.
Messages: HTML body with <at> tags for mentions; deleted ones keep their id with deletedDateTime and an empty body.
Known gap (real tenant): app-only access to chats uses /users/{id}/chats and per-chat permissions, not /chats.
"""

from __future__ import annotations

import html
import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from teams_sim.cloud import links, store
from teams_sim.cloud.bot_connector import BOT_APP_ID, TENANT_ID, guid

MIME = {"xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
MAX_TOP = 50
ALL_HISTORY = "0001-01-01T00:00:00Z"   # Graph's visibleHistoryStartDateTime for "sees all of the history"


def make_router(conn) -> APIRouter:
    router = APIRouter(prefix="/graph/v1.0")
    names = lambda: store.directory(conn)  # noqa: E731

    # ---------------------------------------------------------------- ids
    def teams() -> dict[str, dict]:
        return {guid("team", t["id"]): t for t in store.teams_for(conn, "max")}

    def need_team(team: str) -> dict:
        t = teams().get(team)
        if t is None:
            raise HTTPException(404, f"team {team} not found")
        return t

    def need_channel(team: str, channel: str) -> tuple[dict, dict]:
        t = need_team(team)
        m = re.fullmatch(r"19:([^@]+)@thread\.tacv2", channel)
        c = next((c for c in t["channels"] if m and c["id"] == m.group(1)), None)
        if c is None:
            raise HTTPException(404, f"channel {channel} not found")
        return t, c

    def chat_id(c: dict) -> str:
        return f"19:{c['id']}@thread.v2" if c["kind"] in ("group", "meeting") else f"19:{c['id']}@unq.gbl.spaces"

    def need_chat(chat: str) -> dict:
        c = next((c for c in store.chats_for(conn, "max") if chat_id(c) == chat), None)
        if c is None:
            raise HTTPException(404, f"chat {chat} not found")
        return c

    def files_of_drive(drive: str) -> list[dict]:
        out = []
        for t in teams().values():
            if guid("drive", t["id"]) == drive:
                for c in t["channels"]:
                    out += [{**f, "team": t["id"]} for f in store.channel_files(conn, c["id"])]
        if not out and drive not in {guid("drive", t["id"]) for t in teams().values()}:
            raise HTTPException(404, f"drive {drive} not found")
        return out

    def need_item(drive: str, item: str) -> dict:
        f = next((f for f in files_of_drive(drive) if guid("file", f["id"]) == item), None)
        if f is None:
            raise HTTPException(404, f"item {item} not found")
        return f

    # ---------------------------------------------------------------- shapes
    def identity(pid: str) -> dict:
        if pid == "max":
            return {"application": {"id": BOT_APP_ID, "displayName": "Max", "applicationIdentityType": "bot"}}
        return {"user": {"id": guid("user", pid), "displayName": names().get(pid, pid), "userIdentityType": "aadUser"}}

    def body(m: dict) -> tuple[dict, list]:
        if m["deleted"]:
            return {"contentType": "html", "content": ""}, []
        text, mentions = html.escape(m["text"]), []
        for i, pid in enumerate(m["mentions"]):
            name = names().get(pid, pid)
            text, n = re.subn(rf"@{re.escape(html.escape(name))}\b", f'<at id="{i}">{html.escape(name)}</at>', text, count=1)
            if n:
                mentions.append({"id": i, "mentionText": name, "mentioned": identity(pid)})
        return {"contentType": "html", "content": "<p>" + text.replace("\n", "<br>") + "</p>"}, mentions

    def message(m: dict, where: dict) -> dict:
        content, mentions = body(m)
        attachments = [] if m["deleted"] else [
            {"id": str(i), "contentType": a.get("contentType"), "content": a.get("content")} for i, a in enumerate(m["attachments"])]
        if m["quote"] and not m["deleted"]:
            attachments.append({"id": m["quote"]["id"], "contentType": "messageReference",
                                "content": {"messageId": m["quote"]["id"], "messagePreview": m["quote"]["text"]}})
        return {"id": m["id"], "replyToId": m["thread_id"], "messageType": "message",
                "createdDateTime": m["created_at"], "lastModifiedDateTime": m["edited_at"] or m["created_at"],
                "lastEditedDateTime": None if m["deleted"] else m["edited_at"],
                "deletedDateTime": (m["edited_at"] or m["created_at"]) if m["deleted"] else None,
                "from": identity(m["author"]), "body": content, "mentions": mentions, "attachments": attachments,
                **where}

    def page(request: Request, items: list[dict]) -> dict:
        """Graph paging: $top items per page, @odata.nextLink to the next one."""
        try:
            top = max(1, min(int(request.query_params.get("$top", 20)), MAX_TOP))
            skip = int(request.query_params.get("$skiptoken", 0))
        except ValueError:
            raise HTTPException(400, "bad $top / $skiptoken")
        out = {"value": items[skip:skip + top]}
        if skip + top < len(items):
            out["@odata.nextLink"] = str(request.url.include_query_params(**{"$top": top, "$skiptoken": skip + top}))
        return out

    def members(pids: list[str], owners: list[str] = (), since: dict[str, str] | None = None) -> dict:
        """conversationMember list; team owners have roles ["owner"], like real Graph. visibleHistoryStartDateTime:
        from when the member sees the messages (0001-01-01T00:00:00Z = all history; a chat member added later
        without the history: the moment they were added)."""
        people = [p for p in pids if p != "max"]
        return {"value": [{"@odata.type": "#microsoft.graph.aadUserConversationMember", "id": guid("member", p),
                           "displayName": names().get(p, p), "userId": guid("user", p),
                           "email": f"{p}@thirdwave.example", "tenantId": TENANT_ID,
                           "roles": ["owner"] if p in owners else [],
                           "visibleHistoryStartDateTime": (since or {}).get(p) or ALL_HISTORY} for p in people]}

    def drive_item(f: dict) -> dict:
        ext = f["name"].rsplit(".", 1)[-1].lower()
        first = f["versions"][0]
        return {"id": guid("file", f["id"]), "name": f["name"], "size": f["size"], "eTag": f'"{f["id"]},{f["version"]}"',
                "createdDateTime": first["at"], "lastModifiedDateTime": f["at"],
                "createdBy": identity(first["by"]), "lastModifiedBy": identity(f["by"]),
                "webUrl": links.web_url(conn, f),  # where the file opens (SharePoint), like real Graph
                "file": {"mimeType": MIME.get(ext, "application/octet-stream")},
                "parentReference": {"driveId": guid("drive", f["team"]), "id": guid("folder", f["place"])}}

    # ---------------------------------------------------------------- teams and channels
    # ---------------------------------------------------------------- the company directory (User.Read.All)
    def user(p: dict) -> dict:
        return {"id": guid("user", p["id"]), "displayName": p["name"], "jobTitle": p["role"],
                "department": p["dept"] or None, "mail": f"{p['id']}@thirdwave.example"}

    @router.get("/users")
    async def list_users(request: Request):
        return page(request, [user(p) for p in store.everyone(conn)])

    @router.get("/users/{uid}")
    async def get_user(uid: str):
        p = next((p for p in store.everyone(conn) if guid("user", p["id"]) == uid), None)
        if p is None:
            raise HTTPException(404, f"user {uid} not found")
        return user(p)

    @router.get("/teams")
    async def list_teams():
        return {"value": [{"id": tid, "displayName": t["name"]} for tid, t in teams().items()]}

    @router.get("/teams/{team}/channels")
    async def list_channels(team: str):
        t = need_team(team)
        return {"value": [{"id": f"19:{c['id']}@thread.tacv2", "displayName": c["name"],
                           "membershipType": "private" if c["private"] else "standard"} for c in t["channels"]]}

    @router.get("/teams/{team}/members")
    async def team_members(team: str):
        t = need_team(team)
        return members(t["members"], t["owners"])

    @router.get("/teams/{team}/channels/{channel}/members")
    async def channel_members(team: str, channel: str):
        _, c = need_channel(team, channel)
        return members(store.members_of(conn, "channel", c["id"]), store.owners_of(conn, "channel", c["id"]))

    @router.get("/teams/{team}/channels/{channel}/messages")
    async def channel_messages(team: str, channel: str, request: Request):
        _, c = need_channel(team, channel)
        where = {"channelIdentity": {"teamId": team, "channelId": channel}, "chatId": None}
        roots = store.history(conn, "channel", c["id"], roots_only=True)
        return page(request, [message(m, where) for m in roots])

    def one(kind: str, where: str, mid: str, root: str | None = None) -> dict:
        m = next(iter(store.history(conn, kind, where, mid=mid)), None)
        if m is None or (root is not None and m["thread_id"] != root):
            raise HTTPException(404, f"message {mid} not found")
        return m

    @router.get("/teams/{team}/channels/{channel}/messages/{mid}")
    async def get_message(team: str, channel: str, mid: str):
        _, c = need_channel(team, channel)
        return message(one("channel", c["id"], mid), {"channelIdentity": {"teamId": team, "channelId": channel}, "chatId": None})

    @router.get("/teams/{team}/channels/{channel}/messages/{mid}/replies/{rid}")
    async def get_reply(team: str, channel: str, mid: str, rid: str):
        _, c = need_channel(team, channel)
        return message(one("channel", c["id"], rid, root=mid),
                       {"channelIdentity": {"teamId": team, "channelId": channel}, "chatId": None})

    @router.get("/chats/{chat}/messages/{mid}")
    async def get_chat_message(chat: str, mid: str):
        c = need_chat(chat)
        return message(one("chat", c["id"], mid), {"chatId": chat, "channelIdentity": None})

    @router.get("/teams/{team}/channels/{channel}/messages/{mid}/replies")
    async def replies(team: str, channel: str, mid: str, request: Request):
        _, c = need_channel(team, channel)
        where = {"channelIdentity": {"teamId": team, "channelId": channel}, "chatId": None}
        return page(request, [message(m, where) for m in store.history(conn, "channel", c["id"], thread_id=mid)])

    # ---------------------------------------------------------------- chats
    @router.get("/chats")
    async def list_chats():
        kinds = {"group": "group", "meeting": "meeting"}  # meeting = a Teams meeting's chat; the rest are 1:1
        return {"value": [{"id": chat_id(c), "chatType": kinds.get(c["kind"], "oneOnOne"),
                           "topic": c["title"]} for c in store.chats_for(conn, "max")]}

    @router.get("/chats/{chat}/messages")
    async def chat_messages(chat: str, request: Request):
        c = need_chat(chat)
        return page(request, [message(m, {"chatId": chat, "channelIdentity": None}) for m in store.history(conn, "chat", c["id"])])

    @router.get("/chats/{chat}/members")
    async def chat_members(chat: str):
        c = need_chat(chat)
        return members(c["members"], since=c["since"])

    # ---------------------------------------------------------------- files
    @router.get("/teams/{team}/channels/{channel}/filesFolder")
    async def files_folder(team: str, channel: str):
        t, c = need_channel(team, channel)
        return {"id": guid("folder", c["id"]), "name": c["name"], "folder": {},
                "parentReference": {"driveId": guid("drive", t["id"])}}

    @router.get("/drives/{drive}/items/{item}/children")
    async def children(drive: str, item: str):
        return {"value": [drive_item(f) for f in files_of_drive(drive) if guid("folder", f["place"]) == item]}

    @router.get("/drives/{drive}/items/{item}")
    async def get_item(drive: str, item: str):
        return drive_item(need_item(drive, item))

    def content_of(f: dict, v: int | None):
        try:
            fv = store.file_version(conn, f["id"], v)
        except store.NotFound as e:
            raise HTTPException(404, str(e))
        return FileResponse(fv["path"], media_type=MIME.get(f["name"].rsplit(".", 1)[-1].lower()))

    @router.get("/drives/{drive}/items/{item}/content")
    async def content(drive: str, item: str):
        return content_of(need_item(drive, item), None)

    @router.get("/drives/{drive}/items/{item}/versions")
    async def versions(drive: str, item: str):
        f = need_item(drive, item)
        return {"value": [{"id": f"{v['v']}.0", "lastModifiedDateTime": v["at"], "size": v["size"],
                           "lastModifiedBy": identity(v["by"])} for v in reversed(f["versions"])]}

    @router.get("/drives/{drive}/items/{item}/versions/{vid}/content")
    async def version_content(drive: str, item: str, vid: str):
        m = re.fullmatch(r"(\d+)\.0", vid)
        if not m:
            raise HTTPException(404, f"version {vid} not found")
        return content_of(need_item(drive, item), int(m.group(1)))

    return router
