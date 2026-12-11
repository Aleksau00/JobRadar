"""Source registry: config name -> adapter class, and the factory that builds them."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

from posaoradar.config import AppConfig
from posaoradar.http import Fetcher
from posaoradar.sources.ats import AtsAdapter
from posaoradar.sources.base import SourceAdapter
from posaoradar.sources.city_sites import (
    GradBeogradAdapter,
    GradLoznicaAdapter,
    GradNoviSadAdapter,
    GradSabacAdapter,
)
from posaoradar.sources.helloworld import HelloWorldAdapter
from posaoradar.sources.infostud import InfostudAdapter
from posaoradar.sources.ite import IteAdapter, KarijeraIteAdapter
from posaoradar.sources.moja_prva_plata import MojaPrvaPlataAdapter
from posaoradar.sources.nsz_poslovi_pdf import NszPoslovPdfAdapter
from posaoradar.sources.nsz_programmes import NszProgrammesAdapter
from posaoradar.sources.nsz_search import NszSearchAdapter
from posaoradar.sources.page_watch import PageWatchAdapter
from posaoradar.sources.startit import StartitAdapter
from posaoradar.sources.suk import SukAdapter

REGISTRY: dict[str, type[SourceAdapter]] = {
    "helloworld": HelloWorldAdapter,
    "infostud": InfostudAdapter,
    "nsz_search": NszSearchAdapter,
    "suk": SukAdapter,
    "startit": StartitAdapter,
    "nsz_poslovi_pdf": NszPoslovPdfAdapter,
    "grad_sabac": GradSabacAdapter,
    "grad_novi_sad": GradNoviSadAdapter,
    "grad_beograd": GradBeogradAdapter,
    "grad_loznica": GradLoznicaAdapter,
    "ite": IteAdapter,
    "karijera_ite": KarijeraIteAdapter,
    "ats_companies": AtsAdapter,
    "moja_prva_plata": MojaPrvaPlataAdapter,
    "nsz_programmes": NszProgrammesAdapter,
    "page_watch": PageWatchAdapter,
}


def build_adapters(
    config: AppConfig,
    fetcher: Fetcher,
    *,
    cache_dir: Path | None,
    today: Callable[[], date] = date.today,
) -> dict[str, SourceAdapter]:
    """One adapter per configured source. The ATS and page-watch adapters also get the lists
    from ``companies.yaml`` and ``watch.yaml``."""
    adapters: dict[str, SourceAdapter] = {}
    for name, cls in REGISTRY.items():
        source = config.sources.get(name)
        if source is None:
            continue
        if cls is AtsAdapter:
            adapters[name] = AtsAdapter(
                fetcher, source.options, cache_dir, today, companies=config.companies
            )
        elif cls is PageWatchAdapter:
            adapters[name] = PageWatchAdapter(
                fetcher, source.options, cache_dir, today, pages=config.watch
            )
        else:
            adapters[name] = cls(fetcher, source.options, cache_dir, today)
    return adapters
