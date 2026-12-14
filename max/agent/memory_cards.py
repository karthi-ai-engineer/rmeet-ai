"""
Max's memory around a run (Step 7; 06-memory.md, 09-cards.md Part 5), framework-free. Part of Answers
(max/agent/service.py), kept apart so the run loop stays short:

- before the model starts: this conversation's summary (each line cited), work facts about the people talking here
  (only what everyone here may see NOW) and the lessons people gave;
- after the answer: the thread is remembered from now on; "what I remember about this conversation" and "what I know
  about you" cards;
- 👍/👎 with Max's own form: a 👎 with a reason and "do this differently next time" becomes a lesson proposal, decided
  on a card in a 1:1 chat with Max (the reason is private: never posted in a shared place).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from max.agent import tools
from max.memory import lessons as lessons_mod
from max.store import cards as cs
from max.store import knowledge as kn
from max.store import memory as mem
from max.store import runs as rs
from max.teams import cards as cardjson
from max.teams.answer import card_activity, plain_activity

log = logging.getLogger("max.agent")

MY_MEMORY_SENT_TEXT = "I sent you what I know about you in our 1:1 chat: you can correct or delete it there."
LESSON_USED_TEXT = "Thanks for your feedback: {who} accepted it as a lesson I now follow here: \"{text}\""


class MemoryCards:
    """Mixed into Answers: uses its conn, knowledge, limits, llm, memory, facts, tasks, out_to, open_personal, _post,
    _update and view()."""

    # ---------------------------------------------------------------- before the model starts

    async def _load_memory(self, run_id: str, situation, run, inc) -> list[dict]:
        """What Max remembers here, as cited sources: the summary of this conversation, the people talking here, and
        the most relevant lessons (returned). Step 12b: someone in the call who isn't in the chat (late_joiner): no
        summary and no people facts (as for anyone added to a chat without its history)."""
        lines = [] if situation.late_joiner else tools.memory_lines(run)
        situation.summary = "\n".join(lines)
        if situation.summary:
            run.evidence.append(situation.summary)
        if self.facts is not None and not situation.late_joiner:
            people = list(dict.fromkeys([inc.asker_id] + situation.speakers)) if situation.shared else [inc.asker_id]
            situation.people = await self.facts.people_card(run, people, situation.audience,
                                                            self.limits.get().memory.people_card_size,
                                                            live=lambda keys: tools.live_check(run, keys))
            if situation.people:
                run.evidence.append(situation.people)
        scope = lessons_mod.scope_of(self.conn, situation.place_key)
        chosen = lessons_mod.pick(self.conn, [scope], inc.text, self.limits.get().memory.lessons_per_run) \
            if scope else []
        if chosen:
            rs.set_lessons(self.conn, run_id, [x["id"] for x in chosen])
        return chosen

    # ---------------------------------------------------------------- after the answer

    async def _remember(self, job) -> None:
        """Max answered here, so this thread / chat is remembered from now on. A long conversation with no summary yet
        gets one in the background. After show_memory: its card."""
        if job.test or job.situation is None:
            return
        if job.run is not None and job.run.showed_memory == "me":       # people facts: needs no thread memory
            await self._my_memory_card(job)
        key = job.situation.memory_key
        if self.memory is None or key is None:
            return
        self.memory.activate(job.situation.place_key, job.situation.root)
        t = mem.thread(self.conn, key)
        if t is not None and not t["items"] and not t["seen"] and \
                len(self.memory.messages(key)) > self.limits.get().agent.conversation_messages:
            task = asyncio.create_task(self.memory.update(key, force=True))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
        if job.run is not None and job.run.showed_memory == "this thread" and t is not None:
            await self._memory_card(job, key)

    def _my_facts(self, person: str, audience) -> list[dict]:
        """A person's facts as the "what I know about you" card shows them: only what everyone there may see, the
        newest first."""
        found = self.facts.usable(audience, person) if self.facts is not None else []
        found.sort(key=lambda f: f["sources"][-1]["said_at"], reverse=True)
        out = []
        for f in found:
            src = f["sources"][-1]
            place = kn.place(self.conn, src["place_key"]) if src["place_key"] else None
            out.append({"id": f["id"], "value": f["value"], "as_of": f"as of {src['said_at'][:10]}",
                        "source": f"from {src['said_by_name']}" + (f" in {place['name']}" if place else "")})
        return out

    def known_service_url(self, given: str = "") -> str:
        """Where Teams takes Max's messages when the caller has none (a plan, job or 1:1 chat kept without a Teams
        activity, e.g. a plan made by a route or a chase to someone who never wrote to Max): the given one, else the
        one the app knows (max/app.py sets it in simulator mode), else the latest one a Teams message to Max came with
        (one per tenant region in real Teams). "" = the Teams SDK's default (a guess: real Teams, maybe the wrong
        region). Step 11 fix: chases and the digest went to that default even in the simulator (401)."""
        if given:
            return given
        known = getattr(self, "service_url", "") or ""
        if known:
            return known
        for table in ("runs", "personal_chats"):
            r = self.conn.execute(f"SELECT service_url FROM {table} WHERE service_url != '' ORDER BY rowid DESC "
                                  "LIMIT 1").fetchone()
            if r:
                return r[0]
        return ""

    async def _personal_out(self, person: str, service_url: str = "", bot_id: str = ""):
        """How to post into this person's 1:1 chat with Max: known once they wrote there, else Max opens it himself
        (where he is installed for them) at the Teams service the run came from (Teams gives it with every
        activity; a default service may be the wrong region). (None, None) if neither works, or if the person turned
        off messages from Max in Teams (the blocked list, max/agent/jobs.py): then no proactive message at all."""
        jobs = getattr(self, "jobs", None)
        if jobs is not None and jobs.blocked(person):
            return None, None
        service_url = self.known_service_url(service_url)
        row = mem.personal_chat(self.conn, person)
        if row is None and self.open_personal is not None:
            try:
                conversation = await self.open_personal(person, service_url)
            except Exception as e:
                log.warning("can't open a 1:1 chat with %s: %s", person, e)
                conversation = None
            if conversation:
                mem.remember_personal_chat(self.conn, person, conversation, service_url, bot_id)
                row = mem.personal_chat(self.conn, person)
        if row is None or self.out_to is None:
            return None, None
        there = self.out_to({"service_url": row["service_url"] or service_url, "bot_id": row["bot_id"] or bot_id},
                            row["conversation"])
        return there, row["conversation"]

    async def _my_memory_card(self, job) -> None:
        """"What do you know about me?": only the person sees Correct / Delete. The card is private: asked anywhere
        else, it goes to their 1:1 chat with Max (everything they may see); only when Max can't reach that chat it
        stays here, with only what everyone here may see (nothing, if Max doesn't know who is here)."""
        out, conversation, audience = job.out, job.inc.conversation_id, sorted(job.situation.audience)
        mris = [job.inc.asker_mri] if job.inc.asker_mri else []
        if job.inc.conversation_type != "personal":
            run = rs.get(self.conn, job.run_id) or {}
            private, conv = await self._personal_out(job.inc.asker_id, run.get("service_url") or "",
                                                     run.get("bot_id") or "")
            if private is not None:
                out, conversation, audience = private, conv, [job.inc.asker_id]
        if self.facts is not None and audience:                 # Max's copy of the members, fixed from Teams now
            await self.facts.usable_now(audience, job.inc.asker_id,
                                        lambda keys: tools.live_places(self.knowledge, audience, keys, {}))
        card = cs.new(self.conn, run_id=job.run_id, kind="my_memory", conversation=conversation,
                      allowed=[job.inc.asker_id], allowed_mri=mris,
                      data={"person": job.inc.asker_id, "name": job.inc.asker_name, "audience": audience,
                            "place_key": job.situation.place_key, "note": ""})
        msg = await self._post(out, card_activity(self.view(card)))
        if msg:
            cs.set_message(self.conn, card["id"], msg)
        if out is not job.out:
            await self._post(job.out, plain_activity(MY_MEMORY_SENT_TEXT))

    async def _memory_card(self, job, key: str) -> None:
        """The thread memory card: everyone in the conversation may remove an item (people see and correct)."""
        allowed = sorted(job.situation.audience)
        mris = [job.inc.asker_mri] if job.inc.asker_mri else []
        if job.situation.shared:
            try:
                mris += [m["mri"] for m in await job.out.members() if m.get("aad") in allowed and m.get("mri")]
            except Exception as e:
                log.warning("conversation members unavailable: %s", e)
        card = cs.new(self.conn, run_id=job.run_id, kind="thread_memory", conversation=job.inc.conversation_id,
                      allowed=allowed, allowed_mri=sorted(set(mris))[:cardjson.MAX_REFRESH_USERS],
                      data={"key": key, "removed": []})
        msg = await self._post(job.out, card_activity(self.view(card)))
        if msg:
            cs.set_message(self.conn, card["id"], msg)

    # ---------------------------------------------------------------- the memory cards: how they look, clicks

    def memory_view(self, card: dict, personal: bool, editing: bool) -> dict:
        d, kind, state, cid = card["data"], card["kind"], card["state"], card["id"]
        size = self.limits.get().memory.memory_card_size
        if kind == "thread_memory":           # as it stands now: a deleted / forgotten message took its lines
            alive = self.memory.items(d["key"]) if self.memory is not None else []
            items = [i for i in alive if i.get("state") != "closed"]
            removed = [r["text"] if isinstance(r, dict) else r for r in d.get("removed") or []]
            return cardjson.thread_memory(cid, items, mris=card["allowed_mri"], personal=personal and state == "open",
                                          removed=removed, size=size)
        if kind == "my_memory":
            facts = self._my_facts(d["person"], set(d.get("audience") or []))
            learning = mem.learns_about(self.conn, d["person"])
            return cardjson.my_memory(cid, facts, learning=learning, mris=card["allowed_mri"],
                                      personal=personal and state == "open", note=d.get("note", ""), size=size)
        if state == "done" or d.get("final"):                            # a lesson
            verb = {"active": "accept"}.get(d.get("final"), "reject") if d.get("final") else card["done_verb"]
            by = d.get("final_by") or card["done_name"]
            return cardjson.lesson_decided(d["text"], verb, by, cardjson.hhmm(card["done_at"], self.knowledge.tz))
        return cardjson.new_lesson(cid, text=d["text"], from_name=d["from_name"], reason=d["reason"],
                                   when=d["when"], similar=d.get("similar") or [], deciders=d["deciders"],
                                   mris=card["allowed_mri"], personal=personal and state == "open", editing=editing)

    async def memory_card_action(self, card: dict, verb: str, user: str, user_name: str, inputs: dict, out):
        """Clicks on the memory cards that stay open (the thread memory card, "what I know about you"). None: not
        one of them."""
        if card["kind"] == "my_memory":
            return "card", await self._my_memory_action(card, verb, user, user_name, inputs, out)
        if card["kind"] != "thread_memory":
            return None
        if verb != "remove" or not inputs.get("item"):
            return "message", "That button doesn't do anything here."
        gone = mem.remove_item(self.conn, card["data"]["key"], str(inputs["item"]))
        if gone is None:
            return "card", self.view(card, personal=True)
        removed = card["data"].get("removed", []) + [{"text": gone["text"], "sources": gone.get("sources") or []}]
        cs.set_data(self.conn, card["id"], {**card["data"], "removed": removed})
        card = cs.get(self.conn, card["id"])
        rs.audit(self.conn, card["run_id"], "card", note=f"memory item {gone['id']} removed by {user_name}")
        if card.get("message_id"):
            await self._update(out, card["message_id"], card_activity(self.view(card)))
        return "card", self.view(card, personal=True)

    async def _my_memory_action(self, card: dict, verb: str, user: str, user_name: str, inputs: dict, out) -> dict:
        """Correct / Delete one fact, delete everything, or switch learning on / off. Only the person (checked)."""
        d = dict(card["data"])
        fact_id = int(inputs.get("fact") or 0)
        if verb == "delete" and fact_id and self.facts.delete(fact_id, by=user):
            note = "Deleted. I won't learn it again unless you say it yourself."
        elif verb == "correct" and fact_id:
            value = str(inputs.get(f"value_{fact_id}") or "").strip()
            note = "Corrected." if value and self.facts.correct(fact_id, value, by=user, by_name=user_name) else \
                "Nothing changed (only your own facts, and a new text is needed)."
        elif verb == "delete_all":
            note = f"Deleted everything I knew about you ({self.facts.delete_all(user)} facts)."
        elif verb in ("learn_on", "learn_off"):
            mem.set_learning(self.conn, user, verb == "learn_on")
            note = "I'll learn work facts about you again." if verb == "learn_on" else \
                "I won't learn new facts about you (you can turn it back on here)."
        else:
            return self.view(card, personal=True)
        rs.audit(self.conn, card["run_id"], "card", note=f"memory: {verb} by {user_name}")
        cs.set_data(self.conn, card["id"], {**d, "note": note})
        card = cs.get(self.conn, card["id"])
        if card.get("message_id"):
            await self._update(out, card["message_id"], card_activity(self.view(card)))
        return self.view(card, personal=True)

    # ---------------------------------------------------------------- 👍/👎 and lessons

    async def feedback(self, *, message_id: str, user: str, user_name: str, reaction: str, form: dict,
                       out=None, conversation: str | None = None) -> dict:
        """Teams' 👍/👎 (with Max's own form): saved; it counts once per person for the lessons the answer used; a 👎
        with a reason and "do this differently next time" becomes a lesson proposal (once per person and answer)."""
        run = rs.by_answer(self.conn, message_id, conversation) if message_id else None
        text = " ".join(str(form.get("feedbackText") or "").split())[:2000]
        next_time = str(form.get("next_time", "")).lower() in ("true", "1", "yes", "on")
        first = not rs.feedback_given(self.conn, message_id, user)
        rs.add_feedback(self.conn, message_id=message_id, run_id=run["id"] if run else None, user_id=user,
                        reaction=reaction, text=text)
        if run and first:
            mem.count_outcome(self.conn, rs.lessons_of(self.conn, run["id"]), good=reaction == "like")
        result = {"saved": True, "lesson": None}
        if reaction != "dislike" or not text or not next_time or run is None or self.llm is None:
            return result
        if mem.lesson_of_answer(self.conn, run["id"], user) is not None:
            result["lesson"] = {"state": "already proposed"}
            return result
        sorted_ = await lessons_mod.sort(self.llm, question=run["question"], answer=run["answer"] or "", reason=text,
                                         max_words=self.limits.get().memory.lesson_max_words)
        rs.set_sorted(self.conn, message_id, user, sorted_["kind"])
        result["sorted"] = sorted_["kind"]
        if sorted_["kind"] == "lesson":
            result["lesson"] = await self._propose_lesson(run, sorted_["lesson"], text, user, user_name)
        return result

    async def _lesson_deciders(self, place: dict, user: str) -> list[str]:
        """Who may accept a lesson: the team's owners who are in that channel (a private or shared channel has its own
        members: asked from Teams now); in a group chat another person in it; in the 1:1 chat with Max the person
        themselves. [] if Teams can't say."""
        if place["kind"] == "channel":
            try:
                owners = await self.knowledge.team_owners(place["key"])
                if place.get("private"):
                    members = set(await self.knowledge.live_members(place["key"]))
                    owners = [o for o in owners if o in members]
            except Exception as e:
                log.warning("who decides on a lesson in %s is unknown now: %s", place["name"], e)
                return []
            return owners
        if len(place["members"]) <= 1:
            return [user]
        return [m for m in place["members"] if m != user]

    async def _propose_lesson(self, run: dict, lesson: str, reason: str, user: str, user_name: str) -> dict | None:
        """A proposed lesson, and its card in each decider's 1:1 chat with Max (first decision wins). Every lesson,
        also a team lead's own, goes live only after a click on its final wording."""
        place = kn.place(self.conn, run["place_key"]) if run.get("place_key") else None
        scope = lessons_mod.scope_of(self.conn, run.get("place_key"))
        if place is None or scope is None:
            return None
        lid = mem.add_lesson(self.conn, scope=scope, text=lesson, example=run["question"], reason=reason,
                             proposed_by=user, proposed_by_name=user_name, run_id=run["id"],
                             message_id=run.get("answer_id"))
        cards = await self._lesson_cards(lid, run, place)
        return {"id": lid, "state": "proposed", "card": cards[0] if cards else None, "cards": cards}

    async def _lesson_cards(self, lesson_id: int, run: dict, place: dict) -> list[str]:
        """The New lesson card in each decider's 1:1 chat with Max (never in a shared place: the 👎 reason is
        private). Nobody reachable: it waits (send_waiting_lesson_cards tries again)."""
        lesson = mem.lesson(self.conn, lesson_id)
        deciders = await self._lesson_deciders(place, lesson["proposed_by"])
        if not deciders:
            return []
        names = getattr(self.knowledge, "names", {})
        who = ", ".join(sorted({names.get(d, "") for d in deciders} - {""})) or "the team lead"
        data = {"lesson_id": lesson_id, "text": lesson["text"], "from_name": lesson["proposed_by_name"],
                "reason": lesson["reason"][:300], "when": datetime.now(self.knowledge.tz).strftime("%a %d %b"),
                "similar": [x["text"] for x in lessons_mod.similar(self.conn, lesson["scope"], lesson["text"])],
                "deciders": who}
        cards = []
        for decider in deciders:
            target, conversation = await self._personal_out(decider, run.get("service_url") or "",
                                                            run.get("bot_id") or "")
            if target is None:
                continue
            mris = []
            try:
                mris = [m["mri"] for m in await target.members() if m.get("aad") == decider and m.get("mri")]
            except Exception as e:
                log.warning("conversation members unavailable: %s", e)
            card = cs.new(self.conn, run_id=run["id"], kind="lesson", conversation=conversation, allowed=deciders,
                          allowed_mri=mris, data=data)       # no expiry: it waits for the team lead
            msg = await self._post(target, card_activity(self.view(card)))
            if msg:
                cs.set_message(self.conn, card["id"], msg)
            cards.append(card["id"])
        return cards

    async def send_waiting_lesson_cards(self) -> int:
        """Proposed lessons with no card yet (nobody could be reached, Teams didn't answer): their cards are sent now
        (the nightly job). Returns how many lessons got cards."""
        open_ids = {c["data"].get("lesson_id") for c in cs.open_of_kind(self.conn, "lesson")}
        n = 0
        for lesson in mem.lessons(self.conn, state="proposed"):
            run = rs.get(self.conn, lesson["run_id"]) if lesson["run_id"] else None
            place = kn.place(self.conn, run["place_key"]) if run and run.get("place_key") else None
            if lesson["id"] in open_ids or place is None:
                continue
            try:
                if await self._lesson_cards(lesson["id"], run, place):
                    n += 1
            except Exception:
                log.exception("lesson card for lesson %s", lesson["id"])
        return n

    def _lessons_full(self, card: dict) -> bool:
        """At most [memory] lessons_max_per_team active lessons per team / channel / chat."""
        scope = mem.lesson(self.conn, card["data"]["lesson_id"])["scope"]
        return len(mem.lessons(self.conn, scope)) >= self.limits.get().memory.lessons_max_per_team

    async def _decide_lesson(self, card: dict, verb: str, user: str, user_name: str, inputs: dict) -> None:
        """Accept (with the decider's edit, if any) or reject. The click was already claimed: first click wins. If
        another decider's card was faster, this card shows what really happened. The same lesson's other cards close
        too; after Accept the person who gave the feedback is told."""
        d = card["data"]
        if verb == "accept":
            text = " ".join(str(inputs.get("text") or d["text"]).split())[:300]
            decided = mem.decide_lesson(self.conn, d["lesson_id"], state="active", by=user, text=text)
        else:
            decided = mem.decide_lesson(self.conn, d["lesson_id"], state="rejected", by=user)
        lesson = mem.lesson(self.conn, d["lesson_id"])
        if not decided:
            names = getattr(self.knowledge, "names", {})
            cs.set_data(self.conn, card["id"], {**d, "final": (lesson or {}).get("state", "removed"),
                                                "final_by": names.get((lesson or {}).get("decided_by"), "") or
                                                "another team lead", "text": (lesson or {}).get("text", d["text"])})
            return
        cs.set_data(self.conn, card["id"], {**d, "text": lesson["text"]})
        for o in cs.open_of_kind(self.conn, "lesson"):
            if o["id"] == card["id"] or o["data"].get("lesson_id") != d["lesson_id"]:
                continue
            cs.set_data(self.conn, o["id"], {**o["data"], "text": lesson["text"]})
            cs.close(self.conn, o["id"], verb=verb, by=user, by_name=user_name)
            row = mem.personal_chat_by_conversation(self.conn, o["conversation"])
            if o.get("message_id") and row is not None and self.out_to is not None:
                there = self.out_to({"service_url": row["service_url"], "bot_id": row["bot_id"]}, o["conversation"])
                await self._update(there, o["message_id"], card_activity(self.view(cs.get(self.conn, o["id"]))))
        if verb == "accept" and lesson["proposed_by"] != user:
            run = rs.get(self.conn, lesson["run_id"]) if lesson.get("run_id") else None
            out, _ = await self._personal_out(lesson["proposed_by"], (run or {}).get("service_url") or "",
                                              (run or {}).get("bot_id") or "")
            if out is not None:
                await self._post(out, plain_activity(LESSON_USED_TEXT.format(who=user_name, text=lesson["text"])))
