"""Day 6 verification tests for React + Vite + Tailwind + Tremor.js frontend scaffold."""

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend"


class TestDay6FrontendScaffold(unittest.TestCase):
    def test_package_json_includes_react_vite_tailwind_and_tremor(self) -> None:
        pkg_path = FRONTEND_DIR / "package.json"
        self.assertTrue(pkg_path.exists())
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))

        deps = pkg.get("dependencies", {})
        dev_deps = pkg.get("devDependencies", {})
        self.assertIn("@tremor/react", deps)
        self.assertIn("react", deps)
        self.assertIn("react-dom", deps)
        self.assertIn("vite", dev_deps)
        self.assertIn("tailwindcss", dev_deps)
        self.assertIn("typescript", dev_deps)
        self.assertIn("build", pkg.get("scripts", {}))

    def test_frontend_layout_files_exist(self) -> None:
        expected_files = [
            FRONTEND_DIR / "index.html",
            FRONTEND_DIR / "tailwind.config.js",
            FRONTEND_DIR / "tsconfig.json",
            FRONTEND_DIR / "vite.config.ts",
            FRONTEND_DIR / "src" / "App.tsx",
            FRONTEND_DIR / "src" / "main.tsx",
            FRONTEND_DIR / "src" / "index.css",
            FRONTEND_DIR / "src" / "types" / "telemetry.ts",
            FRONTEND_DIR / "src" / "components" / "Sidebar.tsx",
            FRONTEND_DIR / "src" / "components" / "Header.tsx",
            FRONTEND_DIR / "src" / "components" / "PlaceholderGrid.tsx",
        ]
        for path in expected_files:
            self.assertTrue(path.exists(), f"Missing frontend file: {path}")


if __name__ == "__main__":
    unittest.main()
