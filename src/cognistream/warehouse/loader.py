"""Idempotent ClickHouse batch loader with offline SQLite/Parquet fallback."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator

import polars as pl

from cognistream.config import Settings, get_settings
from cognistream.ingestion.schemas import EventSource
from cognistream.processing.normalizer import (
    load_raw_envelope,
    normalize_github_payload,
    normalize_jira_payload,
    parse_utc_timestamp,
)
from cognistream.processing.telemetry_cleaner import (
    normalize_slack_payload,
    normalize_vscode_payload,
)
from cognistream.warehouse.schema import build_schema_statements

try:
    import clickhouse_connect  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - optional runtime dependency
    clickhouse_connect = None

_TABLE_PRIMARY_KEYS: dict[str, str] = {
    "raw_events": "event_id",
    "ide_sessions": "session_id",
    "interruptions": "interruption_id",
    "flow_blocks": "block_id",
}

_LOCAL_DDL: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS raw_events (
        event_id TEXT PRIMARY KEY,
        source TEXT NOT NULL,
        team_id TEXT NOT NULL,
        developer_id TEXT NOT NULL,
        event_ts TEXT NOT NULL,
        event_type TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        ingested_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ide_sessions (
        session_id TEXT PRIMARY KEY,
        team_id TEXT NOT NULL,
        developer_id TEXT NOT NULL,
        event_ts TEXT NOT NULL,
        session_end_ts TEXT NOT NULL,
        duration_minutes REAL NOT NULL,
        workspace TEXT NOT NULL,
        language TEXT NOT NULL,
        keystrokes INTEGER NOT NULL,
        is_deep_work INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS interruptions (
        interruption_id TEXT PRIMARY KEY,
        source TEXT NOT NULL,
        category TEXT NOT NULL,
        team_id TEXT NOT NULL,
        developer_id TEXT NOT NULL,
        event_ts TEXT NOT NULL,
        channel TEXT NOT NULL,
        sender_id TEXT NOT NULL,
        is_bot INTEGER NOT NULL,
        in_deep_work_window INTEGER NOT NULL,
        recovery_penalty_minutes REAL NOT NULL,
        summary TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS flow_blocks (
        block_id TEXT PRIMARY KEY,
        team_id TEXT NOT NULL,
        developer_id TEXT NOT NULL,
        event_ts TEXT NOT NULL,
        block_end_ts TEXT NOT NULL,
        duration_minutes REAL NOT NULL,
        is_uninterrupted_flow INTEGER NOT NULL,
        interrupted_by_event_id TEXT,
        interruption_category TEXT,
        lost_flow_minutes REAL NOT NULL,
        recovery_penalty_minutes REAL NOT NULL
    )
    """,
)


@dataclass(frozen=True)
class LoadResult:
    """Summary metrics returned by a single table batch load."""

    table: str
    backend: str
    rows_received: int
    rows_inserted: int
    rows_skipped: int


def _to_iso_or_value(value: Any) -> Any:
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    if isinstance(value, bool):
        return int(value)
    return value


def _build_raw_events_df(target_date: date, raw_dir: Path) -> pl.DataFrame:
    """Combine raw JSON events across all sources into the raw_events warehouse shape."""
    now_utc = datetime.now(timezone.utc)
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for source in EventSource:
        raw_path = raw_dir / source.value / f"dt={target_date.isoformat()}" / "events.json"
        if not raw_path.exists():
            continue
        envelope = load_raw_envelope(raw_path)
        for rec in envelope.get("events", []):
            event_id = str(rec.get("event_id", "")).strip()
            event_ts = parse_utc_timestamp(rec.get("event_ts"))
            if not event_id or event_ts is None or event_id in seen_ids:
                continue
            seen_ids.add(event_id)
            event_type = str(
                rec.get("event_type") or rec.get("category") or "heartbeat"
            ).strip()
            rows.append(
                {
                    "event_id": event_id,
                    "source": source.value,
                    "team_id": str(rec.get("team_id") or "").strip(),
                    "developer_id": str(rec.get("developer_id") or "").strip(),
                    "event_ts": event_ts,
                    "event_type": event_type,
                    "payload_json": json.dumps(rec, sort_keys=True),
                    "ingested_at": now_utc,
                }
            )

    if not rows:
        return pl.DataFrame(
            schema={
                "event_id": pl.String,
                "source": pl.String,
                "team_id": pl.String,
                "developer_id": pl.String,
                "event_ts": pl.Datetime("ms", "UTC"),
                "event_type": pl.String,
                "payload_json": pl.String,
                "ingested_at": pl.Datetime("ms", "UTC"),
            }
        )
    return pl.DataFrame(rows).sort(["team_id", "developer_id", "event_ts", "event_id"])


def _build_interruptions_df(slack_df: pl.DataFrame, jira_df: pl.DataFrame) -> pl.DataFrame:
    """Project Slack alerts/DMs and deep-work Jira pings into warehouse interruptions."""
    rows: list[dict[str, Any]] = []

    if not slack_df.is_empty():
        for rec in slack_df.filter(pl.col("interrupts_focus")).iter_rows(named=True):
            rows.append(
                {
                    "interruption_id": rec["event_id"],
                    "source": "slack",
                    "category": rec["category"],
                    "team_id": rec["team_id"],
                    "developer_id": rec["developer_id"],
                    "event_ts": rec["event_ts"],
                    "channel": rec["channel"],
                    "sender_id": rec["sender_id"],
                    "is_bot": 1 if rec["is_bot"] else 0,
                    "in_deep_work_window": 1 if rec["in_deep_work_window"] else 0,
                    "recovery_penalty_minutes": float(rec["recovery_penalty_minutes"]),
                    "summary": rec["message_summary"],
                }
            )

    if not jira_df.is_empty():
        for rec in jira_df.filter(pl.col("interrupts_deep_work")).iter_rows(named=True):
            rows.append(
                {
                    "interruption_id": rec["event_id"],
                    "source": "jira",
                    "category": "jira_ping",
                    "team_id": rec["team_id"],
                    "developer_id": rec["developer_id"],
                    "event_ts": rec["event_ts"],
                    "channel": rec["issue_key"],
                    "sender_id": rec["developer_id"],
                    "is_bot": 0,
                    "in_deep_work_window": 1,
                    "recovery_penalty_minutes": 10.0,
                    "summary": f"Deep-work Jira comment on {rec['issue_key']}",
                }
            )

    schema = {
        "interruption_id": pl.String,
        "source": pl.String,
        "category": pl.String,
        "team_id": pl.String,
        "developer_id": pl.String,
        "event_ts": pl.Datetime("ms", "UTC"),
        "channel": pl.String,
        "sender_id": pl.String,
        "is_bot": pl.UInt8,
        "in_deep_work_window": pl.UInt8,
        "recovery_penalty_minutes": pl.Float32,
        "summary": pl.String,
    }
    if not rows:
        return pl.DataFrame(schema=schema)
    return pl.DataFrame(rows, schema=schema).sort(
        ["team_id", "developer_id", "event_ts", "interruption_id"]
    )


class WarehouseLoader:
    """Batch loader targeting ClickHouse via clickhouse-connect with local SQLite fallback."""

    def __init__(
        self,
        settings: Settings | None = None,
        local_db_path: Path | None = None,
        client: Any | None = None,
        mode: str = "auto",
    ) -> None:
        self.settings = settings if settings is not None else get_settings()
        self.local_db_path = (
            local_db_path
            if local_db_path is not None
            else self.settings.data_dir / "warehouse" / "cognistream_local.db"
        )
        self._client = client
        self.backend = self._resolve_backend(mode=mode)

    def _resolve_backend(self, mode: str) -> str:
        if mode == "local":
            return "local"
        if self._client is not None:
            return "clickhouse"
        if mode == "clickhouse":
            self._client = self._connect_clickhouse()
            return "clickhouse"
        if mode != "auto":
            raise ValueError(f"Unsupported warehouse mode: {mode!r}")

        if clickhouse_connect is not None:
            try:
                self._client = self._connect_clickhouse()
                return "clickhouse"
            except Exception:
                self._client = None
        return "local"

    def _connect_clickhouse(self) -> Any:
        if clickhouse_connect is None:
            raise RuntimeError("clickhouse-connect package is not installed")
        client = clickhouse_connect.get_client(
            host=self.settings.clickhouse_host,
            port=self.settings.clickhouse_port,
            username=self.settings.clickhouse_user,
            password=self.settings.clickhouse_password,
            database=self.settings.clickhouse_database,
            connect_timeout=2,
        )
        client.command("SELECT 1")
        return client

    @contextmanager
    def _local_conn(self) -> Iterator[sqlite3.Connection]:
        self.local_db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.local_db_path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def ensure_schema(self) -> None:
        """Create warehouse database and tables on the active backend."""
        if self.backend == "clickhouse":
            assert self._client is not None
            for stmt in build_schema_statements(database=self.settings.clickhouse_database):
                self._client.command(stmt)
            return

        with self._local_conn() as conn:
            for ddl in _LOCAL_DDL:
                conn.execute(ddl)
            conn.commit()

    def _existing_keys(self, table_name: str, keys: list[str]) -> set[str]:
        if not keys:
            return set()
        pk_col = _TABLE_PRIMARY_KEYS[table_name]
        if self.backend == "clickhouse":
            assert self._client is not None
            res = self._client.query(
                f"SELECT {pk_col} FROM {self.settings.clickhouse_database}.{table_name} "
                f"WHERE {pk_col} IN %(keys)s",
                parameters={"keys": tuple(keys)},
            )
            return {str(row[0]) for row in res.result_rows}

        existing: set[str] = set()
        with self._local_conn() as conn:
            chunk_size = 500
            for idx in range(0, len(keys), chunk_size):
                chunk = keys[idx : idx + chunk_size]
                placeholders = ",".join("?" for _ in chunk)
                cursor = conn.execute(
                    f"SELECT {pk_col} FROM {table_name} WHERE {pk_col} IN ({placeholders})",
                    chunk,
                )
                existing.update(str(row[0]) for row in cursor.fetchall())
        return existing

    def load_dataframe(self, table_name: str, df: pl.DataFrame) -> LoadResult:
        """Idempotently load a Polars DataFrame into the target warehouse table."""
        if table_name not in _TABLE_PRIMARY_KEYS:
            raise ValueError(f"Unknown warehouse table: {table_name!r}")

        self.ensure_schema()
        pk_col = _TABLE_PRIMARY_KEYS[table_name]
        if df.is_empty():
            return LoadResult(table_name, self.backend, 0, 0, 0)

        deduped = df.unique(subset=[pk_col], keep="last", maintain_order=True)
        rows_received = deduped.height
        keys = [str(val) for val in deduped[pk_col].to_list()]
        existing = self._existing_keys(table_name, keys)
        to_insert = deduped.filter(~pl.col(pk_col).cast(pl.String).is_in(list(existing)))

        if to_insert.is_empty():
            return LoadResult(table_name, self.backend, rows_received, 0, rows_received)

        if self.backend == "clickhouse":
            assert self._client is not None
            columns = to_insert.columns
            data = [
                [
                    int(val) if isinstance(val, bool) else val
                    for val in row
                ]
                for row in to_insert.iter_rows()
            ]
            self._client.insert(
                f"{self.settings.clickhouse_database}.{table_name}",
                data,
                column_names=columns,
            )
        else:
            columns = to_insert.columns
            placeholders = ",".join("?" for _ in columns)
            col_list = ",".join(columns)
            records = [
                tuple(_to_iso_or_value(val) for val in row)
                for row in to_insert.iter_rows()
            ]
            with self._local_conn() as conn:
                conn.executemany(
                    f"INSERT OR IGNORE INTO {table_name} ({col_list}) VALUES ({placeholders})",
                    records,
                )
                conn.commit()

        inserted = to_insert.height
        return LoadResult(
            table=table_name,
            backend=self.backend,
            rows_received=rows_received,
            rows_inserted=inserted,
            rows_skipped=rows_received - inserted,
        )

    def count_rows(self, table_name: str) -> int:
        """Return total row count for a warehouse table."""
        if table_name not in _TABLE_PRIMARY_KEYS:
            raise ValueError(f"Unknown warehouse table: {table_name!r}")
        self.ensure_schema()
        if self.backend == "clickhouse":
            assert self._client is not None
            res = self._client.query(
                f"SELECT count() FROM {self.settings.clickhouse_database}.{table_name}"
            )
            return int(res.result_rows[0][0])
        with self._local_conn() as conn:
            row = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
            return int(row[0]) if row else 0


def run_daily_etl_and_load(
    target_date: date,
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
    local_db_path: Path | None = None,
    mode: str = "auto",
) -> dict[str, Any]:
    """Run Polars transformations on daily raw files and load warehouse tables idempotently."""
    settings = get_settings()
    resolved_raw = raw_dir if raw_dir is not None else settings.raw_data_dir
    resolved_processed = (
        processed_dir if processed_dir is not None else settings.processed_data_dir
    )
    dt_str = target_date.isoformat()

    gh_path = resolved_raw / "github" / f"dt={dt_str}" / "events.json"
    jira_path = resolved_raw / "jira" / f"dt={dt_str}" / "events.json"
    slack_path = resolved_raw / "slack" / f"dt={dt_str}" / "events.json"
    vscode_path = resolved_raw / "vscode_activity" / f"dt={dt_str}" / "events.json"

    if gh_path.exists():
        normalize_github_payload(gh_path, processed_dir=resolved_processed)
    jira_df = (
        normalize_jira_payload(jira_path, processed_dir=resolved_processed)[0]
        if jira_path.exists()
        else pl.DataFrame()
    )
    slack_df = (
        normalize_slack_payload(slack_path, processed_dir=resolved_processed)[0]
        if slack_path.exists()
        else pl.DataFrame()
    )
    if vscode_path.exists():
        _, sessions_df, _, _ = normalize_vscode_payload(
            vscode_path, processed_dir=resolved_processed
        )
        sessions_for_wh = sessions_df.drop("heartbeat_count").with_columns(
            pl.col("is_deep_work").cast(pl.UInt8)
        )
    else:
        sessions_for_wh = pl.DataFrame()

    raw_events_df = _build_raw_events_df(target_date, resolved_raw)
    interruptions_df = _build_interruptions_df(slack_df, jira_df)

    loader = WarehouseLoader(settings=settings, local_db_path=local_db_path, mode=mode)
    results = [
        loader.load_dataframe("raw_events", raw_events_df),
        loader.load_dataframe("ide_sessions", sessions_for_wh),
        loader.load_dataframe("interruptions", interruptions_df),
    ]

    return {
        "extract_date": dt_str,
        "backend": loader.backend,
        "tables": [asdict(res) for res in results],
        "total_inserted": sum(res.rows_inserted for res in results),
        "total_skipped": sum(res.rows_skipped for res in results),
    }
