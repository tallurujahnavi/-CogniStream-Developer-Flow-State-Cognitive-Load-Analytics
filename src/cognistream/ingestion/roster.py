"""Deterministic mock developer roster and daily schedule generator."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import random
from typing import Sequence

from cognistream.ingestion.schemas import DeveloperProfile


@dataclass(frozen=True)
class TeamSpec:
    """Team configuration used to generate a balanced mock engineering org."""

    team_id: str
    focus_label: str
    default_start_hour: int
    default_end_hour: int
    members: tuple[tuple[str, str], ...]


_TEAM_SPECS: tuple[TeamSpec, ...] = (
    TeamSpec(
        team_id="team-a",
        focus_label="Core Platform",
        default_start_hour=9,
        default_end_hour=13,
        members=(
            ("Aarav Nair", "Staff Backend Engineer"),
            ("Maya Lin", "Platform Engineer"),
            ("Liam Patel", "Distributed Systems Engineer"),
            ("Sofia Alvarez", "Site Reliability Engineer"),
        ),
    ),
    TeamSpec(
        team_id="team-b",
        focus_label="Data & ML Pipelines",
        default_start_hour=10,
        default_end_hour=14,
        members=(
            ("Noah Kim", "Senior Data Engineer"),
            ("Priya Rao", "Analytics Engineer"),
            ("Ethan Brooks", "ML Infrastructure Engineer"),
        ),
    ),
    TeamSpec(
        team_id="team-c",
        focus_label="Developer Experience",
        default_start_hour=13,
        default_end_hour=17,
        members=(
            ("Elena Rossi", "Frontend Tech Lead"),
            ("Zane Carter", "Product Engineer"),
            ("Hana Sato", "Design Systems Engineer"),
        ),
    ),
)


@dataclass(frozen=True)
class WorkWindow:
    """Scheduled daily work and peak deep-work window for a developer."""

    work_date: date
    developer: DeveloperProfile
    shift_start_utc: datetime
    shift_end_utc: datetime
    deep_work_start_utc: datetime
    deep_work_end_utc: datetime
    cicd_alert_intensity: float


def _slugify_handle(name: str) -> str:
    return name.lower().replace(" ", "-")


def generate_developer_roster(seed: int = 42) -> list[DeveloperProfile]:
    """Generate a deterministic roster of developers across Team A, Team B, and Team C."""
    rng = random.Random(seed)
    roster: list[DeveloperProfile] = []
    member_index = 1

    for spec in _TEAM_SPECS:
        for full_name, role in spec.members:
            hour_offset = rng.choice((0, 0, 1))
            start_hour = spec.default_start_hour + hour_offset
            end_hour = min(22, spec.default_end_hour + hour_offset)
            handle = _slugify_handle(full_name)

            roster.append(
                DeveloperProfile(
                    developer_id=f"dev-{member_index:03d}",
                    name=full_name,
                    team_id=spec.team_id,
                    role=role,
                    timezone_name="UTC",
                    deep_work_start_hour=start_hour,
                    deep_work_end_hour=end_hour,
                    github_handle=handle,
                    slack_user_id=f"U{member_index:04d}",
                )
            )
            member_index += 1

    return roster


def get_team_developers(
    team_id: str,
    roster: Sequence[DeveloperProfile] | None = None,
) -> list[DeveloperProfile]:
    """Filter the developer roster to members belonging to a given team."""
    source_roster = list(roster) if roster is not None else generate_developer_roster()
    return [dev for dev in source_roster if dev.team_id == team_id]


# Team A experiences elevated CI/CD Slack alert frequency by design to model
# the 40% Context-Switching Tax case study.
_TEAM_ALERT_INTENSITY: dict[str, float] = {
    "team-a": 0.85,
    "team-b": 0.45,
    "team-c": 0.25,
}


def generate_daily_schedule(
    target_date: date,
    roster: Sequence[DeveloperProfile] | None = None,
    seed: int = 42,
    include_weekends: bool = False,
) -> list[WorkWindow]:
    """Build deterministic daily work and deep-focus windows for a target date."""
    if not include_weekends and target_date.weekday() >= 5:
        return []

    source_roster = list(roster) if roster is not None else generate_developer_roster(seed=seed)
    rng = random.Random(f"{seed}:{target_date.isoformat()}")
    windows: list[WorkWindow] = []

    for dev in source_roster:
        shift_jitter_mins = rng.randint(-15, 20)
        shift_start = datetime.combine(target_date, time(9, 0), tzinfo=timezone.utc) + timedelta(
            minutes=shift_jitter_mins
        )
        shift_end = shift_start + timedelta(hours=8)

        deep_start = datetime.combine(
            target_date,
            time(dev.deep_work_start_hour, 0),
            tzinfo=timezone.utc,
        )
        deep_end = datetime.combine(
            target_date,
            time(dev.deep_work_end_hour, 0),
            tzinfo=timezone.utc,
        )

        windows.append(
            WorkWindow(
                work_date=target_date,
                developer=dev,
                shift_start_utc=shift_start,
                shift_end_utc=shift_end,
                deep_work_start_utc=deep_start,
                deep_work_end_utc=deep_end,
                cicd_alert_intensity=_TEAM_ALERT_INTENSITY.get(dev.team_id, 0.35),
            )
        )

    return windows
