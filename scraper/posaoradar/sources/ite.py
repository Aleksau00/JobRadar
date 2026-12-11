"""ITE (P1): the Office for IT and eGovernment's public contests, and its internship site.

* ``IteAdapter``: ``/tekst/4051/javni-konkursi.php`` is a plain list of links whose text ends in
  the publication date in Cyrillic words (``... - 28. октобар 2026.``). The contest title is
  generic, so the detail page of a *new* contest is read for the positions.
* ``KarijeraIteAdapter``: ``karijera.ite.gov.rs/feed/`` is a WordPress RSS feed. It is stale
  (newest post December 2024), so a new post is rare and worth an alert (a programme item).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from posaoradar.models import RawJob, Sector
from posaoradar.sources.base import ParseError, SourceAdapter
from posaoradar.sources.common import clean, page_text, parse_long_date

ITE_EMPLOYER = "Канцеларија за информационе технологије и електронску управу"
_VEST_ID = re.compile(r"/vest/(\d+)/")


def parse_contest_list(html: str, base_url: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    for link in soup.select("a[href*='/vest/']"):
        href = str(link["href"])
        match = _VEST_ID.search(href)
        text = clean(link.get_text())
        published = parse_long_date(text)
        if match is None or published is None:
            # The live page has a link split in two (``Јавни`` / ``конкурс ... 2022.``): the
            # fragment without a date is skipped, its other half carries the date.
            continue
        jobs.append(
            RawJob(
                source="ite",
                source_id=match.group(1),
                url=urljoin(base_url, href),
                title=text,  # the date stays: contest titles are otherwise identical (dedupe)
                employer=ITE_EMPLOYER,
                location_text="Београд",
                published=published,
                sector=Sector.PUBLIC,
                source_categories=["ite/konkurs"],
                city_page=True,
            )
        )
    return jobs


class IteAdapter(SourceAdapter):
    name = "ite"
    has_detail = True

    def fetch(self) -> list[RawJob]:
        base = self.option_str("base_url")
        html = self.fetcher.get(urljoin(base, self.option_str("contests_path")))
        jobs = parse_contest_list(html, base)
        if not jobs:
            raise ParseError("ITE contest page without contest links")
        return jobs

    def enrich(self, raw: RawJob) -> RawJob:
        raw.description = page_text(self.fetcher.get(raw.url))[:6000]
        return raw


# --- karijera.ite.gov.rs (RSS) ---------------------------------------------------------------

_RSS_NAMESPACES = (
    'xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:content="http://purl.org/rss/1.0/modules/content/" '
    'xmlns:wfw="http://wellformedweb.org/CommentAPI/" '
    'xmlns:slash="http://purl.org/rss/1.0/modules/slash/"'
)
_GUID_ID = re.compile(r"[?&]p=(\d+)")


def _parse_xml(text: str) -> ET.Element:
    """Parse the feed. A trimmed copy may lack the namespace declarations: add them and retry."""
    try:
        return ET.fromstring(text)
    except ET.ParseError as first:
        patched = text.replace("<rss ", f"<rss {_RSS_NAMESPACES} ", 1)
        try:
            return ET.fromstring(patched)
        except ET.ParseError:
            raise ParseError(f"karijera.ite.gov.rs feed is not valid XML: {first}") from first


def parse_feed(xml_text: str) -> list[RawJob]:
    root = _parse_xml(xml_text)
    jobs: list[RawJob] = []
    for item in root.iter("item"):
        title = clean(item.findtext("title") or "")
        link = clean(item.findtext("link") or "")
        guid = clean(item.findtext("guid") or "")
        pub = item.findtext("pubDate")
        if not title or not link:
            raise ParseError("feed item without a title or a link")
        match = _GUID_ID.search(guid)
        published: date | None = None
        if pub:
            try:
                published = parsedate_to_datetime(pub).date()
            except (TypeError, ValueError):
                published = None
        jobs.append(
            RawJob(
                source="karijera_ite",
                source_id=match.group(1) if match else guid or link,
                url=link,
                title=title,
                employer="Национални центар за ИТ компетенције (ITE)",
                location_text="Београд",
                published=published,
                sector=Sector.PUBLIC,
                programme_source=True,  # every new post of this internship site is worth a look
            )
        )
    return jobs


class KarijeraIteAdapter(SourceAdapter):
    name = "karijera_ite"

    def fetch(self) -> list[RawJob]:
        xml_text = self.fetcher.get(self.option_str("feed_url"))
        return parse_feed(xml_text)
