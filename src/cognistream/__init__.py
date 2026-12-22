"""CogniStream: Developer Flow State & Cognitive Load Analytics."""

from cognistream.config import CogniStreamConfig
from cognistream.detectors import (
    ContextSwitchEvent,
    ContextSwitchSummary,
    FocusBlock,
    FocusBlockSummary,
    detect_context_switches,
    detect_focus_blocks,
)
from cognistream.generator import (
    SessionProfile,
    generate_synthetic_session,
    generate_synthetic_sessions,
    session_to_dict,
    write_sessions_jsonl,
)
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
from cognistream.scoring import CognitiveLoadBreakdown, score_cognitive_load
from cognistream.storage import SessionRepository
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
    "CognitiveLoadBreakdown",
    "ContextSwitchEvent",
    "ContextSwitchSummary",
    "DeveloperSession",
    "EventType",
    "FocusBlock",
    "FocusBlockSummary",
    "IngestionError",
    "SessionProfile",
    "SessionRepository",
    "TelemetryEvent",
    "ValidationError",
    "assert_valid_event",
    "assert_valid_session",
    "detect_context_switches",
    "detect_focus_blocks",
    "event_from_dict",
    "generate_synthetic_session",
    "generate_synthetic_sessions",
    "group_events_into_sessions",
    "load_events_from_jsonl",
    "load_session_from_json",
    "parse_timestamp",
    "score_cognitive_load",
    "session_from_dict",
    "session_to_dict",
    "validate_event",
    "validate_session",
    "write_sessions_jsonl",
    "__version__",
]
