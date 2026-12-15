"""Telemetry dataset generator and ingestion pipeline for CogniStream.

Generates realistic multi-source developer workflow telemetry matching the
raw schema defined in docs/data_dictionary.md and writes it to
data/raw/developer_telemetry_raw.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_OUTPUT = PROJECT_ROOT / "data" / "raw" / "developer_telemetry_raw.csv"

ROLES = ["Junior", "Mid", "Senior", "Lead"]
ROLE_WEIGHTS = [0.22, 0.38, 0.28, 0.12]
TEAMS = ["Backend", "Frontend", "Data", "Platform", "ML"]
WORK_MODES = ["Remote", "Hybrid", "Onsite"]
WORK_MODE_WEIGHTS = [0.45, 0.40, 0.15]


def generate_developer_profiles(
    n_developers: int = 50,
    seed: int = 42,
) -> pd.DataFrame:
    """Create a table of developer metadata profiles."""
    rng = np.random.default_rng(seed)
    profiles = []
    for idx in range(1, n_developers + 1):
        role = rng.choice(ROLES, p=ROLE_WEIGHTS)
        team = rng.choice(TEAMS)
        work_mode = rng.choice(WORK_MODES, p=WORK_MODE_WEIGHTS)
        base_focus_skill = {
            "Junior": 0.90,
            "Mid": 1.00,
            "Senior": 1.10,
            "Lead": 0.85,
        }[role]
        profiles.append(
            {
                "developer_id": f"DEV_{idx:03d}",
                "role_level": role,
                "team": team,
                "work_mode": work_mode,
                "base_focus_skill": base_focus_skill,
            }
        )
    return pd.DataFrame(profiles)


def generate_telemetry_dataset(
    start_date: str = "2026-09-01",
    end_date: str = "2026-12-10",
    n_developers: int = 50,
    seed: int = 42,
    inject_anomalies: bool = True,
) -> pd.DataFrame:
    """Generate synthetic developer workflow telemetry records.

    Includes realistic correlations between meetings, context switching,
    sleep recovery, cognitive load, and flow-state achievement, plus optional
    missingness/outliers for downstream validation and cleaning stages.
    """
    rng = np.random.default_rng(seed)
    profiles = generate_developer_profiles(n_developers=n_developers, seed=seed)
    dates = pd.date_range(start=start_date, end=end_date, freq="D")

    rows = []
    record_counter = 1

    for dt in dates:
        day_name = dt.day_name()
        is_weekend = dt.weekday() >= 5
        # Most developers work weekdays; ~8% weekend on-call/catch-up records
        active_prob = 0.08 if is_weekend else 0.92

        for _, dev in profiles.iterrows():
            if rng.random() > active_prob:
                continue

            role = dev["role_level"]
            work_mode = dev["work_mode"]
            skill = dev["base_focus_skill"]

            # Meetings depend on role and day of week (Tue-Thu heavier)
            role_meeting_base = {"Junior": 45, "Mid": 75, "Senior": 110, "Lead": 185}[role]
            midweek_boost = 25 if dt.weekday() in (1, 2, 3) else 0
            meeting_minutes = float(
                np.clip(rng.normal(role_meeting_base + midweek_boost, 35), 0, 460)
            )
            if is_weekend:
                meeting_minutes = float(np.clip(rng.normal(10, 15), 0, 90))

            # Interruptions influenced by work mode and role
            mode_slack_mean = {"Remote": 16, "Hybrid": 20, "Onsite": 24}[work_mode]
            role_slack_mult = {"Junior": 0.8, "Mid": 1.0, "Senior": 1.15, "Lead": 1.35}[role]
            slack_interruptions = int(
                np.clip(rng.poisson(mode_slack_mean * role_slack_mult), 0, 75)
            )

            # Context switches correlate with meetings and Slack noise
            cs_lambda = 3.5 + (meeting_minutes / 60.0) * 1.4 + (slack_interruptions / 10.0)
            context_switches_count = int(np.clip(rng.poisson(cs_lambda), 0, 42))

            # IDE active minutes constrained by meetings and interruptions
            available_mins = max(60.0, 480.0 - meeting_minutes - slack_interruptions * 2.5)
            ide_active_minutes = float(
                np.clip(rng.normal(available_mins * 0.78 * skill, 45), 25, 560)
            )

            # Longest uninterrupted focus block drops sharply with context switches
            focus_penalty = max(0.25, 1.0 - (context_switches_count * 0.032))
            longest_focus_block_mins = float(
                np.clip(
                    rng.normal(ide_active_minutes * 0.42 * focus_penalty, 18),
                    10,
                    min(280.0, ide_active_minutes),
                )
            )

            # PRs, commits, lines changed, build failures
            pr_reviews_assigned = int(
                np.clip(
                    rng.poisson({"Junior": 1.0, "Mid": 2.2, "Senior": 3.5, "Lead": 4.5}[role]),
                    0,
                    14,
                )
            )
            pr_review_latency_mins = float(
                np.clip(rng.gamma(shape=2.4, scale=55.0), 5, 1200)
            )
            commits_count = int(
                np.clip(rng.poisson(max(0.5, ide_active_minutes / 65.0)), 0, 24)
            )
            lines_changed = int(
                np.clip(commits_count * rng.normal(75, 35), 0, 4500)
            )
            build_failures = int(
                np.clip(rng.poisson(0.6 + context_switches_count * 0.06), 0, 12)
            )

            # After-hours & sleep recovery
            after_hours_minutes = float(
                np.clip(
                    rng.exponential(18.0 + (meeting_minutes / 40.0) * 5.0),
                    0,
                    220,
                )
            )
            recovery_sleep_hours = float(
                np.clip(rng.normal(7.1 - (after_hours_minutes / 180.0), 0.85), 4.0, 9.8)
            )

            # Cognitive Load Score (0-100)
            raw_cls = (
                18.0
                + context_switches_count * 1.65
                + (meeting_minutes / 480.0) * 26.0
                + slack_interruptions * 0.35
                + build_failures * 2.8
                + (pr_review_latency_mins / 1440.0) * 10.0
                + (after_hours_minutes / 240.0) * 14.0
                - (recovery_sleep_hours - 6.5) * 3.5
                + rng.normal(0, 4.5)
            )
            cognitive_load_score = float(np.round(np.clip(raw_cls, 5.0, 99.5), 2))

            # Flow-state achieved: long focus block, moderate/low context switching & load
            flow_logit = (
                -1.8
                + 0.042 * longest_focus_block_mins
                - 0.14 * context_switches_count
                - 0.03 * cognitive_load_score
                + 0.35 * (recovery_sleep_hours - 6.5)
            )
            flow_prob = 1.0 / (1.0 + np.exp(-flow_logit))
            flow_state_achieved = int(rng.random() < flow_prob)

            rows.append(
                {
                    "record_id": f"REC_{record_counter:05d}",
                    "developer_id": dev["developer_id"],
                    "date": dt.strftime("%Y-%m-%d"),
                    "day_of_week": day_name,
                    "role_level": role,
                    "team": dev["team"],
                    "work_mode": work_mode,
                    "ide_active_minutes": round(ide_active_minutes, 1),
                    "longest_focus_block_mins": round(longest_focus_block_mins, 1),
                    "context_switches_count": context_switches_count,
                    "meeting_minutes": round(meeting_minutes, 1),
                    "slack_interruptions": slack_interruptions,
                    "pr_reviews_assigned": pr_reviews_assigned,
                    "pr_review_latency_mins": round(pr_review_latency_mins, 1),
                    "commits_count": commits_count,
                    "lines_changed": lines_changed,
                    "build_failures": build_failures,
                    "after_hours_minutes": round(after_hours_minutes, 1),
                    "recovery_sleep_hours": round(recovery_sleep_hours, 2),
                    "cognitive_load_score": cognitive_load_score,
                    "flow_state_achieved": flow_state_achieved,
                }
            )
            record_counter += 1

    df = pd.DataFrame(rows)

    if inject_anomalies and len(df) > 100:
        # Inject realistic missingness (~2% on nullable columns)
        nullable_cols = [
            "ide_active_minutes",
            "longest_focus_block_mins",
            "meeting_minutes",
            "pr_review_latency_mins",
            "after_hours_minutes",
            "recovery_sleep_hours",
            "cognitive_load_score",
        ]
        for col in nullable_cols:
            mask = rng.random(len(df)) < 0.02
            df.loc[mask, col] = np.nan

        # Inject a handful of out-of-range outliers for cleaning pipeline to catch
        outlier_idx = rng.choice(df.index, size=10, replace=False)
        df.loc[outlier_idx[:5], "ide_active_minutes"] = 780.0
        df.loc[outlier_idx[5:], "recovery_sleep_hours"] = 1.5

    return df


def ingest_telemetry(output_path: Path = DEFAULT_RAW_OUTPUT, seed: int = 42) -> Path:
    """Generate and persist the raw telemetry dataset to CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = generate_telemetry_dataset(seed=seed)
    df.to_csv(output_path, index=False)
    print(f"[CogniStream] Ingested {len(df):,} records -> {output_path}")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate and ingest raw CogniStream developer telemetry."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_RAW_OUTPUT,
        help="Destination path for raw CSV output.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    ingest_telemetry(output_path=args.output, seed=args.seed)
