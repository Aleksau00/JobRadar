"""Job lifecycle (FR-15 to FR-18): new vs known, merging, closing, pruning and source health.

All functions here change a ``State`` in memory and touch neither disk nor network.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from posaoradar.classify import Classification
from posaoradar.config import RunSettings, SourceConfig
from posaoradar.dedupe import canonical_key, find_duplicate, fuzzy_key
from posaoradar.models import (
    ALERT_TIERS,
    SNIPPET_MAX,
    Job,
    JobRecord,
    RawJob,
    SourceRef,
    SourceState,
    State,
    Status,
)
from posaoradar.normalize import sanitize_snippet

HISTORY_RUNS = 336  # a week of half-hourly runs


@dataclass
class IngestResult:
    """What one successful source run changed."""

    created: list[str] = field(default_factory=list)
    merged: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    reopened: list[str] = field(default_factory=list)
    alertable: list[str] = field(default_factory=list)  # job ids that now wait for a push
    flood: bool = False
    first_run: bool = False


def make_snippet(raw: RawJob) -> str:
    """At most 280 characters of the ad, without contact details; never the full text."""
    snippet = sanitize_snippet(raw.description)
    if not snippet:
        snippet = " - ".join(part for part in (raw.title, raw.employer) if part)
    return snippet[:SNIPPET_MAX]


def _new_job(raw: RawJob, result: Classification, now: datetime) -> Job:
    assert result.tier is not None  # only called for jobs that were not dropped
    return Job(
        id=f"{raw.source}-{raw.source_id}",
        title=raw.title.strip(),
        employer=raw.employer.strip(),
        sector=result.sector,
        places=result.places,
        category=result.category,
        level=result.level,
        required_years=result.required_years,
        tier=result.tier,
        opportunity_type=result.opportunity_type,
        employment_type=result.employment_type,
        work_mode=result.work_mode,
        salary=result.salary,
        deadline=raw.deadline,
        first_seen_at=now,
        last_seen_at=now,
        updated_at=now,
        status=Status.OPEN,
        sources=[SourceRef(source=raw.source, url=raw.url, source_id=raw.source_id)],
        snippet=make_snippet(raw),
        tags=result.tags,
        score=result.score,
        match_reasons=result.reasons,
        pushed=False,
    )


def key_index(state: State) -> dict[str, str]:
    """canonical key -> job id, for every key of every stored job."""
    return {key: job_id for job_id, rec in state.jobs.items() for key in rec.keys}


def _touch_known(
    record: JobRecord, raw: RawJob, now: datetime, today: date, out: IngestResult
) -> None:
    """A listing we already know: never re-alert (FR-17, FR-19). Refresh quietly."""
    job = record.job
    job.last_seen_at = now
    refs = {(ref.source, ref.source_id) for ref in job.sources}
    if (raw.source, raw.source_id) not in refs:
        job.sources.append(SourceRef(source=raw.source, url=raw.url, source_id=raw.source_id))
        job.updated_at = now
        out.merged.append(job.id)
    if raw.deadline is not None and raw.deadline != job.deadline:
        job.deadline = raw.deadline
        job.updated_at = now
        if job.id not in out.updated:
            out.updated.append(job.id)
    if job.status is Status.CLOSED and (job.deadline is None or job.deadline >= today):
        job.status = Status.OPEN  # it came back: reopen quietly
        record.closed_at = None
        job.updated_at = now
        out.reopened.append(job.id)
    record.missed_runs[raw.source] = 0


def ingest(
    state: State,
    run: RunSettings,
    source: str,
    classified: list[tuple[RawJob, Classification | None]],
    present_keys: set[str],
    *,
    now: datetime,
    today: date,
    first_run: bool,
) -> IngestResult:
    """Apply one successful source run: create, merge and refresh jobs, then count misses.

    ``classified`` holds the listings that survived the drop rules (the classification is None
    for listings we already know); ``present_keys`` holds the
    canonical keys of *every* listing the source returned (dropped ones too), so a job whose
    ad is still listed is never counted as missing.
    """
    out = IngestResult(first_run=first_run)
    index = key_index(state)

    for raw, result in classified:
        key = canonical_key(raw.source, raw.source_id)
        known_id = index.get(key)
        if known_id is not None:
            _touch_known(state.jobs[known_id], raw, now, today, out)
            continue
        if key in state.seen_keys or result is None:
            continue  # seen before but not stored (dropped after its detail page): stay quiet

        fkey = fuzzy_key(raw.title, raw.employer)
        duplicate = find_duplicate(
            fkey,
            result.places,
            state.jobs.values(),
            now,
            threshold=run.fuzzy_threshold,
            days=run.fuzzy_days,
        )
        state.seen_keys[key] = now
        if duplicate is not None:
            duplicate.keys.append(key)
            index[key] = duplicate.job.id
            _touch_known(duplicate, raw, now, today, out)
            continue

        job = _new_job(raw, result, now)
        if job.id in state.jobs:  # same source id under another key can't happen; stay safe
            continue
        record = JobRecord(job=job, keys=[key], fuzzy_key=fkey, published=raw.published)
        record.missed_runs[raw.source] = 0
        if first_run:
            record.first_run_seed = True
        elif job.tier in ALERT_TIERS:
            record.push_pending = True
            out.alertable.append(job.id)
        state.jobs[job.id] = record
        index[key] = job.id
        out.created.append(job.id)

    if len(out.alertable) > run.flood_limit:
        for job_id in out.alertable:
            state.jobs[job_id].push_pending = False  # recorded without individual pushes
        out.flood = True
    _count_misses(state, source, present_keys)
    return out


def _count_misses(state: State, source: str, present_keys: set[str]) -> None:
    for record in state.jobs.values():
        if record.job.status is not Status.OPEN:
            continue
        for ref in record.job.sources:
            if ref.source != source:
                continue
            if canonical_key(ref.source, ref.source_id) in present_keys:
                record.missed_runs[source] = 0
            else:
                record.missed_runs[source] = record.missed_runs.get(source, 0) + 1


def close_and_prune(
    state: State,
    run: RunSettings,
    source_cfgs: dict[str, SourceConfig],
    *,
    now: datetime,
    today: date,
) -> list[str]:
    """Close finished jobs (FR-18) and forget old ones. Returns the ids closed now."""
    closed: list[str] = []
    for job_id, record in state.jobs.items():
        job = record.job
        if job.status is not Status.OPEN:
            continue
        if _should_close(record, run, source_cfgs, today):
            job.status = Status.CLOSED
            job.updated_at = now
            record.closed_at = now
            closed.append(job_id)

    keep_closed = now - timedelta(days=max(run.fuzzy_days, run.closed_feed_days))
    for job_id in [
        jid
        for jid, rec in state.jobs.items()
        if rec.closed_at is not None and rec.closed_at < keep_closed
    ]:
        del state.jobs[job_id]
    seen_cutoff = now - timedelta(days=run.seen_keys_days)
    state.seen_keys = {k: seen for k, seen in state.seen_keys.items() if seen >= seen_cutoff}
    state.pushed_ids = state.pushed_ids[-500:]
    return closed


def _should_close(
    record: JobRecord,
    run: RunSettings,
    source_cfgs: dict[str, SourceConfig],
    today: date,
) -> bool:
    job = record.job
    if job.deadline is not None and job.deadline < today:
        return True
    sources = {ref.source for ref in job.sources}
    if all(record.missed_runs.get(s, 0) >= run.missed_runs_to_close for s in sources):
        return True
    if job.deadline is None:
        # Sources that keep old notices listed: no deadline closes 30 days after publication.
        windows = [
            cfg.only_recent_days
            for s in sources
            if (cfg := source_cfgs.get(s)) is not None and cfg.only_recent_days is not None
        ]
        if windows:
            start = record.published or job.first_seen_at.date()
            return today > start + timedelta(days=max(windows))
    return False


# --- source health (FR-22) -----------------------------------------------------------------


def source_due(state: State, run: RunSettings, name: str, every_min: int, now: datetime) -> bool:
    """True when the source's interval, minus the slack for late scheduled runs, has elapsed."""
    last = state.sources.get(name, SourceState()).last_attempt_at
    if last is None:
        return True
    return now - last >= timedelta(minutes=every_min - run.interval_slack_min)


def median_items(source_state: SourceState) -> float:
    return statistics.median(source_state.recent_counts) if source_state.recent_counts else 0.0


def record_success(source_state: SourceState, items: int, now: datetime) -> bool:
    """Update health after a good run. Returns True if this run recovered an alerted failure."""
    recovered = source_state.failure_alerted
    source_state.initialised = True
    source_state.last_attempt_at = now
    source_state.last_success_at = now
    source_state.last_error = None
    source_state.consecutive_failures = 0
    source_state.failure_alerted = False
    source_state.items_found = items
    source_state.recent_counts = [*source_state.recent_counts, items][-HISTORY_RUNS:]
    return recovered


def record_failure(source_state: SourceState, error: str, now: datetime, alert_after: int) -> bool:
    """Update health after a bad run. Returns True when a System alert should go out now."""
    source_state.last_attempt_at = now
    source_state.last_error = error[:300]
    source_state.consecutive_failures += 1
    if source_state.consecutive_failures >= alert_after and not source_state.failure_alerted:
        source_state.failure_alerted = True
        return True
    return False


def pending_push_ids(state: State, run: RunSettings, now: datetime) -> list[str]:
    """Open jobs whose alert was decided but not delivered yet, oldest first (FR-23).

    Alerts older than ``retry_pending_hours`` are dropped instead of arriving late.
    """
    cutoff = now - timedelta(hours=run.retry_pending_hours)
    ids: list[str] = []
    for job_id, record in state.jobs.items():
        if not record.push_pending:
            continue
        if record.job.first_seen_at < cutoff or record.job.status is not Status.OPEN:
            record.push_pending = False
            continue
        ids.append(job_id)
    ids.sort(key=lambda jid: state.jobs[jid].job.first_seen_at)
    return ids
