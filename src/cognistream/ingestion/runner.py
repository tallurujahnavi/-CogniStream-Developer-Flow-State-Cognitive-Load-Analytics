"""Orchestration-ready daily ingestion runner and manifest writer."""

from datetime import date, datetime, timezone
import json
from pathlib import Path
from typing import Any, Callable, Sequence

from cognistream.config import get_settings
from cognistream.ingestion.github_extractor import write_github_payload
from cognistream.ingestion.jira_extractor import write_jira_payload
from cognistream.ingestion.schemas import EventSource
from cognistream.ingestion.slack_extractor import write_slack_payload
from cognistream.ingestion.vscode_extractor import write_vscode_payload

_SOURCE_WRITERS: dict[EventSource, Callable[..., Path]] = {
    EventSource.GITHUB: write_github_payload,
    EventSource.JIRA: write_jira_payload,
    EventSource.SLACK: write_slack_payload,
    EventSource.VSCODE_ACTIVITY: write_vscode_payload,
}


def run_source_extraction(
    source: EventSource | str,
    target_date: date,
    output_dir: Path | None = None,
    seed: int = 42,
) -> dict[str, Any]:
    """Execute a single source extractor and return execution metadata."""
    resolved_source = EventSource(source)
    writer = _SOURCE_WRITERS[resolved_source]
    output_path = writer(target_date=target_date, output_dir=output_dir, seed=seed)

    envelope = json.loads(output_path.read_text(encoding="utf-8"))
    return {
        "source": resolved_source.value,
        "extract_date": target_date.isoformat(),
        "output_path": str(output_path),
        "record_count": int(envelope["record_count"]),
    }


def write_ingestion_manifest(
    target_date: date,
    task_results: Sequence[dict[str, Any]],
    output_dir: Path | None = None,
) -> Path:
    """Persist a daily ingestion manifest summarizing all source extractions."""
    base_dir = output_dir if output_dir is not None else get_settings().raw_data_dir
    manifest_path = (
        base_dir / "_manifests" / f"dt={target_date.isoformat()}" / "ingestion_manifest.json"
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    sorted_results = sorted(task_results, key=lambda item: str(item["source"]))
    manifest = {
        "extract_date": target_date.isoformat(),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_records": sum(int(item["record_count"]) for item in sorted_results),
        "sources": list(sorted_results),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path


def run_daily_ingestion(
    target_date: date,
    output_dir: Path | None = None,
    seed: int = 42,
    sources: Sequence[EventSource | str] | None = None,
) -> dict[str, Any]:
    """Run all configured developer telemetry extractors and write the daily manifest."""
    active_sources = (
        [EventSource(src) for src in sources]
        if sources is not None
        else list(EventSource)
    )
    results = [
        run_source_extraction(
            source=src,
            target_date=target_date,
            output_dir=output_dir,
            seed=seed,
        )
        for src in active_sources
    ]
    manifest_path = write_ingestion_manifest(
        target_date=target_date,
        task_results=results,
        output_dir=output_dir,
    )
    return {
        "extract_date": target_date.isoformat(),
        "manifest_path": str(manifest_path),
        "total_records": sum(item["record_count"] for item in results),
        "sources": results,
    }
