import { useEffect } from "react";

import { ConditionsPanel } from "./components/ConditionsPanel";
import { GraphCanvas } from "./components/GraphCanvas";
import { ParameterPanel } from "./components/ParameterPanel";
import { StatusPanel } from "./components/StatusPanel";
import { TopologySelector } from "./components/TopologySelector";
import { useAppStore } from "./state/store";
import "./styles.css";

export function App(): React.JSX.Element {
  const loadMeta = useAppStore((s) => s.loadMeta);
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const conditions = useAppStore((s) => s.conditions);
  const params = useAppStore((s) => s.params);
  const simulate = useAppStore((s) => s.simulate);
  const result = useAppStore((s) => s.result);
  const phase = useAppStore((s) => s.phase);
  const error = useAppStore((s) => s.error);

  useEffect(() => {
    void loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    if (topologies.length > 0 && selectedTopologyId === null) {
      selectTopology("simple_stage");
      void simulate();
    }
  }, [topologies, selectedTopologyId, selectTopology, simulate]);

  useEffect(() => {
    if (selectedTopologyId !== null) void simulate();
  }, [selectedTopologyId, conditions, params, simulate]);

  return (
    <div className="app">
      <header>
        <h1>R718 water cycles</h1>
        <p className="muted">contract v1.0 — illustrative values unless sourced</p>
      </header>
      <main className="layout">
        <aside className="left">
          <TopologySelector />
          <ConditionsPanel />
          <ParameterPanel />
        </aside>
        <section className="center">
          <GraphCanvas response={result} phase={phase} error={error} />
        </section>
        <aside className="right">
          <StatusPanel />
        </aside>
      </main>
    </div>
  );
}
