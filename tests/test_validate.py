"""Unit tests for CogniStream schema validation."""

from __future__ import annotations

import pandas as pd
import pytest

from src.validate_data import validate_dataframe


def _valid_sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "record_id": "REC_00001",
                "developer_id": "DEV_001",
                "date": "2026-09-01",
                "day_of_week": "Tuesday",
                "role_level": "Mid",
                "team": "Backend",
                "work_mode": "Remote",
                "ide_active_minutes": 260.0,
                "longest_focus_block_mins": 95.0,
                "context_switches_count": 6,
                "meeting_minutes": 90.0,
                "slack_interruptions": 14,
                "pr_reviews_assigned": 2,
                "pr_review_latency_mins": 120.0,
                "commits_count": 4,
                "lines_changed": 310,
                "build_failures": 1,
                "after_hours_minutes": 15.0,
                "recovery_sleep_hours": 7.2,
                "cognitive_load_score": 48.5,
                "flow_state_achieved": 1,
            }
        ]
    )


def test_valid_dataframe_passes() -> None:
    report = validate_dataframe(_valid_sample_df())
    assert report.is_valid is True
    assert report.missing_columns == []
    assert report.range_violations == {}


def test_missing_column_detected() -> None:
    df = _valid_sample_df().drop(columns=["team"])
    report = validate_dataframe(df)
    assert report.is_valid is False
    assert "team" in report.missing_columns


def test_non_nullable_null_detected() -> None:
    df = _valid_sample_df()
    df.loc[0, "developer_id"] = None
    report = validate_dataframe(df)
    assert report.is_valid is False
    assert report.null_violations.get("developer_id") == 1


def test_duplicate_record_id_detected() -> None:
    df = pd.concat([_valid_sample_df(), _valid_sample_df()], ignore_index=True)
    report = validate_dataframe(df)
    assert report.is_valid is False
    assert report.duplicate_record_ids == 1


def test_range_violations_detected() -> None:
    df = _valid_sample_df()
    df.loc[0, "ide_active_minutes"] = 780.0
    df.loc[0, "recovery_sleep_hours"] = 1.5
    report = validate_dataframe(df)
    assert report.is_valid is False
    assert report.range_violations["ide_active_minutes"] == 1
    assert report.range_violations["recovery_sleep_hours"] == 1


def test_categorical_violation_detected() -> None:
    df = _valid_sample_df()
    df.loc[0, "role_level"] = "Intern"
    report = validate_dataframe(df)
    assert report.is_valid is False
    assert report.categorical_violations["role_level"] == 1
