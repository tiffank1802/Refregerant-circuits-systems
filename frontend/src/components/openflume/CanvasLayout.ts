/**
 * Calcul pur de disposition spatiale et de mapping de ports à partir du graphe
 * servi par le backend (AGENTS.md règle 13 : aucun circuit n'est dessiné en dur).
 */

import type { GraphOut, StatePointOut } from "../../api/client";
import {
  computeEdgeVisual,
  computeNodeVisual,
  type EdgeVisualData,
  type NodeVisualData,
} from "../../state/canvasColor";
import type { QuantityKey } from "../../state/tokens";

export const GRID_X = 250;
export const GRID_Y = 175;

export type PortKind = "refrigerant" | "heat" | "work";
export type PortSide = "top" | "right" | "bottom" | "left";

export interface PortMap {
  inPorts: Partial<Record<PortSide, PortKind>>;
  outPorts: Partial<Record<PortSide, PortKind>>;
}

export function computeCanvasPositions(
  graph: GraphOut,
): Map<string, { x: number; y: number }> {
  // Mise en page autoritaire des builders backend (graphs.py) : aucun
  // ajustement côté client, simple changement d'échelle de grille.
  // Les cellules distinctes des builders garantissent l'absence de
  // chevauchement des boîtes rendues (invariant testé côté backend).
  const pos = new Map<string, { x: number; y: number }>();
  for (const node of graph.nodes) {
    pos.set(node.id, { x: node.position.x * GRID_X, y: node.position.y * GRID_Y });
  }
  return pos;
}

export function pickEdgeSides(
  src: { x: number; y: number } | undefined,
  dst: { x: number; y: number } | undefined,
): { sourceSide: PortSide; targetSide: PortSide } {
  if (src === undefined || dst === undefined) {
    return { sourceSide: "right", targetSide: "left" };
  }
  const dx = dst.x - src.x;
  const dy = dst.y - src.y;
  if (Math.abs(dx) >= Math.abs(dy)) {
    return dx >= 0
      ? { sourceSide: "right", targetSide: "left" }
      : { sourceSide: "left", targetSide: "right" };
  }
  return dy >= 0
    ? { sourceSide: "bottom", targetSide: "top" }
    : { sourceSide: "top", targetSide: "bottom" };
}

export function buildPortMaps(
  graph: GraphOut,
  positions: ReadonlyMap<string, { x: number; y: number }>,
): Map<string, PortMap> {
  const map = new Map<string, PortMap>();
  for (const node of graph.nodes) {
    map.set(node.id, { inPorts: {}, outPorts: {} });
  }
  for (const edge of graph.edges) {
    const { sourceSide, targetSide } = pickEdgeSides(
      positions.get(edge.source),
      positions.get(edge.target),
    );
    const kind = edge.kind as PortKind;
    const srcPorts = map.get(edge.source);
    if (srcPorts !== undefined) srcPorts.outPorts[sourceSide] = kind;
    const dstPorts = map.get(edge.target);
    if (dstPorts !== undefined) dstPorts.inPorts[targetSide] = kind;
  }
  return map;
}

export function buildVisualsForGraph(
  graph: GraphOut,
  responseOk: boolean,
  stateByRole: ReadonlyMap<string, StatePointOut>,
  quantity: QuantityKey,
  domain: Parameters<typeof computeNodeVisual>[4],
): {
  nodeVisuals: Map<string, NodeVisualData>;
  edgeVisuals: Map<string, EdgeVisualData>;
} {
  const nodeVisuals = new Map<string, NodeVisualData>();
  for (const node of graph.nodes) {
    nodeVisuals.set(
      node.id,
      computeNodeVisual(node, graph, stateByRole, quantity, domain, responseOk),
    );
  }
  const edgeVisuals = new Map<string, EdgeVisualData>();
  for (const edge of graph.edges) {
    edgeVisuals.set(
      edge.id,
      computeEdgeVisual(edge, stateByRole, quantity, domain, responseOk),
    );
  }
  return { nodeVisuals, edgeVisuals };
}
