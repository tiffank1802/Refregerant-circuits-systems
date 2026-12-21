import { useEffect, useState } from "react";

import type { SaturationOut } from "./api/client";
import { ComparisonPage } from "./components/ComparisonPage";
import { ConditionsPanel } from "./components/ConditionsPanel";
import { GraphCanvas } from "./components/GraphCanvas";
import { MapsPage } from "./components/MapsPage";
import { NodeSidePanel } from "./components/NodeSidePanel";
import { ParameterPanel } from "./components/ParameterPanel";
import { PhDiagram } from "./components/PhDiagram";
import { StatusPanel } from "./components/StatusPanel";
import { TopologySelector } from "./components/TopologySelector";
import { TsDiagram } from "./components/TsDiagram";
import { fromConfigJson, toConfigJson } from "./state/config";
import { useAppStore } from "./state/store";
import "./styles.css";

type Page = "simulator" | "comparison" | "maps";
type SidebarMenu = "parameters" | "node";
type ExpandedDiagram = "ph" | "ts" | "both" | null;

const SATURATION_MIN_K = 273.16; // triple point (water, from the backend's backend)
const SATURATION_MAX_K = 473.15; // enough for the current cycle range
const SATURATION_POINTS = 120;

const PAGES: { id: Page; label: string }[] = [
  { id: "simulator", label: "Simulator" },
  { id: "comparison", label: "Comparison" },
  { id: "maps", label: "Selection maps" },
];

export function App(): React.JSX.Element {
  const client = useAppStore((s) => s.client);
  const loadMeta = useAppStore((s) => s.loadMeta);
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const conditions = useAppStore((s) => s.conditions);
  const params = useAppStore((s) => s.params);
  const setParam = useAppStore((s) => s.setParam);
  const applyConfig = useAppStore((s) => s.applyConfig);
  const simulate = useAppStore((s) => s.simulate);
  const result = useAppStore((s) => s.result);
  const phase = useAppStore((s) => s.phase);
  const error = useAppStore((s) => s.error);

  const [page, setPage] = useState<Page>("simulator");
  const [sidebarOpen, setSidebarOpen] = useState<boolean>(true);
  const [sidebarMenu, setSidebarMenu] = useState<SidebarMenu>("parameters");
  const [expandedDiagram, setExpandedDiagram] = useState<ExpandedDiagram>(null);
  const [canvasExpanded, setCanvasExpanded] = useState<boolean>(false);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [saturation, setSaturation] = useState<SaturationOut | null>(null);
  const [configError, setConfigError] = useState<string | null>(null);

  useEffect(() => {
    if (expandedDiagram === null && !canvasExpanded) return;
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") {
        setExpandedDiagram(null);
        setCanvasExpanded(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [expandedDiagram, canvasExpanded]);

  useEffect(() => {
    void loadMeta();
  }, [loadMeta]);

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

  useEffect(() => {
    if (topologies.length > 0 && selectedTopologyId === null) {
      selectTopology("simple_stage");
      void simulate();
    }
  }, [topologies, selectedTopologyId, selectTopology, simulate]);

  useEffect(() => {
    if (selectedTopologyId !== null) void simulate();
  }, [selectedTopologyId, conditions, params, simulate]);

  const spec = topologies.find((t) => t.id === selectedTopologyId) ?? null;
  const selectedNode = result?.graph.nodes.find((n) => n.id === selectedNodeId) ?? null;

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
        void simulate();
      } catch (loadError) {
        setConfigError(loadError instanceof Error ? loadError.message : String(loadError));
      }
    });
  };

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">R718</div>
          <h1>R718 Cycles</h1>
          <span className="pill-version">v1.1</span>
        </div>
        <nav className="nav" aria-label="Primary views">
          {PAGES.map((entry) => (
            <button
              key={entry.id}
              type="button"
              className={page === entry.id ? "nav-button active" : "nav-button"}
              onClick={() => setPage(entry.id)}
            >
              {entry.label}
            </button>
          ))}
        </nav>
        <div className="toolbar-actions">
          {page === "simulator" ? (
            <button
              type="button"
              className={sidebarOpen ? "toolbar-toggle active" : "toolbar-toggle"}
              onClick={() => setSidebarOpen((open) => !open)}
              aria-expanded={sidebarOpen}
            >
              {sidebarOpen ? "Hide menu" : "Menu"}
            </button>
          ) : null}
          <button type="button" onClick={saveConfig} disabled={spec === null}>
            Save
          </button>
          <label className="file-button">
            Load
            <input
              type="file"
              accept="application/json"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file !== undefined) loadConfig(file);
                event.target.value = "";
              }}
            />
          </label>
        </div>
      </header>
      {configError !== null ? <div className="error-block">{configError}</div> : null}
      {page === "comparison" ? (
        <main className="layout-single">
          <ComparisonPage client={client} />
        </main>
      ) : page === "maps" ? (
        <main className="layout-single">
          <MapsPage client={client} />
        </main>
      ) : (
        <main className={sidebarOpen ? "layout" : "layout layout-sidebar-hidden"}>
          {sidebarOpen ? (
            <aside className="left">
              <TopologySelector />
              <div className="sidebar-menu-bar" role="tablist" aria-label="Simulator menu">
                <button
                  type="button"
                  role="tab"
                  aria-selected={sidebarMenu === "parameters"}
                  className={sidebarMenu === "parameters" ? "sidebar-tab active" : "sidebar-tab"}
                  onClick={() => setSidebarMenu("parameters")}
                >
                  Parameters
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={sidebarMenu === "node"}
                  className={sidebarMenu === "node" ? "sidebar-tab active" : "sidebar-tab"}
                  onClick={() => setSidebarMenu("node")}
                >
                  Node{selectedNode !== null ? " •" : ""}
                </button>
              </div>
              <div className="sidebar-scroll">
                {sidebarMenu === "node" ? (
                  selectedNode !== null ? (
                    <NodeSidePanel
                      node={selectedNode}
                      spec={spec}
                      params={params}
                      onChange={(name, value) => {
                        setParam(name, value);
                        void simulate();
                      }}
                      onReset={() => {
                        if (spec !== null) {
                          selectTopology(spec.id);
                          void simulate();
                        }
                      }}
                    />
                  ) : (
                    <section className="panel panel-compact">
                      <h2>Component inspector</h2>
                      <p className="muted">
                        Click any component on the circuit diagram to inspect and edit its parameters here.
                      </p>
                    </section>
                  )
                ) : (
                  <>
                    <ConditionsPanel />
                    <ParameterPanel />
                  </>
                )}
              </div>
            </aside>
          ) : null}
          {canvasExpanded ? (
            <div
              className="canvas-backdrop"
              aria-hidden="true"
              onClick={() => setCanvasExpanded(false)}
            />
          ) : null}
          <section className={canvasExpanded ? "center center-expanded" : "center"}>
            <GraphCanvas
              response={result}
              phase={phase}
              error={error}
              expanded={canvasExpanded}
              onToggleExpand={() => setCanvasExpanded((v) => !v)}
              onNodeClick={(nodeId) => {
                setSelectedNodeId(nodeId);
                setCanvasExpanded(false);
                setSidebarOpen(true);
                setSidebarMenu("node");
              }}
            />
          </section>
          <aside className="right">
            <div className="sidebar-scroll">
              <StatusPanel />
              <PhDiagram
                response={result}
                saturation={saturation}
                onExpand={() => setExpandedDiagram("ph")}
              />
              <TsDiagram
                response={result}
                saturation={saturation}
                onExpand={() => setExpandedDiagram("ts")}
              />
            </div>
          </aside>
        </main>
      )}
      {expandedDiagram !== null ? (
        <div
          className="diagram-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Diagrammes thermodynamiques agrandis"
          onClick={() => setExpandedDiagram(null)}
        >
          <div className="diagram-modal" onClick={(event) => event.stopPropagation()}>
            <div className="diagram-modal-header">
              <strong>Diagrammes thermodynamiques</strong>
              <div className="nav" role="tablist" aria-label="Choix du diagramme">
                <button
                  type="button"
                  className={expandedDiagram === "ph" ? "nav-button active" : "nav-button"}
                  onClick={() => setExpandedDiagram("ph")}
                >
                  p-h
                </button>
                <button
                  type="button"
                  className={expandedDiagram === "ts" ? "nav-button active" : "nav-button"}
                  onClick={() => setExpandedDiagram("ts")}
                >
                  T-s
                </button>
                <button
                  type="button"
                  className={expandedDiagram === "both" ? "nav-button active" : "nav-button"}
                  onClick={() => setExpandedDiagram("both")}
                >
                  Côte à côte
                </button>
              </div>
              <button type="button" onClick={() => setExpandedDiagram(null)}>
                Fermer (Échap)
              </button>
            </div>
            <div
              className={
                expandedDiagram === "both"
                  ? "diagram-modal-body diagram-modal-grid"
                  : "diagram-modal-body"
              }
            >
              {expandedDiagram === "ph" || expandedDiagram === "both" ? (
                <PhDiagram response={result} saturation={saturation} expanded />
              ) : null}
              {expandedDiagram === "ts" || expandedDiagram === "both" ? (
                <TsDiagram response={result} saturation={saturation} expanded />
              ) : null}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
