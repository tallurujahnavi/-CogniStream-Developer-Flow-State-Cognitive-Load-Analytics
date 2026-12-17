"""Day 5 verification tests for daily ingestion runner and Airflow DAG."""

from datetime import date
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.ingestion import EventSource, run_daily_ingestion


def _load_dag_module():
    dag_path = ROOT / "airflow" / "dags" / "cognistream_daily_ingestion.py"
    spec = importlib.util.spec_from_file_location("cognistream_daily_ingestion", dag_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _MockTI:
    def __init__(self, xcoms: dict[str, dict]) -> None:
        self._xcoms = xcoms

    def xcom_pull(self, task_ids: str):
        return self._xcoms.get(task_ids)


class TestIngestionRunner(unittest.TestCase):
    def test_run_daily_ingestion_writes_all_sources_and_manifest(self) -> None:
        target = date(2026, 12, 17)
        with tempfile.TemporaryDirectory() as tmp_dir:
            summary = run_daily_ingestion(target_date=target, output_dir=Path(tmp_dir), seed=42)

            self.assertEqual(summary["extract_date"], "2026-12-17")
            self.assertEqual(len(summary["sources"]), len(EventSource))
            manifest_path = Path(summary["manifest_path"])
            self.assertTrue(manifest_path.exists())

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["total_records"], summary["total_records"])
            self.assertGreater(manifest["total_records"], 650)
            self.assertEqual(
                [item["source"] for item in manifest["sources"]],
                sorted(src.value for src in EventSource),
            )


class TestAirflowDailyIngestionDag(unittest.TestCase):
    def test_dag_metadata_retries_params_and_topology(self) -> None:
        mod = _load_dag_module()
        dag = mod.dag

        self.assertEqual(dag.dag_id, "cognistream_daily_ingestion")
        self.assertEqual(dag.schedule, "@daily")
        self.assertTrue(dag.catchup)
        self.assertEqual(dag.default_args["retries"], 3)
        self.assertTrue(dag.default_args["retry_exponential_backoff"])
        self.assertIn("target_date", dag.params)
        self.assertIn("seed", dag.params)

        expected_extract_ids = {f"extract_{src.value}" for src in EventSource}
        expected_all_ids = {"start_ingestion", "finalize_ingestion_manifest"} | expected_extract_ids
        self.assertEqual({task.task_id for task in dag.tasks}, expected_all_ids)

        start_task = dag.get_task("start_ingestion")
        finalize_task = dag.get_task("finalize_ingestion_manifest")
        self.assertEqual(start_task.downstream_task_ids, expected_extract_ids)
        self.assertEqual(finalize_task.upstream_task_ids, expected_extract_ids)

    def test_dag_tasks_execute_with_backfill_params(self) -> None:
        mod = _load_dag_module()
        dag = mod.dag

        with tempfile.TemporaryDirectory() as tmp_dir:
            context = {
                "ds": "2026-12-10",
                "params": {
                    "target_date": "2026-12-17",
                    "seed": 42,
                    "output_dir": tmp_dir,
                },
            }

            xcoms: dict[str, dict] = {}
            for src in EventSource:
                task_id = f"extract_{src.value}"
                task = dag.get_task(task_id)
                result = task.execute(context=context)
                self.assertEqual(result["extract_date"], "2026-12-17")
                self.assertTrue(Path(result["output_path"]).exists())
                xcoms[task_id] = result

            finalize_task = dag.get_task("finalize_ingestion_manifest")
            manifest_file = Path(finalize_task.execute(context={**context, "ti": _MockTI(xcoms)}))
            self.assertTrue(manifest_file.exists())

            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            self.assertEqual(manifest["extract_date"], "2026-12-17")
            self.assertEqual(len(manifest["sources"]), 4)


if __name__ == "__main__":
    unittest.main()
