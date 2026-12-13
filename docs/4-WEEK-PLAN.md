# CogniStream — 4-Week Daily Commit Plan (28 Days)

This roadmap breaks down **CogniStream: Developer Flow State & Cognitive Load Analytics** into 28 focused daily deliverables—one meaningful commit per day.

---

## Week 1: Foundation, Schemas & Telemetry Ingestion
- **Day 1**: Initialize repository, `.gitignore`, `pyproject.toml`, `README.md`, and 4-week roadmap (`sasi` branch).
- **Day 2**: Create `src/cognistream` package structure and core domain models (`TelemetryEvent`, `EventType`, `DeveloperSession`).
- **Day 3**: Add configuration management and validation rules for incoming telemetry events.
- **Day 4**: Build JSON/JSONL telemetry event loader and schema validator.
- **Day 5**: Implement synthetic developer session generator for realistic testing and demos.
- **Day 6**: Add SQLite persistence layer (`SessionRepository`) for storing sessions and raw events.
- **Day 7**: Write Week 1 unit tests for models, validation, and storage; update README usage notes.

## Week 2: Cognitive Load & Flow State Analytics Engine
- **Day 8**: Implement context-switch detector (rapid file/branch/task switching penalties).
- **Day 9**: Implement focus-block detector (sustained uninterrupted coding intervals).
- **Day 10**: Build cognitive load scoring formula (weighted factors: switch rate, error loops, session length).
- **Day 11**: Build flow state classifier (`DEEP_FLOW`, `SHALLOW_WORK`, `FRAGMENTED`, `RECOVERY`).
- **Day 12**: Add rolling window aggregator (hourly and daily cognitive load trends).
- **Day 13**: Implement interruption recovery time calculator.
- **Day 14**: Write Week 2 unit tests covering edge cases in scoring and flow classification.

## Week 3: API Layer & Reporting Services
- **Day 15**: Set up FastAPI application skeleton and health-check endpoint.
- **Day 16**: Add `/sessions` endpoints (create session, ingest batch events).
- **Day 17**: Add `/analytics/flow` and `/analytics/cognitive-load` query endpoints.
- **Day 18**: Add `/analytics/summary` endpoint for daily/weekly developer digests.
- **Day 19**: Implement CSV and JSON report exporters.
- **Day 20**: Add request/response Pydantic schemas and error handling middleware.
- **Day 21**: Write API integration tests using `TestClient`.

## Week 4: Dashboard, CLI, Containerization & Polish
- **Day 22**: Build CLI tool (`cognistream-cli`) to analyze local session logs and print terminal summaries.
- **Day 23**: Create frontend/dashboard HTML+JS prototype consuming `/analytics/summary` and `/analytics/flow`.
- **Day 24**: Add cognitive load heatmap and flow-timeline chart visualizations.
- **Day 25**: Add recommendations engine (e.g., break reminders, batching context switches).
- **Day 26**: Add `Dockerfile` and `docker-compose.yml` for reproducible deployment.
- **Day 27**: Performance benchmarking on large synthetic event streams (10k+ events).
- **Day 28**: Final documentation pass, architecture diagram in README, and `v1.0.0` release tag.
