"""Day 9 verification tests for Polars GitHub and Jira JSON normalizers."""

from datetime import date, datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest

import polars as pl
import pyarrow as pa

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.ingestion import write_github_payload, write_jira_payload
from cognistream.processing import (
    GITHUB_SCHEMA,
    JIRA_SCHEMA,
    normalize_github_payload,
    normalize_github_records,
    normalize_jira_payload,
    normalize_jira_records,
    to_arrow_table,
)


class TestPolarsGitHubNormalizer(unittest.TestCase):
    def test_normalize_github_records_deduplicates_flattens_and_normalizes_utc(self) -> None:
        records = [
            {
                "event_id": "gh-101",
                "source": "github",
                "team_id": "team-a",
                "developer_id": "dev-001",
                "event_ts": "2026-12-21T15:00:00+05:30",
                "event_type": "commit",
                "repo": "cognistream/core-platform",
                "branch": "feat/flow",
                "lines_added": 20,
                "lines_deleted": 5,
                "metadata": {"commit_sha": "abc123", "github_handle": "aarav-nair"},
            },
            {
                "event_id": "gh-101",
                "source": "github",
                "team_id": "team-a",
                "developer_id": "dev-001",
                "event_ts": "2026-12-21T09:30:00Z",
                "event_type": "commit",
                "repo": "cognistream/core-platform",
                "branch": "feat/flow",
                "lines_added": 45,
                "lines_deleted": 10,
                "metadata": {"commit_sha": "def456", "github_handle": "aarav-nair"},
            },
            {
                "event_id": "gh-102",
                "source": "github",
                "team_id": "team-b",
                "developer_id": "dev-005",
                "event_ts": "2026-12-21T11:00:00",
                "event_type": "pr_review",
                "repo": "cognistream/data-pipelines",
                "pr_number": 88,
                "metadata": {"review_state": "approved"},
            },
        ]

        df = normalize_github_records(records)
        self.assertEqual(df.height, 2)
        self.assertEqual(dict(df.schema), GITHUB_SCHEMA)

        first = df.row(0, named=True)
        self.assertEqual(first["event_id"], "gh-101")
        self.assertEqual(first["lines_added"], 45)
        self.assertEqual(first["commit_sha"], "def456")
        self.assertEqual(first["event_ts"], datetime(2026, 12, 21, 9, 30, tzinfo=timezone.utc))

        second = df.row(1, named=True)
        self.assertEqual(second["pr_number"], 88)
        self.assertEqual(second["review_state"], "approved")
        self.assertEqual(second["event_ts"], datetime(2026, 12, 21, 11, 0, tzinfo=timezone.utc))

    def test_normalize_github_payload_writes_parquet_and_arrow(self) -> None:
        target = date(2026, 12, 21)
        with tempfile.TemporaryDirectory() as tmp_dir:
            raw_root = Path(tmp_dir) / "raw"
            proc_root = Path(tmp_dir) / "processed"
            raw_path = write_github_payload(target, output_dir=raw_root, seed=42)

            df, parquet_path = normalize_github_payload(raw_path, processed_dir=proc_root)
            self.assertTrue(parquet_path.exists())
            self.assertEqual(
                parquet_path,
                proc_root / "github" / "dt=2026-12-21" / "events.parquet",
            )

            reloaded = pl.read_parquet(parquet_path)
            self.assertEqual(reloaded.height, df.height)
            self.assertGreaterEqual(reloaded.height, 30)

            arrow_table = to_arrow_table(df)
            self.assertIsInstance(arrow_table, pa.Table)
            self.assertEqual(arrow_table.num_rows, df.height)


class TestPolarsJiraNormalizer(unittest.TestCase):
    def test_normalize_jira_records_uses_sprint_fallback_and_handles_empty(self) -> None:
        empty_df = normalize_jira_records([])
        self.assertTrue(empty_df.is_empty())
        self.assertEqual(dict(empty_df.schema), JIRA_SCHEMA)

        df = normalize_jira_records(
            [
                {
                    "event_id": "jira-1",
                    "source": "jira",
                    "team_id": "team-a",
                    "developer_id": "dev-001",
                    "event_ts": "2026-12-21T10:15:00Z",
                    "event_type": "comment_added",
                    "issue_key": "PLAT-120",
                    "story_points": 5,
                    "metadata": {"interrupts_deep_work": True, "priority": "High"},
                }
            ],
            sprint_meta={"sprint_id": "SPR-002"},
        )
        self.assertEqual(df.height, 1)
        row = df.row(0, named=True)
        self.assertEqual(row["sprint_id"], "SPR-002")
        self.assertTrue(row["interrupts_deep_work"])
        self.assertEqual(row["priority"], "High")

    def test_normalize_jira_payload_writes_parquet(self) -> None:
        target = date(2026, 12, 21)
        with tempfile.TemporaryDirectory() as tmp_dir:
            raw_root = Path(tmp_dir) / "raw"
            proc_root = Path(tmp_dir) / "processed"
            raw_path = write_jira_payload(target, output_dir=raw_root, seed=42)

            df, parquet_path = normalize_jira_payload(raw_path, processed_dir=proc_root)
            self.assertTrue(parquet_path.exists())
            self.assertEqual(
                parquet_path,
                proc_root / "jira" / "dt=2026-12-21" / "events.parquet",
            )
            reloaded = pl.read_parquet(parquet_path)
            self.assertEqual(reloaded.height, df.height)
            self.assertTrue(all(sid == "SPR-002" for sid in reloaded["sprint_id"].to_list()))


if __name__ == "__main__":
    unittest.main()
