"""The polite client against a fake transport: robots.txt, delays, back-off, headers."""

from __future__ import annotations

import subprocess

import httpx
import pytest

from posaoradar.config import HttpSettings
from posaoradar.http import (
    CERTS_DIR,
    FetchError,
    PoliteClient,
    RobotsDisallowed,
    build_user_agent,
    run_pdftotext,
)

ROBOTS = "User-agent: *\nDisallow: /konkurs/\nCrawl-delay: 5\n"


class Clock:
    """A fake clock whose ``sleep`` just moves time forward."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def settings(**overrides: object) -> HttpSettings:
    values: dict[str, object] = {
        "repo_url": "https://github.com/OWNER/PosaoRadar",
        "default_delay_s": 2.0,
        "host_delays_s": {"slow.invalid": 10.0},
        "timeout_s": 5.0,
        "max_retries": 2,
        "max_retry_after_s": 60.0,
    }
    values.update(overrides)
    return HttpSettings.model_validate(values)


def client_for(
    transport: httpx.MockTransport, clock: Clock, *, respect_robots: bool = True
) -> PoliteClient:
    return PoliteClient(
        settings(),
        transport=transport,
        clock=clock.time,
        sleep=clock.sleep,
        respect_robots=respect_robots,
    )


def test_get_sends_honest_headers_and_returns_text() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text="hello")

    clock = Clock()
    client = client_for(httpx.MockTransport(handler), clock)
    assert client.get("https://a.invalid/page", {"x": "1"}) == "hello"
    page = seen[-1]
    assert page.url.query == b"x=1"
    assert "PosaoRadar/" in page.headers["User-Agent"]
    assert "github.com" in page.headers["User-Agent"]
    assert page.headers["Accept"]
    assert page.headers["Accept-Language"]
    client.close()


def test_user_agent_uses_the_repository_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_REPOSITORY", "me/PosaoRadar")
    assert "https://github.com/me/PosaoRadar" in build_user_agent(settings())
    monkeypatch.delenv("GITHUB_REPOSITORY")
    assert "OWNER/PosaoRadar" in build_user_agent(settings())


def test_robots_disallow_blocks_the_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        raise AssertionError("must not be fetched")

    client = client_for(httpx.MockTransport(handler), Clock())
    with pytest.raises(RobotsDisallowed):
        client.get("https://a.invalid/konkurs/1")


def test_unreadable_robots_blocks_everything() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    clock = Clock()
    client = client_for(httpx.MockTransport(handler), clock)
    with pytest.raises(RobotsDisallowed):
        client.get("https://a.invalid/page")


def test_requests_to_one_host_are_spaced_by_the_robots_crawl_delay() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        return httpx.Response(200, text="ok")

    clock = Clock()
    client = client_for(httpx.MockTransport(handler), clock)
    client.get("https://a.invalid/1")
    client.get("https://a.invalid/2")
    client.get("https://a.invalid/3")
    # robots.txt, page 1, page 2, page 3 are four requests; the crawl delay (5 s) beats the 2 s default
    assert all(s >= 4.99 for s in clock.sleeps)
    assert len(clock.sleeps) == 3


def test_configured_host_delay_and_independent_hosts() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404 if request.url.path == "/robots.txt" else 200, text="ok")

    clock = Clock()
    client = client_for(httpx.MockTransport(handler), clock)
    client.get("https://slow.invalid/1")
    client.get("https://slow.invalid/2")
    assert max(clock.sleeps) >= 9.99
    clock.sleeps.clear()
    client.get("https://other.invalid/1")
    # A new host's first request (robots.txt) goes out at once; the page waits the 2 s default.
    assert clock.sleeps == [2.0]


def test_retries_429_and_5xx_with_back_off_then_succeeds() -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "7"})
        if attempts["n"] == 2:
            return httpx.Response(503)
        return httpx.Response(200, text="finally")

    clock = Clock()
    client = client_for(httpx.MockTransport(handler), clock)
    assert client.get("https://a.invalid/p") == "finally"
    assert 7.0 in clock.sleeps  # Retry-After was honoured


def test_gives_up_after_the_retry_limit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404 if request.url.path == "/robots.txt" else 500)

    client = client_for(httpx.MockTransport(handler), Clock())
    with pytest.raises(FetchError, match="giving up"):
        client.get("https://a.invalid/p")


def test_client_errors_fail_immediately() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        calls["n"] += 1
        return httpx.Response(404)

    client = client_for(httpx.MockTransport(handler), Clock())
    with pytest.raises(FetchError, match="HTTP 404"):
        client.get("https://a.invalid/missing")
    assert calls["n"] == 1


def test_network_errors_are_retried() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    client = client_for(httpx.MockTransport(handler), Clock(), respect_robots=False)
    with pytest.raises(FetchError, match="ConnectError"):
        client.get("https://a.invalid/p")


def test_post_form_sends_form_data_and_the_ajax_header() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, text="[]")

    client = client_for(httpx.MockTransport(handler), Clock(), respect_robots=False)
    assert (
        client.post_form("https://a.invalid/get-applications", {"filters[active]": "true"}) == "[]"
    )
    request = seen[-1]
    assert request.method == "POST"
    assert request.headers["X-Requested-With"] == "XMLHttpRequest"
    assert b"filters%5Bactive%5D=true" in request.content


# --- M2: PDFs and an extra certificate -------------------------------------------------------


def pdf_client(body: bytes, converter: object) -> PoliteClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=body)

    clock = Clock()
    return PoliteClient(
        settings(),
        transport=httpx.MockTransport(handler),
        clock=clock.time,
        sleep=clock.sleep,
        pdf_to_text=converter,  # type: ignore[arg-type]
    )


def test_get_pdf_text_downloads_then_converts() -> None:
    received: list[bytes] = []

    def convert(data: bytes) -> str:
        received.append(data)
        return "извлечени текст"

    client = pdf_client(b"%PDF-1.7 fake", convert)
    assert client.get_pdf_text("https://nsz.invalid/a.pdf") == "извлечени текст"
    assert received == [b"%PDF-1.7 fake"]


def test_get_pdf_text_refuses_an_oversized_download(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("posaoradar.http.MAX_PDF_BYTES", 10)
    client = pdf_client(b"x" * 11, lambda data: "never")
    with pytest.raises(FetchError, match="larger than"):
        client.get_pdf_text("https://nsz.invalid/a.pdf")


def test_run_pdftotext_reports_a_missing_binary_and_a_failing_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("posaoradar.http.shutil.which", lambda name: None)
    with pytest.raises(FetchError, match="not installed"):
        run_pdftotext(b"%PDF")

    monkeypatch.setattr("posaoradar.http.shutil.which", lambda name: "/usr/bin/pdftotext")

    def failing(*args: object, **kwargs: object) -> object:
        raise subprocess.CalledProcessError(1, "pdftotext")

    monkeypatch.setattr("posaoradar.http.subprocess.run", failing)
    with pytest.raises(FetchError, match="pdftotext failed"):
        run_pdftotext(b"%PDF")


def test_run_pdftotext_decodes_utf8_output(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("posaoradar.http.shutil.which", lambda name: "/usr/bin/pdftotext")
    calls: list[list[str]] = []

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        calls.append(command)
        return subprocess.CompletedProcess(
            command, 0, stdout="Наставник информатике".encode(), stderr=b""
        )

    monkeypatch.setattr("posaoradar.http.subprocess.run", fake_run)
    assert run_pdftotext(b"%PDF") == "Наставник информатике"
    assert calls[0][:3] == ["/usr/bin/pdftotext", "-enc", "UTF-8"]  # UTF-8, or Cyrillic is lost


def test_hosts_with_an_extra_certificate_get_their_own_client() -> None:
    clock = Clock()
    bundled = "ssl-com-tls-issuing-rsa-r1.pem"
    client = PoliteClient(
        settings(host_ca_files={"www.beograd.invalid": bundled}),
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text="ok")),
        clock=clock.time,
        sleep=clock.sleep,
        respect_robots=False,
    )
    assert set(client._host_clients) == {"www.beograd.invalid"}
    assert client.get("https://www.beograd.invalid/x") == "ok"
    assert client.get("https://other.invalid/x") == "ok"
    client.close()
    assert (
        (CERTS_DIR / bundled).read_text(encoding="utf-8").startswith("-----BEGIN CERTIFICATE-----")
    )
