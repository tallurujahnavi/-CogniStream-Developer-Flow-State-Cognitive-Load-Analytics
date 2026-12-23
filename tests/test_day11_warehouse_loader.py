"""Day 11 verification tests for ClickHouse batch loader, idempotency, and ETL DAG."""

from datetime import date
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.ingestion import run_daily_ingestion
from cognistream.warehouse import WarehouseLoader, run_daily_etl_and_load


class _FakeQueryResult:
    def __init__(self, rows):
        self.result_rows = rows


class _FakeClickHouseClient:
    """In-memory ClickHouse client stub verifying clickhouse-connect calls."""

    def __init__(self) -> None:
        self.commands: list[str] = []
        self.tables: dict[str, list[tuple]] = {
            "raw_events": [],
            "ide_sessions": [],
            "interruptions": [],
            "flow_blocks": [],
        }

    def command(self, sql: str) -> None:
        self.commands.append(sql)

    def query(self, sql: str, parameters=None):
        for tbl in self.tables:
            if f".{tbl}" in sql:
                if "SELECT count()" in sql:
                    return _FakeQueryResult([(len(self.tables[tbl]),)])
                keys = set((parameters or {}).get("keys") or ())
                existing = [(row[0],) for row in self.tables[tbl] if row[0] in keys]
                return _FakeQueryResult(existing)
        return _FakeQueryResult([])

    def insert(self, full_table_name: str, data, column_names=None) -> None:
        tbl = full_table_name.split(".")[-1]
        self.tables[tbl].extend(tuple(row) for row in data)


def _load_etl_dag():
    dag_path = ROOT / "airflow" / "dags" / "cognistream_daily_etl.py"
    spec = importlib.util.spec_from_file_location("cognistream_daily_etl", dag_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.dag


class TestWarehouseLoaderIdempotency(unittest.TestCase):
    def test_local_fallback_loads_and_prevents_duplicates_on_rerun(self) -> None:
        target = date(2026, 12, 23)
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            raw_dir = root / "raw"
            proc_dir = root / "processed"
            db_path = root / "warehouse" / "cognistream.db"

            run_daily_ingestion(target, output_dir=raw_dir, seed=42)

            first_run = run_daily_etl_and_load(
                target_date=target,
                raw_dir=raw_dir,
                processed_dir=proc_dir,
                local_db_path=db_path,
                mode="local",
            )
            self.assertEqual(first_run["backend"], "local")
            self.assertGreater(first_run["total_inserted"], 700)
            self.assertEqual(first_run["total_skipped"], 0)

            # Re-running the same date must be strictly idempotent (0 inserted, all skipped)
            second_run = run_daily_etl_and_load(
                target_date=target,
                raw_dir=raw_dir,
                processed_dir=proc_dir,
                local_db_path=db_path,
                mode="local",
            )
            self.assertEqual(second_run["total_inserted"], 0)
            self.assertEqual(second_run["total_skipped"], first_run["total_inserted"])

            loader = WarehouseLoader(local_db_path=db_path, mode="local")
            self.assertGreater(loader.count_rows("raw_events"), 700)
            self.assertGreaterEqual(loader.count_rows("ide_sessions"), 20)
            self.assertGreater(loader.count_rows("interruptions"), 20)

    def test_clickhouse_client_mode_executes_ddl_and_deduplicates(self) -> None:
        import polars as pl
        from datetime import datetime, timezone

        fake_client = _FakeClickHouseClient()
        loader = WarehouseLoader(client=fake_client, mode="clickhouse")
        self.assertEqual(loader.backend, "clickhouse")

        sample_sessions = pl.DataFrame(
            [
                {
                    "session_id": "sess-001",
                    "team_id": "team-a",
                    "developer_id": "dev-001",
                    "event_ts": datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc),
                    "session_end_ts": datetime(2026, 12, 23, 13, 0, tzinfo=timezone.utc),
                    "duration_minutes": 240.0,
                    "workspace": "core",
                    "language": "python",
                    "keystrokes": 4200,
                    "is_deep_work": 1,
                }
            ]
        )

        res1 = loader.load_dataframe("ide_sessions", sample_sessions)
        self.assertEqual(res1.rows_inserted, 1)
        self.assertEqual(res1.rows_skipped, 0)
        self.assertEqual(loader.count_rows("ide_sessions"), 1)
        self.assertGreaterEqual(len(fake_client.commands), 5)

        res2 = loader.load_dataframe("ide_sessions", sample_sessions)
        self.assertEqual(res2.rows_inserted, 0)
        self.assertEqual(res2.rows_skipped, 1)
        self.assertEqual(loader.count_rows("ide_sessions"), 1)


class TestAirflowEtlDag(unittest.TestCase):
    def test_etl_dag_runs_end_to_end_with_local_warehouse(self) -> None:
        dag = _load_etl_dag()
        self.assertEqual(dag.dag_id, "cognistream_daily_etl")
        self.assertEqual(
            {t.task_id for t in dag.tasks},
            {"start_etl", "transform_and_load_warehouse", "finish_etl"},
        )

        target = date(2026, 12, 23)
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            raw_dir = root / "raw"
            proc_dir = root / "processed"
            db_path = root / "warehouse" / "etl.db"

            run_daily_ingestion(target, output_dir=raw_dir, seed=42)
            task = dag.get_task("transform_and_load_warehouse")
            summary = task.execute(
                context={
                    "params": {
                        "target_date": "2026-12-23",
                        "raw_dir": str(raw_dir),
                        "processed_dir": str(proc_dir),
                        "local_db_path": str(db_path),
                        "warehouse_mode": "local",
                    }
                }
            )
            self.assertEqual(summary["extract_date"], "2026-12-23")
            self.assertEqual(summary["backend"], "local")
            self.assertGreater(summary["total_inserted"], 700)


if __name__ == "__main__":
    unittest.main()
