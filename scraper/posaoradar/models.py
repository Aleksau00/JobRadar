"""Data models: what adapters produce (RawJob), what we publish (Job) and what we remember.

Pydantic models validate their data when they are created, much like a C# record with
validation or a Java class with Bean Validation. ``StrEnum`` members are strings, so they
serialise to JSON as plain text (``"core"``).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1
SNIPPET_MAX = 280


class Tier(StrEnum):
    CORE = "core"
    ADJACENT = "adjacent"
    STRETCH = "stretch"
    POSSIBLE = "possible"
    LIST_ONLY = "list_only"


# Tiers that produce a push alert (FR-20). List-only jobs are only in the feed.
ALERT_TIERS = frozenset({Tier.CORE, Tier.ADJACENT, Tier.STRETCH, Tier.POSSIBLE})


class Category(StrEnum):
    DEV = "dev"
    QA = "qa"
    OPS = "ops"
    TEACHING = "teaching"
    ADJACENT = "adjacent"


class Level(StrEnum):
    INTERN = "intern"
    JUNIOR = "junior"
    MEDIOR = "medior"
    SENIOR = "senior"
    UNKNOWN = "unknown"


class OpportunityType(StrEnum):
    JOB = "job"
    INTERNSHIP = "internship"
    PROGRAMME = "programme"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    FIXED_TERM = "fixed_term"
    SUBSTITUTE = "substitute"
    FREELANCE = "freelance"


class WorkMode(StrEnum):
    ONSITE = "onsite"
    HYBRID = "hybrid"
    REMOTE = "remote"  # only used while classifying; remote-only jobs are dropped
    UNKNOWN = "unknown"


class Sector(StrEnum):
    PRIVATE = "private"
    PUBLIC = "public"


class Status(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


class DropReason(StrEnum):
    INTERNAL_CONTEST = "internal_contest"
    PAID_COURSE = "paid_course"
    NEGATIVE_TITLE = "negative_title"
    ELSEWHERE = "elsewhere"
    REMOTE_ONLY = "remote_only"
    NO_IT_SIGNAL = "no_it_signal"


UNKNOWN_PLACE = "unknown"


class RawJob(BaseModel):
    """One listing as an adapter found it. Text stays in its original script."""

    model_config = ConfigDict(frozen=False)

    source: str
    source_id: str
    url: str
    title: str
    employer: str = ""
    location_text: str = ""  # structured location field of the source (may be empty)
    published: date | None = None
    deadline: date | None = None
    description: str = ""  # used for matching only; never published as is
    seniority_hint: str = ""  # the source's own seniority field, if any
    source_categories: list[str] = Field(default_factory=list)  # e.g. "helloworld/programiranje"
    work_mode_hint: WorkMode = WorkMode.UNKNOWN
    salary_text: str = ""
    employment_hint: str = ""
    tags: list[str] = Field(default_factory=list)  # the source's own tech tags
    sector: Sector | None = None  # None: decide from the employer name
    programme_source: bool = False  # items from programme sources are always Core (§6.6)
    city_page: bool = False  # city pages: "javni poziv" usually means grants (§6.3)


class Salary(BaseModel):
    min: float | None = None
    max: float | None = None
    currency: str | None = None
    net: bool | None = None
    period: str | None = None


class SourceRef(BaseModel):
    source: str
    url: str
    source_id: str


class Job(BaseModel):
    """The public feed schema (prd.md §11)."""

    id: str
    title: str
    employer: str
    sector: Sector
    places: list[str]
    category: Category | None
    level: Level
    required_years: float | None
    tier: Tier
    opportunity_type: OpportunityType
    employment_type: EmploymentType | None
    work_mode: WorkMode
    salary: Salary | None
    deadline: date | None
    first_seen_at: datetime
    last_seen_at: datetime
    updated_at: datetime
    status: Status
    sources: list[SourceRef]
    snippet: str
    tags: list[str]
    score: float
    match_reasons: list[str]
    pushed: bool


class JobRecord(BaseModel):
    """A job plus the bookkeeping we keep in state.json but never publish."""

    job: Job
    keys: list[str]  # canonical keys of every source listing merged into this job
    fuzzy_key: str
    published: date | None = None
    missed_runs: dict[str, int] = Field(default_factory=dict)  # source -> consecutive misses
    push_pending: bool = False  # alert decided but not delivered yet (FR-23)
    closed_at: datetime | None = None
    first_run_seed: bool = False  # recorded during a source's first run: never alerted


class SourceState(BaseModel):
    initialised: bool = False  # has this source ever completed a successful run?
    last_attempt_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error: str | None = None
    consecutive_failures: int = 0
    items_found: int = 0
    recent_counts: list[int] = Field(default_factory=list)  # last 7 days' worth of runs
    failure_alerted: bool = False
    issue_number: int | None = None  # the open GitHub health issue of this source (FR-22)


class State(BaseModel):
    schema_version: int = SCHEMA_VERSION
    sources: dict[str, SourceState] = Field(default_factory=dict)
    jobs: dict[str, JobRecord] = Field(default_factory=dict)
    seen_keys: dict[str, datetime] = Field(default_factory=dict)  # canonical key -> first seen
    pushed_ids: list[str] = Field(default_factory=list)
    push_failures: int = 0  # runs in a row in which an alert could not be delivered
    push_failure_alerted: bool = False


class SourceHealth(BaseModel):
    last_success_at: datetime | None
    last_error: str | None
    items_found: int
    consecutive_failures: int


class Meta(BaseModel):
    schema_version: int = SCHEMA_VERSION
    generated_at: datetime
    run_url: str | None
    sources: dict[str, SourceHealth]


class Feed(BaseModel):
    schema_version: int = SCHEMA_VERSION
    generated_at: datetime
    jobs: list[Job]


def utc_now() -> datetime:
    return datetime.now(UTC)
