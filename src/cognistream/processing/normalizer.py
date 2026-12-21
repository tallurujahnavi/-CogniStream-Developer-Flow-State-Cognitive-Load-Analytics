"""Polars JSON normalizer for raw developer telemetry payloads."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Sequence

import polars as pl
import pyarrow as pa

from cognistream.config import get_settings

GITHUB_SCHEMA: dict[str, pl.DataType] = {
    "event_id": pl.String,
    "source": pl.String,
    "team_id": pl.String,
    "developer_id": pl.String,
    "event_ts": pl.Datetime("ms", "UTC"),
    "event_type": pl.String,
    "repo": pl.String,
    "branch": pl.String,
    "lines_added": pl.Int32,
    "lines_deleted": pl.Int32,
    "pr_number": pl.Int32,
    "commit_sha": pl.String,
    "github_handle": pl.String,
    "review_state": pl.String,
}

JIRA_SCHEMA: dict[str, pl.DataType] = {
    "event_id": pl.String,
    "source": pl.String,
    "team_id": pl.String,
    "developer_id": pl.String,
    "event_ts": pl.Datetime("ms", "UTC"),
    "event_type": pl.String,
    "issue_key": pl.String,
    "from_status": pl.String,
    "to_status": pl.String,
    "story_points": pl.Int16,
    "sprint_id": pl.String,
    "priority": pl.String,
    "interrupts_deep_work": pl.Boolean,
}


def parse_utc_timestamp(value: Any) -> datetime | None:
    """Parse an ISO-8601 string or datetime into a timezone-aware UTC datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        raw = str(value).strip()
        if not raw:
            return None
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def load_raw_envelope(raw_path: Path) -> dict[str, Any]:
    """Load a raw JSON payload envelope produced by CogniStream ingestion."""
    return json.loads(raw_path.read_text(encoding="utf-8"))


def deduplicate_and_sort(df: pl.DataFrame) -> pl.DataFrame:
    """Remove null keys, deduplicate by event_id, and sort to ClickHouse order."""
    if df.is_empty():
        return df
    return (
        df.filter(pl.col("event_id").is_not_null() & pl.col("event_ts").is_not_null())
        .unique(subset=["event_id"], keep="last", maintain_order=True)
        .sort(["team_id", "developer_id", "event_ts", "event_id"])
    )


def normalize_github_records(records: Sequence[dict[str, Any]]) -> pl.DataFrame:
    """Flatten nested GitHub JSON events into a typed, deduplicated Polars DataFrame."""
    if not records:
        return pl.DataFrame(schema=GITHUB_SCHEMA)

    rows: list[dict[str, Any]] = []
    for rec in records:
        meta = rec.get("metadata") or {}
        event_ts = parse_utc_timestamp(rec.get("event_ts"))
        event_id = str(rec.get("event_id", "")).strip()
        if not event_id or event_ts is None:
            continue

        rows.append(
            {
                "event_id": event_id,
                "source": str(rec.get("source") or "github"),
                "team_id": str(rec.get("team_id") or "").strip(),
                "developer_id": str(rec.get("developer_id") or "").strip(),
                "event_ts": event_ts,
                "event_type": str(rec.get("event_type") or "").strip(),
                "repo": str(rec.get("repo") or "").strip(),
                "branch": str(rec.get("branch") or "main").strip(),
                "lines_added": int(rec.get("lines_added") or 0),
                "lines_deleted": int(rec.get("lines_deleted") or 0),
                "pr_number": int(rec["pr_number"]) if rec.get("pr_number") is not None else None,
                "commit_sha": meta.get("commit_sha"),
                "github_handle": meta.get("github_handle"),
                "review_state": meta.get("review_state"),
            }
        )

    if not rows:
        return pl.DataFrame(schema=GITHUB_SCHEMA)

    df = pl.DataFrame(rows, schema=GITHUB_SCHEMA)
    return deduplicate_and_sort(df)


def normalize_jira_records(
    records: Sequence[dict[str, Any]],
    sprint_meta: dict[str, Any] | None = None,
) -> pl.DataFrame:
    """Flatten nested Jira JSON events into a typed, deduplicated Polars DataFrame."""
    if not records:
        return pl.DataFrame(schema=JIRA_SCHEMA)

    fallback_sprint_id = (sprint_meta or {}).get("sprint_id")
    rows: list[dict[str, Any]] = []
    for rec in records:
        meta = rec.get("metadata") or {}
        event_ts = parse_utc_timestamp(rec.get("event_ts"))
        event_id = str(rec.get("event_id", "")).strip()
        if not event_id or event_ts is None:
            continue

        rows.append(
            {
                "event_id": event_id,
                "source": str(rec.get("source") or "jira"),
                "team_id": str(rec.get("team_id") or "").strip(),
                "developer_id": str(rec.get("developer_id") or "").strip(),
                "event_ts": event_ts,
                "event_type": str(rec.get("event_type") or "").strip(),
                "issue_key": str(rec.get("issue_key") or "").strip(),
                "from_status": rec.get("from_status"),
                "to_status": rec.get("to_status"),
                "story_points": (
                    int(rec["story_points"]) if rec.get("story_points") is not None else None
                ),
                "sprint_id": meta.get("sprint_id") or fallback_sprint_id,
                "priority": meta.get("priority"),
                "interrupts_deep_work": bool(meta.get("interrupts_deep_work", False)),
            }
        )

    if not rows:
        return pl.DataFrame(schema=JIRA_SCHEMA)

    df = pl.DataFrame(rows, schema=JIRA_SCHEMA)
    return deduplicate_and_sort(df)


def to_arrow_table(df: pl.DataFrame) -> pa.Table:
    """Convert a normalized Polars DataFrame to a PyArrow Table."""
    return df.to_arrow()


def write_processed_parquet(
    df: pl.DataFrame,
    source: str,
    extract_date: str,
    processed_dir: Path | None = None,
) -> Path:
    """Write a normalized DataFrame to partitioned Parquet under data/processed/."""
    base_dir = processed_dir if processed_dir is not None else get_settings().processed_data_dir
    target_path = base_dir / source / f"dt={extract_date}" / "events.parquet"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(target_path)
    return target_path


def normalize_github_payload(
    raw_path: Path,
    processed_dir: Path | None = None,
) -> tuple[pl.DataFrame, Path]:
    """Load a raw GitHub JSON file, normalize it with Polars, and persist Parquet."""
    envelope = load_raw_envelope(raw_path)
    extract_date = str(envelope["extract_date"])
    df = normalize_github_records(envelope.get("events", []))
    out_path = write_processed_parquet(
        df=df,
        source="github",
        extract_date=extract_date,
        processed_dir=processed_dir,
    )
    return df, out_path


def normalize_jira_payload(
    raw_path: Path,
    processed_dir: Path | None = None,
) -> tuple[pl.DataFrame, Path]:
    """Load a raw Jira JSON file, normalize it with Polars, and persist Parquet."""
    envelope = load_raw_envelope(raw_path)
    extract_date = str(envelope["extract_date"])
    df = normalize_jira_records(
        envelope.get("events", []),
        sprint_meta=envelope.get("sprint"),
    )
    out_path = write_processed_parquet(
        df=df,
        source="jira",
        extract_date=extract_date,
        processed_dir=processed_dir,
    )
    return df, out_path
