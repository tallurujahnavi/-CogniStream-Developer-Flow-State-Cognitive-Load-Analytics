"""Mock VSCode Activity Watch extractor generating IDE focus heartbeats."""

from datetime import date, datetime, timedelta
from pathlib import Path
import random
from typing import Sequence

from cognistream.ingestion.io import write_raw_payload
from cognistream.ingestion.roster import WorkWindow, generate_daily_schedule
from cognistream.ingestion.schemas import EventSource, VSCodeActivityEvent

_TEAM_IDE_PROFILES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "team-a": (
        "cognistream-core-platform",
        "python",
        ("src/gateway/router.py", "src/auth/tokens.py", "src/workers/queue.py"),
    ),
    "team-b": (
        "cognistream-data-pipelines",
        "python",
        ("src/etl/polars_cleaner.py", "src/warehouse/loader.py", "sql/flow_blocks.sql"),
    ),
    "team-c": (
        "cognistream-dx-dashboard",
        "typescript",
        ("src/pages/FlowDashboard.tsx", "src/components/TaxChart.tsx", "src/api/client.ts"),
    ),
}

_HEARTBEAT_SECONDS = 300


def _emit_session_heartbeats(
    rng: random.Random,
    window: WorkWindow,
    session_start: datetime,
    session_end: datetime,
    workspace: str,
    language: str,
    active_file: str,
    date_slug: str,
    start_seq: int,
    session_label: str,
) -> tuple[list[VSCodeActivityEvent], int]:
    """Emit fixed 5-minute VSCode focus heartbeats across [session_start, session_end)."""
    events: list[VSCodeActivityEvent] = []
    seq = start_seq
    cursor = session_start

    while cursor < session_end:
        is_focused = True if session_label == "deep_work" else rng.random() < 0.85
        keystrokes = rng.randint(140, 340) if is_focused else rng.randint(15, 70)
        events.append(
            VSCodeActivityEvent(
                event_id=f"ide-{date_slug}-{seq:04d}",
                team_id=window.developer.team_id,
                developer_id=window.developer.developer_id,
                event_ts=cursor,
                workspace=workspace,
                language=language,
                active_file=active_file,
                duration_seconds=_HEARTBEAT_SECONDS,
                keystrokes=keystrokes,
                is_focused=is_focused,
                metadata={"session_label": session_label},
            )
        )
        seq += 1
        cursor += timedelta(seconds=_HEARTBEAT_SECONDS)

    return events, seq


def extract_vscode_events(
    target_date: date,
    windows: Sequence[WorkWindow] | None = None,
    seed: int = 42,
) -> list[VSCodeActivityEvent]:
    """Generate deterministic 5-minute VSCode Activity Watch heartbeats per developer."""
    active_windows = (
        list(windows)
        if windows is not None
        else generate_daily_schedule(target_date, seed=seed)
    )
    if not active_windows:
        return []

    rng = random.Random(f"vscode:{seed}:{target_date.isoformat()}")
    events: list[VSCodeActivityEvent] = []
    date_slug = target_date.strftime("%Y%m%d")
    seq = 1

    for window in active_windows:
        dev = window.developer
        workspace, language, files = _TEAM_IDE_PROFILES.get(
            dev.team_id,
            ("cognistream-monorepo", "python", ("src/main.py",)),
        )

        # Primary 4-hour deep-work coding session
        deep_events, seq = _emit_session_heartbeats(
            rng=rng,
            window=window,
            session_start=window.deep_work_start_utc,
            session_end=window.deep_work_end_utc,
            workspace=workspace,
            language=language,
            active_file=rng.choice(files),
            date_slug=date_slug,
            start_seq=seq,
            session_label="deep_work",
        )
        events.extend(deep_events)

        # Secondary coding session outside peak deep-work window
        if window.deep_work_end_utc + timedelta(minutes=90) <= window.shift_end_utc:
            secondary_start = window.deep_work_end_utc + timedelta(minutes=30)
            secondary_end = min(window.shift_end_utc, secondary_start + timedelta(minutes=60))
        else:
            secondary_start = window.shift_start_utc
            secondary_end = min(window.deep_work_start_utc, secondary_start + timedelta(minutes=60))

        if secondary_start < secondary_end:
            secondary_events, seq = _emit_session_heartbeats(
                rng=rng,
                window=window,
                session_start=secondary_start,
                session_end=secondary_end,
                workspace=workspace,
                language=language,
                active_file=rng.choice(files),
                date_slug=date_slug,
                start_seq=seq,
                session_label="maintenance",
            )
            events.extend(secondary_events)

    events.sort(key=lambda event: (event.event_ts, event.event_id))
    return events


def write_vscode_payload(
    target_date: date,
    output_dir: Path | None = None,
    seed: int = 42,
) -> Path:
    """Extract VSCode Activity Watch events for target_date and persist to raw JSON."""
    events = extract_vscode_events(target_date=target_date, seed=seed)
    workspaces = sorted({event.workspace for event in events})
    total_seconds = sum(event.duration_seconds for event in events)
    return write_raw_payload(
        source=EventSource.VSCODE_ACTIVITY,
        extract_date=target_date.isoformat(),
        events=events,
        output_dir=output_dir,
        extra_metadata={
            "workspaces": workspaces,
            "total_heartbeat_seconds": total_seconds,
        },
    )
