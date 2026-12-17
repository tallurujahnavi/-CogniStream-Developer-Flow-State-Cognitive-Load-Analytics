"""Unit tests for CogniStream data cleaning and outlier normalization."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.data_cleaning import clean_telemetry
from src.validate_data import validate_dataframe


def _dirty_sample_df() -> pd.DataFrame:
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
                "ide_active_minutes": 780.0,  # out of range (> 600)
                "longest_focus_block_mins": np.nan,
                "context_switches_count": 6,
                "meeting_minutes": 90.0,
                "slack_interruptions": 14,
                "pr_reviews_assigned": 2,
                "pr_review_latency_mins": 120.0,
                "commits_count": 4,
                "lines_changed": 310,
                "build_failures": 1,
                "after_hours_minutes": 15.0,
                "recovery_sleep_hours": 1.5,  # out of range (< 3.5)
                "cognitive_load_score": 48.5,
                "flow_state_achieved": 1,
            },
            {
                "record_id": "REC_00001",  # duplicate record_id
                "developer_id": "DEV_001",
                "date": "2026-09-01",
                "day_of_week": "Tuesday",
                "role_level": "Mid",
                "team": "Backend",
                "work_mode": "Remote",
                "ide_active_minutes": 250.0,
                "longest_focus_block_mins": 90.0,
                "context_switches_count": 5,
                "meeting_minutes": 80.0,
                "slack_interruptions": 10,
                "pr_reviews_assigned": 1,
                "pr_review_latency_mins": 95.0,
                "commits_count": 3,
                "lines_changed": 220,
                "build_failures": 0,
                "after_hours_minutes": 10.0,
                "recovery_sleep_hours": 7.4,
                "cognitive_load_score": 42.0,
                "flow_state_achieved": 1,
            },
            {
                "record_id": "REC_00002",
                "developer_id": "DEV_002",
                "date": "2026-09-02",
                "day_of_week": "Wednesday",
                "role_level": "Mid",
                "team": "Data",
                "work_mode": "Hybrid",
                "ide_active_minutes": 240.0,
                "longest_focus_block_mins": 85.0,
                "context_switches_count": 8,
                "meeting_minutes": 110.0,
                "slack_interruptions": 18,
                "pr_reviews_assigned": 2,
                "pr_review_latency_mins": 140.0,
                "commits_count": 3,
                "lines_changed": 260,
                "build_failures": 1,
                "after_hours_minutes": 20.0,
                "recovery_sleep_hours": 7.0,
                "cognitive_load_score": 55.0,
                "flow_state_achieved": 0,
            },
        ]
    )


def test_clean_telemetry_fixes_nulls_outliers_and_duplicates() -> None:
    cleaned = clean_telemetry(_dirty_sample_df())
    assert len(cleaned) == 2
    assert int(cleaned.isna().sum().sum()) == 0
    assert cleaned["ide_active_minutes"].max() <= 600.0
    assert cleaned["recovery_sleep_hours"].min() >= 3.5

    report = validate_dataframe(cleaned)
    assert report.is_valid is True
