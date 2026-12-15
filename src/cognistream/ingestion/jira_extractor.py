"""Mock Jira API extractor generating issue transitions, comments, and sprint metadata."""

from datetime import date, timedelta
from pathlib import Path
import random
from typing import Any, Sequence

from cognistream.ingestion.io import sample_timestamp_in_window, write_raw_payload
from cognistream.ingestion.roster import WorkWindow, generate_daily_schedule
from cognistream.ingestion.schemas import EventSource, JiraEvent

_TEAM_PROJECT_KEYS: dict[str, str] = {
    "team-a": "PLAT",
    "team-b": "DATA",
    "team-c": "DX",
}

_STATUS_FLOW: tuple[tuple[str, str], ...] = (
    ("To Do", "In Progress"),
    ("In Progress", "In Review"),
    ("In Review", "Done"),
)

_STORY_POINTS: tuple[int, ...] = (1, 2, 3, 5, 8)


def build_sprint_metadata(target_date: date) -> dict[str, Any]:
    """Derive deterministic 2-week sprint metadata for target_date."""
    anchor = date(2026, 11, 30)
    days_since_anchor = max(0, (target_date - anchor).days)
    sprint_index = (days_since_anchor // 14) + 1
    sprint_start = anchor + timedelta(days=(sprint_index - 1) * 14)
    sprint_end = sprint_start + timedelta(days=13)
    return {
        "sprint_id": f"SPR-{sprint_index:03d}",
        "sprint_name": f"Q4 Flow Telemetry Sprint {sprint_index}",
        "start_date": sprint_start.isoformat(),
        "end_date": sprint_end.isoformat(),
        "goal": "Reduce CI/CD context-switching tax and stabilize deep-work blocks",
    }


def extract_jira_events(
    target_date: date,
    windows: Sequence[WorkWindow] | None = None,
    seed: int = 42,
) -> tuple[dict[str, Any], list[JiraEvent]]:
    """Generate deterministic daily Jira workflow and comment events with sprint info."""
    sprint_meta = build_sprint_metadata(target_date)
    active_windows = (
        list(windows)
        if windows is not None
        else generate_daily_schedule(target_date, seed=seed)
    )
    if not active_windows:
        return sprint_meta, []

    rng = random.Random(f"jira:{seed}:{target_date.isoformat()}")
    events: list[JiraEvent] = []
    date_slug = target_date.strftime("%Y%m%d")
    seq = 1

    for window in active_windows:
        dev = window.developer
        proj_key = _TEAM_PROJECT_KEYS.get(dev.team_id, "ENG")
        transition_count = rng.randint(1, 3)

        for _ in range(transition_count):
            from_status, to_status = rng.choice(_STATUS_FLOW)
            issue_num = rng.randint(101, 499)
            events.append(
                JiraEvent(
                    event_id=f"jira-{date_slug}-{seq:04d}",
                    team_id=dev.team_id,
                    developer_id=dev.developer_id,
                    event_ts=sample_timestamp_in_window(
                        rng, window.shift_start_utc, window.shift_end_utc
                    ),
                    event_type="issue_transition",
                    issue_key=f"{proj_key}-{issue_num}",
                    from_status=from_status,
                    to_status=to_status,
                    story_points=rng.choice(_STORY_POINTS),
                    metadata={
                        "sprint_id": sprint_meta["sprint_id"],
                        "priority": rng.choice(("Medium", "High", "Critical")),
                    },
                )
            )
            seq += 1

        if rng.random() < 0.7:
            issue_num = rng.randint(101, 499)
            event_ts = sample_timestamp_in_window(
                rng, window.deep_work_start_utc, window.deep_work_end_utc
            )
            events.append(
                JiraEvent(
                    event_id=f"jira-{date_slug}-{seq:04d}",
                    team_id=dev.team_id,
                    developer_id=dev.developer_id,
                    event_ts=event_ts,
                    event_type="comment_added",
                    issue_key=f"{proj_key}-{issue_num}",
                    story_points=rng.choice(_STORY_POINTS),
                    metadata={
                        "sprint_id": sprint_meta["sprint_id"],
                        "interrupts_deep_work": True,
                    },
                )
            )
            seq += 1

    events.sort(key=lambda event: (event.event_ts, event.event_id))
    return sprint_meta, events


def write_jira_payload(
    target_date: date,
    output_dir: Path | None = None,
    seed: int = 42,
) -> Path:
    """Extract Jira events for target_date and persist them with sprint metadata."""
    sprint_meta, events = extract_jira_events(target_date=target_date, seed=seed)
    return write_raw_payload(
        source=EventSource.JIRA,
        extract_date=target_date.isoformat(),
        events=events,
        output_dir=output_dir,
        extra_metadata={"sprint": sprint_meta},
    )
