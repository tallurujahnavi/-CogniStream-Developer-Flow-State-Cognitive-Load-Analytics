"""Validation rules for incoming developer telemetry events and sessions."""

from __future__ import annotations

from cognistream.config import CogniStreamConfig
from cognistream.models import DeveloperSession, EventType, TelemetryEvent

_FILE_REQUIRED_EVENTS = {
    EventType.FILE_OPEN,
    EventType.FILE_EDIT,
    EventType.FILE_SWITCH,
}


class ValidationError(ValueError):
    """Raised when telemetry events or sessions fail validation rules."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def validate_event(
    event: TelemetryEvent,
    config: CogniStreamConfig | None = None,
) -> list[str]:
    """Validate a single TelemetryEvent and return a list of error messages."""
    cfg = config or CogniStreamConfig()
    errors: list[str] = []

    if event.duration_seconds > cfg.max_event_duration_seconds:
        errors.append(
            f"event {event.event_id!r} duration_seconds ({event.duration_seconds}) "
            f"exceeds max_event_duration_seconds ({cfg.max_event_duration_seconds})"
        )

    if event.event_type in _FILE_REQUIRED_EVENTS and not (event.file_path or "").strip():
        errors.append(
            f"event {event.event_id!r} of type {event.event_type.value!r} requires a non-empty file_path"
        )

    return errors


def validate_session(
    session: DeveloperSession,
    config: CogniStreamConfig | None = None,
) -> list[str]:
    """Validate a DeveloperSession and all of its telemetry events."""
    cfg = config or CogniStreamConfig()
    errors: list[str] = []
    seen_event_ids: set[str] = set()
    previous_ts = None

    for event in session.events:
        if event.session_id != session.session_id:
            errors.append(
                f"event {event.event_id!r} session_id {event.session_id!r} "
                f"does not match session {session.session_id!r}"
            )

        if event.event_id in seen_event_ids:
            errors.append(f"duplicate event_id {event.event_id!r} in session {session.session_id!r}")
        seen_event_ids.add(event.event_id)

        if event.timestamp < session.started_at:
            errors.append(
                f"event {event.event_id!r} timestamp precedes session started_at"
            )
        if session.ended_at is not None and event.timestamp > session.ended_at:
            errors.append(
                f"event {event.event_id!r} timestamp exceeds session ended_at"
            )
        if previous_ts is not None and event.timestamp < previous_ts:
            errors.append(
                f"event {event.event_id!r} timestamp is out of chronological order"
            )
        previous_ts = event.timestamp

        errors.extend(validate_event(event, cfg))

    return errors


def assert_valid_event(
    event: TelemetryEvent,
    config: CogniStreamConfig | None = None,
) -> None:
    """Raise ValidationError if the event fails validation."""
    errors = validate_event(event, config)
    if errors:
        raise ValidationError(errors)


def assert_valid_session(
    session: DeveloperSession,
    config: CogniStreamConfig | None = None,
) -> None:
    """Raise ValidationError if the session or any of its events fail validation."""
    errors = validate_session(session, config)
    if errors:
        raise ValidationError(errors)
