# CogniStream — Developer Flow State & Cognitive Load Analytics

CogniStream is a developer telemetry and cognitive load analytics platform designed to measure, model, and visualize **flow state** and **cognitive load** during software engineering sessions.

By analyzing IDE activity signals (context switches, edit bursts, build/test cycles, debugging time, and focus intervals), CogniStream helps developers and engineering teams understand deep-work patterns and reduce unnecessary cognitive friction.

## Core Objectives

- **Telemetry Ingestion**: Capture and normalize developer session events (file switches, keystroke/edit cadence, terminal runs, test failures, PR reviews).
- **Cognitive Load Scoring**: Compute composite cognitive load indices using weighted heuristics (context-switch penalty, error-recovery loop duration, working-memory span).
- **Flow State Detection**: Identify sustained deep-work windows and interruption recovery times.
- **Analytics & Visualization**: Provide daily/weekly summaries, trend charts, and actionable recommendations.

## Planned Architecture

```
CogniStream/
├── docs/                  # Architecture notes & 4-week daily commit roadmap
├── src/
│   └── cognistream/       # Core Python package (models, ingestion, scoring, API)
├── tests/                 # Unit and integration tests
├── .gitignore
├── pyproject.toml
└── README.md
```

## 4-Week Development Roadmap

See [docs/4-WEEK-PLAN.md](docs/4-WEEK-PLAN.md) for the full 28-day daily commit schedule:

- **Week 1 (Days 1–7)**: Project setup, domain models, event schemas, synthetic telemetry generator, and storage layer.
- **Week 2 (Days 8–14)**: Flow state detector, cognitive load scoring engine, rolling window metrics, and unit tests.
- **Week 3 (Days 15–21)**: FastAPI backend endpoints, session aggregation service, CSV/JSON export, and API tests.
- **Week 4 (Days 22–28)**: Interactive analytics dashboard, CLI reporting tool, benchmarks, Docker setup, and final polish.

## Getting Started

```bash
# Clone the repository
git clone https://github.com/tallurujahnavi/-CogniStream-Developer-Flow-State-Cognitive-Load-Analytics.git
cd -CogniStream-Developer-Flow-State-Cognitive-Load-Analytics

# Switch to the development branch
git checkout sasi
```
