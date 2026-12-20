-- CogniStream ClickHouse OLAP Schema (v0.1.0)
-- Optimized for time-series developer telemetry, IDE sessions, and flow-state analytics.

CREATE DATABASE IF NOT EXISTS cognistream;

CREATE TABLE IF NOT EXISTS cognistream.raw_events
(
    event_id String,
    source LowCardinality(String),
    team_id LowCardinality(String),
    developer_id String,
    event_ts DateTime64(3, 'UTC'),
    event_type LowCardinality(String),
    payload_json String,
    ingested_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYYYYMM(event_ts)
ORDER BY (team_id, developer_id, event_ts, event_id);

CREATE TABLE IF NOT EXISTS cognistream.ide_sessions
(
    session_id String,
    team_id LowCardinality(String),
    developer_id String,
    event_ts DateTime64(3, 'UTC'),
    session_end_ts DateTime64(3, 'UTC'),
    duration_minutes Float32,
    workspace LowCardinality(String),
    language LowCardinality(String),
    keystrokes UInt32,
    is_deep_work UInt8
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(event_ts)
ORDER BY (team_id, developer_id, event_ts, session_id);

CREATE TABLE IF NOT EXISTS cognistream.interruptions
(
    interruption_id String,
    source LowCardinality(String),
    category LowCardinality(String),
    team_id LowCardinality(String),
    developer_id String,
    event_ts DateTime64(3, 'UTC'),
    channel LowCardinality(String),
    sender_id String,
    is_bot UInt8,
    in_deep_work_window UInt8,
    recovery_penalty_minutes Float32,
    summary String
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(event_ts)
ORDER BY (team_id, developer_id, event_ts, interruption_id);

CREATE TABLE IF NOT EXISTS cognistream.flow_blocks
(
    block_id String,
    team_id LowCardinality(String),
    developer_id String,
    event_ts DateTime64(3, 'UTC'),
    block_end_ts DateTime64(3, 'UTC'),
    duration_minutes Float32,
    is_uninterrupted_flow UInt8,
    interrupted_by_event_id Nullable(String),
    interruption_category LowCardinality(Nullable(String)),
    lost_flow_minutes Float32,
    recovery_penalty_minutes Float32
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(event_ts)
ORDER BY (team_id, developer_id, event_ts, block_id);
