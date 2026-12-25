"""Statistical hypothesis testing for CogniStream developer telemetry.

Tests key operational hypotheses on context switching, meeting fragmentation,
work mode, and seniority roles using SciPy parametric and non-parametric tests,
and saves a structured summary to `reports/statistical_test_results.csv`.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List
import pandas as pd
from scipy import stats


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FEATURES_INPUT = (
    PROJECT_ROOT / "data" / "processed" / "developer_telemetry_features.csv"
)
DEFAULT_OUTPUT_CSV = PROJECT_ROOT / "reports" / "statistical_test_results.csv"


def _interpret_pvalue(p_value: float, alpha: float = 0.05) -> str:
    return "Reject H0 (Significant)" if p_value < alpha else "Fail to Reject H0"


def run_hypothesis_tests(df: pd.DataFrame) -> pd.DataFrame:
    """Execute statistical hypothesis tests across CogniStream telemetry."""
    results: List[Dict[str, object]] = []

    # H1: High context switching (>= 9/day) vs. Low context switching (< 9/day)
    # on Cognitive Load Score (Welch's t-test + Mann-Whitney U)
    high_cs = df[df["context_switches_count"] >= 9]["cognitive_load_score"]
    low_cs = df[df["context_switches_count"] < 9]["cognitive_load_score"]
    t_stat, p_t = stats.ttest_ind(high_cs, low_cs, equal_var=False)
    u_stat, p_u = stats.mannwhitneyu(high_cs, low_cs, alternative="two-sided")
    results.append(
        {
            "hypothesis": "H1: High context switches (>=9) increase Cognitive Load Score",
            "test_name": "Welch t-test",
            "statistic": round(float(t_stat), 4),
            "p_value": float(f"{p_t:.3e}"),
            "group_a_mean": round(float(high_cs.mean()), 3),
            "group_b_mean": round(float(low_cs.mean()), 3),
            "decision_alpha_0_05": _interpret_pvalue(float(p_t)),
        }
    )
    results.append(
        {
            "hypothesis": "H1b: High context switches (>=9) vs Low (<9) Cognitive Load",
            "test_name": "Mann-Whitney U",
            "statistic": round(float(u_stat), 2),
            "p_value": float(f"{p_u:.3e}"),
            "group_a_mean": round(float(high_cs.median()), 3),
            "group_b_mean": round(float(low_cs.median()), 3),
            "decision_alpha_0_05": _interpret_pvalue(float(p_u)),
        }
    )

    # H2: Context switching vs. Flow-State achievement (Chi-square test of independence)
    cs_high_flag = df["context_switches_count"] >= 9
    contingency = pd.crosstab(cs_high_flag, df["flow_state_achieved"])
    chi2, p_chi, _, _ = stats.chi2_contingency(contingency)
    flow_high_cs = df.loc[cs_high_flag, "flow_state_achieved"].mean()
    flow_low_cs = df.loc[~cs_high_flag, "flow_state_achieved"].mean()
    results.append(
        {
            "hypothesis": "H2: High context switches (>=9) reduce Flow-State achievement",
            "test_name": "Chi-Square Independence",
            "statistic": round(float(chi2), 4),
            "p_value": float(f"{p_chi:.3e}"),
            "group_a_mean": round(float(flow_high_cs), 3),
            "group_b_mean": round(float(flow_low_cs), 3),
            "decision_alpha_0_05": _interpret_pvalue(float(p_chi)),
        }
    )

    # H3: Midweek (Tue-Thu) vs. Mon/Fri meeting minutes impact (Welch's t-test)
    midweek = df[df["day_of_week"].isin(["Tuesday", "Wednesday", "Thursday"])]
    edge_weekdays = df[df["day_of_week"].isin(["Monday", "Friday"])]
    t_mw, p_mw = stats.ttest_ind(
        midweek["meeting_minutes"], edge_weekdays["meeting_minutes"], equal_var=False
    )
    results.append(
        {
            "hypothesis": "H3: Midweek (Tue-Thu) has higher meeting load than Mon/Fri",
            "test_name": "Welch t-test",
            "statistic": round(float(t_mw), 4),
            "p_value": float(f"{p_mw:.3e}"),
            "group_a_mean": round(float(midweek["meeting_minutes"].mean()), 2),
            "group_b_mean": round(float(edge_weekdays["meeting_minutes"].mean()), 2),
            "decision_alpha_0_05": _interpret_pvalue(float(p_mw)),
        }
    )

    # H4: Cognitive Load differs across Role Levels (One-way ANOVA)
    role_groups = [
        grp["cognitive_load_score"].values for _, grp in df.groupby("role_level")
    ]
    f_role, p_role = stats.f_oneway(*role_groups)
    results.append(
        {
            "hypothesis": "H4: Mean Cognitive Load Score differs across role_level",
            "test_name": "One-way ANOVA",
            "statistic": round(float(f_role), 4),
            "p_value": float(f"{p_role:.3e}"),
            "group_a_mean": round(float(df["cognitive_load_score"].mean()), 3),
            "group_b_mean": round(float(df["cognitive_load_score"].std()), 3),
            "decision_alpha_0_05": _interpret_pvalue(float(p_role)),
        }
    )

    # H5: Flow-State rate differs across Work Modes (Chi-square)
    mode_ct = pd.crosstab(df["work_mode"], df["flow_state_achieved"])
    chi_mode, p_mode, _, _ = stats.chi2_contingency(mode_ct)
    results.append(
        {
            "hypothesis": "H5: Flow-State achievement varies across work_mode",
            "test_name": "Chi-Square Independence",
            "statistic": round(float(chi_mode), 4),
            "p_value": float(f"{p_mode:.3e}"),
            "group_a_mean": round(
                float(df.loc[df["work_mode"] == "Remote", "flow_state_achieved"].mean()), 3
            ),
            "group_b_mean": round(
                float(df.loc[df["work_mode"] == "Hybrid", "flow_state_achieved"].mean()), 3
            ),
            "decision_alpha_0_05": _interpret_pvalue(float(p_mode)),
        }
    )

    return pd.DataFrame(results)


def run_and_save(
    input_path: Path = DEFAULT_FEATURES_INPUT,
    output_path: Path = DEFAULT_OUTPUT_CSV,
) -> Path:
    """Run statistical hypothesis tests and save results CSV."""
    df = pd.read_csv(input_path)
    results_df = run_hypothesis_tests(df)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(output_path, index=False)

    print("[CogniStream Stats] Statistical Hypothesis Test Results:")
    for _, row in results_df.iterrows():
        print(
            f"  - {row['hypothesis']} | {row['test_name']} = {row['statistic']} "
            f"| p={row['p_value']} -> {row['decision_alpha_0_05']}"
        )
    print(f"[CogniStream Stats] Saved -> {output_path}")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run statistical hypothesis tests on CogniStream telemetry."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_FEATURES_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_CSV)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_and_save(input_path=args.input, output_path=args.output)
