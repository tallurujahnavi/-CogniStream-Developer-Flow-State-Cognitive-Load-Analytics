"""Feature engineering pipeline for CogniStream developer telemetry.

Reads cleaned telemetry from data/processed/developer_telemetry_clean.csv,
computes flow-state, cognitive load, and burnout-risk features defined in
docs/data_dictionary.md, and writes data/processed/developer_telemetry_features.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CLEAN_INPUT = PROJECT_ROOT / "data" / "processed" / "developer_telemetry_clean.csv"
DEFAULT_FEATURES_OUTPUT = (
    PROJECT_ROOT / "data" / "processed" / "developer_telemetry_features.csv"
)

ENGINEERED_COLUMNS = [
    "deep_work_ratio",
    "interruption_density",
    "meeting_fragmentation_idx",
    "context_switch_penalty_mins",
    "code_churn_per_commit",
    "rolling_7d_cognitive_load",
    "burnout_risk_flag",
]


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Derive behavioral, temporal, and burnout-risk features."""
    feat = df.copy()
    feat["date"] = pd.to_datetime(feat["date"])
    feat = feat.sort_values(["developer_id", "date"]).reset_index(drop=True)

    feat["deep_work_ratio"] = (
        feat["ide_active_minutes"]
        / (
            feat["ide_active_minutes"]
            + feat["meeting_minutes"]
            + (feat["slack_interruptions"] * 5.0)
            + 1e-6
        )
    ).round(4)

    feat["interruption_density"] = (
        (feat["context_switches_count"] + feat["slack_interruptions"])
        / ((feat["ide_active_minutes"] / 60.0) + 0.1)
    ).round(4)

    feat["meeting_fragmentation_idx"] = (feat["meeting_minutes"] / 480.0).round(4)
    feat["context_switch_penalty_mins"] = (
        feat["context_switches_count"] * 15.0
    ).round(1)
    feat["code_churn_per_commit"] = (
        feat["lines_changed"] / (feat["commits_count"] + 1.0)
    ).round(2)

    feat["rolling_7d_cognitive_load"] = (
        feat.groupby("developer_id")["cognitive_load_score"]
        .transform(lambda s: s.rolling(window=7, min_periods=1).mean())
        .round(2)
    )

    feat["burnout_risk_flag"] = (
        (feat["rolling_7d_cognitive_load"] >= 72.0)
        & (feat["after_hours_minutes"] >= 45.0)
    ).astype(int)

    feat["date"] = feat["date"].dt.strftime("%Y-%m-%d")
    return feat


def run_feature_engineering(
    input_path: Path = DEFAULT_CLEAN_INPUT,
    output_path: Path = DEFAULT_FEATURES_OUTPUT,
) -> Path:
    """Load cleaned CSV, engineer features, and persist output CSV."""
    clean_df = pd.read_csv(input_path)
    feat_df = engineer_features(clean_df)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    feat_df.to_csv(output_path, index=False)
    burnout_rate = feat_df["burnout_risk_flag"].mean() * 100.0
    print(
        f"[CogniStream Features] {len(feat_df):,} records | "
        f"{feat_df.shape[1]} columns | Burnout-risk flag rate: {burnout_rate:.2f}% -> {output_path}"
    )
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Engineer flow-state and cognitive load features."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_CLEAN_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_FEATURES_OUTPUT)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_feature_engineering(input_path=args.input, output_path=args.output)
