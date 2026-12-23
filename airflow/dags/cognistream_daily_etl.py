"""Apache Airflow DAG for daily Polars ETL and ClickHouse warehouse loading."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from airflow.dags.cognistream_daily_ingestion import (  # noqa: E402
    DAG,
    EmptyOperator,
    Param,
    PythonOperator,
)
from cognistream.warehouse.loader import run_daily_etl_and_load  # noqa: E402


def _resolve_etl_params(context: dict[str, Any]) -> dict[str, Any]:
    params = context.get("params") or {}
    raw_date = params.get("target_date") or context.get("ds")
    if isinstance(raw_date, Param):
        raw_date = raw_date.default
    target_date = (
        date.fromisoformat(str(raw_date)[:10]) if raw_date else date.today()
    )

    def _opt_path(key: str) -> Path | None:
        val = params.get(key)
        if isinstance(val, Param):
            val = val.default
        return Path(val) if val else None

    mode = params.get("warehouse_mode", "auto")
    if isinstance(mode, Param):
        mode = mode.default

    return {
        "target_date": target_date,
        "raw_dir": _opt_path("raw_dir"),
        "processed_dir": _opt_path("processed_dir"),
        "local_db_path": _opt_path("local_db_path"),
        "mode": str(mode or "auto"),
    }


def transform_and_load_task(**context: Any) -> dict[str, Any]:
    """Airflow task transforming daily JSON payloads with Polars and loading warehouse tables."""
    cfg = _resolve_etl_params(context)
    return run_daily_etl_and_load(**cfg)


DEFAULT_ARGS: dict[str, Any] = {
    "owner": "cognistream-data-eng",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="cognistream_daily_etl",
    description="Clean daily developer telemetry with Polars and idempotently load ClickHouse.",
    schedule="@daily",
    start_date=datetime(2026, 12, 13, tzinfo=timezone.utc),
    catchup=True,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    params={
        "target_date": Param(default="", type="string"),
        "raw_dir": Param(default="", type="string"),
        "processed_dir": Param(default="", type="string"),
        "local_db_path": Param(default="", type="string"),
        "warehouse_mode": Param(default="auto", type="string"),
    },
    tags=["cognistream", "etl", "clickhouse", "polars"],
) as dag:
    start_etl = EmptyOperator(task_id="start_etl", dag=dag)

    load_warehouse = PythonOperator(
        task_id="transform_and_load_warehouse",
        python_callable=transform_and_load_task,
        dag=dag,
    )

    finish_etl = EmptyOperator(task_id="finish_etl", dag=dag)

    start_etl >> load_warehouse >> finish_etl
