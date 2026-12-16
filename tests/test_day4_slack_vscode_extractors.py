"""Day 4 verification tests for mock Slack and VSCode Activity Watch extractors."""

from datetime import date
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.ingestion import (
    SlackCategory,
    SlackEvent,
    VSCodeActivityEvent,
    extract_slack_events,
    extract_vscode_events,
    parse_event,
    write_slack_payload,
    write_vscode_payload,
)


class TestSlackExtractor(unittest.TestCase):
    def test_extract_slack_events_models_team_a_cicd_alert_bursts(self) -> None:
        target = date(2026, 12, 16)
        first = extract_slack_events(target, seed=42)
        second = extract_slack_events(target, seed=42)

        self.assertEqual(first, second)
        self.assertEqual(len({e.event_id for e in first}), len(first))
        self.assertEqual(first, sorted(first, key=lambda e: (e.event_ts, e.event_id)))

        categories = {e.category for e in first}
        self.assertEqual(
            categories,
            {
                SlackCategory.CICD_BOT_ALERT,
                SlackCategory.HUMAN_DM,
                SlackCategory.CHANNEL_MENTION,
            },
        )

        team_a_alerts = [
            e
            for e in first
            if e.team_id == "team-a" and e.category == SlackCategory.CICD_BOT_ALERT
        ]
        team_c_alerts = [
            e
            for e in first
            if e.team_id == "team-c" and e.category == SlackCategory.CICD_BOT_ALERT
        ]
        self.assertEqual(len(team_a_alerts), 16)
        self.assertGreater(len(team_a_alerts), len(team_c_alerts))
        self.assertTrue(all(e.is_bot and e.interrupts_focus for e in team_a_alerts))

    def test_write_slack_payload_persists_valid_json_envelope(self) -> None:
        target = date(2026, 12, 16)
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = write_slack_payload(target, output_dir=Path(tmp_dir), seed=42)
            self.assertEqual(
                output_path,
                Path(tmp_dir) / "slack" / "dt=2026-12-16" / "events.json",
            )

            envelope = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(envelope["source"], "slack")
            self.assertEqual(envelope["record_count"], len(envelope["events"]))
            self.assertGreater(envelope["bot_alert_count"], 0)
            self.assertIn("cicd_bot_alert", envelope["category_counts"])

            for raw_event in envelope["events"]:
                self.assertIsInstance(parse_event(raw_event), SlackEvent)


class TestVSCodeExtractor(unittest.TestCase):
    def test_extract_vscode_events_covers_deep_work_heartbeats(self) -> None:
        target = date(2026, 12, 16)
        first = extract_vscode_events(target, seed=42)
        second = extract_vscode_events(target, seed=42)

        self.assertEqual(first, second)
        self.assertEqual(len({e.event_id for e in first}), len(first))
        self.assertEqual(first, sorted(first, key=lambda e: (e.event_ts, e.event_id)))

        # 10 devs * (48 deep-work heartbeats + 12 maintenance heartbeats) = 600
        self.assertEqual(len(first), 600)
        self.assertTrue(all(e.duration_seconds == 300 for e in first))

        deep_work_events = [
            e for e in first if e.metadata.get("session_label") == "deep_work"
        ]
        self.assertEqual(len(deep_work_events), 480)
        self.assertTrue(all(e.is_focused for e in deep_work_events))

    def test_write_vscode_payload_and_weekend_behavior(self) -> None:
        target = date(2026, 12, 16)
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = write_vscode_payload(target, output_dir=Path(tmp_dir), seed=42)
            self.assertEqual(
                output_path,
                Path(tmp_dir) / "vscode_activity" / "dt=2026-12-16" / "events.json",
            )

            envelope = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(envelope["source"], "vscode_activity")
            self.assertEqual(envelope["total_heartbeat_seconds"], 600 * 300)
            self.assertIn("cognistream-core-platform", envelope["workspaces"])

            for raw_event in envelope["events"]:
                self.assertIsInstance(parse_event(raw_event), VSCodeActivityEvent)

        saturday = date(2026, 12, 19)
        self.assertEqual(extract_slack_events(saturday, seed=42), [])
        self.assertEqual(extract_vscode_events(saturday, seed=42), [])


if __name__ == "__main__":
    unittest.main()
