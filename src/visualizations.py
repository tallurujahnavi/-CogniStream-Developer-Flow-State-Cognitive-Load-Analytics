"""Visualization generator for CogniStream EDA and reporting.

Generates publication-ready PNG figures in `reports/figures/`:
1. `flow_state_heatmap.png` — Flow-state rate by Role Level × Day of Week
2. `cognitive_load_timeseries.png` — Daily & 7-day rolling Cognitive Load Score
3. `correlation_heatmap.png` — Top telemetry correlations with Cognitive Load & Flow
4. `context_switches_vs_flow.png` — Context-switching impact on Flow-State & Focus
"""

from __future__ import annotations

import argparse
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FEATURES_INPUT = (
    PROJECT_ROOT / "data" / "processed" / "developer_telemetry_features.csv"
)
DEFAULT_FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

DAY_ORDER = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]
ROLE_ORDER = ["Junior", "Mid", "Senior", "Lead"]


def _configure_style() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.dpi": 150,
            "axes.titleweight": "bold",
            "axes.titlesize": 12,
        }
    )


def plot_flow_state_heatmap(df: pd.DataFrame, output_path: Path) -> Path:
    """Plot Role Level × Day of Week Flow-State Achievement Rate heatmap."""
    pivot = (
        df.pivot_table(
            index="role_level",
            columns="day_of_week",
            values="flow_state_achieved",
            aggfunc="mean",
        )
        .reindex(index=ROLE_ORDER, columns=DAY_ORDER)
        * 100.0
    )

    fig, ax = plt.subplots(figsize=(10, 4.8))
    sns.heatmap(
        pivot,
        annot=True,
        fmt=".1f",
        cmap="YlGnBu",
        cbar_kws={"label": "Flow-State Achievement Rate (%)"},
        linewidths=0.5,
        ax=ax,
    )
    ax.set_title("Flow-State Achievement Rate (%) by Role Level and Day of Week")
    ax.set_xlabel("Day of Week")
    ax.set_ylabel("Role Level")
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def plot_cognitive_load_timeseries(df: pd.DataFrame, output_path: Path) -> Path:
    """Plot daily mean Cognitive Load Score with 7-day rolling trend."""
    daily = (
        df.assign(date=pd.to_datetime(df["date"]))
        .groupby("date", as_index=False)[["cognitive_load_score", "flow_state_achieved"]]
        .mean()
        .sort_values("date")
    )
    daily["cls_7d_ma"] = daily["cognitive_load_score"].rolling(7, min_periods=1).mean()

    fig, ax1 = plt.subplots(figsize=(11, 4.8))
    ax1.plot(
        daily["date"],
        daily["cognitive_load_score"],
        color="#94a3b8",
        alpha=0.55,
        linewidth=1.2,
        label="Daily Mean Cognitive Load",
    )
    ax1.plot(
        daily["date"],
        daily["cls_7d_ma"],
        color="#dc2626",
        linewidth=2.4,
        label="7-Day Rolling Mean",
    )
    ax1.axhline(60.0, color="#f59e0b", linestyle="--", linewidth=1.1, label="High Load Threshold (60)")
    ax1.set_title("Daily Cognitive Load Score & 7-Day Rolling Trend")
    ax1.set_xlabel("Date")
    ax1.set_ylabel("Cognitive Load Score (0–100)")
    ax1.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def plot_correlation_heatmap(df: pd.DataFrame, output_path: Path) -> Path:
    """Plot correlation matrix of key flow and cognitive load drivers."""
    cols = [
        "cognitive_load_score",
        "flow_state_achieved",
        "context_switches_count",
        "meeting_minutes",
        "slack_interruptions",
        "longest_focus_block_mins",
        "deep_work_ratio",
        "interruption_density",
        "build_failures",
        "recovery_sleep_hours",
    ]
    corr = df[[c for c in cols if c in df.columns]].corr()

    fig, ax = plt.subplots(figsize=(9.5, 7.5))
    sns.heatmap(
        corr,
        annot=True,
        fmt=".2f",
        cmap="RdBu_r",
        center=0.0,
        vmin=-1.0,
        vmax=1.0,
        linewidths=0.4,
        ax=ax,
    )
    ax.set_title("Correlation Matrix: Flow-State & Cognitive Load Drivers")
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def plot_context_switches_vs_flow(df: pd.DataFrame, output_path: Path) -> Path:
    """Plot binned context-switch counts vs. flow-state rate and cognitive load."""
    binned = df.copy()
    binned["cs_bin"] = pd.cut(
        binned["context_switches_count"],
        bins=[-1, 4, 8, 12, 16, 50],
        labels=["0–4", "5–8", "9–12", "13–16", "17+"],
    )
    summary = (
        binned.groupby("cs_bin", observed=False)[
            ["flow_state_achieved", "cognitive_load_score"]
        ]
        .mean()
        .reset_index()
    )
    summary["flow_pct"] = summary["flow_state_achieved"] * 100.0

    fig, ax1 = plt.subplots(figsize=(9, 4.8))
    sns.barplot(
        data=summary,
        x="cs_bin",
        y="flow_pct",
        color="#2563eb",
        alpha=0.82,
        ax=ax1,
    )
    ax1.set_ylabel("Flow-State Rate (%)", color="#2563eb")
    ax1.set_xlabel("Daily Context Switches")
    ax1.set_title("Impact of Context Switching on Flow-State Rate & Cognitive Load")

    ax2 = ax1.twinx()
    ax2.plot(
        range(len(summary)),
        summary["cognitive_load_score"],
        color="#dc2626",
        marker="o",
        linewidth=2.2,
        label="Mean Cognitive Load",
    )
    ax2.set_ylabel("Mean Cognitive Load Score", color="#dc2626")
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def generate_all_visualizations(
    input_path: Path = DEFAULT_FEATURES_INPUT,
    figures_dir: Path = DEFAULT_FIGURES_DIR,
) -> list[Path]:
    """Generate all EDA visualizations and return list of saved paths."""
    _configure_style()
    df = pd.read_csv(input_path)
    figures_dir.mkdir(parents=True, exist_ok=True)

    outputs = [
        plot_flow_state_heatmap(df, figures_dir / "flow_state_heatmap.png"),
        plot_cognitive_load_timeseries(df, figures_dir / "cognitive_load_timeseries.png"),
        plot_correlation_heatmap(df, figures_dir / "correlation_heatmap.png"),
        plot_context_switches_vs_flow(df, figures_dir / "context_switches_vs_flow.png"),
    ]
    for path in outputs:
        print(f"[CogniStream Viz] Saved -> {path}")
    return outputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate CogniStream flow-state and cognitive load visualizations."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_FEATURES_INPUT)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    generate_all_visualizations(input_path=args.input, figures_dir=args.figures_dir)
