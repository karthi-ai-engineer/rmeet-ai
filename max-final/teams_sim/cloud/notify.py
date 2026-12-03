"""
The fake of Microsoft Graph change notifications (subscriptions): how Max hears that something changed.

  POST   /graph/v1.0/subscriptions          {changeType, notificationUrl, resource, expirationDateTime, clientState}
                                             -> first POSTs notificationUrl?validationToken=... and needs the token back
  PATCH  /graph/v1.0/subscriptions/{id}     renew (new expirationDateTime)
  DELETE /graph/v1.0/subscriptions/{id}

Resources: /teams/{team}/channels/getAllMessages, /teams/{team}/channels/{channel}/messages, /chats/{chat}/messages,
/chats/getAllMessages, /users/{id}/events (a person's calendar: created, updated, deleted). Notes carry only ids (resource + resourceData.id), never the text: Max fetches the latest
version himself. After a reset (everything changed at once) every subscription gets the lifecycle note "missed",
like Graph sends when notes were lost: Max then catches up.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from teams_sim.cloud import store
from teams_sim.cloud.bot_connector import TENANT_ID, guid

log = logging.getLogger("teams_sim.notify")
VALIDATION_TIMEOUT_S = 10


async def _post(url: str, payload: dict | None) -> tuple[int, str]:
    """POST one note (or the validation request) to the subscriber. Replaced in tests."""
    try:
        async with httpx.AsyncClient(timeout=VALIDATION_TIMEOUT_S) as client:
            r = await client.post(url, json=payload) if payload is not None else await client.post(url)
        return r.status_code, r.text
    except httpx.HTTPError as e:
        return 0, type(e).__name__


def chat_graph_id(c: dict) -> str:
    return f"19:{c['id']}@thread.v2" if c["kind"] in ("group", "meeting") else f"19:{c['id']}@unq.gbl.spaces"


class Notifier:
    def __init__(self, conn):
        self.conn = conn
        self.subs: dict[str, dict] = {}

    # ---------------------------------------------------------------- which subscriptions care
    def _resource(self, kind: str, where: str, msg: dict) -> tuple[str, str, str] | None:
        """(note resource, team graph id or "", place graph id) for a changed message."""
        if kind == "channel":
            ch = store.channel(self.conn, where)
            team, cid = guid("team", ch["team_id"]), f"19:{where}@thread.tacv2"
            if msg["thread_id"]:
                res = f"teams('{team}')/channels('{cid}')/messages('{msg['thread_id']}')/replies('{msg['id']}')"
            else:
                res = f"teams('{team}')/channels('{cid}')/messages('{msg['id']}')"
            return res, team, cid
        cid = chat_graph_id(store.chat(self.conn, where))
        return f"chats('{cid}')/messages('{msg['id']}')", "", cid

    @staticmethod
    def _wants(sub: dict, kind: str, team: str, place: str, change: str) -> bool:
        if change not in sub["changeType"].split(","):
            return False
        r = sub["resource"].rstrip("/")
        if kind == "channel":
            return r in (f"/teams/{team}/channels/getAllMessages", f"/teams/{team}/channels/{place}/messages")
        return r in ("/chats/getAllMessages", f"/chats/{place}/messages")

    # ---------------------------------------------------------------- sending
    async def changed(self, kind: str, where: str, msg: dict, change: str) -> None:
        """A message was created / updated / deleted: an id-only note to every subscription that covers it."""
        if not self.subs or not store.can_see(self.conn, "max", kind, where):
            return  # Max only hears about places he is in
        resource, team, place = self._resource(kind, where, msg)
        sends = []
        for sub in list(self.subs.values()):
            if self._wants(sub, kind, team, place, change):
                note = {"subscriptionId": sub["id"], "clientState": sub.get("clientState"), "changeType": change,
                        "resource": resource, "tenantId": TENANT_ID,
                        "subscriptionExpirationDateTime": sub["expirationDateTime"],
                        "resourceData": {"id": msg["id"], "@odata.type": "#Microsoft.Graph.chatMessage",
                                         "@odata.id": resource}}
                sends.append(self._deliver(sub, {"value": [note]}))
        await asyncio.gather(*sends)

    async def event_changed(self, pid: str, copy_id: str, change: str) -> None:
        """A meeting in this person's calendar was created / updated / deleted: an id-only note to every subscription
        on /users/{id}/events (id = the person's AAD id or mail address, like Graph accepts both)."""
        if not self.subs:
            return
        user = guid("user", pid)
        mine = {f"/users/{user}/events".lower(), f"/users/{pid}@{store.DOMAIN}/events".lower()}
        resource = f"Users/{user}/Events/{copy_id}"
        sends = []
        for sub in list(self.subs.values()):
            if change in sub["changeType"].split(",") and sub["resource"].rstrip("/").lower() in mine:
                note = {"subscriptionId": sub["id"], "clientState": sub.get("clientState"), "changeType": change,
                        "resource": resource, "tenantId": TENANT_ID,
                        "subscriptionExpirationDateTime": sub["expirationDateTime"],
                        "resourceData": {"id": copy_id, "@odata.type": "#Microsoft.Graph.Event",
                                         "@odata.id": resource}}
                sends.append(self._deliver(sub, {"value": [note]}))
        await asyncio.gather(*sends)

    async def missed(self) -> None:
        """Everything changed at once (reset): tell every subscriber to catch up. Like Graph, lifecycle notes only go
        to a lifecycleNotificationUrl; a subscription without one never hears about it."""
        await asyncio.gather(*(self._deliver(sub, {"value": [{
            "subscriptionId": sub["id"], "clientState": sub.get("clientState"), "lifecycleEvent": "missed",
            "resource": sub["resource"], "tenantId": TENANT_ID}]}, url=sub["lifecycleNotificationUrl"])
            for sub in list(self.subs.values()) if sub.get("lifecycleNotificationUrl")))

    async def _deliver(self, sub: dict, payload: dict, url: str | None = None) -> None:
        url = url or sub["notificationUrl"]
        status, _ = await _post(url, payload)
        if not 200 <= status < 300:
            log.warning("note to %s not taken (%s)", url, status or "unreachable")

    # ---------------------------------------------------------------- the API
    def router(self) -> APIRouter:
        router = APIRouter(prefix="/graph/v1.0")

        @router.post("/subscriptions")
        async def create(request: Request):
            body = await request.json()
            for key in ("changeType", "notificationUrl", "resource", "expirationDateTime"):
                if not body.get(key):
                    raise HTTPException(400, f"{key} is required")
            token = uuid.uuid4().hex
            sep = "&" if "?" in body["notificationUrl"] else "?"
            status, text = await _post(f"{body['notificationUrl']}{sep}validationToken={token}", None)
            if status != 200 or text.strip() != token:
                raise HTTPException(400, "Subscription validation request failed: the notificationUrl must answer "
                                         "the validationToken within 10 seconds")
            sub = {"id": str(uuid.uuid4()), "resource": body["resource"], "changeType": body["changeType"],
                   "notificationUrl": body["notificationUrl"], "expirationDateTime": body["expirationDateTime"],
                   "lifecycleNotificationUrl": body.get("lifecycleNotificationUrl"),
                   "clientState": body.get("clientState"), "createdDateTime": _now()}
            self.subs[sub["id"]] = sub
            return JSONResponse(sub, status_code=201)

        @router.patch("/subscriptions/{sid}")
        async def renew(sid: str, request: Request):
            sub = self.subs.get(sid)
            if sub is None:
                raise HTTPException(404, f"subscription {sid} not found")
            sub["expirationDateTime"] = (await request.json()).get("expirationDateTime", sub["expirationDateTime"])
            return sub

        @router.delete("/subscriptions/{sid}")
        async def remove(sid: str):
            if self.subs.pop(sid, None) is None:
                raise HTTPException(404, f"subscription {sid} not found")
            return Response(status_code=204)

        @router.get("/subscriptions")
        async def list_subs():
            return {"value": list(self.subs.values())}

        return router


def _now() -> str:
    from teams_sim.cloud import clock      # the simulated time (time travel included)
    return clock.now().astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
