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

export const GRID_X = 225;
export const GRID_Y = 155;

export type PortKind = "refrigerant" | "heat" | "work";
export type PortSide = "top" | "right" | "bottom" | "left";

export interface PortMap {
  inPorts: Partial<Record<PortSide, PortKind>>;
  outPorts: Partial<Record<PortSide, PortKind>>;
}

export function computeCanvasPositions(
  graph: GraphOut,
): Map<string, { x: number; y: number }> {
  const raw = new Map(graph.nodes.map((n) => [n.id, { x: n.position.x, y: n.position.y }]));
  const hasRow2 = graph.nodes.some((n) => n.position.y === 2);
  const hasRow3 = graph.nodes.some((n) => n.position.y >= 3);

  const pos = new Map<string, { x: number; y: number }>();
  for (const node of graph.nodes) {
    let x = node.position.x;
    let y = node.position.y;

    // Légère aération verticale lorsqu'une ligne de pompes/séparateur existe.
    if (
      (hasRow2 || hasRow3) &&
      y === 1 &&
      (node.type === "evaporator" ||
        node.type === "condenser" ||
        node.type === "load" ||
        node.type === "heat_sink")
    ) {
      y = 1.5;
    }

    if (node.type === "expansion_valve" && y >= 2) {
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
