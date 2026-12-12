"""Where alerts go (prd.md §10.4): the notifier interface, ntfy.sh and the combination of
ntfy with FCM (``fcm.py``).

The ntfy topic name is a secret (it acts as the password): it comes from the ``NTFY_TOPIC``
environment variable and is never logged.
"""

from __future__ import annotations

import logging
from datetime import datetime, time
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx

from posaoradar.models import Job, Tier

log = logging.getLogger(__name__)

_DAY_PRIORITY = {Tier.CORE: 4}  # high: sound by day
_QUIET_PRIORITY = 2  # low: no sound
_NIGHT_PRIORITY = 2


class Notifier(Protocol):
    def send_job(self, job: Job, now: datetime) -> bool: ...

    def send_system(self, title: str, message: str) -> bool: ...


def is_night(now: datetime, start: str, end: str, tz_name: str) -> bool:
    """True inside the overnight window, which wraps midnight (23:00 to 07:00)."""
    local = now.astimezone(ZoneInfo(tz_name)).time()
    begin = time.fromisoformat(start)
    finish = time.fromisoformat(end)
    if begin <= finish:
        return begin <= local < finish
    return local >= begin or local < finish


def job_priority(job: Job, *, night: bool) -> int:
    """ntfy priority 1-5. Night alerts never sound (FR-21); by day only Core does."""
    if night:
        return _NIGHT_PRIORITY
    return _DAY_PRIORITY.get(job.tier, _QUIET_PRIORITY)


def format_job_message(job: Job) -> tuple[str, str]:
    """(title, body) of the alert. Uses only fields that are in the public feed."""
    places = ", ".join(job.places)
    title = f"{job.tier.value.upper()}: {job.title}"
    lines = [f"{job.employer} - {places}"]
    if job.deadline is not None:
        lines.append(f"Deadline {job.deadline.isoformat()}")
    lines.append(f"{job.opportunity_type.value}, {job.level.value}")
    return title, "\n".join(lines)


class NtfyNotifier:
    def __init__(
        self,
        client: httpx.Client,
        *,
        base_url: str,
        topic: str,
        night_start: str,
        night_end: str,
        tz_name: str,
    ) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")
        self._topic = topic
        self._night = (night_start, night_end, tz_name)

    def send_job(self, job: Job, now: datetime) -> bool:
        title, body = format_job_message(job)
        night = is_night(now, *self._night)
        return self._publish(
            title=title,
            message=body,
            priority=job_priority(job, night=night),
            tags=[job.tier.value],
            click=job.sources[0].url if job.sources else None,
        )

    def send_system(self, title: str, message: str) -> bool:
        return self._publish(
            title=f"System: {title}", message=message, priority=3, tags=["warning"], click=None
        )

    def _publish(
        self, *, title: str, message: str, priority: int, tags: list[str], click: str | None
    ) -> bool:
        payload: dict[str, object] = {
            "topic": self._topic,
            "title": title,
            "message": message,
            "priority": priority,
            "tags": tags,
        }
        if click:
            payload["click"] = click
        try:
            response = self._client.post(self._base_url, json=payload, timeout=15.0)
            response.raise_for_status()
        except httpx.HTTPError as error:
            # Log the error class only: the message can contain the URL, and the topic is secret.
            log.warning("ntfy delivery failed: %s", type(error).__name__)
            return False
        return True


class CombinedNotifier:
    """FCM is the push channel; ntfy is the backup (FR-22).

    While ``ntfy_job_alerts`` is on, jobs also go to ntfy, so nothing is lost before push is
    proven on the phone. Turned off, ntfy carries only *System* alerts (assumption A4).
    """

    def __init__(self, fcm: Notifier, ntfy: Notifier, *, ntfy_job_alerts: bool) -> None:
        self._fcm = fcm
        self._ntfy = ntfy
        self._ntfy_job_alerts = ntfy_job_alerts

    def send_job(self, job: Job, now: datetime) -> bool:
        # Delivered when either channel accepted it; a re-send is dropped by the app (FR-23).
        pushed = self._fcm.send_job(job, now)
        copied = self._ntfy.send_job(job, now) if self._ntfy_job_alerts else False
        return pushed or copied

    def send_system(self, title: str, message: str) -> bool:
        pushed = self._fcm.send_system(title, message)
        copied = self._ntfy.send_system(title, message)
        return pushed or copied


class RecordingNotifier:
    """Dry runs and tests: remembers what would have been sent, sends nothing."""

    def __init__(self) -> None:
        self.jobs: list[Job] = []
        self.system: list[tuple[str, str]] = []

    def send_job(self, job: Job, now: datetime) -> bool:
        del now
        self.jobs.append(job)
        return True

    def send_system(self, title: str, message: str) -> bool:
        self.system.append((title, message))
        return True


class DisabledNotifier:
    """No channel is configured: nothing is sent and nothing counts as delivered."""

    def send_job(self, job: Job, now: datetime) -> bool:
        del job, now
        return False

    def send_system(self, title: str, message: str) -> bool:
        del title, message
        return False
