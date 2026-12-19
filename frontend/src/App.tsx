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
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [saturation, setSaturation] = useState<SaturationOut | null>(null);
  const [configError, setConfigError] = useState<string | null>(null);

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
      <header>
        <h1>R718 water cycles</h1>
        <p className="muted">contract v1.0 — illustrative values unless sourced</p>
        <nav className="nav">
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
      </header>
      {page === "comparison" ? (
        <main className="layout-single">
          <ComparisonPage client={client} />
        </main>
      ) : page === "maps" ? (
        <main className="layout-single">
          <MapsPage client={client} />
        </main>
      ) : (
        <main className="layout">
          <aside className="left">
            <TopologySelector />
            <ConditionsPanel />
            <ParameterPanel />
            <section className="panel">
              <h2>Configuration</h2>
              <div className="row">
                <button type="button" onClick={saveConfig} disabled={spec === null}>
                  Save configuration
                </button>
                <label className="file-button">
                  Load configuration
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
              {configError !== null ? <div className="error-block">{configError}</div> : null}
            </section>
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
          </aside>
          <section className="center">
            <GraphCanvas
              response={result}
              phase={phase}
              error={error}
              onNodeClick={setSelectedNodeId}
            />
          </section>
          <aside className="right">
            <StatusPanel />
            <PhDiagram response={result} saturation={saturation} />
            <TsDiagram response={result} saturation={saturation} />
          </aside>
        </main>
      )}
    </div>
  );
}
