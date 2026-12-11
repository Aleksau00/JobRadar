"""Manual smoke test of the M2 sources against the live sites. Not part of the test suite.

Each adapter's ``fetch()`` runs once (listing pages only; the NSZ PDF adapter reads just the
newest issue), through the polite client: robots.txt is obeyed and a host gets at most one request
per 2 s (novisad.rs: one per 10 s). Nothing is written except the optional ``--dump`` file, which
holds the classifier's verdict per ad for labelling the golden set. From the repository root:

    $env:PYTHONPATH = "scraper"; python scraper/scripts/smoke_m2.py [--dump verdicts.tsv] [name ...]
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from posaoradar.classify import Classifier
from posaoradar.config import load_config
from posaoradar.http import FetchError, PoliteClient
from posaoradar.models import RawJob
from posaoradar.sources import build_adapters
from posaoradar.sources.base import ParseError

M2_SOURCES = (
    "startit", "nsz_poslovi_pdf", "grad_sabac", "grad_novi_sad", "grad_beograd", "grad_loznica",
    "ite", "karijera_ite", "ats_companies", "moja_prva_plata", "nsz_programmes",
)  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*", default=list(M2_SOURCES))
    parser.add_argument("--dump", type=Path, help="write a TSV of ads and verdicts here")
    args = parser.parse_args()

    config = load_config(Path("config"))
    settings = config.runtime.http.model_copy(update={"repo_url": "(repository not yet published)"})
    client = PoliteClient(settings)
    config.sources["nsz_poslovi_pdf"].options["recent_issues"] = 1
    adapters = build_adapters(config, client, cache_dir=None, today=date.today)
    classifier = Classifier(config.filters)
    rows: list[str] = []
    failures = 0
    for name in args.names:
        try:
            jobs: list[RawJob] = adapters[name].fetch()
        except (FetchError, ParseError) as error:
            failures += 1
            print(f"FAIL  {name}: {error}")
            continue
        print(f"ok    {name}: {len(jobs)} listed")
        for job in jobs:
            result = classifier.classify(job, date.today())
            verdict = result.drop.value if result.drop else f"{result.tier}/{result.category}"
            rows.append(
                "\t".join(
                    [name, job.source_id, job.title, job.employer, job.location_text, verdict]
                )
            )
    client.close()
    if args.dump:
        args.dump.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
