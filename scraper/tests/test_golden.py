"""The matching rules, scored against the labelled golden set (AGENTS.md: never get worse)."""

from __future__ import annotations

from posaoradar.classify import Classifier
from tests.conftest import GOLDEN
from tests.golden_support import GoldenReport, evaluate_golden


def _report(classifier: Classifier) -> GoldenReport:
    return evaluate_golden(GOLDEN, classifier)


def test_golden_recall_meets_nfr4(classifier: Classifier) -> None:
    assert _report(classifier).recall >= 0.95


def test_golden_sound_alert_precision_meets_nfr4(classifier: Classifier) -> None:
    assert _report(classifier).sound_precision >= 0.80


def test_golden_every_label_is_reproduced(classifier: Classifier) -> None:
    """Stricter than NFR-4: today every label matches. A change that breaks one must be a
    conscious decision (fix the rule, or fix the label and say why in the commit)."""
    mismatches = _report(classifier).mismatches
    assert [m.entry_id for m in mismatches] == []


def test_golden_set_covers_cyrillic_and_latin(classifier: Classifier) -> None:
    results = _report(classifier).results
    titles = [r.title for r in results]
    assert any("Радно место" in t for t in titles)
    assert any("Data Engineer" in t for t in titles)
