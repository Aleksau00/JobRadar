"""Helpers shared by the M2 adapters: text cleaning, Serbian dates, job-like titles."""

from __future__ import annotations

import json
import re
from datetime import date

from bs4 import BeautifulSoup

from posaoradar.http import Fetcher, FetchError
from posaoradar.normalize import normalize_text

_MONTH_STEMS: tuple[tuple[str, int], ...] = (
    ("jan", 1),
    ("feb", 2),
    ("mart", 3),
    ("apr", 4),
    ("maj", 5),
    ("jun", 6),
    ("jul", 7),
    ("avg", 8),
    ("sep", 9),
    ("okt", 10),
    ("nov", 11),
    ("dec", 12),
)
_LONG_DATE = re.compile(r"(\d{1,2})\.?\s*([a-z]+)\s*(\d{4})")  # "18. oktobar2023." occurs
_JOB_LIKE = re.compile(
    r"radn\w* mest|popunjavanj|prijem (?:u|pripravnik|radnik)|zaposlenj|pripravnik"
    r"|oglas za prijem|stru[cč]n\w* prak"
)
_JSON_STRING = re.compile(r'"((?:[^"\\]|\\.){80,})"')
_TAG = re.compile(r"<[^>]+>")


def clean(text: str) -> str:
    """Collapse all whitespace (including non-breaking spaces) to single spaces."""
    return " ".join(text.split())


def get_with_retry(fetcher: Fetcher, url: str, attempts: int = 3) -> str:
    """GET that retries a ``404``. The Moja prva plata server was seen answering 404 for an
    existing page on every other request (2026-12-11, identical headers), so a 404 there is
    treated as transient. Other errors are not retried here: the polite client already retried
    429 and 5xx."""
    last: FetchError | None = None
    for _ in range(attempts):
        try:
            return fetcher.get(url)
        except FetchError as error:
            if "HTTP 404" not in str(error):
                raise
            last = error
    assert last is not None
    raise last


def parse_long_date(text: str) -> date | None:
    """``28. октобар 2026.`` / ``08. априла 2026.`` (Cyrillic or Latin, any case) to a date."""
    match = _LONG_DATE.search(normalize_text(text))
    if match is None:
        return None
    day, word, year = int(match.group(1)), match.group(2), int(match.group(3))
    for stem, month in _MONTH_STEMS:
        if word.startswith(stem):
            try:
                return date(year, month, day)
            except ValueError:
                return None
    return None


def looks_like_job_contest(title: str) -> bool:
    """Title pre-filter for city and state contest lists (most rows there are grants, plans
    and leases). A cheap guess that only decides whether a detail request is worth making."""
    return _JOB_LIKE.search(normalize_text(title)) is not None


def visible_text(html: str) -> str:
    """The readable text of a page: no scripts, styles or navigation."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("script, style, noscript, nav, header, footer, form"):
        tag.decompose()
    root = soup.select_one("main") or soup.body or soup
    return clean(root.get_text(" "))


def embedded_text(html: str) -> str:
    """Long text strings inside inline ``<script>`` JSON (beograd.rs keeps a contest's full text
    there). Returns them joined, tags removed; empty when there are none."""
    soup = BeautifulSoup(html, "html.parser")
    parts: list[str] = []
    for script in soup.find_all("script"):
        if script.get("src"):
            continue
        for match in _JSON_STRING.finditer(script.get_text()):
            try:
                value = json.loads(f'"{match.group(1)}"')
            except json.JSONDecodeError:
                continue
            if isinstance(value, str):
                text = clean(BeautifulSoup(_TAG.sub(" ", value), "html.parser").get_text(" "))
                if len(text) >= 80:
                    parts.append(text)
    return " ".join(parts)


def page_text(html: str) -> str:
    """Visible text, or the embedded JSON text when the page itself is nearly empty."""
    text = visible_text(html)
    if len(text) >= 300:
        return text
    return clean(f"{text} {embedded_text(html)}")
