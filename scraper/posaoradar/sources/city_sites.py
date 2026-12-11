"""The four city sites (P1): Šabac, Novi Sad, Belgrade and Loznica.

City lists mix job contests with grants, plans and leases, and a job contest's title is generic
(*Javni konkurs za popunjavanje izvršilačkih radnih mesta*): the IT positions are inside the
attached PDF or the item page. So these adapters are ``detail_decides``: for a *new* listing whose
title looks like a job contest, the pipeline reads the detail before it applies the "no IT signal"
rule (ADR-0005). Every row is returned; the classifier drops the rest.
"""

from __future__ import annotations

import re
from datetime import date
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from posaoradar.dedupe import url_hash_id
from posaoradar.models import RawJob, Sector
from posaoradar.normalize import normalize_text, parse_dmy
from posaoradar.sources.base import ParseError, SourceAdapter
from posaoradar.sources.common import clean, looks_like_job_contest, page_text

DETAIL_CHARS = 30000
_DATE_LINE = re.compile(r"^\d{1,2}\.\d{1,2}\.\d{4}\.?\s*(?:godin\w*)?\.?$")
_ATTACHMENT_WORDS = ("obrazac", "spisak", "lista", "resenje", "zakljucak")


def _city_job(
    source: str,
    source_id: str,
    url: str,
    title: str,
    *,
    employer: str,
    place: str,
    published: date | None = None,
) -> RawJob:
    return RawJob(
        source=source,
        source_id=source_id,
        url=url,
        title=title,
        employer=employer,
        location_text=place,
        published=published,
        sector=Sector.PUBLIC,
        city_page=True,
    )


class _CityAdapter(SourceAdapter):
    """Shared behaviour: detail from a PDF or an item page, and the job-contest title filter."""

    has_detail = True
    detail_decides = True

    def wants_detail(self, raw: RawJob) -> bool:
        return looks_like_job_contest(raw.title)

    def enrich(self, raw: RawJob) -> RawJob:
        path = urlsplit(raw.url).path.lower()
        if path.endswith((".docx", ".doc")):
            return raw  # Word files are not read: the title alone has to decide
        if path.endswith(".pdf"):
            raw.description = self.fetcher.get_pdf_text(raw.url)[:DETAIL_CHARS]
        else:
            raw.description = page_text(self.fetcher.get(raw.url))[:DETAIL_CHARS]
        return raw


# --- Šabac -----------------------------------------------------------------------------------


def parse_sabac(html: str, base_url: str) -> list[RawJob]:
    """Dated blocks: a ``04.09.2026. године`` paragraph, then links to the files of that day."""
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    current = None
    saw_date = False
    for paragraph in soup.find_all("p"):
        text = clean(paragraph.get_text())
        if _DATE_LINE.match(normalize_text(text)):
            current = parse_dmy(text)
            saw_date = True
            continue
        if current is None:
            continue
        for link in paragraph.find_all("a"):
            title = clean(link.get_text())
            title_n = normalize_text(title)
            if "konkurs" not in title_n or title_n.startswith(_ATTACHMENT_WORDS):
                continue
            href = str(link.get("href") or "")
            url = urljoin(base_url, href) if href.startswith(("http", "/")) else base_url
            jobs.append(
                _city_job(
                    "grad_sabac",
                    f"{current:%Y%m%d}-{url_hash_id(f'{title}|{href}')}",
                    url,
                    title,
                    employer="Град Шабац",
                    place="Шабац",
                    published=current,
                )
            )
    if not saw_date:
        raise ParseError("Šabac page without dated blocks")
    return jobs


class GradSabacAdapter(_CityAdapter):
    name = "grad_sabac"

    def fetch(self) -> list[RawJob]:
        url = self.option_str("url")
        return parse_sabac(self.fetcher.get(url), url)


# --- Novi Sad --------------------------------------------------------------------------------


def parse_novi_sad(html: str, base_url: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    for row in soup.select("div.views-row"):
        link = row.select_one("div.views-field-title a")
        stamp = row.select_one("div.views-field-created")
        if link is None or stamp is None or not link.get("href"):
            raise ParseError("Novi Sad row without a title link or a date")
        href = str(link["href"])
        job = _city_job(
            "grad_novi_sad",
            urlsplit(href).path.rstrip("/").split("/")[-1],
            urljoin(base_url, href),
            clean(link.get_text()),
            employer="Град Нови Сад",
            place="Novi Sad",
            published=parse_dmy(stamp.get_text()),
        )
        jobs.append(job)
    return jobs


class GradNoviSadAdapter(_CityAdapter):
    name = "grad_novi_sad"

    def fetch(self) -> list[RawJob]:
        """The newest ``max_pages`` pages (12 rows each, ``?page=`` is 0-based). The host asks for
        10 s between requests; ``runtime.yaml`` sets that delay."""
        url = self.option_str("url")
        found: dict[str, RawJob] = {}
        for number in range(self.option_int("max_pages", 2)):
            params = {"page": str(number)} if number else None
            rows = parse_novi_sad(self.fetcher.get(url, params), url)
            if not rows:
                break
            for job in rows:
                found.setdefault(job.source_id, job)
        if not found:
            raise ParseError("Novi Sad contest page without rows")
        return list(found.values())


# --- Belgrade --------------------------------------------------------------------------------

_BELGRADE_ID = re.compile(r"/a(\d+)/")


def parse_beograd(html: str, base_url: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    for card in soup.select("a.simple-news-card__link"):
        href = str(card.get("href") or "")
        match = _BELGRADE_ID.search(href)
        title_tag = card.select_one(".simple-news-card__title")
        if match is None or title_tag is None:
            raise ParseError("Beograd card without an id or a title")
        office = card.select_one(".simple-news-card__subtitle")
        employer = "Град Београд"
        if office is not None and clean(office.get_text()):
            employer = f"{employer}, {clean(office.get_text())}"
        stamp = card.select_one(".news-card__time")
        job = _city_job(
            "grad_beograd",
            match.group(1),
            urljoin(base_url, href),
            clean(title_tag.get_text()),
            employer=employer,
            place="Београд",
            published=parse_dmy(stamp.get_text()) if stamp else None,
        )
        jobs.append(job)
    return jobs


class GradBeogradAdapter(_CityAdapter):
    name = "grad_beograd"

    def fetch(self) -> list[RawJob]:
        """One page of 32 cards (no pagination found). The TLS chain of the site is incomplete at
        times; ``runtime.yaml`` names the bundled intermediate certificate for this host."""
        url = self.option_str("url")
        jobs = parse_beograd(self.fetcher.get(url), url)
        if not jobs:
            raise ParseError("Beograd page without cards")
        return jobs


# --- Loznica ---------------------------------------------------------------------------------


def parse_loznica(html: str, base_url: str) -> list[RawJob]:
    """A table: number, title, date received, file number, file link (109 rows over all years)."""
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    for row in soup.select("tr"):
        cells = row.find_all("td")
        if len(cells) < 5:
            continue
        number = clean(cells[0].get_text()).rstrip(".")
        published = parse_dmy(cells[2].get_text())
        link = cells[4].find("a")
        if not number.isdigit() or published is None:
            continue
        href = str(link.get("href")) if link is not None and link.get("href") else base_url
        jobs.append(
            _city_job(
                "grad_loznica",
                f"{published.year}-{number}",
                urljoin(base_url, href),
                clean(cells[1].get_text()),
                employer="Град Лозница",
                place="Лозница",
                published=published,
            )
        )
    return jobs


class GradLoznicaAdapter(_CityAdapter):
    name = "grad_loznica"

    def fetch(self) -> list[RawJob]:
        url = self.option_str("url")
        jobs = parse_loznica(self.fetcher.get(url), url)
        if not jobs:
            raise ParseError("Loznica page without table rows")
        return jobs
