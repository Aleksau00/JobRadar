"""The adapter contract (FR-3): ``fetch() -> list[RawJob]``, isolated per source."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from posaoradar.http import Fetcher
from posaoradar.models import RawJob


class ParseError(Exception):
    """A page did not have the shape the adapter expects (the site probably changed)."""


class SourceAdapter(ABC):
    name: str
    has_detail: bool = False  # True if enrich() fetches a detail page

    def __init__(self, fetcher: Fetcher, options: dict[str, Any]) -> None:
        self.fetcher = fetcher
        self.options = options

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
