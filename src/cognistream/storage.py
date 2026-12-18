"""SQLite persistence layer for CogniStream developer sessions and events."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from cognistream.ingestion import parse_timestamp
from cognistream.models import DeveloperSession, EventType, TelemetryEvent

_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    developer_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    project_name TEXT NOT NULL DEFAULT '',
    branch_name TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS telemetry_events (
    event_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    event_type TEXT NOT NULL,
    file_path TEXT,
    duration_seconds REAL NOT NULL DEFAULT 0.0,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (session_id) REFERENCES sessions (session_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_events_session_ts
    ON telemetry_events (session_id, timestamp);
"""


class SessionRepository:
    """SQLite-backed repository for storing and querying DeveloperSession records."""

    def __init__(self, db_path: str | Path = "cognistream.db") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA_SQL)
        self._conn.commit()

    def __enter__(self) -> SessionRepository:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        self._conn.close()

    def save_session(self, session: DeveloperSession) -> None:
        """Insert or update a session and all of its telemetry events atomically."""
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO sessions (
                    session_id, developer_id, started_at, ended_at, project_name, branch_name
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    developer_id = excluded.developer_id,
                    started_at = excluded.started_at,
                    ended_at = excluded.ended_at,
                    project_name = excluded.project_name,
                    branch_name = excluded.branch_name
                """,
                (
                    session.session_id,
                    session.developer_id,
                    session.started_at.isoformat(),
                    session.ended_at.isoformat() if session.ended_at else None,
                    session.project_name,
                    session.branch_name,
                ),
            )
            self._conn.execute(
                "DELETE FROM telemetry_events WHERE session_id = ?",
                (session.session_id,),
            )
            self._conn.executemany(
                """
                INSERT INTO telemetry_events (
                    event_id, session_id, timestamp, event_type,
                    file_path, duration_seconds, metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        evt.event_id,
                        evt.session_id,
                        evt.timestamp.isoformat(),
                        evt.event_type.value,
                        evt.file_path,
                        evt.duration_seconds,
                        json.dumps(evt.metadata),
                    )
                    for evt in session.events
                ],
            )

    def append_event(self, event: TelemetryEvent) -> None:
        """Insert a single telemetry event for an existing session."""
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO telemetry_events (
                    event_id, session_id, timestamp, event_type,
                    file_path, duration_seconds, metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.session_id,
                    event.timestamp.isoformat(),
                    event.event_type.value,
                    event.file_path,
                    event.duration_seconds,
                    json.dumps(event.metadata),
                ),
            )

    def get_session(self, session_id: str) -> Optional[DeveloperSession]:
        """Fetch a session and its chronologically ordered events by session_id."""
        row = self._conn.execute(
            "SELECT * FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if row is None:
            return None
        return self._hydrate_session(row)

    def list_sessions(
        self,
        developer_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[DeveloperSession]:
        """List stored sessions ordered by most recent started_at first."""
        if limit <= 0:
            raise ValueError("limit must be positive")
        if developer_id is not None:
            rows = self._conn.execute(
                """
                SELECT * FROM sessions
                WHERE developer_id = ?
                ORDER BY started_at DESC
                LIMIT ?
                """,
                (developer_id, limit),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM sessions ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._hydrate_session(row) for row in rows]

    def delete_session(self, session_id: str) -> bool:
        """Delete a session and its associated events. Returns True if deleted."""
        with self._conn:
            cursor = self._conn.execute(
                "DELETE FROM sessions WHERE session_id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0

    def count_sessions(self) -> int:
        """Return total number of stored sessions."""
        row = self._conn.execute("SELECT COUNT(*) AS cnt FROM sessions").fetchone()
        return int(row["cnt"])

    def count_events(self, session_id: Optional[str] = None) -> int:
        """Return total number of stored events, optionally filtered by session_id."""
        if session_id is not None:
            row = self._conn.execute(
                "SELECT COUNT(*) AS cnt FROM telemetry_events WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        else:
            row = self._conn.execute("SELECT COUNT(*) AS cnt FROM telemetry_events").fetchone()
        return int(row["cnt"])

    def _hydrate_session(self, row: sqlite3.Row) -> DeveloperSession:
        event_rows = self._conn.execute(
            """
            SELECT * FROM telemetry_events
            WHERE session_id = ?
            ORDER BY timestamp ASC
            """,
            (row["session_id"],),
        ).fetchall()
        events = [
            TelemetryEvent(
                event_id=evt["event_id"],
                session_id=evt["session_id"],
                timestamp=parse_timestamp(evt["timestamp"]),
                event_type=EventType(evt["event_type"]),
                file_path=evt["file_path"],
                duration_seconds=float(evt["duration_seconds"]),
                metadata=json.loads(evt["metadata_json"]),
            )
            for evt in event_rows
        ]
        ended_at = parse_timestamp(row["ended_at"]) if row["ended_at"] else None
        return DeveloperSession(
            session_id=row["session_id"],
            developer_id=row["developer_id"],
            started_at=parse_timestamp(row["started_at"]),
            ended_at=ended_at,
            events=events,
            project_name=row["project_name"],
            branch_name=row["branch_name"],
        )
