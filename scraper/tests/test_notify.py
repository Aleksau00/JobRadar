from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx

from posaoradar.models import Job, Level, OpportunityType, Sector, SourceRef, Status, Tier, WorkMode
from posaoradar.notify import (
    DisabledNotifier,
    NtfyNotifier,
    RecordingNotifier,
    format_job_message,
    is_night,
    job_priority,
)
from tests.helpers import NOW


def make_job(tier: Tier = Tier.CORE) -> Job:
    return Job(
        id="helloworld-1", title="Junior Developer", employer="Acme", sector=Sector.PRIVATE,
        places=["novi-sad"], category=None, level=Level.JUNIOR, required_years=None, tier=tier,
        opportunity_type=OpportunityType.JOB, employment_type=None, work_mode=WorkMode.UNKNOWN,
        salary=None, deadline=None, first_seen_at=NOW, last_seen_at=NOW, updated_at=NOW,
        status=Status.OPEN, sources=[SourceRef(source="helloworld", url="https://x.invalid/1", source_id="1")],
        snippet="", tags=[], score=3.0, match_reasons=[], pushed=False,
    )  # fmt: skip


def test_night_window_wraps_midnight() -> None:
    def night(hour: int, minute: int = 0) -> bool:
        # Belgrade is UTC+1 in December
        return is_night(
            datetime(2026, 12, 11, hour, minute, tzinfo=UTC), "23:00", "07:00", "Europe/Belgrade"
        )

    assert night(22, 30)  # 23:30 local
    assert night(3)  # 04:00 local
    assert not night(6)  # 07:00 local
    assert not night(12)
    assert not night(21, 59)  # 22:59 local


def test_daytime_window_that_does_not_wrap() -> None:
    inside = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
    assert is_night(inside, "09:00", "17:00", "UTC")
    assert not is_night(inside, "11:00", "17:00", "UTC")


def test_priority_high_for_core_by_day_and_quiet_at_night() -> None:
    assert job_priority(make_job(Tier.CORE), night=False) == 4
    assert job_priority(make_job(Tier.STRETCH), night=False) == 2
    assert job_priority(make_job(Tier.CORE), night=True) == 2


def test_message_uses_public_fields_only() -> None:
    title, body = format_job_message(make_job())
    assert title == "CORE: Junior Developer"
    assert "Acme - novi-sad" in body
    assert "junior" in body


def test_ntfy_posts_json_with_the_secret_topic() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    notifier = NtfyNotifier(
        client, base_url="https://ntfy.sh/", topic="secret-topic", night_start="23:00",
        night_end="07:00", tz_name="Europe/Belgrade",
    )  # fmt: skip
    assert notifier.send_job(make_job(), NOW)  # 12:00 in Belgrade
    payload = json.loads(seen[0].content)
    assert payload["topic"] == "secret-topic"
    assert payload["priority"] == 4
    assert payload["click"] == "https://x.invalid/1"
    assert str(seen[0].url) == "https://ntfy.sh"
    assert notifier.send_system("x is failing", "details")
    system = json.loads(seen[1].content)
    assert system["title"] == "System: x is failing"
    assert "click" not in system


def test_failed_delivery_returns_false_and_never_logs_the_topic(
    caplog: object,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    notifier = NtfyNotifier(
        client, base_url="https://ntfy.sh", topic="secret-topic", night_start="23:00",
        night_end="07:00", tz_name="Europe/Belgrade",
    )  # fmt: skip
    assert not notifier.send_job(make_job(), NOW)
    assert "secret-topic" not in str(getattr(caplog, "text", ""))


def test_recording_and_disabled_notifiers() -> None:
    recorder = RecordingNotifier()
    assert recorder.send_job(make_job(), NOW)
    assert recorder.send_system("a", "b")
    assert [j.id for j in recorder.jobs] == ["helloworld-1"]
    assert recorder.system == [("a", "b")]
    disabled = DisabledNotifier()
    assert not disabled.send_job(make_job(), NOW)
    assert not disabled.send_system("a", "b")
