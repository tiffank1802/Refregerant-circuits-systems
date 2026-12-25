/**
 * Coque IDE OpenFLUME pour les cycles frigorifiques R718 (eau) :
 * - barre d'outils supérieure 32 px + bouton primaire « ▶ Run » ;
 * - dock gauche Outline / Cycles 236 px ;
 * - colonne centrale : onglets (Model / Setup / Results / Compare / Maps),
 *   canvas noir quadrillé coloré par grandeur (règle 13) et dock Results
 *   repliable ;
 * - inspecteur droit dense 296 px avec composant éjecteur commutable ;
 * - barre d'état inférieure 24 px ;
 * - palette de commandes Ctrl+K / Cmd+K.
 */

import { useEffect, useState } from "react";

import type { SaturationOut } from "./api/client";
import { ComparisonPage } from "./components/ComparisonPage";
import { MapsPage } from "./components/MapsPage";
import { CommandPalette } from "./components/openflume/CommandPalette";
import { EditorTabBar } from "./components/openflume/EditorTabBar";
import { InspectorDock } from "./components/openflume/InspectorDock";
import { LeftOutlineDock } from "./components/openflume/LeftOutlineDock";
import { OpenFlumeCanvas } from "./components/openflume/OpenFlumeCanvas";
import { ResultsDock } from "./components/openflume/ResultsDock";
import { ResultsTabView } from "./components/openflume/ResultsTabView";
import { SetupForm } from "./components/openflume/SetupForm";
import { StudioPage } from "./components/StudioPage";
import { StatusBar } from "./components/openflume/StatusBar";
import { Toolbar } from "./components/openflume/Toolbar";
import { activeEjectorLabel, defaultStartupTopologyId } from "./state/cyclesCatalog";
import { fromConfigJson, toConfigJson } from "./state/config";
import { useAppStore } from "./state/store";
import { useWorkspaceStore } from "./state/workspaceStore";
import "./styles.css";

const SATURATION_MIN_K = 273.16;
const SATURATION_MAX_K = 473.15;
const SATURATION_POINTS = 120;

export function App(): React.JSX.Element {
  const client = useAppStore((s) => s.client);
  const loadMeta = useAppStore((s) => s.loadMeta);
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const conditions = useAppStore((s) => s.conditions);
  const params = useAppStore((s) => s.params);
  const applyConfig = useAppStore((s) => s.applyConfig);
  const simulate = useAppStore((s) => s.simulate);
  const simulateNow = useAppStore((s) => s.simulateNow);
  const result = useAppStore((s) => s.result);
  const phase = useAppStore((s) => s.phase);
  const error = useAppStore((s) => s.error);
  const runCount = useAppStore((s) => s.runCount);

  const activeTab = useWorkspaceStore((s) => s.activeTab);
  const leftDockOpen = useWorkspaceStore((s) => s.leftDockOpen);
  const inspectorOpen = useWorkspaceStore((s) => s.inspectorOpen);
  const setCommandPaletteOpen = useWorkspaceStore((s) => s.setCommandPaletteOpen);
  const pushRunHistory = useWorkspaceStore((s) => s.pushRunHistory);
  const clearSelection = useWorkspaceStore((s) => s.clearSelection);

  const [saturation, setSaturation] = useState<SaturationOut | null>(null);
  const [configError, setConfigError] = useState<string | null>(null);

  const spec = topologies.find((t) => t.id === selectedTopologyId) ?? null;
  const ejectorLabel = activeEjectorLabel(spec, params, result);

  // Chargement initial des topologies et presets.
  useEffect(() => {
    void loadMeta();
  }, [loadMeta]);

  // Chargement de la courbe de saturation de l'eau (R718).
  useEffect(() => {
    let cancelled = false;
    client
      .getSaturation(SATURATION_MIN_K, SATURATION_MAX_K, SATURATION_POINTS)
      .then((data) => {
        if (!cancelled) setSaturation(data);
      })
      .catch(() => {
        if (!cancelled) setSaturation(null);
      });
    return () => {
      cancelled = true;
    };
  }, [client]);

  // Sélection initiale : démarre directement sur c1_return_pump_tespy s'il est exposé.
  useEffect(() => {
    if (topologies.length > 0 && selectedTopologyId === null) {
      const initialId = defaultStartupTopologyId(topologies);
      if (initialId !== null) {
        selectTopology(initialId);
        void simulateNow();
      }
    }
  }, [topologies, selectedTopologyId, selectTopology, simulateNow]);

  // Recalcul automatique lors d'un changement de topologie, condition ou paramètre.
  useEffect(() => {
    if (selectedTopologyId !== null) void simulate();
  }, [selectedTopologyId, conditions, params, simulate]);

  // Enregistre chaque nouvelle réponse dans l'historique de session (Outline -> Results).
  useEffect(() => {
    if (result === null || spec === null || runCount === 0) return;
    const ej = activeEjectorLabel(spec, params, result);
    pushRunHistory({
      runNumber: runCount,
      topologyId: spec.id,
      label: spec.label,
      status: result.result.status,
      cop: result.result.status === "ok" ? (result.result.COP ?? null) : null,
      ejectorBadge: ej,
      timestamp: new Date().toLocaleTimeString(),
    });
  }, [result, spec, params, runCount, pushRunHistory]);

  // Raccourcis clavier IDE : Ctrl/Cmd+Enter pour Run, Ctrl/Cmd+K pour la palette.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent): void => {
      if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
        event.preventDefault();
        void simulateNow();
      } else if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandPaletteOpen(true);
      } else if (event.key === "Escape") {
        setCommandPaletteOpen(false);
        clearSelection();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [simulateNow, setCommandPaletteOpen, clearSelection]);

  const saveConfig = (): void => {
    if (spec === null) return;
    const blob = new Blob(
      [toConfigJson({ topology_id: spec.id, conditions, params })],
      { type: "application/json" },
    );
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${spec.id}-config.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const loadConfig = (file: File): void => {
    void file.text().then((text) => {
      try {
        applyConfig(fromConfigJson(text));
        setConfigError(null);
        void simulateNow();
      } catch (loadError) {
        setConfigError(loadError instanceof Error ? loadError.message : String(loadError));
      }
    });
  };

  const showSideDocks = activeTab === "model" || activeTab === "setup" || activeTab === "results";

  return (
    <div className="of-shell">
      <Toolbar spec={spec} onSaveConfig={saveConfig} onLoadConfig={loadConfig} />
      {configError !== null ? (
        <div className="of-banner-error" role="alert">
          {configError}
          <button type="button" className="of-ghost-btn-xs" onClick={() => setConfigError(null)}>Dismiss</button>
        </div>
      ) : null}

      <div className="of-workspace">
        {showSideDocks && leftDockOpen ? <LeftOutlineDock spec={spec} /> : null}

        <main className="of-center">
          <EditorTabBar />
          <div className="of-center-body">
            {activeTab === "model" ? (
              <div className="of-model-split">
                <div className="of-model-canvas-slot">
                  <OpenFlumeCanvas
                    response={result}
                    phase={phase}
                    error={error}
                    ejectorLabel={ejectorLabel}
                  />
                </div>
                <ResultsDock spec={spec} saturation={saturation} />
              </div>
            ) : activeTab === "setup" ? (
              <SetupForm spec={spec} />
            ) : activeTab === "results" ? (
              <ResultsTabView spec={spec} saturation={saturation} />
            ) : activeTab === "compare" ? (
              <ComparisonPage client={client} />
            ) : activeTab === "studio" ? (
              <StudioPage client={client} />
            ) : (
              <MapsPage client={client} />
            )}
          </div>
        </main>

        {showSideDocks && inspectorOpen ? <InspectorDock spec={spec} /> : null}
      </div>

      <StatusBar spec={spec} />
      <CommandPalette />
    </div>
  );
}
