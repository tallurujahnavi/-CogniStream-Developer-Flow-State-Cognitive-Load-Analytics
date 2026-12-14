"""Shared Pydantic telemetry schemas for CogniStream ingestion."""

from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator


class EventSource(str, Enum):
    """Supported upstream developer telemetry sources."""

    GITHUB = "github"
    JIRA = "jira"
    SLACK = "slack"
    VSCODE_ACTIVITY = "vscode_activity"


class SlackCategory(str, Enum):
    """Classification of Slack events by interruption profile."""

    HUMAN_DM = "human_dm"
    CHANNEL_MENTION = "channel_mention"
    CICD_BOT_ALERT = "cicd_bot_alert"


def _ensure_utc(value: datetime) -> datetime:
    """Normalize naive or offset datetimes into timezone-aware UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class DeveloperProfile(BaseModel):
    """Canonical developer profile across GitHub, Jira, Slack, and IDE logs."""

    model_config = ConfigDict(frozen=True)

    developer_id: str = Field(..., min_length=2)
    name: str = Field(..., min_length=2)
    team_id: str = Field(..., pattern=r"^team-[a-z0-9-]+$")
    role: str = Field(..., min_length=2)
    timezone_name: str = "UTC"
    deep_work_start_hour: int = Field(..., ge=0, le=23)
    deep_work_end_hour: int = Field(..., ge=1, le=23)
    github_handle: str = Field(..., min_length=2)
    slack_user_id: str = Field(..., min_length=2)

    @field_validator("deep_work_end_hour")
    @classmethod
    def validate_deep_work_window(cls, end_hour: int, info: Any) -> int:
        start_hour = info.data.get("deep_work_start_hour")
        if start_hour is not None and end_hour <= start_hour:
            raise ValueError("deep_work_end_hour must be greater than deep_work_start_hour")
        return end_hour


class BaseTelemetryEvent(BaseModel):
    """Base contract shared by all raw developer telemetry events."""

    model_config = ConfigDict(frozen=True)

    event_id: str = Field(..., min_length=4)
    source: EventSource
    team_id: str = Field(..., pattern=r"^team-[a-z0-9-]+$")
    developer_id: str = Field(..., min_length=2)
    event_ts: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_ts")
    @classmethod
    def normalize_event_ts_to_utc(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class GitHubEvent(BaseTelemetryEvent):
    """GitHub activity event (commit, pull request, or code review)."""

    source: Literal[EventSource.GITHUB] = EventSource.GITHUB
    event_type: Literal["commit", "pr_opened", "pr_review"]
    repo: str = Field(..., min_length=1)
    branch: str = Field(default="main", min_length=1)
    lines_added: int = Field(default=0, ge=0)
    lines_deleted: int = Field(default=0, ge=0)
    pr_number: int | None = Field(default=None, ge=1)


class JiraEvent(BaseTelemetryEvent):
    """Jira workflow transition or collaboration ping."""

    source: Literal[EventSource.JIRA] = EventSource.JIRA
    event_type: Literal["issue_transition", "comment_added", "sprint_assigned"]
    issue_key: str = Field(..., pattern=r"^[A-Z]+-\d+$")
    from_status: str | None = None
    to_status: str | None = None
    story_points: int | None = Field(default=None, ge=0, le=34)


class SlackEvent(BaseTelemetryEvent):
    """Slack message or automated CI/CD bot notification."""

    source: Literal[EventSource.SLACK] = EventSource.SLACK
    category: SlackCategory
    channel: str = Field(..., min_length=1)
    sender_id: str = Field(..., min_length=2)
    is_bot: bool = False
    interrupts_focus: bool = True
    message_summary: str = Field(..., min_length=1)


class VSCodeActivityEvent(BaseTelemetryEvent):
    """VSCode Activity Watch IDE focus heartbeat."""

    source: Literal[EventSource.VSCODE_ACTIVITY] = EventSource.VSCODE_ACTIVITY
    workspace: str = Field(..., min_length=1)
    language: str = Field(..., min_length=1)
    active_file: str = Field(..., min_length=1)
    duration_seconds: int = Field(..., ge=1, le=3600)
    keystrokes: int = Field(default=0, ge=0)
    is_focused: bool = True


DeveloperEvent = Annotated[
    Union[GitHubEvent, JiraEvent, SlackEvent, VSCodeActivityEvent],
    Field(discriminator="source"),
]

_EVENT_ADAPTER: TypeAdapter[DeveloperEvent] = TypeAdapter(DeveloperEvent)


def parse_event(payload: dict[str, Any]) -> DeveloperEvent:
    """Validate and deserialize a raw event dictionary into a typed DeveloperEvent."""
    return _EVENT_ADAPTER.validate_python(payload)
