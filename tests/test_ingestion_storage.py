"""Unit tests for synthetic generation, JSONL ingestion, and SQLite storage."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cognistream import (
    IngestionError,
    SessionProfile,
    SessionRepository,
    assert_valid_session,
    event_from_dict,
    generate_synthetic_session,
    group_events_into_sessions,
    load_events_from_jsonl,
    write_sessions_jsonl,
)


class TestIngestionAndStorage(unittest.TestCase):
    def test_synthetic_session_generation_is_valid(self) -> None:
        session = generate_synthetic_session(
            session_id="sess-test",
            profile=SessionProfile.DEEP_FLOW,
            duration_minutes=60,
            seed=42,
        )
        self.assertGreater(session.event_count, 0)
        assert_valid_session(session)

    def test_jsonl_roundtrip_and_grouping(self) -> None:
        session = generate_synthetic_session(
            session_id="sess-jsonl",
            profile=SessionProfile.BALANCED,
            duration_minutes=45,
            seed=7,
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            jsonl_path = Path(tmp_dir) / "events.jsonl"
            write_sessions_jsonl([session], jsonl_path)
            loaded_events = load_events_from_jsonl(jsonl_path)

        self.assertEqual(len(loaded_events), session.event_count)
        grouped = group_events_into_sessions(loaded_events, developer_id=session.developer_id)
        self.assertIn("sess-jsonl", grouped)
        self.assertEqual(grouped["sess-jsonl"].event_count, session.event_count)

    def test_event_from_dict_rejects_missing_fields(self) -> None:
        with self.assertRaises(IngestionError):
            event_from_dict({"event_id": "e1"})

    def test_sqlite_repository_crud(self) -> None:
        session = generate_synthetic_session(
            session_id="sess-db",
            developer_id="dev-42",
            profile=SessionProfile.DEBUGGING_LOOP,
            duration_minutes=30,
            seed=99,
        )
        with SessionRepository(":memory:") as repo:
            repo.save_session(session)
            self.assertEqual(repo.count_sessions(), 1)
            self.assertEqual(repo.count_events("sess-db"), session.event_count)

            fetched = repo.get_session("sess-db")
            self.assertIsNotNone(fetched)
            assert fetched is not None
            self.assertEqual(fetched.developer_id, "dev-42")
            self.assertEqual(fetched.event_count, session.event_count)

            listed = repo.list_sessions(developer_id="dev-42")
            self.assertEqual(len(listed), 1)

            self.assertTrue(repo.delete_session("sess-db"))
            self.assertIsNone(repo.get_session("sess-db"))
            self.assertEqual(repo.count_events(), 0)


if __name__ == "__main__":
    unittest.main()
