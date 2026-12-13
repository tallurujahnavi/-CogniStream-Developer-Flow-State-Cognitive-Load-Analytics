# CogniStream — Developer Flow-State & Cognitive Load Analytics

**CogniStream** is an end-to-end Modern Data Stack (MDS) analytics platform designed to measure **engineering friction, uninterrupted deep-work flow blocks, and Context-Switching Tax** rather than vanity metrics like lines of code or raw ticket counts.

---

## Problem Statement

Engineering productivity is frequently measured using flawed output metrics such as *"lines of code written"* or *"tickets closed."* Those metrics miss the hidden friction in the software development lifecycle and fail to identify what actually disrupts deep, focused engineering work.

## Core Use Case

An Engineering Manager opens the **CogniStream** dashboard. Instead of viewing only commit counts for Team A, they inspect a **Context-Switching Tax** breakdown showing that **Team A loses ~40% of its peak cognitive flow state** due to poorly timed, automated CI/CD Slack alerts interrupting active IDE sessions—enabling data-driven notification policy adjustments and healthier developer experience.

---

## Architecture

```mermaid
flowchart LR
    A["Developer APIs\n(GitHub, Jira, Slack, VSCode Activity Watch)"] --> B["Orchestration\n(Apache Airflow DAGs)"]
    B --> C["Data Processing\n(Python & Polars)"]
    C --> D["OLAP Warehouse\n(ClickHouse)"]
    D --> E["Backend API\n(FastAPI)"]
    E --> F["Analytics Dashboard\n(React & Tremor.js)"]
```

### Key Modules

| Layer | Technology | Responsibility |
| :--- | :--- | :--- |
| **Orchestration** | Apache Airflow | Scheduled DAGs pulling event logs from GitHub, Jira, Slack, and VSCode Activity Watch APIs |
| **Data Processing** | Python & Polars | High-speed JSON payload normalization, sessionization, 90+ min flow-block detection, and interruption attribution |
| **OLAP Database** | ClickHouse | Columnar time-series warehouse optimized for high-volume developer event logs and analytical queries |
| **API Layer** | FastAPI | Lightweight REST API serving aggregated flow-state and cognitive-load metrics securely |
| **Frontend UI** | React & Tremor.js | Developer-centric analytics dashboard visualizing Context-Switching Tax and uninterrupted flow blocks |

---

## Repository Structure

```text
cognistream-flow-analytics/
├── airflow/dags/          # Scheduled Apache Airflow ingestion & ETL DAGs
├── docs/                  # Architecture notes, milestone audits, and demo guides
├── frontend/              # React + Vite + Tremor.js analytics dashboard
├── src/cognistream/
│   ├── api/               # FastAPI service layer (Week 4)
│   ├── ingestion/         # Mock GitHub, Jira, Slack & VSCode Activity Watch extractors (Week 1)
│   ├── processing/        # Polars cleaners & flow-state / Context-Switching Tax engine (Weeks 2-3)
│   ├── warehouse/         # ClickHouse DDL schemas & batch loaders (Week 2)
│   └── config.py          # Central runtime configuration
├── tests/                 # Automated unit & integration test suites
├── .env.example           # Environment configuration template
├── pyproject.toml         # Python package & pytest configuration
├── requirements.txt       # Core Python dependencies
└── ROADMAP.md             # 4-Week (28-Day) daily commit plan
```

---

## 4-Week Development Plan

This project follows a structured **28-day daily commit cadence** aligned with the 4-week Data Engineering & Frontend delivery milestones. See [ROADMAP.md](ROADMAP.md) for the full day-by-day schedule.

- **Week 1 (Days 1–7):** Repository scaffolding, mock API extractors (GitHub, Jira, Slack, VSCode Activity Watch), Airflow DAGs, and React + Tremor.js UI initialization.
- **Week 2 (Days 8–14):** ClickHouse Docker deployment & DDL schemas, Polars payload cleaning/loading, base KPI metric cards, and **Mid-Project Review**.
- **Week 3 (Days 15–21):** 90+ minute Uninterrupted Flow Block engine, Context-Switching Tax attribution, ClickHouse analytical views, and Friction UI charts.
- **Week 4 (Days 22–28):** FastAPI backend integration, policy simulator, dashboard polish, CI tests, and **Final Project Review (`v1.0`)**.

---

## Quick Start (Current Milestone: Day 1)

```bash
# 1. Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows

# 2. Install base dependencies
pip install -r requirements.txt

# 3. Copy environment template
copy .env.example .env

# 4. Run foundation tests
python -m unittest discover -s tests
```
