"""NSZ job search (P0): ``nsz.gov.rs/employee/jobs/search``, server-rendered Cyrillic HTML.

Crawl all pages and classify locally (ADR-0001): the IT occupation filter misses IT ads filed
in other groups. The *work place* of an ad is in an HTML comment inside the card, because the
visible text shows the employer's registered place (a Vladimirci clinic is listed as Šabac).
"""

from __future__ import annotations

import math
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Comment

from posaoradar.models import RawJob
from posaoradar.normalize import parse_dmy, parse_dmy_range
from posaoradar.sources.base import ParseError, SourceAdapter

PAGE_SIZE = 20
_EXPERIENCE_LABEL = "Радно искуство"
_PREVIEW_ID = re.compile(r"/employee/jobs/preview/(\d+)")


def _clean(text: str) -> str:
    return " ".join(text.split())


def parse_total(html: str) -> int | None:
    match = re.search(r"biography-results[^>]*>.*?\(\s*(\d+)\s*\)", html, re.DOTALL)
    return int(match.group(1)) if match else None


def parse_listing(html: str, base_url: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    for card in soup.select("div.single-job"):
        clickable = card.select_one("[onclick*='/employee/jobs/preview/']")
        if clickable is None:
            raise ParseError("NSZ card without a preview link")
        match = _PREVIEW_ID.search(str(clickable.get("onclick")))
        assert match is not None  # the attrs filter above guarantees it
        title_tag = card.select_one("h3.job-title")
        description_tag = card.select_one("p.job-description")
        if title_tag is None or description_tag is None:
            raise ParseError("NSZ card without title or employer")
        work_places: list[str] = []
        for comment in description_tag.find_all(string=lambda s: isinstance(s, Comment)):
            inner = BeautifulSoup(str(comment), "html.parser")
            work_places += [_clean(s) for s in inner.get_text().split(";") if _clean(s)]
        date_tag = card.select_one("div.job-publish-date")
        jobs.append(
            RawJob(
                source="nsz_search",
                source_id=match.group(1),
                url=urljoin(base_url, f"/employee/jobs/preview/{match.group(1)}"),
                title=_clean(title_tag.get_text()),
                employer=_clean(description_tag.get_text()),
                location_text="; ".join(work_places).strip(" -"),
                deadline=parse_dmy(date_tag.get_text()) if date_tag else None,
            )
        )
    return jobs


def parse_detail(html: str, raw: RawJob) -> RawJob:
    """Add the publication date, work place, experience and text of one ad's detail page."""
    soup = BeautifulSoup(html, "html.parser")
    rows: dict[str, str] = {}
    for row in soup.select("div.table-row"):
        cols = row.select("div.table-col")
        if len(cols) == 2:
            rows[_clean(cols[0].get_text()).rstrip(":")] = _clean(cols[1].get_text())

    group_tag = soup.select_one("span.job-location span")
    if group_tag is not None and _clean(group_tag.get_text()):
        raw.source_categories = [f"nsz/{_clean(group_tag.get_text())}"]

    published, deadline = parse_dmy_range(rows.get("Временско трајање огласа за посао", ""))
    raw.published = published or raw.published
    raw.deadline = raw.deadline or deadline
    place = rows.get("Место рада", "").strip(" ;")
    if place:
        raw.location_text = place.replace(";", "; ")
    raw.employment_hint = rows.get("Врста рада", raw.employment_hint)

    paragraphs = [_clean(p.get_text()) for p in soup.select("div.job-content p")]
    text = "\n".join(p for p in paragraphs if p and not p.startswith("НАПОМЕНА"))
    experience = rows.get(_EXPERIENCE_LABEL, "")
    if experience:
        text += f"\nRadno iskustvo: {experience}"
    raw.description = text
    return raw


class NszSearchAdapter(SourceAdapter):
    name = "nsz_search"
    has_detail = True

    def fetch(self) -> list[RawJob]:
        base = self.option_str("base_url")
        max_pages = self.option_int("max_pages", 30)
        url = urljoin(base, "/employee/jobs/search")
        by_id: dict[str, RawJob] = {}
        last_page = max_pages
        number = 1
        while number <= min(last_page, max_pages):
            html = self.fetcher.get(url, {"page": str(number)})
            if number == 1:
                total = parse_total(html)
                if total is not None:
                    last_page = max(1, math.ceil(total / PAGE_SIZE))
            cards = parse_listing(html, base)
            if not cards:
                break
            for job in cards:
                by_id.setdefault(job.source_id, job)
            number += 1
        return list(by_id.values())

    def enrich(self, raw: RawJob) -> RawJob:
        return parse_detail(self.fetcher.get(raw.url), raw)
