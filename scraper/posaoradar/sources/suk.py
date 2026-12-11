"""SUK (P0): state-administration contests from ``suk.gov.rs``.

The contest table is filled by ``POST /get-applications`` (found in M0). The answer is JSON that
wraps HTML table rows: ``[{"recordsCount": N}, {"html": "<tr>..."}]``. No cookie or token is
needed, so no headless browser (ADR-0001). The newest ``max_pages`` pages are scanned and only
rows with the "open" icon are kept (ADR-0002: the server-side ``active`` filter stopped working).
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from posaoradar.models import RawJob, Sector
from posaoradar.normalize import parse_dmy
from posaoradar.sources.base import ParseError, SourceAdapter

_CONTEST_ID = re.compile(r"/konkurs/\d+/([0-9a-f]+)")
NO_POSITION_TITLE = "Конкурс за запошљавање"
_DESCRIPTION = re.compile(r"Опис посла:\s*(.*?)\s*Услови:\s*(.*?)\s*Место рада:", re.DOTALL)


def _clean(text: str) -> str:
    return " ".join(text.split())


def parse_response(body: str) -> tuple[int, str]:
    """(total number of contests, concatenated HTML rows) from the JSON answer."""
    try:
        data: Any = json.loads(body)
        count = int(data[0]["recordsCount"])
        html = "".join(str(item["html"]) for item in data[1:] if "html" in item)
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as error:
        raise ParseError(f"unexpected SUK response: {error}") from error
    return count, html


def parse_rows(rows_html: str, base_url: str) -> list[RawJob]:
    soup = BeautifulSoup(f"<table>{rows_html}</table>", "html.parser")
    jobs: list[RawJob] = []
    for row in soup.select("tr"):
        cells = row.select("td")
        if len(cells) < 8:
            raise ParseError(f"SUK row with {len(cells)} cells, expected 8")
        if row.select_one("i.inactive-app") is not None:
            continue  # a closed contest
        link = row.select_one("a.app-more")
        match = _CONTEST_ID.search(str(link.get("href", ""))) if link else None
        if link is None or match is None:
            raise ParseError("SUK row without a contest link")
        organ = _clean(cells[2].get_text())
        position = _clean(cells[3].get_text())
        jobs.append(
            RawJob(
                source="suk",
                source_id=match.group(1),
                url=urljoin(base_url, str(link["href"])),
                title=position or NO_POSITION_TITLE,
                employer=organ,
                published=parse_dmy(cells[4].get_text()),
                deadline=parse_dmy(cells[5].get_text()),
                sector=Sector.PUBLIC,
            )
        )
    return jobs


def parse_detail(html: str, raw: RawJob) -> RawJob:
    """Contest type (public or internal), job description, conditions and work place."""
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.select_one("p.paragraph strong.uppercase")
    text = _clean(soup.get_text(" ", strip=True))
    parts: list[str] = [_clean(heading.get_text())] if heading else []
    found = _DESCRIPTION.search(text)
    if found:
        parts += [found.group(1), found.group(2)]
    raw.description = "\n".join(parts)
    for strong in soup.find_all("strong"):
        if strong.get_text().strip().startswith("Место рада") and strong.next_sibling is not None:
            place = _clean(str(strong.next_sibling))
            if place:
                raw.location_text = place
            break
    return raw


class SukAdapter(SourceAdapter):
    name = "suk"
    has_detail = True

    def fetch(self) -> list[RawJob]:
        base = self.option_str("base_url")
        size = self.option_int("page_size", 10)
        max_pages = self.option_int("max_pages", 10)
        url = urljoin(base, "/get-applications")
        by_id: dict[str, RawJob] = {}
        for number in range(1, max_pages + 1):
            # No "filters[active]": the M0 spike used it, but on 2026-12-11 the same request
            # answered 0 contests, while the unfiltered list shows the open ones among the newest
            # rows. So scan the newest pages and keep the rows marked as open (parse_rows).
            body = self.fetcher.post_form(
                url, {"pageSize": str(size), "pageNumber": str(number)}
            )
            total, rows_html = parse_response(body)
            for job in parse_rows(rows_html, base):
                by_id.setdefault(job.source_id, job)
            if number * size >= total or not rows_html:
                break
        return list(by_id.values())

    def enrich(self, raw: RawJob) -> RawJob:
        return parse_detail(self.fetcher.get(raw.url), raw)
