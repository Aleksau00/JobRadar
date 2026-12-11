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

    def post_form(self, url: str, data: Mapping[str, str]) -> str:
        self.requests.append(url)
        if urlsplit(url).path == "/get-applications":
            if data.get("pageNumber", "1") == "1":
                return self._read("suk/get-applications_active_p1.json")
            return '[{"recordsCount":8},{"html":""}]'
        raise FetchError(f"no fixture for {url}")
