"""Shared fixtures. Tests never touch the network: pages come from ``tests/fixtures``."""

from __future__ import annotations

from pathlib import Path

import pytest

from posaoradar.classify import Classifier
from posaoradar.config import AppConfig, load_config
from tests.golden_support import evaluate_golden, format_report

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
GOLDEN = Path(__file__).resolve().parent / "golden" / "golden.yaml"


@pytest.fixture(scope="session")
def config() -> AppConfig:
    return load_config(REPO_ROOT / "config")


@pytest.fixture(scope="session")
def classifier(config: AppConfig) -> Classifier:
    return Classifier(config.filters)


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    return FIXTURES


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    """Always print the golden-set precision and recall (NFR-10), pass or fail."""
    config = load_config(REPO_ROOT / "config")
    report = evaluate_golden(GOLDEN, Classifier(config.filters))
    terminalreporter.section("golden set")
    terminalreporter.write_line(format_report(report))
