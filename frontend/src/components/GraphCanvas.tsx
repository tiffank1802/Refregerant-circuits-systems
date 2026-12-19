/**
 * Circuit canvas: renders ONLY the graph served by the backend (AGENTS.md
 * Rule 13) with React Flow. Node positions are the backend's logical grid
 * hints, scaled to pixels; the layout engine of React Flow may move them.
 *
 * Refrigerant edges are labelled from the matching state point
 * (compact role + T + P by default; full T/P/h/x/mass flow on hover or
 * click). Missing roles, null qualities and null flows never crash.
 */

import { useCallback, useMemo, useState } from "react";

import {
  Handle,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import type { SimulateResponse, StatePointOut } from "../api/client";
import type { Phase, UiError } from "../state/store";
import { jPerKgToKjPerKg, kelvinToCelsius, pascalToKilopascal } from "../units";

const KIND_COLORS: Record<string, string> = {
  refrigerant: "#2563eb",
  heat: "#ea580c",
  work: "#6b7280",
};

const NODE_COLORS: Record<string, string> = {
  evaporator: "#0891b2",
  condenser: "#dc2626",
  compressor: "#2563eb",
  flash_tank: "#7c3aed",
  separator: "#7c3aed",
  mixer: "#7c3aed",
  intercooler: "#0d9488",
  expansion_valve: "#65a30d",
  ejector: "#9333ea",
  generator: "#ea580c",
  pump: "#0284c7",
  heat_sink: "#f97316",
  heat_source: "#b91c1c",
  power_source: "#4b5563",
  load: "#0e7490",
};

interface CircuitNodeData extends Record<string, unknown> {
  label: string;
  nodeType: string;
  stage: number | null;
  color: string;
}

type CircuitNode = Node<CircuitNodeData, "circuit">;

function CircuitNodeView({ data }: NodeProps<CircuitNode>) {
  return (
    <div
      style={{
        border: `2px solid ${data.color}`,
        borderLeft: `8px solid ${data.color}`,
        borderRadius: 6,
        background: "#ffffff",
        padding: "6px 10px",
        minWidth: 110,
        fontSize: 12,
        color: "#111827",
      }}
    >
      <Handle type="target" position={Position.Left} style={{ background: data.color }} />
      <strong>{data.label}</strong>
      <div style={{ color: "#6b7280", fontSize: 11 }}>
        {data.nodeType}
        {data.stage === null ? "" : ` · stage ${data.stage}`}
      </div>
      <Handle type="source" position={Position.Right} style={{ background: data.color }} />
    </div>
  );
}

const nodeTypes: NodeTypes = { circuit: CircuitNodeView };

function fmt(value: number | null | undefined, digits: number, unit: string): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return `– ${unit}`;
  return `${value.toFixed(digits)} ${unit}`;
}

function compactLabel(edgeRole: string, sp: StatePointOut | undefined): string {
  if (sp === undefined) return edgeRole;
  return (
    `${edgeRole} ` +
    `${fmt(kelvinToCelsius(sp.T_K ?? NaN), 1, "°C")} ` +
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
    `${edgeRole} | T=${fmt(kelvinToCelsius(sp.T_K ?? NaN), 1, "°C")} ` +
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
}

export function GraphCanvas({ response, phase, error, onNodeClick }: GraphCanvasProps): React.JSX.Element {
  const [hoveredEdgeId, setHoveredEdgeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);

  const nodes = useMemo<CircuitNode[]>(() => {
    if (response === null) return [];
    return response.graph.nodes.map((node) => ({
      id: node.id,
      type: "circuit",
      position: { x: node.position.x * 170, y: node.position.y * 110 },
      data: {
        label: node.label,
        nodeType: node.type,
        stage: node.stage ?? null,
        color: NODE_COLORS[node.type] ?? "#374151",
      },
    }));
  }, [response]);

  const edges = useMemo<Edge[]>(() => {
    if (response === null) return [];
    const stateByRole = new Map<string, StatePointOut>(
      response.result.state_points.map((sp) => [sp.role, sp]),
    );
    return response.graph.edges.map((edge) => {
      const expanded =
        edge.id === hoveredEdgeId || edge.id === selectedEdgeId;
      const role = edge.state_role ?? null;
      let label = edge.label;
      if (edge.kind === "refrigerant" && role !== null) {
        const statePoint = stateByRole.get(role);
        label = expanded ? fullLabel(role, statePoint) : compactLabel(role, statePoint);
      }
      const color = KIND_COLORS[edge.kind] ?? "#374151";
      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        label,
        animated: edge.kind === "refrigerant",
        style: { stroke: color, strokeWidth: expanded ? 2.5 : 1.5 },
        labelStyle: { fontSize: 10, fill: "#111827" },
        labelBgStyle: { fill: "#ffffff", fillOpacity: 0.85 },
      };
    });
  }, [response, hoveredEdgeId, selectedEdgeId]);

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
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          border: "1px dashed #d1d5db",
          borderRadius: 8,
          color: "#6b7280",
        }}
      >
        {message}
      </div>
    );
  }

  return (
    <div style={{ width: "100%", height: "100%", minHeight: 420 }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        proOptions={{ hideAttribution: false }}
        onEdgeClick={onEdgeClick}
        onNodeClick={(_event, node) => onNodeClick?.(node.id)}
        onEdgeMouseEnter={onEdgeMouseEnter}
        onEdgeMouseLeave={onEdgeMouseLeave}
      />
    </div>
  );
}
