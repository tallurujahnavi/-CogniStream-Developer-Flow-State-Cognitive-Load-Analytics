# Data Dictionary — CogniStream Developer Telemetry

This document defines the schema, data types, valid ranges, and business meanings for the raw and engineered datasets used in **CogniStream**.

---

## 1. Raw Telemetry Schema (`data/raw/developer_telemetry_raw.csv`)

| Column Name | Data Type | Nullable | Valid Range / Values | Description |
|---|---|---|---|---|
| `record_id` | `string` | No | Unique ID (e.g., `REC_00001`) | Primary identifier for each developer-day or session record. |
| `developer_id` | `string` | No | `DEV_001` – `DEV_050` | Anonymized unique identifier for the software engineer. |
| `date` | `date` | No | `2026-09-01` – `2026-12-10` | Calendar date of the recorded workday (`YYYY-MM-DD`). |
| `day_of_week` | `string` | No | `Monday` – `Sunday` | Day name derived from `date`. |
| `role_level` | `string` | No | `Junior`, `Mid`, `Senior`, `Lead` | Engineering seniority tier. |
| `team` | `string` | No | `Backend`, `Frontend`, `Data`, `Platform`, `ML` | Functional engineering squad. |
| `work_mode` | `string` | No | `Remote`, `Hybrid`, `Onsite` | Daily work environment mode. |
| `ide_active_minutes` | `float` | Yes | `0` – `600` | Total active coding/debugging time in the IDE (minutes). |
| `longest_focus_block_mins` | `float` | Yes | `0` – `300` | Duration of the longest uninterrupted coding block (minutes). |
| `context_switches_count` | `int` | Yes | `0` – `45` | Number of task/ticket/repository switches during the workday. |
| `meeting_minutes` | `float` | Yes | `0` – `480` | Total scheduled and ad-hoc meeting duration (minutes). |
| `slack_interruptions` | `int` | Yes | `0` – `80` | Count of chat/notification interruptions during coding hours. |
| `pr_reviews_assigned` | `int` | No | `0` – `15` | Number of pull requests assigned for review. |
| `pr_review_latency_mins` | `float` | Yes | `0` – `1440` | Average wait time for PR feedback/approval (minutes). |
| `commits_count` | `int` | No | `0` – `30` | Number of Git commits pushed on that date. |
| `lines_changed` | `int` | No | `0` – `5000` | Total lines added + deleted across commits. |
| `build_failures` | `int` | No | `0` – `15` | Number of CI/CD or local build/test failures encountered. |
| `after_hours_minutes` | `float` | Yes | `0` – `240` | Coding or messaging activity outside core hours (`09:00–18:00`). |
| `recovery_sleep_hours` | `float` | Yes | `3.5` – `10.0` | Self-reported / wearable-proxy sleep duration prior to workday. |
| `cognitive_load_score` | `float` | Yes | `0.0` – `100.0` | Target continuous score measuring perceived & telemetry-derived cognitive load. |
| `flow_state_achieved` | `int` | No | `0` or `1` | Binary target (`1` = achieved sustained flow state; `0` = fragmented day). |

---

## 2. Engineered Features (`data/processed/developer_telemetry_features.csv`)

| Feature Name | Data Type | Formula / Derivation | Purpose |
|---|---|---|---|
| `deep_work_ratio` | `float` | `ide_active_minutes / (ide_active_minutes + meeting_minutes + (slack_interruptions * 5) + 1e-6)` | Quantifies share of workday spent in productive coding vs. overhead. |
| `interruption_density` | `float` | `(context_switches_count + slack_interruptions) / ((ide_active_minutes / 60) + 0.1)` | Interruptions per active coding hour. |
| `meeting_fragmentation_idx` | `float` | `meeting_minutes / 480.0` | Fraction of standard 8-hour workday consumed by meetings. |
| `context_switch_penalty_mins` | `float` | `context_switches_count * 15.0` | Estimated cognitive recovery time lost to task switching. |
| `code_churn_per_commit` | `float` | `lines_changed / (commits_count + 1)` | Average code volume per commit (proxy for task complexity). |
| `rolling_7d_cognitive_load` | `float` | 7-day rolling mean of `cognitive_load_score` per `developer_id` | Captures sustained mental strain over time. |
| `burnout_risk_flag` | `int` | `1` if `rolling_7d_cognitive_load >= 72` and `after_hours_minutes >= 45` else `0` | Early-warning indicator for developer burnout risk. |
