"""ClickHouse schema registry and SQL DDL loader utilities."""

from pathlib import Path
import re

CORE_TABLES: tuple[str, ...] = (
    "raw_events",
    "ide_sessions",
    "interruptions",
    "flow_blocks",
)

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SCHEMA_PATH = _REPO_ROOT / "warehouse" / "sql" / "001_init_schema.sql"


def load_schema_sql(schema_path: Path | None = None) -> str:
    """Read the ClickHouse initialization SQL file."""
    target = schema_path if schema_path is not None else DEFAULT_SCHEMA_PATH
    return target.read_text(encoding="utf-8")


def split_sql_statements(sql_text: str) -> list[str]:
    """Strip SQL line comments and split DDL script into executable statements."""
    cleaned_lines = [
        line for line in sql_text.splitlines() if not line.lstrip().startswith("--")
    ]
    cleaned = "\n".join(cleaned_lines)
    return [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]


def build_schema_statements(
    database: str = "cognistream",
    schema_path: Path | None = None,
) -> list[str]:
    """Return ordered ClickHouse DDL statements targeting the given database."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", database):
        raise ValueError(f"Invalid ClickHouse database identifier: {database!r}")

    raw_sql = load_schema_sql(schema_path=schema_path)
    if database != "cognistream":
        raw_sql = re.sub(r"\bcognistream\b", database, raw_sql)
    return split_sql_statements(raw_sql)
