/**
 * Barre d'onglets d'éditeur OpenFLUME (32 px, LAYER_01) : Model, Setup,
 * Results, Compare, Maps. L'onglet actif prend le fond noir #000000 du plan
 * de contenu et un indicateur supérieur de 2 px en accent interactif.
 */

import { useWorkspaceStore, type EditorTab } from "../../state/workspaceStore";
import { useAppStore } from "../../state/store";
import { Icon } from "./Icons";

const TABS: { id: EditorTab; label: string; icon: "model" | "setup" | "results" | "compare" | "maps" | "studio" }[] = [
  { id: "model", label: "Model", icon: "model" },
  { id: "setup", label: "Setup", icon: "setup" },
  { id: "results", label: "Results", icon: "results" },
  { id: "compare", label: "Compare", icon: "compare" },
  { id: "maps", label: "Maps", icon: "maps" },
  { id: "studio", label: "Studio", icon: "studio" },
];

export function EditorTabBar(): React.JSX.Element {
  const activeTab = useWorkspaceStore((s) => s.activeTab);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);
  const result = useAppStore((s) => s.result);
  const runCount = useAppStore((s) => s.runCount);

  const resultsOk = result !== null && result.result.status === "ok";

  return (
    <nav className="of-tabs" role="tablist" aria-label="Editor views">
      {TABS.map((tab) => {
        const active = activeTab === tab.id;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={active}
            className={active ? "of-tab active" : "of-tab"}
            onClick={() => setActiveTab(tab.id)}
          >
            <Icon name={tab.icon} size={14} />
            <span>{tab.label}</span>
            {tab.id === "results" && runCount > 0 ? (
              <span className={resultsOk ? "of-tab-dot ok" : "of-tab-dot warn"} />
            ) : null}
          </button>
        );
      })}
    </nav>
  );
}
