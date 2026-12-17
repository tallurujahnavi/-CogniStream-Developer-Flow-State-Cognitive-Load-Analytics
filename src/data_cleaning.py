"""Data cleaning and outlier normalization pipeline for CogniStream.

Reads raw telemetry from data/raw/developer_telemetry_raw.csv, deduplicates,
clips out-of-range values to schema bounds, imputes missing values using
role-level medians, enforces cross-column consistency, validates the output,
and writes data/processed/developer_telemetry_clean.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

from src.validate_data import NUMERIC_RANGES, validate_dataframe


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_INPUT = PROJECT_ROOT / "data" / "raw" / "developer_telemetry_raw.csv"
DEFAULT_CLEAN_OUTPUT = PROJECT_ROOT / "data" / "processed" / "developer_telemetry_clean.csv"

INTEGER_COLUMNS = [
    "context_switches_count",
    "slack_interruptions",
    "pr_reviews_assigned",
    "commits_count",
    "lines_changed",
    "build_failures",
    "flow_state_achieved",
]


def clean_telemetry(df: pd.DataFrame) -> pd.DataFrame:
    """Clean raw developer telemetry DataFrame."""
    cleaned = df.copy()

    # 1. Deduplicate and sort chronologically
    if "record_id" in cleaned.columns:
        cleaned = cleaned.drop_duplicates(subset=["record_id"], keep="first")

    if "date" in cleaned.columns:
        cleaned["date"] = pd.to_datetime(cleaned["date"], errors="coerce").dt.strftime(
            "%Y-%m-%d"
        )
        cleaned = cleaned.sort_values(["date", "developer_id"]).reset_index(drop=True)

    # 2. Clip numeric columns to valid schema bounds
    for col, (low, high) in NUMERIC_RANGES.items():
        if col in cleaned.columns:
            cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce").clip(
                lower=low, upper=high
            )

    # 3. Impute missing numeric values using role_level median (global median fallback)
    numeric_cols = [c for c in NUMERIC_RANGES if c in cleaned.columns]
    for col in numeric_cols:
        if cleaned[col].isna().any():
            if "role_level" in cleaned.columns:
                group_medians = cleaned.groupby("role_level")[col].transform("median")
                cleaned[col] = cleaned[col].fillna(group_medians)
            cleaned[col] = cleaned[col].fillna(cleaned[col].median())

    # 4. Enforce cross-column consistency: longest focus block <= IDE active minutes
    if {"longest_focus_block_mins", "ide_active_minutes"}.issubset(cleaned.columns):
        cleaned["longest_focus_block_mins"] = cleaned[
            ["longest_focus_block_mins", "ide_active_minutes"]
        ].min(axis=1)

    # 5. Normalize integer and float precision
    for col in INTEGER_COLUMNS:
        if col in cleaned.columns:
            cleaned[col] = cleaned[col].round().astype(int)

    for col in ("ide_active_minutes", "longest_focus_block_mins", "meeting_minutes",
                "pr_review_latency_mins", "after_hours_minutes"):
        if col in cleaned.columns:
            cleaned[col] = cleaned[col].round(1)

    for col in ("recovery_sleep_hours", "cognitive_load_score"):
        if col in cleaned.columns:
            cleaned[col] = cleaned[col].round(2)

    return cleaned


def run_cleaning(
    input_path: Path = DEFAULT_RAW_INPUT,
    output_path: Path = DEFAULT_CLEAN_OUTPUT,
) -> Path:
    """Load raw CSV, clean, validate, and persist cleaned CSV."""
    raw_df = pd.read_csv(input_path)
    cleaned_df = clean_telemetry(raw_df)

    report = validate_dataframe(cleaned_df)
    if not report.is_valid:
        raise ValueError(f"Cleaned dataset failed validation:\n{report.summary()}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned_df.to_csv(output_path, index=False)
    print(
        f"[CogniStream Cleaning] {len(raw_df):,} raw -> {len(cleaned_df):,} clean "
        f"(nulls remaining: {int(cleaned_df.isna().sum().sum())}) -> {output_path}"
    )
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Clean and normalize raw CogniStream telemetry CSV."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_RAW_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_CLEAN_OUTPUT)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_cleaning(input_path=args.input, output_path=args.output)
