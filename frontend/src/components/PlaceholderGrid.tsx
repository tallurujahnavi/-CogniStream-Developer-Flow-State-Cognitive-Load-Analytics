import { Badge, Card, Flex, Grid, Metric, Text, Title } from "@tremor/react";
import { NavSectionId, TeamOption } from "../types/telemetry";

interface PlaceholderGridProps {
  activeSection: NavSectionId;
  team: TeamOption;
}

export function PlaceholderGrid({ activeSection, team }: PlaceholderGridProps) {
  const kpiCards = [
    {
      label: "Uninterrupted Flow Time",
      value: team.previewFlowHours,
      badge: `${team.headcount} engineers`,
      color: "emerald" as const,
      hint: "Target metric: Week 2–3 Polars sessionization",
    },
    {
      label: "Context-Switching Tax",
      value: team.previewTaxRate,
      badge: team.id === "team-a" ? "High CI/CD Drag" : "Baseline",
      color: team.id === "team-a" ? ("rose" as const) : ("amber" as const),
      hint: "Peak flow capacity lost to mid-session interruptions",
    },
    {
      label: "Peak Flow Blocks (90m+)",
      value: team.previewFlowBlocks,
      badge: "Deep Work",
      color: "indigo" as const,
      hint: "Continuous IDE sessions without Slack/Jira breaks",
    },
    {
      label: "CI/CD Slack Alerts",
      value: team.previewCicdAlerts,
      badge: "Bot Telemetry",
      color: "slate" as const,
      hint: "Automated alerts overlapping active IDE sessions",
    },
  ];

  return (
    <div className="space-y-6">
      <Grid numItems={1} numItemsSm={2} numItemsLg={4} className="gap-4">
        {kpiCards.map((kpi) => (
          <Card key={kpi.label} decoration="top" decorationColor={kpi.color}>
            <Flex alignItems="start" justifyContent="between">
              <Text className="font-medium text-slate-600">{kpi.label}</Text>
              <Badge color={kpi.color} size="xs">
                {kpi.badge}
              </Badge>
            </Flex>
            <Metric className="mt-2 text-slate-900">{kpi.value}</Metric>
            <Text className="mt-2 text-xs text-slate-400">{kpi.hint}</Text>
          </Card>
        ))}
      </Grid>

      <Grid numItems={1} numItemsLg={3} className="gap-4">
        <Card className="lg:col-span-2">
          <Flex justifyContent="between" alignItems="center">
            <div>
              <Title>Flow-State vs. Interruption Timeline ({team.label})</Title>
              <Text className="mt-0.5 text-slate-500">
                Placeholder panel for Week 3 Tremor AreaChart & timeline explorer ({activeSection})
              </Text>
            </div>
            <Badge color="indigo" size="xs">
              Scaffold Slot
            </Badge>
          </Flex>
          <div className="mt-6 flex h-64 items-center justify-center rounded-lg border-2 border-dashed border-slate-200 bg-slate-50 px-4 text-center">
            <div>
              <p className="text-sm font-medium text-slate-600">
                ClickHouse Time-Series Flow Chart Slot
              </p>
              <p className="mt-1 text-xs text-slate-400">
                Will render 90+ min Uninterrupted Flow Blocks against CI/CD Slack alert bursts.
              </p>
            </div>
          </div>
        </Card>

        <Card>
          <Flex justifyContent="between" alignItems="center">
            <div>
              <Title>Interruption Trigger Mix</Title>
              <Text className="mt-0.5 text-slate-500">
                Root causes breaking deep work
              </Text>
            </div>
            <Badge color="slate" size="xs">
              BarList Slot
            </Badge>
          </Flex>
          <div className="mt-6 flex h-64 items-center justify-center rounded-lg border-2 border-dashed border-slate-200 bg-slate-50 px-4 text-center">
            <div>
              <p className="text-sm font-medium text-slate-600">
                Context-Switching Tax Breakdown
              </p>
              <p className="mt-1 text-xs text-slate-400">
                CI/CD Bot Alerts · Slack DMs · Jira Comment Pings
              </p>
            </div>
          </div>
        </Card>
      </Grid>
    </div>
  );
}
