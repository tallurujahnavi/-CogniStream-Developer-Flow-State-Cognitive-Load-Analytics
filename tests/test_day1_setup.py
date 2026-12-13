"""Day 1 foundation verification tests for CogniStream."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream import __version__
from cognistream.config import get_settings


class TestDay1Foundation(unittest.TestCase):
    def test_version_and_default_settings(self) -> None:
        self.assertEqual(__version__, "0.1.0")
        settings = get_settings()
        self.assertEqual(settings.clickhouse_database, "cognistream")
        self.assertEqual(settings.flow_min_minutes, 90)
        self.assertEqual(settings.interruption_window_minutes, 15)
        self.assertEqual(settings.raw_data_dir, Path("data") / "raw")
        self.assertEqual(settings.processed_data_dir, Path("data") / "processed")

    def test_required_project_directories_and_docs_exist(self) -> None:
        expected_paths = [
            ROOT / "README.md",
            ROOT / "ROADMAP.md",
            ROOT / "pyproject.toml",
            ROOT / "requirements.txt",
            ROOT / ".gitignore",
            ROOT / ".env.example",
            ROOT / "airflow" / "dags",
            ROOT / "docs",
            ROOT / "frontend",
            ROOT / "src" / "cognistream" / "ingestion",
            ROOT / "src" / "cognistream" / "processing",
            ROOT / "src" / "cognistream" / "warehouse",
            ROOT / "src" / "cognistream" / "api",
        ]
        for path in expected_paths:
            self.assertTrue(path.exists(), f"Expected path missing: {path}")

    def test_roadmap_covers_all_28_days(self) -> None:
        roadmap_text = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
        for day in range(1, 29):
            self.assertIn(f"**Day {day}**", roadmap_text)


if __name__ == "__main__":
    unittest.main()
