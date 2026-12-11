"""Small builders shared by the tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from posaoradar.models import RawJob

NOW = datetime(2026, 12, 11, 11, 0, tzinfo=UTC)


def make_raw(**overrides: Any) -> RawJob:
    values: dict[str, Any] = {
        "source": "helloworld",
        "source_id": "1",
        "url": "https://example.invalid/1",
        "title": "Junior Java Developer",
        "employer": "Acme d.o.o.",
        "location_text": "Novi Sad",
    }
    values.update(overrides)
    return RawJob(**values)
