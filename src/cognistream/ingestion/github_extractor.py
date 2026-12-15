"""Mock GitHub API extractor generating commits, PRs, and code reviews."""

from datetime import date
import hashlib
from pathlib import Path
import random
from typing import Sequence

from cognistream.ingestion.io import sample_timestamp_in_window, write_raw_payload
from cognistream.ingestion.roster import WorkWindow, generate_daily_schedule
from cognistream.ingestion.schemas import EventSource, GitHubEvent

_TEAM_REPOS: dict[str, tuple[str, ...]] = {
    "team-a": ("cognistream/core-platform", "cognistream/gateway-service"),
    "team-b": ("cognistream/data-pipelines", "cognistream/feature-store"),
    "team-c": ("cognistream/dx-dashboard", "cognistream/design-tokens"),
}

_BRANCH_PREFIXES: tuple[str, ...] = ("feat", "fix", "chore", "refactor")
_REVIEW_STATES: tuple[str, ...] = ("approved", "commented", "changes_requested")


def _deterministic_sha(rng: random.Random) -> str:
    seed_bytes = f"{rng.getrandbits(128)}".encode("utf-8")
    return hashlib.sha1(seed_bytes).hexdigest()[:12]


def extract_github_events(
    target_date: date,
    windows: Sequence[WorkWindow] | None = None,
    seed: int = 42,
) -> list[GitHubEvent]:
    """Generate deterministic daily GitHub commit, PR, and review events."""
    active_windows = (
        list(windows)
        if windows is not None
        else generate_daily_schedule(target_date, seed=seed)
    )
    if not active_windows:
        return []

    rng = random.Random(f"github:{seed}:{target_date.isoformat()}")
    events: list[GitHubEvent] = []
    date_slug = target_date.strftime("%Y%m%d")
    seq = 1

    for window in active_windows:
        dev = window.developer
        repos = _TEAM_REPOS.get(dev.team_id, ("cognistream/monorepo",))
        commit_count = rng.randint(2, 5)

        for _ in range(commit_count):
            repo = rng.choice(repos)
            branch = f"{rng.choice(_BRANCH_PREFIXES)}/{dev.github_handle}-{rng.randint(10, 99)}"
            events.append(
                GitHubEvent(
                    event_id=f"gh-{date_slug}-{seq:04d}",
                    team_id=dev.team_id,
                    developer_id=dev.developer_id,
                    event_ts=sample_timestamp_in_window(
                        rng, window.shift_start_utc, window.shift_end_utc
                    ),
                    event_type="commit",
                    repo=repo,
                    branch=branch,
                    lines_added=rng.randint(12, 160),
                    lines_deleted=rng.randint(2, 65),
                    metadata={
                        "commit_sha": _deterministic_sha(rng),
                        "github_handle": dev.github_handle,
                    },
                )
            )
            seq += 1

        if rng.random() < 0.75:
            pr_num = rng.randint(100, 950)
            events.append(
                GitHubEvent(
                    event_id=f"gh-{date_slug}-{seq:04d}",
                    team_id=dev.team_id,
                    developer_id=dev.developer_id,
                    event_ts=sample_timestamp_in_window(
                        rng, window.shift_start_utc, window.shift_end_utc
                    ),
                    event_type="pr_opened",
                    repo=rng.choice(repos),
                    branch=f"feat/{dev.github_handle}-pr-{pr_num}",
                    lines_added=rng.randint(45, 320),
                    lines_deleted=rng.randint(10, 110),
                    pr_number=pr_num,
                    metadata={"github_handle": dev.github_handle},
                )
            )
            seq += 1

        review_count = rng.randint(1, 2)
        for _ in range(review_count):
            pr_num = rng.randint(100, 950)
            events.append(
                GitHubEvent(
                    event_id=f"gh-{date_slug}-{seq:04d}",
                    team_id=dev.team_id,
                    developer_id=dev.developer_id,
                    event_ts=sample_timestamp_in_window(
                        rng, window.shift_start_utc, window.shift_end_utc
                    ),
                    event_type="pr_review",
                    repo=rng.choice(repos),
                    branch="main",
                    pr_number=pr_num,
                    metadata={
                        "github_handle": dev.github_handle,
                        "review_state": rng.choice(_REVIEW_STATES),
                    },
                )
            )
            seq += 1

    events.sort(key=lambda event: (event.event_ts, event.event_id))
    return events


def write_github_payload(
    target_date: date,
    output_dir: Path | None = None,
    seed: int = 42,
) -> Path:
    """Extract GitHub events for target_date and persist them to raw JSON."""
    events = extract_github_events(target_date=target_date, seed=seed)
    repos = sorted({event.repo for event in events})
    return write_raw_payload(
        source=EventSource.GITHUB,
        extract_date=target_date.isoformat(),
        events=events,
        output_dir=output_dir,
        extra_metadata={"repositories": repos},
    )
