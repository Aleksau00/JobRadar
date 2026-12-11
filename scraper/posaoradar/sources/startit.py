"""Startit.rs/poslovi (P1): one server-rendered page that lists every open ad (M0).

A card shows the deadline only, as ``do 12/12 · Beograd`` without a year, so the year is
filled in from today's date (``parse_deadline``). The page has no JSON-LD and no publication date.
"""

from __future__ import annotations

from datetime import date
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from posaoradar.models import RawJob
from posaoradar.normalize import parse_deadline
from posaoradar.sources.base import ParseError, SourceAdapter
from posaoradar.sources.common import clean


def parse_listing(html: str, base_url: str, today: date) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    for card in soup.select("div.listing-oglas"):
        link = card.select_one("h1 a")
        if link is None or not link.get("href"):
            raise ParseError("Startit card without a title link")
        url = urljoin(base_url, str(link["href"]))
        slug = urlsplit(url).path.strip("/").split("/")[-1]
        info = card.select("div.listing-ime-firme")
        employer = clean(info[0].get_text()) if info else ""
        deadline_text = clean(info[1].get_text()) if len(info) > 1 else ""
        # "do 12/12 · Beograd": the part after the dot is the place.
        place = deadline_text.split("·", 1)[1].strip() if "·" in deadline_text else ""
        tags = [clean(tag.get_text()) for tag in card.select("small a")]
        jobs.append(
            RawJob(
                source="startit",
                source_id=slug,
                url=url,
                title=clean(link.get_text()),
                employer=employer,
                location_text=place,
                deadline=parse_deadline(deadline_text, today),
                source_categories=["startit/poslovi"],
                tags=[t for t in tags if t],
            )
        )
    return jobs


class StartitAdapter(SourceAdapter):
    name = "startit"

    def fetch(self) -> list[RawJob]:
        base = self.option_str("base_url")
        html = self.fetcher.get(urljoin(base, "/poslovi/"))
        jobs = parse_listing(html, base, self.today())
        if not jobs and "listing-oglas" not in html and "poslovi-listing" not in html:
            raise ParseError("Startit page without a job listing block")
        return jobs
