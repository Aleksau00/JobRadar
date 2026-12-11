"""Manual smoke test against the live sites: first page of each P0 source, parsers only.

Not part of the test suite (tests never touch the network) and it writes nothing. It obeys
robots.txt and waits 2 s between requests to one host (about ten requests in all). Run it
from the repository root before going live, and whenever a source breaks:

    $env:PYTHONPATH = "scraper"; python scraper/scripts/smoke.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from posaoradar.config import load_config
from posaoradar.http import FetchError, PoliteClient
from posaoradar.sources import helloworld, infostud, nsz_search, suk
from posaoradar.sources.base import ParseError


def main() -> int:
    config = load_config(Path("config"))
    settings = config.runtime.http.model_copy(update={"repo_url": "(repository not yet published)"})
    client = PoliteClient(settings)
    failures = 0

    def check(label: str, action: object) -> None:
        nonlocal failures
        try:
            count = action() if callable(action) else 0
            print(f"ok    {label}: {count}")
        except (FetchError, ParseError) as error:
            failures += 1
            print(f"FAIL  {label}: {error}")

    hw = config.sources["helloworld"].options
    base = str(hw["base_url"])
    for category in hw["categories"]:
        url = f"{base}{category['path']}"
        check(
            f"helloworld {category['label']}",
            lambda url=url, label=category["label"]: len(
                helloworld.parse_listing(client.get(url, helloworld.SORT_NEWEST), base, label)
            ),
        )
    inf = config.sources["infostud"].options
    for path in inf["pages"]:
        url = f"{inf['base_url']}{path}"
        check(f"infostud {path}", lambda url=url: len(infostud.parse_page(client.get(url)).cards))
    nsz_url = f"{config.sources['nsz_search'].options['base_url']}/employee/jobs/search"
    check("nsz_search page 1", lambda: len(nsz_search.parse_listing(client.get(nsz_url), nsz_url)))
    suk_adapter = suk.SukAdapter(client, {**config.sources["suk"].options, "max_pages": 1})
    check("suk page 1", lambda: len(suk_adapter.fetch()))
    client.close()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
