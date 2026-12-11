from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from posaoradar.config import AppConfig, load_config, parse_interval_minutes
from posaoradar.normalize import compile_term
from posaoradar.sources import REGISTRY
from tests.conftest import REPO_ROOT


def test_repository_config_is_valid(config: AppConfig) -> None:
    assert len(config.filters.places) == 10
    assert config.companies[0].ats == "lever"
    assert any("mojaprvaplata" in w.url for w in config.watch)


def test_all_terms_compile(config: AppConfig) -> None:
    filters = config.filters
    groups = [t for c in filters.categories.values() for t in (*c.title, *c.exclude)]
    groups += (
        filters.levels.intern
        + filters.levels.junior
        + filters.levels.medior
        + filters.levels.senior
    )
    groups += filters.negative.any + filters.negative.always + filters.internal_contest.terms
    for terms in filters.tech_tags.values():
        groups += terms
    for term in groups:
        compile_term(term)


def test_every_enabled_source_has_an_adapter(config: AppConfig) -> None:
    for name, source in config.sources.items():
        if source.enabled:
            assert name in REGISTRY, f"{name} is enabled but has no adapter"


def test_p0_and_p1_sources_are_enabled_and_joberty_is_not(config: AppConfig) -> None:
    enabled = {n for n, s in config.sources.items() if s.enabled}
    assert {"helloworld", "infostud", "nsz_search", "suk"} <= enabled  # M1
    assert {
        "startit",
        "nsz_poslovi_pdf",
        "grad_sabac",
        "grad_novi_sad",
        "grad_beograd",
        "grad_loznica",
        "ite",
        "karijera_ite",
        "ats_companies",
        "moja_prva_plata",
        "nsz_programmes",
        "page_watch",
    } <= enabled  # M2
    assert "joberty" not in enabled  # P2, after v1


def test_the_ten_places_have_the_verified_postal_codes(config: AppConfig) -> None:
    places = config.filters.places
    assert "15300" in places["loznica"].postal_codes
    assert "11300" not in places["beograd"].postal_codes  # Smederevo
    assert len(places["beograd"].postal_codes) == 100
    assert "21000" in places["novi-sad"].postal_codes


@pytest.mark.parametrize(("text", "minutes"), [("30m", 30), ("2h", 120), ("6h", 360)])
def test_intervals(text: str, minutes: int) -> None:
    assert parse_interval_minutes(text) == minutes


def test_bad_interval_is_rejected() -> None:
    with pytest.raises(ValueError, match="bad interval"):
        parse_interval_minutes("soon")


def test_unknown_keys_are_rejected(tmp_path: Path) -> None:
    for name in ("filters", "sources", "companies", "watch", "runtime"):
        (tmp_path / f"{name}.yaml").write_text(
            (REPO_ROOT / "config" / f"{name}.yaml").read_text("utf-8"), "utf-8"
        )
    sources = (tmp_path / "sources.yaml").read_text("utf-8").replace("every: 30m", "evry: 30m", 1)
    (tmp_path / "sources.yaml").write_text(sources, "utf-8")
    with pytest.raises(ValidationError):
        load_config(tmp_path)


def test_bad_postal_code_and_threshold_order_are_rejected(config: AppConfig) -> None:
    data = config.filters.model_dump(by_alias=True)
    data["places"]["sabac"]["postal_codes"] = ["1500"]
    with pytest.raises(ValidationError, match="bad postal code"):
        type(config.filters).model_validate(data)
    data = config.filters.model_dump(by_alias=True)
    data["scoring"]["possible_score"] = 9
    with pytest.raises(ValidationError, match="possible_score"):
        type(config.filters).model_validate(data)
