"""``python -m posaoradar run --data-dir data``: one scheduled run."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from posaoradar import __version__
from posaoradar.config import AppConfig, load_config
from posaoradar.fcm import FcmNotifier, parse_service_account
from posaoradar.http import Fetcher, PoliteClient, build_user_agent
from posaoradar.issues import (
    GithubIssueTracker,
    IssueTracker,
    NullIssueTracker,
    RecordingIssueTracker,
)
from posaoradar.models import utc_now
from posaoradar.notify import (
    CombinedNotifier,
    DisabledNotifier,
    Notifier,
    NtfyNotifier,
    RecordingNotifier,
    is_night,
)
from posaoradar.offline import FixtureFetcher
from posaoradar.pipeline import RunReport, run_pipeline
from posaoradar.sources import build_adapters
from posaoradar.store import (
    build_feed,
    build_meta,
    load_state,
    run_url_from_env,
    save_all,
)

log = logging.getLogger("posaoradar")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="posaoradar", description="PosaoRadar backend")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run all due sources once")
    run.add_argument("--data-dir", type=Path, required=True, help="folder holding state.json etc.")
    run.add_argument("--config-dir", type=Path, default=Path("config"))
    run.add_argument(
        "--dry-run", action="store_true", help="classify and print; write and send nothing"
    )
    run.add_argument(
        "--fixtures", type=Path, help="answer all requests from saved fixtures (no network)"
    )
    run.add_argument("--only", help="comma-separated source names")
    run.add_argument("--force", action="store_true", help="ignore the per-source intervals")
    run.add_argument("--now", help="pretend it is this ISO time (testing)")
    run.add_argument("-v", "--verbose", action="store_true")
    test = commands.add_parser("test-push", help="send one test System message through FCM")
    test.add_argument("--config-dir", type=Path, default=Path("config"))
    return parser


def test_push_command(args: argparse.Namespace) -> int:
    """Proves the whole chain (secret, FCM, topic, app) without waiting for a new job."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config = load_config(args.config_dir)
    now = utc_now()
    with httpx.Client(headers={"User-Agent": build_user_agent(config.runtime.http)}) as client:
        fcm = _make_fcm(config, client, now)
        sent = fcm is not None and fcm.send_system(
            "test push", f"Push works. Sent {now:%Y-%m-%d %H:%M} UTC."
        )
    print("test push accepted by FCM" if sent else "test push was NOT sent")
    return 0 if sent else 1


def _make_fcm(config: AppConfig, client: httpx.Client, now: datetime) -> FcmNotifier | None:
    """The push channel, when the ``FCM_SERVICE_ACCOUNT_JSON`` secret is there and usable."""
    raw = os.environ.get("FCM_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        log.warning("FCM_SERVICE_ACCOUNT_JSON is not set: no push through FCM")
        return None
    account = parse_service_account(raw)
    if account is None:
        return None
    window = config.filters.push.normal_priority_window
    return FcmNotifier(
        client,
        account,
        topic=config.filters.push.topic,
        is_night=lambda moment: is_night(moment, window.from_, window.to, window.tz),
        clock=lambda: now,
    )


def _make_ntfy(config: AppConfig, client: httpx.Client) -> NtfyNotifier | None:
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        log.warning("NTFY_TOPIC is not set: no alerts through ntfy")
        return None
    window = config.filters.push.normal_priority_window
    return NtfyNotifier(
        client,
        base_url=config.runtime.notify.ntfy_url,
        topic=topic,
        night_start=window.from_,
        night_end=window.to,
        tz_name=window.tz,
    )


def _make_notifier(
    config: AppConfig, client: httpx.Client | None, dry_run: bool, now: datetime
) -> Notifier:
    if dry_run:
        return RecordingNotifier()
    if client is None:
        return DisabledNotifier()
    fcm = _make_fcm(config, client, now)
    ntfy = _make_ntfy(config, client)
    if fcm is None:
        return ntfy or DisabledNotifier()  # without FCM, ntfy carries the jobs too
    return CombinedNotifier(
        fcm,
        ntfy or DisabledNotifier(),
        ntfy_job_alerts=config.runtime.notify.ntfy_job_alerts,
    )


def _make_issue_tracker(client: httpx.Client | None, dry_run: bool) -> IssueTracker:
    """Health issues need ``GITHUB_TOKEN`` and ``GITHUB_REPOSITORY`` (both exist inside Actions)."""
    if dry_run:
        return RecordingIssueTracker()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not token or not repository or client is None:
        log.info("no GITHUB_TOKEN or GITHUB_REPOSITORY: health issues are not opened")
        return NullIssueTracker()
    return GithubIssueTracker(client, repository=repository, token=token)


def _print_report(report: RunReport, dry_run: bool) -> None:
    for src in report.sources:
        if src.status == "skipped":
            print(f"  {src.name:<12} skipped (not due)")
        elif src.status == "failed":
            print(f"  {src.name:<12} FAILED: {src.error}")
        else:
            extra = " first run: recorded, no alerts" if src.first_run else ""
            extra += " FLOOD GUARD" if src.flood else ""
            print(
                f"  {src.name:<12} {src.items} listed, {src.dropped} dropped, "
                f"{src.created} new, {src.merged} merged, {src.alertable} to alert{extra}"
            )
    verb = "would push" if dry_run else "pushed"
    print(f"{verb} {len(report.pushed)} alert(s); {len(report.closed)} job(s) closed")
    for message in report.system_messages:
        print(f"  system: {message}")


def run_command(args: argparse.Namespace) -> int:
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s %(message)s"
    )
    now: datetime = datetime.fromisoformat(args.now) if args.now else utc_now()
    if now.tzinfo is None:
        print("--now needs a time zone, e.g. 2026-12-11T12:00:00+01:00", file=sys.stderr)
        return 2
    config = load_config(args.config_dir)
    only = {n.strip() for n in args.only.split(",")} if args.only else None

    fetcher: Fetcher
    http_client: PoliteClient | None = None
    notify_client: httpx.Client | None = None
    if args.fixtures:
        fetcher = FixtureFetcher(args.fixtures)
    else:
        http_client = PoliteClient(config.runtime.http)
        fetcher = http_client
        notify_client = httpx.Client(headers={"User-Agent": build_user_agent(config.runtime.http)})

    run_date = now.astimezone(ZoneInfo(config.filters.push.normal_priority_window.tz)).date()
    cache_dir = None if args.dry_run else args.data_dir / "cache"
    adapters = build_adapters(config, fetcher, cache_dir=cache_dir, today=lambda: run_date)
    offline = args.dry_run or bool(args.fixtures)
    notifier = _make_notifier(config, notify_client, offline, now)
    issues = _make_issue_tracker(notify_client, offline)
    state = load_state(args.data_dir)
    try:
        report = run_pipeline(
            config,
            adapters,
            state,
            notifier,
            now,
            force=args.force,
            only=only,
            issues=issues,
            run_url=run_url_from_env(),
        )
    finally:
        if http_client is not None:
            http_client.close()
        if notify_client is not None:
            notify_client.close()

    print(f"PosaoRadar {__version__} run at {now.isoformat()}")
    _print_report(report, args.dry_run)
    if args.dry_run:
        print("dry run: nothing written")
        return 0
    feed = build_feed(state, now, config.runtime.run.closed_feed_days)
    meta = build_meta(state, now, run_url_from_env())
    save_all(args.data_dir, state, feed, meta)
    print(f"wrote {len(feed.jobs)} job(s) to {args.data_dir}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        return run_command(args)
    if args.command == "test-push":
        return test_push_command(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
