/**
 * Canvas de modèle OpenFLUME (fond noir #000000 + grille technique + glyphes
 * colorés par grandeur + contrôle flottant de zoom en bas à gauche).
 *
 * Règle 13 : dessine exclusivement response.graph servi par le backend.
 * Règle 14 : aucune valeur numérique n'apparaît si result.status !== "ok".
 */

import { useEffect, useMemo } from "react";
import {
  Background,
  BackgroundVariant,
  MarkerType,
  Panel,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import type { EdgeOut, SimulateResponse, StatePointOut } from "../../api/client";
import { computeQuantityDomain } from "../../state/canvasColor";
import { shortEjectorBadge } from "../../state/cyclesCatalog";
import { TOKENS } from "../../state/tokens";
import type { Phase, UiError } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { buildPortMaps, buildVisualsForGraph, computeCanvasPositions, pickEdgeSides } from "./CanvasLayout";
import { CanvasControls } from "./CanvasControls";
import { OpenFlumeNodeView, type OpenFlumeNode } from "./CanvasNodeGlyph";
import { Icon } from "./Icons";
import { QuantityLegend } from "./QuantityLegend";

const nodeTypes: NodeTypes = { openflume: OpenFlumeNodeView };

export interface OpenFlumeCanvasProps {
  response: SimulateResponse | null;
  phase: Phase;
  error: UiError | null;
  ejectorLabel: string | null;
}

function toFlowEdge(
  edge: EdgeOut,
  selected: boolean,
  visual: { strokeColor: string; readout: string },
  sourceSide: string,
  targetSide: string,
  showLabels: boolean,
): Edge {
  const isRef = edge.kind === "refrigerant";
  const strokeDasharray = edge.kind === "heat" ? "5 3" : edge.kind === "work" ? "2 3" : undefined;
  return {
    id: edge.id,
    source: edge.source,
    target: edge.target,
    sourceHandle: `${sourceSide}-out`,
    targetHandle: `${targetSide}-in`,
    type: "smoothstep",
    label: showLabels && visual.readout !== "" ? visual.readout : undefined,
    markerEnd: {
      type: MarkerType.ArrowClosed,
      width: 12,
      height: 12,
      color: selected ? TOKENS.accent40 : visual.strokeColor,
    },
    style: {
      stroke: selected ? TOKENS.accent40 : visual.strokeColor,
      strokeWidth: selected ? 2.8 : isRef ? 2.1 : 1.4,
      strokeDasharray,
      opacity: selected ? 1 : 0.92,
    },
    labelStyle: {
      fontSize: 10,
      fontWeight: 500,
      fill: selected ? TOKENS.accent20 : "#ebebf5",
      fontVariantNumeric: "tabular-nums",
    },
    labelBgStyle: {
      fill: "#1c1c1e",
      fillOpacity: 0.92,
      stroke: selected ? TOKENS.accent40 : "rgba(84,84,88,0.6)",
      strokeWidth: 1,
    },
    labelBgPadding: [4, 2] as [number, number],
    labelBgBorderRadius: 4,
  };
}

function CanvasInner({ response, phase, error, ejectorLabel }: OpenFlumeCanvasProps): React.JSX.Element {
  const { fitView } = useReactFlow();

  const selectedNodeId = useWorkspaceStore((s) => s.selectedNodeId);
  const selectedEdgeId = useWorkspaceStore((s) => s.selectedEdgeId);
  const selectNode = useWorkspaceStore((s) => s.selectNode);
  const selectEdge = useWorkspaceStore((s) => s.selectEdge);
  const clearSelection = useWorkspaceStore((s) => s.clearSelection);
  const colorBy = useWorkspaceStore((s) => s.colorBy);
  const logScale = useWorkspaceStore((s) => s.logScale);
  const showCanvasLabels = useWorkspaceStore((s) => s.showCanvasLabels);
  const showGrid = useWorkspaceStore((s) => s.showGrid);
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

  const { nodes, edges } = useMemo(() => {
    if (graph === null) return { nodes: [] as OpenFlumeNode[], edges: [] as Edge[] };
    const positions = computeCanvasPositions(graph);
    const portsByNode = buildPortMaps(graph, positions);
    const domain =
      responseOk && response !== null
        ? computeQuantityDomain(response, colorBy, logScale)
        : { quantity: colorBy, logScale, rawMin: null, rawMax: null, displayMin: "–", displayMax: "–", unit: "", hasData: false };

    const { nodeVisuals, edgeVisuals } = buildVisualsForGraph(graph, responseOk, stateByRole, colorBy, domain);

    const rfNodes: OpenFlumeNode[] = graph.nodes.map((node) => {
      const pos = positions.get(node.id) ?? { x: node.position.x * 225, y: node.position.y * 155 };
      const vis = nodeVisuals.get(node.id);
      return {
        id: node.id,
        type: "openflume",
        position: pos,
        selected: node.id === selectedNodeId,
        data: {
          label: node.label,
          nodeType: node.type,
          stage: node.stage ?? null,
          fillColor: vis?.fillColor ?? TOKENS.accent60,
          readout: vis?.readout ?? "",
          selected: node.id === selectedNodeId,
          showLabels: showCanvasLabels,
          ports: portsByNode.get(node.id) ?? { inPorts: {}, outPorts: {} },
        },
      };
    });

    const rfEdges: Edge[] = graph.edges.map((edge) => {
      const { sourceSide, targetSide } = pickEdgeSides(positions.get(edge.source), positions.get(edge.target));
      const visual = edgeVisuals.get(edge.id) ?? { strokeColor: "#8e8e93", readout: edge.label ?? "" };
      return toFlowEdge(edge, edge.id === selectedEdgeId, visual, sourceSide, targetSide, showCanvasLabels);
    });

    return { nodes: rfNodes, edges: rfEdges };
  }, [graph, response, responseOk, stateByRole, colorBy, logScale, selectedNodeId, selectedEdgeId, showCanvasLabels]);

  useEffect(() => {
    if (nodes.length > 0) {
      const id = window.setTimeout(() => void fitView({ padding: 0.22, duration: 180 }), 40);
      return () => window.clearTimeout(id);
    }
  }, [graph?.topology_id, nodes.length, fitView]);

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
        {graph !== null ? (
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            fitView
            fitViewOptions={{ padding: 0.22 }}
            minZoom={0.25}
            maxZoom={2.2}
            nodesDraggable={false}
            nodesConnectable={false}
            elementsSelectable
            onNodeClick={(_e, node) => selectNode(node.id)}
            onEdgeClick={(_e, edge) => selectEdge(edge.id)}
            onPaneClick={() => clearSelection()}
            proOptions={{ hideAttribution: true }}
          >
            {showGrid ? <Background variant={BackgroundVariant.Lines} gap={24} size={1} color={TOKENS.diagramGridMinor} /> : null}
            <Panel position="bottom-left">
              <CanvasControls />
            </Panel>
          </ReactFlow>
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

export function OpenFlumeCanvas(props: OpenFlumeCanvasProps): React.JSX.Element {
  return (
    <ReactFlowProvider>
      <CanvasInner {...props} />
    </ReactFlowProvider>
  );
}
