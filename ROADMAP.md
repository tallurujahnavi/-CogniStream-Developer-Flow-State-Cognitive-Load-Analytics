# CogniStream — 4-Week (28-Day) Daily Commit Roadmap

Start Date: **2026-12-13** | Target Release: **2027-01-09 (`v1.0`)**  
Goal: **1 focused, verifiable commit every day for 28 consecutive days**, covering both the Data Engineering track (Airflow, ClickHouse, Python/Polars, FastAPI) and Frontend track (React, Tremor.js).

---

## Week 1 — API Ingestion, Airflow Orchestration & UI Scaffolding (Days 1–7)

| Day | Date | Planned Commit Message | Scope & Deliverables |
| :--- | :--- | :--- | :--- |
| **Day 1** | 2026-12-13 | `chore(init): scaffold CogniStream repository structure, 28-day roadmap, and project docs` | Create directory layout, `.gitignore`, `.env.example`, `pyproject.toml`, `requirements.txt`, `README.md`, `ROADMAP.md`, `config.py`, and Day 1 verification tests. |
| **Day 2** | 2026-12-14 | `feat(ingestion): add shared event schemas and mock developer roster generator` | Define unified Pydantic event contracts (`github`, `jira`, `slack`, `vscode_activity`) and deterministic Team A/B/C developer roster & schedule generator. |
| **Day 3** | 2026-12-15 | `feat(ingestion): build mock GitHub and Jira API event extractors` | Implement daily JSON payload generators for commits, PR reviews, Jira transitions, and sprint metadata into `data/raw/`. |
| **Day 4** | 2026-12-16 | `feat(ingestion): build mock Slack and VSCode Activity Watch extractors` | Generate IDE focus heartbeats, direct Slack DMs, and bursty CI/CD bot alerts interrupting deep-work windows. |
| **Day 5** | 2026-12-17 | `feat(airflow): add daily ingestion DAGs for developer telemetry APIs` | Author `airflow/dags/cognistream_daily_ingestion.py` orchestrating GitHub, Jira, Slack, and IDE extraction tasks with retries and backfill params. |
| **Day 6** | 2026-12-18 | `feat(frontend): initialize React Vite app with Tailwind CSS and Tremor.js` | Scaffold `frontend/` with Vite, React, Tailwind, and Tremor.js layout shell (sidebar, header, team selector, placeholder grid). |
| **Day 7** | 2026-12-19 | `test(week1): add ingestion contract tests and Week 1 verification docs` | Test all 4 extractors and DAG structure; document Week 1 validation results in `docs/week1_summary.md`. |

---

## Week 2 — ClickHouse Modeling, Polars Cleaning, Base UI & Mid-Project Review (Days 8–14)

| Day | Date | Planned Commit Message | Scope & Deliverables |
| :--- | :--- | :--- | :--- |
| **Day 8** | 2026-12-20 | `infra(clickhouse): add Docker Compose stack and ClickHouse MergeTree schemas` | Add `docker-compose.yml` for ClickHouse and SQL DDL (`raw_events`, `ide_sessions`, `interruptions`, `flow_blocks`) partitioned by month and ordered by `(team_id, developer_id, event_ts)`. |
| **Day 9** | 2026-12-21 | `feat(processing): build Polars JSON normalizer for GitHub and Jira payloads` | Clean nested JSON records, normalize UTC timestamps, deduplicate event IDs, and write typed Parquet/Arrow frames. |
| **Day 10** | 2026-12-22 | `feat(processing): extend Polars ETL cleaner for Slack and VSCode telemetry` | Classify Slack events (`human_dm`, `channel_mention`, `cicd_bot_alert`) and merge consecutive VSCode heartbeats into active coding spans. |
| **Day 11** | 2026-12-23 | `feat(warehouse): implement ClickHouse batch loader and idempotency checks` | Build ClickHouse Python loader (`clickhouse-connect`) with fallback local DuckDB/Parquet mode for offline testing and wire into Airflow ETL task. |
| **Day 12** | 2026-12-24 | `feat(frontend): build base KPI metric cards for commits, IDE hours, and alerts` | Implement Tremor.js `Card`, `Metric`, `BadgeDelta`, and `Flex` components displaying baseline engineering output vs. alert counts. |
| **Day 13** | 2026-12-25 | `test(audit): verify Airflow DAG execution and ClickHouse time-series schema` | Add orchestration & schema audit tests proving low-latency time-range queries and clean DAG parsing. |
| **Day 14** | 2026-12-26 | `docs(milestone): complete Mid-Project Review audit and Tremor component check` | Publish `docs/mid_project_review.md` and validate Tremor.js components render cleanly with realistic mock JSON fixtures. |

---

## Week 3 — Flow-State Engine, Context-Switching Tax & Friction UI (Days 15–21)

| Day | Date | Planned Commit Message | Scope & Deliverables |
| :--- | :--- | :--- | :--- |
| **Day 15** | 2026-12-27 | `feat(flow): implement Polars sessionization for 90+ min Uninterrupted Flow Blocks` | Group active IDE sessions, split on interruption events, and classify continuous blocks >= 90 minutes as peak flow states. |
| **Day 16** | 2026-12-28 | `feat(flow): build interruption attribution and Context-Switching Tax calculator` | Quantify lost flow minutes (interrupted block loss + cognitive ramp-up recovery penalty) and pinpoint root triggers (`cicd_bot_alert`, `slack_dm`, `jira_ping`). |
| **Day 17** | 2026-12-29 | `feat(sql): add ClickHouse analytical views for flow efficiency and alert drag` | Create SQL views/materialized rollups aggregating daily team flow %, Context-Switching Tax %, and top interruption hours. |
| **Day 18** | 2026-12-30 | `test(flow): add edge-case tests for flow blocks and Team A 40% tax benchmark` | Verify midnight boundary splits, micro-pause tolerance, recovery lag, and Team A's ~40% peak flow loss from CI/CD alerts. |
| **Day 19** | 2026-12-31 | `feat(frontend): build Context-Switching Tax charts and trigger breakdown` | Add Tremor `AreaChart` and `BarList` visualizing flow hours lost by interruption trigger and time of day. |
| **Day 20** | 2027-01-01 | `feat(frontend): add developer flow timeline and CI/CD alert impact explorer` | Build interactive timeline/heatmap comparing uninterrupted flow blocks against Slack CI/CD alert bursts across teams. |
| **Day 21** | 2027-01-02 | `test(week3): validate end-to-end flow analytics pipeline and UI build` | Run full Polars flow pipeline tests and `npm run build` verification for Week 3 milestone. |

---

## Week 4 — FastAPI Backend, Integration, Polish & Final Release (Days 22–28)

| Day | Date | Planned Commit Message | Scope & Deliverables |
| :--- | :--- | :--- | :--- |
| **Day 22** | 2027-01-03 | `feat(api): scaffold FastAPI backend with ClickHouse adapter and healthcheck` | Initialize `src/cognistream/api/main.py`, CORS middleware, dependency injection, and `/health` endpoint. |
| **Day 23** | 2027-01-04 | `feat(api): add flow-metrics, context-switching-tax, and triggers endpoints` | Serve aggregated ClickHouse/Polars analytics over typed FastAPI Pydantic response schemas (`/api/v1/overview`, `/api/v1/tax`, `/api/v1/flow-blocks`). |
| **Day 24** | 2027-01-05 | `feat(api): add notification policy simulator endpoint and query caching` | Add `/api/v1/simulate-policy` allowing managers to model batching CI/CD Slack alerts into digest windows and see recovered flow hours. |
| **Day 25** | 2027-01-06 | `feat(frontend): wire React Tremor dashboard to live FastAPI endpoints` | Replace static fixtures with live API hooks, loading skeletons, error boundaries, and team/date-range filters. |
| **Day 26** | 2027-01-07 | `feat(ui): polish executive layout and notification policy simulator panel` | Refine responsive Tremor grid, add interactive "Batch CI/CD Alerts" what-if slider, and add executive insight callouts. |
| **Day 27** | 2027-01-08 | `ci(tests): add GitHub Actions CI workflow and full integration test suite` | Configure `.github/workflows/ci.yml` running backend pytest suite and frontend TypeScript/Vite build checks. |
| **Day 28** | 2027-01-09 | `release(v1.0): finalize Final Project Review docs, CHANGELOG, and v1.0 release` | Publish `CHANGELOG.md`, `docs/final_project_review.md`, demo walkthrough, and tag `v1.0.0`. |
