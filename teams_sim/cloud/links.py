"""
Teams and SharePoint links, as the Teams client understands them. Max's citations point to the exact spot with the
same links real Teams uses; the screens open them inside the simulator.

  web_url(conn, file)        a channel file's SharePoint address (Graph driveItem "webUrl")
  resolve(conn, url)         a link -> {"type": "message", kind, where, thread_id, message_id}
                                    or {"type": "file", channel, file_id}           (NotFound if it isn't ours)

Links understood:
  https://teams.microsoft.com/l/message/{channel or chat graph id}/{message id}?groupId=...&parentMessageId=...
  https://{tenant}.sharepoint.com/sites/{team}/Shared%20Documents/{channel}/{file name}   (private channel: own site)
  https://teams.microsoft.com/l/file/{drive item id}?name=...
  https://teams.microsoft.com/l/meetup-join/{meeting chat id}/0?context=...   -> {"type": "meeting", kind, where}
"""

from __future__ import annotations

import re
from urllib.parse import quote, unquote, urlsplit

from teams_sim.cloud import store
from teams_sim.cloud.bot_connector import guid

SHAREPOINT = "https://thirdwave.sharepoint.com"


def web_url(conn, f: dict) -> str:
    """Like SharePoint: a team's files live in its site; a private channel has a site of its own."""
    ch = store.channel(conn, f["place"])
    team = store.team(conn, ch["team_id"])["name"]
    site = f"{team}-{ch['name']}" if ch["private"] else team
    return f"{SHAREPOINT}/sites/{quote(site)}/Shared%20Documents/{quote(ch['name'])}/{quote(f['name'])}"


def _place_of(graph_id: str) -> tuple[str, str]:
    """A channel or chat graph id -> (kind, place id)."""
    m = re.fullmatch(r"19:([^@;]+)@thread\.tacv2", graph_id)
    if m:
        return "channel", m.group(1)
    m = re.fullmatch(r"19:([^@;]+)@(?:thread\.v2|unq\.gbl\.spaces)", graph_id)
    if m:
        return "chat", m.group(1)
    raise store.NotFound(f"not a channel or chat id: {graph_id!r}")


def resolve(conn, url: str) -> dict:
    parts = urlsplit(url)
    path = parts.path
    if parts.netloc == "teams.microsoft.com":
        m = re.fullmatch(r"/l/message/([^/]+)/(\d+)", path)
        if m:
            kind, where = _place_of(unquote(m.group(1)))
            msg = store.get_message(conn, m.group(2))
            if (msg["where_kind"], msg["where_id"]) != (kind, where) or msg["pending"]:
                raise store.NotFound("no such message in that place")
            return {"type": "message", "kind": kind, "where": where, "thread_id": msg["thread_id"],
                    "message_id": msg["id"], "deleted": bool(msg["deleted"])}
        m = re.fullmatch(r"/l/meetup-join/([^/]+)(?:/.*)?", path)
        if m:  # a Teams meeting's join link: the simulator opens its meeting chat
            kind, where = _place_of(unquote(m.group(1)))
            store.chat(conn, where)
            return {"type": "meeting", "kind": kind, "where": where}
        m = re.fullmatch(r"/l/file/([^/]+)", path)
        if m:
            f = next((f for f in store.all_files(conn) if guid("file", f["id"]) == m.group(1)), None)
            if f:
                return {"type": "file", "channel": f["place"], "file_id": f["id"]}
    if parts.netloc == urlsplit(SHAREPOINT).netloc:
        wanted = unquote(f"{parts.scheme}://{parts.netloc}{path}")
        f = next((f for f in store.all_files(conn) if unquote(web_url(conn, f)) == wanted), None)
        if f:
            return {"type": "file", "channel": f["place"], "file_id": f["id"]}
    raise store.NotFound("not a link to anything in this Teams")
