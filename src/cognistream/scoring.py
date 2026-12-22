"""Cognitive load scoring engine for developer telemetry sessions."""

from __future__ import annotations

from dataclasses import dataclass

from cognistream.config import CogniStreamConfig
from cognistream.detectors import detect_context_switches
from cognistream.models import DeveloperSession, EventType

_ERROR_EVENT_TYPES = {
    EventType.TEST_FAIL,
    EventType.BUILD_FAIL,
    EventType.DEBUG_START,
}


@dataclass(frozen=True)
class CognitiveLoadBreakdown:
    """Weighted cognitive load score and component breakdown (0-100 scale)."""

    session_id: str
    switch_component: float
    error_loop_component: float
    duration_component: float
    cognitive_load_score: float
    load_level: str
    error_event_count: int
    error_loop_count: int


def _classify_load_level(score: float) -> str:
    if score < 30.0:
        return "low"
    if score < 60.0:
        return "moderate"
    if score < 80.0:
        return "high"
    return "critical"


def _count_error_loops(session: DeveloperSession) -> tuple[int, int]:
    """Return (total_error_events, consecutive_error_loop_count)."""
    ordered = sorted(session.events, key=lambda evt: evt.timestamp)
    error_events = 0
    error_loops = 0
    streak = 0

    for event in ordered:
        if event.event_type in _ERROR_EVENT_TYPES:
            error_events += 1
            streak += 1
            if streak == 2:
                error_loops += 1
        elif event.event_type == EventType.TEST_PASS:
            streak = 0

    return error_events, error_loops


def score_cognitive_load(
    session: DeveloperSession,
    config: CogniStreamConfig | None = None,
) -> CognitiveLoadBreakdown:
    """Compute a 0-100 cognitive load score from switch rate, error loops, and duration."""
    cfg = config or CogniStreamConfig()
    switch_summary = detect_context_switches(session, cfg)

    switch_component = round(
        min(100.0, (switch_summary.switch_rate_per_hour / 30.0) * 100.0),
        2,
    )

    error_events, error_loops = _count_error_loops(session)
    total_events = max(session.event_count, 1)
    error_ratio = error_events / total_events
    error_loop_component = round(
        min(100.0, (error_ratio * 120.0) + (error_loops * 12.0)),
        2,
    )

    duration_component = round(
        min(100.0, (session.duration_minutes / 240.0) * 100.0),
        2,
    )

    composite = round(
        (cfg.switch_weight * switch_component)
        + (cfg.error_loop_weight * error_loop_component)
        + (cfg.duration_weight * duration_component),
        2,
    )

    return CognitiveLoadBreakdown(
        session_id=session.session_id,
        switch_component=switch_component,
        error_loop_component=error_loop_component,
        duration_component=duration_component,
        cognitive_load_score=composite,
        load_level=_classify_load_level(composite),
        error_event_count=error_events,
        error_loop_count=error_loops,
    )
