from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta

from posaoradar.classify import Classification, Classifier
from posaoradar.config import AppConfig, SourceConfig
from posaoradar.dedupe import canonical_key
from posaoradar.lifecycle import (
    IngestResult,
    close_and_prune,
    ingest,
    make_snippet,
    median_items,
    pending_push_ids,
    record_failure,
    record_success,
    source_due,
)
from posaoradar.models import RawJob, SourceState, State, Status, Tier
from tests.helpers import NOW, make_raw

TODAY = date(2026, 12, 11)


def run_source(
    state: State,
    config: AppConfig,
    classifier: Classifier,
    raws: list[RawJob],
    *,
    source: str = "helloworld",
    first_run: bool = False,
    now: datetime = NOW,
) -> IngestResult:
    classified: list[tuple[RawJob, Classification | None]] = []
    for raw in raws:
        known = canonical_key(raw.source, raw.source_id) in {
            k for rec in state.jobs.values() for k in rec.keys
        }
        result = None if known else classifier.classify(raw, TODAY)
        if result is not None and result.drop is not None:
            continue
        classified.append((raw, result))
    present = {canonical_key(r.source, r.source_id) for r in raws}
    return ingest(
        state,
        config.runtime.run,
        source,
        classified,
        present,
        now=now,
        today=now.date(),
        first_run=first_run,
    )


def test_new_job_is_created_and_waits_for_a_push(config: AppConfig, classifier: Classifier) -> None:
    state = State()
    out = run_source(state, config, classifier, [make_raw()])
    assert out.created == ["helloworld-1"]
    assert out.alertable == ["helloworld-1"]
    record = state.jobs["helloworld-1"]
    assert record.push_pending
    assert not record.job.pushed
    assert record.job.status is Status.OPEN
    assert record.job.tier is Tier.CORE
    assert "hwis:1" in state.seen_keys


def test_first_run_records_without_alerts(config: AppConfig, classifier: Classifier) -> None:
    state = State()
    out = run_source(state, config, classifier, [make_raw()], first_run=True)
    assert out.created == ["helloworld-1"]
    assert out.alertable == []
    assert state.jobs["helloworld-1"].first_run_seed
    assert not state.jobs["helloworld-1"].push_pending


def test_known_job_never_alerts_again_and_refreshes_quietly(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw()])
    later = NOW + timedelta(hours=1)
    out = run_source(state, config, classifier, [make_raw(deadline=date(2026, 12, 30))], now=later)
    assert out.created == [] and out.alertable == []
    assert out.updated == ["helloworld-1"]
    job = state.jobs["helloworld-1"].job
    assert job.deadline == date(2026, 12, 30)
    assert job.last_seen_at == later
    assert job.updated_at == later


def test_same_id_on_helloworld_and_infostud_merges_without_a_second_alert(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw(source="helloworld", source_id="768844")])
    out = run_source(
        state,
        config,
        classifier,
        [make_raw(source="infostud", source_id="768844", url="https://infostud.invalid/768844")],
        source="infostud",
    )
    assert out.created == [] and out.alertable == []
    assert out.merged == ["helloworld-768844"]
    sources = [ref.source for ref in state.jobs["helloworld-768844"].job.sources]
    assert sources == ["helloworld", "infostud"]


def test_fuzzy_duplicate_from_another_source_merges(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw(source_id="1")])
    twin = make_raw(
        source="infostud", source_id="999", title="Junior Java Developer ", employer="ACME"
    )
    out = run_source(state, config, classifier, [twin], source="infostud")
    assert out.created == []
    assert out.merged == ["helloworld-1"]
    assert len(state.jobs) == 1
    assert "hwis:999" in state.jobs["helloworld-1"].keys  # one key space for both boards


def test_repost_with_new_id_does_not_alert_again(config: AppConfig, classifier: Classifier) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw(source_id="1")])
    out = run_source(state, config, classifier, [make_raw(source_id="2")])
    assert out.created == [] and out.alertable == []
    assert len(state.jobs) == 1


def test_flood_guard_records_without_individual_pushes(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    raws = [
        make_raw(source_id=str(i), employer=hashlib.sha1(str(i).encode()).hexdigest()[:12])
        for i in range(40)
    ]
    out = run_source(state, config, classifier, raws)
    assert out.flood
    assert len(out.created) == 40
    assert not any(rec.push_pending for rec in state.jobs.values())


def test_list_only_jobs_are_not_alerted(config: AppConfig, classifier: Classifier) -> None:
    state = State()
    out = run_source(state, config, classifier, [make_raw(title="Senior Java Developer")])
    assert out.created == ["helloworld-1"]
    assert out.alertable == []
    assert state.jobs["helloworld-1"].job.tier is Tier.LIST_ONLY


def test_job_closes_after_three_missed_successful_runs(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw()])
    for i in range(1, 4):
        later = NOW + timedelta(hours=i)
        run_source(state, config, classifier, [], now=later)
        closed = close_and_prune(
            state, config.runtime.run, config.sources, now=later, today=later.date()
        )
        assert (closed == ["helloworld-1"]) is (i == 3)
    assert state.jobs["helloworld-1"].job.status is Status.CLOSED
    assert state.jobs["helloworld-1"].closed_at is not None


def test_a_job_still_listed_resets_the_miss_counter(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw()])
    run_source(state, config, classifier, [], now=NOW + timedelta(hours=1))
    run_source(state, config, classifier, [], now=NOW + timedelta(hours=2))
    run_source(state, config, classifier, [make_raw()], now=NOW + timedelta(hours=3))
    assert state.jobs["helloworld-1"].missed_runs["helloworld"] == 0


def test_merged_job_stays_open_while_one_source_lists_it(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw(source_id="5")])
    run_source(
        state, config, classifier, [make_raw(source="infostud", source_id="5")], source="infostud"
    )
    for i in range(1, 5):  # helloworld keeps missing it, infostud keeps listing it
        later = NOW + timedelta(hours=i)
        run_source(state, config, classifier, [], now=later)
        run_source(
            state,
            config,
            classifier,
            [make_raw(source="infostud", source_id="5")],
            source="infostud",
            now=later,
        )
        close_and_prune(state, config.runtime.run, config.sources, now=later, today=later.date())
    assert state.jobs["helloworld-5"].job.status is Status.OPEN


def test_job_closes_when_its_deadline_has_passed(config: AppConfig, classifier: Classifier) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw(deadline=date(2026, 12, 12))])
    later = NOW + timedelta(days=2)
    closed = close_and_prune(
        state, config.runtime.run, config.sources, now=later, today=later.date()
    )
    assert closed == ["helloworld-1"]


def test_closed_job_that_comes_back_is_reopened_quietly(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw()])
    for i in range(1, 4):
        later = NOW + timedelta(hours=i)
        run_source(state, config, classifier, [], now=later)
        close_and_prune(state, config.runtime.run, config.sources, now=later, today=later.date())
    out = run_source(state, config, classifier, [make_raw()], now=NOW + timedelta(hours=5))
    assert out.reopened == ["helloworld-1"]
    assert out.alertable == []
    assert state.jobs["helloworld-1"].job.status is Status.OPEN


def test_sources_that_keep_old_notices_close_jobs_without_deadline(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw(source_id="old", published=date(2026, 11, 1))])
    run_source(
        state,
        config,
        classifier,
        [make_raw(source_id="new", title="Junior Python Developer", published=date(2026, 12, 5))],
    )
    cfgs = {"helloworld": SourceConfig(enabled=True, every="30m", only_recent_days=30)}
    # Both are still listed, so only the 30-day rule can close one: 2026-11-01 + 30 days is past.
    closed = close_and_prune(state, config.runtime.run, cfgs, now=NOW, today=NOW.date())
    assert closed == ["helloworld-old"]


def test_old_closed_jobs_leave_state_and_old_keys_expire(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw(deadline=date(2026, 12, 12))])
    day13 = NOW + timedelta(days=2)
    close_and_prune(state, config.runtime.run, config.sources, now=day13, today=day13.date())
    assert "helloworld-1" in state.jobs  # kept 30 days for the fuzzy window
    much_later = NOW + timedelta(days=100)
    close_and_prune(
        state, config.runtime.run, config.sources, now=much_later, today=much_later.date()
    )
    assert state.jobs == {}
    assert state.seen_keys == {}


def test_pending_pushes_are_listed_oldest_first_and_expire(
    config: AppConfig, classifier: Classifier
) -> None:
    state = State()
    run_source(state, config, classifier, [make_raw(source_id="1")], now=NOW - timedelta(hours=30))
    run_source(
        state,
        config,
        classifier,
        [make_raw(source_id="2", title="Junior Python Developer")],
        now=NOW - timedelta(hours=2),
    )
    run_source(
        state,
        config,
        classifier,
        [make_raw(source_id="3", title="Junior Kotlin Developer")],
        now=NOW - timedelta(hours=1),
    )
    ids = pending_push_ids(state, config.runtime.run, NOW)
    assert ids == ["helloworld-2", "helloworld-3"]
    assert not state.jobs["helloworld-1"].push_pending  # older than 24 h: dropped, not sent late


def test_source_due_respects_interval_and_slack(config: AppConfig) -> None:
    state = State()
    run_cfg = config.runtime.run
    assert source_due(state, run_cfg, "helloworld", 30, NOW)
    state.sources["helloworld"] = SourceState(last_attempt_at=NOW - timedelta(minutes=19))
    assert not source_due(state, run_cfg, "helloworld", 30, NOW)
    state.sources["helloworld"].last_attempt_at = NOW - timedelta(minutes=21)
    assert source_due(state, run_cfg, "helloworld", 30, NOW)


def test_health_alert_after_three_failures_then_recovery() -> None:
    health = SourceState()
    assert not record_failure(health, "boom", NOW, 3)
    assert not record_failure(health, "boom", NOW, 3)
    assert record_failure(health, "boom", NOW, 3)  # third in a row: alert once
    assert not record_failure(health, "boom", NOW, 3)
    assert health.consecutive_failures == 4
    assert record_success(health, 12, NOW)  # recovery is reported
    assert health.consecutive_failures == 0 and health.last_error is None
    assert not record_success(health, 12, NOW)


def test_median_of_recent_counts() -> None:
    health = SourceState()
    assert median_items(health) == 0
    for n in (10, 12, 0, 11):
        record_success(health, n, NOW)
    assert median_items(health) == 10.5


def test_snippet_never_carries_contacts_and_has_a_fallback() -> None:
    raw = make_raw(description="Write code. Contact hr@example.com for details.")
    assert make_snippet(raw) == "Write code."
    assert make_snippet(make_raw(description="")) == "Junior Java Developer - Acme d.o.o."
