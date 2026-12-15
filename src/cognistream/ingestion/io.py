"""Shared raw payload persistence and sampling helpers for API extractors."""

from datetime import datetime, timedelta
import json
from pathlib import Path
import random
from typing import Any, Sequence

from cognistream.config import get_settings
from cognistream.ingestion.schemas import BaseTelemetryEvent, EventSource


def sample_timestamp_in_window(
    rng: random.Random,
    start_utc: datetime,
    end_utc: datetime,
) -> datetime:
    """Return a deterministic UTC timestamp within [start_utc, end_utc]."""
    total_seconds = max(1, int((end_utc - start_utc).total_seconds()))
    offset_seconds = rng.randint(0, total_seconds)
    return start_utc + timedelta(seconds=offset_seconds)


def write_raw_payload(
    source: EventSource,
    extract_date: str,
    events: Sequence[BaseTelemetryEvent],
    output_dir: Path | None = None,
    extra_metadata: dict[str, Any] | None = None,
) -> Path:
    """Serialize extracted events into a dated raw JSON envelope."""
    base_dir = output_dir if output_dir is not None else get_settings().raw_data_dir
    target_path = base_dir / source.value / f"dt={extract_date}" / "events.json"
    target_path.parent.mkdir(parents=True, exist_ok=True)

    payload: dict[str, Any] = {
        "source": source.value,
        "extract_date": extract_date,
        "record_count": len(events),
        "events": [event.model_dump(mode="json") for event in events],
    }
    if extra_metadata:
        payload.update(extra_metadata)

    target_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target_path
