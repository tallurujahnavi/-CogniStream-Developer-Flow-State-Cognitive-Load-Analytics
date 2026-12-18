import { Badge, Select, SelectItem, Text, Title } from "@tremor/react";
import { Calendar } from "lucide-react";
import { NAV_ITEMS, NavSectionId, TEAM_OPTIONS, TeamId, TeamOption } from "../types/telemetry";

interface HeaderProps {
  activeSection: NavSectionId;
  selectedTeam: TeamId;
  onTeamChange: (teamId: TeamId) => void;
  activeTeamMeta: TeamOption;
}

export function Header({
  activeSection,
  selectedTeam,
  onTeamChange,
  activeTeamMeta,
}: HeaderProps) {
  const currentNav = NAV_ITEMS.find((item) => item.id === activeSection) ?? NAV_ITEMS[0];

  return (
    <header className="border-b border-slate-200 bg-white px-6 py-4">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <Title className="text-slate-900">{currentNav.label}</Title>
            <Badge color="indigo" size="xs">
              {activeTeamMeta.focusArea}
            </Badge>
          </div>
          <Text className="mt-0.5 text-slate-500">
            Measuring uninterrupted 90+ minute flow states and CI/CD context-switching tax
          </Text>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-600">
            <Calendar className="h-3.5 w-3.5 text-slate-400" />
            Sprint SPR-002 · Last 7 Days
          </div>

          <div className="w-60">
            <Select
              value={selectedTeam}
              onValueChange={(value) => onTeamChange(value as TeamId)}
              enableClear={false}
            >
              {TEAM_OPTIONS.map((team) => (
                <SelectItem key={team.id} value={team.id}>
                  {team.label}
                </SelectItem>
              ))}
            </Select>
          </div>
        </div>
      </div>
    </header>
  );
}
