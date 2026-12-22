"""Correlation analysis for CogniStream cognitive load and flow-state drivers.

Computes Pearson and Spearman correlation matrices on engineered telemetry
features, extracts top drivers of `cognitive_load_score` and
`flow_state_achieved`, and persists summary CSV artifacts to `reports/`.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FEATURES_INPUT = (
    PROJECT_ROOT / "data" / "processed" / "developer_telemetry_features.csv"
)
DEFAULT_REPORTS_DIR = PROJECT_ROOT / "reports"

NUMERIC_FEATURE_COLUMNS = [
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
    "deep_work_ratio",
    "interruption_density",
    "meeting_fragmentation_idx",
    "context_switch_penalty_mins",
    "code_churn_per_commit",
    "rolling_7d_cognitive_load",
    "cognitive_load_score",
    "flow_state_achieved",
]


def compute_correlation_matrix(
    df: pd.DataFrame,
    method: str = "pearson",
) -> pd.DataFrame:
    """Compute correlation matrix across numeric telemetry features."""
    cols = [c for c in NUMERIC_FEATURE_COLUMNS if c in df.columns]
    return df[cols].corr(method=method).round(4)


def extract_target_drivers(
    corr_matrix: pd.DataFrame,
    target: str,
) -> pd.DataFrame:
    """Rank features by absolute correlation with a target metric."""
    if target not in corr_matrix.columns:
        raise ValueError(f"Target column '{target}' not found in correlation matrix.")

    series = corr_matrix[target].drop(labels=[target])
    drivers = pd.DataFrame(
        {
            "feature": series.index,
            "correlation": series.values,
            "abs_correlation": series.abs().values,
        }
    ).sort_values("abs_correlation", ascending=False)
    return drivers.reset_index(drop=True)


def run_correlation_analysis(
    input_path: Path = DEFAULT_FEATURES_INPUT,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
) -> tuple[Path, Path]:
    """Run Pearson & Spearman correlation analysis and save CSV reports."""
    df = pd.read_csv(input_path)
    pearson_corr = compute_correlation_matrix(df, method="pearson")
    spearman_corr = compute_correlation_matrix(df, method="spearman")

    cls_drivers = extract_target_drivers(pearson_corr, "cognitive_load_score")
    cls_drivers = cls_drivers.rename(columns={"correlation": "pearson_r"})
    cls_drivers["spearman_rho"] = cls_drivers["feature"].map(
        spearman_corr["cognitive_load_score"]
    )
    cls_drivers["flow_state_r"] = cls_drivers["feature"].map(
        pearson_corr["flow_state_achieved"]
    )

    reports_dir.mkdir(parents=True, exist_ok=True)
    corr_path = reports_dir / "correlation_matrix.csv"
    drivers_path = reports_dir / "top_cognitive_load_drivers.csv"

    pearson_corr.to_csv(corr_path)
    cls_drivers.to_csv(drivers_path, index=False)

    print("[CogniStream EDA] Top Cognitive Load Drivers (Pearson r):")
    for _, row in cls_drivers.head(8).iterrows():
        print(
            f"  - {row['feature']:30s} r={row['pearson_r']:+.4f} "
            f"(rho={row['spearman_rho']:+.4f}, flow_r={row['flow_state_r']:+.4f})"
        )
    print(f"[CogniStream EDA] Saved -> {corr_path}")
    print(f"[CogniStream EDA] Saved -> {drivers_path}")
    return corr_path, drivers_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute correlation matrix for CogniStream cognitive load drivers."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_FEATURES_INPUT)
    parser.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_correlation_analysis(input_path=args.input, reports_dir=args.reports_dir)
