"""Health alerts and GitHub issues (FR-22), and the detail-first rule for city contests."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import timedelta

import httpx

from posaoradar.config import AppConfig
from posaoradar.http import FetchError
from posaoradar.issues import (
    ISSUE_TITLE_PREFIX,
    GithubIssueTracker,
    NullIssueTracker,
    RecordingIssueTracker,
    issue_body,
    issue_title,
)
from posaoradar.models import RawJob, State
from posaoradar.notify import RecordingNotifier
from posaoradar.offline import FixtureFetcher
from posaoradar.pipeline import run_pipeline
from posaoradar.sources.base import SourceAdapter
from tests.conftest import FIXTURES
from tests.helpers import NOW, make_raw


class Scripted(SourceAdapter):
    """Answers with whatever ``listing`` returns (or raises)."""

    name = "helloworld"

    def __init__(self, listing: Callable[[], list[RawJob]]) -> None:
        super().__init__(FixtureFetcher(FIXTURES), {})
        self._listing = listing

    def fetch(self) -> list[RawJob]:
        return self._listing()


def only(config: AppConfig, name: str) -> AppConfig:
    return config.model_copy(update={"sources": {name: config.sources[name]}})


def run_at(  # noqa: PLR0917
    config: AppConfig,
    adapter: SourceAdapter,
    state: State,
    notifier: RecordingNotifier,
    issues: RecordingIssueTracker,
    hours: int,
    name: str = "helloworld",
) -> None:
    run_pipeline(
        config,
        {name: adapter},
        state,
        notifier,
        NOW + timedelta(hours=hours),
        force=True,
        issues=issues,
        run_url="https://github.com/o/r/actions/runs/1",
    )


def test_three_failed_runs_alert_once_open_one_issue_and_recovery_closes_it(
    config: AppConfig,
) -> None:
    config = only(config, "helloworld")
    broken = {"on": False}

    def listing() -> list[RawJob]:
        if broken["on"]:
            raise FetchError("HTTP 500")
        return [make_raw()]

    adapter, state = Scripted(listing), State()
    notifier, issues = RecordingNotifier(), RecordingIssueTracker()
    run_at(config, adapter, state, notifier, issues, 0)
    broken["on"] = True
    for hour in (1, 2):
        run_at(config, adapter, state, notifier, issues, hour)
    assert notifier.system == [] and issues.opened == []  # two failures: still quiet

    run_at(config, adapter, state, notifier, issues, 3)
    assert [t for t, _ in notifier.system] == ["helloworld is failing"]
    assert len(issues.opened) == 1
    source, title, body = issues.opened[0]
    assert (source, title) == ("helloworld", issue_title("helloworld"))
    assert "HTTP 500" in body and "actions/runs/1" in body and "Consecutive failed runs: 3" in body
    assert state.sources["helloworld"].issue_number == 1

    run_at(config, adapter, state, notifier, issues, 4)  # a fourth failure changes nothing
    assert len(notifier.system) == 1 and len(issues.opened) == 1

    broken["on"] = False
    run_at(config, adapter, state, notifier, issues, 5)
    assert [t for t, _ in notifier.system] == ["helloworld is failing", "helloworld recovered"]
    assert [number for number, _ in issues.closed] == [1]
    assert state.sources["helloworld"].issue_number is None


def test_an_empty_listing_after_a_healthy_history_alerts_at_once(config: AppConfig) -> None:
    config = only(config, "helloworld")
    listing = [make_raw(source_id=str(i), employer=f"Employer {i} Ltd") for i in range(4)]
    adapter, state = Scripted(lambda: list(listing)), State()
    notifier, issues = RecordingNotifier(), RecordingIssueTracker()
    run_at(config, adapter, state, notifier, issues, 0)
    listing.clear()
    run_at(config, adapter, state, notifier, issues, 1)
    assert len(notifier.system) == 1 and "0 items" in notifier.system[0][1]
    assert len(issues.opened) == 1
    assert all(r.job.status.value == "open" for r in state.jobs.values())
    listing.append(make_raw())
    run_at(config, adapter, state, notifier, issues, 2)
    assert len(issues.closed) == 1


def test_a_source_that_may_be_empty_is_not_an_alarm(config: AppConfig) -> None:
    class Quiet(Scripted):
        may_be_empty = True

    items = [make_raw()]
    adapter, state = Quiet(lambda: list(items)), State()
    notifier, issues = RecordingNotifier(), RecordingIssueTracker()
    config = only(config, "helloworld")
    run_at(config, adapter, state, notifier, issues, 0)
    items.clear()
    run_at(config, adapter, state, notifier, issues, 1)
    assert notifier.system == [] and issues.opened == []


def test_an_issue_that_could_not_be_opened_is_retried(config: AppConfig) -> None:
    class Flaky(RecordingIssueTracker):
        def __init__(self) -> None:
            super().__init__()
            self.attempts = 0

        def open_issue(self, source: str, title: str, body: str) -> int | None:
            self.attempts += 1
            return None if self.attempts == 1 else super().open_issue(source, title, body)

    def broken() -> list[RawJob]:
        raise FetchError("down")

    config = only(config, "helloworld")
    adapter, state, notifier = Scripted(broken), State(), RecordingNotifier()
    issues = Flaky()
    for hour in range(5):
        run_at(config, adapter, state, notifier, issues, hour)
    assert issues.attempts == 2 and len(issues.opened) == 1
    assert len(notifier.system) == 1  # the push is never repeated


def test_runs_without_a_tracker_still_alert(config: AppConfig) -> None:
    def broken() -> list[RawJob]:
        raise FetchError("down")

    config = only(config, "helloworld")
    state, notifier = State(), RecordingNotifier()
    for hour in range(3):
        run_pipeline(
            config,
            {"helloworld": Scripted(broken)},
            state,
            notifier,
            NOW + timedelta(hours=hour),
            force=True,
        )
    assert len(notifier.system) == 1
    assert state.sources["helloworld"].issue_number is None


# --- the GitHub client -----------------------------------------------------------------------


def github(handler: Callable[[httpx.Request], httpx.Response]) -> GithubIssueTracker:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GithubIssueTracker(client, repository="owner/repo", token="test-token")


def test_github_tracker_opens_comments_and_closes() -> None:
    seen: list[tuple[str, str, dict[str, object]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content) if request.content else {}
        seen.append((request.method, request.url.path, payload))
        assert request.headers["Authorization"] == "Bearer test-token"
        if request.method == "POST" and request.url.path.endswith("/issues"):
            return httpx.Response(201, json={"number": 42})
        return httpx.Response(200, json={})

    tracker = github(handler)
    assert tracker.open_issue("startit", "title", "body") == 42
    assert tracker.close_issue(42, "fixed") is True
    assert seen[0] == ("POST", "/repos/owner/repo/issues", {"title": "title", "body": "body"})
    assert seen[1][1] == "/repos/owner/repo/issues/42/comments"
    assert seen[2] == (
        "PATCH",
        "/repos/owner/repo/issues/42",
        {"state": "closed", "state_reason": "completed"},
    )


def test_github_tracker_swallows_errors() -> None:
    tracker = github(lambda request: httpx.Response(403, json={"message": "no"}))
    assert tracker.open_issue("startit", "t", "b") is None
    assert tracker.close_issue(7, "c") is False
    garbled = github(lambda request: httpx.Response(201, json={"id": 1}))
    assert garbled.open_issue("startit", "t", "b") is None


def test_null_tracker_and_texts() -> None:
    null = NullIssueTracker()
    assert null.open_issue("s", "t", "b") is None and null.close_issue(1, "c") is False
    assert issue_title("suk").startswith(ISSUE_TITLE_PREFIX)
    assert "- Run:" not in issue_body("suk", "boom", 3, None)


# --- detail first (city contests) ------------------------------------------------------------


class CityLike(SourceAdapter):
    name = "helloworld"
    has_detail = True
    detail_decides = True

    def __init__(self, listing: list[RawJob], detail_text: str) -> None:
        super().__init__(FixtureFetcher(FIXTURES), {})
        self._listing, self._detail = listing, detail_text
        self.enriched: list[str] = []

    def wants_detail(self, raw: RawJob) -> bool:
        return "konkurs" in raw.title.lower()

    def fetch(self) -> list[RawJob]:
        return list(self._listing)

    def enrich(self, raw: RawJob) -> RawJob:
        self.enriched.append(raw.source_id)
        raw.description = self._detail
        return raw


def city_raw(source_id: str, title: str) -> RawJob:
    return make_raw(
        source_id=source_id,
        title=title,
        employer="Grad Sabac",
        location_text="Šabac",
        city_page=True,
        description="",
    )


def test_detail_decides_reads_the_detail_before_the_no_it_rule(config: AppConfig) -> None:
    config = only(config, "helloworld")
    listing = [
        city_raw("1", "Javni konkurs za popunjavanje izvršilačkih radnih mesta"),
        city_raw("2", "Obaveštenje o javnoj sednici"),
    ]
    adapter = CityLike(
        listing, "Radno mesto: programer, razvoj informacionih sistema; informaticar"
    )
    state = State()
    report = run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), NOW)
    assert adapter.enriched == ["1"]  # the notice does not look like a contest: no request
    assert list(state.jobs) == ["helloworld-1"]
    assert report.sources[0].dropped == 1


def test_detail_decides_remembers_a_contest_without_it_content(config: AppConfig) -> None:
    config = only(config, "helloworld")
    adapter = CityLike(
        [city_raw("1", "Javni konkurs za radna mesta u upravi")], "Referent za administraciju"
    )
    state = State()
    run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), NOW)
    run_pipeline(
        config,
        {"helloworld": adapter},
        state,
        RecordingNotifier(),
        NOW + timedelta(hours=1),
        force=True,
    )
    assert state.jobs == {}
    assert adapter.enriched == ["1"]  # read once, then remembered


def test_detail_decides_survives_a_missing_detail_page(config: AppConfig) -> None:
    class Failing(CityLike):
        def enrich(self, raw: RawJob) -> RawJob:
            self.enriched.append(raw.source_id)
            raise FetchError("404")

    config = only(config, "helloworld")
    adapter = Failing([city_raw("1", "Javni konkurs za radna mesta u upravi")], "")
    state = State()
    report = run_pipeline(config, {"helloworld": adapter}, state, RecordingNotifier(), NOW)
    assert report.sources[0].status == "ok" and state.jobs == {}
    assert state.seen_keys == {}  # not remembered: the next run tries the detail again
