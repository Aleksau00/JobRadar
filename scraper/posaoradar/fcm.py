"""Push through Firebase Cloud Messaging, HTTP v1 (prd.md §8.4, §10.4).

The service-account key is a secret: it comes from the ``FCM_SERVICE_ACCOUNT_JSON``
environment variable. Neither it nor the access token made from it is ever logged, and error
messages carry only the error class and the HTTP status.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from datetime import datetime

import httpx
from google.auth import crypt, jwt
from pydantic import BaseModel, ValidationError

from posaoradar.models import Job

log = logging.getLogger(__name__)

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
SEND_URL = "https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
# FCM rejects data payloads over 4096 bytes; stay safely below.
MAX_DATA_BYTES = 3500
# A phone that was off gets the alert within a day, matching retry_pending_hours.
TTL = "86400s"
_TOKEN_MARGIN_S = 60

# The feed fields the app needs to show a job before the feed refreshes (§10.4). All public.
_JOB_FIELDS = {
    "id", "title", "employer", "sector", "places", "category", "level", "tier",
    "opportunity_type", "employment_type", "work_mode", "salary", "deadline", "first_seen_at",
    "updated_at", "status", "sources", "snippet", "tags", "match_reasons",
}  # fmt: skip


class ServiceAccount(BaseModel):
    """The fields we use from the key file the Firebase console downloads."""

    project_id: str
    client_email: str
    private_key: str
    private_key_id: str
    token_uri: str


def parse_service_account(raw: str) -> ServiceAccount | None:
    """None when the secret is not a usable key. The reason never quotes the input."""
    try:
        return ServiceAccount.model_validate_json(raw)
    except ValidationError:
        log.error("FCM_SERVICE_ACCOUNT_JSON is not a service-account key file: push is off")
        return None


def job_data(job: Job, run_id: str) -> dict[str, str]:
    """The data message of one job. FCM data values must all be strings.

    ``run`` is the same for every job of a run, so the phone can group them (assumption A5).
    """
    summary = job.model_dump(mode="json", include=_JOB_FIELDS)
    data = {"type": "job", "run": run_id, "job": _compact(summary)}
    if _size(data) > MAX_DATA_BYTES:
        # Long Cyrillic text or many merged sources: drop what the feed brings a moment later.
        summary.update(snippet="", tags=[], match_reasons=[], sources=summary["sources"][:1])
        data["job"] = _compact(summary)
    return data


def _compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _size(data: dict[str, str]) -> int:
    return sum(len(key.encode()) + len(value.encode()) for key, value in data.items())


class AccessTokens:
    """Trades the service-account key for a short-lived OAuth 2.0 access token, cached."""

    def __init__(
        self,
        client: httpx.Client,
        account: ServiceAccount,
        *,
        seconds: Callable[[], float] = time.time,
    ) -> None:
        self._client = client
        self._account = account
        self._seconds = seconds
        self._token = ""
        self._expires_at = 0.0

    def get(self) -> str:
        """Raises ``httpx.HTTPError``, ``ValueError`` or ``KeyError`` when it cannot."""
        now = self._seconds()
        if self._token and now < self._expires_at - _TOKEN_MARGIN_S:
            return self._token
        account = self._account
        signer = crypt.RSASigner.from_string(  # type: ignore[no-untyped-call]
            account.private_key, account.private_key_id
        )
        claims = {
            "iss": account.client_email,
            "scope": SCOPE,
            "aud": account.token_uri,
            "iat": int(now),
            "exp": int(now) + 3600,
        }
        assertion = jwt.encode(signer, claims).decode("ascii")  # type: ignore[no-untyped-call]
        response = self._client.post(
            account.token_uri,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
            timeout=15.0,
        )
        response.raise_for_status()
        body = response.json()
        self._token = str(body["access_token"])
        self._expires_at = now + float(body["expires_in"])
        return self._token


class FcmNotifier:
    """Sends data messages to the topic; the app decides how to notify."""

    def __init__(
        self,
        client: httpx.Client,
        account: ServiceAccount,
        *,
        topic: str,
        is_night: Callable[[datetime], bool],
        clock: Callable[[], datetime],
    ) -> None:
        self._client = client
        self._tokens = AccessTokens(client, account)
        self._url = SEND_URL.format(project_id=account.project_id)
        self._topic = topic
        self._is_night = is_night
        self._clock = clock

    def send_job(self, job: Job, now: datetime) -> bool:
        return self._send(job_data(job, run_id=now.isoformat()), now)

    def send_system(self, title: str, message: str) -> bool:
        data = {"type": "system", "title": title, "body": message[:500]}
        return self._send(data, self._clock())

    def _send(self, data: dict[str, str], now: datetime) -> bool:
        # FR-21: high priority wakes the phone, so only by day.
        priority = "NORMAL" if self._is_night(now) else "HIGH"
        message = {
            "topic": self._topic,
            "data": data,
            "android": {"priority": priority, "ttl": TTL},
        }
        try:
            response = self._client.post(
                self._url,
                json={"message": message},
                headers={"Authorization": f"Bearer {self._tokens.get()}"},
                timeout=15.0,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            log.warning("FCM delivery failed: HTTP %s", error.response.status_code)
            return False
        except (httpx.HTTPError, ValueError, KeyError) as error:
            # ValueError: an unreadable private key or a non-JSON answer. Class name only.
            log.warning("FCM delivery failed: %s", type(error).__name__)
            return False
        return True
