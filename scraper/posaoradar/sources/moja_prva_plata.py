"""Moja prva plata (P1): the government's 9-month traineeship programme.

``/pozicije`` shows employers' approved positions without a login, but only while a cycle is
open (it says "no results" now). Nobody has seen the markup of a filled list, so the adapter
does not parse positions (M0 finding 8): it raises one Programme item, "positions are open",
as soon as the page stops saying "no results". The item id is fixed, so one cycle alerts once
(the dedupe memory keeps keys for 90 days, the cycle is yearly).
"""

from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from posaoradar.models import RawJob, Sector
from posaoradar.normalize import normalize_text
from posaoradar.sources.base import ParseError, SourceAdapter
from posaoradar.sources.common import clean, get_with_retry

_HEADING = "prikaz odobrenih pozicija"
_NO_RESULTS = "nisu pronadjeni rezultati"
CYCLE_ID = "positions-open"


def parse_positions_page(html: str, url: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("script, style"):
        tag.decompose()  # forms stay: the "no results" message may sit inside one
    text = normalize_text(clean(soup.get_text(" ")))
    if _HEADING not in text:
        raise ParseError("Moja prva plata /pozicije page without its heading")
    if _NO_RESULTS in text:
        return []
    return [
        RawJob(
            source="moja_prva_plata",
            source_id=CYCLE_ID,
            url=url,
            title="Moja prva plata: employers' positions are open",
            employer="Moja prva plata (Vlada Srbije)",
            sector=Sector.PUBLIC,
            programme_source=True,
        )
    ]


class MojaPrvaPlataAdapter(SourceAdapter):
    name = "moja_prva_plata"
    may_be_empty = True  # no cycle is open most of the year

    def fetch(self) -> list[RawJob]:
        url = urljoin(self.option_str("base_url"), "/pozicije")
        return parse_positions_page(get_with_retry(self.fetcher, url), url)
