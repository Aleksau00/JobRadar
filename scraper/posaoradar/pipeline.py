"""One scheduled run (prd.md §10.3): fetch, classify, dedupe, close, push. No disk, no clock."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

from posaoradar.classify import Classification, Classifier
from posaoradar.config import AppConfig, parse_interval_minutes
from posaoradar.dedupe import canonical_key
from posaoradar.issues import IssueTracker, issue_body, issue_title
from posaoradar.lifecycle import (
    IngestResult,
    close_and_prune,
    ingest,
    key_index,
    median_items,
    pending_push_ids,
    record_failure,
    record_success,
    source_due,
)
from posaoradar.models import DropReason, RawJob, SourceState, State
from posaoradar.notify import Notifier
from posaoradar.sources.base import SourceAdapter

log = logging.getLogger(__name__)

FAILURES_BEFORE_ALERT = 3  # FR-22


class EmptyListingError(RuntimeError):
    """A source that normally lists items parsed none (FR-22): the parser is probably broken."""


@dataclass
class SourceReport:
    name: str
    status: str  # "ok", "failed" or "skipped"
    items: int = 0
    created: int = 0
    merged: int = 0
    alertable: int = 0
    dropped: int = 0
    enriched: int = 0
    first_run: bool = False
    flood: bool = False
    error: str | None = None


@dataclass
class RunReport:
    sources: list[SourceReport] = field(default_factory=list)
    pushed: list[str] = field(default_factory=list)
    push_failed: int = 0
    system_messages: list[str] = field(default_factory=list)
    closed: list[str] = field(default_factory=list)


@dataclass
class _Prepared:
    classified: list[tuple[RawJob, Classification | None]]
    present_keys: set[str]
    dropped: int
    enriched: int


def _worth_detail(adapter: SourceAdapter, raw: RawJob, drop: DropReason) -> bool:
    """True when a listing dropped for "no IT signal" may still be read in detail (ADR-0005).

    City contests have generic titles; the IT positions only show in the attached PDF.
    """
    return (
        adapter.detail_decides
        and adapter.has_detail
        and drop is DropReason.NO_IT_SIGNAL
        and adapter.wants_detail(raw)
    )


def _prepare(  # noqa: PLR0917
    adapter: SourceAdapter,
    raws: list[RawJob],
    state: State,
    classifier: Classifier,
    config: AppConfig,
    now: datetime,
    today: date,
) -> _Prepared:
    """Classify the unseen listings and read detail pages for the new ones that survive (FR-4)."""
    known = set(key_index(state)) | set(state.seen_keys)
    present = {canonical_key(r.source, r.source_id) for r in raws}
    cap = config.runtime.run.max_enrich_per_run
    classified: list[tuple[RawJob, Classification | None]] = []
    dropped = enriched = 0
    for raw in raws:
        key = canonical_key(raw.source, raw.source_id)
        if key in known:
            classified.append((raw, None))
            continue
        result = classifier.classify(raw, today)
        if result.drop is not None and not _worth_detail(adapter, raw, result.drop):
            dropped += 1
            continue
        if adapter.has_detail:
            if enriched >= cap:
                log.info("%s: detail cap reached, %s waits for the next run", adapter.name, key)
                continue
            enriched += 1
            try:
                raw = adapter.enrich(raw)  # noqa: PLW2901
            except Exception as error:  # a missing detail page never blocks the listing
                log.warning("%s: detail of %s failed (%s)", adapter.name, key, error)
            else:
                result = classifier.classify(raw, today)
                if result.drop is not None:
                    state.seen_keys[key] = now  # never fetch this detail page again
                    dropped += 1
                    continue
        if result.drop is not None:
            # A detail_decides listing whose detail page could not be read: nothing to store.
            dropped += 1
            continue
        classified.append((raw, result))
    return _Prepared(classified, present, dropped, enriched)


def run_pipeline(
    config: AppConfig,
    adapters: Mapping[str, SourceAdapter],
    state: State,
    notifier: Notifier,
    now: datetime,
    *,
    force: bool = False,
    only: set[str] | None = None,
    issues: IssueTracker | None = None,
    run_url: str | None = None,
) -> RunReport:
    """Run every due, enabled source once and push the new alerts. Mutates ``state``."""
    run_cfg = config.runtime.run
    tz = ZoneInfo(config.filters.push.normal_priority_window.tz)
    today = now.astimezone(tz).date()
    classifier = Classifier(config.filters)
    report = RunReport()

    for name, source_cfg in config.sources.items():
        if not source_cfg.enabled or name not in adapters or (only and name not in only):
            continue
        health = state.sources.setdefault(name, SourceState())
        if not force and not source_due(
            state, run_cfg, name, parse_interval_minutes(source_cfg.every), now
        ):
            report.sources.append(SourceReport(name=name, status="skipped"))
            continue
        adapter = adapters[name]
        first_run = not health.initialised
        try:
            raws = adapter.fetch()
            if not raws and not adapter.may_be_empty and median_items(health) > 0:
                raise EmptyListingError(
                    f"listing parsed to 0 items (7-day median {median_items(health):g})"
                )
            listed = len(raws)  # before the recency filter: health compares like with like
            if source_cfg.only_recent_days is not None:
                oldest = today.toordinal() - source_cfg.only_recent_days
                raws = [r for r in raws if r.published is None or r.published.toordinal() >= oldest]
            prepared = _prepare(adapter, raws, state, classifier, config, now, today)
        except Exception as error:
            log.warning("%s failed: %s", name, error)
            # An empty listing is a strong sign of a broken parser, so it alerts at once; other
            # errors (network blips) must repeat 3 runs in a row (FR-22).
            threshold = 1 if isinstance(error, EmptyListingError) else FAILURES_BEFORE_ALERT
            if record_failure(health, str(error), now, threshold):
                _system(report, notifier, f"{name} is failing", f"{name}: {error}")
            _track_issue(health, name, issues, run_url)
            report.sources.append(SourceReport(name=name, status="failed", error=str(error)))
            continue

        outcome: IngestResult = ingest(
            state,
            run_cfg,
            name,
            prepared.classified,
            prepared.present_keys,
            now=now,
            today=today,
            first_run=first_run,
        )
        if record_success(health, listed, now):
            _system(report, notifier, f"{name} recovered", f"{name} works again.")
        _close_issue(health, name, issues)  # also retries a close that failed earlier
        if outcome.flood:
            _system(
                report,
                notifier,
                f"{name}: many new jobs at once",
                f"{name} produced more than {run_cfg.flood_limit} new alerts in one run. "
                "They were recorded without individual pushes; check the source.",
            )
        report.sources.append(
            SourceReport(
                name=name,
                status="ok",
                items=listed,
                created=len(outcome.created),
                merged=len(outcome.merged),
                alertable=len(outcome.alertable),
                dropped=prepared.dropped,
                enriched=prepared.enriched,
                first_run=first_run,
                flood=outcome.flood,
            )
        )

    report.closed = close_and_prune(state, run_cfg, config.sources, now=now, today=today)
    _push_pending(state, config, notifier, now, report)
    _watch_delivery(state, notifier, report)
    return report


def _watch_delivery(state: State, notifier: Notifier, report: RunReport) -> None:
    """Say so when alerts keep failing to send: otherwise they expire unnoticed (NFR-5).

    The System message reaches the owner through ntfy even when FCM is the broken part.
    """
    if report.push_failed:
        state.push_failures += 1
        if state.push_failures >= FAILURES_BEFORE_ALERT and not state.push_failure_alerted:
            message = f"Job alerts could not be sent {state.push_failures} runs in a row."
            state.push_failure_alerted = _system(
                report, notifier, "push delivery is failing", message
            )
    elif report.pushed:
        if state.push_failure_alerted:
            _system(report, notifier, "push delivery recovered", "Job alerts are sent again.")
        state.push_failures = 0
        state.push_failure_alerted = False


def _track_issue(
    health: SourceState, name: str, issues: IssueTracker | None, run_url: str | None
) -> None:
    """Open the health issue once the failure alert fired; retry next run if that failed."""
    if issues is None or not health.failure_alerted or health.issue_number is not None:
        return
    health.issue_number = issues.open_issue(
        name,
        issue_title(name),
        issue_body(name, health.last_error or "", health.consecutive_failures, run_url),
    )


def _close_issue(health: SourceState, name: str, issues: IssueTracker | None) -> None:
    if issues is None or health.issue_number is None:
        return
    if issues.close_issue(health.issue_number, f"`{name}` works again. Closing."):
        health.issue_number = None


def _system(report: RunReport, notifier: Notifier, title: str, message: str) -> bool:
    report.system_messages.append(f"{title}: {message}")
    return notifier.send_system(title, message)


def _push_pending(
    state: State, config: AppConfig, notifier: Notifier, now: datetime, report: RunReport
) -> None:
    """Send first, record afterwards (FR-23): an undelivered alert stays pending for next time."""
    for job_id in pending_push_ids(state, config.runtime.run, now):
        record = state.jobs[job_id]
        if notifier.send_job(record.job, now):
            record.job.pushed = True
            record.push_pending = False
            state.pushed_ids.append(job_id)
            report.pushed.append(job_id)
        else:
            report.push_failed += 1
            break  # the channel is down: don't hammer it, retry on the next run
