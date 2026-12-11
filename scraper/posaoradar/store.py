"""Reading and writing ``state.json``, ``public/jobs.json`` and ``public/meta.json`` (§11)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from posaoradar.models import (
    Feed,
    Job,
    Meta,
    SourceHealth,
    State,
    Status,
)

STATE_FILE = "state.json"
JOBS_FILE = "public/jobs.json"
META_FILE = "public/meta.json"


def _write_json(path: Path, model: BaseModel) -> None:
    """Write sorted, indented UTF-8 JSON atomically (temp file, then rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: Any = model.model_dump(mode="json")
    text = json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temp, path)


def load_state(data_dir: Path) -> State:
    path = data_dir / STATE_FILE
    if not path.exists():
        return State()
    return State.model_validate_json(path.read_text(encoding="utf-8"))


def build_feed(state: State, now: datetime, closed_feed_days: int) -> Feed:
    """Open jobs plus those closed in the last ``closed_feed_days`` days (FR-18)."""
    cutoff = now - timedelta(days=closed_feed_days)
    jobs: list[Job] = []
    for record in state.jobs.values():
        if record.job.status is Status.OPEN or (
            record.closed_at is not None and record.closed_at >= cutoff
        ):
            jobs.append(record.job)
    jobs.sort(key=lambda job: (-job.first_seen_at.timestamp(), job.id))
    return Feed(generated_at=now, jobs=jobs)


def build_meta(state: State, now: datetime, run_url: str | None) -> Meta:
    return Meta(
        generated_at=now,
        run_url=run_url,
        sources={
            name: SourceHealth(
                last_success_at=src.last_success_at,
                last_error=src.last_error,
                items_found=src.items_found,
                consecutive_failures=src.consecutive_failures,
            )
            for name, src in sorted(state.sources.items())
        },
    )


def save_all(data_dir: Path, state: State, feed: Feed, meta: Meta) -> None:
    """Write state first and the feed last, so a crash never leaves a feed ahead of the state."""
    _write_json(data_dir / STATE_FILE, state)
    _write_json(data_dir / META_FILE, meta)
    _write_json(data_dir / JOBS_FILE, feed)


def run_url_from_env() -> str | None:
    server = os.environ.get("GITHUB_SERVER_URL")
    repository = os.environ.get("GITHUB_REPOSITORY")
    run_id = os.environ.get("GITHUB_RUN_ID")
    if server and repository and run_id:
        return f"{server}/{repository}/actions/runs/{run_id}"
    return None
