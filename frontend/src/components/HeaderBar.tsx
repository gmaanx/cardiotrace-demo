import type { MouseEvent } from "react";
import { Activity, Moon, Sun } from "lucide-react";
import type { WorkspaceTab } from "../types/ecg";
import { useThemeMode } from "../utils/theme";
import { LiquidNavTabs, type LiquidNavTabItem } from "./ui/LiquidNavTabs";

interface HeaderBarProps {
  activeTab: WorkspaceTab;
  onSelectTab: (tab: WorkspaceTab) => void;
  automatedStatus?: "PASS" | "FAIL";
}

const STUDIO_TABS: LiquidNavTabItem[] = [
  { id: "simulator", label: "Simulator" },
  { id: "patterns", label: "Patterns" },
  { id: "validation", label: "Validation" },
];

export function HeaderBar({ activeTab, onSelectTab, automatedStatus }: HeaderBarProps) {
  const { theme, toggleTheme } = useThemeMode();

  const handleToggleTheme = (ev: MouseEvent<HTMLButtonElement>) => {
    const rect = ev.currentTarget.getBoundingClientRect();
    toggleTheme({
      x: rect.left + rect.width * 0.5,
      y: rect.top + rect.height * 0.5,
    });
  };

  return (
    <header className="lumin-navbar">
      <div className="lumin-frame lumin-nav-inner">
        <a
          href="#simulator"
          onClick={(ev) => {
            ev.preventDefault();
            onSelectTab("simulator");
          }}
          className="lumin-brand"
        >
          <span
            className="inline-grid h-7 w-7 place-items-center rounded-full"
            style={{
              backgroundColor: theme === "dark" ? "#b8d463" : "#151817",
              color: theme === "dark" ? "#0f1509" : "#c8de76",
            }}
            aria-hidden="true"
          >
            <Activity className="h-4 w-4" strokeWidth={2.4} />
          </span>
          <span>CardioTrace</span>
          <span className="hidden rounded-full border border-hairline bg-elevated px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-muted sm:inline-block">
            Research Prototype
          </span>
        </a>

        <LiquidNavTabs tabs={STUDIO_TABS} activeId={activeTab} onSelect={onSelectTab} />

        <div className="flex items-center gap-2.5">
          {automatedStatus ? (
            <button
              type="button"
              onClick={() => onSelectTab("validation")}
              className="status-pill hidden cursor-pointer md:inline-flex"
              data-status={automatedStatus}
              title="Open independent validation report"
            >
              <span>Checks: {automatedStatus}</span>
            </button>
          ) : null}

          <button
            type="button"
            id="theme-toggle-btn"
            onClick={handleToggleTheme}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            title={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            className="lumin-icon-btn"
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Moon className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
