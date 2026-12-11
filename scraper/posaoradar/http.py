"""Polite HTTP (prd.md §7.5): robots.txt, per-host delay, back-off, honest User-Agent.

Adapters depend on the small ``Fetcher`` protocol (an interface, like in Java/C#) so that tests
and the offline run can swap in a fake that reads saved fixtures.
"""

from __future__ import annotations

import logging
import os
import shutil
import ssl
import subprocess
import tempfile
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol
from urllib import robotparser
from urllib.parse import urlsplit

import certifi
import httpx

from posaoradar import __version__
from posaoradar.config import HttpSettings

log = logging.getLogger(__name__)

ACCEPT = "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8"
ACCEPT_LANGUAGE = "sr-RS,sr;q=0.9,en;q=0.8"
ROBOTS_TOKEN = "PosaoRadar"
CERTS_DIR = Path(__file__).resolve().parent / "certs"
MAX_PDF_BYTES = 40 * 1024 * 1024  # the weekly NSZ issue is about 8.5 MB
PDFTOTEXT_TIMEOUT_S = 120


class FetchError(Exception):
    """A request failed for good (after retries) or was not allowed."""


class RobotsDisallowed(FetchError):
    """robots.txt forbids the URL for our User-Agent."""


class Fetcher(Protocol):
    def get(self, url: str, params: Mapping[str, str] | None = None) -> str: ...

    def post_form(self, url: str, data: Mapping[str, str]) -> str: ...

    def get_pdf_text(self, url: str) -> str:
        """Download a PDF and return its text (UTF-8, reading order, no layout)."""
        ...


def run_pdftotext(data: bytes) -> str:
    """Text of a PDF through poppler's ``pdftotext -enc UTF-8`` (non-layout mode, see M0).

    The ``-enc UTF-8`` option matters: the default Latin-1 output drops Cyrillic letters.
    """
    binary = shutil.which("pdftotext")
    if binary is None:
        raise FetchError("pdftotext is not installed (apt install poppler-utils)")
    with tempfile.TemporaryDirectory() as folder:
        pdf_path = Path(folder) / "input.pdf"
        pdf_path.write_bytes(data)
        try:
            done = subprocess.run(  # noqa: S603 - fixed argument list, no shell
                [binary, "-enc", "UTF-8", str(pdf_path), "-"],
                capture_output=True,
                timeout=PDFTOTEXT_TIMEOUT_S,
                check=True,
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            raise FetchError(f"pdftotext failed: {type(error).__name__}") from error
    return done.stdout.decode("utf-8", errors="replace")


def build_user_agent(settings: HttpSettings) -> str:
    repository = os.environ.get("GITHUB_REPOSITORY")
    repo_url = f"https://github.com/{repository}" if repository else settings.repo_url
    return f"PosaoRadar/{__version__} (+{repo_url}; personal non-commercial job alert)"


class PoliteClient:
    def __init__(
        self,
        settings: HttpSettings,
        *,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        respect_robots: bool = True,
        pdf_to_text: Callable[[bytes], str] = run_pdftotext,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._sleep = sleep
        self._respect_robots = respect_robots
        self._pdf_to_text = pdf_to_text
        self._transport = transport
        self._client = self._make_client(verify=True)
        # Hosts that send an incomplete certificate chain get a client that also trusts the
        # intermediate certificate we ship (certs/), instead of switching verification off.
        self._host_clients: dict[str, httpx.Client] = {
            host: self._make_client(verify=self._context_with(CERTS_DIR / file_name))
            for host, file_name in settings.host_ca_files.items()
        }
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, robotparser.RobotFileParser] = {}

    def _make_client(self, *, verify: ssl.SSLContext | bool) -> httpx.Client:
        return httpx.Client(
            transport=self._transport,
            verify=verify,
            timeout=self._settings.timeout_s,
            follow_redirects=True,
            headers={
                "User-Agent": build_user_agent(self._settings),
                "Accept": ACCEPT,
                "Accept-Language": ACCEPT_LANGUAGE,
            },
        )

    @staticmethod
    def _context_with(extra_ca_file: Path) -> ssl.SSLContext:
        context = ssl.create_default_context(cafile=certifi.where())
        context.load_verify_locations(cafile=str(extra_ca_file))
        return context

    # --- public API ---------------------------------------------------------------------

    def get(self, url: str, params: Mapping[str, str] | None = None) -> str:
        return self._fetch("GET", url, params=params, data=None).text

    def post_form(self, url: str, data: Mapping[str, str]) -> str:
        return self._fetch("POST", url, params=None, data=data).text

    def get_pdf_text(self, url: str) -> str:
        response = self._fetch("GET", url, params=None, data=None)
        if len(response.content) > MAX_PDF_BYTES:
            raise FetchError(f"{url} is larger than {MAX_PDF_BYTES} bytes")
        return self._pdf_to_text(response.content)

    def close(self) -> None:
        self._client.close()
        for client in self._host_clients.values():
            client.close()

    # --- internals ----------------------------------------------------------------------

    def _fetch(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, str] | None,
        data: Mapping[str, str] | None,
    ) -> httpx.Response:
        if self._respect_robots:
            parser = self._robots_for(url)
            if not parser.can_fetch(ROBOTS_TOKEN, url):
                raise RobotsDisallowed(f"robots.txt disallows {url}")
        headers = {"X-Requested-With": "XMLHttpRequest"} if method == "POST" else {}
        return self._send_with_retries(method, url, params=params, data=data, headers=headers)

    def _delay_for(self, host: str) -> float:
        delay = max(self._settings.default_delay_s, self._settings.host_delays_s.get(host, 0.0))
        parser = self._robots.get(host)
        if parser is not None:
            crawl = parser.crawl_delay(ROBOTS_TOKEN)
            if crawl is not None:
                delay = max(delay, float(crawl))
        return delay

    def _wait_for_slot(self, host: str) -> None:
        last = self._last_request.get(host)
        if last is not None:
            wait = self._delay_for(host) - (self._clock() - last)
            if wait > 0:
                self._sleep(wait)
        self._last_request[host] = self._clock()

    def _send_with_retries(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, str] | None,
        data: Mapping[str, str] | None,
        headers: Mapping[str, str],
    ) -> httpx.Response:
        host = urlsplit(url).netloc
        attempts = self._settings.max_retries + 1
        last_problem = "no attempt made"
        for attempt in range(attempts):
            self._wait_for_slot(host)
            try:
                client = self._host_clients.get(host, self._client)
                response = client.request(
                    method, url, params=params, data=data, headers=headers
                )
            except httpx.TransportError as error:
                last_problem = f"{type(error).__name__}: {error}"
            else:
                if response.status_code == 429 or response.status_code >= 500:
                    last_problem = f"HTTP {response.status_code}"
                    self._back_off(attempt, response)
                    continue
                if response.status_code >= 400:
                    raise FetchError(f"HTTP {response.status_code} for {url}")
                return response
            self._back_off(attempt, None)
        raise FetchError(f"giving up on {url} after {attempts} attempts ({last_problem})")

    def _back_off(self, attempt: int, response: httpx.Response | None) -> None:
        wait = 2.0 ** (attempt + 1)
        if response is not None:
            retry_after = response.headers.get("Retry-After", "")
            if retry_after.isdigit():
                wait = float(retry_after)
        wait = min(wait, self._settings.max_retry_after_s)
        log.warning("backing off %.0f s", wait)
        self._sleep(wait)

    def _robots_for(self, url: str) -> robotparser.RobotFileParser:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        cached = self._robots.get(parts.netloc)
        if cached is not None:
            return cached
        parser = robotparser.RobotFileParser()
        try:
            response = self._send_with_retries(
                "GET", f"{origin}/robots.txt", params=None, data=None, headers={}
            )
            parser.parse(response.text.splitlines())
        except FetchError as error:
            if "HTTP 4" in str(error):
                parser.parse([])  # no robots.txt (404 and friends): everything is allowed
            else:
                raise RobotsDisallowed(f"cannot read robots.txt of {origin}: {error}") from error
        self._robots[parts.netloc] = parser
        return parser
