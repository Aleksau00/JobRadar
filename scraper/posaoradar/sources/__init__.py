"""Source registry: config name -> adapter class. M2 adds the remaining sources here."""

from __future__ import annotations

from posaoradar.sources.base import SourceAdapter
from posaoradar.sources.helloworld import HelloWorldAdapter
from posaoradar.sources.infostud import InfostudAdapter
from posaoradar.sources.nsz_search import NszSearchAdapter
from posaoradar.sources.suk import SukAdapter

REGISTRY: dict[str, type[SourceAdapter]] = {
    "helloworld": HelloWorldAdapter,
    "infostud": InfostudAdapter,
    "nsz_search": NszSearchAdapter,
    "suk": SukAdapter,
}
