"""Typed loading of ``config/*.yaml`` (FR-38). Unknown keys are errors, so typos fail in CI."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from posaoradar.models import Category, EmploymentType, Level, OpportunityType


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PlaceConfig(_Strict):
    names: list[str]
    areas: list[str] = Field(default_factory=list)
    postal_codes: list[str] = Field(default_factory=list)


class CategoryConfig(_Strict):
    title: list[str]
    exclude: list[str] = Field(default_factory=list)


class PaidCourses(_Strict):
    terms: list[str]
    unless: list[str]


class InternalContest(_Strict):
    terms: list[str]
    unless: list[str]


class Negative(_Strict):
    any: list[str]
    always: list[str]
    public_sector: list[str]
    city_pages: list[str]


class Levels(_Strict):
    intern: list[str]
    junior: list[str]
    medior: list[str]
    senior: list[str]
    public_ranks: dict[str, Level]


class Scoring(_Strict):
    min_score: float
    possible_score: float
    title_weight: float
    description_weight: float
    title_hit_cap: int
    description_hit_cap: int
    stack_boost: list[str]

    @model_validator(mode="after")
    def _thresholds_ordered(self) -> Scoring:
        if self.possible_score > self.min_score:
            raise ValueError("possible_score must not be above min_score")
        return self


class SourceHint(_Strict):
    category: Category | None = None
    weight: float = 0
    opportunity: OpportunityType | None = None
    level: Level | None = None


class ListOnlyRule(_Strict):
    levels: list[Level]
    over_years: float
    unknown_place: bool


class TierRule(_Strict):
    categories: list[Category]
    levels: list[Level]
    max_years: float


class Tiers(_Strict):
    list_only: ListOnlyRule
    core: TierRule
    adjacent: TierRule


class NormalWindow(_Strict):
    # YAML would read an unquoted 23:00 as a number, so these are quoted strings there.
    from_: str = Field(alias="from")
    to: str
    tz: str


class Push(_Strict):
    topic: str
    normal_priority_window: NormalWindow


class FilterConfig(_Strict):
    places: dict[str, PlaceConfig]
    generic_locations: list[str]
    remote_terms: list[str]
    foreign_terms: list[str]
    categories: dict[Category, CategoryConfig]
    opportunity_types: dict[OpportunityType, list[str]]
    paid_courses: PaidCourses
    internal_contest: InternalContest
    negative: Negative
    levels: Levels
    scoring: Scoring
    source_hints: dict[str, SourceHint]
    tiers: Tiers
    employment_types: dict[EmploymentType, list[str]]
    tech_tags: dict[str, list[str]]
    public_employer_terms: list[str]
    push: Push

    @field_validator("places")
    @classmethod
    def _postal_codes_are_five_digits(
        cls, places: dict[str, PlaceConfig]
    ) -> dict[str, PlaceConfig]:
        for slug, place in places.items():
            for code in place.postal_codes:
                if not re.fullmatch(r"\d{5}", code):
                    raise ValueError(f"place {slug}: bad postal code {code!r}")
        return places


class SourceConfig(_Strict):
    enabled: bool
    every: str
    only_recent_days: int | None = None  # sources that keep old notices listed (FR-18)
    options: dict[str, Any] = Field(default_factory=dict)

    @field_validator("every")
    @classmethod
    def _interval_is_valid(cls, value: str) -> str:
        parse_interval_minutes(value)
        return value


SUPPORTED_ATS = frozenset({"lever"})  # only Lever was verified in M0 (ADR-0005)


class CompanyConfig(_Strict):
    name: str
    ats: str
    board: str
    region: str = "us"

    @field_validator("ats")
    @classmethod
    def _ats_is_supported(cls, value: str) -> str:
        if value not in SUPPORTED_ATS:
            raise ValueError(f"unsupported ATS {value!r}; supported: {sorted(SUPPORTED_ATS)}")
        return value


class WatchConfig(_Strict):
    name: str
    url: str


class HttpSettings(_Strict):
    repo_url: str
    default_delay_s: float
    host_delays_s: dict[str, float]
    timeout_s: float
    max_retries: int
    max_retry_after_s: float
    # host -> file name in posaoradar/certs/ with an extra intermediate certificate (M2)
    host_ca_files: dict[str, str] = Field(default_factory=dict)


class RunSettings(_Strict):
    interval_slack_min: int
    flood_limit: int
    max_enrich_per_run: int
    missed_runs_to_close: int
    closed_feed_days: int
    seen_keys_days: int
    fuzzy_days: int
    fuzzy_threshold: float
    retry_pending_hours: int


class NotifySettings(_Strict):
    ntfy_url: str
    ntfy_job_alerts: bool  # False once FCM is proven: ntfy then carries System alerts only


class RuntimeConfig(_Strict):
    http: HttpSettings
    run: RunSettings
    notify: NotifySettings


class AppConfig(_Strict):
    filters: FilterConfig
    sources: dict[str, SourceConfig]
    companies: list[CompanyConfig]
    watch: list[WatchConfig]
    runtime: RuntimeConfig


_INTERVAL = re.compile(r"^(\d+)(m|h)$")


def parse_interval_minutes(text: str) -> int:
    """``30m`` -> 30, ``2h`` -> 120."""
    match = _INTERVAL.match(text)
    if match is None:
        raise ValueError(f"bad interval {text!r}; use e.g. 30m or 2h")
    amount = int(match.group(1))
    return amount if match.group(2) == "m" else amount * 60


def _read_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def load_config(config_dir: Path) -> AppConfig:
    """Read and validate all five config files in ``config_dir``."""
    return AppConfig.model_validate(
        {
            "filters": _read_yaml(config_dir / "filters.yaml"),
            "sources": _read_yaml(config_dir / "sources.yaml"),
            "companies": _read_yaml(config_dir / "companies.yaml"),
            "watch": _read_yaml(config_dir / "watch.yaml"),
            "runtime": _read_yaml(config_dir / "runtime.yaml"),
        }
    )
