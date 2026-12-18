import { useState } from "react";
import { Header } from "./components/Header";
import { PlaceholderGrid } from "./components/PlaceholderGrid";
import { Sidebar } from "./components/Sidebar";
import { NavSectionId, TEAM_OPTIONS, TeamId } from "./types/telemetry";

export function App() {
  const [activeSection, setActiveSection] = useState<NavSectionId>("overview");
  const [selectedTeam, setSelectedTeam] = useState<TeamId>("team-a");

  const activeTeamMeta =
    TEAM_OPTIONS.find((team) => team.id === selectedTeam) ?? TEAM_OPTIONS[0];

  return (
    <div className="min-h-screen bg-slate-50 lg:flex">
      <Sidebar activeSection={activeSection} onSelectSection={setActiveSection} />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          activeSection={activeSection}
          selectedTeam={selectedTeam}
          onTeamChange={setSelectedTeam}
          activeTeamMeta={activeTeamMeta}
        />

        <main className="flex-1 p-6">
          <PlaceholderGrid activeSection={activeSection} team={activeTeamMeta} />
        </main>
      </div>
    </div>
  );
}

export default App;
