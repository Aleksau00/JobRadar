"""An offline ``Fetcher`` that answers from the saved fixtures (no network at all).

Used by ``python -m posaoradar run --fixtures scraper/tests/fixtures`` and by the end-to-end
test. Pages that have no fixture raise ``FetchError``, which is how a missing detail page looks.
Each source has one rule: host suffix, path test and the fixture to answer with. Sources that
paginate answer an empty page for every page after the first.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from posaoradar.http import FetchError

_EMPTY_PAGE = "<html><body></body></html>"
_EMPTY_INFOSTUD = (
    '<html><body><script id="__NEXT_DATA__" type="application/json">'
    '{"props":{"pageProps":{"initialSearchResults":{"totalPrimaryItems":0,"page":2,'
    '"jobs":{"primary":[]}}}}}</script></body></html>'
)
_PDF_ISSUE = "nsz_poslovi_pdf/issue_1226_excerpt.txt"


@dataclass(frozen=True)
class PageRule:
    host_suffix: str
    matches: Callable[[str], bool]
    fixture: str  # file under the fixtures folder, or the literal answer if ``literal`` is set
    empty_after_first: str | None = None  # what pages 2 and up answer, if the source paginates
    literal: bool = False


def _is(path: str) -> Callable[[str], bool]:
    return lambda actual: actual == path


def _starts(prefix: str) -> Callable[[str], bool]:
    return lambda actual: actual.startswith(prefix)


RULES: tuple[PageRule, ...] = (
    PageRule(
        "helloworld.rs",
        _is("/oglasi-za-posao/programiranje"),
        "helloworld/listing_programiranje_sorted_newest_trimmed.html",
    ),
    PageRule(
        "helloworld.rs",
        lambda path: path.startswith("/oglasi-za-posao/") or path == "/prakse",
        _EMPTY_PAGE,
        literal=True,
    ),
    PageRule(
        "infostud.com",
        _is("/oglasi-za-posao-it"),
        "infostud/listing_oglasi-za-posao-it_p1_trimmed.html",
        _EMPTY_INFOSTUD,
    ),
    PageRule(
        "infostud.com",
        _is("/oglasi-za-posao-it-praktikant"),
        "infostud/listing_oglasi-za-posao-it-praktikant_trimmed.html",
        _EMPTY_INFOSTUD,
    ),
    PageRule(
        "nsz.gov.rs",
        _is("/employee/jobs/search"),
        "nsz_search/search_page1_trimmed.html",
        _EMPTY_PAGE,
    ),
    PageRule(
        "nsz.gov.rs",
        _is("/employee/jobs/preview/105157"),
        "nsz_search/detail_preview_105157_trimmed.html",
    ),
    PageRule("suk.gov.rs", _is("/konkurs/170/6b19222108f80"), "suk/contest_detail_trimmed.html"),
    PageRule("startit.rs", _is("/poslovi/"), "startit/listing_poslovi_trimmed.html"),
    PageRule(
        "sabac.rs",
        _starts("/aktuelnosti/javni-i-interni"),
        "grad_sabac/javni-i-interni-konkursi_trimmed.html",
    ),
    PageRule(
        "novisad.rs", _is("/lat/contest"), "grad_novi_sad/contest_p0_trimmed.html", _EMPTY_PAGE
    ),
    PageRule(
        "beograd.rs",
        _is("/cir/gradski-oglasi-i-konkursi"),
        "grad_beograd/gradski-oglasi-i-konkursi_trimmed.html",
    ),
    PageRule(
        "loznica.rs", _starts("/aktuelnosti/konkursi"), "grad_loznica/konkursi_table_trimmed.html"
    ),
    PageRule("www.ite.gov.rs", _starts("/tekst/4051"), "ite/javni-konkursi_trimmed.html"),
    PageRule("karijera.ite.gov.rs", _is("/feed/"), "karijera_ite/feed_trimmed.xml"),
    PageRule(
        "lever.co",
        _is("/v0/postings/symphony"),
        "ats_lever/symphony_eu_postings_trimmed.json",
    ),
    PageRule(
        "euprava.gov.rs",
        lambda path: path in ("/pozicije", "/o-programu"),
        "moja_prva_plata/pozicije_empty_trimmed.html",
    ),
    PageRule(
        "nsz.gov.rs",
        _is("/sadrzaji/nzs-konkursi/10"),
        "nsz_programmes/nzs-konkursi_10_trimmed.html",
    ),
    PageRule(
        "nsz.gov.rs",
        _is("/sadrzaj/pdf-arhiva-poslova/4108"),
        "nsz_poslovi_pdf/archive_2026_trimmed.html",
    ),
)


class FixtureFetcher:
    def __init__(self, fixture_dir: Path) -> None:
        self._dir = fixture_dir
        self.requests: list[str] = []

    def _read(self, relative: str) -> str:
        return (self._dir / relative).read_text(encoding="utf-8")

    def get(self, url: str, params: Mapping[str, str] | None = None) -> str:
        self.requests.append(url)
        parts = urlsplit(url)
        # Pages count from 1 (?page=1), except Novi Sad, whose pager starts at 0.
        first = 0 if parts.netloc.endswith("novisad.rs") else 1
        number = int((params or {}).get("page", str(first))) - first + 1
        for rule in RULES:
            if parts.netloc.endswith(rule.host_suffix) and rule.matches(parts.path):
                if number > 1 and rule.empty_after_first is not None:
                    return rule.empty_after_first
                return rule.fixture if rule.literal else self._read(rule.fixture)
        raise FetchError(f"no fixture for {url}")

    def get_pdf_text(self, url: str) -> str:
        """Any weekly issue answers with the saved excerpt of issue 1226 (the ``#`` lines are the
        fixture's own header, not part of ``pdftotext`` output)."""
        self.requests.append(url)
        if "/PDF_Arhiva_poslova/" not in url:
            raise FetchError(f"no fixture for {url}")
        text = self._read(_PDF_ISSUE)
        return "\n".join(line for line in text.splitlines() if not line.startswith("#"))

    def post_form(self, url: str, data: Mapping[str, str]) -> str:
        self.requests.append(url)
        if urlsplit(url).path == "/get-applications":
            if data.get("pageNumber", "1") == "1":
                return self._read("suk/get-applications_active_p1.json")
            return '[{"recordsCount":8},{"html":""}]'
        raise FetchError(f"no fixture for {url}")
