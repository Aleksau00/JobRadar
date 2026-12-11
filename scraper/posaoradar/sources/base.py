"""The adapter contract (FR-3): ``fetch() -> list[RawJob]``, isolated per source."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from posaoradar.http import Fetcher
from posaoradar.models import RawJob


class ParseError(Exception):
    """A page did not have the shape the adapter expects (the site probably changed)."""


class SourceAdapter(ABC):
    name: str
    has_detail: bool = False  # True if enrich() fetches a detail page
    # True when the listing alone cannot show whether an ad is about IT (city contests: the title
    # is generic and the positions are in the attached PDF). The pipeline then reads the detail
    # of a new listing *before* it applies the "no IT signal" rule (ADR-0005).
    detail_decides: bool = False
    # True for sources that normally list nothing (open programme calls, watched pages). Such an
    # adapter checks the page structure itself, so an empty answer is not a health alarm.
    may_be_empty: bool = False

    def __init__(
        self,
        fetcher: Fetcher,
        options: dict[str, Any],
        cache_dir: Path | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.fetcher = fetcher
        self.options = options
        self.today = today  # the run's date; tests and --now pass their own
        # Folder on the data branch for adapters that must remember something between runs
        # (processed PDF issues, page hashes). None in tests that do not need it.
        self.cache_dir = cache_dir

    def wants_detail(self, raw: RawJob) -> bool:
        """For ``detail_decides`` adapters: is this listing worth a detail request?"""
        del raw
        return True

    @abstractmethod
    def fetch(self) -> list[RawJob]:
        """The complete current listing of the source. Raise on any failure: a partial list
        would make still-open jobs look missing."""

    def enrich(self, raw: RawJob) -> RawJob:
        """Read the detail page of one *new* listing (FR-4). Default: nothing to add."""
        return raw

    def option_str(self, key: str) -> str:
        value = self.options[key]
        if not isinstance(value, str):
            raise TypeError(f"option {key} of {self.name} must be a string")
        return value

    def option_int(self, key: str, default: int) -> int:
        value = self.options.get(key, default)
        if not isinstance(value, int):
            raise TypeError(f"option {key} of {self.name} must be an integer")
        return value
