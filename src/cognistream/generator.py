"""Synthetic developer session generator for testing and demos."""

from __future__ import annotations

import json
import random
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from cognistream.models import DeveloperSession, EventType, TelemetryEvent

_SAMPLE_FILES = (
    "src/cognistream/models.py",
    "src/cognistream/config.py",
    "src/cognistream/validation.py",
    "src/cognistream/ingestion.py",
    "src/cognistream/scoring.py",
    "tests/test_models.py",
    "README.md",
)


class SessionProfile(str, Enum):
    """Behavioral profiles for synthetic developer sessions."""

    DEEP_FLOW = "deep_flow"
    FRAGMENTED = "fragmented"
    DEBUGGING_LOOP = "debugging_loop"
    BALANCED = "balanced"


def _step_for_profile(
    profile: SessionProfile,
    rng: random.Random,
    current_file: str,
) -> tuple[EventType, str, float, int]:
    """Return (event_type, next_file, duration_seconds, gap_seconds) for a profile."""
    if profile == SessionProfile.DEEP_FLOW:
        roll = rng.random()
        if roll < 0.72:
            return EventType.FILE_EDIT, current_file, rng.uniform(120, 420), rng.randint(15, 60)
        if roll < 0.88:
            return EventType.TERMINAL_RUN, current_file, rng.uniform(15, 45), rng.randint(10, 30)
        if roll < 0.96:
            return EventType.TEST_PASS, current_file, rng.uniform(10, 30), rng.randint(10, 25)
        next_file = rng.choice(_SAMPLE_FILES[:3])
        return EventType.FILE_SWITCH, next_file, rng.uniform(5, 15), rng.randint(5, 20)

    if profile == SessionProfile.FRAGMENTED:
        roll = rng.random()
        if roll < 0.45:
            next_file = rng.choice(_SAMPLE_FILES)
            return EventType.FILE_SWITCH, next_file, rng.uniform(5, 20), rng.randint(5, 20)
        if roll < 0.70:
            return EventType.FILE_EDIT, current_file, rng.uniform(20, 75), rng.randint(15, 45)
        if roll < 0.85:
            return EventType.IDLE_START, current_file, rng.uniform(180, 420), rng.randint(180, 420)
        return EventType.PR_REVIEW, current_file, rng.uniform(60, 180), rng.randint(20, 60)

    if profile == SessionProfile.DEBUGGING_LOOP:
        roll = rng.random()
        if roll < 0.30:
            return EventType.TEST_FAIL, current_file, rng.uniform(15, 45), rng.randint(10, 30)
        if roll < 0.50:
            return EventType.DEBUG_START, current_file, rng.uniform(90, 240), rng.randint(20, 60)
        if roll < 0.75:
            return EventType.FILE_EDIT, current_file, rng.uniform(45, 150), rng.randint(15, 45)
        if roll < 0.90:
            return EventType.BUILD_FAIL, current_file, rng.uniform(10, 30), rng.randint(10, 25)
        return EventType.TEST_PASS, current_file, rng.uniform(10, 25), rng.randint(10, 20)

    # BALANCED
    roll = rng.random()
    if roll < 0.45:
        return EventType.FILE_EDIT, current_file, rng.uniform(60, 210), rng.randint(15, 45)
    if roll < 0.65:
        next_file = rng.choice(_SAMPLE_FILES)
        return EventType.FILE_SWITCH, next_file, rng.uniform(5, 20), rng.randint(10, 30)
    if roll < 0.80:
        return EventType.TERMINAL_RUN, current_file, rng.uniform(10, 40), rng.randint(10, 30)
    if roll < 0.92:
        return EventType.TEST_PASS, current_file, rng.uniform(10, 30), rng.randint(10, 30)
    return EventType.TEST_FAIL, current_file, rng.uniform(10, 30), rng.randint(10, 30)


def generate_synthetic_session(
    session_id: str | None = None,
    developer_id: str = "dev-001",
    profile: SessionProfile | str = SessionProfile.BALANCED,
    started_at: datetime | None = None,
    duration_minutes: int = 90,
    project_name: str = "cognistream-demo",
    branch_name: str = "sasi",
    seed: int | None = None,
) -> DeveloperSession:
    """Generate a synthetic DeveloperSession following a target behavioral profile."""
    if duration_minutes <= 0:
        raise ValueError("duration_minutes must be positive")

    resolved_profile = (
        profile if isinstance(profile, SessionProfile) else SessionProfile(str(profile))
    )
    rng = random.Random(seed)
    start = started_at or datetime.now(timezone.utc)
    end_limit = start + timedelta(minutes=duration_minutes)
    sid = session_id or f"sess-{rng.randint(10000, 99999)}"

    current_file = rng.choice(_SAMPLE_FILES[:4])
    cursor = start
    events: list[TelemetryEvent] = [
        TelemetryEvent(
            event_id=f"{sid}-evt-0001",
            session_id=sid,
            timestamp=cursor,
            event_type=EventType.FILE_OPEN,
            file_path=current_file,
            duration_seconds=5.0,
            metadata={"profile": resolved_profile.value},
        )
    ]

    index = 2
    while True:
        event_type, next_file, dur_seconds, gap_seconds = _step_for_profile(
            resolved_profile, rng, current_file
        )
        cursor = cursor + timedelta(seconds=gap_seconds)
        if cursor >= end_limit:
            break
        current_file = next_file
        events.append(
            TelemetryEvent(
                event_id=f"{sid}-evt-{index:04d}",
                session_id=sid,
                timestamp=cursor,
                event_type=event_type,
                file_path=current_file,
                duration_seconds=round(dur_seconds, 2),
                metadata={"profile": resolved_profile.value},
            )
        )
        index += 1

    return DeveloperSession(
        session_id=sid,
        developer_id=developer_id,
        started_at=start,
        ended_at=end_limit,
        events=events,
        project_name=project_name,
        branch_name=branch_name,
    )


def generate_synthetic_sessions(
    count: int = 5,
    developer_id: str = "dev-001",
    seed: int | None = None,
) -> list[DeveloperSession]:
    """Generate multiple synthetic sessions across behavioral profiles."""
    if count <= 0:
        raise ValueError("count must be positive")

    rng = random.Random(seed)
    profiles = list(SessionProfile)
    base_start = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
    sessions: list[DeveloperSession] = []

    for idx in range(count):
        profile = profiles[idx % len(profiles)]
        session_start = base_start + timedelta(days=idx)
        sessions.append(
            generate_synthetic_session(
                session_id=f"sess-{idx + 1:03d}",
                developer_id=developer_id,
                profile=profile,
                started_at=session_start,
                duration_minutes=rng.choice((60, 90, 120)),
                seed=rng.randint(1, 1_000_000),
            )
        )

    return sessions


def session_to_dict(session: DeveloperSession) -> dict[str, Any]:
    """Serialize a DeveloperSession and its events into a JSON-compatible dict."""
    return {
        "session_id": session.session_id,
        "developer_id": session.developer_id,
        "started_at": session.started_at.isoformat(),
        "ended_at": session.ended_at.isoformat() if session.ended_at else None,
        "project_name": session.project_name,
        "branch_name": session.branch_name,
        "events": [
            {
                "event_id": evt.event_id,
                "session_id": evt.session_id,
                "timestamp": evt.timestamp.isoformat(),
                "event_type": evt.event_type.value,
                "file_path": evt.file_path,
                "duration_seconds": evt.duration_seconds,
                "metadata": evt.metadata,
            }
            for evt in session.events
        ],
    }


def write_sessions_jsonl(sessions: Iterable[DeveloperSession], path: str | Path) -> Path:
    """Write all events from the given sessions into a JSONL file."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        for session in sessions:
            for evt in session.events:
                record = {
                    "event_id": evt.event_id,
                    "session_id": evt.session_id,
                    "timestamp": evt.timestamp.isoformat(),
                    "event_type": evt.event_type.value,
                    "file_path": evt.file_path,
                    "duration_seconds": evt.duration_seconds,
                    "metadata": evt.metadata,
                }
                handle.write(json.dumps(record) + "\n")
    return out_path
