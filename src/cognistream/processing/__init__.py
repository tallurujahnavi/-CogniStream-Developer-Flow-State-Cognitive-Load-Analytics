"""Polars ETL cleaning and flow-state analytics engine."""

from cognistream.processing.normalizer import (
    GITHUB_SCHEMA,
    JIRA_SCHEMA,
    deduplicate_and_sort,
    load_raw_envelope,
    normalize_github_payload,
    normalize_github_records,
    normalize_jira_payload,
    normalize_jira_records,
    parse_utc_timestamp,
    to_arrow_table,
    write_processed_parquet,
)

__all__ = [
    "GITHUB_SCHEMA",
    "JIRA_SCHEMA",
    "deduplicate_and_sort",
    "load_raw_envelope",
    "normalize_github_payload",
    "normalize_github_records",
    "normalize_jira_payload",
    "normalize_jira_records",
    "parse_utc_timestamp",
    "to_arrow_table",
    "write_processed_parquet",
]
