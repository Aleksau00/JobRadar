"""The whole run: pipeline logic with fake adapters, then the CLI end to end on fixtures."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from posaoradar.__main__ import main
from posaoradar.config import AppConfig, load_config
from posaoradar.http import FetchError
from posaoradar.models import Feed, Job, Meta, RawJob, State
from posaoradar.notify import DisabledNotifier, RecordingNotifier
from posaoradar.offline import FixtureFetcher
from posaoradar.pipeline import run_pipeline
from posaoradar.sources.base import SourceAdapter
from posaoradar.store import build_feed, build_meta, load_state, save_all
from tests.conftest import FIXTURES, REPO_ROOT
from tests.helpers import NOW, make_raw


class FakeAdapter(SourceAdapter):
    name = "helloworld"
    has_detail = True

    def __init__(self, listing: Callable[[], list[RawJob]]) -> None:
        super().__init__(FixtureFetcher(FIXTURES), {})
        self._listing = listing
        self.enriched: list[str] = []
        self.fail_enrich = False

    def fetch(self) -> list[RawJob]:
        return self._listing()

    def enrich(self, raw: RawJob) -> RawJob:
        self.enriched.append(raw.source_id)
        if self.fail_enrich:
            raise FetchError("detail page missing")
        raw.description = "Detailed text mentioning Java and Python."
        return raw


def only_helloworld(config: AppConfig) -> AppConfig:
    sources = {n: s for n, s in config.sources.items() if n == "helloworld"}
    return config.model_copy(update={"sources": sources})


def test_first_run_records_then_second_run_alerts_only_for_new_jobs(config: AppConfig) -> None:
    config = only_helloworld(config)
    listing = [make_raw(source_id="1")]
    adapter = FakeAdapter(lambda: list(listing))
    state, notifier = State(), RecordingNotifier()

    first = run_pipeline(config, {"helloworld": adapter}, state, notifier, NOW)
    assert first.sources[0].first_run
    assert notifier.jobs == []

    listing.append(make_raw(source_id="2", title="Junior Python Developer", employer="Other"))
    later = NOW + timedelta(minutes=35)
    second = run_pipeline(config, {"helloworld": adapter}, state, notifier, later)
    assert second.sources[0].created == 1
    assert [j.id for j in notifier.jobs] == ["helloworld-2"]
    assert state.jobs["helloworld-2"].job.pushed
    assert adapter.enriched == ["1", "2"]  # detail pages only for items that were new

    third = run_pipeline(
        config, {"helloworld": adapter}, state, notifier, later + timedelta(minutes=35)
    )
    assert third.pushed == []  # nothing is sent twice


def test_sources_not_yet_due_are_skipped_unless_forced(config: AppConfig) -> None:
    config = only_helloworld(config)
    adapter = FakeAdapter(lambda: [make_raw()])
    state = State()
    run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), NOW)
    soon = NOW + timedelta(minutes=5)
    skipped = run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), soon)
    assert skipped.sources[0].status == "skipped"
    forced = run_pipeline(
        config, {"helloworld": adapter}, state, RecordingNotifier(), soon, force=True
    )
    assert forced.sources[0].status == "ok"
    only_other = run_pipeline(
        config, {"helloworld": adapter}, state, RecordingNotifier(), soon, force=True, only={"suk"}
    )
    assert only_other.sources == []


def test_a_failing_source_never_blocks_the_others_or_closes_jobs(config: AppConfig) -> None:
    adapters = {
        "helloworld": FakeAdapter(lambda: [make_raw()]),
        "infostud": FakeAdapter(lambda: (_ for _ in ()).throw(FetchError("down"))),
    }
    config = config.model_copy(
        update={"sources": {n: s for n, s in config.sources.items() if n in adapters}}
    )
    state, notifier = State(), RecordingNotifier()
    report = run_pipeline(config, adapters, state, notifier, NOW)
    statuses = {s.name: s.status for s in report.sources}
    assert statuses == {"helloworld": "ok", "infostud": "failed"}
    assert state.sources["infostud"].consecutive_failures == 1
    assert state.sources["infostud"].last_error == "down"

    for i in range(1, 4):  # two more failures: a System alert on the third, jobs stay open
        report = run_pipeline(
            config, adapters, state, notifier, NOW + timedelta(hours=i), force=True
        )
    assert len(notifier.system) == 1
    assert "infostud is failing" in notifier.system[0][0]
    assert all(r.job.status.value == "open" for r in state.jobs.values())


def test_zero_items_after_a_healthy_history_counts_as_a_failure(config: AppConfig) -> None:
    config = only_helloworld(config)
    listing = [make_raw(source_id=str(i), employer=f"E{i}" * 3) for i in range(5)]
    adapter = FakeAdapter(lambda: list(listing))
    state, notifier = State(), RecordingNotifier()
    run_pipeline(config, {"helloworld": adapter}, state, notifier, NOW)
    listing.clear()
    for i in range(1, 5):
        report = run_pipeline(
            config, {"helloworld": adapter}, state, notifier, NOW + timedelta(hours=i), force=True
        )
        assert report.sources[0].status == "failed"
    assert all(r.job.status.value == "open" for r in state.jobs.values())  # no false closing


def test_a_missing_detail_page_does_not_block_the_listing(config: AppConfig) -> None:
    config = only_helloworld(config)
    adapter = FakeAdapter(lambda: [make_raw()])
    adapter.fail_enrich = True
    state = State()
    report = run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), NOW)
    assert report.sources[0].created == 1


def test_item_dropped_after_its_detail_page_is_remembered(config: AppConfig) -> None:
    config = only_helloworld(config)

    class Elsewhere(FakeAdapter):
        def enrich(self, raw: RawJob) -> RawJob:
            self.enriched.append(raw.source_id)
            raw.location_text = "Niš"
            return raw

    adapter = Elsewhere(lambda: [make_raw(location_text="")])
    state = State()
    first = run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), NOW)
    assert first.sources[0].dropped == 1
    run_pipeline(
        config,
        {"helloworld": adapter},
        state,
        RecordingNotifier(),
        NOW + timedelta(hours=1),
        force=True,
    )
    assert adapter.enriched == ["1"]  # the detail page was fetched once, not every run


def test_detail_cap_defers_the_rest_to_the_next_run(config: AppConfig) -> None:
    config = only_helloworld(config)
    run = config.runtime.run.model_copy(update={"max_enrich_per_run": 1})
    config = config.model_copy(update={"runtime": config.runtime.model_copy(update={"run": run})})
    listing = [
        make_raw(source_id=str(i), employer=hashlib.sha1(str(i).encode()).hexdigest()[:12])
        for i in (1, 2)
    ]
    adapter = FakeAdapter(lambda: list(listing))
    state = State()
    run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), NOW)
    assert len(state.jobs) == 1
    run_pipeline(
        config,
        {"helloworld": adapter},
        state,
        RecordingNotifier(),
        NOW + timedelta(hours=1),
        force=True,
    )
    assert len(state.jobs) == 2


def test_undelivered_alerts_are_retried_on_the_next_run(config: AppConfig) -> None:
    config = only_helloworld(config)
    listing = [make_raw(source_id="1")]
    adapter = FakeAdapter(lambda: list(listing))
    state = State()
    run_pipeline(config, {"helloworld": adapter}, state, DisabledNotifier(), NOW)  # first run
    listing.append(make_raw(source_id="2", title="Junior Python Developer", employer="Other"))
    down = run_pipeline(
        config,
        {"helloworld": adapter},
        state,
        DisabledNotifier(),
        NOW + timedelta(hours=1),
        force=True,
    )
    assert down.push_failed == 1
    assert state.jobs["helloworld-2"].push_pending
    notifier = RecordingNotifier()
    up = run_pipeline(
        config, {"helloworld": adapter}, state, notifier, NOW + timedelta(hours=2), force=True
    )
    assert up.pushed == ["helloworld-2"]
    assert not state.jobs["helloworld-2"].push_pending


def test_flood_sends_one_system_alert_instead_of_many_pushes(config: AppConfig) -> None:
    config = only_helloworld(config)
    listing: list[RawJob] = []
    adapter = FakeAdapter(lambda: list(listing))
    state, notifier = State(), RecordingNotifier()
    run_pipeline(config, {"helloworld": adapter}, state, notifier, NOW)  # first run, empty
    listing += [
        make_raw(source_id=str(i), employer=hashlib.sha1(str(i).encode()).hexdigest()[:12])
        for i in range(40)
    ]
    report = run_pipeline(
        config, {"helloworld": adapter}, state, notifier, NOW + timedelta(hours=1), force=True
    )
    assert report.sources[0].flood
    assert notifier.jobs == []
    assert "many new jobs" in notifier.system[0][0]


# --- store and CLI ---------------------------------------------------------------------------


def run_cli(data_dir: Path, now: datetime, *extra: str) -> int:
    return main(
        [
            "run", "--data-dir", str(data_dir), "--config-dir", str(REPO_ROOT / "config"),
            "--fixtures", str(FIXTURES), "--now", now.isoformat(), "--force", *extra,
        ]
    )  # fmt: skip


def test_cli_end_to_end_on_fixtures_writes_valid_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(tmp_path, NOW) == 0
    out = capsys.readouterr().out
    assert "first run: recorded, no alerts" in out

    feed = Feed.model_validate_json((tmp_path / "public" / "jobs.json").read_text("utf-8"))
    meta = Meta.model_validate_json((tmp_path / "public" / "meta.json").read_text("utf-8"))
    state = load_state(tmp_path)
    assert {j.id for j in feed.jobs} >= {"helloworld-770626", "infostud-769304", "infostud-770552"}
    assert feed.schema_version == meta.schema_version == 1
    assert set(meta.sources) == {
        n for n, c in load_config(REPO_ROOT / "config").sources.items() if c.enabled
    }
    assert all(s.consecutive_failures == 0 for s in meta.sources.values())
    assert len(state.jobs) == len(feed.jobs)
    yettel = next(j for j in feed.jobs if j.id == "infostud-769304")
    assert yettel.tier.value == "core" and yettel.level.value == "intern"
    assert yettel.pushed is False  # the first run never pushes
    raw_text = (tmp_path / "public" / "jobs.json").read_text("utf-8")
    assert "@" not in raw_text.replace("@type", "")  # no e-mail addresses in the public feed
    assert all(len(j.snippet) <= 280 for j in feed.jobs)


def test_cli_second_run_is_stable_and_dry_run_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(tmp_path, NOW) == 0
    before = (tmp_path / "state.json").read_text("utf-8")
    assert run_cli(tmp_path, NOW + timedelta(hours=1)) == 0
    after = json.loads((tmp_path / "state.json").read_text("utf-8"))
    assert after["jobs"].keys() == json.loads(before)["jobs"].keys()
    capsys.readouterr()

    dry = tmp_path / "dry"
    assert run_cli(dry, NOW, "--dry-run") == 0
    assert "dry run: nothing written" in capsys.readouterr().out
    assert not dry.exists()


def test_cli_rejects_a_time_without_a_zone(tmp_path: Path) -> None:
    code = main(
        [
            "run",
            "--data-dir",
            str(tmp_path),
            "--fixtures",
            str(FIXTURES),
            "--now",
            "2026-12-11T12:00:00",
        ]
    )
    assert code == 2


def test_cli_only_option_limits_the_sources(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(tmp_path, NOW, "--only", "suk") == 0
    out = capsys.readouterr().out
    assert "suk" in out and "helloworld" not in out


def test_store_round_trip_and_feed_window(config: AppConfig, tmp_path: Path) -> None:
    config = only_helloworld(config)
    adapter = FakeAdapter(lambda: [make_raw(deadline=NOW.date())])
    state = State()
    run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), NOW)
    later = NOW + timedelta(days=2)
    run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), later, force=True)
    assert state.jobs["helloworld-1"].job.status.value == "closed"
    save_all(
        tmp_path,
        state,
        build_feed(state, later, 7),
        build_meta(state, later, "https://run.invalid/1"),
    )
    assert [j.id for j in build_feed(load_state(tmp_path), later, 7).jobs] == ["helloworld-1"]
    assert build_feed(state, later + timedelta(days=8), 7).jobs == []  # closed more than 7 days ago
    assert load_state(tmp_path / "missing").jobs == {}
    assert (
        json.loads((tmp_path / "public" / "meta.json").read_text("utf-8"))["run_url"]
        == "https://run.invalid/1"
    )


# --- M2: every new source in one fixture-based run -------------------------------------------


def test_cli_end_to_end_with_every_m2_source(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The saved pages are weeks old, so the recency window is switched off in a config copy."""
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    for path in (REPO_ROOT / "config").glob("*.yaml"):
        lines = path.read_text(encoding="utf-8").splitlines()
        kept = [line for line in lines if "only_recent_days" not in line]
        (config_dir / path.name).write_text("\n".join(kept) + "\n", encoding="utf-8")
    data_dir = tmp_path / "data"
    code = main(
        [
            "run", "--data-dir", str(data_dir), "--config-dir", str(config_dir),
            "--fixtures", str(FIXTURES), "--now", NOW.isoformat(), "--force",
        ]
    )  # fmt: skip
    assert code == 0
    out = capsys.readouterr().out
    for name in ("startit", "nsz_poslovi_pdf", "grad_sabac", "grad_novi_sad", "grad_beograd",
                 "grad_loznica", "ite", "karijera_ite", "ats_companies", "moja_prva_plata",
                 "nsz_programmes", "page_watch"):  # fmt: skip
        assert name in out
    assert "FAILED" not in out

    feed = Feed.model_validate_json((data_dir / "public" / "jobs.json").read_text("utf-8"))
    by_source: dict[str, list[str]] = {}
    for job in feed.jobs:
        by_source.setdefault(job.sources[0].source, []).append(job.id)
    assert len(by_source["startit"]) >= 7
    assert any(job.tier.value == "core" for job in feed.jobs if job.sources[0].source == "startit")
    assert {"ats_companies", "ite", "karijera_ite", "nsz_poslovi_pdf"} <= set(by_source)
    pharmacy = next(j for j in feed.jobs if j.sources[0].source == "nsz_poslovi_pdf")
    assert pharmacy.places == ["beograd"] and pharmacy.category is not None
    symphony = [j for j in feed.jobs if j.sources[0].source == "ats_companies"]
    assert all(j.places == ["unknown"] and j.tier.value == "list_only" for j in symphony)
    programmes = [j for j in feed.jobs if j.opportunity_type.value == "programme"]
    assert programmes and all(j.tier.value == "core" for j in programmes)

    assert (data_dir / "cache" / "nsz_poslovi_pdf.json").exists()  # processed issues are cached
    assert (data_dir / "cache" / "page_watch.json").exists()  # the page baseline is stored
    raw_text = (data_dir / "public" / "jobs.json").read_text("utf-8")
    assert "@" not in raw_text.replace("@type", "") and "000/000" not in raw_text
    assert all(len(j.snippet) <= 280 for j in feed.jobs)

    # A second run is stable: nothing new, nothing closed, no PDF downloaded again.
    before = (data_dir / "state.json").read_text("utf-8")
    assert main(
        [
            "run", "--data-dir", str(data_dir), "--config-dir", str(config_dir),
            "--fixtures", str(FIXTURES), "--now", (NOW + timedelta(hours=1)).isoformat(), "--force",
        ]
    ) == 0  # fmt: skip
    assert (
        json.loads(before)["jobs"].keys()
        == json.loads((data_dir / "state.json").read_text("utf-8"))["jobs"].keys()
    )


def test_failing_delivery_raises_one_system_alert_and_reports_recovery(config: AppConfig) -> None:
    class JobsDown(RecordingNotifier):
        def send_job(self, job: Job, now: datetime) -> bool:
            del job, now
            return False

    config = only_helloworld(config)
    listing = [make_raw(source_id="1")]
    adapter = FakeAdapter(lambda: list(listing))
    state, down = State(), JobsDown()
    run_pipeline(config, {"helloworld": adapter}, state, down, NOW)  # first run
    listing.append(make_raw(source_id="2", title="Junior Python Developer", employer="Other"))
    for hour in range(1, 6):
        run_pipeline(
            config, {"helloworld": adapter}, state, down, NOW + timedelta(hours=hour), force=True
        )
    assert [title for title, _ in down.system] == ["push delivery is failing"]

    up = RecordingNotifier()
    run_pipeline(config, {"helloworld": adapter}, state, up, NOW + timedelta(hours=6), force=True)
    assert [title for title, _ in up.system] == ["push delivery recovered"]
    assert state.push_failures == 0
