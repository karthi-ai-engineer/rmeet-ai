"""
Decisions, tasks and the living plan card around a run (Step 8; 09-cards.md Part 4), framework-free. Mixed into
Answers (max/agent/service.py) like MemoryCards, so the run loop stays short.

- record_decision: code takes who decided and when from the real message; a reversal marks the old one replaced (both
  kept) and closes the old line in that thread's summary. "Log it?" offers ride on the reply Max gives anyway.
- propose_tasks: the batch approval card (the person who asked approves and owns the plan); at Approve, checked again,
  then the tasks are in the plan ("not confirmed" until the owner says OK, or silence for a working day) and the
  living plan card is posted. Owners get ONE private card each (skipped for the approver and self-offered tasks);
  owners outside the plan's place get their tasks there.
- The plan card stays open for weeks: each item click has its own once-only key (task + verb + task rev).
- tasks_from_call (Step 14): a call summary's next steps with an owner go into the meeting's quiet plan (no plan card);
  each owner gets the usual private card; these are never OK'd by silence and not chased until the owner says OK.
- confirm_due(): silence = OK. The job engine (Step 8 lane A) calls it; nothing here keeps a timer.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import asdict
from datetime import datetime, timezone

from max.agent import plan_tools as pt
from max.agent import tools
from max.agent.runner import Halt
from max.plans import chases as chases_mod
from max.plans import decisions as dec
from max.plans import tasks as tk
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import plans as ps
from max.store import runs as rs
from max.teams import cards as cardjson
from max.teams import plan_cards as pj
from max.teams.answer import Attachment, Citation, answer_activity, card_activity, plain_activity

log = logging.getLogger("max.agent")

KINDS = ("task_approval", "plan", "my_tasks", "decision_offer", "chase")
BLOCKED_TEXT = "⛔ {who} marked \"{task}\" in {plan} as blocked: {reason}"
NOT_MINE_TEXT = "{who} says \"{task}\" in {plan} isn't theirs. It shows \"owner needed\" on the plan card."


def approvers_of(who: dict, asker: str) -> dict:
    """The approval card's people (Step 10) as saved with the run. Only the asker: nothing extra (today's card)."""
    if [a for a, _ in who["approvers"]] == [asker] and not who["lead_chat"]:
        return {}
    names = " or ".join(n for _, n in who["approvers"])
    return {"approvers": [list(a) for a in who["approvers"]], "lead_chat": who["lead_chat"], "approver_name": names}


def nobody_can_approve(who: dict, job) -> bool:
    """No approver is in this conversation and none gets the card in their 1:1 chat: a card nobody could press."""
    here = job.situation.audience if job.situation is not None else frozenset()
    return not who["lead_chat"] and not any(a in here for a, _ in who["approvers"])


def _thread_base(conversation: str) -> str:
    return (conversation or "").split(";messageid=", 1)[0]


class PlanCards:
    """Mixed into Answers: uses its conn, knowledge, limits, out_to, _personal_out, _post, _update, _deciders, _start,
    _locked, _run and view()."""

    # ---------------------------------------------------------------- the tools that act (called from act())

    async def _plan_action(self, job, name: str, args: dict, call_id: str = "") -> str:
        try:
            if name == "record_decision":
                return await self._record_tool(job, pt.DecisionArgs.model_validate(args))
            if name == "propose_tasks":
                return await self._propose(job, pt.ProposeArgs.model_validate(args), call_id)
            if name == "update_task":
                return await self._update_tool(job, pt.UpdateArgs.model_validate(args), call_id)
            if name == "show_plan":
                return await self._show_plan(job, pt.ShowPlanArgs.model_validate(args))
        except tools.ToolError as e:
            rs.audit(self.conn, job.run_id, "tool", tool=name, input=args, note=f"problem: {e}")
            return f"Problem: {e}"
        except Halt:
            raise
        except ValueError as e:   # wrong inputs (pydantic)
            return f"Problem: wrong input for {name}: {str(e)[:300]}"
        return f"Problem: there is no tool {name!r}."

    def _plans_limits(self):
        return self.limits.get().plans

    def _now(self) -> datetime:
        """Max's clock (the job engine's: in the simulator it follows time travel), in UTC."""
        clock = getattr(getattr(self, "jobs", None), "clock", None)
        return clock.now() if clock is not None else datetime.now(timezone.utc)

    def _today(self):
        return self._now().astimezone(self.knowledge.tz).date()

    # ---------------------------------------------------------------- decisions

    def _record(self, *, place_key: str, msg: dict, what: str, topic: str, quote: str, replaces: int | None,
                by: str, by_name: str) -> tuple[dict, dict | None]:
        """Saves a decision (code sets who decided and when from the message). Returns (new, replaced or None)."""
        did = ps.add_decision(self.conn, place_key=place_key, thread_root=msg.get("root"), topic=topic, what=what,
                              quote=quote, message_id=msg["id"], decided_by=msg["by"], decided_by_name=msg["by_name"],
                              decided_at=msg["at"], logged_by=by, logged_by_name=by_name, replaces=replaces or None)
        old = ps.decision(self.conn, replaces) if replaces else None
        if old is not None:
            dec.close_summary_line(self.conn, old)
        return ps.decision(self.conn, did), old

    async def _record_tool(self, job, args: pt.DecisionArgs) -> str:
        run = job.run
        places = await pt._places(run)
        msg, same = pt.check_decision(run, args, places)
        if args.replaces is None and same:
            return pt.candidates_text(self.conn, same, run.tz)
        if args.replaces:
            old = ps.decision(self.conn, args.replaces)
            if old is None or old["place_key"] != run.place_key:   # same place only: no text crosses places
                raise tools.ToolError(f"D{args.replaces} isn't a decision of this conversation; log the new one "
                                      "with replaces=0.")
            if old["state"] != "active":
                raise tools.ToolError(f"D{args.replaces} was already replaced; use the active one.")
        new, old = self._record(place_key=run.place_key, msg=msg, what=args.what, topic=args.topic, quote=args.quote,
                                replaces=args.replaces, by=job.inc.asker_id, by_name=job.inc.asker_name)
        rs.audit(self.conn, job.run_id, "act", tool="record_decision", note=f"D{new['id']}" +
                 (f" replaces D{old['id']}" if old else ""))
        place = kn.place(self.conn, new["place_key"]) or {"name": "here", "graph_id": ""}
        src = run.cite(f"decision:{new['id']}", kind="messages", title=f"Decision: {new['what'][:80]}",
                       place=place["name"], place_key=new["place_key"], who=new["decided_by_name"],
                       when=tools._day(new["decided_at"], run.tz), quote=new["quote"][:300],
                       location={"kind": "messages", "place": new["place_key"], "messages": [new["message_id"]]})
        pin = "📌 " if self.limits.get().style.emoji else ""          # Step 10: emoji off on the setup page
        text = (f"[{src.sid}] {pin}Recorded as a decision: {new['what']} (said by {new['decided_by_name']}, "
                f"{tools._day(new['decided_at'], run.tz)}).")
        if old:
            text += f" Replaces \"{old['what']}\" ({tools._day(old['decided_at'], run.tz)}); both stay in the history."
        run.evidence.append(text)
        return text + " Tell the person exactly this in one or two lines" + (", with the 📌." if pin else ".")

    def _attach_offer(self, job, activity, text: str, cites: list) -> dict | None:
        """A "Log it?" offer (offer_decision) rides on this reply: never a separate message."""
        offers = getattr(getattr(job.run, "plans", None), "offers", None) if job.run else None
        if not offers or job.situation is None or not job.situation.audience:
            return None
        o = offers[0]
        mris = [job.inc.asker_mri] if job.inc.asker_mri else []
        card = cs.new(self.conn, run_id=job.run_id, kind="decision_offer", conversation=job.inc.conversation_id,
                      allowed=sorted(job.situation.audience), allowed_mri=mris,
                      data={**o, "answer": text, "citations": [asdict(c) for c in cites]})
        # no expiry: expiring would turn the whole message (the answer too) into an "expired" card
        activity.add_attachments(Attachment(content_type=cardjson.CARD, content=self.view(card)))
        return card

    async def _log_offer(self, card: dict, user: str, user_name: str, out) -> dict:
        d = card["data"]
        msg = d["message"]
        place_key = d["place_key"]
        replaces = d.get("replaces")
        if replaces and (ps.decision(self.conn, replaces) or {}).get("state") != "active":
            replaces = None
        if ps.logged(self.conn, place_key, msg["id"], d["what"]):
            new = ps.logged(self.conn, place_key, msg["id"], d["what"])
        else:
            new, _ = self._record(place_key=place_key, msg=msg, what=d["what"], topic=d["topic"], quote=d["quote"],
                                  replaces=replaces, by=user, by_name=user_name)
        cs.set_data(self.conn, card["id"], {**d, "logged": new["id"], "logged_by": user_name})
        rs.audit(self.conn, card["run_id"], "act", tool="record_decision", note=f"D{new['id']} logged by {user_name}")
        card = cs.get(self.conn, card["id"])
        if card.get("message_id"):
            activity = answer_activity(d["answer"], [Citation(**c) for c in d.get("citations") or []])
            activity.add_attachments(Attachment(content_type=cardjson.CARD, content=self.view(card)))
            await self._update(out, card["message_id"], activity)
        return self.view(card)

    # ---------------------------------------------------------------- propose_tasks: the batch approval

    async def _propose(self, job, args: pt.ProposeArgs, call_id: str) -> str:
        run, conn = job.run, self.conn
        lim = self._plans_limits()
        if not run.place_key:
            raise tools.ToolError("I haven't read this conversation yet, so I can't make a plan here.")
        if run.place_key in kn.off_places(conn):          # Step 10: turned off on the setup page
            raise tools.ToolError(pt.NOT_READING)
        if len(args.items) > lim.batch_max_tasks:
            raise tools.ToolError(f"At most {lim.batch_max_tasks} tasks in one plan card: propose the most important "
                                  "ones, or split it.")
        if job.pending is not None:
            raise tools.ToolError("Another action is already waiting for approval. Do one action at a time.")
        plan = ps.plan(conn, args.plan) if args.plan else None
        if args.plan and (plan is None or plan["place_key"] != run.place_key):
            raise tools.ToolError(f"There is no plan {args.plan} in this conversation (list_tasks shows the plans).")
        if plan is None and not (args.plan_title or "").strip():
            raise tools.ToolError("Give plan_title for a new plan (or plan for an existing one here).")
        try:
            people = await self.knowledge.directory()
        except Exception:
            raise tools.ToolError("I can't read the company directory right now, so I can't check the owners.")
        try:
            members = set(await self.knowledge.live_members(run.place_key))
        except Exception:
            raise tools.ToolError("I can't check who is in this conversation right now.")
        items, problems = [], []
        today = job.situation.now.date()                 # the "Today" the model was told
        for n, it in enumerate(args.items, 1):
            src = run.sources.get(it.source.strip().strip("[]").upper())
            if src is None and it.quote:              # a message of this conversation, found by its exact words
                src = self._cite_here(run, it.quote, job.inc)
            if src is None:
                problems.append(f"task {n} ({it.title}): source {it.source} is not one you read (for a message of "
                                "this conversation give source 'here' and its exact words as quote)")
                continue
            if it.due and it.due < today:             # e.g. the wrong year
                problems.append(f"task {n} ({it.title}): due {it.due.isoformat()} is in the past (today is "
                                f"{today.isoformat()}): check the year, or leave due empty")
                continue
            owner = tk.find_person(people, it.owner) if it.owner else None
            if it.owner and owner is None:
                problems.append(f"task {n} ({it.title}): no single person called {it.owner!r} in the directory")
                continue
            offered = False
            if it.offered and owner is not None and it.quote:     # the owner's own words, in the task's source
                loc = src.location or {}
                only = set(loc.get("messages") or []) or ({loc["root"]} if loc.get("root") else None)
                msg = dec.said_in(conn, src.place_key, it.quote, only=only)
                if msg is None and loc.get("root"):                    # a thread: its replies count too
                    msg = dec.said_in(conn, src.place_key, it.quote)
                    msg = msg if msg and msg.get("root") == loc["root"] else None
                offered = msg is not None and msg["by"] == owner["id"]
            items.append({"title": it.title.strip(), "owner": owner["id"] if owner else "",
                          "owner_name": owner.get("displayName", "") if owner else "",
                          "due": it.due.isoformat() if it.due else None, "source": src.title[:80],
                          "source_message": ",".join((src.location or {}).get("messages", [])[:1]) or src.key,
                          "quote": (src.quote or "")[:200], "offered": offered})
        if problems:
            raise tools.ToolError("Fix these and call propose_tasks again: " + "; ".join(problems) + ".")
        place = kn.place(conn, run.place_key) or {"name": job.situation.place_name}
        outside = sorted({i["owner_name"] for i in items if i["owner"] and i["owner"] not in members})
        warnings = [f"{name} isn't in {place['name']}: they'll get their task privately." for name in outside]
        title = plan["title"] if plan else args.plan_title.strip()
        approver, approver_name = (plan["owner"], plan["owner_name"]) if plan else \
            (job.inc.asker_id, job.inc.asker_name)                  # an existing plan: its owner approves
        who = await self.who_approves(job, "tasks", [(approver, approver_name)], run.place_key)   # setup page
        if nobody_can_approve(who, job):
            raise tools.ToolError(f"Only {approver_name} (the plan's owner) can add tasks to it; ask them here.")
        job.pending = {"card_kind": "task_approval", "action": "tasks", "title": title,
                       "plan_id": plan["id"] if plan else None, "place": place["name"], "place_key": run.place_key,
                       "conversation": job.inc.conversation_id, "items": items, "warnings": warnings,
                       "approver": approver, "approver_name": approver_name, "call_id": call_id,
                       # the new plan's owner stays the asker, whoever approves (Step 10)
                       "owner": plan["owner"] if plan else job.inc.asker_id,
                       "owner_name": plan["owner_name"] if plan else job.inc.asker_name,
                       **approvers_of(who, approver)}
        job.waiting_call = call_id
        rs.audit(conn, job.run_id, "gate", tool="propose_tasks", note=f"needs approval: {len(items)} tasks")
        raise Halt("approval")

    def _cite_here(self, run, quote: str, inc) -> "tools.Source | None":
        """A task from THIS conversation: the human message holding the quote becomes a source (code checks the words
        are really there; nothing is taken on the model's word)."""
        msg = dec.said_in(self.conn, run.place_key, quote, incoming=inc)
        place = kn.place(self.conn, run.place_key) if run.place_key else None
        if msg is None or place is None:
            return None
        return run.cite(f"message:{run.place_key}#{msg['id']}", kind="messages", title=f"{place['name']}, what was said",
                        place=place["name"], place_key=run.place_key, who=msg.get("by_name", ""),
                        when=str(msg.get("at", ""))[:10], quote=(msg.get("text") or quote)[:300],
                        link=tools.message_link(place, msg["id"], msg.get("root") if msg.get("root") != msg["id"]
                                                else None),
                        location={"kind": "messages", "place": run.place_key, "messages": [msg["id"]]})

    def _approval_rows(self, d: dict) -> list[str]:
        if d["action"] == "update":
            return [d["change_text"]]
        return [f"• **{i['title']}** · {i['owner_name'] or 'owner needed'} · {tk.day_text(i['due'])} · from "
                f"{i['source']}" for i in d["items"]]

    async def _decide_plan(self, card: dict, verb: str, out) -> str:
        """Approve (checked again now) or Deny. Returns what the run is told."""
        d = card["data"]
        who = card["done_name"]
        if verb != "approve":
            return f"Denied by {who}: nothing changed. Acknowledge it in one line."
        try:
            members = set(await self.knowledge.live_members(d["place_key"]))
        except Exception:
            members = None
        if members is None or card["done_by"] not in members:
            d["failed"] = f"{who} is no longer in {d['place']} (or Teams can't say)."
            cs.set_data(self.conn, card["id"], d)
            return f"Approved by {who}, but nothing changed: {d['failed']} Say so in one line."
        if d["action"] == "update":
            t = ps.task(self.conn, d["task_id"])
            if t is None or t["rev"] != d["rev"]:
                d["failed"] = "the task changed meanwhile."
                cs.set_data(self.conn, card["id"], d)
                return f"Approved by {who}, but the task changed meanwhile, so nothing changed. Say so in one line."
            await self._change_task(t, d["changes"], who, out=None)
            if "owner" in d["changes"]:
                await self._new_owner(t["id"])
            cs.set_data(self.conn, card["id"], {**d, "changed": True})
            return f"Changed (approved by {who}): {d['change_text']}. Say so in one line."
        return await self._make_plan(card, d, members, out)

    async def _make_plan(self, card: dict, d: dict, members: set[str], out) -> str:
        conn, lim = self.conn, self._plans_limits()
        run_row = rs.get(conn, card["run_id"]) or {}
        approver, approver_name = card["done_by"], card["done_name"]
        owner, owner_name = d.get("owner") or approver, d.get("owner_name") or approver_name
        pid = d.get("plan_id") or ps.new_plan(conn, title=d["title"], place_key=d["place_key"],
                                              conversation=d["conversation"], owner=owner, owner_name=owner_name,
                                              service_url=run_row.get("service_url") or "",
                                              bot_id=run_row.get("bot_id") or "")
        now = self._now().astimezone(self.knowledge.tz)
        confirm_by = tk.working_days_later(now, lim.confirm_after_working_days).astimezone(timezone.utc) \
            .isoformat(timespec="seconds")
        ids = []
        for i in d["items"]:
            sure = not i["owner"] or i["owner"] in (approver, owner) or i["offered"]
            ids.append(ps.add_task(conn, plan_id=pid, title=i["title"], owner=i["owner"], owner_name=i["owner_name"],
                                   due=i["due"], confirmed=sure, confirm_by=None if sure else confirm_by,
                                   offered=i["offered"], source_message=i["source_message"], source_quote=i["quote"]))
        ps.changed(conn, pid, f"{len(ids)} tasks added, approved by {approver_name}")
        rs.audit(conn, card["run_id"], "act", tool="propose_tasks", note=f"plan {pid}: {len(ids)} tasks")
        target = out                                 # the plan card goes where the plan was asked for: a team lead
        if _thread_base(card["conversation"]) != _thread_base(d["conversation"]):   # may have approved in their 1:1
            target = self.out_to(run_row, d["conversation"]) if self.out_to is not None else None
        posted = await self._post_plan_card(pid, target, run_id=card["run_id"]) if target is not None else None
        sent = await self._owner_cards(pid, ids, members, approver, run_row)
        d["plan_id"], d["made"] = pid, len(ids)
        cs.set_data(conn, card["id"], d)
        extra = f" {sent} owner(s) got a private card to confirm their tasks." if sent else ""
        where = "its card is in this conversation" if posted and posted.get("message_id") else \
            "but its card could not be posted here (Teams didn't take it)"
        return (f"Approved by {approver_name}: plan \"{d['title']}\" (plan {pid}) has {len(ids)} tasks; {where}."
                f"{extra} Tell the person it's done, in one line.")

    # ---------------------------------------------------------------- the living plan card

    def _plan_card_view(self, card: dict, viewer: str | None, note: str = "") -> dict:
        p = ps.plan(self.conn, card["data"]["plan_id"])
        if p is None:
            return cardjson.expired("This plan no longer exists.")
        if card["state"] != "open" or p["card_id"] != card["id"]:
            return pj.plan_pointer(p["title"])
        lim = self._plans_limits()
        today = self._today()
        footer = f"Updated {cardjson.hhmm(p['updated_at'], self.knowledge.tz)}" + \
            (f" ({p['last_change']})" if p["last_change"] else "")
        return pj.plan_fitting(card["id"], p, ps.tasks_of(self.conn, p["id"]), today, max_kb=lim.card_max_kb,
                               open_items=lim.card_open_items, owner_buttons=lim.card_owner_buttons, viewer=viewer,
                               footer=footer, note=note, mris=card["allowed_mri"] or None)

    async def _mris_of(self, out, people) -> list[str]:
        try:
            return sorted({m["mri"] for m in await out.members() if m.get("aad") in set(people) and m.get("mri")})
        except Exception as e:
            log.warning("conversation members unavailable: %s", e)
            return []

    async def _post_plan_card(self, plan_id: int, out, run_id: str | None = None) -> dict | None:
        """The plan's one live card, posted in `out`'s conversation; an older copy turns into a pointer."""
        p = ps.plan(self.conn, plan_id)
        try:
            members = set(await self.knowledge.live_members(p["place_key"]))
        except Exception:
            members = set()
        owners = {t["owner"] for t in ps.tasks_of(self.conn, plan_id) if t["owner"]}
        allowed = sorted(({p["owner"]} | owners) & (members | {p["owner"]}))
        mris = (await self._mris_of(out, allowed))[:cardjson.MAX_REFRESH_USERS]
        old = cs.get(self.conn, p["card_id"]) if p["card_id"] else None
        card = cs.new(self.conn, run_id=run_id, kind="plan", conversation=p["conversation"], allowed=allowed,
                      allowed_mri=mris, data={"plan_id": plan_id})
        ps.set_card(self.conn, plan_id, card["id"])
        msg = await self._post(out, card_activity(self.view(card)))
        if msg:
            cs.set_message(self.conn, card["id"], msg)
        if old is not None:
            cs.close(self.conn, old["id"], verb="moved")
            if old.get("message_id"):
                await self._update(self._plan_out(p, out), old["message_id"],
                                   card_activity(pj.plan_pointer(p["title"])))
        return cs.get(self.conn, card["id"])

    def _plan_out(self, p: dict, out=None):
        """How to change the plan card's message: the click's own conversation, else Max posts there himself."""
        if out is not None:
            return out
        if self.out_to is None:
            return None
        return self.out_to({"service_url": p["service_url"], "bot_id": p["bot_id"]}, p["conversation"])

    async def _refresh_plan(self, plan_id: int, out=None) -> None:
        """The plan card for everyone, at most once per [plans] card_update_every_s (clicks in between are grouped;
        the clicker already has the new card from the click answer)."""
        last = self.__dict__.setdefault("_plan_shown", {})
        waiting = self.__dict__.setdefault("_plan_waiting", {})
        every = self._plans_limits().card_update_every_s
        wait = every - (time.monotonic() - last.get(plan_id, -1e9))
        if wait > 0:
            if plan_id not in waiting:
                async def later():                          # the click is long over: Max posts himself
                    await asyncio.sleep(wait)
                    waiting.pop(plan_id, None)
                    try:
                        await self._refresh_plan(plan_id, None)
                    except Exception:
                        log.exception("plan card %s refresh failed", plan_id)
                task = asyncio.create_task(later())
                waiting[plan_id] = task
                self.tasks.add(task)
                task.add_done_callback(self.tasks.discard)
            return
        last[plan_id] = time.monotonic()
        p = ps.plan(self.conn, plan_id)
        card = cs.get(self.conn, p["card_id"]) if p and p["card_id"] else None
        target = self._plan_out(p, out) if p else None
        if card and card.get("message_id") and target is not None:
            await self._update(target, card["message_id"], card_activity(self.view(card)))

    async def _change_task(self, t: dict, changes: dict, by_name: str, out=None) -> dict:
        """One task changes: saved, the plan's "what changed" line, the plan card refreshed (grouped)."""
        new = ps.update_task(self.conn, t["id"], **changes)
        what = {"done": "done", "blocked": "blocked"}.get(changes.get("status", ""), "")
        if "due" in changes:
            what = f"new date {tk.day_text(changes['due'])}"
        if "owner" in changes:
            what = f"owner {changes.get('owner_name') or 'needed'}"
        ps.changed(self.conn, t["plan_id"], f"{by_name}: {t['title']} {what or 'changed'}".strip())
        await self._refresh_plan(t["plan_id"], out)
        return new

    async def _new_owner(self, task_id: int) -> None:
        """A task got a new owner: they may press its buttons on the plan card (if they are in its place), get their
        private card, and silence counts as OK after the usual time."""
        t = ps.task(self.conn, task_id)
        p = ps.plan(self.conn, t["plan_id"]) if t else None
        if t is None or p is None or not t["owner"]:
            return
        if not t["confirmed"]:
            now = self._now().astimezone(self.knowledge.tz)
            ps.update_task(self.conn, task_id, confirm_by=tk.working_days_later(
                now, self._plans_limits().confirm_after_working_days).astimezone(timezone.utc).isoformat(
                timespec="seconds"))
        try:
            members = set(await self.knowledge.live_members(p["place_key"]))
        except Exception:
            members = set()
        card = cs.get(self.conn, p["card_id"]) if p["card_id"] else None
        if card is not None and t["owner"] in members and t["owner"] not in card["allowed"]:
            target = self._plan_out(p)
            mris = await self._mris_of(target, [t["owner"]]) if target is not None else []
            cs.set_allowed(self.conn, card["id"], card["allowed"] + [t["owner"]],
                           (card["allowed_mri"] + mris)[:cardjson.MAX_REFRESH_USERS])
        await self._owner_cards(p["id"], [task_id], members, p["owner"],
                                {"id": None, "service_url": p["service_url"], "bot_id": p["bot_id"]})

    async def _tell_plan_owner(self, p: dict, text: str, but_not: str) -> None:
        if not p["owner"] or p["owner"] == but_not:       # a call's plan may have no organizer (Step 14)
            return
        target, _ = await self._personal_out(p["owner"], p["service_url"], p["bot_id"])
        if target is not None:
            await self._post(target, plain_activity(text))

    async def _item_click(self, card: dict, t: dict, verb: str, user: str, user_name: str, inputs: dict, out):
        """Done / New date / Blocked on one item. Returns None when done, or a ("message", text) to show."""
        if verb == "done":
            changes = {"status": "done", "note": ""}
        elif verb in ("new_date", "change_date"):
            try:
                due = tk.parse_day(inputs.get(f"due_{t['id']}"))
            except ValueError:
                due = None
            if not due:
                return "message", "Pick a date first."
            changes = {"due": due, "confirmed": 1, "confirm_by": None} if verb == "change_date" else \
                {"due": due, "status": "open" if t["status"] == "blocked" else t["status"]}
        elif verb == "blocked":
            reason = " ".join(str(inputs.get(f"reason_{t['id']}") or "").split())[:200]
            if not reason:
                return "message", "Write what's blocking it first."
            changes = {"status": "blocked", "note": reason}
        elif verb == "not_mine":
            changes = {"owner": "", "owner_name": "", "confirmed": 1, "confirm_by": None}
        else:
            return "message", "That button doesn't do anything here."
        if not ps.claim_click(self.conn, card["id"], f"{t['id']}:{verb}:{t['rev']}", user):
            return None                                     # the same click twice: done once
        await self._change_task(t, changes, user_name, out if card["kind"] == "plan" else None)
        p = ps.plan(self.conn, t["plan_id"])
        rs.audit(self.conn, card["run_id"], "card", note=f"task {t['id']} {verb} by {user_name}") \
            if card["run_id"] else None
        if verb == "blocked":
            await self._tell_plan_owner(p, BLOCKED_TEXT.format(who=user_name, task=t["title"], plan=p["title"],
                                                               reason=changes["note"]), user)
        if verb == "not_mine":
            await self._tell_plan_owner(p, NOT_MINE_TEXT.format(who=user_name, task=t["title"], plan=p["title"]), user)
        return None

    # ---------------------------------------------------------------- next steps from a call summary (Step 14)

    async def tasks_from_call(self, *, chat_id: str, subject: str, day: str, organizer: str, organizer_name: str,
                              service_url: str, steps: list[dict], summary_id: str = "") -> tuple[int | None, int]:
        """The summary's next steps with an owner become tasks in the meeting's quiet plan (one per meeting per day,
        owner = the organizer, no plan card). They wait for their owner (OK / Change date / Not mine on ONE private
        card each), never OK'd by silence (no confirm_by) and not chased until then. Steps without an owner ("not
        clear") and ones already there (same title + owner) are skipped. Returns (plan id or None, cards sent)."""
        from max.store import calls as call_store
        conn = self.conn
        place_key, title = f"chat:{chat_id}", f"{subject or 'Meeting'} · {day}"
        owned = [s for s in steps if s.get("owner")]
        pid = next((p["id"] for p in ps.plans_in(conn, {place_key}) if p["title"] == title), None)
        if not owned:
            return pid, 0
        if pid is None:
            pid = ps.new_plan(conn, title=title, place_key=place_key, conversation=chat_id, owner=organizer or "",
                              owner_name=organizer_name or "", service_url=service_url or "", bot_id="")
        have = {(t["title"], t["owner"]) for t in ps.tasks_of(conn, pid)}
        texts: dict[str, dict[int, str]] = {}
        ids = []
        for s in owned:
            what = " ".join((s.get("text") or "").split())
            if not what or (what, s["owner"]) in have:
                continue
            source, quote = "", ""
            if s.get("cites"):
                call_id, n = s["cites"][0][0], int(s["cites"][0][1])
                if call_id not in texts:
                    texts[call_id] = {r["n"]: r["text"] for r in call_store.lines(conn, call_id)}
                source, quote = f"call:{call_id}:{n}", texts[call_id].get(n, "")
            ids.append(ps.add_task(conn, plan_id=pid, title=what, owner=s["owner"], owner_name=s.get("owner_name") or "",
                                   due=s.get("due") or None, confirmed=False, confirm_by=None, offered=False,
                                   source_message=source, source_quote=quote))
            have.add((what, s["owner"]))
        if not ids:
            return pid, 0
        ps.changed(conn, pid, f"{len(ids)} tasks from the call summary")
        try:
            members = set(await self.knowledge.live_members(place_key))
        except Exception as e:
            log.warning("members of %s unavailable: %s", place_key, e)
            members = set()
        sent = await self._owner_cards(pid, ids, members, organizer or "",
                                       {"id": None, "service_url": service_url or "", "bot_id": ""})
        log.info("call summary %s: %d task(s) in plan %s, %d owner card(s)", summary_id, len(ids), pid, sent)
        return pid, sent

    # ---------------------------------------------------------------- owners' private cards

    async def _owner_cards(self, plan_id: int, task_ids: list[int], members: set[str], approver: str,
                           run_row: dict) -> int:
        """ONE private card per owner for this batch: their tasks to confirm (OK / Change date / Not mine), or, for an
        owner outside the plan's place, their tasks to update there. Skipped when there is nothing to ask."""
        p = ps.plan(self.conn, plan_id)
        place = kn.place(self.conn, p["place_key"]) or {"name": "a chat"}
        by_owner: dict[str, list[dict]] = {}
        for tid in task_ids:
            t = ps.task(self.conn, tid)
            if t["owner"]:
                by_owner.setdefault(t["owner"], []).append(t)
        sent = 0
        for owner, mine in by_owner.items():
            outside = owner not in members
            if not outside and all(t["confirmed"] for t in mine):
                continue
            target, conversation = await self._personal_out(owner, run_row.get("service_url") or "",
                                                            run_row.get("bot_id") or "")
            if target is None:
                log.warning("no 1:1 chat with %s: their tasks wait unconfirmed (silence = OK)", owner)
                continue
            mris = await self._mris_of(target, [owner])
            card = cs.new(self.conn, run_id=run_row.get("id"), kind="my_tasks", conversation=conversation,
                          allowed=[owner], allowed_mri=mris,
                          data={"plan_id": plan_id, "owner": owner, "tasks": [t["id"] for t in mine],
                                "outside": outside, "place": place["name"], "note": ""})
            msg = await self._post(target, card_activity(self.view(card)))
            if msg:
                cs.set_message(self.conn, card["id"], msg)
                sent += 1
        return sent

    def _my_tasks_view(self, card: dict, personal: bool) -> dict:
        d = card["data"]
        p = ps.plan(self.conn, d["plan_id"])
        if p is None:
            return cardjson.expired("This plan no longer exists.")
        mine = [t for t in (ps.task(self.conn, i) for i in d["tasks"]) if t and t["owner"] == d["owner"]]
        return pj.my_tasks(card["id"], title=p["title"], place=d["place"], tasks=mine,
                           today=self._today(), personal=personal and card["state"] == "open",
                           plan_owner_name=p["owner_name"] or "The meeting", note=d.get("note", ""),
                           outside=d.get("outside", False),
                           mris=card["allowed_mri"] or None)

    def _chase_view(self, card: dict) -> dict:
        """A chase (Step 8d): built from the tasks as they are NOW (Done shows as done, a new date as the new date)."""
        d, today = card["data"], self._today()
        work_days = self.limits.get().time.days
        mine, notes = [], []
        for it in d["items"]:
            t = ps.task(self.conn, it["task"])
            p = ps.plan(self.conn, t["plan_id"]) if t else None
            if t is None or p is None:
                continue
            row = {**t, "plan_title": p["title"]}
            if it["kind"] == "chases":
                if t["owner"] != d["person"]:          # first: a new owner's words never reach the old one
                    line = f"• **{t['title']}** ({p['title']}) · not yours any more"
                elif t["status"] == "done":
                    line = f"✅ **{t['title']}** ({p['title']}) · done, thanks!"
                elif t["status"] == "blocked":
                    line = f"⛔ **{t['title']}** ({p['title']}) · blocked: {t['note']} ({p['owner_name']} knows)"
                else:
                    line = chases_mod.owner_line(row, today) if t["due"] else f"• **{t['title']}** ({p['title']})"
                mine.append({"line": line, "task": t, "plan_owner_name": p["owner_name"],
                             "buttons": t["status"] == "open" and t["owner"] == d["person"]})
            else:
                line = (f"✅ **{t['title']}** ({p['title']}) · done" if t["status"] == "done" else
                        chases_mod.plan_owner_line(row, today, work_days) if t["due"] and t["status"] == "open" else
                        f"• **{t['title']}** ({p['title']}) · {t['status']}")
                notes.append({"line": line, "task": None, "buttons": False})
        kinds = [k for k in ("chases", "plan_notes") if any(i["kind"] == k for i in d["items"])]
        stopped = [k for k in kinds if ps.stopped(self.conn, d["person"], k)]
        if mine:
            why, items = chases_mod.owner_why(len(mine)), mine
            if notes:
                items = mine + [{"line": "**Also, in plans you own:**", "task": None}] + notes
            help_lines = [chases_mod.OWNER_HELP] + ([chases_mod.PLAN_OWNER_HELP] if notes else [])
        else:
            why, items, help_lines = chases_mod.plan_owner_why(len(notes)), notes, [chases_mod.PLAN_OWNER_HELP]
        return pj.chase(card["id"], why=why, items=items, help_lines=help_lines, kinds=kinds, stopped=stopped,
                        note=d.get("note", ""))

    async def _refresh_my_tasks(self, card: dict) -> None:
        from max.store import memory as mem
        row = mem.personal_chat_by_conversation(self.conn, card["conversation"])
        if card.get("message_id") and row is not None and self.out_to is not None:
            there = self.out_to({"service_url": row["service_url"], "bot_id": row["bot_id"]}, card["conversation"])
            await self._update(there, card["message_id"], card_activity(self.view(card)))

    async def confirm_due(self, now: datetime | None = None) -> int:
        """Silence = OK: tasks whose owner didn't answer by their confirm time are confirmed now; their cards follow.
        For the job engine (Step 8 lane A) to call, e.g. every few minutes. Returns how many tasks."""
        at = (now or self._now()).astimezone(timezone.utc).isoformat(timespec="seconds")
        due = ps.unconfirmed_due(self.conn, at)
        plans = set()
        for t in due:
            ps.confirm(self.conn, t["id"])          # rev unchanged: cards already shown stay clickable
            plans.add(t["plan_id"])
        for pid in plans:
            ps.changed(self.conn, pid, "no answer from an owner counts as OK")
            await self._refresh_plan(pid)
        ids = {t["id"] for t in due}
        for c in cs.open_of_kind(self.conn, "my_tasks"):
            if ids & set(c["data"].get("tasks") or []):
                await self._refresh_my_tasks(c)
        return len(due)

    # ---------------------------------------------------------------- update_task and show_plan (tools)

    async def _update_tool(self, job, args: pt.UpdateArgs, call_id: str) -> str:
        run, conn = job.run, self.conn
        t = ps.task(conn, args.task)
        p = ps.plan(conn, t["plan_id"]) if t else None
        if t is None or p is None or p["place_key"] not in await pt._places(run):
            raise tools.ToolError(f"There is no task {args.task} here (list_tasks shows them).")
        changes: dict = {}
        if args.status:
            changes["status"] = args.status
            if args.status == "blocked":
                if not (args.note or "").strip():
                    raise tools.ToolError("Say why it is blocked (note).")
                changes["note"] = args.note.strip()[:200]
            elif t["status"] == "blocked":
                changes["note"] = ""
        if args.due:
            changes["due"] = args.due.isoformat()
        if args.owner:
            try:
                person = tk.find_person(await self.knowledge.directory(), args.owner)
            except Exception:
                person = None
            if person is None:
                raise tools.ToolError(f"No single person called {args.owner!r} in the directory.")
            changes.update(owner=person["id"], owner_name=person.get("displayName", ""),
                           confirmed=int(person["id"] == job.inc.asker_id), confirm_by=None)
        if not changes:
            raise tools.ToolError("Nothing to change: give status, due or owner.")
        change_text = f"{t['title']}: " + ", ".join(
            f"{k} → {tk.day_text(v) if k == 'due' else v}" for k, v in changes.items()
            if k in ("status", "due", "owner_name", "note") and v != "") + f" ({job.inc.asker_name}: {args.why})"
        if job.inc.asker_id in (t["owner"], p["owner"]):           # L2: the owner or the plan owner
            await self._change_task(t, changes, job.inc.asker_name)
            if "owner" in changes:
                await self._new_owner(t["id"])
            rs.audit(conn, job.run_id, "act", tool="update_task", note=change_text)
            return f"Changed: {change_text}. The plan card shows it. Say so in one line."
        if job.pending is not None:
            raise tools.ToolError("Another action is already waiting for approval. Do one action at a time.")
        who = await self.who_approves(job, "tasks", [(p["owner"], p["owner_name"])], p["place_key"])   # setup page
        if nobody_can_approve(who, job):
            raise tools.ToolError(f"Only {t['owner_name'] or 'the owner'} or {p['owner_name']} (the plan's owner) "
                                  "can change this; ask them, or ask me where they can approve it.")
        place = kn.place(conn, p["place_key"]) or {"name": "here"}
        job.pending = {"card_kind": "task_approval", "action": "update", "title": p["title"], "place": place["name"],
                       "place_key": p["place_key"], "task_id": t["id"], "rev": t["rev"], "changes": changes,
                       "change_text": change_text, "items": [], "warnings": [], "approver": p["owner"],
                       "approver_name": p["owner_name"], "call_id": call_id, **approvers_of(who, p["owner"])}
        job.waiting_call = call_id
        rs.audit(conn, job.run_id, "gate", tool="update_task", note=f"needs {p['owner_name']}'s approval")
        raise Halt("approval")

    async def _show_plan(self, job, args: pt.ShowPlanArgs) -> str:
        p = ps.plan(self.conn, args.plan)
        if p is None or p["place_key"] != job.run.place_key:
            raise tools.ToolError(f"There is no plan {args.plan} in this conversation.")
        if p["conversation"] != job.inc.conversation_id:
            ps.set_card(self.conn, p["id"], p["card_id"], conversation=job.inc.conversation_id)
        await self._post_plan_card(p["id"], job.out, run_id=job.run_id)
        return "Posted the plan card here (the older copy now points to it). Say so in one short line."

    # ---------------------------------------------------------------- how the cards look, clicks

    def plan_view(self, card: dict, personal: bool = False, user: str | None = None) -> dict:
        d, kind, state = card["data"], card["kind"], card["state"]
        if kind == "plan":
            return self._plan_card_view(card, user if personal else None)
        if kind == "my_tasks":
            return self._my_tasks_view(card, personal)
        if kind == "chase":
            return self._chase_view(card)
        if kind == "decision_offer":
            if d.get("logged"):
                return pj.decision_offer(card["id"], what=d["what"], old_what=d.get("old_what", ""),
                                         old_at=d.get("old_at", ""), logged_by=d.get("logged_by", ""),
                                         at=cardjson.hhmm(card["done_at"], self.knowledge.tz))
            return pj.decision_offer(card["id"], what=d["what"], old_what=d.get("old_what", ""),
                                     old_at=d.get("old_at", ""), gone=state != "open")
        at = cardjson.hhmm(card["done_at"], self.knowledge.tz)              # task_approval
        if state == "expired":
            return cardjson.expired()
        if state == "done":
            if card["done_verb"] == "approve" and d.get("failed"):
                return cardjson.post_failed(d["title"], card["done_name"], at, d["failed"])
            what = (f"Plan \"{d['title']}\": {d.get('made', len(d['items']))} tasks" if d["action"] == "tasks"
                    else f"Changed: {d.get('change_text', '')}")
            return pj.approval_done(d["title"], card["done_verb"], card["done_name"], at, what)
        return pj.task_approval(card["id"], title=d["title"], place=d["place"], rows=self._approval_rows(d),
                                warnings=d.get("warnings") or [], asker=d.get("approver_name") or d.get("asker", ""),
                                expires=d.get("expires", ""), update=d["action"] == "update",
                                personal=personal and state == "open", mris=card["allowed_mri"] or None)

    async def plan_card_action(self, card: dict, verb: str, user: str, user_name: str, inputs: dict, out):
        kind = card["kind"]
        if verb == "refresh":
            return "card", self.plan_view(card, personal=user in card["allowed"], user=user)
        if kind == "task_approval":
            return await self._approval_click(card, verb, user, user_name, out)
        if kind == "decision_offer":
            if card["state"] != "open" or card["data"].get("logged"):
                return "card", self.plan_view(card)
            if user not in card["allowed"]:
                return "message", "Only people in this conversation can log it."
            if verb != "log":
                return "message", "That button doesn't do anything here."
            if not cs.claim(self.conn, card["id"], by=user, by_name=user_name, verb="log"):
                return "card", self.plan_view(cs.get(self.conn, card["id"]))
            return "card", await self._log_offer(cs.get(self.conn, card["id"]), user, user_name, out)
        # the plan card and an owner's private card: they stay open; each item click once
        if card["state"] != "open" or (kind == "plan" and (ps.plan(self.conn, card["data"]["plan_id"]) or {})
                                       .get("card_id") != card["id"]):
            return "card", self.plan_view(card)
        if kind == "my_tasks" and user != card["data"]["owner"]:
            return "message", "Only the owner can answer this card."
        if kind == "chase":
            if user != card["data"]["person"]:
                return "message", "This reminder is for someone else."
            what, _, which = verb.partition("_")
            if what in ("stop", "start") and which in chases_mod.KIND_OF.values():
                ps.set_stopped(self.conn, user, which, what == "stop")
                note = chases_mod.STOPPED_TEXT[which] if what == "stop" else chases_mod.BACK_ON_TEXT[which]
                cs.set_data(self.conn, card["id"], {**card["data"], "note": note})
                card = cs.get(self.conn, card["id"])
                if card.get("message_id"):
                    await self._update(out, card["message_id"], card_activity(self.view(card)))
                return "card", self.plan_view(card, personal=True, user=user)
        if kind == "my_tasks" and verb == "ok":
            ids = [i for i in card["data"]["tasks"] if (ps.task(self.conn, i) or {}).get("owner") == user]
            pids = set()
            for i in ids:
                t = ps.task(self.conn, i)
                if not t["confirmed"] and ps.claim_click(self.conn, card["id"], f"{i}:ok:{t['rev']}", user):
                    ps.update_task(self.conn, i, confirmed=1, confirm_by=None)
                    pids.add(t["plan_id"])
            for pid in pids:
                ps.changed(self.conn, pid, f"{user_name} confirmed their tasks")
                await self._refresh_plan(pid)
            cs.set_data(self.conn, card["id"], {**card["data"], "note": "Thanks, confirmed."})
            card = cs.get(self.conn, card["id"])
            if card.get("message_id"):
                await self._update(out, card["message_id"], card_activity(self.view(card)))
            return "card", self.plan_view(card, personal=True, user=user)
        try:
            t = ps.task(self.conn, int(inputs.get("task") or 0))
        except (TypeError, ValueError):
            t = None
        if t is None or (kind == "chase" and t["id"] not in [i["task"] for i in card["data"]["items"]
                                                              if i["kind"] == "chases"]) or \
                (kind != "chase" and t["plan_id"] != card["data"]["plan_id"]) or \
                (kind == "my_tasks" and t["id"] not in card["data"]["tasks"]):
            return "message", "That task isn't on this card any more."
        if t["owner"] != user:
            return "message", f"Only {t['owner_name'] or 'the owner'} can update this task."
        if str(inputs.get("rev", t["rev"])) != str(t["rev"]):
            return "card", self.plan_view(card, personal=True, user=user) if kind in ("my_tasks", "chase") else \
                self._plan_card_view(card, user, note="This task changed meanwhile: here's the latest.")
        if kind == "chase" and verb not in ("done", "new_date", "blocked"):
            return "message", "That button doesn't do anything here."
        shown = await self._item_click(card, t, verb, user, user_name, inputs, out)
        if shown is not None:
            return shown
        card = cs.get(self.conn, card["id"])
        if kind in ("my_tasks", "chase") and card.get("message_id"):
            await self._update(out, card["message_id"], card_activity(self.view(card)))
        return "card", self.plan_view(card, personal=True, user=user)

    async def _approval_click(self, card: dict, verb: str, user: str, user_name: str, out):
        if card["state"] != "open":
            return "card", self.plan_view(card)
        if user not in card["allowed"]:
            return "message", f"Only {card['data'].get('approver_name') or 'the person who asked'} can approve this."
        if verb not in ("approve", "deny"):
            return "message", "That button doesn't do anything here."
        if not cs.claim(self.conn, card["id"], by=user, by_name=user_name, verb=verb):
            return "card", self.plan_view(cs.get(self.conn, card["id"]))
        card = cs.get(self.conn, card["id"])
        rs.audit(self.conn, card["run_id"], "card", note=f"{verb} by {user_name}")
        try:
            result = await self._decide_plan(card, verb, out)
        except Exception as e:                       # never leave the run waiting: say what happened
            log.exception("plan approval %s failed", card["id"])
            cs.set_data(self.conn, card["id"], {**cs.get(self.conn, card["id"])["data"],
                                                "failed": f"something went wrong ({type(e).__name__})."})
            result = "Approved, but something went wrong, so nothing more changed. Say so in one line."
        rs.audit(self.conn, card["run_id"], "act", tool="propose_tasks" if card["data"]["action"] == "tasks"
                 else "update_task", note=result)
        self._resume_after(card, result, out)
        card = cs.get(self.conn, card["id"])
        if card.get("message_id"):
            await self._update(out, card["message_id"], card_activity(self.view(card)))
        return "card", self.plan_view(card)

    def _resume_after(self, card: dict, result: str, out) -> None:
        from max.agent.intake import Incoming
        from max.agent.service import with_result
        run_id = card["run_id"]
        saved = rs.paused(self.conn, run_id)
        if not saved:
            return
        resume = with_result(saved, saved.get("waiting_call") or card["data"].get("call_id", ""), result)
        inc = Incoming(**rs.incoming(self.conn, run_id))
        out = self._run_out(card, out, inc)                   # a lead may have clicked in their own chat with Max
        self._start(self._locked(inc.conversation_id, self._run(run_id, inc, out, saved.get("test", False),
                                                                resume=resume, card=None)), run_id)
