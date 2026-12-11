"""HelloWorld.rs (P0): server-rendered cards, 30 per page, deadline on the card.

M0 findings that shape this adapter (docs/source-spike.md):
* the date on a card is the *deadline*; ``datePosted`` is only in the detail page's JSON-LD;
* the ``city=`` parameter does not filter, so places are judged from the card text;
* pagination is a ``<link rel="next">`` URL.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from posaoradar.models import RawJob, WorkMode
from posaoradar.normalize import normalize_text, parse_dmy
from posaoradar.sources.base import ParseError, SourceAdapter

SORT_NEWEST = {"sort": "p_vreme_postavljanja_sort"}
_CARD_START = re.compile(r"(?=<h3>\s*<a data-job-id=)")


@dataclass(frozen=True)
class HelloWorldDetail:
    date_posted: date | None
    valid_through: date | None
    description: str
    employment_type: str
    remote: bool


def _mode_from_text(text: str) -> WorkMode:
    mode = normalize_text(text)
    if "hibrid" in mode:
        return WorkMode.HYBRID
    if "rad od kuce" in mode or "remote" in mode:
        return WorkMode.REMOTE
    if "kancelarij" in mode or "onsite" in mode or "na lokaciji" in mode:
        return WorkMode.ONSITE
    return WorkMode.UNKNOWN


def split_place_and_mode(text: str) -> tuple[str, WorkMode]:
    """``"Novi Sad | Hibrid"`` -> (``"Novi Sad"``, hybrid). Without ``|`` the mode is unknown."""
    place, _, mode = text.partition("|")
    return " ".join(place.split()), _mode_from_text(mode)


def parse_listing(html: str, base_url: str, category_label: str) -> list[RawJob]:
    """All job cards of one listing page.

    The page is cut at each ``<h3><a data-job-id=`` and every piece is parsed on its own, so a
    card that is cut off (as in the trimmed fixture) still yields what it has.
    """
    jobs: list[RawJob] = []
    for piece in _CARD_START.split(html)[1:]:
        soup = BeautifulSoup(piece, "html.parser")
        link = soup.select_one("a.__ga4_job_title")
        if link is None or not link.get("data-job-id"):
            raise ParseError("HelloWorld card without a title link")
        job_id = str(link["data-job-id"])
        href = urljoin(base_url, str(link.get("href", "")))
        url = urlsplit(href)._replace(query="").geturl()

        employer_tag = soup.select_one("h4")
        place_icon = soup.select_one("i.la-map-marker")
        clock_icon = soup.select_one("i.la-clock")
        place_tag = place_icon.find_next_sibling("p") if place_icon else None
        deadline_tag = clock_icon.find_next_sibling("p") if clock_icon else None
        seniority_tag = soup.select_one("button.__ga4_job_seniority")
        location, mode = split_place_and_mode(place_tag.get_text() if place_tag else "")

        jobs.append(
            RawJob(
                source="helloworld",
                source_id=job_id,
                url=url,
                title=" ".join(link.get_text().split()),
                employer=" ".join(employer_tag.get_text().split()) if employer_tag else "",
                location_text=location,
                work_mode_hint=mode,
                deadline=parse_dmy(deadline_tag.get_text()) if deadline_tag else None,
                seniority_hint=" ".join(seniority_tag.get_text().split()) if seniority_tag else "",
                source_categories=[f"helloworld/{category_label}"],
                tags=[" ".join(t.get_text().split()) for t in soup.select("a.__ga4_job_tech_tag")],
            )
        )
    return jobs


def parse_next_url(html: str, base_url: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    link = soup.find("link", rel="next")
    href = link.get("href") if link else None
    return urljoin(base_url, str(href)) if href else None


def parse_total(html: str) -> int | None:
    match = re.search(r"\((\d+)\s+oglas", html)
    return int(match.group(1)) if match else None


def parse_detail(html: str) -> HelloWorldDetail:
    """The ``JobPosting`` JSON-LD of a detail page."""
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data: Any = json.loads(script.get_text())
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and data.get("@type") == "JobPosting":
            return HelloWorldDetail(
                date_posted=_iso_date(data.get("datePosted")),
                valid_through=_iso_date(data.get("validThrough")),
                description=str(data.get("description") or ""),
                employment_type=str(data.get("employmentType") or ""),
                remote=data.get("jobLocationType") == "TELECOMMUTE",
            )
    raise ParseError("HelloWorld detail page without JobPosting JSON-LD")


def _iso_date(value: object) -> date | None:
    if not isinstance(value, str) or len(value) < 10:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


class HelloWorldAdapter(SourceAdapter):
    name = "helloworld"
    has_detail = True

    def fetch(self) -> list[RawJob]:
        base = self.option_str("base_url")
        max_pages = self.option_int("max_pages", 6)
        categories = self.options["categories"]
        by_id: dict[str, RawJob] = {}
        for category in categories:
            label, path = str(category["label"]), str(category["path"])
            url: str | None = urljoin(base, path)
            params: dict[str, str] | None = dict(SORT_NEWEST)
            for _ in range(max_pages):
                if url is None:
                    break
                html = self.fetcher.get(url, params)
                for job in parse_listing(html, base, label):
                    existing = by_id.get(job.source_id)
                    if existing is None:
                        by_id[job.source_id] = job
                    else:  # the same ad in two categories: keep one, remember both
                        existing.source_categories.extend(job.source_categories)
                url, params = parse_next_url(html, base), None
        return list(by_id.values())

    def enrich(self, raw: RawJob) -> RawJob:
        detail = parse_detail(self.fetcher.get(raw.url))
        raw.published = detail.date_posted or raw.published
        raw.deadline = raw.deadline or detail.valid_through
        raw.description = detail.description or raw.description
        raw.employment_hint = detail.employment_type or raw.employment_hint
        if detail.remote and raw.work_mode_hint is WorkMode.UNKNOWN:
            raw.work_mode_hint = WorkMode.REMOTE
        return raw
