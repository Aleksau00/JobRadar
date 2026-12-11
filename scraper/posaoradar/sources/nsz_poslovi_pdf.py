"""NSZ weekly "Послови" issue (P1): schools, universities, hospitals and other institutions.

The main channel for informatics-teacher posts. A new issue appears every Wednesday as an 8 MB
PDF. The adapter

1. reads the archive page (cheap) and lists the newest ``recent_issues`` issues;
2. downloads and reads only issues it has not processed before (FR-4, FR-7); the extracted
   candidates are cached in ``cache/nsz_poslovi_pdf.json`` on the data branch;
3. returns the candidate ads of all recent issues, so an ad does not look "missing" a week later.

Candidates are ads whose text contains one of the ``keywords`` (computer science, programming,
IT...). The cache holds at most 600 characters of an ad, with e-mail addresses and phone
numbers removed, never a whole ad (§7.5).

Text shape, per M0 (``pdftotext -enc UTF-8``, non-layout mode)::

    [REGION HEADING]            e.g. ШАБАЦ (the NSZ branch, not always the work place)
    EMPLOYER
    15220 Коцељева, Омладинска 3 тел. ...
    Position (one or more lines)
    УСЛОВИ: ...
    Рок за пријаву 24.12.2026.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from posaoradar.dedupe import url_hash_id
from posaoradar.models import RawJob, Sector
from posaoradar.normalize import (
    compile_terms,
    matching_terms,
    normalize_text,
    parse_dmy,
    sanitize_snippet,
)
from posaoradar.sources.base import ParseError, SourceAdapter
from posaoradar.sources.common import clean

CACHE_FILE = "nsz_poslovi_pdf.json"
DESCRIPTION_CHARS = 600
TITLE_CHARS = 200
MAX_DEADLINE_DAYS = 120  # NSZ prints typos such as a 2028 deadline; such dates are ignored
DEFAULT_KEYWORDS = [
    "racunar",
    "informatic",
    "informatik",
    "informacion",
    "programer",
    "programiranj",
    "softver",
    "=ikt",
    "=it",
    "baz podataka",
    "mrez",
    "web",
]
_ADDRESS = re.compile(r"^\s*(\d{5})\s+([^,\n]{2,40}),")
_ISSUE_LABEL = re.compile(r"Број\s+(\d{3,4}(?:-\d{3,4})?)")
_DEADLINE = re.compile(r"\brok\b[^\d]{0,80}?(\d{1,2}\.\d{1,2}\.\d{4})")
_CONTACT = re.compile(r"@|\bтел\b|\btel\b|e-?mail", re.IGNORECASE)
_SEPARATOR = re.compile(r"^-{3,}$")
_CONDITIONS = re.compile(r"^\s*УСЛОВИ", re.IGNORECASE)


@dataclass(frozen=True)
class IssueLink:
    number: str  # "1226" or "1221-1222"
    published: date
    url: str


@dataclass(frozen=True)
class PdfAd:
    employer: str
    postal_code: str
    city: str
    title: str
    text: str  # the ad without contact lines
    deadline: date | None


def parse_archive(html: str, base_url: str) -> list[IssueLink]:
    """The issue links of the archive page, newest first."""
    soup = BeautifulSoup(html, "html.parser")
    issues: list[IssueLink] = []
    for link in soup.select("a[href$='.pdf']"):
        text = clean(link.get_text())
        label = _ISSUE_LABEL.search(text)
        published = parse_dmy(text)
        if label is None or published is None:
            continue
        issues.append(
            IssueLink(
                number=label.group(1),
                published=published,
                url=urljoin(base_url, str(link["href"])),
            )
        )
    issues.sort(key=lambda issue: issue.published, reverse=True)
    return issues


def _is_heading(line: str) -> bool:
    """A region heading such as ``ШАБАЦ``: short, upper case, no digits."""
    stripped = line.strip()
    return (
        0 < len(stripped) <= 25
        and stripped == stripped.upper()
        and not any(ch.isdigit() for ch in stripped)
        and len(stripped.split()) <= 3
    )


def split_ads(text: str, published: date) -> list[PdfAd]:
    """Split the issue text into ads, anchored on the ``<postal code> <city>, <street>`` lines."""
    lines = [
        line.strip()
        for line in text.splitlines()
        if not _SEPARATOR.match(line.strip())
    ]
    anchors = [i for i, line in enumerate(lines) if _ADDRESS.match(line)]
    starts: list[int] = []
    for anchor in anchors:
        employer_index = anchor - 1
        while employer_index >= 0 and not lines[employer_index]:
            employer_index -= 1
        starts.append(max(employer_index, 0))
    ads: list[PdfAd] = []
    for position, anchor in enumerate(anchors):
        end = starts[position + 1] if position + 1 < len(anchors) else len(lines)
        block = lines[anchor + 1 : end]
        while block and (not block[-1] or _is_heading(block[-1])):
            block.pop()  # the next ad's region heading sits at the end of this block
        match = _ADDRESS.match(lines[anchor])
        if match is None or starts[position] >= anchor:
            continue
        body = [line for line in block if line and not _CONTACT.search(line)]
        title_lines: list[str] = []
        for line in body:
            if _CONDITIONS.match(line):
                break
            title_lines.append(line)
            if len(title_lines) == 3:
                break
        title = clean(" ".join(title_lines))[:TITLE_CHARS]
        if not title:
            continue
        deadline_match = _DEADLINE.search(normalize_text("\n".join(block)))
        deadline = parse_dmy(deadline_match.group(1)) if deadline_match else None
        if deadline is not None and not (
            published <= deadline <= published + timedelta(days=MAX_DEADLINE_DAYS)
        ):
            deadline = None
        ads.append(
            PdfAd(
                employer=lines[starts[position]],
                postal_code=match.group(1),
                city=clean(match.group(2)),
                title=title,
                text=sanitize_snippet("\n".join(body), DESCRIPTION_CHARS),
                deadline=deadline,
            )
        )
    return ads


def ad_to_raw(ad: PdfAd, issue: IssueLink) -> RawJob:
    return RawJob(
        source="nsz_poslovi_pdf",
        source_id=f"{issue.number}-{url_hash_id(f'{ad.employer}|{ad.title}|{ad.postal_code}')}",
        url=issue.url,
        title=ad.title,
        employer=ad.employer,
        location_text=f"{ad.postal_code} {ad.city}",
        published=issue.published,
        deadline=ad.deadline,
        description=ad.text,
        sector=Sector.PUBLIC,
    )


class NszPoslovPdfAdapter(SourceAdapter):
    name = "nsz_poslovi_pdf"
    may_be_empty = True  # a week may have no IT ad; the structure checks below catch breakage

    def _cache_path(self) -> Path | None:
        return self.cache_dir / CACHE_FILE if self.cache_dir is not None else None

    def _load_cache(self) -> dict[str, list[RawJob]]:
        path = self._cache_path()
        if path is None or not path.exists():
            return {}
        stored: dict[str, list[dict[str, object]]] = json.loads(path.read_text(encoding="utf-8"))
        return {
            number: [RawJob.model_validate(item) for item in ads] for number, ads in stored.items()
        }

    def _save_cache(self, cache: dict[str, list[RawJob]]) -> None:
        path = self._cache_path()
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {n: [ad.model_dump(mode="json") for ad in ads] for n, ads in cache.items()}
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    def fetch(self) -> list[RawJob]:
        base = self.option_str("base_url")
        keywords = compile_terms([str(k) for k in self.options.get("keywords", DEFAULT_KEYWORDS)])
        archive = self.fetcher.get(urljoin(base, self.option_str("archive_path")))
        recent = parse_archive(archive, base)[: self.option_int("recent_issues", 4)]
        if not recent:
            raise ParseError("NSZ archive page without issue links")

        cache = self._load_cache()
        cache = {n: ads for n, ads in cache.items() if n in {i.number for i in recent}}
        for issue in recent:
            if issue.number in cache:
                continue  # processed before: no download (FR-4)
            ads = split_ads(self.fetcher.get_pdf_text(issue.url), issue.published)
            if not ads:
                raise ParseError(f"no ads found in NSZ issue {issue.number}: format changed?")
            cache[issue.number] = [
                ad_to_raw(ad, issue)
                for ad in ads
                if matching_terms(normalize_text(f"{ad.title} {ad.text}"), keywords)
            ]
            self._save_cache(cache)
        self._save_cache(cache)
        return [raw for ads in cache.values() for raw in ads]
