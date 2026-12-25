/**
 * Arborescence projet OpenFLUME (Setup, Composants du graphe backend règle 13,
 * Points d'état règle 14, Résultats et vues).
 */

import { useState } from "react";

import type { TopologySpec } from "../../api/client";
import { activeEjectorLabel, shortEjectorBadge } from "../../state/cyclesCatalog";
import { useAppStore } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { Icon } from "./Icons";

export interface OutlineTreeProps {
  spec: TopologySpec | null;
  query: string;
}

export function OutlineTree({ spec, query }: OutlineTreeProps): React.JSX.Element {
  const [openSections, setOpenSections] = useOutlineSections();
  const conditions = useAppStore((s) => s.conditions);
  const params = useAppStore((s) => s.params);
  const result = useAppStore((s) => s.result);
  const runCount = useAppStore((s) => s.runCount);

  const activeTab = useWorkspaceStore((s) => s.activeTab);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);
  const selectedNodeId = useWorkspaceStore((s) => s.selectedNodeId);
  const selectNode = useWorkspaceStore((s) => s.selectNode);
  const selectStateRole = useWorkspaceStore((s) => s.selectStateRole);
  const setResultsDockView = useWorkspaceStore((s) => s.setResultsDockView);

  const lower = query.trim().toLowerCase();
  const graphNodes = result?.graph.nodes ?? [];
  const statePoints = result?.result.status === "ok" ? result.result.state_points : [];
  const ejBadge = shortEjectorBadge(activeEjectorLabel(spec, params, result));

  const filteredNodes =
    lower === ""
      ? graphNodes
      : graphNodes.filter((n) => n.label.toLowerCase().includes(lower) || n.type.toLowerCase().includes(lower));
  const filteredStates =
    lower === ""
      ? statePoints
      : statePoints.filter((sp) => sp.role.toLowerCase().includes(lower) || String(sp.index).includes(lower));

  return (
    <div className="of-tree">
      <div className="of-tree-section">
        <button type="button" className="of-tree-head" onClick={() => toggle(openSections, setOpenSections, "setup")}>
          <Icon name={openSections["setup"] ? "chevronDown" : "chevronRight"} size={12} />
          <span>Setup</span>
          <span className="of-tree-count">4</span>
        </button>
        {openSections["setup"] ? (
          <div className="of-tree-children">
            <button type="button" className={activeTab === "setup" ? "of-tree-row selected" : "of-tree-row"} onClick={() => setActiveTab("setup")}>
              <span className="of-tree-label">Fluids</span><span className="of-tree-detail">Water · R718</span>
            </button>
            <button type="button" className={activeTab === "setup" ? "of-tree-row selected" : "of-tree-row"} onClick={() => setActiveTab("setup")}>
              <span className="of-tree-label">Conditions</span>
              <span className="of-tree-detail">{conditions.T_evap_C}/{conditions.T_cond_C} °C · {conditions.Q_evap_kW} kW</span>
            </button>
            <button type="button" className={activeTab === "setup" ? "of-tree-row selected" : "of-tree-row"} onClick={() => setActiveTab("setup")}>
              <span className="of-tree-label">Ejector</span><span className="of-tree-detail">{ejBadge ?? "standard"}</span>
            </button>
            <button type="button" className={activeTab === "setup" ? "of-tree-row selected" : "of-tree-row"} onClick={() => setActiveTab("setup")}>
              <span className="of-tree-label">Units</span><span className="of-tree-detail">SI API</span>
            </button>
          </div>
        ) : null}
      </div>

      <div className="of-tree-section">
        <button type="button" className="of-tree-head" onClick={() => toggle(openSections, setOpenSections, "nodes")}>
          <Icon name={openSections["nodes"] ? "chevronDown" : "chevronRight"} size={12} />
          <span>Components</span>
          <span className="of-tree-count">{graphNodes.length}</span>
        </button>
        {openSections["nodes"] ? (
          <div className="of-tree-children">
            {filteredNodes.length === 0 ? (
              <div className="of-tree-hint">No components loaded</div>
            ) : (
              filteredNodes.map((node) => (
                <button
                  key={node.id}
                  type="button"
                  className={selectedNodeId === node.id ? "of-tree-row selected" : "of-tree-row"}
                  onClick={() => { setActiveTab("model"); selectNode(node.id); }}
                >
                  <span className="of-node-dot" data-type={node.type} />
                  <span className="of-tree-label">{node.label}</span>
                  <span className="of-tree-detail">{node.type}</span>
                </button>
              ))
            )}
          </div>
        ) : null}
      </div>

      <div className="of-tree-section">
        <button type="button" className="of-tree-head" onClick={() => toggle(openSections, setOpenSections, "states")}>
          <Icon name={openSections["states"] ? "chevronDown" : "chevronRight"} size={12} />
          <span>State points</span>
          <span className="of-tree-count">{statePoints.length}</span>
        </button>
        {openSections["states"] ? (
          <div className="of-tree-children">
            {result !== null && result.result.status !== "ok" ? (
              <div className="of-tree-hint tone-err">{result.result.status} — {result.result.reason ?? "no result"}</div>
            ) : filteredStates.length === 0 ? (
              <div className="of-tree-hint">Run simulation to populate states</div>
            ) : (
              filteredStates.map((sp) => (
                <button key={sp.index} type="button" className="of-tree-row" onClick={() => { selectStateRole(sp.role); setResultsDockView("states"); }}>
                  <span className="of-tree-idx">{sp.index}</span>
                  <span className="of-tree-label">{sp.label || sp.role}</span>
                </button>
              ))
            )}
          </div>
        ) : null}
      </div>

      <div className="of-tree-section">
        <button type="button" className="of-tree-head" onClick={() => toggle(openSections, setOpenSections, "results")}>
          <Icon name={openSections["results"] ? "chevronDown" : "chevronRight"} size={12} />
          <span>Results &amp; Views</span>
          <span className="of-tree-count">{runCount}</span>
        </button>
        {openSections["results"] ? (
          <div className="of-tree-children">
            <button type="button" className={activeTab === "results" ? "of-tree-row selected" : "of-tree-row"} onClick={() => setActiveTab("results")}>
              <Icon name="results" size={13} />
              <span className="of-tree-label">{runCount > 0 ? `Run ${runCount} · ${result?.result.status ?? "idle"}` : "Current run"}</span>
            </button>
            <button type="button" className={activeTab === "compare" ? "of-tree-row selected" : "of-tree-row"} onClick={() => setActiveTab("compare")}>
              <Icon name="compare" size={13} /><span className="of-tree-label">Compare cycles</span>
            </button>
            <button type="button" className={activeTab === "maps" ? "of-tree-row selected" : "of-tree-row"} onClick={() => setActiveTab("maps")}>
              <Icon name="maps" size={13} /><span className="of-tree-label">Selection maps</span>
            </button>
          </div>
        ) : null}
      </div>
    </div>
  );
}

function useOutlineSections(): [Record<string, boolean>, React.Dispatch<React.SetStateAction<Record<string, boolean>>>] {
  return useState<Record<string, boolean>>({ setup: true, nodes: true, states: false, results: true });
}
function toggle(
  curr: Record<string, boolean>,
  set: React.Dispatch<React.SetStateAction<Record<string, boolean>>>,
  key: string,
): void {
  set({ ...curr, [key]: !(curr[key] ?? true) });
}
