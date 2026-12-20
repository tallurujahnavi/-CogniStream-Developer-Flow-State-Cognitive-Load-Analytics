"""Context-switch and focus-pattern detectors for CogniStream."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from cognistream.config import CogniStreamConfig
from cognistream.models import DeveloperSession, EventType

_FILE_ACTIVITY_TYPES = {
    EventType.FILE_OPEN,
    EventType.FILE_EDIT,
    EventType.FILE_SWITCH,
}


@dataclass(frozen=True)
class ContextSwitchEvent:
    """Represents a detected context switch between files."""

    timestamp: datetime
    from_file: str
    to_file: str
    gap_seconds: float
    is_rapid: bool
    penalty: float


@dataclass(frozen=True)
class ContextSwitchSummary:
    """Aggregated context-switch metrics for a developer session."""

    session_id: str
    total_switches: int
    rapid_switches: int
    switch_rate_per_hour: float
    unique_files_touched: int
    total_penalty: float
    switches: list[ContextSwitchEvent] = field(default_factory=list)


def detect_context_switches(
    session: DeveloperSession,
    config: CogniStreamConfig | None = None,
) -> ContextSwitchSummary:
    """Detect file context switches and rapid-switching penalties in a session."""
    cfg = config or CogniStreamConfig()
    ordered = sorted(session.events, key=lambda evt: evt.timestamp)

    switches: list[ContextSwitchEvent] = []
    unique_files: set[str] = set()
    active_file: Optional[str] = None
    last_file_ts: Optional[datetime] = None

    for event in ordered:
        if not event.file_path:
            continue

        current_file = event.file_path.strip()
        if not current_file:
            continue

        unique_files.add(current_file)

        if event.event_type not in _FILE_ACTIVITY_TYPES:
            continue

        if active_file is not None and current_file != active_file and last_file_ts is not None:
            gap_seconds = max(0.0, (event.timestamp - last_file_ts).total_seconds())
            is_rapid = gap_seconds <= cfg.context_switch_window_seconds
            penalty = 1.0 if is_rapid else 0.35
            switches.append(
                ContextSwitchEvent(
                    timestamp=event.timestamp,
                    from_file=active_file,
                    to_file=current_file,
                    gap_seconds=round(gap_seconds, 2),
                    is_rapid=is_rapid,
                    penalty=penalty,
                )
            )

        active_file = current_file
        last_file_ts = event.timestamp

    duration_hours = max(session.duration_minutes / 60.0, 1e-6) if session.duration_minutes > 0 else 0.0
    switch_rate = round(len(switches) / duration_hours, 2) if duration_hours > 0 else 0.0
    rapid_count = sum(1 for item in switches if item.is_rapid)
    total_penalty = round(sum(item.penalty for item in switches), 2)

    return ContextSwitchSummary(
        session_id=session.session_id,
        total_switches=len(switches),
        rapid_switches=rapid_count,
        switch_rate_per_hour=switch_rate,
        unique_files_touched=len(unique_files),
        total_penalty=total_penalty,
        switches=switches,
    )
