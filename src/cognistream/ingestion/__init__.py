"""API extraction modules for GitHub, Jira, Slack, and VSCode Activity Watch."""

from cognistream.ingestion.github_extractor import (
    extract_github_events,
    write_github_payload,
)
from cognistream.ingestion.io import sample_timestamp_in_window, write_raw_payload
from cognistream.ingestion.jira_extractor import (
    build_sprint_metadata,
    extract_jira_events,
    write_jira_payload,
)
from cognistream.ingestion.roster import (
    WorkWindow,
    generate_daily_schedule,
    generate_developer_roster,
    get_team_developers,
)
from cognistream.ingestion.runner import (
    run_daily_ingestion,
    run_source_extraction,
    write_ingestion_manifest,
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
from cognistream.ingestion.slack_extractor import (
    extract_slack_events,
    write_slack_payload,
)
from cognistream.ingestion.vscode_extractor import (
    extract_vscode_events,
    write_vscode_payload,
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
    "build_sprint_metadata",
    "extract_github_events",
    "extract_jira_events",
    "extract_slack_events",
    "extract_vscode_events",
    "generate_daily_schedule",
    "generate_developer_roster",
    "get_team_developers",
    "parse_event",
    "run_daily_ingestion",
    "run_source_extraction",
    "sample_timestamp_in_window",
    "write_github_payload",
    "write_ingestion_manifest",
    "write_jira_payload",
    "write_raw_payload",
    "write_slack_payload",
    "write_vscode_payload",
]
