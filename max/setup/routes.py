"""
The setup page's routes and "Remove" on a decision (Step 10; docs/plans/step-10-api.md). Simulator mode only in
Step 10 (this PC only: max/app.py's guard). Who is asking comes only from viewer(request): in the simulator the header
X-Max-User (the simulator sets it from ?as=); real Teams later: the tab's sign-in token (only viewer() changes).
Request bodies never carry identity.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from max.plans import decisions as dec
from max.setup.service import Refused, Setup
from max.store import knowledge as kn
from max.store import plans as ps

log = logging.getLogger("max.setup")


def viewer(request: Request) -> str | None:
    return (request.headers.get("X-Max-User") or "").strip() or None


def _answer(status: int, body: dict):
    return JSONResponse(body, status_code=status)


async def _body(request: Request) -> dict:
    try:
        body = await request.json()
    except Exception:
        return {}
    return body if isinstance(body, dict) else {}


def register(web: FastAPI, setup: Setup) -> None:
    @web.get("/setup")
    async def setup_page(request: Request):
        user = viewer(request)
        if not user:
            return _answer(401, {"error": "Who are you?"})
        return _answer(*await setup.get(user))

    @web.get("/setup/changes")
    async def setup_changes(request: Request):
        user = viewer(request)
        if not user:
            return _answer(401, {"error": "Who are you?"})
        return _answer(*await setup.changes(user))

    @web.post("/setup/reset")          # simulator only: tests and the simulator's Reset world
    async def setup_reset():
        try:
            return await setup.reset()
        except Refused as e:                       # the limits file could not be restored: the change log stays
            return _answer(e.status, e.body)

    @web.post("/setup/{screen}")
    async def setup_save(screen: str, request: Request):
        user = viewer(request)
        if not user:
            return _answer(401, {"error": "Who are you?"})
        return _answer(*await setup.save(user, screen, await _body(request)))

    @web.post("/plans/decisions/{decision_id}/remove")
    async def remove_decision(decision_id: int, request: Request):
        user = viewer(request)
        if not user:
            return _answer(401, {"error": "Who are you?"})
        body = await _body(request)
        return _answer(*await remove(setup, user, decision_id, body.get("channel"), body.get("why") or "asked"))


async def may_remove(setup: Setup, user: str, d: dict, who=None) -> bool:
    """Who may remove a decision: setup admins, the owners of its team, the person who logged it, the person who
    made it (each must be in the place now: the caller checks)."""
    if user in (d["logged_by"], d["decided_by"]):
        return True
    p = kn.place(setup.conn, d["place_key"]) or {}
    try:
        w = who or await setup.who(user)
    except Refused:
        return False
    return w.admin or (p.get("team_id") in w.owner_of)


async def remove(setup: Setup, user: str, decision_id: int, channel: str | None, why: str) -> tuple[int, dict]:
    conn = setup.conn
    d = ps.decision(conn, decision_id)
    if d is None or d["place_key"] in kn.off_places(conn):
        return 404, {"error": "unknown decision"}
    place = kn.place(conn, d["place_key"])
    if place is None or (channel and place["graph_id"] != channel):
        return 404, {"error": "unknown decision"}
    if d["state"] == "removed":
        return 409, {"error": "already removed"}
    try:
        members = set(await setup.knowledge.live_members(d["place_key"]))
    except Exception:
        return 503, {"error": "Teams can't say who is in this channel right now: try again"}
    if user not in members:
        return 403, {"error": "not a member of this channel"}
    if user in (d["logged_by"], d["decided_by"]):        # their own: no need to ask Teams who owns what
        allowed = True
    else:
        try:
            allowed = await may_remove(setup, user, d, who=await setup.who(user))
        except Refused as e:
            return e.status, e.body
    if not allowed:
        return 403, {"error": "Only the team lead, the person who logged it or the person who decided can remove it"}
    name = setup.knowledge.names.get(user, "")
    try:
        restored = dec.remove(conn, decision_id, by=user, by_name=name, why="asked")
    except dec.AlreadyRemoved:
        return 409, {"error": "already removed"}
    log.info("decision D%s removed by %s%s", decision_id, name or user,
             f"; D{restored['id']} active again" if restored else "")
    return 200, {"ok": True, "removed": decision_id, "restored": restored["id"] if restored else None}
