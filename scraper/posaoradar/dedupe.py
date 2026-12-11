"""Stable IDs and cross-source merging (FR-15, FR-16)."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from datetime import datetime, timedelta

from rapidfuzz import fuzz

from posaoradar.models import UNKNOWN_PLACE, JobRecord
from posaoradar.normalize import normalize_text

# HelloWorld and Infostud are one company and share numeric ids (M0: id 768844 resolves on both),
# so both map to one canonical key and merge directly.
_SHARED_ID_SOURCES = frozenset({"helloworld", "infostud"})
_LEGAL_FORMS = re.compile(r"\b(?:d\.?o\.?o\.?|a\.?d\.?|ltd|gmbh|llc|inc|doo|ad)\b\.?")
_GENDER_TAGS = re.compile(r"\b(?:m\s*[fz]|m\s*ž|f\s*m)\b")


def canonical_key(source: str, source_id: str) -> str:
    """Stable identity of one listing: source + the source's own id."""
    if source in _SHARED_ID_SOURCES:
        return f"hwis:{source_id}"
    return f"{source}:{source_id}"


def url_hash_id(url: str) -> str:
    """A source id for listings that have none: 12 hex characters of the URL's SHA-1."""
    return hashlib.sha1(url.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]


def fuzzy_key(title: str, employer: str) -> str:
    """Normalised ``title|employer`` with legal forms and gender tags removed."""
    title_n = _GENDER_TAGS.sub(" ", normalize_text(title))
    employer_n = _LEGAL_FORMS.sub(" ", normalize_text(employer))
    return f"{' '.join(title_n.split())}|{' '.join(employer_n.split())}"


def similarity(a: str, b: str) -> float:
    """0.0 to 1.0, based on the Levenshtein edit distance of the two strings."""
    return float(fuzz.ratio(a, b)) / 100.0


def places_overlap(a: list[str], b: list[str]) -> bool:
    """Same place, or at least one side does not know its place."""
    if UNKNOWN_PLACE in a or UNKNOWN_PLACE in b:
        return True
    return bool(set(a) & set(b))


def find_duplicate(
    key: str,
    places: list[str],
    records: Iterable[JobRecord],
    now: datetime,
    *,
    threshold: float,
    days: int,
) -> JobRecord | None:
    """The best earlier job with a similar title and employer in an overlapping place.

    Only jobs first seen in the last ``days`` days count (FR-16).
    """
    cutoff = now - timedelta(days=days)
    best: JobRecord | None = None
    best_score = 0.0
    for record in records:
        if record.job.first_seen_at < cutoff:
            continue
        if not places_overlap(places, record.job.places):
            continue
        score = similarity(key, record.fuzzy_key)
        if score >= threshold and score > best_score:
            best, best_score = record, score
    return best
