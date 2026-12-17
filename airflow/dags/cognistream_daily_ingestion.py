"""Apache Airflow DAG for daily CogniStream developer telemetry ingestion.

Schedules parallel extractions for GitHub, Jira, Slack, and VSCode Activity Watch
with exponential-backoff retries, backfill catchup, and runtime parameter overrides.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys
from typing import Any, Callable, Sequence

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from cognistream.config import get_settings
from cognistream.ingestion.runner import run_source_extraction, write_ingestion_manifest
from cognistream.ingestion.schemas import EventSource

try:
    from airflow import DAG
    from airflow.models.param import Param
    from airflow.operators.empty import EmptyOperator
    from airflow.operators.python import PythonOperator

    AIRFLOW_AVAILABLE = True
except ImportError:
    AIRFLOW_AVAILABLE = False

    class Param:  # type: ignore[no-redef]
        """Lightweight Param shim when Apache Airflow is not installed locally."""

        def __init__(self, default: Any = None, type: str | None = None, description: str = "") -> None:
            self.default = default
            self.type = type
            self.description = description

    class _BaseShimOperator:
        def __init__(self, task_id: str, dag: DAG | None = None, **_: Any) -> None:
            self.task_id = task_id
            self.dag = dag
            self.upstream_task_ids: set[str] = set()
            self.downstream_task_ids: set[str] = set()
            if dag is not None:
                dag.add_task(self)

        def set_downstream(self, other: _BaseShimOperator | Sequence[_BaseShimOperator]) -> Any:
            targets = list(other) if isinstance(other, (list, tuple, set)) else [other]
            for target in targets:
                self.downstream_task_ids.add(target.task_id)
                target.upstream_task_ids.add(self.task_id)
            return other

        def __rshift__(self, other: _BaseShimOperator | Sequence[_BaseShimOperator]) -> Any:
            return self.set_downstream(other)

        def __rrshift__(self, other: Sequence[_BaseShimOperator]) -> _BaseShimOperator:
            for upstream in other:
                upstream.set_downstream(self)
            return self

    class EmptyOperator(_BaseShimOperator):  # type: ignore[no-redef]
        """Lightweight EmptyOperator shim for local DAG validation."""

        def execute(self, context: dict[str, Any] | None = None) -> None:
            return None

    class PythonOperator(_BaseShimOperator):  # type: ignore[no-redef]
        """Lightweight PythonOperator shim for local DAG validation."""

        def __init__(
            self,
            task_id: str,
            python_callable: Callable[..., Any],
            op_kwargs: dict[str, Any] | None = None,
            dag: DAG | None = None,
            **kwargs: Any,
        ) -> None:
            super().__init__(task_id=task_id, dag=dag, **kwargs)
            self.python_callable = python_callable
            self.op_kwargs = op_kwargs or {}

        def execute(self, context: dict[str, Any] | None = None) -> Any:
            ctx = context or {}
            kwargs = {**self.op_kwargs, **ctx}
            return self.python_callable(**kwargs)

    class DAG:  # type: ignore[no-redef]
        """Lightweight DAG shim mirroring core Airflow DAG metadata and task graph."""

        def __init__(
            self,
            dag_id: str,
            description: str = "",
            schedule: str | None = None,
            start_date: datetime | None = None,
            catchup: bool = False,
            max_active_runs: int = 1,
            default_args: dict[str, Any] | None = None,
            params: dict[str, Any] | None = None,
            tags: list[str] | None = None,
        ) -> None:
            self.dag_id = dag_id
            self.description = description
            self.schedule = schedule
            self.start_date = start_date
            self.catchup = catchup
            self.max_active_runs = max_active_runs
            self.default_args = default_args or {}
            self.params = params or {}
            self.tags = tags or []
            self.task_dict: dict[str, _BaseShimOperator] = {}

        def add_task(self, task: _BaseShimOperator) -> None:
            self.task_dict[task.task_id] = task

        @property
        def tasks(self) -> list[_BaseShimOperator]:
            return list(self.task_dict.values())

        def get_task(self, task_id: str) -> _BaseShimOperator:
            return self.task_dict[task_id]

        def __enter__(self) -> DAG:
            return self

        def __exit__(self, *_: Any) -> None:
            return None


def _resolve_run_config(context: dict[str, Any]) -> tuple[date, int, Path | None]:
    """Extract target_date, seed, and optional output_dir from Airflow context."""
    params = context.get("params") or {}
    raw_date = params.get("target_date") or context.get("ds")
    if isinstance(raw_date, Param):
        raw_date = raw_date.default

    if raw_date:
        target_date = date.fromisoformat(str(raw_date)[:10])
    elif context.get("logical_date") is not None:
        target_date = context["logical_date"].date()
    else:
        target_date = date.today()

    raw_seed = params.get("seed", get_settings().seed)
    seed = int(raw_seed.default if isinstance(raw_seed, Param) else raw_seed)

    raw_output_dir = params.get("output_dir")
    if isinstance(raw_output_dir, Param):
        raw_output_dir = raw_output_dir.default
    output_dir = Path(raw_output_dir) if raw_output_dir else None

    return target_date, seed, output_dir


def extract_source_task(source: str, **context: Any) -> dict[str, Any]:
    """Airflow PythonOperator callable for extracting one developer telemetry source."""
    target_date, seed, output_dir = _resolve_run_config(context)
    return run_source_extraction(
        source=source,
        target_date=target_date,
        output_dir=output_dir,
        seed=seed,
    )


def finalize_manifest_task(**context: Any) -> str:
    """Airflow PythonOperator callable writing the daily ingestion manifest."""
    target_date, _, output_dir = _resolve_run_config(context)
    ti = context.get("ti")
    extractor_task_ids = [f"extract_{src.value}" for src in EventSource]

    task_results: list[dict[str, Any]] = []
    if ti is not None:
        for task_id in extractor_task_ids:
            pulled = ti.xcom_pull(task_ids=task_id)
            if pulled:
                task_results.append(pulled)
    elif "task_results" in context:
        task_results = list(context["task_results"])

    manifest_path = write_ingestion_manifest(
        target_date=target_date,
        task_results=task_results,
        output_dir=output_dir,
    )
    return str(manifest_path)


DEFAULT_ARGS: dict[str, Any] = {
    "owner": "cognistream-data-eng",
    "depends_on_past": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=30),
}

with DAG(
    dag_id="cognistream_daily_ingestion",
    description="Daily extraction of mock GitHub, Jira, Slack, and VSCode telemetry logs.",
    schedule="@daily",
    start_date=datetime(2026, 12, 13, tzinfo=timezone.utc),
    catchup=True,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    params={
        "target_date": Param(
            default="",
            type="string",
            description="Optional ISO date (YYYY-MM-DD) overriding Airflow ds for manual backfills.",
        ),
        "seed": Param(
            default=42,
            type="integer",
            description="Deterministic random seed passed to mock API extractors.",
        ),
        "output_dir": Param(
            default="",
            type="string",
            description="Optional override directory for raw JSON landing payloads.",
        ),
    },
    tags=["cognistream", "ingestion", "airflow"],
) as dag:
    start_ingestion = EmptyOperator(task_id="start_ingestion", dag=dag)

    extract_tasks = [
        PythonOperator(
            task_id=f"extract_{source.value}",
            python_callable=extract_source_task,
            op_kwargs={"source": source.value},
            dag=dag,
        )
        for source in EventSource
    ]

    finalize_ingestion_manifest = PythonOperator(
        task_id="finalize_ingestion_manifest",
        python_callable=finalize_manifest_task,
        dag=dag,
    )

    start_ingestion >> extract_tasks >> finalize_ingestion_manifest
