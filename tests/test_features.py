"""Unit tests for CogniStream feature engineering."""

from __future__ import annotations

import pandas as pd

from src.feature_engineering import ENGINEERED_COLUMNS, engineer_features


def _sample_clean_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "record_id": "REC_00001",
                "developer_id": "DEV_001",
                "date": "2026-09-01",
                "day_of_week": "Tuesday",
                "role_level": "Senior",
                "team": "Platform",
                "work_mode": "Remote",
                "ide_active_minutes": 240.0,
                "longest_focus_block_mins": 80.0,
                "context_switches_count": 10,
                "meeting_minutes": 120.0,
                "slack_interruptions": 12,
                "pr_reviews_assigned": 3,
                "pr_review_latency_mins": 90.0,
                "commits_count": 4,
                "lines_changed": 300,
                "build_failures": 2,
                "after_hours_minutes": 60.0,
                "recovery_sleep_hours": 6.2,
                "cognitive_load_score": 76.0,
                "flow_state_achieved": 0,
            },
            {
                "record_id": "REC_00002",
                "developer_id": "DEV_001",
                "date": "2026-09-02",
                "day_of_week": "Wednesday",
                "role_level": "Senior",
                "team": "Platform",
                "work_mode": "Remote",
                "ide_active_minutes": 300.0,
                "longest_focus_block_mins": 140.0,
                "context_switches_count": 3,
                "meeting_minutes": 60.0,
                "slack_interruptions": 6,
                "pr_reviews_assigned": 2,
                "pr_review_latency_mins": 45.0,
                "commits_count": 5,
                "lines_changed": 250,
                "build_failures": 0,
                "after_hours_minutes": 10.0,
                "recovery_sleep_hours": 7.8,
                "cognitive_load_score": 40.0,
                "flow_state_achieved": 1,
            },
        ]
    )


def test_engineer_features_adds_expected_columns_and_flags() -> None:
    feat = engineer_features(_sample_clean_df())
    for col in ENGINEERED_COLUMNS:
        assert col in feat.columns

    assert int(feat.isna().sum().sum()) == 0
    # First day has rolling_7d_cognitive_load == 76.0 and after_hours == 60.0 -> flag == 1
    assert feat.loc[0, "burnout_risk_flag"] == 1
    # Second day rolling mean == (76 + 40)/2 = 58.0 -> flag == 0
    assert feat.loc[1, "rolling_7d_cognitive_load"] == 58.0
    assert feat.loc[1, "burnout_risk_flag"] == 0
