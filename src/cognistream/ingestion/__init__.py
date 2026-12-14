"""API extraction modules for GitHub, Jira, Slack, and VSCode Activity Watch."""

from cognistream.ingestion.roster import (
    WorkWindow,
    generate_daily_schedule,
    generate_developer_roster,
    get_team_developers,
)
from cognistream.ingestion.schemas import (
    BaseTelemetryEvent,
    DeveloperEvent,
    DeveloperProfile,
    EventSource,
    GitHubEvent,
    JiraEvent,
    SlackCategory,
    SlackEvent,
    VSCodeActivityEvent,
    parse_event,
)

__all__ = [
    "BaseTelemetryEvent",
    "DeveloperEvent",
    "DeveloperProfile",
    "EventSource",
    "GitHubEvent",
    "JiraEvent",
    "SlackCategory",
    "SlackEvent",
    "VSCodeActivityEvent",
    "WorkWindow",
    "generate_daily_schedule",
    "generate_developer_roster",
    "get_team_developers",
    "parse_event",
]
