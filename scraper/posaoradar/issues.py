"""GitHub issues for source health (FR-22): open one when a source breaks, close it on recovery.

The tracker talks to the GitHub REST API with the workflow's ``GITHUB_TOKEN`` (the ``scrape``
job has ``issues: write``). Any failure is logged and swallowed: a health report must never
break the scrape itself.
"""

from __future__ import annotations

import logging
from typing import Protocol

import httpx

log = logging.getLogger(__name__)

API_URL = "https://api.github.com"
ISSUE_TITLE_PREFIX = "[PosaoRadar] source failing: "


class IssueTracker(Protocol):
    def open_issue(self, source: str, title: str, body: str) -> int | None:
        """Create an issue and return its number, or None if that did not work."""
        ...

    def close_issue(self, number: int, comment: str) -> bool:
        """Comment on the issue and close it. True when it is closed afterwards."""
        ...


class GithubIssueTracker:
    def __init__(self, client: httpx.Client, *, repository: str, token: str) -> None:
        self._client = client
        self._repository = repository
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _url(self, path: str) -> str:
        return f"{API_URL}/repos/{self._repository}/{path}"

    def open_issue(self, source: str, title: str, body: str) -> int | None:
        try:
            response = self._client.post(
                self._url("issues"),
                headers=self._headers,
                json={"title": title, "body": body},
                timeout=20.0,
            )
            response.raise_for_status()
            number = int(response.json()["number"])
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as error:
            log.warning("could not open a health issue for %s: %s", source, type(error).__name__)
            return None
        log.info("opened health issue #%d for %s", number, source)
        return number

    def close_issue(self, number: int, comment: str) -> bool:
        try:
            posted = self._client.post(
                self._url(f"issues/{number}/comments"),
                headers=self._headers,
                json={"body": comment},
                timeout=20.0,
            )
            posted.raise_for_status()
            closed = self._client.patch(
                self._url(f"issues/{number}"),
                headers=self._headers,
                json={"state": "closed", "state_reason": "completed"},
                timeout=20.0,
            )
            closed.raise_for_status()
        except httpx.HTTPError as error:
            log.warning("could not close health issue #%d: %s", number, type(error).__name__)
            return False
        return True


class RecordingIssueTracker:
    """Dry runs and tests: remembers what would have been opened or closed."""

    def __init__(self) -> None:
        self.opened: list[tuple[str, str, str]] = []
        self.closed: list[tuple[int, str]] = []
        self._next_number = 1

    def open_issue(self, source: str, title: str, body: str) -> int | None:
        self.opened.append((source, title, body))
        number = self._next_number
        self._next_number += 1
        return number

    def close_issue(self, number: int, comment: str) -> bool:
        self.closed.append((number, comment))
        return True


class NullIssueTracker:
    """No token or repository (local runs): nothing is opened."""

    def open_issue(self, source: str, title: str, body: str) -> int | None:
        del source, title, body
        return None

    def close_issue(self, number: int, comment: str) -> bool:
        del number, comment
        return False


def issue_title(source: str) -> str:
    return f"{ISSUE_TITLE_PREFIX}{source}"


def issue_body(source: str, error: str, consecutive_failures: int, run_url: str | None) -> str:
    lines = [
        f"The source `{source}` needs attention.",
        "",
        f"- Consecutive failed runs: {consecutive_failures}",
        f"- Last error: `{error[:300]}`",
    ]
    if run_url:
        lines.append(f"- Run: {run_url}")
    lines += [
        "",
        "Usually the site changed its markup or moved the page. Check the adapter in "
        f"`scraper/posaoradar/sources/` against the live page. This issue closes itself when "
        f"`{source}` works again.",
    ]
    return "\n".join(lines)
