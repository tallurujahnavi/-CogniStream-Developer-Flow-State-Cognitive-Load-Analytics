import { Activity, BellRing, Cpu, Layers, Sliders } from "lucide-react";
import { NAV_ITEMS, NavSectionId } from "../types/telemetry";

interface SidebarProps {
  activeSection: NavSectionId;
  onSelectSection: (section: NavSectionId) => void;
}

const SECTION_ICONS = {
  overview: Activity,
  "flow-blocks": Layers,
  "context-tax": BellRing,
  "policy-simulator": Sliders,
} as const;

export function Sidebar({ activeSection, onSelectSection }: SidebarProps) {
  return (
    <aside className="flex w-full flex-col justify-between border-b border-slate-200 bg-white px-4 py-5 lg:min-h-screen lg:w-64 lg:border-b-0 lg:border-r">
      <div>
        <div className="flex items-center gap-3 px-2 pb-6">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
            <Cpu className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-slate-900">CogniStream</p>
            <p className="text-xs text-slate-500">Flow & Cognitive Load</p>
          </div>
        </div>

        <p className="px-2 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          Analytics Views
        </p>
        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = SECTION_ICONS[item.id];
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectSection(item.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-50 text-indigo-700"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">
                  {item.milestone}
                </span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-3">
        <p className="text-xs font-semibold text-slate-700">Pipeline Stack</p>
        <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
          Airflow DAGs → Polars → ClickHouse → FastAPI
        </p>
        <div className="mt-2 flex items-center gap-1.5 text-[11px] font-medium text-emerald-700">
          <span className="h-2 w-2 rounded-full bg-emerald-500" />
          Scaffold Ready (Day 6)
        </div>
      </div>
    </aside>
  );
}
