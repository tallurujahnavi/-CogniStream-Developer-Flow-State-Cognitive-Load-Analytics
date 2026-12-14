"""Core domain models for CogniStream developer telemetry."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class EventType(str, Enum):
    """Supported developer telemetry event types."""

    FILE_OPEN = "file_open"
    FILE_EDIT = "file_edit"
    FILE_SWITCH = "file_switch"
    TERMINAL_RUN = "terminal_run"
    TEST_PASS = "test_pass"
    TEST_FAIL = "test_fail"
    BUILD_START = "build_start"
    BUILD_FAIL = "build_fail"
    DEBUG_START = "debug_start"
    DEBUG_END = "debug_end"
    IDLE_START = "idle_start"
    IDLE_END = "idle_end"
    PR_REVIEW = "pr_review"


@dataclass
class TelemetryEvent:
    """Represents a single normalized developer activity event."""

    event_id: str
    session_id: str
    timestamp: datetime
    event_type: EventType
    file_path: Optional[str] = None
    duration_seconds: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.event_id.strip():
            raise ValueError("event_id must be a non-empty string")
        if not self.session_id.strip():
            raise ValueError("session_id must be a non-empty string")
        if isinstance(self.event_type, str) and not isinstance(self.event_type, EventType):
            self.event_type = EventType(self.event_type)
        if self.duration_seconds < 0:
            raise ValueError("duration_seconds cannot be negative")


@dataclass
class DeveloperSession:
    """Represents a continuous developer work session containing telemetry events."""

    session_id: str
    developer_id: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    events: list[TelemetryEvent] = field(default_factory=list)
    project_name: str = ""
    branch_name: str = ""

    def __post_init__(self) -> None:
        if not self.session_id.strip():
            raise ValueError("session_id must be a non-empty string")
        if not self.developer_id.strip():
            raise ValueError("developer_id must be a non-empty string")
        if self.ended_at is not None and self.ended_at < self.started_at:
            raise ValueError("ended_at cannot be earlier than started_at")

    def add_event(self, event: TelemetryEvent) -> None:
        """Append a telemetry event belonging to this session."""
        if event.session_id != self.session_id:
            raise ValueError(
                f"Event session_id {event.session_id!r} does not match session {self.session_id!r}"
            )
        self.events.append(event)

    @property
    def event_count(self) -> int:
        """Return the number of recorded events in this session."""
        return len(self.events)

    @property
    def duration_minutes(self) -> float:
        """Return session duration in minutes, using ended_at or the latest event."""
        end_time = self.ended_at
        if end_time is None and self.events:
            end_time = max(event.timestamp for event in self.events)
        if end_time is None or end_time <= self.started_at:
            return 0.0
        return (end_time - self.started_at).total_seconds() / 60.0
