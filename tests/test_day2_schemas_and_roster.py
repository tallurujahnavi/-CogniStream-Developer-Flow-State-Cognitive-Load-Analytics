"""Day 2 verification tests for shared event schemas and developer roster."""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cognistream.ingestion import (
    DeveloperProfile,
    EventSource,
    GitHubEvent,
    JiraEvent,
    SlackCategory,
    SlackEvent,
    VSCodeActivityEvent,
    generate_daily_schedule,
    generate_developer_roster,
    get_team_developers,
    parse_event,
)


class TestEventSchemas(unittest.TestCase):
    def test_parse_event_handles_all_sources_and_normalizes_utc(self) -> None:
        ist_offset = timezone(timedelta(hours=5, minutes=30))
        local_ts = datetime(2026, 12, 14, 15, 0, 0, tzinfo=ist_offset)
        expected_utc = datetime(2026, 12, 14, 9, 30, 0, tzinfo=timezone.utc)

        payloads = [
            {
                "event_id": "gh-1001",
                "source": "github",
                "team_id": "team-a",
                "developer_id": "dev-001",
                "event_ts": local_ts.isoformat(),
                "event_type": "commit",
                "repo": "cognistream/core",
                "branch": "main",
                "lines_added": 42,
                "lines_deleted": 7,
            },
            {
                "event_id": "jira-2001",
                "source": "jira",
                "team_id": "team-b",
                "developer_id": "dev-005",
                "event_ts": "2026-12-14T09:30:00",
                "event_type": "issue_transition",
                "issue_key": "COG-104",
                "from_status": "To Do",
                "to_status": "In Progress",
                "story_points": 3,
            },
            {
                "event_id": "slk-3001",
                "source": "slack",
                "team_id": "team-a",
                "developer_id": "dev-001",
                "event_ts": expected_utc.isoformat(),
                "category": "cicd_bot_alert",
                "channel": "#deploy-alerts",
                "sender_id": "B_CICD",
                "is_bot": True,
                "interrupts_focus": True,
                "message_summary": "Build #412 failed on staging",
            },
            {
                "event_id": "ide-4001",
                "source": "vscode_activity",
                "team_id": "team-c",
                "developer_id": "dev-008",
                "event_ts": expected_utc.isoformat(),
                "workspace": "cognistream-ui",
                "language": "typescript",
                "active_file": "src/App.tsx",
                "duration_seconds": 300,
                "keystrokes": 180,
                "is_focused": True,
            },
        ]

        parsed = [parse_event(p) for p in payloads]
        self.assertIsInstance(parsed[0], GitHubEvent)
        self.assertIsInstance(parsed[1], JiraEvent)
        self.assertIsInstance(parsed[2], SlackEvent)
        self.assertIsInstance(parsed[3], VSCodeActivityEvent)
        self.assertEqual(parsed[0].event_ts, expected_utc)
        self.assertEqual(parsed[1].event_ts, expected_utc)
        self.assertEqual(parsed[2].category, SlackCategory.CICD_BOT_ALERT)
        self.assertEqual(parsed[3].source, EventSource.VSCODE_ACTIVITY)

    def test_schema_validation_rejects_invalid_bounds(self) -> None:
        with self.assertRaises(ValidationError):
            DeveloperProfile(
                developer_id="dev-099",
                name="Invalid Window",
                team_id="team-a",
                role="Engineer",
                deep_work_start_hour=14,
                deep_work_end_hour=12,
                github_handle="invalid-window",
                slack_user_id="U0099",
            )

        with self.assertRaises(ValidationError):
            VSCodeActivityEvent(
                event_id="ide-bad",
                team_id="team-a",
                developer_id="dev-001",
                event_ts=datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc),
                workspace="core",
                language="python",
                active_file="main.py",
                duration_seconds=0,
            )


class TestDeveloperRoster(unittest.TestCase):
    def test_roster_generation_is_deterministic_and_covers_three_teams(self) -> None:
        roster_one = generate_developer_roster(seed=42)
        roster_two = generate_developer_roster(seed=42)
        self.assertEqual(roster_one, roster_two)
        self.assertEqual(len(roster_one), 10)

        dev_ids = {dev.developer_id for dev in roster_one}
        self.assertEqual(len(dev_ids), 10)

        self.assertEqual(len(get_team_developers("team-a", roster_one)), 4)
        self.assertEqual(len(get_team_developers("team-b", roster_one)), 3)
        self.assertEqual(len(get_team_developers("team-c", roster_one)), 3)

    def test_daily_schedule_weekday_vs_weekend(self) -> None:
        monday = date(2026, 12, 14)
        saturday = date(2026, 12, 19)

        windows = generate_daily_schedule(monday, seed=42)
        self.assertEqual(len(windows), 10)
        for window in windows:
            self.assertLess(window.shift_start_utc, window.shift_end_utc)
            self.assertLess(window.deep_work_start_utc, window.deep_work_end_utc)
            self.assertEqual(window.deep_work_start_utc.tzinfo, timezone.utc)

        team_a_intensity = next(
            w.cicd_alert_intensity for w in windows if w.developer.team_id == "team-a"
        )
        team_c_intensity = next(
            w.cicd_alert_intensity for w in windows if w.developer.team_id == "team-c"
        )
        self.assertGreater(team_a_intensity, team_c_intensity)

        self.assertEqual(generate_daily_schedule(saturday, seed=42), [])
        self.assertEqual(
            len(generate_daily_schedule(saturday, seed=42, include_weekends=True)),
            10,
        )


if __name__ == "__main__":
    unittest.main()
