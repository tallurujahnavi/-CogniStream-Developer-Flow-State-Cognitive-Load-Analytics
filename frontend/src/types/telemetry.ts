export type TeamId = "all" | "team-a" | "team-b" | "team-c";

export type NavSectionId = "overview" | "flow-blocks" | "context-tax" | "policy-simulator";

export interface TeamOption {
  id: TeamId;
  label: string;
  focusArea: string;
  headcount: number;
  previewFlowHours: string;
  previewTaxRate: string;
  previewFlowBlocks: string;
  previewCicdAlerts: string;
}

export const TEAM_OPTIONS: TeamOption[] = [
  {
    id: "all",
    label: "All Engineering Teams",
    focusArea: "Org-Wide Telemetry",
    headcount: 10,
    previewFlowHours: "26.4 hrs",
    previewTaxRate: "24.8%",
    previewFlowBlocks: "14 blocks",
    previewCicdAlerts: "29 alerts",
  },
  {
    id: "team-a",
    label: "Team A — Core Platform",
    focusArea: "Gateway & Auth Services",
    headcount: 4,
    previewFlowHours: "8.2 hrs",
    previewTaxRate: "40.2%",
    previewFlowBlocks: "3 blocks",
    previewCicdAlerts: "16 alerts",
  },
  {
    id: "team-b",
    label: "Team B — Data & ML Pipelines",
    focusArea: "Polars & ClickHouse ETL",
    headcount: 3,
    previewFlowHours: "8.9 hrs",
    previewTaxRate: "19.5%",
    previewFlowBlocks: "5 blocks",
    previewCicdAlerts: "8 alerts",
  },
  {
    id: "team-c",
    label: "Team C — Developer Experience",
    focusArea: "Dashboard & Design Systems",
    headcount: 3,
    previewFlowHours: "9.3 hrs",
    previewTaxRate: "11.4%",
    previewFlowBlocks: "6 blocks",
    previewCicdAlerts: "5 alerts",
  },
];

export interface NavItem {
  id: NavSectionId;
  label: string;
  milestone: string;
}

export const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", milestone: "Week 1" },
  { id: "flow-blocks", label: "Flow Blocks (90m+)", milestone: "Week 3" },
  { id: "context-tax", label: "Context-Switching Tax", milestone: "Week 3" },
  { id: "policy-simulator", label: "Policy Simulator", milestone: "Week 4" },
];
