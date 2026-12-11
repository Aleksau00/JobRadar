"""NSZ programme calls (P1): ``/sadrzaji/nzs-konkursi/10``.

These are public calls *to employers* (work-experience and trainee measures, Youth Guarantee),
not job ads (M0 finding 7). A new open call that mentions a programme keyword becomes a
link-only Programme item. Calls whose title ends in ``ЗАТВОРЕН`` (closed) are ignored.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from posaoradar.models import RawJob, Sector
from posaoradar.normalize import compile_terms, matching_terms, normalize_text, parse_dmy
from posaoradar.sources.base import ParseError, SourceAdapter
from posaoradar.sources.common import clean

_ITEM_ID = re.compile(r"/(\d+)/?$")
NSZ_EMPLOYER = "Национална служба за запошљавање"
DEFAULT_KEYWORDS = [
    "strucna praksa",
    "strucne prakse",
    "pripravnistv",
    "garancija za mlade",
    "sticanje prakticnih znanja",
    "sticanja prakticnih znanja",
]


def parse_calls(html: str, keywords: list[str]) -> list[RawJob]:
    """Open calls that match a programme keyword. Raises if the page has no news items at all."""
    soup = BeautifulSoup(html, "html.parser")
    articles = soup.select("article.news-item")
    if not articles:
        raise ParseError("NSZ programme page without news items")
    terms = compile_terms(keywords)
    jobs: list[RawJob] = []
    for article in articles:
        link = article.select_one("h2.news-item-title a")
        if link is None or not link.get("href"):
            raise ParseError("NSZ news item without a title link")
        title = clean(link.get_text())
        title_n = normalize_text(title)
        if "zatvoren" in title_n or not matching_terms(title_n, terms):
            continue
        href = str(link["href"])
        match = _ITEM_ID.search(href)
        if match is None:
            raise ParseError(f"NSZ news link without a numeric id: {href[:80]!r}")
        stamp = article.select_one("p.time-published")
        jobs.append(
            RawJob(
                source="nsz_programmes",
                source_id=match.group(1),
                url=href,
                title=title,
                employer=NSZ_EMPLOYER,
                published=parse_dmy(stamp.get_text()) if stamp else None,
                sector=Sector.PUBLIC,
                programme_source=True,
            )
        )
    return jobs


class NszProgrammesAdapter(SourceAdapter):
    name = "nsz_programmes"
    may_be_empty = True  # every 2026 call is closed, so "no open call" is the normal state

    def fetch(self) -> list[RawJob]:
        base = self.option_str("base_url")
        keywords = [str(k) for k in self.options.get("keywords", DEFAULT_KEYWORDS)]
        html = self.fetcher.get(urljoin(base, "/sadrzaji/nzs-konkursi/10"))
        return parse_calls(html, keywords)
