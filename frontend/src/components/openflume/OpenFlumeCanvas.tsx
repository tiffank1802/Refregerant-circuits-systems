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
  type Node,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import type { EdgeOut, SimulateResponse, StatePointOut } from "../../api/client";
import { computeQuantityDomain } from "../../state/canvasColor";
import { shortEjectorBadge } from "../../state/cyclesCatalog";
import { TOKENS } from "../../state/tokens";
import type { Phase, UiError } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { GRID_X, GRID_Y, buildPortMaps, buildVisualsForGraph, computeCanvasPositions, pickEdgeSides } from "./CanvasLayout";
import { CanvasControls } from "./CanvasControls";
import { OpenFlumeNodeView, StageFrameView, type OpenFlumeNode, type StageFrameNode } from "./CanvasNodeGlyph";
import { Icon } from "./Icons";
import { QuantityLegend } from "./QuantityLegend";
import { circuitFromGraph } from "../circuit/adapters";
import { CircuitCanvas } from "../circuit/CircuitCanvas";

const nodeTypes: NodeTypes = { openflume: OpenFlumeNodeView, stageframe: StageFrameView };

// Boîte estimée d'un nœud rendu (glyphe + légende), miroir des constantes
// du test backend d'absence de chevauchement (test_graph_layout.py).
const NODE_BOX_W = 120;
const NODE_BOX_H = 92;
const STAGE_FRAME_PAD = 16;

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

  // Renderer partagé (phase de validation) : simple_stage uniquement.
  const sharedRenderer = graph?.topology_id === "simple_stage";
  const circuitTitles = useMemo(() => {
    if (graph === null || !responseOk || response === null) return undefined;
    const domain = computeQuantityDomain(response, colorBy, logScale);
    const { edgeVisuals } = buildVisualsForGraph(graph, responseOk, stateByRole, colorBy, domain);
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
    return titles;
  }, [graph, response, responseOk, stateByRole, colorBy, logScale]);
  const circuitInput = useMemo(
    () => (sharedRenderer && graph !== null ? circuitFromGraph(graph, circuitTitles) : null),
    [sharedRenderer, graph, circuitTitles],
  );

  const { nodes, edges } = useMemo(() => {
    if (graph === null) return { nodes: [] as Node[], edges: [] as Edge[] };
    const positions = computeCanvasPositions(graph);
    const portsByNode = buildPortMaps(graph, positions);
    const domain =
      responseOk && response !== null
        ? computeQuantityDomain(response, colorBy, logScale)
        : { quantity: colorBy, logScale, rawMin: null, rawMax: null, displayMin: "–", displayMax: "–", unit: "", hasData: false };

    const { nodeVisuals, edgeVisuals } = buildVisualsForGraph(graph, responseOk, stateByRole, colorBy, domain);

    // Grandeur tracée (et statut ok) : symboles blancs, couleurs de la
    // grandeur reportées sur les ports et les lignes ; sinon apparence
    // normale (remplissages par type, ports par genre).
    const quantityActive = colorBy !== "none" && responseOk && domain.hasData;
    const portColorsByNode = new Map<string, Partial<Record<string, string>>>();
    if (quantityActive) {
      for (const edge of graph.edges) {
        if (edge.kind !== "refrigerant") continue;
        const visual = edgeVisuals.get(edge.id);
        if (visual === undefined) continue;
        const { sourceSide, targetSide } = pickEdgeSides(
          positions.get(edge.source),
          positions.get(edge.target),
        );
        const srcColors = portColorsByNode.get(edge.source) ?? {};
        srcColors[`out-${sourceSide}`] = visual.strokeColor;
        portColorsByNode.set(edge.source, srcColors);
        const dstColors = portColorsByNode.get(edge.target) ?? {};
        dstColors[`in-${targetSide}`] = visual.strokeColor;
        portColorsByNode.set(edge.target, dstColors);
      }
    }

    const absoluteNodes: OpenFlumeNode[] = graph.nodes.map((node) => {
      const pos = positions.get(node.id) ?? { x: node.position.x * GRID_X, y: node.position.y * GRID_Y };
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
          fillColor: quantityActive ? "#ffffff" : (vis?.fillColor ?? TOKENS.accent60),
          readout: vis?.readout ?? "",
          selected: node.id === selectedNodeId,
          showLabels: showCanvasLabels,
          ports: portsByNode.get(node.id) ?? { inPorts: {}, outPorts: {} },
          portColors: portColorsByNode.get(node.id),
        },
      };
    });

    // Cadres d'étages génériques : un parent ReactFlow par valeur
    // ``stage`` non nulle du graphe backend, dimensionné sur les boîtes
    // estimées de ses membres ; les enfants passent en coordonnées
    // relatives au cadre. Bande horizontale par étage (les builders
    // empilent les étages du bas vers le haut), cadre et libellé visibles
    // dès N = 1 — aucune topologie n'est codée en dur ici.
    const byStage = new Map<number, OpenFlumeNode[]>();
    for (const n of absoluteNodes) {
      if (n.data.stage !== null) {
        const group = byStage.get(n.data.stage) ?? [];
        group.push(n);
        byStage.set(n.data.stage, group);
      }
    }
    const stageOrigins = new Map<number, { id: string; ox: number; oy: number }>();
    const frameNodes: StageFrameNode[] = [];
    for (const [stage, members] of byStage) {
      const minX = Math.min(...members.map((m) => m.position.x));
      const minY = Math.min(...members.map((m) => m.position.y));
      const maxX = Math.max(...members.map((m) => m.position.x));
      const maxY = Math.max(...members.map((m) => m.position.y));
      const ox = minX - STAGE_FRAME_PAD;
      const oy = minY - STAGE_FRAME_PAD;
      const id = `stage-frame-${stage}`;
      stageOrigins.set(stage, { id, ox, oy });
      frameNodes.push({
        id,
        type: "stageframe",
        position: { x: ox, y: oy },
        data: { stage },
        selectable: false,
        zIndex: -1,
        style: {
          width: maxX - minX + NODE_BOX_W + 2 * STAGE_FRAME_PAD,
          height: maxY - minY + NODE_BOX_H + 2 * STAGE_FRAME_PAD,
          pointerEvents: "none",
        },
      });
    }
    const rfNodes: Node[] = [
      ...frameNodes,
      ...absoluteNodes.map((n) => {
        const stage = n.data.stage;
        if (stage === null) return n;
        const origin = stageOrigins.get(stage);
        if (origin === undefined) return n;
        return {
          ...n,
          parentId: origin.id,
          position: { x: n.position.x - origin.ox, y: n.position.y - origin.oy },
        } as OpenFlumeNode;
      }),
    ];

    const rfEdges: Edge[] = graph.edges.map((edge) => {
      const { sourceSide, targetSide } = pickEdgeSides(positions.get(edge.source), positions.get(edge.target));
      const visual = edgeVisuals.get(edge.id) ?? { strokeColor: "#8e8e93", readout: edge.label ?? "" };
      return toFlowEdge(edge, edge.id === selectedEdgeId, visual, sourceSide, targetSide, showCanvasLabels);
    });

    return { nodes: rfNodes, edges: rfEdges };
  }, [graph, response, responseOk, stateByRole, colorBy, logScale, selectedNodeId, selectedEdgeId, showCanvasLabels]);

  useEffect(() => {
    if (sharedRenderer) return;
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
            ariaLabel="Circuit diagram (shared renderer)"
          />
        ) : graph !== null ? (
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
