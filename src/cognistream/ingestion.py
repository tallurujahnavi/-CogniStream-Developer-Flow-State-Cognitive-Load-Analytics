"""JSON and JSONL telemetry event ingestion and schema parsing."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from cognistream.config import CogniStreamConfig
from cognistream.models import DeveloperSession, EventType, TelemetryEvent
from cognistream.validation import assert_valid_event, assert_valid_session


class IngestionError(ValueError):
    """Raised when telemetry JSON/JSONL input cannot be parsed or fails schema checks."""


def parse_timestamp(value: Any) -> datetime:
    """Parse an ISO-8601 timestamp string (including trailing 'Z') into a datetime."""
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value.strip():
        raise IngestionError(f"Invalid timestamp value: {value!r}")
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"
    try:
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise IngestionError(f"Invalid ISO-8601 timestamp {value!r}") from exc


def _require_fields(payload: Mapping[str, Any], required: tuple[str, ...], label: str) -> None:
    missing = [field for field in required if field not in payload or payload[field] is None]
    if missing:
        raise IngestionError(f"Missing required {label} field(s): {', '.join(missing)}")


def event_from_dict(payload: Mapping[str, Any]) -> TelemetryEvent:
    """Convert a raw dictionary into a validated TelemetryEvent."""
    if not isinstance(payload, Mapping):
        raise IngestionError("Event payload must be a JSON object")

    _require_fields(payload, ("event_id", "session_id", "timestamp", "event_type"), "event")

    raw_type = payload["event_type"]
    try:
        event_type = raw_type if isinstance(raw_type, EventType) else EventType(str(raw_type))
    except ValueError as exc:
        raise IngestionError(f"Unsupported event_type {raw_type!r}") from exc

    raw_duration = payload.get("duration_seconds", 0.0)
    try:
        duration_seconds = float(raw_duration)
    except (TypeError, ValueError) as exc:
        raise IngestionError(f"Invalid duration_seconds {raw_duration!r}") from exc

    metadata = payload.get("metadata", {})
    if metadata is None:
        metadata = {}
    if not isinstance(metadata, Mapping):
        raise IngestionError("Event metadata must be a JSON object")

    try:
        return TelemetryEvent(
            event_id=str(payload["event_id"]),
            session_id=str(payload["session_id"]),
            timestamp=parse_timestamp(payload["timestamp"]),
            event_type=event_type,
            file_path=payload.get("file_path"),
            duration_seconds=duration_seconds,
            metadata=dict(metadata),
        )
    except ValueError as exc:
        raise IngestionError(str(exc)) from exc


def session_from_dict(payload: Mapping[str, Any]) -> DeveloperSession:
    """Convert a raw dictionary into a DeveloperSession."""
    if not isinstance(payload, Mapping):
        raise IngestionError("Session payload must be a JSON object")

    _require_fields(payload, ("session_id", "developer_id", "started_at"), "session")

    raw_events = payload.get("events", [])
    if not isinstance(raw_events, list):
        raise IngestionError("Session 'events' must be a JSON array")

    events = [event_from_dict(item) for item in raw_events]
    ended_at = parse_timestamp(payload["ended_at"]) if payload.get("ended_at") is not None else None

    try:
        return DeveloperSession(
            session_id=str(payload["session_id"]),
            developer_id=str(payload["developer_id"]),
            started_at=parse_timestamp(payload["started_at"]),
            ended_at=ended_at,
            events=events,
            project_name=str(payload.get("project_name", "")),
            branch_name=str(payload.get("branch_name", "")),
        )
    except ValueError as exc:
        raise IngestionError(str(exc)) from exc


def load_events_from_jsonl(
    path: str | Path,
    config: CogniStreamConfig | None = None,
    validate: bool = True,
) -> list[TelemetryEvent]:
    """Load telemetry events from a JSONL file (one JSON object per line)."""
    file_path = Path(path)
    events: list[TelemetryEvent] = []

    with file_path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                payload = json.loads(stripped)
                event = event_from_dict(payload)
                if validate:
                    assert_valid_event(event, config)
            except (json.JSONDecodeError, ValueError) as exc:
                raise IngestionError(f"Line {line_number}: {exc}") from exc
            events.append(event)

    return events


def load_session_from_json(
    path: str | Path,
    config: CogniStreamConfig | None = None,
    validate: bool = True,
) -> DeveloperSession:
    """Load a full DeveloperSession from a JSON file."""
    file_path = Path(path)
    try:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        session = session_from_dict(payload)
        if validate:
            assert_valid_session(session, config)
    except (json.JSONDecodeError, ValueError) as exc:
        raise IngestionError(f"{file_path.name}: {exc}") from exc
    return session


def group_events_into_sessions(
    events: Iterable[TelemetryEvent],
    developer_id: str = "unknown",
) -> dict[str, DeveloperSession]:
    """Group a flat stream of events by session_id in chronological order."""
    grouped: dict[str, list[TelemetryEvent]] = defaultdict(list)
    for event in events:
        grouped[event.session_id].append(event)

    sessions: dict[str, DeveloperSession] = {}
    for session_id, session_events in grouped.items():
        ordered = sorted(session_events, key=lambda item: item.timestamp)
        sessions[session_id] = DeveloperSession(
            session_id=session_id,
            developer_id=developer_id,
            started_at=ordered[0].timestamp,
            ended_at=ordered[-1].timestamp,
            events=ordered,
        )
    return sessions
