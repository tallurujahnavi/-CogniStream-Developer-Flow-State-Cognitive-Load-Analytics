"""Day 3 verification tests for mock GitHub and Jira API extractors."""

from datetime import date
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.ingestion import (
    GitHubEvent,
    JiraEvent,
    extract_github_events,
    extract_jira_events,
    parse_event,
    write_github_payload,
    write_jira_payload,
)


class TestGitHubExtractor(unittest.TestCase):
    def test_extract_github_events_is_deterministic_and_sorted(self) -> None:
        target = date(2026, 12, 15)
        first = extract_github_events(target, seed=42)
        second = extract_github_events(target, seed=42)

        self.assertEqual(first, second)
        self.assertGreaterEqual(len(first), 30)
        self.assertEqual(len({event.event_id for event in first}), len(first))
        self.assertEqual(
            first,
            sorted(first, key=lambda event: (event.event_ts, event.event_id)),
        )
        event_types = {event.event_type for event in first}
        self.assertTrue({"commit", "pr_review"}.issubset(event_types))

    def test_write_github_payload_persists_valid_json_envelope(self) -> None:
        target = date(2026, 12, 15)
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = write_github_payload(target, output_dir=Path(tmp_dir), seed=42)
            self.assertTrue(output_path.exists())
            self.assertEqual(
                output_path,
                Path(tmp_dir) / "github" / "dt=2026-12-15" / "events.json",
            )

            envelope = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(envelope["source"], "github")
            self.assertEqual(envelope["extract_date"], "2026-12-15")
            self.assertEqual(envelope["record_count"], len(envelope["events"]))
            self.assertIn("cognistream/core-platform", envelope["repositories"])

            for raw_event in envelope["events"]:
                self.assertIsInstance(parse_event(raw_event), GitHubEvent)

    def test_weekend_produces_no_github_events(self) -> None:
        self.assertEqual(extract_github_events(date(2026, 12, 19), seed=42), [])


class TestJiraExtractor(unittest.TestCase):
    def test_extract_jira_events_includes_sprint_metadata(self) -> None:
        target = date(2026, 12, 15)
        sprint_meta, events = extract_jira_events(target, seed=42)

        self.assertEqual(sprint_meta["sprint_id"], "SPR-002")
        self.assertGreaterEqual(len(events), 10)
        self.assertEqual(len({event.event_id for event in events}), len(events))
        self.assertTrue(any(event.event_type == "issue_transition" for event in events))
        self.assertTrue(
            all(event.metadata.get("sprint_id") == "SPR-002" for event in events)
        )

    def test_write_jira_payload_persists_valid_json_envelope(self) -> None:
        target = date(2026, 12, 15)
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = write_jira_payload(target, output_dir=Path(tmp_dir), seed=42)
            self.assertTrue(output_path.exists())
            self.assertEqual(
                output_path,
                Path(tmp_dir) / "jira" / "dt=2026-12-15" / "events.json",
            )

            envelope = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(envelope["source"], "jira")
            self.assertEqual(envelope["sprint"]["sprint_id"], "SPR-002")
            self.assertEqual(envelope["record_count"], len(envelope["events"]))

            for raw_event in envelope["events"]:
                self.assertIsInstance(parse_event(raw_event), JiraEvent)


if __name__ == "__main__":
    unittest.main()
