"""Configuration management for CogniStream."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class CogniStreamConfig:
    """Runtime configuration and scoring thresholds for CogniStream."""

    context_switch_window_seconds: int = 120
    min_focus_block_minutes: float = 20.0
    idle_threshold_seconds: int = 300
    max_event_duration_seconds: float = 28800.0
    switch_weight: float = 0.40
    error_loop_weight: float = 0.35
    duration_weight: float = 0.25
    db_path: str = "cognistream.db"

    def __post_init__(self) -> None:
        if self.context_switch_window_seconds <= 0:
            raise ValueError("context_switch_window_seconds must be positive")
        if self.min_focus_block_minutes <= 0:
            raise ValueError("min_focus_block_minutes must be positive")
        if self.idle_threshold_seconds <= 0:
            raise ValueError("idle_threshold_seconds must be positive")
        if self.max_event_duration_seconds <= 0:
            raise ValueError("max_event_duration_seconds must be positive")
        weights = (self.switch_weight, self.error_loop_weight, self.duration_weight)
        if any(w < 0 for w in weights):
            raise ValueError("scoring weights cannot be negative")
        if abs(sum(weights) - 1.0) > 1e-6:
            raise ValueError("scoring weights must sum to 1.0")
        if not self.db_path.strip():
            raise ValueError("db_path must be a non-empty string")

    @classmethod
    def from_env(cls) -> CogniStreamConfig:
        """Build configuration from COGNISTREAM_* environment variables."""
        return cls(
            context_switch_window_seconds=int(
                os.getenv("COGNISTREAM_CONTEXT_SWITCH_WINDOW_SECONDS", "120")
            ),
            min_focus_block_minutes=float(
                os.getenv("COGNISTREAM_MIN_FOCUS_BLOCK_MINUTES", "20.0")
            ),
            idle_threshold_seconds=int(
                os.getenv("COGNISTREAM_IDLE_THRESHOLD_SECONDS", "300")
            ),
            max_event_duration_seconds=float(
                os.getenv("COGNISTREAM_MAX_EVENT_DURATION_SECONDS", "28800.0")
            ),
            switch_weight=float(os.getenv("COGNISTREAM_SWITCH_WEIGHT", "0.40")),
            error_loop_weight=float(os.getenv("COGNISTREAM_ERROR_LOOP_WEIGHT", "0.35")),
            duration_weight=float(os.getenv("COGNISTREAM_DURATION_WEIGHT", "0.25")),
            db_path=os.getenv("COGNISTREAM_DB_PATH", "cognistream.db"),
        )
