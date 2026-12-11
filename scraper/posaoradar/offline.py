"""An offline ``Fetcher`` that answers from the saved fixtures (no network at all).

Used by ``python -m posaoradar run --fixtures scraper/tests/fixtures`` and by the end-to-end
test. Pages that have no fixture raise ``FetchError``, which is how a missing detail page looks.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit

from posaoradar.http import FetchError

_EMPTY_PAGE = "<html><body></body></html>"
_EMPTY_INFOSTUD = (
    '<html><body><script id="__NEXT_DATA__" type="application/json">'
    '{"props":{"pageProps":{"initialSearchResults":{"totalPrimaryItems":0,"page":2,'
    '"jobs":{"primary":[]}}}}}</script></body></html>'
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
        path = parts.path
        page = int((params or {}).get("page", "1"))
        if parts.netloc.endswith("helloworld.rs"):
            if path == "/oglasi-za-posao/programiranje":
                return self._read("helloworld/listing_programiranje_sorted_newest_trimmed.html")
            if path.startswith("/oglasi-za-posao/") or path == "/prakse":
                return _EMPTY_PAGE
        if parts.netloc.endswith("infostud.com"):
            names = {
                "/oglasi-za-posao-it": "infostud/listing_oglasi-za-posao-it_p1_trimmed.html",
                "/oglasi-za-posao-it-praktikant": "infostud/listing_oglasi-za-posao-it-praktikant_trimmed.html",  # noqa: E501,
            }
            if path in names:
                return self._read(names[path]) if page == 1 else _EMPTY_INFOSTUD
        fixed_pages = self._fixed_page(parts.netloc, path, page)
        if fixed_pages is not None:
            return fixed_pages
        if parts.netloc.endswith("nsz.gov.rs"):
            if path == "/employee/jobs/search":
                return (
                    self._read("nsz_search/search_page1_trimmed.html") if page == 1 else _EMPTY_PAGE
                )
            if path == "/employee/jobs/preview/105157":
                return self._read("nsz_search/detail_preview_105157_trimmed.html")
        if parts.netloc.endswith("suk.gov.rs") and path == "/konkurs/170/6b19222108f80":
            return self._read("suk/contest_detail_trimmed.html")
        raise FetchError(f"no fixture for {url}")

    def _fixed_page(self, host: str, path: str, page: int) -> str | None:
        """Pages of the M2 sources (one fixture each)."""
        if host.endswith("startit.rs") and path == "/poslovi/":
            return self._read("startit/listing_poslovi_trimmed.html")
        if host.endswith("sabac.rs") and path.startswith("/aktuelnosti/javni-i-interni"):
            return self._read("grad_sabac/javni-i-interni-konkursi_trimmed.html")
        if host.endswith("novisad.rs") and path == "/lat/contest":
            return self._read("grad_novi_sad/contest_p0_trimmed.html") if page == 1 else _EMPTY_PAGE
        if host.endswith("beograd.rs") and path == "/cir/gradski-oglasi-i-konkursi":
            return self._read("grad_beograd/gradski-oglasi-i-konkursi_trimmed.html")
        if host.endswith("loznica.rs") and path.startswith("/aktuelnosti/konkursi"):
            return self._read("grad_loznica/konkursi_table_trimmed.html")
        if host == "www.ite.gov.rs" and path.startswith("/tekst/4051"):
            return self._read("ite/javni-konkursi_trimmed.html")
        if host == "karijera.ite.gov.rs" and path == "/feed/":
            return self._read("karijera_ite/feed_trimmed.xml")
        if host.endswith("lever.co") and path == "/v0/postings/symphony":
            return self._read("ats_lever/symphony_eu_postings_trimmed.json")
        if host.endswith("euprava.gov.rs") and path in ("/pozicije", "/o-programu"):
            return self._read("moja_prva_plata/pozicije_empty_trimmed.html")
        if host.endswith("nsz.gov.rs") and path == "/sadrzaji/nzs-konkursi/10":
            return self._read("nsz_programmes/nzs-konkursi_10_trimmed.html")
        if host.endswith("nsz.gov.rs") and path == "/sadrzaj/pdf-arhiva-poslova/4108":
            return self._read("nsz_poslovi_pdf/archive_2026_trimmed.html")
        return None

    def get_pdf_text(self, url: str) -> str:
        """Any issue answers with the saved excerpt of issue 1226 (the ``#`` lines are the
        fixture's own header, not part of ``pdftotext`` output)."""
        self.requests.append(url)
        if "/PDF_Arhiva_poslova/" not in url:
            raise FetchError(f"no fixture for {url}")
        text = self._read("nsz_poslovi_pdf/issue_1226_excerpt.txt")
        return "\n".join(line for line in text.splitlines() if not line.startswith("#"))

    def post_form(self, url: str, data: Mapping[str, str]) -> str:
        self.requests.append(url)
        if urlsplit(url).path == "/get-applications":
            if data.get("pageNumber", "1") == "1":
                return self._read("suk/get-applications_active_p1.json")
            return '[{"recordsCount":8},{"html":""}]'
        raise FetchError(f"no fixture for {url}")
