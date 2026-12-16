"""CogniStream: Developer Flow State & Cognitive Load Analytics."""

from cognistream.config import CogniStreamConfig
from cognistream.ingestion import (
    IngestionError,
    event_from_dict,
    group_events_into_sessions,
    load_events_from_jsonl,
    load_session_from_json,
    parse_timestamp,
    session_from_dict,
)
from cognistream.models import DeveloperSession, EventType, TelemetryEvent
from cognistream.validation import (
    ValidationError,
    assert_valid_event,
    assert_valid_session,
    validate_event,
    validate_session,
)

__version__ = "0.1.0"

__all__ = [
    "CogniStreamConfig",
    "DeveloperSession",
    "EventType",
    "IngestionError",
    "TelemetryEvent",
    "ValidationError",
    "assert_valid_event",
    "assert_valid_session",
    "event_from_dict",
    "group_events_into_sessions",
    "load_events_from_jsonl",
    "load_session_from_json",
    "parse_timestamp",
    "session_from_dict",
    "validate_event",
    "validate_session",
    "__version__",
]
