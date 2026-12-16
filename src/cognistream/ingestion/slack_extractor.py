"""Mock Slack API extractor generating DMs, mentions, and CI/CD bot alert bursts."""

from collections import Counter
from datetime import date, timedelta
from pathlib import Path
import random
from typing import Sequence

from cognistream.ingestion.io import sample_timestamp_in_window, write_raw_payload
from cognistream.ingestion.roster import WorkWindow, generate_daily_schedule
from cognistream.ingestion.schemas import EventSource, SlackCategory, SlackEvent

_CICD_CHANNELS: tuple[str, ...] = ("#deploy-alerts", "#ci-pipeline", "#staging-builds")
_TEAM_CHANNELS: dict[str, str] = {
    "team-a": "#core-platform",
    "team-b": "#data-eng",
    "team-c": "#dx-frontend",
}
_CICD_MESSAGES: tuple[str, ...] = (
    "CI pipeline build failed on integration-suite",
    "Staging deployment completed with 2 warnings",
    "Docker image vulnerability scan triggered alert",
    "Flaky test detected in gateway-service PR check",
    "Canary rollback notification on eu-west-1",
)
_DM_MESSAGES: tuple[str, ...] = (
    "Quick question on the schema migration PR",
    "Can you check why staging tests are slow?",
    "Syncing on API contract before standup",
)
_MENTION_MESSAGES: tuple[str, ...] = (
    "FYI: release cut scheduled for 17:00 UTC",
    "Thread update on Q4 telemetry rollout",
    "Design review notes posted in channel",
)


def extract_slack_events(
    target_date: date,
    windows: Sequence[WorkWindow] | None = None,
    seed: int = 42,
) -> list[SlackEvent]:
    """Generate deterministic Slack DMs, mentions, and deep-work CI/CD bot alerts."""
    active_windows = (
        list(windows)
        if windows is not None
        else generate_daily_schedule(target_date, seed=seed)
    )
    if not active_windows:
        return []

    rng = random.Random(f"slack:{seed}:{target_date.isoformat()}")
    events: list[SlackEvent] = []
    date_slug = target_date.strftime("%Y%m%d")
    seq = 1
    peer_ids = [w.developer.slack_user_id for w in active_windows]

    for window in active_windows:
        dev = window.developer
        deep_minutes = int(
            (window.deep_work_end_utc - window.deep_work_start_utc).total_seconds() // 60
        )

        # High-intensity teams (Team A) receive clustered CI/CD alerts inside peak
        # deep-work windows, breaking 90+ minute flow states.
        if window.cicd_alert_intensity >= 0.7:
            alert_offsets = (35, 95, 155, 210)
        elif window.cicd_alert_intensity >= 0.4:
            alert_offsets = (110, 200)
        else:
            alert_offsets = (195,) if rng.random() < 0.7 else ()

        for offset_mins in alert_offsets:
            if offset_mins >= deep_minutes:
                continue
            jitter_mins = rng.randint(-8, 8)
            alert_ts = window.deep_work_start_utc + timedelta(
                minutes=max(5, offset_mins + jitter_mins)
            )
            build_num = rng.randint(400, 999)
            events.append(
                SlackEvent(
                    event_id=f"slk-{date_slug}-{seq:04d}",
                    team_id=dev.team_id,
                    developer_id=dev.developer_id,
                    event_ts=alert_ts,
                    category=SlackCategory.CICD_BOT_ALERT,
                    channel=rng.choice(_CICD_CHANNELS),
                    sender_id="B_CICD_BOT",
                    is_bot=True,
                    interrupts_focus=True,
                    message_summary=f"{rng.choice(_CICD_MESSAGES)} (#{build_num})",
                    metadata={
                        "build_id": build_num,
                        "severity": "warning" if window.cicd_alert_intensity < 0.7 else "high",
                        "in_deep_work_window": True,
                    },
                )
            )
            seq += 1

        # Direct human DMs (1-2 per day, occasional deep-work interruption)
        dm_count = 2 if dev.team_id != "team-c" and rng.random() < 0.6 else 1
        candidates = [pid for pid in peer_ids if pid != dev.slack_user_id] or [dev.slack_user_id]
        for _ in range(dm_count):
            in_deep_work = rng.random() < 0.35
            start_bound = window.deep_work_start_utc if in_deep_work else window.shift_start_utc
            end_bound = window.deep_work_end_utc if in_deep_work else window.shift_end_utc
            events.append(
                SlackEvent(
                    event_id=f"slk-{date_slug}-{seq:04d}",
                    team_id=dev.team_id,
                    developer_id=dev.developer_id,
                    event_ts=sample_timestamp_in_window(rng, start_bound, end_bound),
                    category=SlackCategory.HUMAN_DM,
                    channel="DM",
                    sender_id=rng.choice(candidates),
                    is_bot=False,
                    interrupts_focus=True,
                    message_summary=rng.choice(_DM_MESSAGES),
                    metadata={"in_deep_work_window": in_deep_work},
                )
            )
            seq += 1

        # Channel mentions (mostly async outside deep-work peaks)
        mention_ts = sample_timestamp_in_window(
            rng, window.shift_start_utc, window.shift_end_utc
        )
        in_deep = window.deep_work_start_utc <= mention_ts <= window.deep_work_end_utc
        events.append(
            SlackEvent(
                event_id=f"slk-{date_slug}-{seq:04d}",
                team_id=dev.team_id,
                developer_id=dev.developer_id,
                event_ts=mention_ts,
                category=SlackCategory.CHANNEL_MENTION,
                channel=_TEAM_CHANNELS.get(dev.team_id, "#engineering"),
                sender_id=rng.choice(candidates),
                is_bot=False,
                interrupts_focus=in_deep,
                message_summary=rng.choice(_MENTION_MESSAGES),
                metadata={"in_deep_work_window": in_deep},
            )
        )
        seq += 1

    events.sort(key=lambda event: (event.event_ts, event.event_id))
    return events


def write_slack_payload(
    target_date: date,
    output_dir: Path | None = None,
    seed: int = 42,
) -> Path:
    """Extract Slack events for target_date and persist them to raw JSON."""
    events = extract_slack_events(target_date=target_date, seed=seed)
    category_counts = Counter(event.category.value for event in events)
    bot_alerts = sum(1 for event in events if event.is_bot)
    return write_raw_payload(
        source=EventSource.SLACK,
        extract_date=target_date.isoformat(),
        events=events,
        output_dir=output_dir,
        extra_metadata={
            "category_counts": dict(sorted(category_counts.items())),
            "bot_alert_count": bot_alerts,
        },
    )
