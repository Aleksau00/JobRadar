"""Polite HTTP (prd.md §7.5): robots.txt, per-host delay, back-off, honest User-Agent.

Adapters depend on the small ``Fetcher`` protocol (an interface, like in Java/C#) so that tests
and the offline run can swap in a fake that reads saved fixtures.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable, Mapping
from typing import Protocol
from urllib import robotparser
from urllib.parse import urlsplit

import httpx

from posaoradar import __version__
from posaoradar.config import HttpSettings

log = logging.getLogger(__name__)

ACCEPT = "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8"
ACCEPT_LANGUAGE = "sr-RS,sr;q=0.9,en;q=0.8"
ROBOTS_TOKEN = "PosaoRadar"


class FetchError(Exception):
    """A request failed for good (after retries) or was not allowed."""


class RobotsDisallowed(FetchError):
    """robots.txt forbids the URL for our User-Agent."""


class Fetcher(Protocol):
    def get(self, url: str, params: Mapping[str, str] | None = None) -> str: ...

    def post_form(self, url: str, data: Mapping[str, str]) -> str: ...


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
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._sleep = sleep
        self._respect_robots = respect_robots
        self._client = httpx.Client(
            transport=transport,
            timeout=settings.timeout_s,
            follow_redirects=True,
            headers={
                "User-Agent": build_user_agent(settings),
                "Accept": ACCEPT,
                "Accept-Language": ACCEPT_LANGUAGE,
            },
        )
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, robotparser.RobotFileParser] = {}

    # --- public API ---------------------------------------------------------------------

    def get(self, url: str, params: Mapping[str, str] | None = None) -> str:
        return self._fetch("GET", url, params=params, data=None)

    def post_form(self, url: str, data: Mapping[str, str]) -> str:
        return self._fetch("POST", url, params=None, data=data)

    def close(self) -> None:
        self._client.close()

    # --- internals ----------------------------------------------------------------------

    def _fetch(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, str] | None,
        data: Mapping[str, str] | None,
    ) -> str:
        if self._respect_robots:
            parser = self._robots_for(url)
            if not parser.can_fetch(ROBOTS_TOKEN, url):
                raise RobotsDisallowed(f"robots.txt disallows {url}")
        headers = {"X-Requested-With": "XMLHttpRequest"} if method == "POST" else {}
        response = self._send_with_retries(method, url, params=params, data=data, headers=headers)
        return response.text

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
                response = self._client.request(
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
