"""Page watch (FR-6): raise a Programme item when a watched page changes meaningfully.

For each page in ``config/watch.yaml`` the adapter hashes the page's readable text after
removing everything that changes without meaning: scripts, navigation, digits (dates, counters,
years) and whitespace. The hashes live in ``cache/page_watch.json`` on the data branch.

* First look at a page: remember the hash, raise nothing (a baseline, not news).
* Hash differs from the remembered one: raise one item. Its id contains the new hash, so the
  same change alerts once, and the next change alerts again.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from posaoradar.config import WatchConfig
from posaoradar.http import Fetcher
from posaoradar.models import RawJob, Sector
from posaoradar.normalize import normalize_text
from posaoradar.sources.base import SourceAdapter
from posaoradar.sources.common import clean, get_with_retry

log = logging.getLogger(__name__)
CACHE_FILE = "page_watch.json"
_DIGITS = re.compile(r"\d+")


def content_hash(html: str) -> str:
    """Hash of the meaningful text of a page; date-only and whitespace changes do not show."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("script, style, noscript, nav, header, footer, iframe, svg"):
        tag.decompose()
    for tag in soup.select("input[type=hidden]"):
        tag.decompose()  # anti-forgery tokens change on every request
    text = normalize_text(clean(soup.get_text(" ")))
    text = clean(_DIGITS.sub(" ", text))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class PageWatchAdapter(SourceAdapter):
    name = "page_watch"
    may_be_empty = True  # most runs find nothing new

    def __init__(
        self,
        fetcher: Fetcher,
        options: dict[str, Any],
        cache_dir: Path | None = None,
        today: Callable[[], date] = date.today,
        *,
        pages: list[WatchConfig] | None = None,
    ) -> None:
        super().__init__(fetcher, options, cache_dir, today)
        self.pages = pages or []

    def _cache_path(self) -> Path | None:
        return self.cache_dir / CACHE_FILE if self.cache_dir is not None else None

    def _load(self) -> dict[str, dict[str, str]]:
        path = self._cache_path()
        if path is None or not path.exists():
            return {}
        loaded: dict[str, dict[str, str]] = json.loads(path.read_text(encoding="utf-8"))
        return loaded

    def _save(self, memory: dict[str, dict[str, str]]) -> None:
        path = self._cache_path()
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(memory, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        path.write_text(text, encoding="utf-8", newline="\n")

    def fetch(self) -> list[RawJob]:
        memory = self._load()
        today = self.today()
        jobs: list[RawJob] = []
        for page in self.pages:
            digest = content_hash(get_with_retry(self.fetcher, page.url))
            entry = memory.get(page.url)
            if entry is None:
                memory[page.url] = {"hash": digest, "event": "", "detected": ""}
                continue
            if entry["hash"] != digest:
                entry.update(hash=digest, event=digest[:12], detected=today.isoformat())
            if entry["event"]:
                jobs.append(self._item(page, entry["event"], date.fromisoformat(entry["detected"])))
        self._save(memory)
        return jobs

    @staticmethod
    def _item(page: WatchConfig, event: str, detected: date) -> RawJob:
        url_id = hashlib.sha1(page.url.encode("utf-8"), usedforsecurity=False).hexdigest()[:8]
        return RawJob(
            source="page_watch",
            source_id=f"{url_id}-{event}",
            url=page.url,
            title=f"Page changed: {page.name}",
            employer=page.name,
            published=detected,
            sector=Sector.PRIVATE,
            programme_source=True,
        )
