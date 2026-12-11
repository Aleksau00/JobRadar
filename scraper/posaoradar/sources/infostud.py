"""Poslovi.infostud.com (P0): the Next.js page embeds every card as JSON (``__NEXT_DATA__``).

The RSS feed is not used: its path is disallowed by robots.txt (ADR-0001). Infostud is the one
board whose listing carries a real publication date (``onlineViewDate``).
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from pydantic import BaseModel, ConfigDict, ValidationError

from posaoradar.models import RawJob, WorkMode
from posaoradar.normalize import parse_dmy
from posaoradar.sources.base import ParseError, SourceAdapter


class _Category(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str = ""


class InfostudCard(BaseModel):
    """The fields of one card that we use; everything else in the JSON is ignored."""

    model_config = ConfigDict(extra="ignore")

    id: int
    title: str
    companyName: str = ""
    location: str = ""
    expirationDate: str | None = None
    onlineViewDate: str | None = None
    salary: Any = None
    workFromHome: bool = False
    hybridWork: bool = False
    url: str
    itTags: list[str] = []
    primaryCategory: _Category | None = None


class InfostudPage(BaseModel):
    cards: list[InfostudCard]
    total: int


def parse_page(html: str) -> InfostudPage:
    soup = BeautifulSoup(html, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if script is None:
        raise ParseError("Infostud page without __NEXT_DATA__")
    try:
        data = json.loads(script.get_text())
        results = data["props"]["pageProps"]["initialSearchResults"]
        cards = [InfostudCard.model_validate(c) for c in results["jobs"]["primary"]]
        total = int(results.get("totalPrimaryItems", len(cards)))
    except (json.JSONDecodeError, KeyError, TypeError, ValidationError) as error:
        raise ParseError(f"unexpected Infostud JSON shape: {error}") from error
    return InfostudPage(cards=cards, total=total)


def _salary_text(value: Any) -> str:
    """The salary field's real shape is unknown (always null in the fixtures): accept text or a
    flat object and let the salary parser decide."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return " ".join(str(v) for v in value.values() if v)
    return ""


def card_to_raw(card: InfostudCard, base_url: str) -> RawJob:
    work_mode = WorkMode.UNKNOWN
    if card.hybridWork:
        work_mode = WorkMode.HYBRID
    elif card.workFromHome:
        work_mode = WorkMode.REMOTE
    categories = [f"infostud/{card.primaryCategory.name}"] if card.primaryCategory else []
    categories += [f"infostud/tag/{tag}" for tag in card.itTags]
    return RawJob(
        source="infostud",
        source_id=str(card.id),
        url=urljoin(base_url, card.url),
        title=card.title.strip(),
        employer=card.companyName.strip(),
        location_text=card.location.strip(),
        published=parse_dmy(card.onlineViewDate or ""),
        deadline=parse_dmy(card.expirationDate or ""),
        source_categories=categories,
        work_mode_hint=work_mode,
        salary_text=_salary_text(card.salary),
        tags=list(card.itTags),
    )


class InfostudAdapter(SourceAdapter):
    name = "infostud"

    def fetch(self) -> list[RawJob]:
        base = self.option_str("base_url")
        max_pages = self.option_int("max_pages", 6)
        pages = [str(p) for p in self.options["pages"]]
        by_id: dict[str, RawJob] = {}
        for path in pages:
            url = urljoin(base, path)
            collected = 0
            for number in range(1, max_pages + 1):
                params = {"page": str(number)} if number > 1 else None
                page = parse_page(self.fetcher.get(url, params))
                if not page.cards:
                    break
                for card in page.cards:
                    by_id.setdefault(str(card.id), card_to_raw(card, base))
                collected += len(page.cards)
                if collected >= page.total:
                    break
        return list(by_id.values())
