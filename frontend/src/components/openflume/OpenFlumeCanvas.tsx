/**
 * Canvas de circuit OpenFLUME : en-tête (fluide, mode, statut, légende de
 * grandeur) et schéma rendu par le renderer partagé (même code que le
 * Studio et l'export SVG). Coloration par grandeur conservée quand le
 * statut est ``ok`` : arêtes réfrigérantes et ports teintés, sinon
 * remplissages de type. Aucune valeur n'apparaît si status !== "ok"
 * (infobulles et inspecteur uniquement).
 */

import { useMemo } from "react";

import type { SimulateResponse, StatePointOut } from "../../api/client";
import { circuitFromGraph } from "../circuit/adapters";
import { CircuitCanvas } from "../circuit/CircuitCanvas";
import { computeQuantityDomain } from "../../state/canvasColor";
import { shortEjectorBadge } from "../../state/cyclesCatalog";
import type { Phase, UiError } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { buildVisualsForGraph } from "./CanvasLayout";
import { Icon } from "./Icons";
import { QuantityLegend } from "./QuantityLegend";

export interface OpenFlumeCanvasProps {
  response: SimulateResponse | null;
  phase: Phase;
  error: UiError | null;
  ejectorLabel: string | null;
}

export function OpenFlumeCanvas({ response, phase, error, ejectorLabel }: OpenFlumeCanvasProps): React.JSX.Element {
  const selectedNodeId = useWorkspaceStore((s) => s.selectedNodeId);
  const selectedEdgeId = useWorkspaceStore((s) => s.selectedEdgeId);
  const selectNode = useWorkspaceStore((s) => s.selectNode);
  const selectEdge = useWorkspaceStore((s) => s.selectEdge);
  const clearSelection = useWorkspaceStore((s) => s.clearSelection);
  const colorBy = useWorkspaceStore((s) => s.colorBy);
  const logScale = useWorkspaceStore((s) => s.logScale);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);

  const responseOk = response !== null && response.result.status === "ok";
  const graph = response?.graph ?? null;

  const stateByRole = useMemo(() => {
    const map = new Map<string, StatePointOut>();
    if (responseOk && response !== null) {
      for (const sp of response.result.state_points) map.set(sp.role, sp);
    }
    return map;
  }, [response, responseOk]);

  const circuitInput = useMemo(() => {
    if (graph === null) return null;
    const domain =
      responseOk && response !== null
        ? computeQuantityDomain(response, colorBy, logScale)
        : { quantity: colorBy, logScale, rawMin: null, rawMax: null, displayMin: "–", displayMax: "–", unit: "", hasData: false };
    const { nodeVisuals, edgeVisuals } = buildVisualsForGraph(graph, responseOk, stateByRole, colorBy, domain);
    const quantityActive = colorBy !== "none" && responseOk && domain.hasData;

    const titles = new Map<string, string>();
    for (const edge of graph.edges) {
      const vis = edgeVisuals.get(edge.id);
      titles.set(
        edge.id,
        vis !== undefined && vis.readout !== ""
          ? `${edge.label ?? edge.id} — ${vis.readout}`
          : `${edge.label ?? edge.id} — ${edge.kind}`,
      );
    }
    const input = circuitFromGraph(graph, titles);

    if (!quantityActive) {
      for (const component of input.components) {
        const fill = nodeVisuals.get(component.id)?.fillColor;
        if (fill !== undefined) component.fill = fill;
      }
      return input;
    }
    const componentById = new Map(input.components.map((c) => [c.id, c]));
    for (const connection of input.connections) {
      if (connection.kind !== "refrigerant") continue;
      const stroke = edgeVisuals.get(connection.id)?.strokeColor;
      if (stroke === undefined) continue;
      connection.stroke = stroke;
      for (const ref of [connection.from, connection.to]) {
        const component = componentById.get(ref.component);
        if (component !== undefined) {
          component.portColors = { ...(component.portColors ?? {}), [ref.port]: stroke };
        }
      }
    }
    return input;
  }, [graph, response, responseOk, stateByRole, colorBy, logScale]);

  const ejBadge = shortEjectorBadge(ejectorLabel);
  const statusPill =
    phase === "loading" ? (
      <span className="of-pill tone-accent">Solving…</span>
    ) : phase === "error" || error !== null ? (
      <span className="of-pill tone-error">Error</span>
    ) : response !== null && response.result.status === "ok" ? (
      <span className="of-pill tone-ok">Converged · ok</span>
    ) : response !== null ? (
      <span className="of-pill tone-error">{response.result.status}</span>
    ) : (
      <span className="of-pill">Ready — Run ▷</span>
    );

  return (
    <div className="of-canvas-shell">
      <div className="of-canvas-header">
        <div className="of-canvas-header-left">
          <span className="of-chip-label">Fluid</span>
          <button type="button" className="of-chip-select" onClick={() => setActiveTab("setup")}>Water (R718) ▾</button>
          <span className="of-chip-label">Mode</span>
          <button type="button" className="of-chip-select" onClick={() => setActiveTab("setup")}>Steady ▾</button>
          {statusPill}
          {ejBadge !== null ? (
            <span className="of-pill tone-accent" title="Active ejector model — editable in Inspector or Setup">
              <Icon name="ejector" size={12} />
              {ejBadge}
            </span>
          ) : null}
        </div>
        <QuantityLegend response={response} />
      </div>

      <div className="of-canvas-stage">
        {circuitInput !== null ? (
          <CircuitCanvas
            className="fill"
            input={circuitInput}
            selectedNodeId={selectedNodeId}
            selectedEdgeId={selectedEdgeId}
            onSelect={(picked) => {
              if (picked === null) clearSelection();
              else if (picked.kind === "node") selectNode(picked.id);
              else selectEdge(picked.id);
            }}
            ariaLabel="Circuit diagram"
          />
        ) : (
          <div className="of-canvas-empty">
            {phase === "error" && error !== null ? (
              <div className="of-floating-card tone-error">
                <strong>{error.kind === "network" ? "Backend unreachable" : "Simulation rejected"}</strong>
                <p>{error.message}</p>
                {error.kind === "network" ? <p className="of-muted">Start the FastAPI backend on port 8000 to simulate cycles.</p> : null}
              </div>
            ) : (
              <div className="of-floating-card">
                <strong>{phase === "loading" ? "Building cycle graph…" : "Select a cycle in the Outline"}</strong>
                <p className="of-muted">Press Run (Ctrl+Enter) to simulate on the R718 backend.</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
