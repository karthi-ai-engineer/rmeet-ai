"""
Max's database: one SQLite file (data/max.db). All SQL lives in this package; plain SQL, no ORM.

Groups (docs/decisions.md section 4):
  Raw      exact data as received from Teams/Graph, only ever added to   (raw_items)
  Working  clean tables + search, rebuildable from Raw                   (Step 2)
  App      Max's own tasks, approvals, audit                             (later steps)

  conn = connect(path)                       opens and upgrades the schema
  put_raw(conn, kind, item_id, payload)      True if stored, False if it equals the item's latest version
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

# Each entry upgrades the schema by one version: a list of SQL statements.
# Never edit an entry once it is committed: add a new one.
MIGRATIONS: list[list[str]] = [
    # 1: raw layer
    [
        """CREATE TABLE raw_items (
            seq          INTEGER PRIMARY KEY AUTOINCREMENT,   -- arrival order
            kind         TEXT NOT NULL,                       -- message, reply, file, meeting, transcript, ...
            item_id      TEXT NOT NULL,                       -- id given by Microsoft
            content_hash TEXT NOT NULL,                       -- sha256 of payload + deleted flag
            payload      TEXT NOT NULL,                       -- exact JSON as received
            deleted      INTEGER NOT NULL DEFAULT 0,          -- 1 = this version says the item was deleted
            source       TEXT NOT NULL,                       -- graph, bot, sim, ...
            received_at  TEXT NOT NULL                        -- UTC, ISO 8601
        )""",
        "CREATE INDEX raw_items_by_item ON raw_items (kind, item_id, seq)",
    ],
    # 2: working layer for knowledge (Step 4): rebuildable from raw at any time
    [
        """CREATE TABLE places (
            key        TEXT PRIMARY KEY,          -- channel:<team>/<channel> or chat:<chat>
            kind       TEXT NOT NULL,             -- channel | chat
            team_id    TEXT,                      -- channels only
            graph_id   TEXT NOT NULL,             -- channel or chat id as Graph gives it
            name       TEXT NOT NULL,             -- "Product Planning > New models", "New model sync"
            private    INTEGER NOT NULL DEFAULT 0,
            members    TEXT NOT NULL DEFAULT '[]',-- AAD user ids who may see it (privacy filter)
            updated_at TEXT NOT NULL
        )""",
        """CREATE TABLE file_versions (
            item_id   TEXT NOT NULL,              -- Graph driveItem id
            version   TEXT NOT NULL,              -- "1.0", "2.0", ...
            place_key TEXT NOT NULL,
            name      TEXT NOT NULL,
            modified  TEXT NOT NULL,
            by_name   TEXT NOT NULL,
            size      INTEGER NOT NULL,
            path      TEXT NOT NULL,              -- the original file, kept (data/files/...)
            current   INTEGER NOT NULL DEFAULT 0, -- 1 = the version people see now
            PRIMARY KEY (item_id, version)
        )""",
        """CREATE TABLE extractions (             -- text taken out of a file version (OCR / AI vision are paid once)
            item_id   TEXT NOT NULL,
            version   TEXT NOT NULL,
            method    TEXT NOT NULL,              -- which reader made it (re-read when a better one comes)
            quality   TEXT NOT NULL,              -- ok | partly_ocr | retry | failed
            note      TEXT NOT NULL DEFAULT '',
            sections  TEXT NOT NULL,              -- JSON: [{title, where, text}]
            made_at   TEXT NOT NULL,
            PRIMARY KEY (item_id, version)
        )""",
        """CREATE TABLE pieces (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            item_key  TEXT NOT NULL,              -- thread:<id> | chat:<id>#<n> | file:<item_id>
            place_key TEXT NOT NULL,              -- who may see it = the members of this place
            source    TEXT NOT NULL,              -- thread | chat | file
            title     TEXT NOT NULL,              -- the label on top: "Parts prices.xlsx > Memory > rows 1-3"
            location  TEXT NOT NULL,              -- JSON: where exactly (message ids, file + sheet/slide/page)
            text      TEXT NOT NULL,
            search_text TEXT NOT NULL,            -- what keyword search sees: text with numbers written one way (16900)
            author    TEXT NOT NULL DEFAULT '',
            modified  TEXT NOT NULL,
            tokens    INTEGER NOT NULL
        )""",
        "CREATE INDEX pieces_by_item ON pieces (item_key)",
        "CREATE INDEX pieces_by_place ON pieces (place_key)",
        """CREATE VIRTUAL TABLE pieces_fts USING fts5(title, search_text, content='pieces', content_rowid='id',
            tokenize='unicode61 remove_diacritics 2')""",
        """CREATE TRIGGER pieces_ai AFTER INSERT ON pieces BEGIN
            INSERT INTO pieces_fts (rowid, title, search_text) VALUES (new.id, new.title, new.search_text); END""",
        """CREATE TRIGGER pieces_ad AFTER DELETE ON pieces BEGIN
            INSERT INTO pieces_fts (pieces_fts, rowid, title, search_text)
            VALUES ('delete', old.id, old.title, old.search_text); END""",
        """CREATE TABLE piece_vectors (
            piece_id INTEGER PRIMARY KEY REFERENCES pieces(id) ON DELETE CASCADE,
            model    TEXT NOT NULL,
            vector   BLOB NOT NULL                -- float32 values
        )""",
    ],
    # 3: staying up to date (Step 4b): every change note is saved the moment it arrives, then worked off
    [
        """CREATE TABLE inbox (
            seq          INTEGER PRIMARY KEY AUTOINCREMENT,
            received_at  TEXT NOT NULL,
            change_type  TEXT NOT NULL,           -- created | updated | deleted | missed (lifecycle) | ...
            resource     TEXT NOT NULL,           -- teams('..')/channels('..')/messages('..') or chats('..')/...
            item_id      TEXT,                    -- the message id in the note
            done_at      TEXT,                    -- when the worker finished it (NULL = to do)
            error        TEXT
        )""",
        "CREATE INDEX inbox_todo ON inbox (done_at, seq)",
    ],
    # 4: a note that keeps failing is tried a few times, then left to the next catch-up (never blocks the others)
    [
        "ALTER TABLE inbox ADD COLUMN tries INTEGER NOT NULL DEFAULT 0",
    ],
    # 5: answering (Step 5): every run of the agent, every step it took (audit), and 👍/👎 on answers
    [
        """CREATE TABLE runs (
            id           TEXT PRIMARY KEY,
            conversation TEXT NOT NULL,           -- the Teams conversation id (a channel thread, a chat)
            place_key    TEXT,                    -- Max's knowledge place for it (NULL if not read yet)
            asker        TEXT NOT NULL,           -- AAD id of the person who asked
            asker_name   TEXT NOT NULL DEFAULT '',
            audience     TEXT NOT NULL,           -- JSON: AAD ids of everyone who will see the answer
            message_id   TEXT NOT NULL,           -- the question's message id
            thread_root  TEXT,                    -- channels: the thread the answer goes into
            service_url  TEXT NOT NULL DEFAULT '',-- where Teams wants Max's messages for this conversation
            bot_id       TEXT NOT NULL DEFAULT '',-- Max's own id in this conversation
            question     TEXT NOT NULL,
            task_type    TEXT NOT NULL,
            state        TEXT NOT NULL,           -- queued | running | done | failed | stopped
            status       TEXT,                    -- answered | partial | not_found | conflict (when done)
            answer       TEXT,
            answer_id    TEXT,                    -- the posted answer's message id
            sources      TEXT,                    -- JSON: the numbered sources of the answer
            steps        INTEGER NOT NULL DEFAULT 0,
            cost_usd     REAL NOT NULL DEFAULT 0,
            error        TEXT,
            created_at   TEXT NOT NULL,
            started_at   TEXT,
            ended_at     TEXT
        )""",
        "CREATE INDEX runs_by_state ON runs (state, created_at)",
        "CREATE UNIQUE INDEX runs_by_question ON runs (conversation, message_id)",
        """CREATE TABLE audit (
            seq       INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id    TEXT NOT NULL,
            at        TEXT NOT NULL,
            node      TEXT NOT NULL,              -- intake | think | tool | check | reply | end
            tool      TEXT,
            input     TEXT,                       -- JSON (tools: the arguments)
            size      INTEGER,                    -- result size in characters
            ms        INTEGER,
            note      TEXT
        )""",
        "CREATE INDEX audit_by_run ON audit (run_id, seq)",
        """CREATE TABLE feedback (
            seq        INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT NOT NULL,             -- the answer it is about
            run_id     TEXT,
            user_id    TEXT NOT NULL,
            reaction   TEXT NOT NULL,             -- like | dislike
            text       TEXT NOT NULL DEFAULT '',
            at         TEXT NOT NULL
        )""",
    ],
    # 6: cards that work (Step 6): every card with buttons, who may press them, first click wins; paused runs
    [
        """CREATE TABLE cards (
            id          TEXT PRIMARY KEY,
            run_id      TEXT,
            kind        TEXT NOT NULL,            -- working | continue | approval
            state       TEXT NOT NULL,            -- open | done | expired
            message_id  TEXT,                     -- the Teams message that shows it
            conversation TEXT NOT NULL,
            allowed     TEXT NOT NULL DEFAULT '[]', -- JSON: AAD ids who may press the buttons
            allowed_mri TEXT NOT NULL DEFAULT '[]', -- JSON: their Teams ids (29:...), for the card's per-person view
            data        TEXT NOT NULL DEFAULT '{}', -- JSON: what the card shows
            expires_at  TEXT,
            done_by     TEXT,
            done_name   TEXT,
            done_verb   TEXT,
            done_at     TEXT,
            created_at  TEXT NOT NULL
        )""",
        "CREATE INDEX cards_open ON cards (state, expires_at)",
        "ALTER TABLE runs ADD COLUMN incoming TEXT",       # JSON: the question as Max got it (to continue later)
        "ALTER TABLE runs ADD COLUMN paused TEXT",         # JSON: the conversation with the model so far
    ],
    # 7: thread memory (Step 7a): a rolling summary per thread / chat where Max is active (06-memory.md Part 2)
    [
        """CREATE TABLE thread_memory (
            key          TEXT PRIMARY KEY,          -- <place key>#<thread root> (a channel thread) | <place key> (a chat)
            place_key    TEXT NOT NULL,
            items        TEXT NOT NULL DEFAULT '[]',-- JSON: [{id, section, text, sources: [message ids], state, at}]
            seen         TEXT NOT NULL DEFAULT '[]',-- JSON: message ids already summarised
            removed      TEXT NOT NULL DEFAULT '[]',-- JSON: message ids people removed from it (never used again)
            updates      INTEGER NOT NULL DEFAULT 0,-- incremental updates since the last full rebuild
            drift        INTEGER NOT NULL DEFAULT 0,-- items the last rebuild dropped that still had sources (a quality signal)
            active_since TEXT NOT NULL,
            updated_at   TEXT
        )""",
    ],
    # 8: people facts, lessons, forgetting (Step 7b; 06-memory.md Parts 3-5 + the changes agreed 1 Dec 2026)
    [
        """CREATE TABLE facts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            person      TEXT NOT NULL,              -- AAD id of who it is about
            person_name TEXT NOT NULL DEFAULT '',
            kind        TEXT NOT NULL,              -- handles | owns | expertise | preference | commitment
            subject     TEXT NOT NULL,              -- what about ("GPU suppliers", "summaries")
            value       TEXT NOT NULL,              -- the fact in one line ("handles the GPU suppliers")
            fact_key    TEXT NOT NULL,              -- person|kind|subject, normalised (deletion markers use it)
            confidence  TEXT NOT NULL,              -- high | medium | low (set by code)
            one_off     INTEGER NOT NULL DEFAULT 0, -- a commitment with a date: forgotten after a while
            status      TEXT NOT NULL,              -- active | closed | deleted
            valid_from  TEXT NOT NULL,              -- true in the world from (the first source's time)
            valid_until TEXT,                       -- ... until (a change closed it)
            recorded_at TEXT NOT NULL,              -- when Max learned it
            retired_at  TEXT,                       -- when Max closed or deleted it
            closed_by   INTEGER                     -- the fact that replaced it
        )""",
        "CREATE INDEX facts_by_person ON facts (person, status)",
        """CREATE TABLE fact_sources (
            fact_id     INTEGER NOT NULL REFERENCES facts(id) ON DELETE CASCADE,
            message_key TEXT NOT NULL,              -- <place key>#<message id> (a raw message), or correction:<...>
            place_key   TEXT NOT NULL,              -- where it was said (who may see it = its members)
            quote       TEXT NOT NULL,              -- the words, as said
            said_by     TEXT NOT NULL,              -- AAD id (set by code from the message, never by the AI)
            said_by_name TEXT NOT NULL DEFAULT '',
            said_at     TEXT NOT NULL,
            PRIMARY KEY (fact_id, message_key)
        )""",
        """CREATE TABLE forget_markers (
            kind   TEXT NOT NULL,                   -- message (a message key) | fact (a fact key, never the value)
            value  TEXT NOT NULL,
            person TEXT NOT NULL DEFAULT '',        -- whose fact (fact markers): only they may bring it back
            at     TEXT NOT NULL,
            PRIMARY KEY (kind, value)
        )""",
        """CREATE TABLE memory_switch (
            person TEXT PRIMARY KEY,                -- "learn facts about me": on by default (Karthi, 1 Dec 2026)
            learn  INTEGER NOT NULL,
            at     TEXT NOT NULL
        )""",
        """CREATE TABLE lessons (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            scope       TEXT NOT NULL,              -- team:<team id> | place:<place key> (a 1:1 or group chat)
            task_type   TEXT NOT NULL DEFAULT 'answer',
            text        TEXT NOT NULL,              -- "When <situation>, <do X> (because <reason>)"
            example     TEXT NOT NULL DEFAULT '',   -- the question it came from (matching + its regression test)
            reason      TEXT NOT NULL DEFAULT '',   -- the person's words
            state       TEXT NOT NULL,              -- proposed | active | rejected | removed
            proposed_by TEXT NOT NULL,
            proposed_by_name TEXT NOT NULL DEFAULT '',
            decided_by  TEXT,
            run_id      TEXT,
            message_id  TEXT,                       -- the answer the 👎 was on
            good        INTEGER NOT NULL DEFAULT 0, -- answers that used it and got 👍 / 👎
            bad         INTEGER NOT NULL DEFAULT 0,
            created_at  TEXT NOT NULL,
            decided_at  TEXT
        )""",
        "ALTER TABLE runs ADD COLUMN lessons TEXT",       # JSON: ids of the lessons the run was given
        "ALTER TABLE feedback ADD COLUMN sorted TEXT",     # lesson | fact | source_wrong | one_off (the AI's sort)
        """CREATE TABLE people_left (
            person    TEXT PRIMARY KEY,                -- left every place Max knows them from
            name      TEXT NOT NULL DEFAULT '',
            left_at   TEXT NOT NULL,
            purged_at TEXT                             -- their personal memory was deleted
        )""",
        """CREATE TABLE memory_state (
            key   TEXT PRIMARY KEY,                 -- e.g. learned:<place key> = the newest message time read
            value TEXT NOT NULL
        )""",
    ],
    # 9: Step 7 review fixes (1 Dec 2026)
    [
        # the fact as worded from THIS source: a place only ever sees wording from a source it may see
        "ALTER TABLE fact_sources ADD COLUMN value TEXT NOT NULL DEFAULT ''",
        # thread memory item ids are never reused (a card button names an id; a rebuild or removal must not reuse it)
        "ALTER TABLE thread_memory ADD COLUMN next_item INTEGER NOT NULL DEFAULT 1",
        """CREATE TABLE personal_chats (
            person       TEXT PRIMARY KEY,          -- AAD id
            conversation TEXT NOT NULL,             -- their 1:1 chat with Max (private cards go here)
            service_url  TEXT NOT NULL DEFAULT '',
            bot_id       TEXT NOT NULL DEFAULT '',
            at           TEXT NOT NULL
        )""",
    ],
    # 10: Step 7 final review
    [
        # the fact's subject as worded from THIS source (like value): a place never sees another place's wording
        "ALTER TABLE fact_sources ADD COLUMN subject TEXT NOT NULL DEFAULT ''",
    ],
    # Step 8 lane A: jobs (reminders now; the chase sweep and the weekly digest plug in as system jobs)
    [
        """CREATE TABLE jobs (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            kind         TEXT NOT NULL,              -- reminder | a system job (chase_sweep, digest, ...)
            owner        TEXT NOT NULL DEFAULT '',   -- AAD id of who set it ('' = Max's own system job)
            owner_name   TEXT NOT NULL DEFAULT '',
            person       TEXT NOT NULL DEFAULT '',   -- a private reminder: to this person (AAD id), in their 1:1 chat
            person_name  TEXT NOT NULL DEFAULT '',
            conversation TEXT NOT NULL DEFAULT '',   -- ... else: into this conversation
            service_url  TEXT NOT NULL DEFAULT '',
            bot_id       TEXT NOT NULL DEFAULT '',
            place_name   TEXT NOT NULL DEFAULT '',   -- where it goes, for the read-back and the list
            text         TEXT NOT NULL DEFAULT '',
            data         TEXT NOT NULL DEFAULT '{}', -- JSON: what a system job needs
            due_at       TEXT NOT NULL,              -- UTC, 'Z': the next time it runs
            tz           TEXT NOT NULL,              -- the time zone its repeats are worked out in
            repeat       TEXT NOT NULL DEFAULT '',   -- JSON {freq, interval, days, at, until} or '' (once)
            status       TEXT NOT NULL DEFAULT 'pending',  -- pending | running | done | cancelled | paused
            lease_until  TEXT,
            fails        INTEGER NOT NULL DEFAULT 0,
            last_error   TEXT NOT NULL DEFAULT '',
            created_at   TEXT NOT NULL,
            updated_at   TEXT NOT NULL
        )""",
        "CREATE INDEX jobs_due ON jobs (status, due_at)",
        """CREATE TABLE job_runs (
            key        TEXT PRIMARY KEY,                -- job:<id>:<due time> ("done once": never sent twice)
            job_id     INTEGER NOT NULL,
            due_at     TEXT NOT NULL,
            sent_at    TEXT NOT NULL,
            message_id TEXT NOT NULL DEFAULT '',
            note       TEXT NOT NULL DEFAULT ''
        )""",
        """CREATE TABLE private_sent (
            person TEXT NOT NULL,                       -- private messages Max started himself (the daily limit)
            day    TEXT NOT NULL,                       -- team-time day, YYYY-MM-DD
            kind   TEXT NOT NULL,
            at     TEXT NOT NULL
        )""",
        "CREATE INDEX private_sent_day ON private_sent (person, day)",
        """CREATE TABLE blocked_people (
            person TEXT PRIMARY KEY,                    -- Teams said Max may not write to them (403): no proactive
            why    TEXT NOT NULL,                       -- messages any more (blocked | not_installed)
            at     TEXT NOT NULL
        )""",
    ],
    # Step 8 lane C: the notepad (a long task's checklist + notes), kept with the run: it survives pause, Continue
    # and restarts, and the final one stays in the run record (deleted with the run after run_cards_days)
    [
        "ALTER TABLE runs ADD COLUMN checklist TEXT",     # JSON: {"steps": [...], "notes": [...], "changed": "..."}
    ],
    # Step 8 lane B: the decisions log, plans and tasks, per-item clicks on cards that stay open (03 A-3, P-1..P-3)
    [
        """CREATE TABLE decisions (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            place_key    TEXT NOT NULL,              -- where it was decided: who may see it = that place's members
            thread_root  TEXT,                       -- a channel thread's first message (its summary is corrected)
            topic        TEXT NOT NULL,
            what         TEXT NOT NULL,
            quote        TEXT NOT NULL,              -- the words, as said
            message_id   TEXT NOT NULL,              -- the message it was said in (set by code)
            decided_by   TEXT NOT NULL,              -- AAD id of who said it (set by code from the message, never the AI)
            decided_by_name TEXT NOT NULL DEFAULT '',
            decided_at   TEXT NOT NULL,              -- the message's time
            logged_by    TEXT NOT NULL,
            logged_by_name TEXT NOT NULL DEFAULT '',
            state        TEXT NOT NULL,              -- active | replaced
            replaces     INTEGER,                    -- the decision this one replaced (both kept)
            replaced_by  INTEGER,
            created_at   TEXT NOT NULL
        )""",
        "CREATE INDEX decisions_by_place ON decisions (place_key, state)",
        """CREATE TABLE plans (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            title        TEXT NOT NULL,
            place_key    TEXT NOT NULL,              -- the plan's place: who may see it = its members
            conversation TEXT NOT NULL,              -- where its living card is
            owner        TEXT NOT NULL,              -- the person who asked and approved (AAD id)
            owner_name   TEXT NOT NULL DEFAULT '',
            card_id      TEXT,                       -- the one live plan card
            version      INTEGER NOT NULL DEFAULT 0,
            last_change  TEXT NOT NULL DEFAULT '',   -- "Praga: Price list done" (the card's footer)
            service_url  TEXT NOT NULL DEFAULT '',
            bot_id       TEXT NOT NULL DEFAULT '',
            created_at   TEXT NOT NULL,
            updated_at   TEXT NOT NULL
        )""",
        """CREATE TABLE tasks (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id      INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
            title        TEXT NOT NULL,
            owner        TEXT NOT NULL DEFAULT '',   -- AAD id; '' = owner needed
            owner_name   TEXT NOT NULL DEFAULT '',
            due          TEXT,                       -- YYYY-MM-DD, or NULL: no date was given (never guessed)
            status       TEXT NOT NULL,              -- open | done | blocked
            note         TEXT NOT NULL DEFAULT '',   -- the Blocked reason
            confirmed    INTEGER NOT NULL DEFAULT 0, -- the owner said OK (or the approver / they offered it / silence)
            confirm_by   TEXT,                       -- no answer by then counts as OK
            offered      INTEGER NOT NULL DEFAULT 0, -- the owner offered it in their own words
            source_message TEXT NOT NULL DEFAULT '',
            source_quote TEXT NOT NULL DEFAULT '',
            rev          INTEGER NOT NULL DEFAULT 0, -- grows with every change (a click on an older view is refused)
            created_at   TEXT NOT NULL,
            updated_at   TEXT NOT NULL
        )""",
        "CREATE INDEX tasks_by_plan ON tasks (plan_id)",
        """CREATE TABLE card_clicks (
            card_id  TEXT NOT NULL,
            click    TEXT NOT NULL,                  -- task + verb + task rev: each item click happens once
            by       TEXT NOT NULL,
            at       TEXT NOT NULL,
            PRIMARY KEY (card_id, click)
        )""",
    ],
    # Step 8 round 2: chases (each task + stage + due date once; waiting over a limit) and "Stop these"
    [
        """CREATE TABLE chases (
            task_id    INTEGER NOT NULL,
            stage      TEXT NOT NULL,                -- before | after | owner_note
            due        TEXT NOT NULL,                -- the due date it was for (a new date starts a new round)
            person     TEXT NOT NULL,                -- who it goes to (the owner; the plan owner for owner_note)
            state      TEXT NOT NULL,                -- waiting (over a limit: the next working day) | sent | skipped
            day        TEXT NOT NULL,                -- team-time day of the last change, YYYY-MM-DD
            at         TEXT NOT NULL,
            message_id TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (task_id, stage, due)
        )""",
        """CREATE TABLE stopped_messages (
            person TEXT NOT NULL,                       -- "Stop these": this kind of Max's own private messages is off
            kind   TEXT NOT NULL,                       -- chases | plan_notes
            at     TEXT NOT NULL,
            PRIMARY KEY (person, kind)
        )""",
    ],
    # Step 9c: emails sent in the asker's name (max/store/mail.py): the daily limits and the "done once" key.
    # No email text is kept, only a hash of the body.
    [
        """CREATE TABLE sent_mail (
            key        TEXT PRIMARY KEY,             -- the done-once key (also the email's X-Max-Id header)
            run_id     TEXT,
            card_id    TEXT,
            asker      TEXT NOT NULL,                -- AAD id: the email went out in their name
            asker_name TEXT NOT NULL DEFAULT '',
            to_addrs   TEXT NOT NULL,                -- JSON lists of addresses
            cc_addrs   TEXT NOT NULL DEFAULT '[]',
            subject    TEXT NOT NULL,
            body_hash  TEXT NOT NULL,
            reply_to   TEXT,                         -- a reply: the message id in the asker's mailbox
            state      TEXT NOT NULL,                -- sending | sent | failed | unclear
            error      TEXT NOT NULL DEFAULT '',
            day        TEXT NOT NULL,                -- team-time day, YYYY-MM-DD (the per-day limits)
            at         TEXT NOT NULL
        )""",
        "CREATE INDEX sent_mail_day ON sent_mail (day, asker)",
    ],
    # Step 9d: meetings Max booked, moved or cancelled for a person (after their own click), each done once
    [
        """CREATE TABLE meeting_actions (
            key        TEXT PRIMARY KEY,             -- the done-once key (a booking's Graph transactionId)
            run_id     TEXT,
            card_id    TEXT NOT NULL DEFAULT '',
            asker      TEXT NOT NULL,                -- AAD id: the organizer, in whose name it was done
            kind       TEXT NOT NULL,                -- book | move | cancel
            event_id   TEXT NOT NULL DEFAULT '',     -- the asker's copy of the meeting
            start_at   TEXT,                         -- the (new) time, UTC
            end_at     TEXT,
            state      TEXT NOT NULL,                -- doing (sent to Outlook, no answer yet) | done | failed
            note       TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""",
    ],
    # Step 9e: the team's meetings (Max reads the calendars), the meeting briefs (done once) and the series opt-outs
    [
        """CREATE TABLE meetings (
            key        TEXT PRIMARY KEY,             -- iCalUId (an occurrence of a series: iCalUId/start)
            ical_uid   TEXT NOT NULL,
            owner      TEXT NOT NULL,                -- AAD id of whose calendar copy Max keeps (the organizer's)
            copy_id    TEXT NOT NULL,                -- that copy: GET /users/{owner}/events/{copy_id}
            subject    TEXT NOT NULL DEFAULT '',     -- private events: '' (only the busy time is kept)
            body       TEXT NOT NULL DEFAULT '',     -- the invite as plain text, without Teams' join block
            organizer  TEXT NOT NULL DEFAULT '',     -- mail address
            people     TEXT NOT NULL DEFAULT '[]',   -- JSON [{address, name, aad, kind, response}], organizer first
            start_at   TEXT NOT NULL,                -- UTC
            end_at     TEXT NOT NULL,
            online     INTEGER NOT NULL DEFAULT 0,
            join_url   TEXT NOT NULL DEFAULT '',
            chat_id    TEXT NOT NULL DEFAULT '',     -- the meeting chat (where the brief goes)
            cancelled  INTEGER NOT NULL DEFAULT 0,
            sensitivity TEXT NOT NULL DEFAULT 'normal',
            show_as    TEXT NOT NULL DEFAULT 'busy',
            all_day    INTEGER NOT NULL DEFAULT 0,
            series     TEXT NOT NULL DEFAULT '',     -- seriesMasterId, as the owner's copy says
            modified   TEXT NOT NULL DEFAULT '',
            raw        TEXT NOT NULL DEFAULT '{}',   -- the Graph event without its body (private: busy fields only)
            deleted    INTEGER NOT NULL DEFAULT 0,   -- gone from the calendar (deleted, or the organizer cancelled it)
            updated_at TEXT NOT NULL
        )""",
        "CREATE INDEX meetings_by_start ON meetings (start_at)",
        """CREATE TABLE briefs (
            key        TEXT PRIMARY KEY,             -- the "done once" key: brief:<iCalUId>:<start>
            meeting    TEXT NOT NULL,
            chat_id    TEXT NOT NULL DEFAULT '',
            start_at   TEXT NOT NULL,
            end_at     TEXT NOT NULL,
            state      TEXT NOT NULL,                -- posting | posted | ended | skipped
            reason     TEXT NOT NULL DEFAULT '',
            card_id    TEXT,
            message_id TEXT,
            label      TEXT NOT NULL DEFAULT '',     -- the countdown the card shows now
            edited_at  TEXT,                         -- the last countdown edit (at most one a minute)
            at         TEXT NOT NULL
        )""",
        """CREATE TABLE brief_optouts (
            series  TEXT PRIMARY KEY,                -- "No briefs for this series" (the organizer pressed it)
            by      TEXT NOT NULL,
            by_name TEXT NOT NULL DEFAULT '',
            at      TEXT NOT NULL
        )""",
    ],
    # Step 10: the setup page (places on/off and their history, the change log) and removing a decision
    [
        """CREATE TABLE place_settings (
            place_key    TEXT PRIMARY KEY,           -- a channel or group chat (places.key)
            reading_on   INTEGER NOT NULL DEFAULT 1, -- 0 = Max doesn't read it and has forgotten what he read there
            history_days INTEGER,                    -- NULL = the default ([knowledge] history_window_days)
            pending      TEXT NOT NULL DEFAULT '',   -- work still to do after a save: read | forget | trim (resumed
                                                     -- after a restart)
            changed_by   TEXT NOT NULL DEFAULT '',
            changed_by_name TEXT NOT NULL DEFAULT '',
            changed_at   TEXT NOT NULL
        )""",
        """CREATE TABLE setup_changes (
            seq       INTEGER PRIMARY KEY AUTOINCREMENT,  -- also the setup page's version (changed meanwhile?)
            at        TEXT NOT NULL,
            by        TEXT NOT NULL,                     -- AAD id
            by_name   TEXT NOT NULL DEFAULT '',
            screen    TEXT NOT NULL,                     -- places | approvals | time | limits | style
            field     TEXT NOT NULL,                     -- the setting (time.work_start) or reading / history
            what      TEXT NOT NULL,                     -- how the page names it ("Working hours start")
            place_key TEXT,                              -- places: which one (only shown to who may see it)
            old       TEXT NOT NULL DEFAULT '',
            new       TEXT NOT NULL DEFAULT ''
        )""",
        "ALTER TABLE decisions ADD COLUMN removed_by TEXT",      # state 'removed': kept for audit, never shown
        "ALTER TABLE decisions ADD COLUMN removed_by_name TEXT",
        "ALTER TABLE decisions ADD COLUMN removed_at TEXT",
        "ALTER TABLE decisions ADD COLUMN removed_why TEXT",     # asked | message deleted | forgotten
        "ALTER TABLE places ADD COLUMN chat_type TEXT NOT NULL DEFAULT ''",   # group | meeting | oneOnOne (chats)
    ],
    # Step 11: when a task was done (the digest's "done this week"; any later change to it kept the old date wrong)
    [
        "ALTER TABLE tasks ADD COLUMN done_at TEXT",              # set when it turns done, cleared when reopened
        "UPDATE tasks SET done_at = updated_at WHERE status = 'done'",
    ],
    # Step 11: people added to a group chat later WITHOUT the chat history (Graph's visibleHistoryStartDateTime)
    [
        # JSON {AAD id: UTC time}: only members who see the history from a later moment (everyone else: all of it)
        "ALTER TABLE places ADD COLUMN member_since TEXT NOT NULL DEFAULT '{}'",
    ],
    # Step 12b: a question asked out loud in a Teams call (after a restart it gets a short chat note)
    [
        "ALTER TABLE runs ADD COLUMN voice INTEGER NOT NULL DEFAULT 0",
    ],
    # Step 13a: a call's transcript kept ([calls] transcript_days, then deleted). Text only, never the audio. Not tied
    # to the calendar's meeting rows (those are purged sooner): who was invited is copied when the call starts.
    [
        """CREATE TABLE calls (
            id          TEXT PRIMARY KEY,            -- Max's own id for this call (a rejoin is a new row)
            meeting_key TEXT NOT NULL,               -- the meeting (its iCal id, else its key)
            chat_id     TEXT NOT NULL DEFAULT '',    -- the meeting chat
            subject     TEXT NOT NULL DEFAULT '',
            started_utc TEXT NOT NULL,
            ended_utc   TEXT,                        -- NULL while the call runs (or Max crashed: closed at start-up)
            invited     TEXT NOT NULL DEFAULT '[]',  -- JSON list of AAD ids invited (copied at start)
            present     TEXT NOT NULL DEFAULT '{}',  -- JSON {user_id: {name, joined_utc, left_utc}}
            paused      INTEGER NOT NULL DEFAULT 0,  -- 1 = paused now (or when it ended)
            pauses      TEXT NOT NULL DEFAULT '[]'   -- JSON [{from_ms, from_utc, to_ms, to_utc, by, by_name}]
        )""",
        "CREATE INDEX calls_by_meeting ON calls (meeting_key, started_utc)",
        "CREATE INDEX calls_by_chat ON calls (chat_id)",
        """CREATE TABLE call_lines (
            call_id  TEXT NOT NULL,
            n        INTEGER NOT NULL,               -- the line's number in the call (start order)
            speaker  INTEGER NOT NULL,
            user_id  TEXT NOT NULL DEFAULT '',
            name     TEXT NOT NULL DEFAULT '',
            start_ms INTEGER NOT NULL,               -- the call's audio clock
            end_ms   INTEGER NOT NULL,
            utc      TEXT NOT NULL,                  -- when it was said (UTC)
            text     TEXT NOT NULL,
            for_max  TEXT,                           -- called | follow_up | NULL
            PRIMARY KEY (call_id, n)
        )""",
        "CREATE INDEX call_lines_by_person ON call_lines (user_id)",
    ],
    # Step 13b: a decision noted in a call ("Max, note that ..."): its own copy of where it was said, so it outlives
    # the transcript. message_id = "call:<calls.id>:<line n>" (never a Teams id).
    [
        "ALTER TABLE decisions ADD COLUMN source TEXT NOT NULL DEFAULT 'chat'",     # chat | call
        "ALTER TABLE decisions ADD COLUMN call_id TEXT",                            # calls.id (the row, not the door's id)
        "ALTER TABLE decisions ADD COLUMN line_n INTEGER",
        "ALTER TABLE decisions ADD COLUMN call_subject TEXT",
    ],
    # Step 14: the summary after the meeting (one per meeting per team day; part 2+ after a late rejoin)
    [
        """CREATE TABLE call_summaries (
            id TEXT PRIMARY KEY,
            meeting_key TEXT NOT NULL,
            team_day TEXT NOT NULL,                  -- YYYY-MM-DD in the team's zone (the first call row's start)
            part INTEGER NOT NULL,
            chat_id TEXT NOT NULL,
            subject TEXT NOT NULL DEFAULT '',
            organizer TEXT NOT NULL DEFAULT '',
            organizer_name TEXT NOT NULL DEFAULT '',
            rows TEXT NOT NULL DEFAULT '[]',         -- JSON list of calls.id
            from_utc TEXT,                           -- part 2+: covers only the lines from here
            state TEXT NOT NULL DEFAULT 'waiting',   -- waiting | making | posted | short | nothing | failed
            due_utc TEXT,                            -- NULL while a call of the meeting is live
            attempts INTEGER NOT NULL DEFAULT 0,
            card_id TEXT,
            short_card_id TEXT,
            plan_id INTEGER,
            made_by_name TEXT NOT NULL DEFAULT '',
            error TEXT NOT NULL DEFAULT '',
            created_utc TEXT NOT NULL,
            updated_utc TEXT NOT NULL,
            UNIQUE (meeting_key, team_day, part)
        )""",
        "CREATE INDEX call_summaries_due ON call_summaries (state, due_utc)",
    ],
]


def schema_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def migrate(conn: sqlite3.Connection) -> int:
    """Bring the schema up to date. Safe to run any number of times, and from several processes at once:
    each step runs inside a write lock and re-checks the version first."""
    target = len(MIGRATIONS)
    while True:
        conn.execute("BEGIN IMMEDIATE")  # write lock: a second process waits here (busy_timeout)
        try:
            current = schema_version(conn)
            if current > target:
                raise RuntimeError(f"database schema v{current} is newer than this code (v{target})")
            if current == target:
                conn.execute("COMMIT")
                return current
            for statement in MIGRATIONS[current]:
                conn.execute(statement)
            conn.execute(f"PRAGMA user_version = {current + 1}")
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")  # a failed step leaves the old version intact
            raise


def connect(path: Path | str) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)  # autocommit; transactions are explicit
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 10000")
    _set_wal(conn)
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)
    return conn


def _set_wal(conn: sqlite3.Connection, tries: int = 100) -> None:
    """Switch to WAL (readers don't block the writer). SQLite skips the busy wait for this one step when
    several programs open a brand-new file at once, so retry briefly ourselves."""
    for attempt in range(tries):
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            return
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) or attempt == tries - 1:
                raise
            time.sleep(0.05)


def content_hash(payload: dict, deleted: bool = False) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{int(deleted)}|{canonical}".encode("utf-8")).hexdigest()


def put_raw(conn: sqlite3.Connection, kind: str, item_id: str, payload: dict, *, source: str = "graph",
            deleted: bool = False) -> bool:
    """Store a new version of an item. Skipped (returns False) only if it equals the item's LATEST version,
    so repeats are ignored but deletes and edits back to an older text are always kept."""
    if not kind or not item_id:
        raise ValueError("kind and item_id are required")
    digest = content_hash(payload, deleted)
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute("SELECT content_hash FROM raw_items WHERE kind = ? AND item_id = ?"
                           " ORDER BY seq DESC LIMIT 1", (kind, item_id)).fetchone()
        if row is not None and row["content_hash"] == digest:
            conn.execute("COMMIT")
            return False
        conn.execute(
            "INSERT INTO raw_items (kind, item_id, content_hash, payload, deleted, source, received_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (kind, item_id, digest, json.dumps(payload, ensure_ascii=False), int(deleted), source,
             datetime.now(timezone.utc).isoformat(timespec="milliseconds")))
        conn.execute("COMMIT")
        return True
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def latest_raw(conn: sqlite3.Connection, kind: str, item_id: str) -> dict | None:
    """The newest stored version of an item: {'payload', 'deleted', 'received_at'}, or None."""
    row = conn.execute("SELECT payload, deleted, received_at FROM raw_items WHERE kind = ? AND item_id = ?"
                       " ORDER BY seq DESC LIMIT 1", (kind, item_id)).fetchone()
    if row is None:
        return None
    return {"payload": json.loads(row["payload"]), "deleted": bool(row["deleted"]),
            "received_at": row["received_at"]}


def latest_all(conn: sqlite3.Connection, kind: str) -> list[dict]:
    """The newest stored version of every item of one kind: [{'item_id', 'payload', 'deleted'}], oldest item first."""
    rows = conn.execute(
        """SELECT r.item_id, r.payload, r.deleted FROM raw_items r
           JOIN (SELECT item_id, MAX(seq) AS seq FROM raw_items WHERE kind = ? GROUP BY item_id) m ON m.seq = r.seq
           ORDER BY r.seq""", (kind,)).fetchall()
    return [{"item_id": r["item_id"], "payload": json.loads(r["payload"]), "deleted": bool(r["deleted"])} for r in rows]
