"""Central runtime configuration for CogniStream."""

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded from environment variables."""

    clickhouse_host: str = os.getenv("CLICKHOUSE_HOST", "localhost")
    clickhouse_port: int = int(os.getenv("CLICKHOUSE_PORT", "8123"))
    clickhouse_user: str = os.getenv("CLICKHOUSE_USER", "default")
    clickhouse_password: str = os.getenv("CLICKHOUSE_PASSWORD", "")
    clickhouse_database: str = os.getenv("CLICKHOUSE_DATABASE", "cognistream")

    data_dir: Path = Path(os.getenv("COGNISTREAM_DATA_DIR", "data"))
    seed: int = int(os.getenv("COGNISTREAM_SEED", "42"))
    flow_min_minutes: int = int(os.getenv("COGNISTREAM_FLOW_MIN_MINUTES", "90"))
    interruption_window_minutes: int = int(
        os.getenv("COGNISTREAM_INTERRUPTION_WINDOW_MINUTES", "15")
    )

    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "8000"))

    @property
    def raw_data_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_data_dir(self) -> Path:
        return self.data_dir / "processed"


def get_settings() -> Settings:
    """Return a fresh Settings instance reflecting current environment variables."""
    return Settings()
