from __future__ import annotations

from datetime import timedelta

from posaoradar.dedupe import (
    canonical_key,
    find_duplicate,
    fuzzy_key,
    places_overlap,
    similarity,
    url_hash_id,
)
from posaoradar.models import (
    Job,
    JobRecord,
    Level,
    OpportunityType,
    Sector,
    SourceRef,
    Status,
    Tier,
    WorkMode,
)
from tests.helpers import NOW


def record(
    job_id: str, title: str, employer: str, places: list[str], age_days: int = 0
) -> JobRecord:
    seen = NOW - timedelta(days=age_days)
    job = Job(
        id=job_id, title=title, employer=employer, sector=Sector.PRIVATE, places=places,
        category=None, level=Level.UNKNOWN, required_years=None, tier=Tier.CORE,
        opportunity_type=OpportunityType.JOB, employment_type=None, work_mode=WorkMode.UNKNOWN,
        salary=None, deadline=None, first_seen_at=seen, last_seen_at=seen, updated_at=seen,
        status=Status.OPEN, sources=[SourceRef(source="x", url="u", source_id="1")], snippet="",
        tags=[], score=3.0, match_reasons=[], pushed=False,
    )  # fmt: skip
    return JobRecord(job=job, keys=[f"x:{job_id}"], fuzzy_key=fuzzy_key(title, employer))


def test_helloworld_and_infostud_share_one_key() -> None:
    assert canonical_key("helloworld", "768844") == canonical_key("infostud", "768844")
    assert canonical_key("suk", "abc") == "suk:abc"
    assert canonical_key("suk", "1") != canonical_key("nsz_search", "1")


def test_url_hash_is_stable_and_short() -> None:
    assert url_hash_id("https://a.example/x") == url_hash_id("https://a.example/x")
    assert len(url_hash_id("https://a.example/x")) == 12
    assert url_hash_id("https://a.example/x") != url_hash_id("https://a.example/y")


def test_fuzzy_key_ignores_legal_form_gender_tags_case_and_script() -> None:
    a = fuzzy_key("Junior Java Developer (m/ž)", "Acme d.o.o.")
    b = fuzzy_key("JUNIOR JAVA DEVELOPER", "ACME")
    assert a == b
    assert fuzzy_key("Програмер", "Ацме") == fuzzy_key("Programer", "Acme")


def test_similarity_bounds() -> None:
    assert similarity("abc", "abc") == 1.0
    assert similarity("abc", "xyz") == 0.0


def test_places_overlap() -> None:
    assert places_overlap(["beograd"], ["beograd", "novi-sad"])
    assert not places_overlap(["beograd"], ["sabac"])
    assert places_overlap(["unknown"], ["sabac"])


def test_duplicate_found_within_threshold_and_window() -> None:
    existing = record("a", "Junior Java Developer", "Acme", ["beograd"], age_days=3)
    key = fuzzy_key("Junior Java Developer ", "Acme d.o.o.")
    found = find_duplicate(key, ["beograd"], [existing], NOW, threshold=0.9, days=30)
    assert found is existing


def test_no_duplicate_when_places_differ_or_too_old_or_too_different() -> None:
    key = fuzzy_key("Junior Java Developer", "Acme")
    assert (
        find_duplicate(
            key,
            ["sabac"],
            [record("a", "Junior Java Developer", "Acme", ["beograd"])],
            NOW,
            threshold=0.9,
            days=30,
        )
        is None
    )
    old = record("b", "Junior Java Developer", "Acme", ["beograd"], age_days=45)
    assert find_duplicate(key, ["beograd"], [old], NOW, threshold=0.9, days=30) is None
    other = record("c", "Senior Python Engineer", "Other", ["beograd"])
    assert find_duplicate(key, ["beograd"], [other], NOW, threshold=0.9, days=30) is None


def test_best_of_several_candidates_wins() -> None:
    close = record("a", "Junior Java Developer", "Acme", ["beograd"])
    closer = record("b", "Junior Java Developer", "Acme", ["beograd"])
    closer.fuzzy_key = fuzzy_key("Junior Java Developer", "Acme")
    close.fuzzy_key = fuzzy_key("Junior Java Developers", "Acme")
    key = fuzzy_key("Junior Java Developer", "Acme")
    assert find_duplicate(key, ["beograd"], [close, closer], NOW, threshold=0.9, days=30) is closer
