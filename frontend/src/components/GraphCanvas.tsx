/**
 * Circuit canvas: renders ONLY the graph served by the backend (AGENTS.md
 * Rule 13) with React Flow, styled after OpenModelica (Modelica.Fluid) and
 * Simulink (Simscape Fluids) block diagrams:
 * - engineering grid background + MiniMap + Controls;
 * - explicit physical connector ports (filled blue circle = fluid port_a,
 *   hollow blue circle = fluid port_b, red square = heat port, slate square =
 *   electric/shaft work port);
 * - strict right-angle orthogonal connections and signal probe callouts.
 */

import { useCallback, useMemo, useState } from "react";

import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import type { GraphOut, SimulateResponse, StatePointOut } from "../api/client";
import type { Phase, UiError } from "../state/store";
import { jPerKgToKjPerKg, kelvinToCelsius, pascalToKilopascal } from "../units";
import { phaseLabel } from "./diagramSegments";
import { HydraulicSymbol } from "./HydraulicIcons";

const GRID_X = 230;
const GRID_Y = 156;

const KIND_COLORS: Record<string, string> = {
  refrigerant: "#0055aa",
  heat: "#c81e1e",
  work: "#334155",
};

const NODE_COLORS: Record<string, string> = {
  evaporator: "#0891b2",
  condenser: "#c81e1e",
  compressor: "#0055aa",
  flash_tank: "#6d28d9",
  separator: "#6d28d9",
  mixer: "#6d28d9",
  intercooler: "#0f766e",
  expansion_valve: "#4d7c0f",
  ejector: "#7e22ce",
  generator: "#c2410c",
  pump: "#0369a1",
  heat_sink: "#c81e1e",
  heat_source: "#b91c1c",
  power_source: "#334155",
  load: "#0e7490",
};

type PortKind = "refrigerant" | "heat" | "work";
type PortSide = "top" | "right" | "bottom" | "left";

interface PortMap {
  inPorts: Partial<Record<PortSide, PortKind>>;
  outPorts: Partial<Record<PortSide, PortKind>>;
}

interface CircuitNodeData extends Record<string, unknown> {
  label: string;
  nodeType: string;
  stage: number | null;
  color: string;
  ports: PortMap;
}

type CircuitNode = Node<CircuitNodeData, "circuit">;

const HIDDEN_HANDLE = {
  width: 6,
  height: 6,
  opacity: 0,
  border: "none",
  background: "transparent",
};

function portStyle(
  kind: PortKind | undefined,
  direction: "in" | "out",
  side: PortSide,
): React.CSSProperties {
  if (kind === undefined) return HIDDEN_HANDLE;
  const color = KIND_COLORS[kind] ?? "#0055aa";
  const isCircle = kind === "refrigerant";
  const posOffset: React.CSSProperties =
    side === "left" || side === "right"
      ? { top: "39%" }
      : side === "bottom"
        ? { bottom: 20 }
        : { top: 2 };
  return {
    width: 9,
    height: 9,
    borderRadius: isCircle ? "999px" : "2px",
    background: direction === "in" ? color : "#ffffff",
    border: `2px solid ${color}`,
    ...posOffset,
  };
}

function CircuitNodeView({ data }: NodeProps<CircuitNode>) {
  const { ports } = data;
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 3,
        padding: "0 2px",
        color: "#0f172a",
        cursor: "pointer",
      }}
    >
      <Handle id="top-in" type="target" position={Position.Top} style={portStyle(ports.inPorts.top, "in", "top")} />
      <Handle id="top-out" type="source" position={Position.Top} style={portStyle(ports.outPorts.top, "out", "top")} />
      <Handle id="right-in" type="target" position={Position.Right} style={portStyle(ports.inPorts.right, "in", "right")} />
      <Handle id="right-out" type="source" position={Position.Right} style={portStyle(ports.outPorts.right, "out", "right")} />
      <Handle id="bottom-in" type="target" position={Position.Bottom} style={portStyle(ports.inPorts.bottom, "in", "bottom")} />
      <Handle id="bottom-out" type="source" position={Position.Bottom} style={portStyle(ports.outPorts.bottom, "out", "bottom")} />
      <Handle id="left-in" type="target" position={Position.Left} style={portStyle(ports.inPorts.left, "in", "left")} />
      <Handle id="left-out" type="source" position={Position.Left} style={portStyle(ports.outPorts.left, "out", "left")} />

      <div style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
        <HydraulicSymbol nodeType={data.nodeType} color={data.color} />
      </div>
      <div
        style={{
          fontFamily: "var(--font-mono)",
          fontSize: 10.5,
          fontWeight: 600,
          lineHeight: 1.15,
          textAlign: "center",
          padding: "1px 6px",
          borderRadius: 4,
          background: "rgba(255, 255, 255, 0.92)",
          border: "1px solid rgba(15, 23, 42, 0.14)",
          whiteSpace: "nowrap",
        }}
      >
        {data.label}
        {data.stage === null ? "" : `_${data.stage}`}
      </div>
    </div>
  );
}

const nodeTypes: NodeTypes = { circuit: CircuitNodeView };

function computeSchematicPositions(graph: GraphOut): Map<string, { x: number; y: number }> {
  const raw = new Map(graph.nodes.map((n) => [n.id, { x: n.position.x, y: n.position.y }]));
  const hasRow2 = graph.nodes.some((n) => n.position.y === 2);

  const pos = new Map<string, { x: number; y: number }>();
  for (const node of graph.nodes) {
    let x = node.position.x;
    let y = node.position.y;

    if (
      hasRow2 &&
      y === 1 &&
      (node.type === "evaporator" ||
        node.type === "condenser" ||
        node.type === "load" ||
        node.type === "heat_sink")
    ) {
      y = 1.5;
    }

    if (node.type === "expansion_valve" && y === 2) {
      const inc = graph.edges.find((e) => e.kind === "refrigerant" && e.target === node.id);
      const out = graph.edges.find((e) => e.kind === "refrigerant" && e.source === node.id);
      if (inc !== undefined && out !== undefined) {
        const src = raw.get(inc.source);
        const dst = raw.get(out.target);
        if (src !== undefined && dst !== undefined && src.x !== dst.x) {
          x = (src.x + dst.x) / 2;
        }
      }
    }

    pos.set(node.id, { x: x * GRID_X, y: y * GRID_Y });
  }
  return pos;
}

const TWO_PHASE_NODES = new Set(["evaporator", "condenser", "flash_tank", "separator"]);

function phaseSideOverride(
  nodeType: string | undefined,
  edgeKind: string,
  sp: StatePointOut | undefined,
): PortSide | null {
  if (edgeKind !== "refrigerant" || nodeType === undefined || !TWO_PHASE_NODES.has(nodeType)) {
    return null;
  }
  if (sp === undefined) return null;
  const phase = phaseLabel(sp);
  if (phase.startsWith("V")) return "top";
  if (phase.startsWith("L")) return "bottom";
  return null;
}

function pickSides(
  src: { x: number; y: number } | undefined,
  dst: { x: number; y: number } | undefined,
  srcType: string | undefined,
  dstType: string | undefined,
  edgeKind: string,
  sp: StatePointOut | undefined,
): { sourceSide: PortSide; targetSide: PortSide } {
  let sourceSide: PortSide = "right";
  let targetSide: PortSide = "left";
  if (src !== undefined && dst !== undefined) {
    const dx = dst.x - src.x;
    const dy = dst.y - src.y;
    if (Math.abs(dx) >= Math.abs(dy)) {
      sourceSide = dx >= 0 ? "right" : "left";
      targetSide = dx >= 0 ? "left" : "right";
    } else {
      sourceSide = dy >= 0 ? "bottom" : "top";
      targetSide = dy >= 0 ? "top" : "bottom";
    }
  }
  const srcPhase = phaseSideOverride(srcType, edgeKind, sp);
  const dstPhase = phaseSideOverride(dstType, edgeKind, sp);
  return {
    sourceSide: srcPhase ?? sourceSide,
    targetSide: dstPhase ?? targetSide,
  };
}

function fmt(value: number | null | undefined, digits: number, unit: string): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return `– ${unit}`;
  return `${value.toFixed(digits)} ${unit}`;
}

function compactLabel(edgeRole: string, sp: StatePointOut | undefined): string {
  if (sp === undefined) return edgeRole;
  return (
    `[${sp.index}] ${phaseLabel(sp)} | ` +
    `${fmt(kelvinToCelsius(sp.T_K ?? NaN), 1, "°C")} | ` +
    `${fmt(pascalToKilopascal(sp.P_Pa ?? NaN), 2, "kPa")}`
  );
}

function fullLabel(edgeRole: string, sp: StatePointOut | undefined): string {
  if (sp === undefined) return `${edgeRole} (no state point)`;
  const quality = sp.x === null || sp.x === undefined ? "–" : sp.x.toFixed(3);
  const flow =
    sp.mass_flow_kg_per_s === null || sp.mass_flow_kg_per_s === undefined
      ? "–"
      : sp.mass_flow_kg_per_s.toPrecision(3);
  return (
    `[${sp.index}] ${edgeRole} (${phaseLabel(sp)}) | T=${fmt(kelvinToCelsius(sp.T_K ?? NaN), 1, "°C")} ` +
    `P=${fmt(pascalToKilopascal(sp.P_Pa ?? NaN), 2, "kPa")} ` +
    `h=${fmt(jPerKgToKjPerKg(sp.h_J_per_kg ?? NaN), 1, "kJ/kg")} ` +
    `x=${quality} m=${flow} kg/s`
  );
}

export interface GraphCanvasProps {
  response: SimulateResponse | null;
  phase: Phase;
  error: UiError | null;
  onNodeClick?: (nodeId: string) => void;
  expanded?: boolean;
  onToggleExpand?: () => void;
}

export function GraphCanvas({
  response,
  phase,
  error,
  onNodeClick,
  expanded = false,
  onToggleExpand,
}: GraphCanvasProps): React.JSX.Element {
  const [hoveredEdgeId, setHoveredEdgeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);

  const positions = useMemo(
    () => (response === null ? new Map<string, { x: number; y: number }>() : computeSchematicPositions(response.graph)),
    [response],
  );

  const nodeTypeById = useMemo(
    () =>
      response === null
        ? new Map<string, string>()
        : new Map(response.graph.nodes.map((n) => [n.id, n.type])),
    [response],
  );

  const stateByRole = useMemo(
    () =>
      response === null
        ? new Map<string, StatePointOut>()
        : new Map(response.result.state_points.map((sp) => [sp.role, sp])),
    [response],
  );

  const portsByNode = useMemo(() => {
    const map = new Map<string, PortMap>();
    if (response === null) return map;
    for (const node of response.graph.nodes) {
      map.set(node.id, { inPorts: {}, outPorts: {} });
    }
    for (const edge of response.graph.edges) {
      const sp = edge.state_role ? stateByRole.get(edge.state_role) : undefined;
      const { sourceSide, targetSide } = pickSides(
        positions.get(edge.source),
        positions.get(edge.target),
        nodeTypeById.get(edge.source),
        nodeTypeById.get(edge.target),
        edge.kind,
        sp,
      );
      const kind = edge.kind as PortKind;
      const srcPorts = map.get(edge.source);
      if (srcPorts !== undefined) srcPorts.outPorts[sourceSide] = kind;
      const dstPorts = map.get(edge.target);
      if (dstPorts !== undefined) dstPorts.inPorts[targetSide] = kind;
    }
    return map;
  }, [response, positions, nodeTypeById, stateByRole]);

  const nodes = useMemo<CircuitNode[]>(() => {
    if (response === null) return [];
    return response.graph.nodes.map((node) => ({
      id: node.id,
      type: "circuit",
      position: positions.get(node.id) ?? { x: node.position.x * GRID_X, y: node.position.y * GRID_Y },
      data: {
        label: node.label,
        nodeType: node.type,
        stage: node.stage ?? null,
        color: NODE_COLORS[node.type] ?? "#374151",
        ports: portsByNode.get(node.id) ?? { inPorts: {}, outPorts: {} },
      },
    }));
  }, [response, positions, portsByNode]);

  const edges = useMemo<Edge[]>(() => {
    if (response === null) return [];
    return response.graph.edges.map((edge) => {
      const expanded = edge.id === hoveredEdgeId || edge.id === selectedEdgeId;
      const role = edge.state_role ?? null;
      const statePoint = role !== null ? stateByRole.get(role) : undefined;
      let label = edge.label;
      if (edge.kind === "refrigerant" && role !== null) {
        label = expanded ? fullLabel(role, statePoint) : compactLabel(role, statePoint);
      }
      const color = KIND_COLORS[edge.kind] ?? "#374151";
      const { sourceSide, targetSide } = pickSides(
        positions.get(edge.source),
        positions.get(edge.target),
        nodeTypeById.get(edge.source),
        nodeTypeById.get(edge.target),
        edge.kind,
        statePoint,
      );
      const isRefrigerant = edge.kind === "refrigerant";
      const strokeDasharray =
        edge.kind === "heat" ? "6 3" : edge.kind === "work" ? "2 3" : undefined;

      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        sourceHandle: `${sourceSide}-out`,
        targetHandle: `${targetSide}-in`,
        type: "smoothstep",
        pathOptions: { borderRadius: 3 },
        label,
        animated: false,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          width: 14,
          height: 14,
          color,
        },
        style: {
          stroke: color,
          strokeWidth: expanded ? 2.8 : isRefrigerant ? 2.1 : 1.5,
          strokeDasharray,
        },
        labelStyle: {
          fontFamily: "var(--font-mono)",
          fontSize: 9.5,
          fontWeight: isRefrigerant ? 600 : 500,
          fill: "#0f172a",
        },
        labelBgStyle: {
          fill: "#ffffff",
          fillOpacity: 0.94,
          stroke: color,
          strokeOpacity: 0.35,
          strokeWidth: 1,
        },
        labelBgPadding: [5, 2] as [number, number],
        labelBgBorderRadius: 3,
      };
    });
  }, [response, hoveredEdgeId, selectedEdgeId, positions, nodeTypeById, stateByRole]);

  const onEdgeClick = useCallback((_event: React.MouseEvent, edge: Edge) => {
    setSelectedEdgeId((current) => (current === edge.id ? null : edge.id));
  }, []);
  const onEdgeMouseEnter = useCallback((_event: React.MouseEvent, edge: Edge) => {
    setHoveredEdgeId(edge.id);
  }, []);
  const onEdgeMouseLeave = useCallback(() => {
    setHoveredEdgeId(null);
  }, []);

  if (response === null) {
    const message =
      phase === "error"
        ? `Simulation failed: ${error?.message ?? "unknown error"}`
        : phase === "loading"
          ? "Computing…"
          : "No graph yet — select a topology.";
    return (
      <div
        style={{
          minHeight: 420,
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "#64748b",
          fontSize: 13,
        }}
      >
        {message}
      </div>
    );
  }

  return (
    <div className="schematic-stage" style={{ width: "100%", height: "100%", minHeight: 420 }}>
      <div className="schematic-legend" aria-label="Domain legend">
        <span><i className="port-dot fluid-in" /> port_a (in)</span>
        <span><i className="port-dot fluid-out" /> port_b (out)</span>
        <span><i className="port-dot heat-port" /> Heat</span>
        <span><i className="port-dot work-port" /> Work</span>
      </div>
      {onToggleExpand !== undefined ? (
        <button
          type="button"
          className="schematic-expand-btn"
          onClick={onToggleExpand}
          title={expanded ? "Réduire le schéma (Échap)" : "Agrandir le schéma en plein écran"}
        >
          {expanded ? "⤡ Réduire (Échap)" : "⤢ Agrandir"}
        </button>
      ) : null}
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        proOptions={{ hideAttribution: false }}
        onEdgeClick={onEdgeClick}
        onNodeClick={(_event, node) => onNodeClick?.(node.id)}
        onEdgeMouseEnter={onEdgeMouseEnter}
        onEdgeMouseLeave={onEdgeMouseLeave}
      >
        <Background variant={BackgroundVariant.Lines} gap={24} size={1} color="rgba(148, 163, 184, 0.22)" />
        <Controls showInteractive={false} />
        <MiniMap
          pannable
          zoomable
          nodeColor={(n) => (n.data as CircuitNodeData | undefined)?.color ?? "#0055aa"}
          style={{ width: 128, height: 82, borderRadius: 8, border: "1px solid rgba(15,23,42,0.12)" }}
        />
      </ReactFlow>
    </div>
  );
}
