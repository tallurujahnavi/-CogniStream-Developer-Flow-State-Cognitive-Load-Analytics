"""Polars ETL cleaners for Slack interruptions and VSCode Activity Watch sessions."""

from datetime import timedelta
from pathlib import Path
from typing import Any, Sequence

import polars as pl

from cognistream.processing.normalizer import (
    deduplicate_and_sort,
    load_raw_envelope,
    parse_utc_timestamp,
    write_processed_parquet,
)

SLACK_SCHEMA: dict[str, pl.DataType] = {
    "event_id": pl.String,
    "source": pl.String,
    "team_id": pl.String,
    "developer_id": pl.String,
    "event_ts": pl.Datetime("ms", "UTC"),
    "category": pl.String,
    "channel": pl.String,
    "sender_id": pl.String,
    "is_bot": pl.Boolean,
    "interrupts_focus": pl.Boolean,
    "in_deep_work_window": pl.Boolean,
    "recovery_penalty_minutes": pl.Float32,
    "message_summary": pl.String,
    "build_id": pl.Int32,
    "severity": pl.String,
}

VSCODE_SCHEMA: dict[str, pl.DataType] = {
    "event_id": pl.String,
    "source": pl.String,
    "team_id": pl.String,
    "developer_id": pl.String,
    "event_ts": pl.Datetime("ms", "UTC"),
    "workspace": pl.String,
    "language": pl.String,
    "active_file": pl.String,
    "duration_seconds": pl.Int32,
    "keystrokes": pl.Int32,
    "is_focused": pl.Boolean,
    "session_label": pl.String,
}

IDE_SESSION_SCHEMA: dict[str, pl.DataType] = {
    "session_id": pl.String,
    "team_id": pl.String,
    "developer_id": pl.String,
    "event_ts": pl.Datetime("ms", "UTC"),
    "session_end_ts": pl.Datetime("ms", "UTC"),
    "duration_minutes": pl.Float32,
    "workspace": pl.String,
    "language": pl.String,
    "keystrokes": pl.Int64,
    "heartbeat_count": pl.Int32,
    "is_deep_work": pl.Boolean,
}

_VALID_SLACK_CATEGORIES = frozenset({"human_dm", "channel_mention", "cicd_bot_alert"})
_CATEGORY_PENALTY_MINUTES: dict[str, float] = {
    "cicd_bot_alert": 15.0,
    "human_dm": 12.0,
    "channel_mention": 8.0,
}


def classify_slack_category(
    raw_category: str | None,
    channel: str,
    is_bot: bool,
) -> str:
    """Normalize Slack event categories into human_dm, channel_mention, or cicd_bot_alert."""
    candidate = (raw_category or "").strip().lower()
    if candidate in _VALID_SLACK_CATEGORIES:
        return candidate
    if is_bot or channel.startswith("#deploy") or channel.startswith("#ci"):
        return "cicd_bot_alert"
    if channel.upper() == "DM":
        return "human_dm"
    return "channel_mention"


def normalize_slack_records(records: Sequence[dict[str, Any]]) -> pl.DataFrame:
    """Clean, classify, and deduplicate Slack telemetry records into a Polars DataFrame."""
    if not records:
        return pl.DataFrame(schema=SLACK_SCHEMA)

    rows: list[dict[str, Any]] = []
    for rec in records:
        meta = rec.get("metadata") or {}
        event_ts = parse_utc_timestamp(rec.get("event_ts"))
        event_id = str(rec.get("event_id", "")).strip()
        if not event_id or event_ts is None:
            continue

        channel = str(rec.get("channel") or "").strip()
        is_bot = bool(rec.get("is_bot", False))
        category = classify_slack_category(rec.get("category"), channel, is_bot)
        interrupts_focus = bool(rec.get("interrupts_focus", True))
        penalty = _CATEGORY_PENALTY_MINUTES[category] if interrupts_focus else 0.0

        rows.append(
            {
                "event_id": event_id,
                "source": str(rec.get("source") or "slack"),
                "team_id": str(rec.get("team_id") or "").strip(),
                "developer_id": str(rec.get("developer_id") or "").strip(),
                "event_ts": event_ts,
                "category": category,
                "channel": channel,
                "sender_id": str(rec.get("sender_id") or "").strip(),
                "is_bot": is_bot or (category == "cicd_bot_alert"),
                "interrupts_focus": interrupts_focus,
                "in_deep_work_window": bool(meta.get("in_deep_work_window", interrupts_focus)),
                "recovery_penalty_minutes": float(penalty),
                "message_summary": str(rec.get("message_summary") or "").strip(),
                "build_id": int(meta["build_id"]) if meta.get("build_id") is not None else None,
                "severity": meta.get("severity"),
            }
        )

    if not rows:
        return pl.DataFrame(schema=SLACK_SCHEMA)

    df = pl.DataFrame(rows, schema=SLACK_SCHEMA)
    return deduplicate_and_sort(df)


def normalize_vscode_records(records: Sequence[dict[str, Any]]) -> pl.DataFrame:
    """Clean and deduplicate VSCode Activity Watch heartbeats into a Polars DataFrame."""
    if not records:
        return pl.DataFrame(schema=VSCODE_SCHEMA)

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
                "source": str(rec.get("source") or "vscode_activity"),
                "team_id": str(rec.get("team_id") or "").strip(),
                "developer_id": str(rec.get("developer_id") or "").strip(),
                "event_ts": event_ts,
                "workspace": str(rec.get("workspace") or "").strip(),
                "language": str(rec.get("language") or "").strip(),
                "active_file": str(rec.get("active_file") or "").strip(),
                "duration_seconds": int(rec.get("duration_seconds") or 0),
                "keystrokes": int(rec.get("keystrokes") or 0),
                "is_focused": bool(rec.get("is_focused", True)),
                "session_label": str(meta.get("session_label") or "coding").strip(),
            }
        )

    if not rows:
        return pl.DataFrame(schema=VSCODE_SCHEMA)

    df = pl.DataFrame(rows, schema=VSCODE_SCHEMA)
    return deduplicate_and_sort(df)


def merge_vscode_heartbeats_to_sessions(
    vscode_df: pl.DataFrame,
    max_gap_seconds: int = 300,
) -> pl.DataFrame:
    """Merge consecutive focused VSCode heartbeats into continuous active coding spans."""
    if vscode_df.is_empty():
        return pl.DataFrame(schema=IDE_SESSION_SCHEMA)

    focused = vscode_df.filter(pl.col("is_focused") & (pl.col("duration_seconds") > 0)).sort(
        ["team_id", "developer_id", "workspace", "event_ts", "event_id"]
    )
    if focused.is_empty():
        return pl.DataFrame(schema=IDE_SESSION_SCHEMA)

    sessions: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    seq_by_dev: dict[str, int] = {}

    def _flush_session(acc: dict[str, Any]) -> None:
        dev_id = acc["developer_id"]
        seq = seq_by_dev.get(dev_id, 0) + 1
        seq_by_dev[dev_id] = seq
        duration_minutes = (acc["session_end_ts"] - acc["event_ts"]).total_seconds() / 60.0
        sessions.append(
            {
                "session_id": f"sess-{dev_id}-{acc['event_ts'].strftime('%Y%m%d%H%M')}-{seq:03d}",
                "team_id": acc["team_id"],
                "developer_id": dev_id,
                "event_ts": acc["event_ts"],
                "session_end_ts": acc["session_end_ts"],
                "duration_minutes": float(round(duration_minutes, 2)),
                "workspace": acc["workspace"],
                "language": acc["language"],
                "keystrokes": int(acc["keystrokes"]),
                "heartbeat_count": int(acc["heartbeat_count"]),
                "is_deep_work": bool(acc["has_deep_work"] or duration_minutes >= 90.0),
            }
        )

    for row in focused.iter_rows(named=True):
        hb_start = row["event_ts"]
        hb_end = hb_start + timedelta(seconds=int(row["duration_seconds"]))
        is_deep_label = row["session_label"] == "deep_work"

        if current is None:
            current = {
                "team_id": row["team_id"],
                "developer_id": row["developer_id"],
                "workspace": row["workspace"],
                "language": row["language"],
                "event_ts": hb_start,
                "session_end_ts": hb_end,
                "keystrokes": int(row["keystrokes"]),
                "heartbeat_count": 1,
                "has_deep_work": is_deep_label,
            }
            continue

        same_stream = (
            current["team_id"] == row["team_id"]
            and current["developer_id"] == row["developer_id"]
            and current["workspace"] == row["workspace"]
        )
        gap_seconds = (hb_start - current["session_end_ts"]).total_seconds()

        if same_stream and gap_seconds <= max_gap_seconds:
            current["session_end_ts"] = max(current["session_end_ts"], hb_end)
            current["keystrokes"] += int(row["keystrokes"])
            current["heartbeat_count"] += 1
            current["has_deep_work"] = current["has_deep_work"] or is_deep_label
        else:
            _flush_session(current)
            current = {
                "team_id": row["team_id"],
                "developer_id": row["developer_id"],
                "workspace": row["workspace"],
                "language": row["language"],
                "event_ts": hb_start,
                "session_end_ts": hb_end,
                "keystrokes": int(row["keystrokes"]),
                "heartbeat_count": 1,
                "has_deep_work": is_deep_label,
            }

    if current is not None:
        _flush_session(current)

    return pl.DataFrame(sessions, schema=IDE_SESSION_SCHEMA).sort(
        ["team_id", "developer_id", "event_ts", "session_id"]
    )


def normalize_slack_payload(
    raw_path: Path,
    processed_dir: Path | None = None,
) -> tuple[pl.DataFrame, Path]:
    """Load raw Slack JSON, classify/clean with Polars, and persist Parquet."""
    envelope = load_raw_envelope(raw_path)
    extract_date = str(envelope["extract_date"])
    df = normalize_slack_records(envelope.get("events", []))
    out_path = write_processed_parquet(
        df=df,
        source="slack",
        extract_date=extract_date,
        processed_dir=processed_dir,
    )
    return df, out_path


def normalize_vscode_payload(
    raw_path: Path,
    processed_dir: Path | None = None,
    max_gap_seconds: int = 300,
) -> tuple[pl.DataFrame, pl.DataFrame, Path, Path]:
    """Load raw VSCode JSON, clean heartbeats, merge coding spans, and persist Parquet."""
    envelope = load_raw_envelope(raw_path)
    extract_date = str(envelope["extract_date"])
    heartbeats_df = normalize_vscode_records(envelope.get("events", []))
    sessions_df = merge_vscode_heartbeats_to_sessions(
        heartbeats_df, max_gap_seconds=max_gap_seconds
    )

    hb_path = write_processed_parquet(
        df=heartbeats_df,
        source="vscode_activity",
        extract_date=extract_date,
        processed_dir=processed_dir,
    )
    sessions_path = write_processed_parquet(
        df=sessions_df,
        source="ide_sessions",
        extract_date=extract_date,
        processed_dir=processed_dir,
    )
    return heartbeats_df, sessions_df, hb_path, sessions_path
