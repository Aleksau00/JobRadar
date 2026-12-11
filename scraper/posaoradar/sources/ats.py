"""Public applicant-tracking feeds of the companies in ``config/companies.yaml`` (FR-5).

Only **Lever** is built: it is the one ATS whose feed M0 verified (Symphony, EU region). Adding
Greenhouse, Workable and the rest later means one more ``parse_*`` function and one more entry in
``config.SUPPORTED_ATS``; nothing is guessed in advance (ADR-0005).

Lever lists a posting's location as a *list of countries* (``Bosnia & Herzegovina, Serbia, ...``),
never a city. Such a posting is Serbia-wide, so it gets the generic location ``Serbia`` (place
``unknown`` and list-only unless an ad says more, §6.2). A posting without Serbia is elsewhere.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from posaoradar.config import CompanyConfig
from posaoradar.http import Fetcher
from posaoradar.models import RawJob, WorkMode
from posaoradar.sources.base import ParseError, SourceAdapter

_WORK_MODES = {
    "remote": WorkMode.REMOTE,
    "hybrid": WorkMode.HYBRID,
    "on-site": WorkMode.ONSITE,
    "onsite": WorkMode.ONSITE,
}


class _LeverCategories(BaseModel):
    model_config = ConfigDict(extra="ignore")
    location: str = ""
    team: str = ""
    commitment: str = ""
    allLocations: list[str] = Field(default_factory=list)


class LeverPosting(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    text: str
    hostedUrl: str
    createdAt: int | None = None  # milliseconds since 1970
    workplaceType: str = ""
    categories: _LeverCategories = Field(default_factory=_LeverCategories)
    descriptionPlain: str = ""


def parse_lever(body: str) -> list[LeverPosting]:
    try:
        data: Any = json.loads(body)
        if not isinstance(data, list):
            raise TypeError("expected a JSON list")
        return [LeverPosting.model_validate(item) for item in data]
    except (json.JSONDecodeError, TypeError, ValidationError) as error:
        raise ParseError(f"unexpected Lever response: {error}") from error


def lever_url(company: CompanyConfig) -> str:
    host = "api.lever.co" if company.region == "us" else f"api.{company.region}.lever.co"
    return f"https://{host}/v0/postings/{company.board}?mode=json"


def _location_text(posting: LeverPosting) -> str:
    locations = [posting.categories.location, *posting.categories.allLocations]
    joined = ", ".join(loc for loc in locations if loc)
    if "serbia" in joined.lower() or "srbija" in joined.lower():
        return "Serbia"
    return joined


def posting_to_raw(posting: LeverPosting, company: CompanyConfig) -> RawJob:
    published = (
        datetime.fromtimestamp(posting.createdAt / 1000, tz=UTC).date()
        if posting.createdAt is not None
        else None
    )
    return RawJob(
        source="ats_companies",
        source_id=f"lever-{company.board}-{posting.id}",
        url=posting.hostedUrl,
        title=posting.text.strip(),
        employer=company.name,
        location_text=_location_text(posting),
        published=published,
        description=posting.descriptionPlain,
        work_mode_hint=_WORK_MODES.get(posting.workplaceType.lower(), WorkMode.UNKNOWN),
        employment_hint=posting.categories.commitment,
        source_categories=[f"ats/{posting.categories.team}"] if posting.categories.team else [],
    )


class AtsAdapter(SourceAdapter):
    name = "ats_companies"

    def __init__(
        self,
        fetcher: Fetcher,
        options: dict[str, Any],
        cache_dir: Path | None = None,
        today: Callable[[], date] = date.today,
        *,
        companies: list[CompanyConfig] | None = None,
    ) -> None:
        super().__init__(fetcher, options, cache_dir, today)
        self.companies = companies or []

    def fetch(self) -> list[RawJob]:
        """Every company is fetched; one failure fails the source (a partial list would make the
        other company's jobs look missing and close them)."""
        jobs: list[RawJob] = []
        for company in self.companies:
            body = self.fetcher.get(lever_url(company))
            jobs.extend(posting_to_raw(p, company) for p in parse_lever(body))
        return jobs
