"""Loads ``golden/golden.yaml`` and scores the classifier against it."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from posaoradar.classify import Classification, Classifier
from posaoradar.models import RawJob, Sector, Tier, WorkMode

GOLDEN_TODAY = date(2026, 12, 11)


@dataclass
class GoldenResult:
    entry_id: str
    title: str
    expected_drop: bool
    expected_tier: str | None
    expected_category: str | None
    result: Classification

    @property
    def predicted_drop(self) -> bool:
        return self.result.drop is not None

    @property
    def predicted_tier(self) -> str | None:
        return self.result.tier.value if self.result.tier else None

    @property
    def predicted_category(self) -> str | None:
        return self.result.category.value if self.result.category else None


@dataclass
class GoldenReport:
    results: list[GoldenResult] = field(default_factory=list)

    @property
    def relevant(self) -> list[GoldenResult]:
        return [r for r in self.results if not r.expected_drop]

    @property
    def caught(self) -> list[GoldenResult]:
        return [r for r in self.relevant if not r.predicted_drop]

    @property
    def recall(self) -> float:
        return len(self.caught) / len(self.relevant) if self.relevant else 1.0

    @property
    def stored(self) -> list[GoldenResult]:
        return [r for r in self.results if not r.predicted_drop]

    @property
    def precision(self) -> float:
        """Share of stored ads that a human also wanted."""
        wanted = [r for r in self.stored if not r.expected_drop]
        return len(wanted) / len(self.stored) if self.stored else 1.0

    @property
    def sound_alerts(self) -> list[GoldenResult]:
        return [r for r in self.results if r.predicted_tier == Tier.CORE.value]

    @property
    def sound_precision(self) -> float:
        """NFR-4: at least 80% of the Core (sound) alerts must be relevant."""
        right = [r for r in self.sound_alerts if r.expected_tier == Tier.CORE.value]
        return len(right) / len(self.sound_alerts) if self.sound_alerts else 1.0

    @property
    def tier_accuracy(self) -> float:
        right = [r for r in self.caught if r.expected_tier == r.predicted_tier]
        return len(right) / len(self.caught) if self.caught else 1.0

    @property
    def mismatches(self) -> list[GoldenResult]:
        bad: list[GoldenResult] = []
        for r in self.results:
            if r.expected_drop != r.predicted_drop or (
                not r.expected_drop
                and (
                    r.expected_tier != r.predicted_tier
                    or (r.expected_category and r.expected_category != r.predicted_category)
                )
            ):
                bad.append(r)
        return bad


def entry_to_raw(entry: dict[str, Any]) -> RawJob:
    sector = Sector(entry["sector"]) if entry.get("sector") else None
    return RawJob(
        source=entry["source"],
        source_id=str(entry["id"]),
        url=f"https://example.invalid/{entry['id']}",
        title=entry["title"],
        employer=entry.get("employer", ""),
        location_text=entry.get("location", ""),
        description=entry.get("description", ""),
        seniority_hint=entry.get("seniority", ""),
        source_categories=list(entry.get("categories", [])),
        work_mode_hint=WorkMode(entry.get("mode", "unknown")),
        sector=sector,
        programme_source=bool(entry.get("programme_source", False)),
        city_page=bool(entry.get("city_page", False)),
    )


def evaluate_golden(path: Path, classifier: Classifier) -> GoldenReport:
    entries: list[dict[str, Any]] = yaml.safe_load(path.read_text(encoding="utf-8"))
    report = GoldenReport()
    for entry in entries:
        expect = entry["expect"]
        result = classifier.classify(entry_to_raw(entry), GOLDEN_TODAY)
        report.results.append(
            GoldenResult(
                entry_id=entry["id"],
                title=entry["title"],
                expected_drop=bool(expect.get("drop", False)),
                expected_tier=expect.get("tier"),
                expected_category=expect.get("category"),
                result=result,
            )
        )
    return report


def format_report(report: GoldenReport) -> str:
    lines = [
        f"ads: {len(report.results)}  relevant: {len(report.relevant)}  stored: {len(report.stored)}",
        f"recall (relevant ads stored in any tier): {report.recall:.1%}   [NFR-4 target >= 95%]",
        f"precision (stored ads that are relevant): {report.precision:.1%}",
        f"sound-alert precision (Core alerts that are Core): {report.sound_precision:.1%}"
        f"   [NFR-4 target >= 80%]",
        f"tier accuracy (among caught): {report.tier_accuracy:.1%}",
    ]
    for r in report.mismatches:
        lines.append(
            f"  MISMATCH {r.entry_id}: expected "
            f"{'drop' if r.expected_drop else f'{r.expected_tier}/{r.expected_category}'}, got "
            f"{r.result.drop.value if r.result.drop else f'{r.predicted_tier}/{r.predicted_category}'}"
            f" - {r.title[:50]}"
        )
    return "\n".join(lines)
