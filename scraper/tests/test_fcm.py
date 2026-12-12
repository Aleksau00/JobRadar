"""FCM messages and the combined notifier. No network: httpx gets a fake transport."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from urllib.parse import parse_qs

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.auth import jwt

from posaoradar.__main__ import _make_notifier
from posaoradar.config import AppConfig
from posaoradar.fcm import (
    MAX_DATA_BYTES,
    FcmNotifier,
    ServiceAccount,
    job_data,
    parse_service_account,
)
from posaoradar.models import SourceRef
from posaoradar.notify import (
    CombinedNotifier,
    DisabledNotifier,
    NtfyNotifier,
    RecordingNotifier,
    is_night,
)
from tests.helpers import NOW
from tests.test_notify import make_job


@pytest.fixture(scope="module")
def account() -> ServiceAccount:
    """A throwaway key made for the test run; nothing secret is stored in the repository."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("ascii")
    return ServiceAccount(
        project_id="test-project",
        client_email="bot@test-project.invalid",
        private_key=pem,
        private_key_id="kid-1",
        token_uri="https://oauth2.invalid/token",
    )


class FakeGoogle:
    def __init__(self, send_status: int = 200) -> None:
        self.requests: list[httpx.Request] = []
        self.send_status = send_status

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.host == "oauth2.invalid":
            return httpx.Response(200, json={"access_token": "token-1", "expires_in": 3600})
        return httpx.Response(self.send_status, json={})

    def messages(self) -> list[dict[str, object]]:
        return [
            json.loads(r.content)["message"]
            for r in self.requests
            if r.url.host == "fcm.googleapis.com"
        ]


def make_fcm(account: ServiceAccount, google: FakeGoogle, now: datetime = NOW) -> FcmNotifier:
    return FcmNotifier(
        httpx.Client(transport=httpx.MockTransport(google.handle)),
        account,
        topic="jobs",
        is_night=lambda moment: is_night(moment, "23:00", "07:00", "Europe/Belgrade"),
        clock=lambda: now,
    )


def test_job_goes_to_the_topic_as_a_high_priority_data_message(account: ServiceAccount) -> None:
    google = FakeGoogle()
    notifier = make_fcm(account, google)

    assert notifier.send_job(make_job(), NOW)
    assert notifier.send_job(make_job(), NOW)

    token_request, first, _ = google.requests  # the access token is fetched once
    assertion = parse_qs(token_request.content.decode())["assertion"][0]
    claims = jwt.decode(assertion, verify=False)  # type: ignore[no-untyped-call]
    assert claims["iss"] == "bot@test-project.invalid"
    assert claims["scope"] == "https://www.googleapis.com/auth/firebase.messaging"
    assert first.url.path == "/v1/projects/test-project/messages:send"
    assert first.headers["Authorization"] == "Bearer token-1"

    message = google.messages()[0]
    assert message["topic"] == "jobs"
    assert "notification" not in message  # data only: the app decides how to notify
    assert message["android"] == {"priority": "HIGH", "ttl": "86400s"}
    data = message["data"]
    assert isinstance(data, dict)
    assert data["type"] == "job"
    assert data["run"] == NOW.isoformat()
    job = json.loads(data["job"])
    assert job["id"] == "helloworld-1"
    assert job["tier"] == "core"
    assert job["sources"][0]["url"] == "https://x.invalid/1"
    assert "score" not in job


def test_night_messages_have_normal_priority(account: ServiceAccount) -> None:
    google = FakeGoogle()
    night = datetime(2026, 12, 11, 23, 0, tzinfo=UTC)  # 00:00 in Belgrade
    notifier = make_fcm(account, google, now=night)

    assert notifier.send_job(make_job(), night)
    assert notifier.send_system("x is failing", "details")

    for message in google.messages():
        assert message["android"] == {"priority": "NORMAL", "ttl": "86400s"}
    assert google.messages()[1]["data"] == {
        "type": "system",
        "title": "x is failing",
        "body": "details",
    }


def test_oversized_jobs_are_trimmed_below_the_limit() -> None:
    job = make_job()
    job.snippet = "ж" * 280
    job.tags = ["java"] * 50
    job.match_reasons = ["title:junior " * 10] * 20
    job.sources = [
        SourceRef(source="nsz", url=f"https://x.invalid/{'a' * 200}/{i}", source_id=str(i))
        for i in range(8)
    ]

    data = job_data(job, "run-1")

    assert sum(len(k.encode()) + len(v.encode()) for k, v in data.items()) <= MAX_DATA_BYTES
    trimmed = json.loads(data["job"])
    assert trimmed["title"] == job.title
    assert trimmed["snippet"] == ""
    assert len(trimmed["sources"]) == 1


def test_failures_return_false_and_log_no_secrets(
    account: ServiceAccount, caplog: pytest.LogCaptureFixture
) -> None:
    assert not make_fcm(account, FakeGoogle(send_status=403)).send_job(make_job(), NOW)
    broken = account.model_copy(update={"private_key": "not a key"})
    assert not make_fcm(broken, FakeGoogle()).send_job(make_job(), NOW)
    assert "403" in caplog.text
    assert "token-1" not in caplog.text
    assert "PRIVATE KEY" not in caplog.text


def test_a_bad_secret_turns_push_off_without_echoing_it(
    account: ServiceAccount, caplog: pytest.LogCaptureFixture
) -> None:
    assert parse_service_account(account.model_dump_json()) == account
    assert parse_service_account('{"private_key": "very-secret"}') is None
    assert parse_service_account("very-secret") is None
    assert "very-secret" not in caplog.text


def test_combined_notifier_copies_jobs_to_ntfy_only_while_asked_to() -> None:
    for copy, expected in ((True, 1), (False, 0)):
        fcm, ntfy = RecordingNotifier(), RecordingNotifier()
        combined = CombinedNotifier(fcm, ntfy, ntfy_job_alerts=copy)
        assert combined.send_job(make_job(), NOW)
        assert combined.send_system("a", "b")
        assert len(fcm.jobs) == 1
        assert len(ntfy.jobs) == expected
        assert ntfy.system == [("a", "b")]  # System alerts always have the backup (FR-22)


def test_combined_notifier_counts_either_channel_as_delivered() -> None:
    down = DisabledNotifier()
    assert CombinedNotifier(down, RecordingNotifier(), ntfy_job_alerts=True).send_job(
        make_job(), NOW
    )
    assert not CombinedNotifier(down, RecordingNotifier(), ntfy_job_alerts=False).send_job(
        make_job(), NOW
    )
    assert not CombinedNotifier(down, down, ntfy_job_alerts=True).send_system("a", "b")


def test_channels_follow_the_secrets_that_exist(
    account: ServiceAccount, config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = httpx.Client(transport=httpx.MockTransport(FakeGoogle().handle))

    def build(fcm_key: str, topic: str) -> object:
        monkeypatch.setenv("FCM_SERVICE_ACCOUNT_JSON", fcm_key)
        monkeypatch.setenv("NTFY_TOPIC", topic)
        return _make_notifier(config, client, False, NOW)

    key = account.model_dump_json()
    assert isinstance(build(key, "topic"), CombinedNotifier)
    assert isinstance(build(key, ""), CombinedNotifier)
    assert isinstance(build("", "topic"), NtfyNotifier)  # ntfy carries the jobs without FCM
    assert isinstance(build("not json", "topic"), NtfyNotifier)
    assert isinstance(build("", ""), DisabledNotifier)
