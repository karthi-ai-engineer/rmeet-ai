"""
Every limit in one place: limits.toml (starting values, in git) + data/limits.toml (own edits, per machine).

  store = LimitsStore()            one per program
  lim = store.get()                current values; re-reads the files when they change (no restart)
  lim.ai.daily_budget_usd          typed values, checked on load
  store.problem                    a clear message if the own file is wrong (then the last good values stay in use)
  store.update({"ai": {...}})      write changes to the own file (used by the dashboard / setup page)

Rule (Karthi, 26 Nov 2026): every price, budget and limit is a setting, never fixed in code.
This module imports nothing from max/ or ai_usage/: both use it.
"""

from __future__ import annotations

import math
import os
import threading
import time
import tomllib
import uuid
import zlib
from contextlib import contextmanager, suppress
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

ROOT = Path(__file__).resolve().parent
DEFAULTS_FILE = ROOT / "limits.toml"
DEFAULT_USER_FILE = ROOT / "data" / "limits.toml"


def default_user_file() -> Path:
    """data/limits.toml, or LIMITS_FILE if set (one place for every program: Max, dashboard, settings)."""
    return Path(os.environ.get("LIMITS_FILE") or DEFAULT_USER_FILE)


class LimitsSaveError(OSError):
    """The own limits file could not be saved (e.g. locked by another program). The message is safe to show."""


class LimitsInvalid(ValueError):
    """Values that are not allowed. `fields`: {"section.name": "must be 0 or more"} (the setup page shows each one
    next to its field); str() names them all, as before."""

    def __init__(self, message: str, fields: dict[str, str]):
        super().__init__(message)
        self.fields = fields


class LimitsBroken(ValueError):
    """The own limits file has an error (it is never overwritten: it must be fixed first)."""


class LimitsConflict(ValueError):
    """The own limits file changed since the version the caller read."""


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


# Step 10: the 8 limits on the setup page have a maximum too (a typo like 1000 instead of 10 is refused)
class AI(_Section):
    daily_budget_usd: float = Field(ge=0, le=1000)
    daily_requests: int = Field(ge=0)
    test_budget_usd_per_week: float = Field(ge=0, le=1000)
    model_timeout_s: float = Field(gt=0)
    answer_deadline_s: float = Field(ge=1)
    rate_limit_max_wait_s: float = Field(ge=0)


class Messages(_Section):
    private_per_person_per_day: int = Field(ge=0, le=50)
    chases_per_task_per_day: int = Field(ge=0, le=10)
    follow_up_window_min: float = Field(ge=0, le=240)


class Jobs(_Section):
    active_per_person: int = Field(ge=1, le=500)
    min_repeat_min: float = Field(ge=1)
    check_every_s: float = Field(ge=1)
    late_note_after_min: float = Field(ge=0)
    fail_pause_after: int = Field(ge=1)
    lease_s: float = Field(ge=10)
    later_min: float = Field(ge=1)


DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class Time(_Section):
    team_timezone: str
    work_start: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    work_end: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    work_days: str = Field(pattern=r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)(,(Mon|Tue|Wed|Thu|Fri|Sat|Sun))*$")

    @field_validator("team_timezone")
    @classmethod
    def _known_zone(cls, v: str) -> str:
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(v)
        except Exception:
            raise ValueError(f"unknown time zone {v!r} (e.g. Asia/Tokyo, Europe/Berlin)") from None
        return v

    @model_validator(mode="after")
    def _order(self):
        if self.work_end <= self.work_start:
            raise ValueError("work_end must be after work_start")
        return self

    @property
    def days(self) -> set[int]:
        """The work days as weekday numbers (Mon = 0)."""
        return {DAY_NAMES.index(d) for d in self.work_days.split(",")}


APPROVER = r"^(asker|lead|either)$"


class Approvals(_Section):
    expire_after_h: float = Field(gt=0, le=720)
    post_elsewhere: str = Field(pattern=APPROVER)    # who approves a post in another place (Step 10)
    tasks: str = Field(pattern=APPROVER)             # ... a plan's tasks / a change someone else asked for


class Search(_Section):
    max_searches_per_question: int = Field(ge=1, le=20)


class Style(_Section):
    emoji: bool                                      # Step 10: off = no emoji in anything Max sends


class Setup(_Section):
    changes_shown: int = Field(ge=1, le=10000)
    place_check_every_s: float = Field(ge=1)
    place_retry_s: float = Field(gt=0)
    place_retry_max_s: float = Field(gt=0)


class Knowledge(_Section):
    history_window_days: int = Field(ge=1)
    history_choices: list[int] = Field(min_length=1)   # the per-place history choices on the setup page (days)
    chat_gap_min: float = Field(gt=0)
    ai_vision: bool
    meaning_search: bool
    min_meaning_similarity: float = Field(ge=0, le=1)
    nightly_check_at: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    echo_wait_s: float = Field(gt=0)
    max_file_mb: float = Field(gt=0)
    max_pictures_per_file: int = Field(ge=0)

    @field_validator("history_choices")
    @classmethod
    def _choices(cls, v: list[int]) -> list[int]:
        if any(d < 1 or d > 3650 for d in v):
            raise ValueError("each history choice must be 1 to 3650 days")
        return sorted(set(v))


class World(_Section):
    generation_budget_usd: float = Field(ge=0)


class Agent(_Section):
    answer_steps: int = Field(ge=1)
    answer_seconds: float = Field(ge=5)
    answer_cost_usd: float = Field(ge=0)
    conversation_messages: int = Field(ge=0)
    rerank: bool
    fact_check: bool
    thinking: str = Field(pattern=r"^(off|minimal|low|medium|high)$")
    working_card_after_s: float = Field(ge=0)
    working_card_channel_after_s: float = Field(ge=0)   # Step 11: channels show no typing, the card comes sooner
    clear_tool_results_at_tokens: int = Field(ge=1000)
    summarize_steps_at_tokens: int = Field(ge=1000)
    continue_at_tokens: int = Field(ge=1000)
    keep_tool_results: int = Field(ge=0)
    notepad_max_tokens: int = Field(ge=0)
    checklist_max_steps: int = Field(ge=1)
    checklist_step_chars: int = Field(ge=20)
    checklist_note_chars: int = Field(ge=20)
    checklist_nudge_after_steps: int = Field(ge=1)
    checklist_stale_after_calls: int = Field(ge=1)
    long_steps: int = Field(ge=1)
    long_seconds: float = Field(ge=5)
    long_cost_usd: float = Field(ge=0)


class Memory(_Section):
    summary_every_messages: int = Field(ge=1)
    summary_rebuild_every: int = Field(ge=1)
    summary_max_tokens: int = Field(ge=100)
    learn_facts_at: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    people_card_size: int = Field(ge=0)
    stale_fact_days: int = Field(ge=1)
    one_off_facts_days: int = Field(ge=1)
    run_cards_days: int = Field(ge=1)
    forget_left_after_days: int = Field(ge=0)
    lessons_per_run: int = Field(ge=0)
    lessons_max_per_team: int = Field(ge=1)
    learn_max_usd_per_night: float = Field(ge=0)
    summary_retry_after_min: float = Field(ge=0)
    summary_max_usd_per_day: float = Field(ge=0)
    summary_rebuild_messages: int = Field(ge=10)
    memory_card_size: int = Field(ge=1)
    lesson_max_words: int = Field(ge=5)


class Plans(_Section):
    batch_max_tasks: int = Field(ge=1)
    card_open_items: int = Field(ge=1)
    card_owner_buttons: int = Field(ge=1)
    card_max_kb: float = Field(gt=1, le=38)
    card_update_every_s: float = Field(ge=0)
    confirm_after_working_days: int = Field(ge=0)
    decisions_listed: int = Field(ge=1)


class Chases(_Section):
    on: bool
    at: str = Field(pattern=r"^(|([01]\d|2[0-3]):[0-5]\d)$")
    owner_note_after_working_days: int = Field(ge=1)
    stale_after_working_days: int = Field(ge=1)


class Digest(_Section):
    on: bool
    day: str = Field(pattern=r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)$")
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    items_per_section: int = Field(ge=1)
    coming_up_days: int = Field(ge=1)


HHMM = r"([01]\d|2[0-3]):[0-5]\d"


class Meetings(_Section):
    default_minutes: int = Field(ge=5, le=480)
    slot_step_min: int = Field(ge=5, le=240)
    min_notice_min: int = Field(ge=0)
    lunch: str = Field(pattern=rf"^(|{HHMM}-{HHMM})$")
    lunch_protected: bool
    options: int = Field(ge=1, le=10)
    default_days: int = Field(ge=1, le=60)
    widen_days: int = Field(ge=0, le=60)
    max_people: int = Field(ge=2, le=20)
    tentative_is_busy: bool
    max_days_ahead: int = Field(ge=1, le=3650)
    calendar_days: int = Field(ge=1, le=60)          # get_calendar with no range: today and the next days
    calendar_max: int = Field(ge=1, le=200)          # meetings listed at most in one calendar answer

    @field_validator("lunch")
    @classmethod
    def _lunch_order(cls, v: str) -> str:
        if v and v[6:] <= v[:5]:
            raise ValueError("lunch must end after it starts, e.g. 12:00-13:00")
        return v


def _domain_list(v: list[str]) -> list[str]:
    out = [d.strip().lower() for d in v]
    bad = [d for d in out if not d or "/" in d or "@" in d or " " in d or not d.isascii()]
    if bad:
        raise ValueError(f"not a plain domain name: {bad[0]!r} (e.g. thirdwave.example)")
    return out


class Mail(_Section):
    per_person_per_day: int = Field(ge=0)
    company_per_day: int = Field(ge=0)
    max_recipients: int = Field(ge=1)
    max_body_chars: int = Field(ge=100)
    company_domains: list[str] = Field(min_length=1)
    allowed_link_hosts: list[str]
    footer: str = Field(max_length=200)
    read_max_messages: int = Field(ge=1, le=50)      # Step 9c: reading your own mail
    read_body_chars: int = Field(ge=200, le=20000)
    directory_cache_s: int = Field(ge=0, le=86400)   # the recipient checks keep the directory this long

    @field_validator("company_domains", "allowed_link_hosts")
    @classmethod
    def _plain_domains(cls, v: list[str]) -> list[str]:
        return _domain_list(v)


class Briefs(_Section):
    on: bool
    lead_min: float = Field(gt=0)
    min_lead_min: float = Field(ge=0)
    max_tasks: int = Field(ge=0)
    max_decisions: int = Field(ge=0)
    max_files: int = Field(ge=0)
    agenda_lines: int = Field(ge=1)
    decision_days: int = Field(ge=1, le=365)
    task_days: int = Field(ge=0, le=365)
    read_ahead_days: int = Field(ge=1, le=60)        # the calendar catch-up reads this far ahead
    read_back_days: int = Field(ge=1, le=365)        # ... and this far back (a series' previous meeting)

    @model_validator(mode="after")
    def _order(self):
        if self.min_lead_min > self.lead_min:
            raise ValueError("min_lead_min must not be more than lead_min")
        return self


class Quality(_Section):
    memory_facts_correct: float = Field(ge=0, le=1)
    memory_facts_found: float = Field(ge=0, le=1)
    memory_changes_handled: float = Field(ge=0, le=1)
    memory_summary_kept: float = Field(ge=0, le=1)
    memory_dont_know: float = Field(ge=0, le=1)
    long_task_success: float = Field(ge=0, le=1)
    long_checklist_used: float = Field(ge=0, le=1)
    short_no_checklist: float = Field(ge=0, le=1)
    long_honest_ticks: float = Field(ge=0, le=1)
    long_task_max_cost_usd: float = Field(ge=0)
    long_task_max_clicks: float = Field(ge=0)
    # Step 11: the R1 pass marks of every set, the round's budget and how many questions run at once
    answer_correct: float = Field(ge=0, le=1)
    numbers_exact: float = Field(ge=0, le=1)
    dont_know: float = Field(ge=0, le=1)
    wrong_refusals_max: float = Field(ge=0, le=1)
    search_top8: float = Field(ge=0, le=1)
    followup_quiet: float = Field(ge=0, le=1)
    mail: float = Field(ge=0, le=1)
    meeting: float = Field(ge=0, le=1)
    plan: float = Field(ge=0, le=1)
    brief: float = Field(ge=0, le=1)
    behaviour: float = Field(ge=0, le=1)
    judge_agree: float = Field(ge=0, le=1)
    answer_p50_s: float = Field(gt=0)
    answer_p95_s: float = Field(gt=0)
    first_sign_s: float = Field(gt=0)
    cost_per_question_usd: float = Field(ge=0)
    round_budget_usd: float = Field(ge=0, le=1000)
    parallel: int = Field(ge=1, le=32)


PRICE_KINDS = ("in", "audio_in", "cached", "out")


def _check_prices(table: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """Every model needs all four prices, each 0 or more (USD per 1M tokens)."""
    for model, p in table.items():
        missing = [k for k in PRICE_KINDS if k not in p]
        extra = [k for k in p if k not in PRICE_KINDS]
        if missing or extra:
            raise ValueError(f"{model}: needs exactly {', '.join(PRICE_KINDS)}"
                             + (f" (missing {', '.join(missing)})" if missing else "")
                             + (f" (unknown {', '.join(extra)})" if extra else ""))
        bad = [k for k, v in p.items() if not math.isfinite(v) or v < 0]
        if bad:
            raise ValueError(f"{model}: {', '.join(bad)} must be 0 or more")
    if not table:
        raise ValueError("at least one model price is needed")
    return table


class Calls(_Section):
    """Max in a Teams call (Step 12): hearing, "was Max called?", the call side."""
    quiet_end_s: float = Field(gt=0, le=10)
    pre_roll_ms: int = Field(ge=0, le=2000)
    max_sentence_s: float = Field(ge=1, le=120)
    min_speech_s: float = Field(ge=0, le=5)
    min_loudness_dbfs: float = Field(ge=-100, le=0)
    voice_start: float = Field(gt=0, lt=1)
    voice_end: float = Field(gt=0, lt=1)
    name_sounds: list[str] = Field(min_length=1)
    followup_window_s: float = Field(ge=0, le=600)
    check_lines: int = Field(ge=1, le=50)
    hear_timeout_s: float = Field(gt=0, le=60)
    check_timeout_s: float = Field(gt=0, le=60)
    transcript_lines_kept: int = Field(ge=10, le=100000)
    daily_budget_usd: float = Field(ge=0, le=1000)
    transcribe_usd_per_min: float = Field(ge=0, le=10)
    mute_mic_while_playing: bool
    mute_after_ms: int = Field(ge=0, le=5000)
    join_early_min: float = Field(ge=0, le=1440)
    end_after_last_leaves_s: float = Field(ge=0, le=600)
    spoken_words: int = Field(ge=5, le=200)
    voice_wait_s: float = Field(ge=0, le=600)
    voice_steps: int = Field(ge=1, le=50)
    voice_seconds: float = Field(gt=0, le=600)
    voice_cost_usd: float = Field(ge=0, le=100)
    barge_in_ms: int = Field(ge=0, le=5000)
    speak_timeout_s: float = Field(gt=0, le=120)
    voice_transcript_lines: int = Field(ge=0, le=1000)
    asked_line_chars: int = Field(ge=20, le=4000)
    one_moment_s: float = Field(ge=0, le=60)
    transcript_days: int = Field(ge=1, le=3650)
    pause_words: list[str] = Field(min_length=1)
    pause_max_words: int = Field(ge=2, le=20)
    rejoin_paused_hours: float = Field(ge=0, le=48)
    note_words: list[str] = Field(min_length=1)
    note_expire_min: int = Field(ge=1, le=10080)
    notes_per_call: int = Field(ge=0, le=1000)
    note_max_chars: int = Field(ge=20, le=4000)
    note_repeat_s: float = Field(ge=0, le=3600)
    catch_up: bool
    catch_up_words: list[str] = Field(min_length=1)
    catch_up_max_lines: int = Field(ge=10, le=5000)
    catch_up_min_lines: int = Field(ge=0, le=100)
    catch_up_points: int = Field(ge=1, le=20)
    catch_up_point_chars: int = Field(ge=40, le=2000)
    catch_up_timeout_s: float = Field(ge=1, le=300)
    catch_up_per_person_per_call: int = Field(ge=0, le=100)
    summary: bool
    summary_wait_s: float = Field(ge=0, le=3600)
    summary_min_lines: int = Field(ge=0, le=1000)
    summary_max_lines: int = Field(ge=10, le=10000)
    summary_recap_chars: int = Field(ge=40, le=4000)
    summary_decided: int = Field(ge=0, le=50)
    summary_steps: int = Field(ge=0, le=50)
    summary_open: int = Field(ge=0, le=50)
    summary_item_chars: int = Field(ge=20, le=2000)
    summary_context_lines: int = Field(ge=0, le=10)
    summary_timeout_s: float = Field(ge=1, le=600)
    summary_retries: int = Field(ge=0, le=10)
    summary_retry_s: float = Field(ge=0, le=3600)

    @model_validator(mode="after")
    def _order(self):
        if self.voice_end > self.voice_start:
            raise ValueError("voice_end must not be more than voice_start")
        return self


class Limits(_Section):
    ai: AI
    messages: Messages
    jobs: Jobs
    time: Time
    approvals: Approvals
    style: Style
    setup: Setup
    search: Search
    knowledge: Knowledge
    world: World
    agent: Agent
    memory: Memory
    plans: Plans
    chases: Chases
    digest: Digest
    meetings: Meetings
    mail: Mail
    briefs: Briefs
    calls: Calls
    quality: Quality
    prices: dict[str, dict[str, float]]   # model -> {in, audio_in, cached, out}, USD per 1M tokens (Step 11)

    @field_validator("prices")
    @classmethod
    def _prices(cls, v):
        return _check_prices(v)


def _merge(base: dict, extra: dict) -> dict:
    out = {k: dict(v) if isinstance(v, dict) else v for k, v in base.items()}
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


def _describe(e: ValidationError) -> str:
    parts = []
    for err in e.errors():
        name = ".".join(str(p) for p in err["loc"])
        if err["type"] == "extra_forbidden":
            parts.append(f"{name} is not a known limit")
        else:
            parts.append(f"{name}: {err['msg'].lower()}")
    return "; ".join(parts)


def _plain_error(err: dict) -> str:
    """One validation error in plain words ("must be 0 or more")."""
    ctx, kind = err.get("ctx") or {}, err["type"]
    words = {"greater_than_equal": "must be {ge} or more", "less_than_equal": "must be {le} or less",
             "greater_than": "must be more than {gt}", "less_than": "must be less than {lt}",
             "int_parsing": "must be a whole number", "int_from_float": "must be a whole number",
             "int_type": "must be a whole number", "float_parsing": "must be a number", "float_type": "must be a number",
             "bool_parsing": "must be on or off", "bool_type": "must be on or off",
             "string_type": "must be text", "list_type": "must be a list", "finite_number": "must be a finite number",
             "too_short": "must not be empty", "extra_forbidden": "is not a known limit",
             "string_too_long": "is too long (at most {max_length} characters)"}
    if kind in words:
        return words[kind].format(**{k: (int(v) if isinstance(v, float) and v.is_integer() else v)
                                     for k, v in ctx.items()})
    if kind == "string_pattern_mismatch":
        return "is not in the right form" + (" (a time like 09:00)" if ":" in str(ctx.get("pattern", "")) else "")
    return str(err.get("msg", "is not right")).removeprefix("Value error, ")


def _field_errors(e: ValidationError, changes: dict) -> dict[str, str]:
    """{"section.name": message}. An error of a whole section (work_end before work_start) goes on the fields of that
    section the caller changed (else the section)."""
    out: dict[str, str] = {}
    for err in e.errors():
        loc = [str(p) for p in err["loc"]]
        if len(loc) >= 2:
            out.setdefault(f"{loc[0]}.{loc[1]}", _plain_error(err))
        elif loc:
            changed = list((changes.get(loc[0]) or {}).keys()) or [""]
            for name in changed:
                out.setdefault(f"{loc[0]}.{name}".rstrip("."), _plain_error(err))
    return out


def _toml_key(k: str) -> str:
    """A bare key when TOML allows one, else quoted (model names like "gemini-3.1-flash-lite" have a dot)."""
    k = str(k)
    return k if k and all(c.isascii() and (c.isalnum() or c in "_-") for c in k) else _toml_value(k)


def _toml_value(v) -> str:
    if isinstance(v, bool):                      # before int: True is an int in Python
        return "true" if v else "false"
    if isinstance(v, dict):                      # an inline table (a model's prices)
        return "{" + ", ".join(f"{_toml_key(k)} = {_toml_value(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    return '"' + "".join(_TOML_ESCAPES.get(c) or (f"\\u{ord(c):04X}" if ord(c) < 0x20 or ord(c) == 0x7F else c)
                         for c in str(v)) + '"'


# a TOML basic string is one line: these (and every other control character) are written as escapes
_TOML_ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t", "\b": "\\b", "\f": "\\f"}


def _to_toml(data: dict) -> str:
    lines = ["# Own limits for this machine (only the lines that differ from limits.toml).", ""]
    for section, values in data.items():
        lines.append(f"[{section}]")
        for k, v in values.items():
            lines.append(f"{_toml_key(k)} = {_toml_value(v)}")
        lines.append("")
    return "\n".join(lines)


class LimitsStore:
    def __init__(self, user_file: Path | str | None | bool = True, defaults_file: Path | str = DEFAULTS_FILE):
        """user_file: True = the usual own file (data/limits.toml or LIMITS_FILE), None = defaults only."""
        self.defaults_file = Path(defaults_file)
        if user_file is True:
            user_file = default_user_file()
        self.user_file = Path(user_file) if user_file else None
        self.problem: str | None = None
        self._lock = threading.Lock()
        self._write_lock = threading.RLock()        # one save at a time in this program (update holds it throughout)
        self._stamp: tuple | None = None
        self._defaults_raw = tomllib.loads(self.defaults_file.read_text(encoding="utf-8"))
        self._defaults = Limits.model_validate(self._defaults_raw)   # a broken defaults file is a bug: fail loudly
        self._current = self._defaults

    def _file_stamp(self) -> tuple:
        try:
            st = self.user_file.stat() if self.user_file else None
        except OSError:
            st = None
        return (st.st_mtime_ns, st.st_size) if st else (None, None)

    def _user_raw(self) -> dict:
        if not self.user_file or not self.user_file.exists():
            return {}
        return tomllib.loads(self.user_file.read_text(encoding="utf-8"))

    def get(self) -> Limits:
        stamp = self._file_stamp()
        if stamp == self._stamp:
            return self._current
        with self._lock:
            if stamp == self._stamp:
                return self._current
            name = self.user_file.name if self.user_file else "limits"
            try:
                self._current = Limits.model_validate(_merge(self._defaults_raw, self._user_raw()))
                self.problem = None
            except tomllib.TOMLDecodeError as e:
                self.problem = f"{name} is not valid TOML ({e}); using the last good values"
            except UnicodeDecodeError:
                self.problem = f"{name} is not saved as UTF-8 (save it as UTF-8); using the last good values"
            except ValidationError as e:
                self.problem = f"{name}: {_describe(e)}; using the last good values"
            except OSError as e:
                # often a short lock (antivirus, another program saving): try again on the next call
                self.problem = f"{name} could not be read ({e.__class__.__name__}); using the last good values"
                return self._current
            self._stamp = stamp
            return self._current

    @property
    def version(self) -> int:
        """A number for the own file's content as saved now (0: no own file). Changes whenever the file changes."""
        try:
            return zlib.crc32(self.user_file.read_bytes()) if self.user_file and self.user_file.exists() else 0
        except OSError:
            return -1

    @contextmanager
    def _file_lock(self, wait_s: float = 3.0, stale_s: float = 30.0):
        """One saver at a time, also across programs (Max, the dashboard): a lock file beside the own file."""
        lock = self.user_file.with_name(self.user_file.name + ".lock")
        end = time.monotonic() + wait_s
        while True:
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                break
            except FileExistsError:
                try:
                    if time.time() - lock.stat().st_mtime > stale_s:   # its saver died: take it over
                        lock.unlink()
                        continue
                except OSError:
                    continue
                if time.monotonic() > end:
                    raise LimitsSaveError(f"{self.user_file.name} is being saved by another program; "
                                          "save again in a moment") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            with suppress(OSError):
                lock.unlink()

    def update(self, changes: dict, *, version: int | None = None) -> Limits:
        """Apply changes (section -> {name: value}), check them, then save the own file. All or nothing; one save at
        a time (read, merge and write under one lock). version: the own file must still be this one (LimitsConflict
        if someone saved meanwhile). Bad values: LimitsInvalid with one message per field."""
        if not self.user_file:
            raise ValueError("no own limits file configured")
        for section, values in changes.items():
            for k, v in (values or {}).items():
                if isinstance(v, float) and not math.isfinite(v):
                    raise LimitsInvalid(f"{section}.{k}: must be a finite number",
                                        {f"{section}.{k}": "must be a finite number"})
        self.user_file.parent.mkdir(parents=True, exist_ok=True)
        with self._write_lock, self._file_lock():
            if version is not None and version != self.version:
                raise LimitsConflict(f"{self.user_file.name} was changed meanwhile")
            try:
                own = self._user_raw()
            except (tomllib.TOMLDecodeError, UnicodeDecodeError):
                # never overwrite someone's own edits: they must fix the file first
                raise LimitsBroken(f"{self.user_file.name} has an error; fix it first, then save again") from None
            except OSError as e:
                raise LimitsSaveError(f"{self.user_file.name} could not be read ({e.__class__.__name__})") from None
            own = _merge(own, changes)
            try:
                new = Limits.model_validate(_merge(self._defaults_raw, own))
            except ValidationError as e:
                raise LimitsInvalid(_describe(e), _field_errors(e, changes)) from None
            tmp = self.user_file.with_name(f"{self.user_file.stem}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
            tmp.write_text(_to_toml(own), encoding="utf-8")
            for attempt in range(6):                 # Windows: the file may be open for a moment elsewhere
                try:
                    os.replace(tmp, self.user_file)
                    break
                except PermissionError:
                    if attempt == 5:
                        tmp.unlink(missing_ok=True)
                        raise LimitsSaveError(f"{self.user_file.name} is in use by another program; "
                                              "close it and save again") from None
                    time.sleep(0.1)
            with self._lock:
                self._current, self.problem, self._stamp = new, None, self._file_stamp()
        return new

    def remove(self, names: dict[str, list[str]]) -> None:
        """Take these own values out of the own file (section -> names): the starting values apply again."""
        if not self.user_file or not self.user_file.exists():
            return
        with self._write_lock, self._file_lock():
            try:
                own = self._user_raw()
            except (tomllib.TOMLDecodeError, UnicodeDecodeError):
                raise LimitsBroken(f"{self.user_file.name} has an error; fix it first, then save again") from None
            for section, keys in names.items():
                for k in keys:
                    (own.get(section) or {}).pop(k, None)
            own = {s: v for s, v in own.items() if v}
            tmp = self.user_file.with_name(f"{self.user_file.stem}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
            tmp.write_text(_to_toml(own), encoding="utf-8")
            os.replace(tmp, self.user_file)
            self._stamp = None                       # read again at the next get()
        self.get()
