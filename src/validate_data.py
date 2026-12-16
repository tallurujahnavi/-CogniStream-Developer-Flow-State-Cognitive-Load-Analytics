"""Schema validation and data integrity checks for CogniStream telemetry.

Validates raw and processed developer telemetry DataFrames against the
schema, nullability, categorical domains, and numeric bounds defined in
docs/data_dictionary.md.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_INPUT = PROJECT_ROOT / "data" / "raw" / "developer_telemetry_raw.csv"

EXPECTED_COLUMNS: List[str] = [
    "record_id",
    "developer_id",
    "date",
    "day_of_week",
    "role_level",
    "team",
    "work_mode",
    "ide_active_minutes",
    "longest_focus_block_mins",
    "context_switches_count",
    "meeting_minutes",
    "slack_interruptions",
    "pr_reviews_assigned",
    "pr_review_latency_mins",
    "commits_count",
    "lines_changed",
    "build_failures",
    "after_hours_minutes",
    "recovery_sleep_hours",
    "cognitive_load_score",
    "flow_state_achieved",
]

NON_NULLABLE_COLUMNS: List[str] = [
    "record_id",
    "developer_id",
    "date",
    "day_of_week",
    "role_level",
    "team",
    "work_mode",
    "pr_reviews_assigned",
    "commits_count",
    "lines_changed",
    "build_failures",
    "flow_state_achieved",
]

CATEGORICAL_DOMAINS: Dict[str, set] = {
    "role_level": {"Junior", "Mid", "Senior", "Lead"},
    "team": {"Backend", "Frontend", "Data", "Platform", "ML"},
    "work_mode": {"Remote", "Hybrid", "Onsite"},
    "flow_state_achieved": {0, 1},
}

NUMERIC_RANGES: Dict[str, Tuple[float, float]] = {
    "ide_active_minutes": (0.0, 600.0),
    "longest_focus_block_mins": (0.0, 300.0),
    "context_switches_count": (0.0, 45.0),
    "meeting_minutes": (0.0, 480.0),
    "slack_interruptions": (0.0, 80.0),
    "pr_reviews_assigned": (0.0, 15.0),
    "pr_review_latency_mins": (0.0, 1440.0),
    "commits_count": (0.0, 30.0),
    "lines_changed": (0.0, 5000.0),
    "build_failures": (0.0, 15.0),
    "after_hours_minutes": (0.0, 240.0),
    "recovery_sleep_hours": (3.5, 10.0),
    "cognitive_load_score": (0.0, 100.0),
}


@dataclass
class ValidationReport:
    """Structured summary of dataset validation checks."""

    total_rows: int
    missing_columns: List[str] = field(default_factory=list)
    unexpected_columns: List[str] = field(default_factory=list)
    null_violations: Dict[str, int] = field(default_factory=dict)
    duplicate_record_ids: int = 0
    categorical_violations: Dict[str, int] = field(default_factory=dict)
    range_violations: Dict[str, int] = field(default_factory=dict)

    @property
    def is_valid(self) -> bool:
        return not (
            self.missing_columns
            or self.null_violations
            or self.duplicate_record_ids > 0
            or self.categorical_violations
            or self.range_violations
        )

    def summary(self) -> str:
        lines = [
            f"[CogniStream Validation] Rows: {self.total_rows:,} | Valid: {self.is_valid}",
            f"  Missing columns: {self.missing_columns or 'None'}",
            f"  Unexpected columns: {self.unexpected_columns or 'None'}",
            f"  Non-nullable null violations: {self.null_violations or 'None'}",
            f"  Duplicate record_ids: {self.duplicate_record_ids}",
            f"  Categorical violations: {self.categorical_violations or 'None'}",
            f"  Range violations: {self.range_violations or 'None'}",
        ]
        return "\n".join(lines)


def validate_dataframe(df: pd.DataFrame) -> ValidationReport:
    """Run schema, nullability, uniqueness, domain, and range checks."""
    cols = set(df.columns)
    expected_set = set(EXPECTED_COLUMNS)

    missing_columns = [c for c in EXPECTED_COLUMNS if c not in cols]
    unexpected_columns = sorted(cols - expected_set)

    null_violations: Dict[str, int] = {}
    for col in NON_NULLABLE_COLUMNS:
        if col in cols:
            null_count = int(df[col].isna().sum())
            if null_count > 0:
                null_violations[col] = null_count

    duplicate_record_ids = (
        int(df["record_id"].duplicated().sum()) if "record_id" in cols else 0
    )

    categorical_violations: Dict[str, int] = {}
    for col, allowed in CATEGORICAL_DOMAINS.items():
        if col in cols:
            non_null = df[col].dropna()
            invalid_count = int((~non_null.isin(allowed)).sum())
            if invalid_count > 0:
                categorical_violations[col] = invalid_count

    range_violations: Dict[str, int] = {}
    for col, (low, high) in NUMERIC_RANGES.items():
        if col in cols:
            series = pd.to_numeric(df[col], errors="coerce").dropna()
            out_of_bounds = int(((series < low) | (series > high)).sum())
            if out_of_bounds > 0:
                range_violations[col] = out_of_bounds

    return ValidationReport(
        total_rows=len(df),
        missing_columns=missing_columns,
        unexpected_columns=unexpected_columns,
        null_violations=null_violations,
        duplicate_record_ids=duplicate_record_ids,
        categorical_violations=categorical_violations,
        range_violations=range_violations,
    )


def validate_csv(input_path: Path = DEFAULT_RAW_INPUT) -> ValidationReport:
    """Load a CSV file and validate it against the CogniStream schema."""
    df = pd.read_csv(input_path)
    return validate_dataframe(df)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate CogniStream telemetry CSV against schema rules."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_RAW_INPUT,
        help="Path to telemetry CSV file.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with non-zero code if any validation check fails.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    report = validate_csv(args.input)
    print(report.summary())
    if args.strict and not report.is_valid:
        raise SystemExit(1)
