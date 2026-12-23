"""Day 10 verification tests for Polars Slack classification and VSCode session merging."""

from datetime import date, datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.ingestion import write_slack_payload, write_vscode_payload
from cognistream.processing import (
    IDE_SESSION_SCHEMA,
    SLACK_SCHEMA,
    VSCODE_SCHEMA,
    classify_slack_category,
    merge_vscode_heartbeats_to_sessions,
    normalize_slack_payload,
    normalize_slack_records,
    normalize_vscode_payload,
    normalize_vscode_records,
)


class TestSlackPolarsCleaner(unittest.TestCase):
    def test_classify_and_normalize_slack_events_assigns_penalties(self) -> None:
        self.assertEqual(classify_slack_category(None, "#deploy-alerts", True), "cicd_bot_alert")
        self.assertEqual(classify_slack_category(None, "DM", False), "human_dm")
        self.assertEqual(classify_slack_category(None, "#engineering", False), "channel_mention")

        df = normalize_slack_records(
            [
                {
                    "event_id": "slk-1",
                    "source": "slack",
                    "team_id": "team-a",
                    "developer_id": "dev-001",
                    "event_ts": "2026-12-22T09:35:00Z",
                    "category": "cicd_bot_alert",
                    "channel": "#deploy-alerts",
                    "sender_id": "B_CICD_BOT",
                    "is_bot": True,
                    "interrupts_focus": True,
                    "message_summary": "Build failed",
                    "metadata": {"build_id": 501, "severity": "high", "in_deep_work_window": True},
                },
                {
                    "event_id": "slk-2",
                    "source": "slack",
                    "team_id": "team-c",
                    "developer_id": "dev-008",
                    "event_ts": "2026-12-22T18:00:00Z",
                    "category": "channel_mention",
                    "channel": "#dx-frontend",
                    "sender_id": "U0009",
                    "is_bot": False,
                    "interrupts_focus": False,
                    "message_summary": "Async update",
                },
            ]
        )

        self.assertEqual(dict(df.schema), SLACK_SCHEMA)
        self.assertEqual(df.height, 2)
        rows = {row["event_id"]: row for row in df.iter_rows(named=True)}
        self.assertEqual(rows["slk-1"]["recovery_penalty_minutes"], 15.0)
        self.assertEqual(rows["slk-1"]["build_id"], 501)
        self.assertEqual(rows["slk-2"]["recovery_penalty_minutes"], 0.0)

    def test_normalize_slack_payload_writes_parquet(self) -> None:
        target = date(2026, 12, 22)
        with tempfile.TemporaryDirectory() as tmp_dir:
            raw_path = write_slack_payload(target, output_dir=Path(tmp_dir) / "raw", seed=42)
            df, out_path = normalize_slack_payload(
                raw_path, processed_dir=Path(tmp_dir) / "processed"
            )
            self.assertTrue(out_path.exists())
            reloaded = pl.read_parquet(out_path)
            self.assertEqual(reloaded.height, df.height)
            self.assertEqual(
                set(reloaded["category"].unique().to_list()),
                {"cicd_bot_alert", "human_dm", "channel_mention"},
            )


class TestVSCodeSessionMerger(unittest.TestCase):
    def test_merge_vscode_heartbeats_groups_contiguous_and_splits_gaps(self) -> None:
        heartbeats = normalize_vscode_records(
            [
                {
                    "event_id": "ide-1",
                    "team_id": "team-a",
                    "developer_id": "dev-001",
                    "event_ts": "2026-12-22T09:00:00Z",
                    "workspace": "core",
                    "language": "python",
                    "active_file": "a.py",
                    "duration_seconds": 300,
                    "keystrokes": 200,
                    "is_focused": True,
                    "metadata": {"session_label": "deep_work"},
                },
                {
                    "event_id": "ide-2",
                    "team_id": "team-a",
                    "developer_id": "dev-001",
                    "event_ts": "2026-12-22T09:05:00Z",
                    "workspace": "core",
                    "language": "python",
                    "active_file": "a.py",
                    "duration_seconds": 300,
                    "keystrokes": 250,
                    "is_focused": True,
                    "metadata": {"session_label": "deep_work"},
                },
                {
                    "event_id": "ide-3-unfocused",
                    "team_id": "team-a",
                    "developer_id": "dev-001",
                    "event_ts": "2026-12-22T09:10:00Z",
                    "workspace": "core",
                    "language": "python",
                    "active_file": "a.py",
                    "duration_seconds": 300,
                    "keystrokes": 10,
                    "is_focused": False,
                },
                {
                    "event_id": "ide-4-after-gap",
                    "team_id": "team-a",
                    "developer_id": "dev-001",
                    "event_ts": "2026-12-22T10:00:00Z",
                    "workspace": "core",
                    "language": "python",
                    "active_file": "b.py",
                    "duration_seconds": 300,
                    "keystrokes": 180,
                    "is_focused": True,
                    "metadata": {"session_label": "maintenance"},
                },
            ]
        )

        self.assertEqual(dict(heartbeats.schema), VSCODE_SCHEMA)
        sessions = merge_vscode_heartbeats_to_sessions(heartbeats, max_gap_seconds=300)
        self.assertEqual(dict(sessions.schema), IDE_SESSION_SCHEMA)
        self.assertEqual(sessions.height, 2)

        first = sessions.row(0, named=True)
        self.assertEqual(first["event_ts"], datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc))
        self.assertEqual(
            first["session_end_ts"], datetime(2026, 12, 22, 9, 10, tzinfo=timezone.utc)
        )
        self.assertEqual(first["duration_minutes"], 10.0)
        self.assertEqual(first["keystrokes"], 450)
        self.assertEqual(first["heartbeat_count"], 2)
        self.assertTrue(first["is_deep_work"])

        second = sessions.row(1, named=True)
        self.assertEqual(second["duration_minutes"], 5.0)
        self.assertFalse(second["is_deep_work"])

    def test_normalize_vscode_payload_merges_daily_sessions_and_writes_parquet(self) -> None:
        target = date(2026, 12, 22)
        with tempfile.TemporaryDirectory() as tmp_dir:
            raw_path = write_vscode_payload(target, output_dir=Path(tmp_dir) / "raw", seed=42)
            hb_df, sessions_df, hb_path, sess_path = normalize_vscode_payload(
                raw_path, processed_dir=Path(tmp_dir) / "processed"
            )
            self.assertTrue(hb_path.exists())
            self.assertTrue(sess_path.exists())
            self.assertEqual(hb_df.height, 600)

            # 10 developers * 4-hour deep_work + maintenance blocks (unfocused heartbeats split maintenance)
            reloaded_sessions = pl.read_parquet(sess_path)
            self.assertEqual(reloaded_sessions.height, sessions_df.height)
            self.assertGreaterEqual(reloaded_sessions.height, 20)
            deep_sessions = reloaded_sessions.filter(pl.col("is_deep_work"))
            self.assertEqual(deep_sessions.height, 10)
            self.assertTrue(all(d == 240.0 for d in deep_sessions["duration_minutes"].to_list()))


if __name__ == "__main__":
    unittest.main()
