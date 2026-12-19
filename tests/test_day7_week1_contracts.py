"""Day 7 Week 1 end-to-end ingestion contract and alignment verification tests."""

from datetime import date, datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.ingestion import (
    EventSource,
    generate_developer_roster,
    parse_event,
    run_daily_ingestion,
)


def _load_dag():
    dag_path = ROOT / "airflow" / "dags" / "cognistream_daily_ingestion.py"
    spec = importlib.util.spec_from_file_location("cognistream_daily_ingestion", dag_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.dag


class TestWeek1EndToEndContracts(unittest.TestCase):
    def test_multi_day_ingestion_cross_source_integrity(self) -> None:
        roster = generate_developer_roster(seed=42)
        valid_dev_teams = {dev.developer_id: dev.team_id for dev in roster}
        seen_event_ids: set[str] = set()

        weekdays = [date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16)]
        saturday = date(2026, 12, 19)

        with tempfile.TemporaryDirectory() as tmp_dir:
            raw_root = Path(tmp_dir)

            for day in weekdays:
                summary = run_daily_ingestion(target_date=day, output_dir=raw_root, seed=42)
                self.assertGreater(summary["total_records"], 650)

                manifest = json.loads(
                    Path(summary["manifest_path"]).read_text(encoding="utf-8")
                )
                self.assertEqual(manifest["extract_date"], day.isoformat())
                self.assertEqual(len(manifest["sources"]), 4)

                for source_meta in manifest["sources"]:
                    payload_path = Path(source_meta["output_path"])
                    self.assertTrue(payload_path.exists())
                    envelope = json.loads(payload_path.read_text(encoding="utf-8"))
                    self.assertEqual(envelope["source"], source_meta["source"])
                    self.assertEqual(envelope["record_count"], len(envelope["events"]))

                    for raw_event in envelope["events"]:
                        parsed = parse_event(raw_event)
                        self.assertNotIn(parsed.event_id, seen_event_ids)
                        seen_event_ids.add(parsed.event_id)

                        self.assertIn(parsed.developer_id, valid_dev_teams)
                        self.assertEqual(
                            parsed.team_id,
                            valid_dev_teams[parsed.developer_id],
                        )
                        self.assertEqual(parsed.event_ts.tzinfo, timezone.utc)
                        self.assertIsInstance(parsed.event_ts, datetime)

            weekend_summary = run_daily_ingestion(
                target_date=saturday, output_dir=raw_root, seed=42
            )
            self.assertEqual(weekend_summary["total_records"], 0)

    def test_airflow_dag_covers_all_event_sources_and_team_alignment(self) -> None:
        dag = _load_dag()
        extract_ids = {f"extract_{src.value}" for src in EventSource}
        self.assertTrue(extract_ids.issubset(set(dag.task_dict.keys())))
        self.assertTrue(dag.catchup)
        self.assertGreaterEqual(dag.default_args["retries"], 3)

        roster_teams = sorted({dev.team_id for dev in generate_developer_roster(seed=42)})
        telemetry_ts = (ROOT / "frontend" / "src" / "types" / "telemetry.ts").read_text(
            encoding="utf-8"
        )
        for team_id in roster_teams:
            self.assertIn(f'"{team_id}"', telemetry_ts)


if __name__ == "__main__":
    unittest.main()
