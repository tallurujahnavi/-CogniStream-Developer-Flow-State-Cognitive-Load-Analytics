"""Unit tests for CogniStream domain models, configuration, and validation."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from cognistream import (
    CogniStreamConfig,
    DeveloperSession,
    EventType,
    TelemetryEvent,
    ValidationError,
    assert_valid_event,
    assert_valid_session,
    validate_event,
    validate_session,
)


class TestModelsAndConfig(unittest.TestCase):
    def test_event_creation_and_type_coercion(self) -> None:
        ts = datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc)
        evt = TelemetryEvent(
            event_id="e1",
            session_id="s1",
            timestamp=ts,
            event_type="file_edit",  # type: ignore[arg-type]
            file_path="src/app.py",
            duration_seconds=45.0,
        )
        self.assertEqual(evt.event_type, EventType.FILE_EDIT)
        self.assertEqual(evt.duration_seconds, 45.0)

    def test_event_rejects_negative_duration(self) -> None:
        with self.assertRaises(ValueError):
            TelemetryEvent(
                event_id="e1",
                session_id="s1",
                timestamp=datetime.now(timezone.utc),
                event_type=EventType.TERMINAL_RUN,
                duration_seconds=-1.0,
            )

    def test_session_duration_and_add_event(self) -> None:
        start = datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc)
        session = DeveloperSession(session_id="s1", developer_id="dev-1", started_at=start)
        session.add_event(
            TelemetryEvent(
                event_id="e1",
                session_id="s1",
                timestamp=start + timedelta(minutes=30),
                event_type=EventType.FILE_EDIT,
                file_path="main.py",
            )
        )
        self.assertEqual(session.event_count, 1)
        self.assertAlmostEqual(session.duration_minutes, 30.0)

    def test_config_requires_weights_sum_to_one(self) -> None:
        with self.assertRaises(ValueError):
            CogniStreamConfig(switch_weight=0.5, error_loop_weight=0.5, duration_weight=0.5)


class TestValidation(unittest.TestCase):
    def test_validate_event_requires_file_path_for_file_events(self) -> None:
        evt = TelemetryEvent(
            event_id="e1",
            session_id="s1",
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.FILE_SWITCH,
            file_path=None,
        )
        errors = validate_event(evt)
        self.assertEqual(len(errors), 1)
        with self.assertRaises(ValidationError):
            assert_valid_event(evt)

    def test_validate_session_detects_duplicates_and_order(self) -> None:
        start = datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc)
        e1 = TelemetryEvent(
            event_id="e1",
            session_id="s1",
            timestamp=start + timedelta(minutes=10),
            event_type=EventType.TERMINAL_RUN,
        )
        e2 = TelemetryEvent(
            event_id="e1",
            session_id="s1",
            timestamp=start + timedelta(minutes=5),
            event_type=EventType.TEST_PASS,
        )
        session = DeveloperSession(
            session_id="s1",
            developer_id="dev-1",
            started_at=start,
            events=[e1, e2],
        )
        errors = validate_session(session)
        self.assertGreaterEqual(len(errors), 2)
        with self.assertRaises(ValidationError):
            assert_valid_session(session)


if __name__ == "__main__":
    unittest.main()
