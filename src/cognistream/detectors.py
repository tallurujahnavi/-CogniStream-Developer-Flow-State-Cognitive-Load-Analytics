"""Context-switch and focus-pattern detectors for CogniStream."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from cognistream.config import CogniStreamConfig
from cognistream.models import DeveloperSession, EventType, TelemetryEvent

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


@dataclass(frozen=True)
class FocusBlock:
    """Represents a sustained uninterrupted coding interval."""

    started_at: datetime
    ended_at: datetime
    duration_minutes: float
    event_count: int
    primary_file: Optional[str] = None


@dataclass(frozen=True)
class FocusBlockSummary:
    """Aggregated focus-block metrics for a developer session."""

    session_id: str
    total_focus_blocks: int
    total_focus_minutes: float
    longest_block_minutes: float
    focus_ratio: float
    blocks: list[FocusBlock] = field(default_factory=list)


def _finalize_focus_block(
    events: list[TelemetryEvent],
    min_minutes: float,
) -> Optional[FocusBlock]:
    if len(events) < 2:
        return None
    started_at = events[0].timestamp
    ended_at = events[-1].timestamp
    duration_minutes = (ended_at - started_at).total_seconds() / 60.0
    if duration_minutes < min_minutes:
        return None
    files = [evt.file_path.strip() for evt in events if evt.file_path and evt.file_path.strip()]
    primary_file = Counter(files).most_common(1)[0][0] if files else None
    return FocusBlock(
        started_at=started_at,
        ended_at=ended_at,
        duration_minutes=round(duration_minutes, 2),
        event_count=len(events),
        primary_file=primary_file,
    )


def detect_focus_blocks(
    session: DeveloperSession,
    config: CogniStreamConfig | None = None,
) -> FocusBlockSummary:
    """Detect sustained uninterrupted focus intervals in a developer session."""
    cfg = config or CogniStreamConfig()
    ordered = sorted(session.events, key=lambda evt: evt.timestamp)

    blocks: list[FocusBlock] = []
    current_events: list[TelemetryEvent] = []
    active_file: Optional[str] = None

    for event in ordered:
        if event.event_type == EventType.IDLE_START:
            block = _finalize_focus_block(current_events, cfg.min_focus_block_minutes)
            if block is not None:
                blocks.append(block)
            current_events = []
            active_file = None
            continue

        if current_events:
            gap_seconds = (event.timestamp - current_events[-1].timestamp).total_seconds()
            is_rapid_switch = (
                event.event_type == EventType.FILE_SWITCH
                and event.file_path
                and active_file is not None
                and event.file_path.strip() != active_file
                and gap_seconds <= cfg.context_switch_window_seconds
            )
            if gap_seconds > cfg.idle_threshold_seconds or is_rapid_switch:
                block = _finalize_focus_block(current_events, cfg.min_focus_block_minutes)
                if block is not None:
                    blocks.append(block)
                current_events = []

        current_events.append(event)
        if event.file_path and event.file_path.strip():
            active_file = event.file_path.strip()

    trailing = _finalize_focus_block(current_events, cfg.min_focus_block_minutes)
    if trailing is not None:
        blocks.append(trailing)

    total_focus_minutes = round(sum(b.duration_minutes for b in blocks), 2)
    longest_block = round(max((b.duration_minutes for b in blocks), default=0.0), 2)
    focus_ratio = (
        round(min(1.0, total_focus_minutes / session.duration_minutes), 4)
        if session.duration_minutes > 0
        else 0.0
    )

    return FocusBlockSummary(
        session_id=session.session_id,
        total_focus_blocks=len(blocks),
        total_focus_minutes=total_focus_minutes,
        longest_block_minutes=longest_block,
        focus_ratio=focus_ratio,
        blocks=blocks,
    )
